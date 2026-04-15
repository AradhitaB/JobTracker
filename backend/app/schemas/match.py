from __future__ import annotations

from pydantic import BaseModel


class MatchQuery(BaseModel):
    role: str
    company_name: str | None = None
    location: str | None = None
    description: str | None = None
    top_k: int = 5


class MatchResultItem(BaseModel):
    job_id: str
    role: str
    company_name: str | None
    location: str | None
    phase: str
    fuzzy_score: float
    semantic_score: float
    final_score: float

    model_config = {"from_attributes": True}


class MatchResponse(BaseModel):
    results: list[MatchResultItem]
