"""
TOTP-based Multi-Factor Authentication (RFC 6238).

Uses pyotp for TOTP generation/verification and qrcode to produce
a provisioning URI image for authenticator apps (Google Authenticator,
Authy, etc.).
"""

import base64
import io

import pyotp
import qrcode

from app.config import get_settings

settings = get_settings()


def generate_mfa_secret() -> str:
    """Generate a new random base32 TOTP secret."""
    return pyotp.random_base32()


def get_totp_uri(secret: str, email: str) -> str:
    """
    Return the otpauth:// provisioning URI for QR code generation.
    Compatible with Google Authenticator, Authy, etc.
    """
    totp = pyotp.TOTP(secret)
    return totp.provisioning_uri(name=email, issuer_name=settings.mfa_issuer)


def get_qr_code_base64(secret: str, email: str) -> str:
    """
    Generate a QR code PNG for the provisioning URI and return it
    as a base64-encoded data URI suitable for embedding in JSON.
    """
    uri = get_totp_uri(secret, email)
    img = qrcode.make(uri)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    b64 = base64.b64encode(buf.getvalue()).decode()
    return f"data:image/png;base64,{b64}"


def verify_totp(secret: str, code: str, valid_window: int = 1) -> bool:
    """
    Verify a 6-digit TOTP code.

    valid_window=1 allows one time-step before/after the current window
    to account for clock drift on user devices.
    """
    totp = pyotp.TOTP(secret)
    return totp.verify(code, valid_window=valid_window)
