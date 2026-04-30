"""Shared fixtures for the JobTracker test suite.

Uses a file-based SQLite test database so that session-scoped setup
(table creation, admin user bootstrap) and function-scoped cleanup
(per-test data wipe) can share the same SQLAlchemy engine without
fighting over event loops.
"""
from __future__ import annotations

import asyncio
import os
from pathlib import Path

# Resolve the repo root (backend/tests/../../ = project root) so that the JWT
# key paths work regardless of which directory pytest is invoked from.
_REPO_ROOT = Path(__file__).parent.parent.parent

# Must be set before any app module is imported so that Settings() picks them up.
os.environ.setdefault("ADMIN_EMAIL", "admin@example.com")
os.environ.setdefault("ADMIN_PASSWORD", "TestPass123!")
os.environ.setdefault("SECRET_KEY", "test-secret-key-for-testing-only-xxxxxxxxxxxxxx")
os.environ.setdefault("DATABASE_URL", "sqlite+aiosqlite:///./test_jobtracker.db")
os.environ.setdefault("JWT_PRIVATE_KEY_PATH", str(_REPO_ROOT / "keys" / "private.pem"))
os.environ.setdefault("JWT_PUBLIC_KEY_PATH", str(_REPO_ROOT / "keys" / "public.pem"))

import pytest
from httpx import ASGITransport, AsyncClient

from app.core.database import AsyncSessionLocal, engine
from app.main import app
from app.models import Base
from app.services.auth_service import ensure_admin_user

ADMIN_EMAIL = "admin@example.com"
ADMIN_PASSWORD = "TestPass123!"


# ---------------------------------------------------------------------------
# Session-scoped DB setup / teardown (sync wrapper avoids event-loop conflicts
# between pytest-asyncio's session loop and asyncio.run()).
# ---------------------------------------------------------------------------

@pytest.fixture(scope="session", autouse=True)
def setup_test_db():
    async def _create():
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        async with AsyncSessionLocal() as session:
            await ensure_admin_user(session)

    async def _drop():
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.drop_all)
        await engine.dispose()

    asyncio.run(_create())
    yield
    asyncio.run(_drop())

    try:
        os.unlink("./test_jobtracker.db")
    except FileNotFoundError:
        pass


# ---------------------------------------------------------------------------
# Per-test data cleanup — keeps the users table so the admin account survives.
# ---------------------------------------------------------------------------

@pytest.fixture(autouse=True)
async def clean_tables():
    yield
    async with AsyncSessionLocal() as session:
        for table in reversed(Base.metadata.sorted_tables):
            if table.name != "users":
                await session.execute(table.delete())
        await session.commit()


# ---------------------------------------------------------------------------
# HTTP client and auth helpers
# ---------------------------------------------------------------------------

@pytest.fixture
async def client():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        yield c


@pytest.fixture
async def auth_headers(client: AsyncClient) -> dict[str, str]:
    r = await client.post("/api/auth/login", json={"email": ADMIN_EMAIL, "password": ADMIN_PASSWORD})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}
