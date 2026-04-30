from __future__ import annotations

import pytest
from httpx import AsyncClient


COMPANY_PAYLOAD = {
    "name": "Acme Corp",
    "industry": "Technology",
    "website": "https://acme.example.com",
    "notes": "Dream employer",
}


async def _create_company(client: AsyncClient, headers: dict, **overrides) -> dict:
    payload = {**COMPANY_PAYLOAD, **overrides}
    r = await client.post("/api/companies", json=payload, headers=headers)
    assert r.status_code == 201, r.text
    return r.json()


# ---------------------------------------------------------------------------
# Create
# ---------------------------------------------------------------------------

async def test_create_company(client: AsyncClient, auth_headers: dict):
    r = await client.post("/api/companies", json=COMPANY_PAYLOAD, headers=auth_headers)
    assert r.status_code == 201
    body = r.json()
    assert body["name"] == "Acme Corp"
    assert body["industry"] == "Technology"
    assert "id" in body


async def test_create_company_minimal(client: AsyncClient, auth_headers: dict):
    r = await client.post("/api/companies", json={"name": "Startup Inc"}, headers=auth_headers)
    assert r.status_code == 201
    assert r.json()["name"] == "Startup Inc"
    assert r.json()["industry"] is None


async def test_create_company_unauthenticated(client: AsyncClient):
    r = await client.post("/api/companies", json=COMPANY_PAYLOAD)
    assert r.status_code == 401


# ---------------------------------------------------------------------------
# List
# ---------------------------------------------------------------------------

async def test_list_companies_empty(client: AsyncClient, auth_headers: dict):
    r = await client.get("/api/companies", headers=auth_headers)
    assert r.status_code == 200
    assert r.json() == []


async def test_list_companies(client: AsyncClient, auth_headers: dict):
    await _create_company(client, auth_headers, name="Alpha")
    await _create_company(client, auth_headers, name="Beta")

    r = await client.get("/api/companies", headers=auth_headers)
    assert r.status_code == 200
    names = [c["name"] for c in r.json()]
    assert "Alpha" in names
    assert "Beta" in names


async def test_list_companies_sorted_by_name(client: AsyncClient, auth_headers: dict):
    await _create_company(client, auth_headers, name="Zeta")
    await _create_company(client, auth_headers, name="Alpha")

    r = await client.get("/api/companies", headers=auth_headers)
    names = [c["name"] for c in r.json()]
    assert names == sorted(names)


# ---------------------------------------------------------------------------
# Get
# ---------------------------------------------------------------------------

async def test_get_company(client: AsyncClient, auth_headers: dict):
    company = await _create_company(client, auth_headers)
    r = await client.get(f"/api/companies/{company['id']}", headers=auth_headers)
    assert r.status_code == 200
    assert r.json()["id"] == company["id"]
    assert r.json()["name"] == "Acme Corp"


async def test_get_company_not_found(client: AsyncClient, auth_headers: dict):
    r = await client.get("/api/companies/nonexistent-id", headers=auth_headers)
    assert r.status_code == 404


# ---------------------------------------------------------------------------
# Update
# ---------------------------------------------------------------------------

async def test_update_company(client: AsyncClient, auth_headers: dict):
    company = await _create_company(client, auth_headers)
    r = await client.patch(
        f"/api/companies/{company['id']}",
        json={"industry": "Fintech", "notes": "Updated notes"},
        headers=auth_headers,
    )
    assert r.status_code == 200
    body = r.json()
    assert body["industry"] == "Fintech"
    assert body["notes"] == "Updated notes"
    assert body["name"] == "Acme Corp"  # unchanged


async def test_update_company_not_found(client: AsyncClient, auth_headers: dict):
    r = await client.patch("/api/companies/nonexistent-id", json={"name": "X"}, headers=auth_headers)
    assert r.status_code == 404
