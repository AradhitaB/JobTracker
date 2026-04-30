from __future__ import annotations

import pytest
from httpx import AsyncClient


JOB_PAYLOAD = {
    "role": "Software Engineer",
    "location": "New York, NY",
    "phase": "applied",
    "comp_min": 120000,
    "comp_max": 160000,
    "source": "manual",
}


async def _create_job(client: AsyncClient, headers: dict, **overrides) -> dict:
    payload = {**JOB_PAYLOAD, **overrides}
    r = await client.post("/api/jobs", json=payload, headers=headers)
    assert r.status_code == 201, r.text
    return r.json()


# ---------------------------------------------------------------------------
# Create
# ---------------------------------------------------------------------------

async def test_create_job(client: AsyncClient, auth_headers: dict):
    r = await client.post("/api/jobs", json=JOB_PAYLOAD, headers=auth_headers)
    assert r.status_code == 201
    body = r.json()
    assert body["role"] == "Software Engineer"
    assert body["phase"] == "applied"
    assert body["comp_min"] == 120000
    assert "id" in body


async def test_create_job_minimal(client: AsyncClient, auth_headers: dict):
    r = await client.post("/api/jobs", json={"role": "Analyst"}, headers=auth_headers)
    assert r.status_code == 201
    assert r.json()["phase"] == "saved"  # default phase


async def test_create_job_unauthenticated(client: AsyncClient):
    r = await client.post("/api/jobs", json=JOB_PAYLOAD)
    assert r.status_code == 401


# ---------------------------------------------------------------------------
# List
# ---------------------------------------------------------------------------

async def test_list_jobs_empty(client: AsyncClient, auth_headers: dict):
    r = await client.get("/api/jobs", headers=auth_headers)
    assert r.status_code == 200
    body = r.json()
    assert body["items"] == []
    assert body["total"] == 0


async def test_list_jobs(client: AsyncClient, auth_headers: dict):
    await _create_job(client, auth_headers)
    await _create_job(client, auth_headers, role="Data Scientist")

    r = await client.get("/api/jobs", headers=auth_headers)
    assert r.status_code == 200
    assert r.json()["total"] == 2


async def test_list_jobs_phase_filter(client: AsyncClient, auth_headers: dict):
    await _create_job(client, auth_headers, phase="applied")
    await _create_job(client, auth_headers, phase="offer")

    r = await client.get("/api/jobs?phase=offer", headers=auth_headers)
    assert r.status_code == 200
    body = r.json()
    assert body["total"] == 1
    assert body["items"][0]["phase"] == "offer"


async def test_list_jobs_search(client: AsyncClient, auth_headers: dict):
    await _create_job(client, auth_headers, role="Backend Engineer")
    await _create_job(client, auth_headers, role="Product Manager")

    r = await client.get("/api/jobs?search=backend", headers=auth_headers)
    assert r.status_code == 200
    body = r.json()
    assert body["total"] == 1
    assert body["items"][0]["role"] == "Backend Engineer"


async def test_list_jobs_pagination(client: AsyncClient, auth_headers: dict):
    for i in range(5):
        await _create_job(client, auth_headers, role=f"Engineer {i}")

    r = await client.get("/api/jobs?page=1&page_size=2", headers=auth_headers)
    assert r.status_code == 200
    body = r.json()
    assert len(body["items"]) == 2
    assert body["total"] == 5


# ---------------------------------------------------------------------------
# Get
# ---------------------------------------------------------------------------

async def test_get_job(client: AsyncClient, auth_headers: dict):
    job = await _create_job(client, auth_headers)
    r = await client.get(f"/api/jobs/{job['id']}", headers=auth_headers)
    assert r.status_code == 200
    assert r.json()["id"] == job["id"]


async def test_get_job_not_found(client: AsyncClient, auth_headers: dict):
    r = await client.get("/api/jobs/nonexistent-id", headers=auth_headers)
    assert r.status_code == 404


# ---------------------------------------------------------------------------
# Update
# ---------------------------------------------------------------------------

async def test_update_job(client: AsyncClient, auth_headers: dict):
    job = await _create_job(client, auth_headers)
    r = await client.patch(
        f"/api/jobs/{job['id']}",
        json={"role": "Senior Software Engineer", "comp_max": 200000},
        headers=auth_headers,
    )
    assert r.status_code == 200
    body = r.json()
    assert body["role"] == "Senior Software Engineer"
    assert body["comp_max"] == 200000
    assert body["comp_min"] == 120000  # unchanged


async def test_update_job_not_found(client: AsyncClient, auth_headers: dict):
    r = await client.patch("/api/jobs/nonexistent-id", json={"role": "X"}, headers=auth_headers)
    assert r.status_code == 404


# ---------------------------------------------------------------------------
# Delete
# ---------------------------------------------------------------------------

async def test_delete_job(client: AsyncClient, auth_headers: dict):
    job = await _create_job(client, auth_headers)
    r = await client.delete(f"/api/jobs/{job['id']}", headers=auth_headers)
    assert r.status_code == 204

    r = await client.get(f"/api/jobs/{job['id']}", headers=auth_headers)
    assert r.status_code == 404


# ---------------------------------------------------------------------------
# Phase transition
# ---------------------------------------------------------------------------

async def test_update_phase(client: AsyncClient, auth_headers: dict):
    job = await _create_job(client, auth_headers, phase="applied")
    r = await client.post(
        f"/api/jobs/{job['id']}/phase",
        json={"phase": "offer", "notes": "Verbal offer received"},
        headers=auth_headers,
    )
    assert r.status_code == 200
    assert r.json()["phase"] == "offer"


async def test_get_job_events(client: AsyncClient, auth_headers: dict):
    job = await _create_job(client, auth_headers, phase="applied")
    await client.post(
        f"/api/jobs/{job['id']}/phase",
        json={"phase": "onsite"},
        headers=auth_headers,
    )

    r = await client.get(f"/api/jobs/{job['id']}/events", headers=auth_headers)
    assert r.status_code == 200
    events = r.json()
    # creation event + phase change event
    assert len(events) >= 2
    types = [e["event_type"] for e in events]
    assert types.count("phase_change") >= 2
