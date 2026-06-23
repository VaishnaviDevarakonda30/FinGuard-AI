"""
Shared response envelopes and utility schemas used across multiple routers.
"""

from typing import Any, Generic, TypeVar

from pydantic import BaseModel

T = TypeVar("T")


class SuccessResponse(BaseModel):
    """Generic success acknowledgement with an optional message."""
    success: bool = True
    message: str = "Operation completed successfully"


class ErrorDetail(BaseModel):
    field: str | None = None
    message: str
    type: str | None = None


class ErrorResponse(BaseModel):
    """Consistent error envelope returned by all exception handlers."""

    class _Error(BaseModel):
        code: str
        message: str
        details: list[ErrorDetail] | None = None

    error: _Error


class DataResponse(BaseModel, Generic[T]):
    """Single-item data wrapper."""
    data: T


class HealthResponse(BaseModel):
    status: str
    database: str | None = None
    model: str | None = None
    version: str = "1.0.0"
