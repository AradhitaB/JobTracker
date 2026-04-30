from __future__ import annotations

import pytest
from httpx import AsyncClient


CONTACT_PAYLOAD = {
    "name": "Jane Recruiter",
    "email": "jane@acme.example.com",
    "title": "Senior Recruiter",
    "linkedin_url": "https://linkedin.com/in/jane",
    "outreach_status": "not_contacted",
}


async def _create_contact(client: AsyncClient, headers: dict, **overrides) -> dict:
    payload = {**CONTACT_PAYLOAD, **overrides}
    r = await client.post("/api/contacts", json=payload, headers=headers)
    assert r.status_code == 201, r.text
    return r.json()


# ---------------------------------------------------------------------------
# Create
# ---------------------------------------------------------------------------

async def test_create_contact(client: AsyncClient, auth_headers: dict):
    r = await client.post("/api/contacts", json=CONTACT_PAYLOAD, headers=auth_headers)
    assert r.status_code == 201
    body = r.json()
    assert body["name"] == "Jane Recruiter"
    assert body["outreach_status"] == "not_contacted"
    assert "id" in body


async def test_create_contact_minimal(client: AsyncClient, auth_headers: dict):
    r = await client.post("/api/contacts", json={"name": "Bob"}, headers=auth_headers)
    assert r.status_code == 201
    assert r.json()["name"] == "Bob"
    assert r.json()["email"] is None


async def test_create_contact_invalid_outreach_status(client: AsyncClient, auth_headers: dict):
    r = await client.post(
        "/api/contacts",
        json={"name": "X", "outreach_status": "invalid_status"},
        headers=auth_headers,
    )
    assert r.status_code == 422


async def test_create_contact_unauthenticated(client: AsyncClient):
    r = await client.post("/api/contacts", json=CONTACT_PAYLOAD)
    assert r.status_code == 401


# ---------------------------------------------------------------------------
# List
# ---------------------------------------------------------------------------

async def test_list_contacts_empty(client: AsyncClient, auth_headers: dict):
    r = await client.get("/api/contacts", headers=auth_headers)
    assert r.status_code == 200
    assert r.json() == []


async def test_list_contacts(client: AsyncClient, auth_headers: dict):
    await _create_contact(client, auth_headers, name="Alice")
    await _create_contact(client, auth_headers, name="Bob")

    r = await client.get("/api/contacts", headers=auth_headers)
    assert r.status_code == 200
    names = [c["name"] for c in r.json()]
    assert "Alice" in names
    assert "Bob" in names


# ---------------------------------------------------------------------------
# Get
# ---------------------------------------------------------------------------

async def test_get_contact(client: AsyncClient, auth_headers: dict):
    contact = await _create_contact(client, auth_headers)
    r = await client.get(f"/api/contacts/{contact['id']}", headers=auth_headers)
    assert r.status_code == 200
    assert r.json()["id"] == contact["id"]


async def test_get_contact_not_found(client: AsyncClient, auth_headers: dict):
    r = await client.get("/api/contacts/nonexistent-id", headers=auth_headers)
    assert r.status_code == 404


# ---------------------------------------------------------------------------
# Update
# ---------------------------------------------------------------------------

async def test_update_contact(client: AsyncClient, auth_headers: dict):
    contact = await _create_contact(client, auth_headers)
    r = await client.patch(
        f"/api/contacts/{contact['id']}",
        json={"title": "Head of Talent", "outreach_status": "messaged"},
        headers=auth_headers,
    )
    assert r.status_code == 200
    body = r.json()
    assert body["title"] == "Head of Talent"
    assert body["outreach_status"] == "messaged"
    assert body["name"] == "Jane Recruiter"  # unchanged


async def test_update_contact_not_found(client: AsyncClient, auth_headers: dict):
    r = await client.patch("/api/contacts/nonexistent-id", json={"name": "X"}, headers=auth_headers)
    assert r.status_code == 404


# ---------------------------------------------------------------------------
# Delete
# ---------------------------------------------------------------------------

async def test_delete_contact(client: AsyncClient, auth_headers: dict):
    contact = await _create_contact(client, auth_headers)
    r = await client.delete(f"/api/contacts/{contact['id']}", headers=auth_headers)
    assert r.status_code == 204

    r = await client.get(f"/api/contacts/{contact['id']}", headers=auth_headers)
    assert r.status_code == 404


# ---------------------------------------------------------------------------
# Outreach status shortcut
# ---------------------------------------------------------------------------

async def test_update_outreach_status(client: AsyncClient, auth_headers: dict):
    contact = await _create_contact(client, auth_headers)
    r = await client.patch(
        f"/api/contacts/{contact['id']}/outreach-status",
        json={"outreach_status": "replied"},
        headers=auth_headers,
    )
    assert r.status_code == 200
    assert r.json()["outreach_status"] == "replied"


async def test_update_outreach_status_invalid(client: AsyncClient, auth_headers: dict):
    contact = await _create_contact(client, auth_headers)
    r = await client.patch(
        f"/api/contacts/{contact['id']}/outreach-status",
        json={"outreach_status": "not_a_real_status"},
        headers=auth_headers,
    )
    assert r.status_code == 422
