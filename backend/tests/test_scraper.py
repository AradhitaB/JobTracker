"""Tests for job URL scraping — SSRF guard + endpoint integration."""
from __future__ import annotations

from unittest.mock import AsyncMock, patch

import pytest
from httpx import AsyncClient

from app.core.exceptions import ForbiddenError
from app.services.scraper_service import _guard_ssrf


# ---------------------------------------------------------------------------
# SSRF guard — unit tests (no HTTP needed)
# ---------------------------------------------------------------------------

def test_ssrf_blocks_localhost():
    with pytest.raises(ForbiddenError):
        _guard_ssrf("http://localhost/jobs/1")


def test_ssrf_blocks_loopback_ip():
    with pytest.raises(ForbiddenError):
        _guard_ssrf("http://127.0.0.1/jobs/1")


def test_ssrf_blocks_private_class_a():
    with pytest.raises(ForbiddenError):
        _guard_ssrf("http://10.0.0.1/jobs/1")


def test_ssrf_blocks_private_class_b():
    with pytest.raises(ForbiddenError):
        _guard_ssrf("http://172.16.0.5/jobs/1")


def test_ssrf_blocks_private_class_c():
    with pytest.raises(ForbiddenError):
        _guard_ssrf("http://192.168.1.100/jobs/1")


def test_ssrf_blocks_link_local():
    with pytest.raises(ForbiddenError):
        _guard_ssrf("http://169.254.169.254/latest/meta-data/")


def test_ssrf_blocks_metadata_hostname():
    with pytest.raises(ForbiddenError):
        _guard_ssrf("http://metadata.google.internal/computeMetadata/v1/")


def test_ssrf_blocks_non_http_scheme():
    with pytest.raises(ForbiddenError):
        _guard_ssrf("file:///etc/passwd")


def test_ssrf_blocks_ftp_scheme():
    with pytest.raises(ForbiddenError):
        _guard_ssrf("ftp://example.com/jobs")


def test_ssrf_allows_public_greenhouse_url():
    # Should not raise
    _guard_ssrf("https://boards.greenhouse.io/acme/jobs/12345")


def test_ssrf_allows_public_lever_url():
    _guard_ssrf("https://jobs.lever.co/acme/some-uuid")


def test_ssrf_allows_public_linkedin_url():
    _guard_ssrf("https://www.linkedin.com/jobs/view/1234567")


# ---------------------------------------------------------------------------
# Scraper endpoint — integration tests with mocked scraper service
# ---------------------------------------------------------------------------

_FAKE_SCRAPED = {
    "url": "https://boards.greenhouse.io/acme/jobs/12345",
    "role": "Software Engineer",
    "company_name": "Acme",
    "location": "New York, NY",
    "remote_type": "hybrid",
    "job_description": "Build great things.",
    "comp_min": 120000,
    "comp_max": 160000,
    "comp_currency": "USD",
    "level": "Senior",
    "job_posting_date": "2026-04-01",
    "sponsorship_status": None,
    "industry": None,
    "scraper_used": "greenhouse",
}


async def test_scrape_url_returns_scraped_data(client: AsyncClient, auth_headers: dict):
    from app.schemas.scraper import ScrapedJob
    fake = ScrapedJob(**_FAKE_SCRAPED)

    with patch("app.routers.scraper.scraper_service.scrape_url", new=AsyncMock(return_value=fake)):
        r = await client.post(
            "/api/scraper/url",
            json={"url": "https://boards.greenhouse.io/acme/jobs/12345"},
            headers=auth_headers,
        )

    assert r.status_code == 200
    body = r.json()
    assert body["role"] == "Software Engineer"
    assert body["company_name"] == "Acme"
    assert body["comp_min"] == 120000
    assert body["scraper_used"] == "greenhouse"


async def test_scrape_url_requires_auth(client: AsyncClient):
    r = await client.post(
        "/api/scraper/url",
        json={"url": "https://boards.greenhouse.io/acme/jobs/12345"},
    )
    assert r.status_code == 401


async def test_scrape_url_rejects_missing_scheme(client: AsyncClient, auth_headers: dict):
    r = await client.post(
        "/api/scraper/url",
        json={"url": "boards.greenhouse.io/acme/jobs/12345"},
        headers=auth_headers,
    )
    assert r.status_code == 422


async def test_scrape_url_blocks_localhost_ssrf(client: AsyncClient, auth_headers: dict):
    r = await client.post(
        "/api/scraper/url",
        json={"url": "http://localhost/admin"},
        headers=auth_headers,
    )
    # SSRF guard raises ForbiddenError → 403
    assert r.status_code == 403


async def test_scrape_url_blocks_private_ip_ssrf(client: AsyncClient, auth_headers: dict):
    r = await client.post(
        "/api/scraper/url",
        json={"url": "http://192.168.1.1/jobs"},
        headers=auth_headers,
    )
    assert r.status_code == 403


async def test_save_scraped_job_creates_job(client: AsyncClient, auth_headers: dict):
    payload = {
        "scraped": _FAKE_SCRAPED,
        "role": "Staff Engineer",        # user override
        "location": "Remote",
        "phase": "applied",
        "notes": "Looks interesting",
    }
    r = await client.post("/api/scraper/url/save", json=payload, headers=auth_headers)
    assert r.status_code == 201
    body = r.json()
    # user override takes precedence
    assert body["role"] == "Staff Engineer"
    assert body["location"] == "Remote"
    assert body["phase"] == "applied"
    assert body["notes"] == "Looks interesting"
    assert body["comp_min"] == 120000      # from scraped
    assert body["source"] == "scraper"


async def test_save_scraped_job_uses_scraped_role_if_no_override(client: AsyncClient, auth_headers: dict):
    payload = {"scraped": _FAKE_SCRAPED, "phase": "saved"}
    r = await client.post("/api/scraper/url/save", json=payload, headers=auth_headers)
    assert r.status_code == 201
    assert r.json()["role"] == "Software Engineer"  # from scraped


async def test_save_scraped_job_requires_auth(client: AsyncClient):
    payload = {"scraped": _FAKE_SCRAPED}
    r = await client.post("/api/scraper/url/save", json=payload)
    assert r.status_code == 401
