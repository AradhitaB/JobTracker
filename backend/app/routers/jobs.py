from __future__ import annotations

from fastapi import APIRouter, Query

from app.dependencies import CurrentUser, DBSession, NLPDep
from app.schemas.job import (
    ApplicationEventResponse,
    JobCreate,
    JobListResponse,
    JobResponse,
    JobUpdate,
    PhaseUpdateRequest,
)
from app.services import job_service

router = APIRouter(prefix="/jobs", tags=["jobs"])


@router.get("", response_model=JobListResponse)
async def list_jobs(
    current_user: CurrentUser,
    db: DBSession,
    phase: str | None = Query(default=None),
    search: str | None = Query(default=None),
    date_from: str | None = Query(default=None),
    date_to: str | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=200),
) -> JobListResponse:
    jobs, total = await job_service.list_jobs(
        current_user, db, phase=phase, search=search,
        date_from=date_from, date_to=date_to, page=page, page_size=page_size,
    )
    return JobListResponse(
        items=[JobResponse.model_validate(j) for j in jobs],
        total=total, page=page, page_size=page_size,
    )


@router.post("", response_model=JobResponse, status_code=201)
async def create_job(body: JobCreate, current_user: CurrentUser, db: DBSession, nlp: NLPDep) -> JobResponse:
    encoder = nlp.encoder if nlp else None
    job = await job_service.create_job(body, current_user, db, encoder=encoder)
    return JobResponse.model_validate(job)


@router.get("/{job_id}", response_model=JobResponse)
async def get_job(job_id: str, current_user: CurrentUser, db: DBSession) -> JobResponse:
    job = await job_service.get_job(job_id, current_user, db)
    return JobResponse.model_validate(job)


@router.patch("/{job_id}", response_model=JobResponse)
async def update_job(job_id: str, body: JobUpdate, current_user: CurrentUser, db: DBSession, nlp: NLPDep) -> JobResponse:
    encoder = nlp.encoder if nlp else None
    job = await job_service.update_job(job_id, body, current_user, db, encoder=encoder)
    return JobResponse.model_validate(job)


@router.delete("/{job_id}", status_code=204)
async def delete_job(job_id: str, current_user: CurrentUser, db: DBSession) -> None:
    await job_service.delete_job(job_id, current_user, db)


@router.post("/{job_id}/phase", response_model=JobResponse)
async def update_phase(job_id: str, body: PhaseUpdateRequest, current_user: CurrentUser, db: DBSession) -> JobResponse:
    job = await job_service.update_phase(job_id, body, current_user, db)
    return JobResponse.model_validate(job)


@router.get("/{job_id}/events", response_model=list[ApplicationEventResponse])
async def get_events(job_id: str, current_user: CurrentUser, db: DBSession) -> list[ApplicationEventResponse]:
    events = await job_service.get_job_events(job_id, current_user, db)
    return [ApplicationEventResponse.model_validate(e) for e in events]
