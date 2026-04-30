"""Email crawl orchestration.

Architecture:
  POST /api/crawl/trigger → creates EmailCrawlLog, fires asyncio.create_task
  GET  /api/crawl/{log_id}/progress → SSE stream (reads from in-memory queue)

Progress events (JSON):
  {"type": "progress", "emails_processed": N, "jobs_created": N, "jobs_updated": N}
  {"type": "done",     "emails_processed": N, "jobs_created": N, "jobs_updated": N}
  {"type": "error",    "message": "..."}
"""
from __future__ import annotations

import asyncio
import json
import logging
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime
from types import SimpleNamespace
from typing import AsyncIterator

from sqlalchemy import select, update
from sqlalchemy.orm import selectinload

from app.core.database import AsyncSessionLocal
from app.models.email_account import EmailAccount, EmailCrawlLog
from app.models.job import Job
from app.models.user import User

log = logging.getLogger(__name__)

# ── In-memory progress store ──────────────────────────────────────────────────
# log_id → list of already-emitted events (for late-joiners)
_history: dict[str, list[str]] = {}
# log_id → list of active queues (one per connected SSE client)
_queues: dict[str, list[asyncio.Queue[str | None]]] = {}

_DONE_SENTINEL = None   # put into queue to signal stream end


def _emit(log_id: str, event: dict) -> None:
    payload = f"data: {json.dumps(event)}\n\n"
    _history.setdefault(log_id, []).append(payload)
    for q in _queues.get(log_id, []):
        q.put_nowait(payload)


def _close_stream(log_id: str) -> None:
    for q in _queues.get(log_id, []):
        q.put_nowait(_DONE_SENTINEL)


# ── Public: SSE stream ────────────────────────────────────────────────────────

async def progress_stream(log_id: str) -> AsyncIterator[str]:
    """Async generator yielding SSE data frames for the given crawl log."""
    # First send buffered history so late-joining clients catch up
    for payload in _history.get(log_id, []):
        yield payload

    q: asyncio.Queue[str | None] = asyncio.Queue()
    _queues.setdefault(log_id, []).append(q)

    try:
        while True:
            try:
                item = await asyncio.wait_for(q.get(), timeout=30)
            except asyncio.TimeoutError:
                yield ": heartbeat\n\n"
                continue
            if item is _DONE_SENTINEL:
                break
            yield item
    finally:
        bucket = _queues.get(log_id, [])
        try:
            bucket.remove(q)
        except ValueError:
            pass
        if not bucket:
            _queues.pop(log_id, None)


# ── Public: create log record and kick off background task ────────────────────

async def trigger_crawl(
    account_id: str,
    user_email: str,
    db_session,                 # AsyncSession — used only for log creation
    nlp_models,                 # NLPModels | None
) -> EmailCrawlLog:
    from app.core.exceptions import NotFoundError, UnprocessableError

    # Verify account belongs to user
    uid_result = await db_session.execute(select(User.id).where(User.email == user_email))
    user_id = uid_result.scalar_one()

    acc_result = await db_session.execute(
        select(EmailAccount).where(EmailAccount.id == account_id, EmailAccount.user_id == user_id)
    )
    account = acc_result.scalar_one_or_none()
    if account is None:
        raise NotFoundError("EmailAccount")

    # Guard: reject if a crawl is already running for this account
    running = (await db_session.execute(
        select(EmailCrawlLog)
        .where(
            EmailCrawlLog.email_account_id == account_id,
            EmailCrawlLog.status == "running",
        )
        .limit(1)
    )).scalar_one_or_none()
    if running is not None:
        raise UnprocessableError("A crawl is already in progress for this account")

    crawl_log = EmailCrawlLog(
        email_account_id=account_id,
        started_at=datetime.now(UTC),
        status="running",
    )
    db_session.add(crawl_log)
    await db_session.commit()
    await db_session.refresh(crawl_log)

    _history[crawl_log.id] = []

    # Fire background task
    asyncio.create_task(
        _run_crawl(crawl_log.id, account_id, user_id, nlp_models),
        name=f"crawl-{crawl_log.id}",
    )

    return crawl_log


