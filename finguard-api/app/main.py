"""
FinGuard AI — FastAPI application entrypoint.

Responsibilities:
  - Create the FastAPI app instance with metadata
  - Register all v1 routers
  - Mount middleware (CORS, GZip, request ID, structured logging, rate limit)
  - Register global exception handlers
  - Lifespan: DB connectivity check + model pre-load on startup
  - Health and readiness probe endpoints
  - Prometheus metrics endpoint
"""

from __future__ import annotations

import time
import uuid
from contextlib import asynccontextmanager
from typing import Any

import structlog
from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import JSONResponse
from prometheus_fastapi_instrumentator import Instrumentator
from sqlalchemy import text
from starlette.middleware.base import BaseHTTPMiddleware

from app.api.v1 import accounts, alerts, auth, fraud, transactions, analytics
from app.config import get_settings
from app.core.exceptions import (
    BadRequestException,
    ConflictException,
    FinGuardException,
    ForbiddenException,
    MFARequiredException,
    NotFoundException,
    RateLimitException,
    ServiceUnavailableException,
    UnauthorizedException,
    UnprocessableException,
)
from app.db.base import AsyncSessionLocal, engine
from app.ml.model_registry import ModelRegistry

log = structlog.get_logger(__name__)
settings = get_settings()


# ── Lifespan ──────────────────────────────────────────────────────────────────

@asynccontextmanager
async def lifespan(app: FastAPI):  # type: ignore[type-arg]
    """Startup and shutdown logic."""
    # Startup
    log.info("startup_begin", env=settings.app_env)

    # 1. Verify DB connection
    try:
        async with AsyncSessionLocal() as session:
            await session.execute(text("SELECT 1"))
        log.info("database_connection_ok")
    except Exception as exc:
        log.error("database_connection_failed", error=str(exc))
        # Don't block startup in development — let health checks surface the error
        if settings.is_production:
            raise

    # 2. Pre-load the fraud model (warms the singleton so first request isn't slow)
    try:
        registry = ModelRegistry.get()
        log.info("model_preloaded", version=registry.version)
    except Exception as exc:
        log.warning("model_preload_failed", error=str(exc))

    log.info("startup_complete", version="1.0.0")
    yield

    # Shutdown
    await engine.dispose()
    log.info("shutdown_complete")


# ── App factory ───────────────────────────────────────────────────────────────

def create_app() -> FastAPI:
    app = FastAPI(
        title="FinGuard AI",
        description=(
            "Financial security platform providing real-time fraud detection, "
            "risk scoring, and alert management powered by ML."
        ),
        version="1.0.0",
        docs_url="/docs" if not settings.is_production else None,
        redoc_url="/redoc" if not settings.is_production else None,
        openapi_url="/openapi.json" if not settings.is_production else None,
        lifespan=lifespan,
    )

    _register_middleware(app)
    _register_exception_handlers(app)
    _register_routers(app)
    _register_metrics(app)

    return app


# ── Middleware ────────────────────────────────────────────────────────────────

class RequestIDMiddleware(BaseHTTPMiddleware):
    """Attach a unique request ID to every request/response for tracing."""

    async def dispatch(self, request: Request, call_next):  # type: ignore[override]
        request_id = request.headers.get("X-Request-ID", str(uuid.uuid4()))
        request.state.request_id = request_id

        structlog.contextvars.clear_contextvars()
        structlog.contextvars.bind_contextvars(
            request_id=request_id,
            method=request.method,
            path=request.url.path,
        )

        response = await call_next(request)
        response.headers["X-Request-ID"] = request_id
        return response


class RequestLoggingMiddleware(BaseHTTPMiddleware):
    """Log every request with method, path, status code, and latency."""

    async def dispatch(self, request: Request, call_next):  # type: ignore[override]
        t0 = time.perf_counter()
        response = await call_next(request)
        latency_ms = round((time.perf_counter() - t0) * 1000, 2)

        log.info(
            "http_request",
            method=request.method,
            path=request.url.path,
            status_code=response.status_code,
            latency_ms=latency_ms,
        )
        return response


def _register_middleware(app: FastAPI) -> None:
    # Order matters — outermost first
    app.add_middleware(GZipMiddleware, minimum_size=1000)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.allowed_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
        expose_headers=["X-Request-ID", "X-Total-Count"],
    )
    app.add_middleware(RequestIDMiddleware)
    app.add_middleware(RequestLoggingMiddleware)


# ── Exception handlers ────────────────────────────────────────────────────────

