"""Workday scraper using Playwright (JS-heavy pages).

URL patterns:
  https://{company}.wd{N}.myworkdayjobs.com/.../{job_path}
  https://{company}.workday.com/...
"""
from __future__ import annotations

import json
import re

from bs4 import BeautifulSoup

from app.schemas.scraper import ScrapedJob
from app.scrapers.base import BaseScraper
from app.scrapers._utils import (
    extract_comp_range,
    extract_level,
    extract_remote_type,
    extract_sponsorship,
    truncate,
)

_WORKDAY_RE = re.compile(
    r"(?:[\w-]+\.wd\d+\.myworkdayjobs\.com|[\w-]+\.workday\.com)", re.I
)


class WorkdayScraper(BaseScraper):
    name = "workday"

    def can_handle(self, url: str) -> bool:
        return bool(_WORKDAY_RE.search(url))

    async def scrape(self, url: str) -> ScrapedJob:
        try:
            from playwright.async_api import async_playwright
        except ImportError:
            # Playwright not installed — fall back to generic scraper
            from app.scrapers.generic import GenericScraper
            return await GenericScraper().scrape(url)

        try:
            async with async_playwright() as pw:
                browser = await pw.chromium.launch(headless=True)
                try:
                    page = await browser.new_page(
                        user_agent=(
                            "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                            "AppleWebKit/537.36 (KHTML, like Gecko) "
                            "Chrome/124.0.0.0 Safari/537.36"
                        )
                    )
                    await page.goto(url, wait_until="networkidle", timeout=30_000)
                    # Wait for the job title to appear
                    await page.wait_for_selector("h1", timeout=10_000)
                    html = await page.content()
                finally:
                    await browser.close()
        except Exception:
            # Playwright failed (browser not installed, timeout, etc.) — fall back
            from app.scrapers.generic import GenericScraper
            return await GenericScraper().scrape(url)

        soup = BeautifulSoup(html, "html.parser")

        title_el = soup.find("h1")
        title = title_el.get_text(strip=True) if title_el else None

        # Workday renders job description in a div with specific data attributes
        desc_el = (
            soup.find(attrs={"data-automation-id": "jobPostingDescription"})
            or soup.find(class_=re.compile(r"job.?description", re.I))
        )
        description = desc_el.get_text("\n", strip=True) if desc_el else ""

        location_el = soup.find(attrs={"data-automation-id": "locations"})
        location = location_el.get_text(strip=True) if location_el else None

        full_text = f"{title or ''} {description}"
        comp_min, comp_max = extract_comp_range(full_text)

        return ScrapedJob(
            url=url,
            role=title,
            location=location,
            remote_type=extract_remote_type(full_text),
            job_description=truncate(description, 5000),
            comp_min=comp_min,
            comp_max=comp_max,
            level=extract_level(full_text),
            sponsorship_status=extract_sponsorship(full_text),
            scraper_used="workday",
        )
