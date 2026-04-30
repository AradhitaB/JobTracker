"""H1B data endpoints.

POST /api/companies/{company_id}/h1b/refresh
    Force-refresh H1B data for a company (ignores 24h cache).
    Returns H1BResponse.

GET /api/companies/{company_id}/h1b
    Return cached H1B data (re-scrapes only if stale).
    Returns H1BResponse.
"""
from __future__ import annotations

from fastapi import APIRouter

from app.dependencies import CurrentUser, DBSession
from app.schemas.company import H1BResponse
from app.services import company_service, h1b_service

router = APIRouter(prefix="/companies", tags=["h1b"])


@router.post("/{company_id}/h1b/refresh", response_model=H1BResponse)
async def refresh_h1b(
    company_id: str,
    _: CurrentUser,
    db: DBSession,
) -> H1BResponse:
    """Force-refresh H1B sponsorship data from myvisajobs / h1bgrader."""
    company = await company_service.get_company(company_id, db)
    data = await h1b_service.fetch_h1b(company, db, force=True)
    return H1BResponse(
        company_id=company.id,
        company_name=company.name,
        h1b_status=data.h1b_status,
        h1b_count=data.h1b_count,
        h1b_approval_rate=data.h1b_approval_rate,
        h1b_last_scraped=company.h1b_last_scraped,
        source=data.source,
    )


@router.get("/{company_id}/h1b", response_model=H1BResponse)
async def get_h1b(
    company_id: str,
    _: CurrentUser,
    db: DBSession,
) -> H1BResponse:
    """Return H1B data for a company, re-scraping only if the cache is stale (>24h)."""
    company = await company_service.get_company(company_id, db)
    data = await h1b_service.fetch_h1b(company, db, force=False)
    return H1BResponse(
        company_id=company.id,
        company_name=company.name,
        h1b_status=data.h1b_status,
        h1b_count=data.h1b_count,
        h1b_approval_rate=data.h1b_approval_rate,
        h1b_last_scraped=company.h1b_last_scraped,
        source=data.source,
    )
