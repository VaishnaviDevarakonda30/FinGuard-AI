"""
Application configuration using pydantic-settings.
All values are loaded from environment variables / .env file.
"""

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import AnyUrl, Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # ── Application ──────────────────────────────────────────────────────────
    app_name: str = "FinGuard AI"
    app_env: Literal["development", "staging", "production"] = "development"
    debug: bool = False
    secret_key: str = Field(..., min_length=32)
    allowed_origins: list[str] = ["http://localhost:3000"]

    @field_validator("allowed_origins", mode="before")
    @classmethod
    def parse_origins(cls, v: str | list[str]) -> list[str]:
        if isinstance(v, str):
            return [o.strip() for o in v.split(",")]
        return v

    # ── Database ─────────────────────────────────────────────────────────────
    database_url: str = "postgresql+asyncpg://finguard:password@localhost:5432/finguard_db"
    database_pool_size: int = 10
    database_max_overflow: int = 20

    # ── Redis ────────────────────────────────────────────────────────────────
    redis_url: str = "redis://localhost:6379/0"
    celery_broker_url: str = "redis://localhost:6379/1"
    celery_result_backend: str = "redis://localhost:6379/2"

    # ── JWT ──────────────────────────────────────────────────────────────────
    jwt_algorithm: str = "RS256"
    jwt_private_key_path: Path = Path("./keys/private.pem")
    jwt_public_key_path: Path = Path("./keys/public.pem")
    access_token_expire_minutes: int = 15
    refresh_token_expire_days: int = 7

    # ── MFA ──────────────────────────────────────────────────────────────────
    mfa_issuer: str = "FinGuard AI"
    mfa_required: bool = False

    # ── ML Model ─────────────────────────────────────────────────────────────
    model_path: Path = Path("./models/fraud_model.joblib")
    fraud_score_threshold_medium: float = 0.4
    fraud_score_threshold_high: float = 0.7
    fraud_score_threshold_critical: float = 0.9
    model_version: str = "v1.0.0"

    # Feature flags
    enable_ml_scoring: bool = True
    enable_real_time_alerts: bool = True
    enable_export: bool = True

    # ── Notifications ────────────────────────────────────────────────────────
    sendgrid_api_key: str | None = None
    twilio_account_sid: str | None = None
    twilio_auth_token: str | None = None
    twilio_from_number: str | None = None

    @property
    def is_production(self) -> bool:
        return self.app_env == "production"

    # ── JWT key files: fail fast if missing ──────────────────────────────────
    def get_jwt_private_key(self) -> str:
        if not self.jwt_private_key_path.exists():
            raise FileNotFoundError(
                f"JWT private key not found at {self.jwt_private_key_path}. "
                "Run: python scripts/generate_keys.py"
            )
        return self.jwt_private_key_path.read_text()

    def get_jwt_public_key(self) -> str:
        if not self.jwt_public_key_path.exists():
            raise FileNotFoundError(
                f"JWT public key not found at {self.jwt_public_key_path}. "
                "Run: python scripts/generate_keys.py"
            )
        return self.jwt_public_key_path.read_text()

    def risk_level_for_score(self, score: float) -> str:
        if score >= self.fraud_score_threshold_critical:
            return "critical"
        if score >= self.fraud_score_threshold_high:
            return "high"
        if score >= self.fraud_score_threshold_medium:
            return "medium"
        return "low"

    def action_for_score(self, score: float) -> str:
        if score >= self.fraud_score_threshold_critical:
            return "block"
        if score >= self.fraud_score_threshold_high:
            return "review"
        return "allow"


@lru_cache
def get_settings() -> Settings:
    """Cached settings instance — safe to call anywhere."""
    return Settings()  # type: ignore[call-arg]
