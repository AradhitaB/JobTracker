"""Two-stage job matching: RapidFuzz fuzzy filter → semantic cosine rerank.

Scoring formula:
    final_score = 0.4 × fuzzy_ratio + 0.6 × cosine_similarity

Thresholds (on final_score, 0–1 scale):
    ≥ 0.80  → auto-match (update existing job)
    0.55–0.79 → needs user review (show top candidates)
    < 0.55  → treat as new record
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import numpy as np
from rapidfuzz import fuzz, process

from app.nlp.embedder import cosine_sim, decode, encode, make_job_text


@dataclass
class MatchCandidate:
    job_id: str
    fuzzy_score: float      # 0–1
    semantic_score: float   # 0–1 (−1 if no embedding available)
    final_score: float      # 0–1


def _fuzzy_key(role: str, company_name: str | None) -> str:
    return f"{role} {company_name or ''}".strip().lower()


def match(
    query_role: str,
    query_company: str | None,
    query_location: str | None,
    query_description: str | None,
    existing_jobs: list[Any],               # list[Job] ORM objects
    encoder: Any | None = None,
    top_k: int = 5,
    fuzzy_prefilter: int = 20,              # candidates after stage 1
) -> list[MatchCandidate]:
    """Return up to *top_k* ``MatchCandidate`` objects, best first.

    *encoder* is optional; if ``None``, only fuzzy scoring is used (semantic
    weight is redistributed: final = fuzzy score).
    """
    if not existing_jobs:
        return []

    query_key = _fuzzy_key(query_role, query_company)

    # ── Stage 1: fuzzy pre-filter ─────────────────────────────────────────────
    job_keys = [_fuzzy_key(j.role, j.company.name if j.company else None) for j in existing_jobs]

    results = process.extract(
        query_key,
        job_keys,
        scorer=fuzz.token_sort_ratio,
        limit=fuzzy_prefilter,
        score_cutoff=30,        # low cutoff — semantic pass will re-rank
    )
    if not results:
        return []

    # (matched_string, score, index)
    candidates = [(existing_jobs[idx], raw_score / 100.0) for _, raw_score, idx in results]

    # ── Stage 2: semantic rerank ──────────────────────────────────────────────
    if encoder is not None:
        query_text = make_job_text(query_role, query_company, query_location, query_description)
        query_vec = decode(encode(query_text, encoder))

        scored: list[MatchCandidate] = []
        for job, fuzzy in candidates:
            if job.embedding:
                job_vec = decode(job.embedding)
                sem = float(np.dot(query_vec, job_vec))   # vectors are normalised
            else:
                sem = fuzzy   # no embedding yet → use fuzzy as proxy
            final = 0.4 * fuzzy + 0.6 * sem
            scored.append(MatchCandidate(
                job_id=job.id,
                fuzzy_score=fuzzy,
                semantic_score=sem,
                final_score=final,
            ))
    else:
        # Fuzzy-only mode (NLP models not loaded)
        scored = [
            MatchCandidate(job_id=job.id, fuzzy_score=fuzzy, semantic_score=-1.0, final_score=fuzzy)
            for job, fuzzy in candidates
        ]

    scored.sort(key=lambda c: c.final_score, reverse=True)
    return scored[:top_k]
