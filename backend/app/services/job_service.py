from __future__ import annotations

from datetime import UTC, datetime

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload
from dataclasses import dataclass

from app.core.exceptions import ForbiddenError, NotFoundError
from app.models.job import ApplicationEvent, Job
from app.models.user import User
from app.schemas.job import JobCreate, JobUpdate, PhaseUpdateRequest


async def _get_user_id(email: str, db: AsyncSession) -> str:
    result = await db.execute(select(User.id).where(User.email == email))
    uid = result.scalar_one_or_none()
    if uid is None:
        raise NotFoundError("User")
    return uid


async def list_jobs(
    user_email: str,
    db: AsyncSession,
    *,
    phase: str | None = None,
    search: str | None = None,
    date_from: str | None = None,
    date_to: str | None = None,
    page: int = 1,
    page_size: int = 50,
) -> tuple[list[Job], int]:
    user_id = await _get_user_id(user_email, db)
    q = select(Job).where(Job.user_id == user_id)

    if phase:
        q = q.where(Job.phase == phase)
    if search:
        like = f"%{search}%"
        q = q.where(Job.role.ilike(like))
    if date_from:
        q = q.where(Job.application_date >= date_from)
    if date_to:
        q = q.where(Job.application_date <= date_to)

    count_q = select(func.count()).select_from(q.subquery())
    total = (await db.execute(count_q)).scalar_one()

    q = q.order_by(Job.created_at.desc()).offset((page - 1) * page_size).limit(page_size)
    jobs = (await db.execute(q)).scalars().all()
    return list(jobs), total


async def get_job(job_id: str, user_email: str, db: AsyncSession) -> Job:
    user_id = await _get_user_id(user_email, db)
    result = await db.execute(
        select(Job).where(Job.id == job_id).options(selectinload(Job.events))
    )
    job = result.scalar_one_or_none()
    if job is None:
        raise NotFoundError("Job")
    if job.user_id != user_id:
        raise ForbiddenError()
    return job


_EMBEDDING_FIELDS = {"role", "location", "job_description"}


async def create_job(
    data: JobCreate,
    user_email: str,
    db: AsyncSession,
    encoder: object | None = None,
) -> Job:
    user_id = await _get_user_id(user_email, db)
    job = Job(user_id=user_id, **data.model_dump())
    if encoder is not None:
        from app.nlp.embedder import embed_job
        job.embedding = embed_job(job, encoder)
    db.add(job)
    await db.flush()
    _add_event(db, job.id, "phase_change", None, job.phase, "Job created")
    await db.commit()
    await db.refresh(job)
    return job


async def update_job(
    job_id: str,
    data: JobUpdate,
    user_email: str,
    db: AsyncSession,
    encoder: object | None = None,
) -> Job:
    job = await get_job(job_id, user_email, db)
    update_data = data.model_dump(exclude_unset=True)
    old_phase = job.phase
    for key, value in update_data.items():
        setattr(job, key, value)
    if "phase" in update_data and update_data["phase"] != old_phase:
        _add_event(db, job.id, "phase_change", old_phase, update_data["phase"])
    # Recompute embedding if any embedding-relevant field changed
    if encoder is not None and _EMBEDDING_FIELDS.intersection(update_data):
        from app.nlp.embedder import embed_job
        job.embedding = embed_job(job, encoder)
    await db.commit()
    await db.refresh(job)
    return job


async def delete_job(job_id: str, user_email: str, db: AsyncSession) -> None:
    job = await get_job(job_id, user_email, db)
    await db.delete(job)
    await db.commit()


async def update_phase(job_id: str, data: PhaseUpdateRequest, user_email: str, db: AsyncSession) -> Job:
    job = await get_job(job_id, user_email, db)
    old_phase = job.phase
    job.phase = data.phase
    job.phase_date = datetime.now(UTC).date()
    _add_event(db, job.id, "phase_change", old_phase, data.phase, data.notes)
    await db.commit()
    await db.refresh(job)
    return job


async def get_job_events(job_id: str, user_email: str, db: AsyncSession) -> list[ApplicationEvent]:
    job = await get_job(job_id, user_email, db)
    result = await db.execute(
        select(ApplicationEvent)
        .where(ApplicationEvent.job_id == job_id)
        .order_by(ApplicationEvent.occurred_at.asc())
    )
    return list(result.scalars().all())


async def reembed_jobs(
    user_email: str,
    db: AsyncSession,
    encoder: object,
    *,
    force: bool = False,
) -> dict[str, int]:
    """Recompute embeddings for jobs that are missing them (or all jobs if *force*).

    Returns ``{"reembedded": N, "skipped": M}`` where *skipped* is the number
    of jobs that already had embeddings and were not reprocessed.
    """
    from app.nlp.embedder import embed_job

    user_id = await _get_user_id(user_email, db)
    q = (
        select(Job)
        .where(Job.user_id == user_id)
        .options(selectinload(Job.company))
    )
    if not force:
        q = q.where(Job.embedding.is_(None))

    result = await db.execute(q)
    jobs = list(result.scalars().all())

    reembedded = 0
    skipped = 0
    for job in jobs:
        if not force and job.embedding is not None:
            skipped += 1
            continue
        job.embedding = embed_job(job, encoder)
        reembedded += 1

    if reembedded:
        await db.commit()

    return {"reembedded": reembedded, "skipped": skipped}


def _add_event(
    db: AsyncSession,
    job_id: str,
    event_type: str,
    from_phase: str | None,
    to_phase: str | None,
    notes: str | None = None,
) -> None:
    now = datetime.now(UTC).isoformat()
    event = ApplicationEvent(
        job_id=job_id,
        event_type=event_type,
        from_phase=from_phase,
        to_phase=to_phase,
        notes=notes,
        occurred_at=now,
        created_at=now,
    )
    db.add(event)
