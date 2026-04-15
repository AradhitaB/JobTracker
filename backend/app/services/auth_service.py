"""Single-user auth service.

The single user is bootstrapped from ADMIN_EMAIL + ADMIN_PASSWORD in .env.
On startup, if no user exists, one is created automatically.
"""
from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.core.exceptions import CredentialsError
from app.core.security import create_access_token, create_refresh_token, hash_password, verify_password
from app.models.user import User


async def ensure_admin_user(db: AsyncSession) -> None:
    """Create the admin user if it doesn't already exist (called at startup)."""
    result = await db.execute(select(User).where(User.email == settings.admin_email))
    user = result.scalar_one_or_none()
    if user is None:
        user = User(
            email=settings.admin_email,
            hashed_password=hash_password(settings.admin_password),
        )
        db.add(user)
        await db.commit()


async def login(email: str, password: str, db: AsyncSession) -> tuple[str, str]:
    """Verify credentials; return (access_token, refresh_token).

    Only the single admin account is accepted. Email comparison is
    case-insensitive; password is verified with bcrypt.
    """
    if email.lower() != settings.admin_email.lower():
        raise CredentialsError("Invalid credentials")

    result = await db.execute(select(User).where(User.email == settings.admin_email))
    user = result.scalar_one_or_none()
    if user is None or not verify_password(password, user.hashed_password):
        raise CredentialsError("Invalid credentials")

    access_token = create_access_token(user.email)
    refresh_token = create_refresh_token(user.email)
    return access_token, refresh_token


async def get_user_by_email(email: str, db: AsyncSession) -> User | None:
    result = await db.execute(select(User).where(User.email == email))
    return result.scalar_one_or_none()