# ── Background crawl task ─────────────────────────────────────────────────────

async def _run_crawl(
    log_id: str,
    account_id: str,
    user_id: str,
    nlp_models,
) -> None:
    emails_processed = 0
    jobs_created = 0
    jobs_updated = 0

    try:
        async with AsyncSessionLocal() as db:
            account = (await db.execute(
                select(EmailAccount).where(EmailAccount.id == account_id)
            )).scalar_one()

            since = account.last_crawl_at or (
                datetime.now(UTC) - __import__("datetime").timedelta(days=account.initial_lookback_days)
            )

            # Load existing jobs for fuzzy/semantic matching
            jobs_result = await db.execute(
                select(Job)
                .where(Job.user_id == user_id)
                .options(selectinload(Job.company))
            )
            existing_jobs: list = list(jobs_result.scalars().all())

        # Run IMAP fetch in thread pool (synchronous imaplib)
        from app.services.email_service import fetch_emails_since

        loop = asyncio.get_event_loop()
        emails_iter = await loop.run_in_executor(
            None,
            lambda: list(fetch_emails_since(account, since))
        )

        # Persist refreshed OAuth token if it changed during the IMAP fetch
        if account.auth_type == "oauth2" and account.oauth_access_token_enc:
            async with AsyncSessionLocal() as db:
                await db.execute(
                    update(EmailAccount)
                    .where(EmailAccount.id == account_id)
                    .values(
                        oauth_access_token_enc=account.oauth_access_token_enc,
                        oauth_token_expiry=account.oauth_token_expiry,
                    )
                )
                await db.commit()

        for uid, subject, body, date_str, message_id in emails_iter:
            try:
                created, updated, new_job = await _process_email(
                    uid=uid,
                    subject=subject,
                    body=body,
                    date_str=date_str,
                    message_id=message_id,
                    account_id=account_id,
                    user_id=user_id,
                    existing_jobs=existing_jobs,
                    nlp_models=nlp_models,
                )
                jobs_created += created
                jobs_updated += updated
                # Keep the matching pool current within this crawl run
                if new_job is not None:
                    existing_jobs.append(new_job)
            except Exception as exc:
                log.warning(f"Skipped email uid={uid}: {exc}")

            emails_processed += 1
            _emit(log_id, {
                "type": "progress",
                "emails_processed": emails_processed,
                "total": len(emails_iter),
                "jobs_created": jobs_created,
                "jobs_updated": jobs_updated,
            })
            await asyncio.sleep(0)   # yield to event loop

        # Update last_crawl_at and log
        async with AsyncSessionLocal() as db:
            account_row = (await db.execute(
                select(EmailAccount).where(EmailAccount.id == account_id)
            )).scalar_one()
            account_row.last_crawl_at = datetime.now(UTC)

            crawl_log = (await db.execute(
                select(EmailCrawlLog).where(EmailCrawlLog.id == log_id)
            )).scalar_one()
            crawl_log.status = "done"
            crawl_log.completed_at = datetime.now(UTC)
            crawl_log.emails_processed = emails_processed
            crawl_log.jobs_created = jobs_created
            crawl_log.jobs_updated = jobs_updated
            await db.commit()

        _emit(log_id, {
            "type": "done",
            "emails_processed": emails_processed,
            "jobs_created": jobs_created,
            "jobs_updated": jobs_updated,
        })

    except Exception as exc:
        log.error(f"Crawl {log_id} failed: {exc}", exc_info=True)
        async with AsyncSessionLocal() as db:
            crawl_log = (await db.execute(
                select(EmailCrawlLog).where(EmailCrawlLog.id == log_id)
            )).scalar_one_or_none()
            if crawl_log:
                crawl_log.status = "failed"
                crawl_log.completed_at = datetime.now(UTC)
                crawl_log.error_message = str(exc)[:900]
                await db.commit()
        _emit(log_id, {"type": "error", "message": str(exc)})
    finally:
        _close_stream(log_id)


