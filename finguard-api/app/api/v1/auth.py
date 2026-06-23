"""
Authentication router — /api/v1/auth/*

All routes are public except those that require a valid access token
(logout, profile, MFA management, password change).
"""

from typing import Annotated

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.dependencies import CurrentUser
from app.db.base import get_db
from app.schemas.auth import (
    ChangePasswordRequest,
    LoginRequest,
    LoginResponse,
    MFASetupResponse,
    MFAVerifyRequest,
    MFAVerifyResponse,
    RefreshRequest,
    RegisterRequest,
    RegisterResponse,
    TokenResponse,
    UserProfileResponse,
)
from app.services.auth_service import AuthService

router = APIRouter(prefix="/auth", tags=["Authentication"])

DB = Annotated[AsyncSession, Depends(get_db)]


# ── Public ────────────────────────────────────────────────────────────────────

@router.post(
    "/register",
    response_model=RegisterResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Register a new user account",
)
async def register(payload: RegisterRequest, db: DB) -> RegisterResponse:
    return await AuthService(db).register(payload)


@router.post(
    "/login",
    response_model=LoginResponse,
    summary="Authenticate and receive JWT tokens",
)
async def login(payload: LoginRequest, db: DB) -> LoginResponse:
    return await AuthService(db).login(payload.email, payload.password)


@router.post(
    "/refresh",
    response_model=TokenResponse,
    summary="Rotate access + refresh token pair",
)
async def refresh(payload: RefreshRequest, db: DB) -> TokenResponse:
    """
    The client stores the hint JWT and opaque random token separately
    (refresh_hint and refresh_token fields). We pass them directly.
    """
    return await AuthService(db).refresh_tokens(payload.refresh_hint, payload.refresh_token)


@router.post(
    "/mfa/verify",
    response_model=MFAVerifyResponse,
    summary="Complete MFA step to obtain full tokens",
)
async def verify_mfa(payload: MFAVerifyRequest, db: DB, mfa_token: str) -> MFAVerifyResponse:
    """
    Called after /login when mfa_required=true.
    Pass the mfa_token from the login response in the query param.
    """
    return await AuthService(db).verify_mfa_login(mfa_token, payload.code)


# ── Protected ─────────────────────────────────────────────────────────────────

@router.post(
    "/logout",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Invalidate the current session",
)
async def logout(current_user: CurrentUser, db: DB) -> None:
    await AuthService(db).logout(current_user)


@router.get(
    "/me",
    response_model=UserProfileResponse,
    summary="Get current user profile",
)
async def get_profile(current_user: CurrentUser) -> UserProfileResponse:
    return UserProfileResponse(
        id=str(current_user.id),
        email=current_user.email,
        full_name=current_user.full_name,
        phone_number=current_user.phone_number,
        role=current_user.role,
        mfa_enabled=current_user.mfa_enabled,
        is_verified=current_user.is_verified,
    )


@router.post(
    "/mfa/setup",
    response_model=MFASetupResponse,
    summary="Initiate TOTP MFA setup — returns QR code",
)
async def setup_mfa(current_user: CurrentUser, db: DB) -> MFASetupResponse:
    return await AuthService(db).setup_mfa(current_user)


@router.post(
    "/mfa/confirm",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Confirm MFA setup with first TOTP code",
)
async def confirm_mfa(
    payload: MFAVerifyRequest, current_user: CurrentUser, db: DB
) -> None:
    await AuthService(db).confirm_mfa_setup(current_user, payload.code)


@router.delete(
    "/mfa/disable",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Disable MFA (requires current TOTP code)",
)
async def disable_mfa(
    payload: MFAVerifyRequest, current_user: CurrentUser, db: DB
) -> None:
    await AuthService(db).disable_mfa(current_user, payload.code)


@router.post(
    "/change-password",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Change password (invalidates all sessions)",
)
async def change_password(
    payload: ChangePasswordRequest, current_user: CurrentUser, db: DB
) -> None:
    await AuthService(db).change_password(
        current_user, payload.current_password, payload.new_password
    )
