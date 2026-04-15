"""Greenhouse scraper.

Greenhouse exposes a public JSON API:
  https://boards-api.greenhouse.io/v1/boards/{company}/jobs/{job_id}

URL patterns handled:
  https://boards.greenhouse.io/{company}/jobs/{job_id}
  https://{company}.greenhouse.io/jobs/{job_id}
"""
from __future__ import annotations

import re

import httpx
from bs4 import BeautifulSoup

from app.schemas.scraper import ScrapedJob
from app.scrapers.base import BaseScraper
from app.scrapers._utils import (
    USER_AGENT,
    extract_comp_range,
    extract_level,
    extract_remote_type,
    extract_sponsorship,
    truncate,
)

_BOARD_RE = re.compile(
    r"boards\.greenhouse\.io/([^/]+)/jobs/(\d+)", re.I
)
_COMPANY_RE = re.compile(
    r"([^.]+)\.greenhouse\.io/jobs/(\d+)", re.I
)


class GreenhouseScraper(BaseScraper):
    name = "greenhouse"

    def can_handle(self, url: str) -> bool:
        return bool(_BOARD_RE.search(url) or _COMPANY_RE.search(url))

    async def scrape(self, url: str) -> ScrapedJob:
        m = _BOARD_RE.search(url) or _COMPANY_RE.search(url)
        if not m:
            raise ValueError(f"Cannot parse Greenhouse URL: {url}")

        company_slug, job_id = m.group(1), m.group(2)
        api_url = f"https://boards-api.greenhouse.io/v1/boards/{company_slug}/jobs/{job_id}"

        async with httpx.AsyncClient(
            headers={"User-Agent": USER_AGENT}, timeout=15
        ) as client:
            resp = await client.get(api_url)
            resp.raise_for_status()

        data = resp.json()
        title = data.get("title")
        location = (data.get("location") or {}).get("name")

        raw_html = data.get("content", "")
        description = BeautifulSoup(raw_html, "html.parser").get_text("\n", strip=True)
        full_text = f"{title or ''} {description}"

        comp_min, comp_max = extract_comp_range(full_text)

        return ScrapedJob(
            url=url,
            role=title,
            company_name=company_slug.replace("-", " ").title(),
            location=location,
            remote_type=extract_remote_type(full_text),
            job_description=truncate(description, 5000),
            comp_min=comp_min,
            comp_max=comp_max,
            level=extract_level(full_text),
            sponsorship_status=extract_sponsorship(full_text),
            job_posting_date=data.get("updated_at", "")[:10] or None,
            scraper_used="greenhouse",
        )
