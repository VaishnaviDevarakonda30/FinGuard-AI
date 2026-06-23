"""
JWT service — issue, decode, and rotate RS256 tokens.

Access token  : short-lived (15 min), signed with private key
Refresh token : long-lived (7 days), opaque random string stored hashed in DB
"""

from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

from jose import JWTError, jwt

from app.config import get_settings
from app.core.exceptions import UnauthorizedException

settings = get_settings()

# Token type literals embedded in every JWT claim
_ACCESS = "access"
_REFRESH_HINT = "refresh_hint"  # lightweight JWT used only to carry user_id during refresh


def _now() -> datetime:
    return datetime.now(UTC)


def _private_key() -> str:
    return settings.get_jwt_private_key()


def _public_key() -> str:
    return settings.get_jwt_public_key()


# ── Token creation ────────────────────────────────────────────────────────────

def create_access_token(user_id: UUID, role: str, extra_claims: dict[str, Any] | None = None) -> str:
    """
    Mint a short-lived RS256 access token.

    Claims:
      sub  — user UUID (string)
      role — RBAC role
      type — "access"
      iat  — issued-at
      exp  — expiry
    """
    now = _now()
    payload: dict[str, Any] = {
        "sub": str(user_id),
        "role": role,
        "type": _ACCESS,
        "iat": now,
        "exp": now + timedelta(minutes=settings.access_token_expire_minutes),
    }
    if extra_claims:
        payload.update(extra_claims)

    return jwt.encode(payload, _private_key(), algorithm=settings.jwt_algorithm)


def create_refresh_hint_token(user_id: UUID) -> str:
    """
    Mint a lightweight JWT that accompanies the opaque refresh token.
    It carries only user_id so the server can look up the user quickly
    without exposing session data.
    """
    now = _now()
    payload: dict[str, Any] = {
        "sub": str(user_id),
        "type": _REFRESH_HINT,
        "iat": now,
        "exp": now + timedelta(days=settings.refresh_token_expire_days),
    }
    return jwt.encode(payload, _private_key(), algorithm=settings.jwt_algorithm)


# ── Token decoding ────────────────────────────────────────────────────────────

def decode_access_token(token: str) -> dict[str, Any]:
    """
    Decode and validate an access token.
    Raises UnauthorizedException on any failure.
    """
    try:
        payload = jwt.decode(token, _public_key(), algorithms=[settings.jwt_algorithm])
    except JWTError as exc:
        raise UnauthorizedException("Invalid or expired access token") from exc

    if payload.get("type") != _ACCESS:
        raise UnauthorizedException("Token type mismatch")

    return payload


def decode_refresh_hint_token(token: str) -> dict[str, Any]:
    """Decode the refresh-hint JWT (does not validate the opaque refresh token itself)."""
    try:
        payload = jwt.decode(token, _public_key(), algorithms=[settings.jwt_algorithm])
    except JWTError as exc:
        raise UnauthorizedException("Invalid or expired refresh token") from exc

    if payload.get("type") != _REFRESH_HINT:
        raise UnauthorizedException("Token type mismatch")

    return payload


def extract_user_id(payload: dict[str, Any]) -> UUID:
    try:
        return UUID(payload["sub"])
    except (KeyError, ValueError) as exc:
        raise UnauthorizedException("Malformed token subject") from exc
