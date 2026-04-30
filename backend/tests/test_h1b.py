"""Tests for Phase 7 H1B data: scrapers, service, and HTTP endpoints."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from httpx import AsyncClient

from app.scrapers.myvisajobs import H1BData, _slugify as mvj_slugify, _parse as mvj_parse
from app.scrapers.h1bgrader import _slugify as hbg_slugify, _parse as hbg_parse


# ===========================================================================
# myvisajobs — _slugify
# ===========================================================================

class TestMyvisajobsSlugify:
    def test_simple_name(self):
        assert mvj_slugify("Google") == "Google"

    def test_two_words(self):
        assert mvj_slugify("Meta Platforms") == "Meta-Platforms"

    def test_strips_inc(self):
        result = mvj_slugify("Acme Inc")
        assert "Inc" not in result
        assert "Acme" in result

    def test_strips_llc(self):
        result = mvj_slugify("Startup LLC")
        assert "Llc" not in result and "LLC" not in result

    def test_strips_corp(self):
        result = mvj_slugify("BigCo Corp")
        assert "Corp" not in result

    def test_special_chars_become_hyphens(self):
        slug = mvj_slugify("A & B Co.")
        assert "&" not in slug
        assert "." not in slug

    def test_title_case_output(self):
        slug = mvj_slugify("open ai")
        assert slug == "Open-Ai"


# ===========================================================================
# h1bgrader — _slugify
# ===========================================================================

class TestH1bgraderSlugify:
    def test_simple_name(self):
        assert hbg_slugify("Google") == "google"

    def test_lowercases(self):
        assert hbg_slugify("Amazon") == "amazon"

    def test_spaces_to_hyphens(self):
        assert hbg_slugify("Meta Platforms") == "meta-platforms"

    def test_strips_inc(self):
        result = hbg_slugify("Acme Inc")
        assert "inc" not in result

    def test_special_chars(self):
        slug = hbg_slugify("A&B Corp")
        assert "&" not in slug


# ===========================================================================
# myvisajobs — HTML parsing
# ===========================================================================

class TestMyvisajobsParse:
    def test_parses_petition_count_from_table(self):
        html = """
        <html><body>
          <table><tr>
            <th>Total Petitions</th><td>1,234</td>
          </tr></table>
        </body></html>
        """
        data = mvj_parse(html, "Acme")
        assert data is not None
        assert data.h1b_count == 1234
        assert data.h1b_status == "sponsors"
        assert data.source == "myvisajobs"

    def test_parses_approval_rate_from_table(self):
        html = """
        <html><body>
          <table>
            <tr><th>Total Petitions</th><td>500</td></tr>
            <tr><th>Approval Rate</th><td>92.5%</td></tr>
          </table>
        </body></html>
        """
        data = mvj_parse(html, "Acme")
        assert data is not None
        assert data.h1b_approval_rate == "92.5%"

    def test_detects_no_sponsor_signal(self):
        html = "<html><body>No H1B petitions filed. Did not file any petitions.</body></html>"
        data = mvj_parse(html, "Acme")
        assert data is not None
        assert data.h1b_status == "does_not_sponsor"
        assert data.h1b_count == 0

    def test_returns_unknown_on_empty_page(self):
        html = "<html><body><p>Welcome to our site.</p></body></html>"
        data = mvj_parse(html, "Acme")
        assert data is None or data.h1b_status == "unknown"

    def test_inline_count_pattern(self):
        html = "<html><body><p>Acme filed 3,500 H1B petitions in 2024.</p></body></html>"
        data = mvj_parse(html, "Acme")
        assert data is not None
        assert data.h1b_count == 3500

    def test_inline_approval_rate(self):
        html = "<html><body><p>95% approval rate for H1B petitions.</p></body></html>"
        data = mvj_parse(html, "Acme")
        assert data is not None
        assert data.h1b_approval_rate is not None
        assert data.h1b_approval_rate.startswith("95")


# ===========================================================================
# h1bgrader — HTML parsing
# ===========================================================================

class TestH1bgraderParse:
    def test_parses_grade_a_as_sponsors(self):
        html = """
        <html><body>
          <span class="grade">A+</span>
          <table><tr><th>Total Approvals</th><td>800</td></tr></table>
        </body></html>
        """
        data = hbg_parse(html)
        assert data is not None
        assert data.h1b_status == "sponsors"
        assert data.source == "h1bgrader"

    def test_parses_grade_f_as_does_not_sponsor(self):
        html = """<html><body><span class="grade">F</span></body></html>"""
        data = hbg_parse(html)
        assert data is not None
        assert data.h1b_status == "does_not_sponsor"

    def test_grade_b_sponsors(self):
        html = """<html><body><h1>Grade: B</h1></body></html>"""
        data = hbg_parse(html)
        assert data is not None
        assert data.h1b_status == "sponsors"

    def test_parses_count_from_table(self):
        html = """
        <html><body>
          <span class="grade">A</span>
          <table><tr><th>Certified</th><td>2,100</td></tr></table>
        </body></html>
        """
        data = hbg_parse(html)
        assert data is not None
        assert data.h1b_count == 2100

    def test_returns_none_on_empty_page(self):
        html = "<html><body><p>Nothing here.</p></body></html>"
        data = hbg_parse(html)
        assert data is None

    def test_parses_approval_rate(self):
        html = """
        <html><body>
          <span class="grade">A</span>
          <table>
            <tr><th>Approval Rate</th><td>88.0%</td></tr>
          </table>
        </body></html>
        """
        data = hbg_parse(html)
        assert data is not None
        assert data.h1b_approval_rate == "88.0%"


# ===========================================================================
# h1b_service — cache logic (unit, no DB)
# ===========================================================================

class TestH1BServiceCache:
    def _make_company(self, scraped_at=None, status="sponsors"):
        c = MagicMock()
        c.id = "company-1"
        c.name = "Acme Corp"
        c.h1b_status = status
        c.h1b_count = 500
        c.h1b_approval_rate = "90.0%"
        c.h1b_last_scraped = scraped_at
        return c

    @pytest.mark.asyncio
    async def test_returns_cache_when_fresh(self):
        from app.services.h1b_service import fetch_h1b

        company = self._make_company(scraped_at=datetime.now(tz=timezone.utc))
        db = AsyncMock()

        with patch("app.services.h1b_service._scrape") as mock_scrape:
            result = await fetch_h1b(company, db, force=False)

        mock_scrape.assert_not_called()
        assert result.source == "cache"
        assert result.h1b_status == "sponsors"

    @pytest.mark.asyncio
    async def test_re_scrapes_when_stale(self):
        from app.services.h1b_service import fetch_h1b

        stale_time = datetime.now(tz=timezone.utc) - timedelta(hours=25)
        company = self._make_company(scraped_at=stale_time)
        db = AsyncMock()
        db.commit = AsyncMock()
        db.refresh = AsyncMock()

        fresh = H1BData(h1b_status="sponsors", h1b_count=600, h1b_approval_rate="91.0%", source="myvisajobs")
        with patch("app.services.h1b_service._scrape", new=AsyncMock(return_value=fresh)):
            result = await fetch_h1b(company, db, force=False)

        assert result.source == "myvisajobs"
        db.commit.assert_called_once()

    @pytest.mark.asyncio
    async def test_force_ignores_fresh_cache(self):
        from app.services.h1b_service import fetch_h1b

        company = self._make_company(scraped_at=datetime.now(tz=timezone.utc))
        db = AsyncMock()
        db.commit = AsyncMock()
        db.refresh = AsyncMock()

        fresh = H1BData(h1b_status="sponsors", h1b_count=700, h1b_approval_rate="93.0%", source="myvisajobs")
        with patch("app.services.h1b_service._scrape", new=AsyncMock(return_value=fresh)):
            result = await fetch_h1b(company, db, force=True)

        assert result.source == "myvisajobs"
        db.commit.assert_called_once()

    @pytest.mark.asyncio
    async def test_returns_unknown_on_scraper_failure(self):
        from app.services.h1b_service import _scrape

        with (
            patch("app.services.h1b_service.myvisajobs.scrape", new=AsyncMock(side_effect=Exception("timeout"))),
            patch("app.services.h1b_service.h1bgrader.scrape", new=AsyncMock(side_effect=Exception("timeout"))),
        ):
            result = await _scrape("Unknown Corp")

        assert result.h1b_status == "unknown"
        assert result.source == "error"

    @pytest.mark.asyncio
    async def test_falls_back_to_h1bgrader_when_myvisajobs_returns_none(self):
        from app.services.h1b_service import _scrape

        fallback = H1BData(h1b_status="sponsors", h1b_count=100, h1b_approval_rate="85.0%", source="h1bgrader")
        with (
            patch("app.services.h1b_service.myvisajobs.scrape", new=AsyncMock(return_value=None)),
            patch("app.services.h1b_service.h1bgrader.scrape", new=AsyncMock(return_value=fallback)),
        ):
            result = await _scrape("Acme Corp")

        assert result.source == "h1bgrader"


# ===========================================================================
# HTTP endpoints — integration tests
# ===========================================================================

_FAKE_COMPANY = {
    "name": "Acme Corp",
    "industry": "Technology",
    "website": "https://acme.example.com",
}

_FAKE_H1B = H1BData(
    h1b_status="sponsors",
    h1b_count=1500,
    h1b_approval_rate="94.2%",
    source="myvisajobs",
)


class TestH1BEndpoints:
    @pytest.mark.asyncio
    async def test_refresh_returns_h1b_response(self, client: AsyncClient, auth_headers: dict):
        # Create a company first
        r = await client.post("/api/companies", json=_FAKE_COMPANY, headers=auth_headers)
        assert r.status_code == 201
        company_id = r.json()["id"]

        with patch("app.services.h1b_service._scrape", new=AsyncMock(return_value=_FAKE_H1B)):
            r = await client.post(f"/api/companies/{company_id}/h1b/refresh", headers=auth_headers)

        assert r.status_code == 200
        body = r.json()
        assert body["company_id"] == company_id
        assert body["h1b_status"] == "sponsors"
        assert body["h1b_count"] == 1500
        assert body["h1b_approval_rate"] == "94.2%"
        assert body["source"] == "myvisajobs"

    @pytest.mark.asyncio
    async def test_refresh_persists_to_company(self, client: AsyncClient, auth_headers: dict):
        r = await client.post("/api/companies", json=_FAKE_COMPANY, headers=auth_headers)
        company_id = r.json()["id"]

        with patch("app.services.h1b_service._scrape", new=AsyncMock(return_value=_FAKE_H1B)):
            await client.post(f"/api/companies/{company_id}/h1b/refresh", headers=auth_headers)

        # The company GET should now reflect the H1B data
        r = await client.get(f"/api/companies/{company_id}", headers=auth_headers)
        assert r.status_code == 200
        body = r.json()
        assert body["h1b_status"] == "sponsors"
        assert body["h1b_count"] == 1500

    @pytest.mark.asyncio
    async def test_get_h1b_uses_cache_when_fresh(self, client: AsyncClient, auth_headers: dict):
        r = await client.post("/api/companies", json=_FAKE_COMPANY, headers=auth_headers)
        company_id = r.json()["id"]

        # Prime the cache via refresh
        with patch("app.services.h1b_service._scrape", new=AsyncMock(return_value=_FAKE_H1B)):
            await client.post(f"/api/companies/{company_id}/h1b/refresh", headers=auth_headers)

        # GET should hit cache — _scrape should NOT be called again
        with patch("app.services.h1b_service._scrape", new=AsyncMock()) as mock_scrape:
            r = await client.get(f"/api/companies/{company_id}/h1b", headers=auth_headers)

        assert r.status_code == 200
        mock_scrape.assert_not_called()
        assert r.json()["source"] == "cache"

    @pytest.mark.asyncio
    async def test_refresh_404_for_unknown_company(self, client: AsyncClient, auth_headers: dict):
        r = await client.post("/api/companies/nonexistent-id/h1b/refresh", headers=auth_headers)
        assert r.status_code == 404

    @pytest.mark.asyncio
    async def test_get_h1b_404_for_unknown_company(self, client: AsyncClient, auth_headers: dict):
        r = await client.get("/api/companies/nonexistent-id/h1b", headers=auth_headers)
        assert r.status_code == 404

    @pytest.mark.asyncio
    async def test_refresh_requires_auth(self, client: AsyncClient):
        r = await client.post("/api/companies/some-id/h1b/refresh")
        assert r.status_code == 401

    @pytest.mark.asyncio
    async def test_get_h1b_requires_auth(self, client: AsyncClient):
        r = await client.get("/api/companies/some-id/h1b")
        assert r.status_code == 401

    @pytest.mark.asyncio
    async def test_refresh_returns_unknown_on_scraper_error(self, client: AsyncClient, auth_headers: dict):
        r = await client.post("/api/companies", json=_FAKE_COMPANY, headers=auth_headers)
        company_id = r.json()["id"]

        error_data = H1BData(h1b_status="unknown", h1b_count=None, h1b_approval_rate=None, source="error")
        with patch("app.services.h1b_service._scrape", new=AsyncMock(return_value=error_data)):
            r = await client.post(f"/api/companies/{company_id}/h1b/refresh", headers=auth_headers)

        assert r.status_code == 200
        assert r.json()["h1b_status"] == "unknown"
        assert r.json()["source"] == "error"
