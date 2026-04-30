from __future__ import annotations

import pytest
from httpx import AsyncClient


async def test_login_success(client: AsyncClient):
    r = await client.post("/api/auth/login", json={"email": "admin@example.com", "password": "TestPass123!"})
    assert r.status_code == 200
    body = r.json()
    assert "access_token" in body
    assert body["access_token"]


async def test_login_wrong_password(client: AsyncClient):
    r = await client.post("/api/auth/login", json={"email": "admin@example.com", "password": "wrong"})
    assert r.status_code == 401


async def test_login_wrong_email(client: AsyncClient):
    r = await client.post("/api/auth/login", json={"email": "notauser@example.com", "password": "TestPass123!"})
    assert r.status_code == 401


async def test_me_authenticated(client: AsyncClient, auth_headers: dict):
    r = await client.get("/api/auth/me", headers=auth_headers)
    assert r.status_code == 200
    assert r.json()["email"] == "admin@example.com"


async def test_me_unauthenticated(client: AsyncClient):
    r = await client.get("/api/auth/me")
    assert r.status_code == 401


async def test_logout(client: AsyncClient, auth_headers: dict):
    r = await client.post("/api/auth/logout", headers=auth_headers)
    assert r.status_code == 200
    assert r.json()["detail"] == "Logged out"


async def test_health(client: AsyncClient):
    r = await client.get("/api/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"
