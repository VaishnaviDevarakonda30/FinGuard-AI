"""
AuthService — business logic for registration, login, token rotation, and MFA.
Keeps all auth state mutations in one place, routers stay thin.
"""

from datetime import UTC, datetime
from uuid import UUID

import structlog
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.core.exceptions import (
    BadRequestException,
    ConflictException,
    MFARequiredException,
    UnauthorizedException,
)
from app.core.jwt import (
    create_access_token,
    create_refresh_hint_token,
    decode_refresh_hint_token,
    extract_user_id,
)
from app.core.mfa import generate_mfa_secret, get_qr_code_base64, get_totp_uri, verify_totp
from app.core.security import (
    generate_secure_token,
    hash_password,
    hash_token,
    verify_password,
)
from app.models.user import User
from app.schemas.auth import (
    LoginResponse,
    MFASetupResponse,
    MFAVerifyResponse,
    RegisterRequest,
    RegisterResponse,
    TokenResponse,
    UserProfileResponse,
)

log = structlog.get_logger(__name__)
settings = get_settings()


def _token_pair(user: User) -> tuple[str, str, str]:
    """
    Return (access_token, refresh_token_plain, refresh_hint_jwt).
    Caller is responsible for persisting the hashed refresh token.
    """
    access = create_access_token(user.id, user.role)
    refresh_plain = generate_secure_token(48)
    hint = create_refresh_hint_token(user.id)
    return access, refresh_plain, hint


