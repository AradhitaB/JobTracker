from __future__ import annotations

from fastapi import APIRouter

from app.dependencies import CurrentUser, DBSession, NLPDep
from app.schemas.match import MatchQuery, MatchResponse, MatchResultItem
from app.services import match_service

router = APIRouter(prefix="/match", tags=["match"])


@router.post("/query", response_model=MatchResponse)
async def query_match(
    body: MatchQuery,
    current_user: CurrentUser,
    db: DBSession,
    nlp: NLPDep,
) -> MatchResponse:
    """Find existing jobs that best match the supplied query fields."""
    pairs = await match_service.find_matches(
        user_email=current_user,
        role=body.role,
        company_name=body.company_name,
        location=body.location,
        description=body.description,
        db=db,
        encoder=nlp.encoder if nlp else None,
        top_k=body.top_k,
    )

    items = [
        MatchResultItem(
            job_id=job.id,
            role=job.role,
            company_name=job.company.name if job.company else None,
            location=job.location,
            phase=job.phase,
            fuzzy_score=round(candidate.fuzzy_score, 4),
            semantic_score=round(candidate.semantic_score, 4),
            final_score=round(candidate.final_score, 4),
        )
        for job, candidate in pairs
    ]
    return MatchResponse(results=items)
