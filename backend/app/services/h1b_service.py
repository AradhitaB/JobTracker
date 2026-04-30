"""H1B sponsorship lookup service.

Orchestrates myvisajobs.com and h1bgrader.com scrapers with a 24-hour cache
backed by the Company model's h1b_* columns.

Usage:
    data = await fetch_h1b(company, db)          # respects 24h cache
    data = await fetch_h1b(company, db, force=True)  # always re-scrapes
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

import structlog
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.company import Company
from app.scrapers import h1bgrader, myvisajobs
from app.scrapers.myvisajobs import H1BData

log = structlog.get_logger()

_CACHE_TTL = timedelta(hours=24)


async def fetch_h1b(
    company: Company,
    db: AsyncSession,
    *,
    force: bool = False,
) -> H1BData:
    """Return H1B data for *company*, re-scraping if the cache is stale or *force* is True.

    Always writes the result back to the Company row and commits.
    Returns an H1BData even on scraper failure (status="unknown", source="cache" or "error").
    """
    now = datetime.now(tz=timezone.utc)

    # ── Cache hit ─────────────────────────────────────────────────────────────
    if not force and company.h1b_last_scraped is not None:
        age = now - company.h1b_last_scraped.replace(tzinfo=timezone.utc)
        if age < _CACHE_TTL:
            log.debug(
                "h1b_cache_hit",
                company_id=company.id,
                age_seconds=int(age.total_seconds()),
            )
            return H1BData(
                h1b_status=company.h1b_status or "unknown",
                h1b_count=company.h1b_count,
                h1b_approval_rate=company.h1b_approval_rate,
                source="cache",
            )

    # ── Scrape ────────────────────────────────────────────────────────────────
    data = await _scrape(company.name)

    # ── Persist ───────────────────────────────────────────────────────────────
    company.h1b_status = data.h1b_status
    company.h1b_count = data.h1b_count
    company.h1b_approval_rate = data.h1b_approval_rate
    company.h1b_last_scraped = now
    await db.commit()
    await db.refresh(company)

    return data


async def _scrape(company_name: str) -> H1BData:
    """Try myvisajobs first, fall back to h1bgrader, return 'unknown' on total failure."""
    # 1. myvisajobs
    try:
        data = await myvisajobs.scrape(company_name)
        if data is not None:
            log.info("h1b_scraped", company=company_name, source="myvisajobs", status=data.h1b_status)
            return data
    except Exception as exc:
        log.warning("h1b_myvisajobs_error", company=company_name, error=str(exc))

    # 2. h1bgrader fallback
    try:
        data = await h1bgrader.scrape(company_name)
        if data is not None:
            log.info("h1b_scraped", company=company_name, source="h1bgrader", status=data.h1b_status)
            return data
    except Exception as exc:
        log.warning("h1b_h1bgrader_error", company=company_name, error=str(exc))

    # 3. Total failure — return unknown so the caller still gets something
    log.warning("h1b_no_data", company=company_name)
    return H1BData(
        h1b_status="unknown",
        h1b_count=None,
        h1b_approval_rate=None,
        source="error",
    )
