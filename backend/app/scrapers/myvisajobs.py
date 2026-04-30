"""H1B data scraper for myvisajobs.com.

Fetches petition count and approval rate for a company by trying
/Visa-Sponsor/{slug}/{year}.htm for recent years.

Returns H1BData with status "sponsors" | "does_not_sponsor" | "unknown".
"""
from __future__ import annotations

import re
from dataclasses import dataclass

import httpx
import structlog
from bs4 import BeautifulSoup

from app.scrapers._utils import USER_AGENT

log = structlog.get_logger()

_BASE = "https://www.myvisajobs.com"
_YEARS = [2024, 2023, 2022]

# Patterns for approval-rate text, e.g. "95.2%" or "95%"
_RATE_RE = re.compile(r"(\d{1,3}(?:\.\d+)?)\s*%")
# Patterns for petition counts, e.g. "1,234" or "1234"
_COUNT_RE = re.compile(r"([\d,]+)")


@dataclass
class H1BData:
    h1b_status: str  # "sponsors" | "does_not_sponsor" | "unknown"
    h1b_count: int | None
    h1b_approval_rate: str | None
    source: str


def _slugify(name: str) -> str:
    """Convert a company name to a myvisajobs URL slug (Title-Case-Hyphenated)."""
    # Strip common legal suffixes that are often absent from slugs
    stripped = re.sub(
        r"\b(Inc\.?|LLC\.?|Corp\.?|Ltd\.?|Co\.?|L\.?P\.?)\s*$", "", name, flags=re.I
    ).strip()
    # Title-case and replace whitespace/special chars with hyphens
    words = re.split(r"[^a-zA-Z0-9]+", stripped)
    slug = "-".join(w.capitalize() for w in words if w)
    return slug


async def scrape(company_name: str) -> H1BData | None:
    """Return H1BData for *company_name*, or None if the site has no record."""
    slug = _slugify(company_name)

    async with httpx.AsyncClient(
        headers={"User-Agent": USER_AGENT},
        follow_redirects=True,
        timeout=15,
    ) as client:
        for year in _YEARS:
            url = f"{_BASE}/Visa-Sponsor/{slug}/{year}.htm"
            try:
                resp = await client.get(url)
            except Exception as exc:
                log.warning("myvisajobs_request_failed", url=url, error=str(exc))
                return None

            if resp.status_code == 404:
                continue
            if resp.status_code != 200:
                log.warning("myvisajobs_bad_status", url=url, status=resp.status_code)
                return None

            data = _parse(resp.text, company_name)
            if data:
                return data

    # No page found for any year — company doesn't appear on myvisajobs
    return None


def _parse(html: str, company_name: str) -> H1BData | None:
    """Extract H1B stats from the myvisajobs company page HTML."""
    soup = BeautifulSoup(html, "html.parser")
    text = soup.get_text(" ", strip=True)

    # Detect "does not sponsor" signal
    if re.search(r"no h.?1.?b|did not file|0 petition|no petition", text, re.I):
        return H1BData(
            h1b_status="does_not_sponsor",
            h1b_count=0,
            h1b_approval_rate=None,
            source="myvisajobs",
        )

    # Look for petition count — myvisajobs typically shows a summary line like
    # "Acme Corp filed 1,234 H1B visa petitions..."
    count = _extract_count(soup, text)
    rate = _extract_rate(soup, text)

    if count is None and rate is None:
        # Page loaded but no recognisable stats — treat as unknown
        return H1BData(
            h1b_status="unknown",
            h1b_count=None,
            h1b_approval_rate=None,
            source="myvisajobs",
        )

    status = "sponsors" if (count is not None and count > 0) else "unknown"
    return H1BData(
        h1b_status=status,
        h1b_count=count,
        h1b_approval_rate=f"{rate:.1f}%" if rate is not None else None,
        source="myvisajobs",
    )


def _extract_count(soup: BeautifulSoup, text: str) -> int | None:
    """Try several patterns to pull the petition count."""
    # 1. A table cell immediately following a "Total Petitions" or "H1B Petitions" header
    for th in soup.find_all(["th", "td"]):
        label = th.get_text(strip=True).lower()
        if "petition" in label or "total" in label:
            nxt = th.find_next_sibling(["td", "th"])
            if nxt:
                raw = nxt.get_text(strip=True).replace(",", "")
                if raw.isdigit():
                    return int(raw)

    # 2. Inline pattern: "filed N h1b" or "N h1b petitions"
    m = re.search(
        r"(?:filed|received|submitted|total)[^\d]{0,30}([\d,]+)[^\d]{0,15}(?:h.?1.?b|petition|appli)",
        text,
        re.I,
    )
    if m:
        return int(m.group(1).replace(",", ""))

    # 3. Any stand-alone large number near "petition" keyword
    for m in re.finditer(r"\b([\d,]{3,})\b", text):
        raw = int(m.group(1).replace(",", ""))
        # Plausible petition count range (1 – 100k)
        if 1 <= raw <= 100_000:
            surrounding = text[max(0, m.start() - 60) : m.end() + 60].lower()
            if "petition" in surrounding or "h1b" in surrounding or "h-1b" in surrounding:
                return raw

    return None


def _extract_rate(soup: BeautifulSoup, text: str) -> float | None:
    """Try to pull an approval/acceptance rate percentage."""
    # 1. Table cell next to "Approval Rate" / "Acceptance Rate"
    for th in soup.find_all(["th", "td"]):
        label = th.get_text(strip=True).lower()
        if "approval" in label or "acceptance" in label or "certified" in label:
            nxt = th.find_next_sibling(["td", "th"])
            if nxt:
                m = _RATE_RE.search(nxt.get_text(strip=True))
                if m:
                    return float(m.group(1))

    # 2. Inline: "XX% approval" or "approved XX%"
    m = re.search(
        r"([\d]{1,3}(?:\.\d+)?)\s*%[^%]{0,30}(?:approv|certif|accept)",
        text,
        re.I,
    )
    if m:
        return float(m.group(1))
    m = re.search(
        r"(?:approv|certif|accept)[^%]{0,30}([\d]{1,3}(?:\.\d+)?)\s*%",
        text,
        re.I,
    )
    if m:
        return float(m.group(1))

    return None