def _parse_email_date(date_str: str) -> datetime.date | None:  # type: ignore[name-defined]
    """Parse an RFC 2822 email date string into a date, or None on failure."""
    try:
        return parsedate_to_datetime(date_str).date()
    except Exception:
        return None


async def _process_email(
    uid: str,
    subject: str,
    body: str,
    date_str: str,
    message_id: str,
    account_id: str,
    user_id: str,
    existing_jobs: list,
    nlp_models,
) -> tuple[int, int, object | None]:
    """Parse one email and create/update a Job.

    Returns (created, updated, new_job_or_None).
    new_job_or_None is a lightweight namespace with the fields needed for
    subsequent NLP matching within the same crawl run.
    """
    from app.email_parsers.classifier import classify, EMAIL_TYPE_TO_PHASE
    from app.email_parsers.job_extractor import extract
    from app.nlp.matcher import match as nlp_match
    from app.nlp.embedder import encode, make_job_text
    from datetime import date as date_type

    email_type = classify(subject, body)
    if email_type == "other":
        return 0, 0, None

    nlp = nlp_models.nlp if nlp_models else None
    encoder = nlp_models.encoder if nlp_models else None

    fields = extract(subject, body, nlp)
    phase = EMAIL_TYPE_TO_PHASE[email_type]
    email_date = _parse_email_date(date_str)

    # Need at least a role or company to do anything useful
    if not fields.role and not fields.company_name:
        return 0, 0, None

    role = fields.role or "Unknown Role"

    async with AsyncSessionLocal() as db:
        # ── Deduplication: skip emails already processed ──────────────────────
        if message_id:
            existing = (await db.execute(
                select(Job).where(
                    Job.user_id == user_id,
                    Job.source_message_id == message_id,
                )
            )).scalar_one_or_none()
            if existing is not None:
                return 0, 0, None

        # ── Match against existing jobs ───────────────────────────────────────
        candidates = nlp_match(
            query_role=role,
            query_company=fields.company_name,
            query_location=fields.location,
            query_description=body[:500],
            existing_jobs=existing_jobs,
            encoder=encoder,
            top_k=1,
        )

        if candidates and candidates[0].final_score >= 0.55:
            # Update existing job's phase (only advance, never retreat in pipeline order)
            best = candidates[0]
            job_result = await db.execute(select(Job).where(Job.id == best.job_id))
            job = job_result.scalar_one_or_none()
            if job:
                job.phase = phase
                if email_date:
                    job.phase_date = email_date
                if fields.location and not job.location:
                    job.location = fields.location
                if fields.comp_min and not job.comp_min:
                    job.comp_min = fields.comp_min
                if fields.comp_max and not job.comp_max:
                    job.comp_max = fields.comp_max
                if encoder:
                    text = make_job_text(job.role, fields.company_name, job.location, job.job_description)
                    job.embedding = encode(text, encoder)
                await db.commit()
            return 0, 1, None

        else:
            # Create new job
            job = Job(
                user_id=user_id,
                role=role,
                location=fields.location,
                comp_min=fields.comp_min,
                comp_max=fields.comp_max,
                level=fields.level,
                sponsorship_status=fields.sponsorship_status,
                phase=phase,
                source="email",
                source_message_id=message_id or None,
                phase_date=email_date,
                application_date=email_date if email_type == "application_confirm" else None,
            )
            if encoder:
                text = make_job_text(role, fields.company_name, fields.location, None)
                job.embedding = encode(text, encoder)
            db.add(job)
            await db.commit()
            await db.refresh(job)

            # Return a lightweight copy for in-run matching (company is not loaded)
            light = SimpleNamespace(id=job.id, role=job.role, embedding=job.embedding, company=None)
            return 1, 0, light

    return 0, 0, None
