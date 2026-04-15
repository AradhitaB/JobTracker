"""High-level match service: given a query, find best-matching existing jobs."""
from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.job import Job
from app.models.user import User
from app.nlp.matcher import MatchCandidate, match


async def find_matches(
    user_email: str,
    role: str,
    company_name: str | None,
    location: str | None,
    description: str | None,
    db: AsyncSession,
    encoder: object | None = None,
    top_k: int = 5,
) -> list[tuple[Job, MatchCandidate]]:
    """Return [(Job, MatchCandidate)] sorted by final_score descending."""
    uid_result = await db.execute(select(User.id).where(User.email == user_email))
    user_id = uid_result.scalar_one_or_none()
    if user_id is None:
        return []

    jobs_result = await db.execute(
        select(Job)
        .where(Job.user_id == user_id)
        .options(selectinload(Job.company))
    )
    existing_jobs = list(jobs_result.scalars().all())

    candidates = match(
        query_role=role,
        query_company=company_name,
        query_location=location,
        query_description=description,
        existing_jobs=existing_jobs,
        encoder=encoder,
        top_k=top_k,
    )

    job_map = {j.id: j for j in existing_jobs}
    return [(job_map[c.job_id], c) for c in candidates if c.job_id in job_map]