_EXCEPTION_STATUS_MAP: dict[type[FinGuardException], int] = {
    BadRequestException:        status.HTTP_400_BAD_REQUEST,
    UnauthorizedException:      status.HTTP_401_UNAUTHORIZED,
    MFARequiredException:       status.HTTP_401_UNAUTHORIZED,
    ForbiddenException:         status.HTTP_403_FORBIDDEN,
    NotFoundException:          status.HTTP_404_NOT_FOUND,
    ConflictException:          status.HTTP_409_CONFLICT,
    UnprocessableException:     status.HTTP_422_UNPROCESSABLE_ENTITY,
    RateLimitException:         status.HTTP_429_TOO_MANY_REQUESTS,
    ServiceUnavailableException: status.HTTP_503_SERVICE_UNAVAILABLE,
}


def _error_body(code: str, message: str, details: Any = None) -> dict[str, Any]:
    body: dict[str, Any] = {"error": {"code": code, "message": message}}
    if details is not None:
        body["error"]["details"] = details
    return body


def _register_exception_handlers(app: FastAPI) -> None:

    @app.exception_handler(FinGuardException)
    async def domain_exception_handler(
        request: Request, exc: FinGuardException
    ) -> JSONResponse:
        http_status = _EXCEPTION_STATUS_MAP.get(type(exc), status.HTTP_500_INTERNAL_SERVER_ERROR)
        code = type(exc).__name__.replace("Exception", "").upper()
        log.warning(
            "domain_error",
            code=code,
            message=exc.message,
            path=request.url.path,
        )
        return JSONResponse(
            status_code=http_status,
            content=_error_body(code, exc.message),
        )

    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(
        request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        # Flatten pydantic errors into a readable list
        details = [
            {
                "field": " -> ".join(str(loc) for loc in err["loc"]),
                "message": err["msg"],
                "type": err["type"],
            }
            for err in exc.errors()
        ]
        log.info("validation_error", path=request.url.path, errors=details)
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            content=_error_body("VALIDATION_ERROR", "Request validation failed", details),
        )

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(
        request: Request, exc: Exception
    ) -> JSONResponse:
        request_id = getattr(request.state, "request_id", "unknown")
        log.error(
            "unhandled_exception",
            exc_type=type(exc).__name__,
            error=str(exc),
            request_id=request_id,
            path=request.url.path,
        )
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content=_error_body(
                "INTERNAL_SERVER_ERROR",
                "An unexpected error occurred. Reference: " + request_id,
            ),
        )


# ── Routers ───────────────────────────────────────────────────────────────────

API_V1_PREFIX = "/api/v1"


def _register_routers(app: FastAPI) -> None:
    app.include_router(auth.router,         prefix=API_V1_PREFIX)
    app.include_router(accounts.router,     prefix=API_V1_PREFIX)
    app.include_router(transactions.router, prefix=API_V1_PREFIX)
    app.include_router(alerts.router,       prefix=API_V1_PREFIX)
    app.include_router(fraud.router,        prefix=API_V1_PREFIX)
    app.include_router(analytics.router,    prefix=API_V1_PREFIX)


# ── Metrics ───────────────────────────────────────────────────────────────────

def _register_metrics(app: FastAPI) -> None:
    Instrumentator(
        should_group_status_codes=False,
        should_ignore_untemplated=True,
        should_respect_env_var=True,
        env_var_name="ENABLE_METRICS",
        excluded_handlers=["/health", "/ready", "/metrics"],
    ).instrument(app).expose(app, endpoint="/metrics")


# ── Health probes ─────────────────────────────────────────────────────────────

def _register_health_routes(app: FastAPI) -> None:
    """Registered directly on app (not under /api/v1) for load-balancer use."""

    @app.get("/health", tags=["Health"], include_in_schema=False)
    async def health() -> dict[str, str]:
        """Liveness probe — always 200 if the process is alive."""
        return {"status": "ok"}

    @app.get("/ready", tags=["Health"], include_in_schema=False)
    async def readiness() -> JSONResponse:
        """
        Readiness probe — checks DB connectivity.
        Returns 503 if DB is unreachable so k8s stops sending traffic.
        """
        try:
            async with AsyncSessionLocal() as session:
                await session.execute(text("SELECT 1"))
            model_status = ModelRegistry.get().version
            return JSONResponse(
                content={
                    "status": "ready",
                    "database": "ok",
                    "model": model_status,
                }
            )
        except Exception as exc:
            log.error("readiness_check_failed", error=str(exc))
            return JSONResponse(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                content={"status": "not_ready", "database": "error"},
            )


# Build the application
app = create_app()
_register_health_routes(app)
