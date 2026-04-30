#!/usr/bin/env python
"""Backfill semantic embeddings for all jobs that don't have one yet.

Run from the project root (with .venv active):

    python scripts/backfill_embeddings.py

Options:
    --batch N   Process N jobs per commit (default: 50)
    --force     Re-embed even jobs that already have an embedding
"""
from __future__ import annotations

import argparse
import asyncio
import sys
from pathlib import Path

# Allow importing the backend app from the project root
sys.path.insert(0, str(Path(__file__).parent.parent / "backend"))


async def main(batch_size: int, force: bool) -> None:
    from sqlalchemy import select
    from sqlalchemy.orm import selectinload

    from app.core.database import AsyncSessionLocal
    from app.models.job import Job
    from app.nlp.embedder import embed_job
    from app.nlp.loader import load_models

    print("Loading NLP models…")
    nlp = load_models()
    encoder = nlp.encoder

    async with AsyncSessionLocal() as db:
        q = select(Job).options(selectinload(Job.company))
        if not force:
            q = q.where(Job.embedding.is_(None))
        q = q.order_by(Job.created_at)

        result = await db.execute(q)
        jobs = list(result.scalars().all())

    if not jobs:
        print("No jobs to backfill.")
        return

    print(f"Backfilling {len(jobs)} jobs (batch_size={batch_size})…")
    done = 0

    for i in range(0, len(jobs), batch_size):
        chunk = jobs[i : i + batch_size]
        async with AsyncSessionLocal() as db:
            # Re-attach objects to this session
            for job in chunk:
                job = await db.merge(job)
                job.embedding = embed_job(job, encoder)
            await db.commit()
        done += len(chunk)
        print(f"  {done}/{len(jobs)} done")

    print("Backfill complete.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--batch", type=int, default=50)
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()
    asyncio.run(main(args.batch, args.force))
