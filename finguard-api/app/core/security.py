"""
Low-level security primitives:
  - Password hashing / verification (bcrypt)
  - AES-256-GCM field-level encryption for PII (account numbers)
  - Secure token generation
"""

import base64
import hashlib
import os
import secrets

from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from passlib.context import CryptContext

from app.config import get_settings

settings = get_settings()

# ── Password hashing ──────────────────────────────────────────────────────────

_pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto", bcrypt__rounds=12)


def hash_password(plain: str) -> str:
    """Return a bcrypt hash of *plain*."""
    return _pwd_context.hash(plain)


def verify_password(plain: str, hashed: str) -> bool:
    """Return True if *plain* matches *hashed*."""
    return _pwd_context.verify(plain, hashed)


# ── Refresh-token hashing (SHA-256, not bcrypt — speed matters here) ──────────

def hash_token(token: str) -> str:
    """One-way SHA-256 hash for storing refresh tokens."""
    return hashlib.sha256(token.encode()).hexdigest()


def generate_secure_token(nbytes: int = 32) -> str:
    """Generate a URL-safe random token (used for refresh tokens)."""
    return secrets.token_urlsafe(nbytes)


# ── AES-256-GCM field-level encryption ───────────────────────────────────────
# Key is derived from SECRET_KEY so no separate key management needed for dev.
# In production, replace _get_aes_key() with AWS KMS / Vault data key.

def _get_aes_key() -> bytes:
    """Derive a 32-byte AES key from the application secret key."""
    return hashlib.sha256(settings.secret_key.encode()).digest()


def encrypt_field(plaintext: str) -> str:
    """
    Encrypt *plaintext* with AES-256-GCM.
    Returns base64(nonce || ciphertext) suitable for storing in a VARCHAR.
    """
    aesgcm = AESGCM(_get_aes_key())
    nonce = os.urandom(12)  # 96-bit nonce recommended for GCM
    ct = aesgcm.encrypt(nonce, plaintext.encode(), None)
    return base64.b64encode(nonce + ct).decode()


def decrypt_field(encoded: str) -> str:
    """Decrypt a value produced by *encrypt_field*."""
    raw = base64.b64decode(encoded.encode())
    nonce, ct = raw[:12], raw[12:]
    aesgcm = AESGCM(_get_aes_key())
    return aesgcm.decrypt(nonce, ct, None).decode()
