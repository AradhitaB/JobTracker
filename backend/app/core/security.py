"""Security utilities: JWT, bcrypt, and Fernet encryption."""
from __future__ import annotations

from datetime import UTC, datetime, timedelta

import bcrypt
from cryptography.fernet import Fernet, InvalidToken
from jose import JWTError, jwt

from app.config import settings
from app.core.exceptions import CredentialsError


# ── Password hashing ──────────────────────────────────────────────────────────

def hash_password(plain: str) -> str:
    return bcrypt.hashpw(plain.encode(), bcrypt.gensalt()).decode()


def verify_password(plain: str, hashed: str) -> bool:
    return bcrypt.checkpw(plain.encode(), hashed.encode())


# ── JWT tokens ────────────────────────────────────────────────────────────────

def create_access_token(subject: str) -> str:
    expire = datetime.now(UTC) + timedelta(minutes=settings.jwt_access_token_expire_minutes)
    payload = {"sub": subject, "exp": expire, "type": "access"}
    return jwt.encode(payload, settings.jwt_private_key, algorithm=settings.jwt_algorithm)


def create_refresh_token(subject: str) -> str:
    expire = datetime.now(UTC) + timedelta(days=settings.jwt_refresh_token_expire_days)
    payload = {"sub": subject, "exp": expire, "type": "refresh"}
    return jwt.encode(payload, settings.jwt_private_key, algorithm=settings.jwt_algorithm)


def decode_token(token: str, expected_type: str = "access") -> str:
    """Decode and validate a JWT; return the subject (user email)."""
    try:
        payload = jwt.decode(token, settings.jwt_public_key, algorithms=[settings.jwt_algorithm])
    except JWTError as exc:
        raise CredentialsError("Invalid or expired token") from exc

    if payload.get("type") != expected_type:
        raise CredentialsError("Invalid token type")

    subject: str | None = payload.get("sub")
    if subject is None:
        raise CredentialsError("Token missing subject")
    return subject


# ── Fernet encryption (for email credentials at rest) ─────────────────────────

_fernet: Fernet | None = None


def _get_fernet() -> Fernet:
    global _fernet
    if _fernet is None:
        key = settings.secret_key.encode()
        # Fernet requires exactly 32 url-safe base64 bytes; if the provided key
        # isn't already in Fernet format, derive one deterministically.
        try:
            _fernet = Fernet(key)
        except Exception:
            import base64
            import hashlib
            derived = base64.urlsafe_b64encode(hashlib.sha256(key).digest())
            _fernet = Fernet(derived)
    return _fernet


def encrypt_secret(plaintext: str) -> str:
    """Encrypt a string secret; returns URL-safe base64 ciphertext."""
    return _get_fernet().encrypt(plaintext.encode()).decode()


def decrypt_secret(ciphertext: str) -> str:
    """Decrypt a Fernet-encrypted string; raises CredentialsError on failure."""
    try:
        return _get_fernet().decrypt(ciphertext.encode()).decode()
    except InvalidToken as exc:
        raise CredentialsError("Failed to decrypt secret — key mismatch or tampered data") from exc
