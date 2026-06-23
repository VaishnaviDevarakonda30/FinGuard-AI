"""
Domain exception hierarchy.
All exceptions map to HTTP status codes in the global exception handler (main.py).
"""


class FinGuardException(Exception):
    """Base for all application exceptions."""

    def __init__(self, message: str = "An error occurred") -> None:
        self.message = message
        super().__init__(message)


# ── 400 ───────────────────────────────────────────────────────────────────────
class BadRequestException(FinGuardException):
    """Malformed request or invalid input that isn't a validation error."""


# ── 401 ───────────────────────────────────────────────────────────────────────
class UnauthorizedException(FinGuardException):
    """Missing, invalid, or expired credentials."""


class MFARequiredException(FinGuardException):
    """MFA verification step required before proceeding."""


# ── 403 ───────────────────────────────────────────────────────────────────────
class ForbiddenException(FinGuardException):
    """Authenticated but not authorized for this action."""


# ── 404 ───────────────────────────────────────────────────────────────────────
class NotFoundException(FinGuardException):
    """Requested resource does not exist."""


# ── 409 ───────────────────────────────────────────────────────────────────────
class ConflictException(FinGuardException):
    """Resource already exists or state conflict."""


# ── 422 ───────────────────────────────────────────────────────────────────────
class UnprocessableException(FinGuardException):
    """Business rule violation (distinct from schema validation)."""


# ── 429 ───────────────────────────────────────────────────────────────────────
class RateLimitException(FinGuardException):
    """Too many requests."""


# ── 503 ───────────────────────────────────────────────────────────────────────
class ServiceUnavailableException(FinGuardException):
    """Downstream dependency is unavailable."""
