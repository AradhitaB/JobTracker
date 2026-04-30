"""LinkedIn job scraper using Playwright.

LinkedIn aggressively blocks scrapers, so this is best-effort:
it attempts to read the public job page before a login wall appears.

URL patterns:
  https://www.linkedin.com/jobs/view/{job_id}
  https://www.linkedin.com/jobs/collections/...
"""
from __future__ import annotations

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

_LI_RE = re.compile(r"linkedin\.com/jobs/", re.I)


class LinkedInScraper(BaseScraper):
    name = "linkedin"

    def can_handle(self, url: str) -> bool:
        return bool(_LI_RE.search(url))

    async def scrape(self, url: str) -> ScrapedJob:
        try:
            from playwright.async_api import async_playwright
        except ImportError:
            # Playwright not installed — fall back gracefully
            from app.scrapers.generic import GenericScraper
            return await GenericScraper().scrape(url)

        html: str | None = None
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
                    await page.goto(url, wait_until="domcontentloaded", timeout=20_000)
                    # Give JS a moment; grab whatever rendered before login wall
                    await page.wait_for_timeout(2000)
                    html = await page.content()
                finally:
                    await browser.close()
        except Exception:
            # Browser failed — fall back to generic scraper
            from app.scrapers.generic import GenericScraper
            return await GenericScraper().scrape(url)

        soup = BeautifulSoup(html, "html.parser")

        title_el = (
            soup.find("h1", class_=re.compile(r"job.?title|top-card", re.I))
            or soup.find("h1")
        )
        title = title_el.get_text(strip=True) if title_el else None

        company_el = soup.find(class_=re.compile(r"company.?name|topcard__org", re.I))
        company = company_el.get_text(strip=True) if company_el else None

        location_el = soup.find(class_=re.compile(r"location|topcard__flavor--bullet", re.I))
        location = location_el.get_text(strip=True) if location_el else None

        desc_el = soup.find(class_=re.compile(r"description|show-more-less", re.I))
        description = desc_el.get_text("\n", strip=True) if desc_el else ""

        full_text = f"{title or ''} {company or ''} {description}"
        comp_min, comp_max = extract_comp_range(full_text)

        return ScrapedJob(
            url=url,
            role=title,
            company_name=company,
            location=location,
            remote_type=extract_remote_type(full_text),
            job_description=truncate(description, 5000),
            comp_min=comp_min,
            comp_max=comp_max,
            level=extract_level(full_text),
            sponsorship_status=extract_sponsorship(full_text),
            scraper_used="linkedin",
        )
