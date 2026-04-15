"""Embedding helpers for job records.

Encoding format: 384-dim float32 numpy array stored as raw bytes (LargeBinary).
The SentenceTransformer is called with ``normalize_embeddings=True`` so that
cosine similarity reduces to a simple dot product (faster, no division needed).
"""
from __future__ import annotations

import numpy as np


# ── Text construction ────────────────────────────────────────────────────────

def make_job_text(
    role: str,
    company_name: str | None = None,
    location: str | None = None,
    job_description: str | None = None,
) -> str:
    """Build the canonical text used for embedding a job."""
    parts: list[str] = [role or "Unknown Role"]
    if company_name:
        parts.append(company_name)
    if location:
        parts.append(location)
    if job_description:
        # Truncate to avoid overwhelming the 256-token limit of MiniLM
        parts.append(job_description[:600])
    return " | ".join(parts)


# ── Encode / decode ──────────────────────────────────────────────────────────

def encode(text: str, encoder: object) -> bytes:
    """Encode *text* into a normalised float32 embedding stored as raw bytes."""
    vec = encoder.encode(text, normalize_embeddings=True)  # type: ignore[union-attr]
    return vec.astype(np.float32).tobytes()


def decode(blob: bytes) -> np.ndarray:
    """Deserialise a stored embedding blob back to a numpy float32 array."""
    return np.frombuffer(blob, dtype=np.float32).copy()


# ── Similarity ───────────────────────────────────────────────────────────────

def cosine_sim(a: bytes, b: bytes) -> float:
    """Return cosine similarity in [−1, 1].

    Because both vectors are L2-normalised on encoding this equals the dot product.
    """
    return float(np.dot(decode(a), decode(b)))


# ── Convenience: embed a Job ORM object and store the blob ───────────────────

def embed_job(job: object, encoder: object) -> bytes:
    """Build the job text and return the embedding blob.

    The caller is responsible for assigning ``job.embedding`` and committing.
    """
    # Import here to avoid circular imports at module level
    from app.models.job import Job  # noqa: PLC0415

    j: Job = job  # type: ignore[assignment]
    # Try to resolve company name from the relationship if available
    company_name: str | None = None
    if j.company is not None:
        company_name = j.company.name
    text = make_job_text(j.role, company_name, j.location, j.job_description)
    return encode(text, encoder)
