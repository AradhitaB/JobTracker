"""Scraper service: SSRF guard, robots.txt check, adapter routing, rate limiting."""
from __future__ import annotations

import asyncio
import ipaddress
import re
import time
from urllib.parse import urlparse
from urllib.robotparser import RobotFileParser

import httpx
import structlog

from app.core.exceptions import ForbiddenError, UnprocessableError
from app.schemas.scraper import ScrapedJob
from app.scrapers.base import BaseScraper
from app.scrapers.generic import GenericScraper
from app.scrapers.greenhouse import GreenhouseScraper
from app.scrapers.lever import LeverScraper
from app.scrapers.linkedin import LinkedInScraper
from app.scrapers.workday import WorkdayScraper

log = structlog.get_logger()

# ── SSRF: private / reserved IP ranges ───────────────────────────────────────
_PRIVATE_NETWORKS = [
    ipaddress.ip_network("10.0.0.0/8"),
    ipaddress.ip_network("172.16.0.0/12"),
    ipaddress.ip_network("192.168.0.0/16"),
    ipaddress.ip_network("127.0.0.0/8"),
    ipaddress.ip_network("169.254.0.0/16"),  # link-local
    ipaddress.ip_network("::1/128"),           # IPv6 loopback
    ipaddress.ip_network("fc00::/7"),          # IPv6 ULA
    ipaddress.ip_network("fe80::/10"),         # IPv6 link-local
    ipaddress.ip_network("100.64.0.0/10"),     # CGN
    ipaddress.ip_network("0.0.0.0/8"),
]

_BLOCKED_HOSTNAMES = frozenset(
    ["localhost", "metadata.google.internal", "169.254.169.254"]
)

# ── Per-domain rate limiting (min seconds between requests to same host) ──────
_DOMAIN_LAST_REQUEST: dict[str, float] = {}
_DOMAIN_RATE_LIMIT = 2.0  # seconds

# ── Robots.txt cache ──────────────────────────────────────────────────────────
_ROBOTS_CACHE: dict[str, tuple[float, bool]] = {}  # host -> (expires_at, allowed)
_ROBOTS_TTL = 3600  # 1 hour

# ── Adapter registry (order matters — specific before generic) ────────────────
_ADAPTERS: list[BaseScraper] = [
    GreenhouseScraper(),
    LeverScraper(),
    WorkdayScraper(),
    LinkedInScraper(),
    GenericScraper(),  # always last
]


async def scrape_url(url: str) -> ScrapedJob:
    """Main entry point. Validates, checks robots.txt, then routes to adapter."""
    _guard_ssrf(url)
    await _check_robots(url)
    await _rate_limit(url)

    adapter = _pick_adapter(url)
    log.info("scraping", url=url, adapter=adapter.name)

    try:
        result = await adapter.scrape(url)
    except httpx.HTTPStatusError as exc:
        raise UnprocessableError(
            f"Job board returned {exc.response.status_code} for that URL"
        ) from exc
    except Exception as exc:
        log.warning("scrape_failed", url=url, adapter=adapter.name, error=str(exc))
        raise UnprocessableError(f"Could not scrape that URL: {exc}") from exc

    return result


# ── SSRF guard ────────────────────────────────────────────────────────────────

def _guard_ssrf(url: str) -> None:
    parsed = urlparse(url)

    if parsed.scheme not in ("http", "https"):
        raise ForbiddenError("Only http/https URLs are allowed")

    host = parsed.hostname or ""
    if not host:
        raise ForbiddenError("URL has no hostname")

    if host.lower() in _BLOCKED_HOSTNAMES:
        raise ForbiddenError("Requests to that host are not allowed")

    # Reject bare IP addresses in the URL (before DNS resolution)
    try:
        addr = ipaddress.ip_address(host)
        for net in _PRIVATE_NETWORKS:
            if addr in net:
                raise ForbiddenError("Requests to private/internal IP ranges are not allowed")
    except ValueError:
        pass  # not an IP literal — hostname, proceed

    # Reject numeric-only labels that look like IPs written differently
    if re.match(r"^\d{1,3}(\.\d{1,3}){3}$", host):
        raise ForbiddenError("Requests to numeric IP addresses are not allowed")


# ── robots.txt ────────────────────────────────────────────────────────────────

async def _check_robots(url: str) -> None:
    parsed = urlparse(url)
    host = parsed.netloc
    now = time.time()

    if host in _ROBOTS_CACHE:
        expires, allowed = _ROBOTS_CACHE[host]
        if now < expires:
            if not allowed:
                raise ForbiddenError(f"robots.txt disallows scraping {host}")
            return

    robots_url = f"{parsed.scheme}://{host}/robots.txt"
    allowed = True
    try:
        async with httpx.AsyncClient(timeout=5) as client:
            resp = await client.get(robots_url)
        if resp.status_code == 200:
            parser = RobotFileParser()
            parser.parse(resp.text.splitlines())
            allowed = parser.can_fetch("*", url)
    except Exception:
        allowed = True  # if we can't fetch robots.txt, assume allowed

    _ROBOTS_CACHE[host] = (now + _ROBOTS_TTL, allowed)

    if not allowed:
        raise ForbiddenError(f"robots.txt disallows scraping {host}")


# ── Per-domain rate limiting ──────────────────────────────────────────────────

async def _rate_limit(url: str) -> None:
    host = urlparse(url).netloc
    last = _DOMAIN_LAST_REQUEST.get(host, 0)
    wait = _DOMAIN_RATE_LIMIT - (time.time() - last)
    if wait > 0:
        await asyncio.sleep(wait)
    _DOMAIN_LAST_REQUEST[host] = time.time()


# ── Adapter selection ─────────────────────────────────────────────────────────

def _pick_adapter(url: str) -> BaseScraper:
    for adapter in _ADAPTERS:
        if adapter.can_handle(url):
            return adapter
    return _ADAPTERS[-1]  # GenericScraper
