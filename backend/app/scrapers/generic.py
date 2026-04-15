"""Generic BeautifulSoup scraper — fallback for unrecognised job boards."""
from __future__ import annotations

import json
import re

import httpx
from bs4 import BeautifulSoup

from app.schemas.scraper import ScrapedJob
from app.scrapers.base import BaseScraper
from app.scrapers._utils import (
    extract_comp_range,
    extract_level,
    extract_remote_type,
    extract_sponsorship,
    first_text,
    truncate,
    USER_AGENT,
)


class GenericScraper(BaseScraper):
    name = "generic"

    def can_handle(self, url: str) -> bool:
        return True  # always the fallback

    async def scrape(self, url: str) -> ScrapedJob:
        async with httpx.AsyncClient(
            headers={"User-Agent": USER_AGENT},
            follow_redirects=True,
            timeout=15,
        ) as client:
            resp = await client.get(url)
            resp.raise_for_status()

        soup = BeautifulSoup(resp.text, "html.parser")

        # Try JSON-LD structured data first (schema.org JobPosting)
        scraped = _try_jsonld(soup, url)
        if scraped:
            return scraped

        # Heuristic HTML extraction
        role = _extract_role(soup)
        full_text = soup.get_text(separator=" ", strip=True)

        comp_min, comp_max = extract_comp_range(full_text)
        return ScrapedJob(
            url=url,
            role=role,
            location=_extract_location(soup, full_text),
            remote_type=extract_remote_type(full_text),
            job_description=truncate(_extract_description(soup), 5000),
            comp_min=comp_min,
            comp_max=comp_max,
            level=extract_level(full_text),
            sponsorship_status=extract_sponsorship(full_text),
            scraper_used="generic",
        )


def _try_jsonld(soup: BeautifulSoup, url: str) -> ScrapedJob | None:
    for tag in soup.find_all("script", type="application/ld+json"):
        try:
            data = json.loads(tag.string or "")
        except (json.JSONDecodeError, TypeError):
            continue

        # Handle both single objects and @graph arrays
        items = data if isinstance(data, list) else [data]
        for item in items:
            if isinstance(item, dict) and item.get("@type") in ("JobPosting", "jobPosting"):
                return _parse_jsonld_job(item, url)
    return None


def _parse_jsonld_job(data: dict, url: str) -> ScrapedJob:
    title = data.get("title") or data.get("name")
    description = BeautifulSoup(data.get("description", ""), "html.parser").get_text(" ", strip=True)
    location_data = data.get("jobLocation") or {}
    if isinstance(location_data, list):
        location_data = location_data[0] if location_data else {}
    address = location_data.get("address") or {}
    if isinstance(address, str):
        location = address
    else:
        parts = [address.get("addressLocality"), address.get("addressRegion"), address.get("addressCountry")]
        location = ", ".join(p for p in parts if p) or None

    salary = data.get("baseSalary") or {}
    comp_min = comp_max = None
    if isinstance(salary, dict):
        value = salary.get("value") or {}
        if isinstance(value, dict):
            comp_min = _safe_int(value.get("minValue"))
            comp_max = _safe_int(value.get("maxValue"))
        else:
            comp_min = comp_max = _safe_int(value)

    full_text = f"{title or ''} {description}"
    return ScrapedJob(
        url=url,
        role=title,
        location=location,
        remote_type=extract_remote_type(data.get("jobLocationType", "") + " " + full_text),
        job_description=truncate(description, 5000),
        comp_min=comp_min,
        comp_max=comp_max,
        level=extract_level(full_text),
        sponsorship_status=extract_sponsorship(full_text),
        job_posting_date=data.get("datePosted"),
        scraper_used="generic_jsonld",
    )


def _extract_role(soup: BeautifulSoup) -> str | None:
    # Try common job title selectors in priority order
    candidates = [
        soup.find("h1"),
        soup.find(attrs={"data-testid": re.compile(r"job.?title", re.I)}),
        soup.find(class_=re.compile(r"job.?title|position.?title|role.?title", re.I)),
        soup.find("title"),
    ]
    for c in candidates:
        if c:
            text = c.get_text(strip=True)
            if text:
                return text[:200]
    return None


def _extract_location(soup: BeautifulSoup, full_text: str) -> str | None:
    candidates = [
        soup.find(attrs={"data-testid": re.compile(r"location", re.I)}),
        soup.find(class_=re.compile(r"location|city", re.I)),
    ]
    for c in candidates:
        if c:
            text = c.get_text(strip=True)
            if text and len(text) < 100:
                return text
    # Fallback: look for "Location: XYZ" pattern
    m = re.search(r"Location[:\s]+([A-Za-z ,]+?)(?:\n|Remote|Hybrid|$)", full_text)
    if m:
        return m.group(1).strip()[:100]
    return None


def _extract_description(soup: BeautifulSoup) -> str:
    # Try common description containers
    for sel in [
        {"attrs": {"data-testid": re.compile(r"job.?description", re.I)}},
        {"class_": re.compile(r"job.?description|description.?body|job.?detail", re.I)},
        {"id": re.compile(r"job.?description|description", re.I)},
    ]:
        el = soup.find(**sel)
        if el:
            return el.get_text(separator="\n", strip=True)
    # Last resort: <main> or <article>
    for tag in ("main", "article"):
        el = soup.find(tag)
        if el:
            return el.get_text(separator="\n", strip=True)
    return soup.get_text(separator="\n", strip=True)


def _safe_int(v: object) -> int | None:
    try:
        return int(float(str(v)))
    except (TypeError, ValueError):
        return None
