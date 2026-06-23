"""
FastAPI dependency functions for auth, RBAC, and current-user injection.
"""

from typing import Annotated
from uuid import UUID

from fastapi import Depends, Security
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ForbiddenException, UnauthorizedException
from app.core.jwt import decode_access_token, extract_user_id
from app.db.base import get_db
from app.models.user import User

_bearer = HTTPBearer(auto_error=False)


async def _get_token(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Security(_bearer)],
) -> str:
    """Extract the raw Bearer token from the Authorization header."""
    if not credentials or credentials.scheme.lower() != "bearer":
        raise UnauthorizedException("Missing or malformed Authorization header")
    return credentials.credentials


async def get_current_user(
    token: Annotated[str, Depends(_get_token)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> User:
    """
    Decode the JWT, look up the user in the DB.
    Raises UnauthorizedException for any token problem.
    Raises UnauthorizedException if the user is inactive.
    """
    payload = decode_access_token(token)
    user_id: UUID = extract_user_id(payload)

    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()

    if user is None:
        raise UnauthorizedException("User not found")
    if not user.is_active:
        raise UnauthorizedException("Account is disabled")

    return user


# Convenience alias
CurrentUser = Annotated[User, Depends(get_current_user)]


def require_roles(*roles: str):
    """
    Factory that returns a dependency asserting the current user
    has one of the allowed roles.

    Usage:
        @router.get("/admin", dependencies=[Depends(require_roles("admin"))])
    """

    async def _check(current_user: CurrentUser) -> User:
        if current_user.role not in roles:
            raise ForbiddenException(
                f"Role '{current_user.role}' is not permitted. Required: {list(roles)}"
            )
        return current_user

    return _check


# Pre-built role guards
require_admin = require_roles("admin")
require_analyst_or_admin = require_roles("analyst", "admin")


def get_current_active_user(current_user: CurrentUser) -> User:
    """Simple pass-through dependency for readability in route signatures."""
    return current_user
