"""Tests for the CSV / Excel import flow (upload → map → review → apply)."""
from __future__ import annotations

import csv
import io

import pytest
from httpx import AsyncClient


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _make_csv(rows: list[dict]) -> bytes:
    """Build an in-memory CSV from a list of dicts."""
    if not rows:
        return b""
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=list(rows[0].keys()))
    writer.writeheader()
    writer.writerows(rows)
    return buf.getvalue().encode()


_SAMPLE_ROWS = [
    {
        "Job Title": "Software Engineer",
        "Company":   "Acme Corp",
        "Location":  "New York, NY",
        "Status":    "applied",
        "Salary Min": "120000",
        "Salary Max": "160000",
        "Notes":     "Exciting role",
    },
    {
        "Job Title": "Data Scientist",
        "Company":   "Beta Inc",
        "Location":  "Remote",
        "Status":    "offer",
        "Salary Min": "150000",
        "Salary Max": "200000",
        "Notes":     "",
    },
]


async def _upload(client: AsyncClient, headers: dict, csv_bytes: bytes, filename: str = "jobs.csv") -> dict:
    r = await client.post(
        "/api/imports/upload",
        headers=headers,
        files={"file": (filename, csv_bytes, "text/csv")},
    )
    assert r.status_code == 201, r.text
    return r.json()


# ---------------------------------------------------------------------------
# Upload
# ---------------------------------------------------------------------------

async def test_upload_csv_returns_batch(client: AsyncClient, auth_headers: dict):
    csv_bytes = _make_csv(_SAMPLE_ROWS)
    body = await _upload(client, auth_headers, csv_bytes)

    assert "batch_id" in body
    assert body["filename"] == "jobs.csv"
    assert body["file_type"] == "csv"
    assert body["row_count"] == 2
    assert "Job Title" in body["headers"]
    assert len(body["preview_rows"]) == 2


async def test_upload_csv_suggests_mapping(client: AsyncClient, auth_headers: dict):
    csv_bytes = _make_csv(_SAMPLE_ROWS)
    body = await _upload(client, auth_headers, csv_bytes)

    mapping = body["suggested_mapping"]
    # Fuzzy match should detect these common headers
    assert mapping.get("Job Title") == "role"
    assert mapping.get("Company") == "company_name"
    assert mapping.get("Location") == "location"
    assert mapping.get("Notes") == "notes"


async def test_upload_rejects_wrong_extension(client: AsyncClient, auth_headers: dict):
    r = await client.post(
        "/api/imports/upload",
        headers=auth_headers,
        files={"file": ("data.txt", b"some,data", "text/plain")},
    )
    assert r.status_code == 422


