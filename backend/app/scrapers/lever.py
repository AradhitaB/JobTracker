"""Lever scraper.

Lever job pages include a JSON-LD block with structured data and a
clean HTML layout. URL pattern:
  https://jobs.lever.co/{company}/{uuid}
  https://jobs.lever.co/{company}/{uuid}/apply  (we strip /apply)
"""
from __future__ import annotations

import json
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

_LEVER_RE = re.compile(r"jobs\.lever\.co/([^/]+)/([^/?#]+)", re.I)


class LeverScraper(BaseScraper):
    name = "lever"

    def can_handle(self, url: str) -> bool:
        return bool(_LEVER_RE.search(url))

    async def scrape(self, url: str) -> ScrapedJob:
        # Normalise: strip /apply suffix
        clean_url = re.sub(r"/apply(/.*)?$", "", url)

        async with httpx.AsyncClient(
            headers={"User-Agent": USER_AGENT},
            follow_redirects=True,
            timeout=15,
        ) as client:
            resp = await client.get(clean_url)
            resp.raise_for_status()

        soup = BeautifulSoup(resp.text, "html.parser")
        m = _LEVER_RE.search(url)
        company_slug = m.group(1) if m else None

        # Prefer JSON-LD if present
        scraped = _try_jsonld(soup, url, company_slug)
        if scraped:
            return scraped

        # HTML fallback
        title = (soup.find("h2") or soup.find("h1") or {}).get_text(strip=True)
        location_el = soup.find(class_=re.compile(r"location", re.I))
        location = location_el.get_text(strip=True) if location_el else None

        desc_el = soup.find(class_=re.compile(r"section-wrapper|description", re.I))
        description = desc_el.get_text("\n", strip=True) if desc_el else ""
        full_text = f"{title} {description}"

        comp_min, comp_max = extract_comp_range(full_text)
        return ScrapedJob(
            url=url,
            role=title or None,
            company_name=company_slug.replace("-", " ").title() if company_slug else None,
            location=location,
            remote_type=extract_remote_type(full_text),
            job_description=truncate(description, 5000),
            comp_min=comp_min,
            comp_max=comp_max,
            level=extract_level(full_text),
            sponsorship_status=extract_sponsorship(full_text),
            scraper_used="lever",
        )


def _try_jsonld(soup: BeautifulSoup, url: str, company_slug: str | None) -> ScrapedJob | None:
    for tag in soup.find_all("script", type="application/ld+json"):
        try:
            data = json.loads(tag.string or "")
        except (json.JSONDecodeError, TypeError):
            continue
        if isinstance(data, dict) and data.get("@type") in ("JobPosting", "jobPosting"):
            desc_html = data.get("description", "")
            description = BeautifulSoup(desc_html, "html.parser").get_text("\n", strip=True)
            full_text = f"{data.get('title', '')} {description}"
            comp_min, comp_max = extract_comp_range(full_text)
            location_data = data.get("jobLocation") or {}
            if isinstance(location_data, list):
                location_data = location_data[0] if location_data else {}
            address = location_data.get("address") or {}
            if isinstance(address, dict):
                parts = [address.get("addressLocality"), address.get("addressRegion")]
                location = ", ".join(p for p in parts if p) or None
            else:
                location = str(address) if address else None

            return ScrapedJob(
                url=url,
                role=data.get("title"),
                company_name=company_slug.replace("-", " ").title() if company_slug else None,
                location=location,
                remote_type=extract_remote_type(data.get("jobLocationType", "") + " " + full_text),
                job_description=truncate(description, 5000),
                comp_min=comp_min,
                comp_max=comp_max,
                level=extract_level(full_text),
                sponsorship_status=extract_sponsorship(full_text),
                job_posting_date=data.get("datePosted"),
                scraper_used="lever_jsonld",
            )
    return None
