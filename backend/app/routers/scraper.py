from __future__ import annotations

from fastapi import APIRouter

from app.dependencies import CurrentUser, DBSession, NLPDep
from app.schemas.job import JobResponse
from app.schemas.scraper import ScrapedJob, ScrapeRequest, ScrapeSaveRequest
from app.services import scraper_service
from app.services.job_service import create_job
from app.schemas.job import JobCreate

router = APIRouter(prefix="/scraper", tags=["scraper"])


@router.post("/url", response_model=ScrapedJob)
async def scrape_url(body: ScrapeRequest, _: CurrentUser) -> ScrapedJob:
    """Scrape a job posting URL and return extracted fields for review."""
    return await scraper_service.scrape_url(body.url)


@router.post("/url/save", response_model=JobResponse, status_code=201)
async def save_scraped_job(
    body: ScrapeSaveRequest,
    current_user: CurrentUser,
    db: DBSession,
    nlp: NLPDep,
) -> JobResponse:
    """Save a scraped job (after user review/edits) as a new Job record."""
    s = body.scraped

    # User overrides take precedence over scraped values
    job_data = JobCreate(
        role=body.role or s.role or "Unknown Role",
        industry=s.industry,
        location=body.location or s.location,
        remote_type=body.remote_type or s.remote_type,
        job_posting_url=s.url,
        job_description=s.job_description,
        comp_min=body.comp_min if body.comp_min is not None else s.comp_min,
        comp_max=body.comp_max if body.comp_max is not None else s.comp_max,
        comp_currency=s.comp_currency,
        level=body.level or s.level,
        sponsorship_status=s.sponsorship_status,
        job_posting_date=s.job_posting_date,
        phase=body.phase,
        notes=body.notes,
        company_id=body.company_id,
        source="scraper",
    )

    encoder = nlp.encoder if nlp else None
    job = await create_job(job_data, current_user, db, encoder=encoder)
    return JobResponse.model_validate(job)