async def test_upload_rejects_large_file(client: AsyncClient, auth_headers: dict):
    big = b"a,b\n" + b"x,y\n" * (10 * 1024 * 1024 // 4 + 1)  # >10 MB
    r = await client.post(
        "/api/imports/upload",
        headers=auth_headers,
        files={"file": ("big.csv", big, "text/csv")},
    )
    assert r.status_code == 422


async def test_upload_requires_auth(client: AsyncClient):
    csv_bytes = _make_csv(_SAMPLE_ROWS)
    r = await client.post(
        "/api/imports/upload",
        files={"file": ("jobs.csv", csv_bytes, "text/csv")},
    )
    assert r.status_code == 401


# ---------------------------------------------------------------------------
# Column mapping
# ---------------------------------------------------------------------------

async def test_apply_column_mapping(client: AsyncClient, auth_headers: dict):
    csv_bytes = _make_csv(_SAMPLE_ROWS)
    upload = await _upload(client, auth_headers, csv_bytes)
    batch_id = upload["batch_id"]

    mapping = {
        "Job Title": "role",
        "Company":   "company_name",
        "Location":  "location",
        "Status":    "phase",
        "Salary Min": "comp_min",
        "Salary Max": "comp_max",
        "Notes":     "notes",
    }

    r = await client.post(
        f"/api/imports/{batch_id}/column-mapping",
        json={"mapping": mapping},
        headers=auth_headers,
    )
    assert r.status_code == 200
    assert "detail" in r.json()


async def test_column_mapping_marks_rows_new_when_no_existing_jobs(
    client: AsyncClient, auth_headers: dict
):
    csv_bytes = _make_csv(_SAMPLE_ROWS)
    upload = await _upload(client, auth_headers, csv_bytes)
    batch_id = upload["batch_id"]

    mapping = {"Job Title": "role", "Company": "company_name"}
    await client.post(
        f"/api/imports/{batch_id}/column-mapping",
        json={"mapping": mapping},
        headers=auth_headers,
    )

    rows_r = await client.get(f"/api/imports/{batch_id}/rows", headers=auth_headers)
    assert rows_r.status_code == 200
    rows = rows_r.json()["items"]
    # No existing jobs → all rows should be "new"
    assert all(r["status"] == "new" for r in rows)


# ---------------------------------------------------------------------------
# Get rows
# ---------------------------------------------------------------------------

async def test_get_rows_pagination(client: AsyncClient, auth_headers: dict):
    many_rows = [{"Title": f"Engineer {i}", "Employer": f"Corp {i}"} for i in range(10)]
    csv_bytes = _make_csv(many_rows)
    upload = await _upload(client, auth_headers, csv_bytes)
    batch_id = upload["batch_id"]

    r = await client.get(
        f"/api/imports/{batch_id}/rows?page=1&page_size=4",
        headers=auth_headers,
    )
    assert r.status_code == 200
    body = r.json()
    assert body["total"] == 10
    assert len(body["items"]) == 4
    assert body["page"] == 1


# ---------------------------------------------------------------------------
# Row resolve
# ---------------------------------------------------------------------------

async def _full_upload_and_map(client, headers):
    """Helper: upload + map, return (batch_id, first_row_id)."""
    csv_bytes = _make_csv(_SAMPLE_ROWS)
    upload = await _upload(client, headers, csv_bytes)
    batch_id = upload["batch_id"]

    mapping = {"Job Title": "role", "Company": "company_name", "Status": "phase"}
    await client.post(
        f"/api/imports/{batch_id}/column-mapping",
        json={"mapping": mapping},
        headers=headers,
    )

    rows_r = await client.get(f"/api/imports/{batch_id}/rows", headers=headers)
    first_row_id = rows_r.json()["items"][0]["id"]
    return batch_id, first_row_id


async def test_resolve_row_skip(client: AsyncClient, auth_headers: dict):
    batch_id, row_id = await _full_upload_and_map(client, auth_headers)

    r = await client.post(
        f"/api/imports/{batch_id}/rows/{row_id}/resolve",
        json={"action": "skip"},
        headers=auth_headers,
    )
    assert r.status_code == 200
    assert r.json()["status"] == "skipped"


async def test_resolve_row_new(client: AsyncClient, auth_headers: dict):
    batch_id, row_id = await _full_upload_and_map(client, auth_headers)

    # First skip it, then undo to "new"
    await client.post(
        f"/api/imports/{batch_id}/rows/{row_id}/resolve",
        json={"action": "skip"},
        headers=auth_headers,
    )
    r = await client.post(
        f"/api/imports/{batch_id}/rows/{row_id}/resolve",
        json={"action": "new"},
        headers=auth_headers,
    )
    assert r.status_code == 200
    assert r.json()["status"] == "new"


async def test_resolve_row_invalid_action(client: AsyncClient, auth_headers: dict):
    batch_id, row_id = await _full_upload_and_map(client, auth_headers)

    r = await client.post(
        f"/api/imports/{batch_id}/rows/{row_id}/resolve",
        json={"action": "teleport"},
        headers=auth_headers,
    )
    assert r.status_code == 422


# ---------------------------------------------------------------------------
# Apply batch
# ---------------------------------------------------------------------------

async def test_apply_batch_creates_jobs(client: AsyncClient, auth_headers: dict):
    csv_bytes = _make_csv(_SAMPLE_ROWS)
    upload = await _upload(client, auth_headers, csv_bytes)
    batch_id = upload["batch_id"]

    mapping = {
        "Job Title": "role",
        "Company":   "company_name",
        "Location":  "location",
        "Status":    "phase",
        "Salary Min": "comp_min",
        "Salary Max": "comp_max",
        "Notes":     "notes",
    }
    await client.post(
        f"/api/imports/{batch_id}/column-mapping",
        json={"mapping": mapping},
        headers=auth_headers,
    )

    r = await client.post(f"/api/imports/{batch_id}/apply", headers=auth_headers)
    assert r.status_code == 200
    body = r.json()
    assert body["jobs_created"] == 2
    assert body["jobs_updated"] == 0
    assert body["rows_skipped"] == 0

    # Verify jobs appear in the jobs list
    jobs_r = await client.get("/api/jobs", headers=auth_headers)
    assert jobs_r.json()["total"] == 2
    roles = [j["role"] for j in jobs_r.json()["items"]]
    assert "Software Engineer" in roles
    assert "Data Scientist" in roles


async def test_apply_batch_skips_skipped_rows(client: AsyncClient, auth_headers: dict):
    batch_id, row_id = await _full_upload_and_map(client, auth_headers)

    # Skip the first row
    await client.post(
        f"/api/imports/{batch_id}/rows/{row_id}/resolve",
        json={"action": "skip"},
        headers=auth_headers,
    )

    r = await client.post(f"/api/imports/{batch_id}/apply", headers=auth_headers)
    assert r.status_code == 200
    body = r.json()
    assert body["jobs_created"] == 1
    assert body["rows_skipped"] == 1


async def test_apply_batch_normalises_phase_synonyms(client: AsyncClient, auth_headers: dict):
    rows = [{"Title": "PM", "Status": "interviewing"}]
    csv_bytes = _make_csv(rows)
    upload = await _upload(client, auth_headers, csv_bytes)
    batch_id = upload["batch_id"]

    await client.post(
        f"/api/imports/{batch_id}/column-mapping",
        json={"mapping": {"Title": "role", "Status": "phase"}},
        headers=auth_headers,
    )
    await client.post(f"/api/imports/{batch_id}/apply", headers=auth_headers)

    jobs_r = await client.get("/api/jobs", headers=auth_headers)
    job = next(j for j in jobs_r.json()["items"] if j["role"] == "PM")
    assert job["phase"] == "phone_screen"  # synonym for "interviewing"


async def test_apply_batch_normalises_salary_k_suffix(client: AsyncClient, auth_headers: dict):
    rows = [{"Title": "Engineer", "Salary Min": "120K", "Salary Max": "$160k"}]
    csv_bytes = _make_csv(rows)
    upload = await _upload(client, auth_headers, csv_bytes)
    batch_id = upload["batch_id"]

    await client.post(
        f"/api/imports/{batch_id}/column-mapping",
        json={"mapping": {"Title": "role", "Salary Min": "comp_min", "Salary Max": "comp_max"}},
        headers=auth_headers,
    )
    await client.post(f"/api/imports/{batch_id}/apply", headers=auth_headers)

    jobs_r = await client.get("/api/jobs", headers=auth_headers)
    job = jobs_r.json()["items"][0]
    assert job["comp_min"] == 120_000
    assert job["comp_max"] == 160_000


async def test_get_batch_not_found(client: AsyncClient, auth_headers: dict):
    r = await client.get("/api/imports/nonexistent-batch-id", headers=auth_headers)
    assert r.status_code == 404
