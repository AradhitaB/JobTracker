"""H1B data scraper for h1bgrader.com.

Fetches a company's H1B sponsorship grade and petition stats from
https://h1bgrader.com/employers/{slug}.

Used as a fallback when myvisajobs.com has no record.
"""
from __future__ import annotations

import re

import httpx
import structlog
from bs4 import BeautifulSoup

from app.scrapers._utils import USER_AGENT
from app.scrapers.myvisajobs import H1BData

log = structlog.get_logger()

_BASE = "https://h1bgrader.com"

# Grade → sponsorship likelihood mapping
# A+/A/B = sponsors, C/D/F = borderline/does not sponsor, no grade = unknown
_GRADE_TO_STATUS: dict[str, str] = {
    "A+": "sponsors",
    "A": "sponsors",
    "A-": "sponsors",
    "B+": "sponsors",
    "B": "sponsors",
    "B-": "sponsors",
    "C+": "unknown",
    "C": "unknown",
    "C-": "does_not_sponsor",
    "D+": "does_not_sponsor",
    "D": "does_not_sponsor",
    "D-": "does_not_sponsor",
    "F": "does_not_sponsor",
}

_RATE_RE = re.compile(r"(\d{1,3}(?:\.\d+)?)\s*%")
_COUNT_RE = re.compile(r"([\d,]+)")


def _slugify(name: str) -> str:
    """Convert a company name to an h1bgrader URL slug (lowercase-hyphenated)."""
    stripped = re.sub(
        r"\b(Inc\.?|LLC\.?|Corp\.?|Ltd\.?|Co\.?|L\.?P\.?)\s*$", "", name, flags=re.I
    ).strip()
    slug = re.sub(r"[^a-zA-Z0-9]+", "-", stripped).strip("-").lower()
    return slug


async def scrape(company_name: str) -> H1BData | None:
    """Return H1BData for *company_name*, or None if the site has no record."""
    slug = _slugify(company_name)
    url = f"{_BASE}/employers/{slug}"

    async with httpx.AsyncClient(
        headers={"User-Agent": USER_AGENT},
        follow_redirects=True,
        timeout=15,
    ) as client:
        try:
            resp = await client.get(url)
        except Exception as exc:
            log.warning("h1bgrader_request_failed", url=url, error=str(exc))
            return None

        if resp.status_code == 404:
            return None
        if resp.status_code != 200:
            log.warning("h1bgrader_bad_status", url=url, status=resp.status_code)
            return None

    return _parse(resp.text)


def _parse(html: str) -> H1BData | None:
    """Extract H1B stats from an h1bgrader employer page."""
    soup = BeautifulSoup(html, "html.parser")
    text = soup.get_text(" ", strip=True)

    grade = _extract_grade(soup)
    count = _extract_count(soup, text)
    rate = _extract_rate(soup, text)

    if grade is None and count is None and rate is None:
        return None

    # Derive status from grade if available, otherwise infer from count
    if grade and grade in _GRADE_TO_STATUS:
        status = _GRADE_TO_STATUS[grade]
    elif count is not None and count > 0:
        status = "sponsors"
    else:
        status = "unknown"

    return H1BData(
        h1b_status=status,
        h1b_count=count,
        h1b_approval_rate=f"{rate:.1f}%" if rate is not None else None,
        source="h1bgrader",
    )


def _extract_grade(soup: BeautifulSoup) -> str | None:
    """Pull the letter grade (e.g. 'A+', 'B-') from the page."""
    # h1bgrader typically renders the grade in a prominent heading or span
    for sel in [
        {"attrs": {"class": re.compile(r"grade", re.I)}},
        {"attrs": {"id": re.compile(r"grade", re.I)}},
        {"name": "h1"},
        {"name": "h2"},
    ]:
        el = soup.find(**sel)
        if el:
            raw = el.get_text(strip=True)
            m = re.search(r"\b([A-F][+\-]?)\b", raw)
            if m:
                return m.group(1)

    # Fallback: scan full text for "Grade: A+" pattern
    m = re.search(r"[Gg]rade[:\s]+([A-F][+\-]?)\b", soup.get_text(" ", strip=True))
    if m:
        return m.group(1)

    return None


def _extract_count(soup: BeautifulSoup, text: str) -> int | None:
    """Extract total petition / approval count."""
    # Table cell next to "Total", "Petitions", "Approvals", "Certified"
    for th in soup.find_all(["th", "td"]):
        label = th.get_text(strip=True).lower()
        if any(kw in label for kw in ("petition", "total", "approv", "certif")):
            nxt = th.find_next_sibling(["td", "th"])
            if nxt:
                raw = nxt.get_text(strip=True).replace(",", "")
                if raw.isdigit():
                    return int(raw)

    # Inline pattern: "N approvals" or "approved N"
    m = re.search(
        r"(?:total|filed|approved|certified)[^\d]{0,20}([\d,]{1,6})\b",
        text,
        re.I,
    )
    if m:
        val = int(m.group(1).replace(",", ""))
        if 1 <= val <= 100_000:
            return val

    return None


def _extract_rate(soup: BeautifulSoup, text: str) -> float | None:
    """Extract approval / certification rate percentage."""
    for th in soup.find_all(["th", "td"]):
        label = th.get_text(strip=True).lower()
        if any(kw in label for kw in ("approval", "certified", "acceptance", "rate")):
            nxt = th.find_next_sibling(["td", "th"])
            if nxt:
                m = _RATE_RE.search(nxt.get_text(strip=True))
                if m:
                    val = float(m.group(1))
                    if 0 <= val <= 100:
                        return val

    # Inline
    m = re.search(
        r"([\d]{1,3}(?:\.\d+)?)\s*%[^%]{0,30}(?:approv|certif|accept)",
        text,
        re.I,
    )
    if m:
        val = float(m.group(1))
        if 0 <= val <= 100:
            return val

    return None