class AuthService:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    # ── Registration ──────────────────────────────────────────────────────────

    async def register(self, payload: RegisterRequest) -> RegisterResponse:
        existing = await self.db.execute(
            select(User).where(User.email == payload.email)
        )
        if existing.scalar_one_or_none():
            raise ConflictException(f"Email '{payload.email}' is already registered")

        user = User(
            email=payload.email,
            password_hash=hash_password(payload.password),
            full_name=payload.full_name,
            phone_number=payload.phone_number,
            role="user",
        )
        self.db.add(user)
        await self.db.flush()   # get generated id without committing

        log.info("user_registered", user_id=str(user.id), email=user.email)
        return RegisterResponse(
            id=str(user.id),
            email=user.email,
            full_name=user.full_name,
            role=user.role,
        )

    # ── Login ─────────────────────────────────────────────────────────────────

    async def login(self, email: str, password: str) -> LoginResponse:
        result = await self.db.execute(select(User).where(User.email == email))
        user: User | None = result.scalar_one_or_none()

        # Constant-time path — always call verify_password to resist timing attacks
        dummy_hash = "$2b$12$placeholderHashToPreventTimingAttacks000000000000000000"
        if user is None:
            verify_password(password, dummy_hash)
            raise UnauthorizedException("Invalid email or password")

        if not verify_password(password, user.password_hash):
            raise UnauthorizedException("Invalid email or password")

        if not user.is_active:
            raise UnauthorizedException("Account is disabled")

        # Update last login
        user.last_login_at = datetime.now(UTC)
        await self.db.flush()

        # MFA is enabled → return a temporary MFA token instead of full tokens
        if user.mfa_enabled:
            mfa_token = create_access_token(
                user.id,
                user.role,
                extra_claims={"type": "mfa_pending", "mfa_required": True},
            )
            log.info("login_mfa_required", user_id=str(user.id))
            return LoginResponse(
                access_token="",
                refresh_token="",
                expires_in=0,
                mfa_required=True,
                mfa_token=mfa_token,
            )

        access, refresh_plain, hint = _token_pair(user)
        user.refresh_token_hash = hash_token(refresh_plain)
        await self.db.flush()

        log.info("login_success", user_id=str(user.id))
        return LoginResponse(
            access_token=access,
            refresh_token=f"{hint}.{refresh_plain}",  # compound: hint.opaque
            token_type="bearer",
            expires_in=settings.access_token_expire_minutes * 60,
        )

    # ── Token Refresh ─────────────────────────────────────────────────────────

    async def refresh_tokens(self, refresh_hint: str, refresh_token_plain: str) -> TokenResponse:
        payload = decode_refresh_hint_token(refresh_hint)
        user_id: UUID = extract_user_id(payload)

        result = await self.db.execute(select(User).where(User.id == user_id))
        user: User | None = result.scalar_one_or_none()

        if user is None or not user.is_active:
            raise UnauthorizedException("Invalid refresh token")

        stored_hash = user.refresh_token_hash
        if stored_hash is None or stored_hash != hash_token(refresh_token_plain):
            # Possible token reuse — invalidate all sessions
            user.refresh_token_hash = None
            await self.db.flush()
            log.warning("refresh_token_reuse_detected", user_id=str(user_id))
            raise UnauthorizedException("Refresh token is invalid or has been reused")

        # Rotate: issue new pair
        access, new_refresh_plain, new_hint = _token_pair(user)
        user.refresh_token_hash = hash_token(new_refresh_plain)
        await self.db.flush()

        return TokenResponse(
            access_token=access,
            refresh_token=f"{new_hint}.{new_refresh_plain}",
            token_type="bearer",
            expires_in=settings.access_token_expire_minutes * 60,
        )

    # ── Logout ────────────────────────────────────────────────────────────────

    async def logout(self, user: User) -> None:
        user.refresh_token_hash = None
        await self.db.flush()
        log.info("logout", user_id=str(user.id))

    # ── MFA Setup ─────────────────────────────────────────────────────────────

    async def setup_mfa(self, user: User) -> MFASetupResponse:
        if user.mfa_enabled:
            raise BadRequestException("MFA is already enabled for this account")

        secret = generate_mfa_secret()
        user.mfa_secret = secret   # stored un-encrypted; encrypt with KMS in prod
        await self.db.flush()

        return MFASetupResponse(
            secret=secret,
            qr_code=get_qr_code_base64(secret, user.email),
            provisioning_uri=get_totp_uri(secret, user.email),
        )

    async def confirm_mfa_setup(self, user: User, code: str) -> None:
        """Verify the first TOTP code after setup to confirm the device is synced."""
        if not user.mfa_secret:
            raise BadRequestException("MFA setup has not been initiated")
        if not verify_totp(user.mfa_secret, code):
            raise BadRequestException("Invalid TOTP code")

        user.mfa_enabled = True
        await self.db.flush()
        log.info("mfa_enabled", user_id=str(user.id))

    async def disable_mfa(self, user: User, code: str) -> None:
        if not user.mfa_enabled or not user.mfa_secret:
            raise BadRequestException("MFA is not enabled")
        if not verify_totp(user.mfa_secret, code):
            raise UnauthorizedException("Invalid TOTP code")

        user.mfa_enabled = False
        user.mfa_secret = None
        await self.db.flush()
        log.info("mfa_disabled", user_id=str(user.id))

    # ── MFA Verify (during login flow) ────────────────────────────────────────

    async def verify_mfa_login(self, mfa_token: str, code: str) -> MFAVerifyResponse:
        """
        Exchange a pending MFA token + TOTP code for full access/refresh tokens.
        The mfa_token is a short-lived JWT with type=mfa_pending.
        """
        from app.core.jwt import decode_access_token

        try:
            payload = decode_access_token(mfa_token)
        except Exception as exc:
            raise UnauthorizedException("Invalid or expired MFA session") from exc

        if payload.get("mfa_required") is not True:
            raise UnauthorizedException("This token is not an MFA pending token")

        user_id = extract_user_id(payload)
        result = await self.db.execute(select(User).where(User.id == user_id))
        user: User | None = result.scalar_one_or_none()

        if user is None or not user.mfa_enabled or not user.mfa_secret:
            raise UnauthorizedException("MFA verification failed")

        if not verify_totp(user.mfa_secret, code):
            raise UnauthorizedException("Invalid TOTP code")

        access, refresh_plain, hint = _token_pair(user)
        user.refresh_token_hash = hash_token(refresh_plain)
        await self.db.flush()

        log.info("mfa_login_success", user_id=str(user.id))
        return MFAVerifyResponse(
            access_token=access,
            refresh_token=f"{hint}.{refresh_plain}",
            token_type="bearer",
            expires_in=settings.access_token_expire_minutes * 60,
        )

    # ── Password change ────────────────────────────────────────────────────────

    async def change_password(
        self, user: User, current_password: str, new_password: str
    ) -> None:
        if not verify_password(current_password, user.password_hash):
            raise UnauthorizedException("Current password is incorrect")

        user.password_hash = hash_password(new_password)
        user.password_changed_at = datetime.now(UTC)
        user.refresh_token_hash = None   # invalidate all sessions
        await self.db.flush()
        log.info("password_changed", user_id=str(user.id))
