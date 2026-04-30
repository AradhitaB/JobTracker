"""CSV / Excel import service.

Flow:
  1. parse_file()          — pandas reads the file, returns headers + rows
  2. detect_column_mapping() — fuzzy-matches headers to known job fields
  3. create_batch()        — persists ImportBatch + ImportRow records
  4. apply_mapping()       — maps raw rows using confirmed column mapping,
                             runs fuzzy job matching, updates row statuses
  5. apply_batch()         — commits all resolved rows as Job creates/updates
"""
from __future__ import annotations

import io
import json
from datetime import UTC, datetime
from typing import Any

import pandas as pd
from rapidfuzz import fuzz, process
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import NotFoundError, UnprocessableError
from app.models.import_batch import ImportBatch, ImportRow
from app.models.job import Job
from app.models.user import User
from app.schemas.imports import ImportApplyResponse

# ── Known job field names and their aliases for header detection ─────────────
_FIELD_ALIASES: dict[str, list[str]] = {
    "role":               ["role", "title", "position", "job title", "job_title", "jobtitle"],
    "company_name":       ["company", "company name", "company_name", "employer", "organization"],
    "industry":           ["industry", "sector", "field"],
    "location":           ["location", "city", "office", "site", "place"],
    "remote_type":        ["remote", "remote type", "work type", "work_type", "workplace"],
    "website":            ["website", "company website", "company url", "company_url"],
    "job_posting_url":    ["url", "job url", "job_url", "link", "posting url", "job link", "apply link"],
    "comp_min":           ["comp min", "comp_min", "salary min", "min salary", "salary from", "pay min"],
    "comp_max":           ["comp max", "comp_max", "salary max", "max salary", "salary to", "pay max"],
    "comp_currency":      ["currency", "comp currency", "salary currency"],
    "level":              ["level", "seniority", "grade"],
    "referral":           ["referral", "referred by", "referrer", "referral contact"],
    "sponsorship_status": ["sponsorship", "visa", "visa sponsorship", "h1b", "work auth"],
    "application_date":   ["applied", "applied date", "application date", "date applied", "apply date"],
    "job_posting_date":   ["posted", "posting date", "posted date", "date posted", "job date"],
    "phase":              ["phase", "status", "stage", "application status"],
    "notes":              ["notes", "comments", "remarks", "note"],
    "job_description":    ["description", "job description", "jd", "details"],
}

# Flat list of (alias, field) for scoring
_ALIAS_PAIRS: list[tuple[str, str]] = [
    (alias, field)
    for field, aliases in _FIELD_ALIASES.items()
    for alias in aliases
]


# ── Parse ─────────────────────────────────────────────────────────────────────

def parse_file(file_bytes: bytes, filename: str) -> tuple[list[str], list[dict[str, Any]]]:
    """Read CSV or Excel bytes; return (headers, rows_as_dicts)."""
    ext = filename.rsplit(".", 1)[-1].lower()
    try:
        if ext in ("xls", "xlsx", "xlsm"):
            df = pd.read_excel(io.BytesIO(file_bytes), dtype=str)
        elif ext == "csv":
            df = pd.read_csv(io.BytesIO(file_bytes), dtype=str)
        else:
            raise UnprocessableError(f"Unsupported file type: .{ext}. Use CSV or Excel.")
    except Exception as exc:
        if isinstance(exc, UnprocessableError):
            raise
        raise UnprocessableError(f"Could not parse file: {exc}") from exc

    # Drop fully-empty rows/columns
    df = df.dropna(how="all").dropna(axis=1, how="all")
    df = df.fillna("")

    headers = list(df.columns)
    rows = df.to_dict(orient="records")
    return headers, rows


# ── Column mapping detection ──────────────────────────────────────────────────

def detect_column_mapping(headers: list[str]) -> dict[str, str | None]:
    """Fuzzy-match each header to a known job field. Returns {header: field|None}."""
    mapping: dict[str, str | None] = {}
    used_fields: set[str] = set()

    for header in headers:
        h_lower = header.lower().strip()
        # Find best alias match
        best = process.extractOne(
            h_lower,
            [alias for alias, _ in _ALIAS_PAIRS],
            scorer=fuzz.token_sort_ratio,
            score_cutoff=70,
        )
        if best:
            matched_alias = best[0]
            # Find which field owns this alias
            field = next(f for alias, f in _ALIAS_PAIRS if alias == matched_alias)
            if field not in used_fields:
                mapping[header] = field
                used_fields.add(field)
            else:
                mapping[header] = None  # duplicate field, skip
        else:
            mapping[header] = None

    return mapping


# ── Batch creation ────────────────────────────────────────────────────────────

async def create_batch(
    user_email: str,
    filename: str,
    file_type: str,
    rows: list[dict[str, Any]],
    db: AsyncSession,
) -> ImportBatch:
    result = await db.execute(select(User.id).where(User.email == user_email))
    user_id = result.scalar_one_or_none()
    if user_id is None:
        raise NotFoundError("User")

    batch = ImportBatch(
        user_id=user_id,
        filename=filename,
        file_type=file_type,
        row_count=len(rows),
        status="pending",
    )
    db.add(batch)
    await db.flush()

    for idx, row in enumerate(rows):
        db.add(ImportRow(
            batch_id=batch.id,
            row_index=idx,
            raw_data=json.dumps(row),
            status="unmatched",
        ))

    await db.commit()
    await db.refresh(batch)
    return batch


# ── Apply column mapping + run fuzzy job matching ─────────────────────────────

async def apply_mapping(
    batch_id: str,
    column_mapping: dict[str, str | None],
    user_email: str,
    db: AsyncSession,
    encoder: Any | None = None,
) -> None:
    """Map raw rows using confirmed column mapping and match against existing jobs.

    Uses two-stage matching when *encoder* is provided (fuzzy + semantic cosine),
    otherwise falls back to fuzzy-only.
    """
    result = await db.execute(select(ImportBatch).where(ImportBatch.id == batch_id))
    batch = result.scalar_one_or_none()
    if batch is None:
        raise NotFoundError("ImportBatch")

    result = await db.execute(select(User.id).where(User.email == user_email))
    user_id = result.scalar_one_or_none()

    # Load existing jobs (with company relationship for semantic matching)
    from sqlalchemy.orm import selectinload
    jobs_result = await db.execute(
        select(Job).where(Job.user_id == user_id).options(selectinload(Job.company))
    )
    existing_jobs: list[Job] = list(jobs_result.scalars().all())

    rows_result = await db.execute(
        select(ImportRow).where(ImportRow.batch_id == batch_id)
    )
    import_rows: list[ImportRow] = list(rows_result.scalars().all())

    for irow in import_rows:
        raw: dict[str, Any] = json.loads(irow.raw_data)

        # Apply column mapping — safe get for missing headers
        mapped: dict[str, Any] = {}
        company_name: str | None = None
        for header, field in column_mapping.items():
            if not field:
                continue
            val = raw.get(header, "")
            if field == "company_name":
                company_name = str(val) if val else None
                mapped[field] = company_name
            else:
                mapped[field] = val if val != "" else None

        irow.mapped_data = json.dumps(mapped)

        role = mapped.get("role") or ""
        if not role and not company_name:
            irow.status = "new"
            continue

        # Two-stage match
        from app.nlp.matcher import match as nlp_match
        candidates = nlp_match(
            query_role=role,
            query_company=company_name,
            query_location=mapped.get("location"),
            query_description=mapped.get("job_description"),
            existing_jobs=existing_jobs,
            encoder=encoder,
            top_k=1,
        )

        if candidates:
            best = candidates[0]
            if best.final_score >= 0.55:
                irow.matched_job_id = best.job_id
                irow.match_score = best.final_score
                irow.status = "matched" if best.final_score >= 0.80 else "unmatched"
            else:
                irow.status = "new"
        else:
            irow.status = "new"

    batch.status = "review"
    await db.commit()


# ── Get paginated rows ────────────────────────────────────────────────────────

async def get_rows(
    batch_id: str,
    db: AsyncSession,
    page: int = 1,
    page_size: int = 50,
) -> tuple[list[ImportRow], int]:
    count_q = select(func.count()).where(ImportRow.batch_id == batch_id)
    total = (await db.execute(count_q)).scalar_one()

    q = (
        select(ImportRow)
        .where(ImportRow.batch_id == batch_id)
        .order_by(ImportRow.row_index)
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    rows = list((await db.execute(q)).scalars().all())
    return rows, total


# ── Resolve a single row ──────────────────────────────────────────────────────

async def resolve_row(
    row_id: str,
    action: str,
    job_id: str | None,
    db: AsyncSession,
) -> ImportRow:
    result = await db.execute(select(ImportRow).where(ImportRow.id == row_id))
    row = result.scalar_one_or_none()
    if row is None:
        raise NotFoundError("ImportRow")

    if action == "link":
        if not job_id:
            raise UnprocessableError("job_id required when action is 'link'")
        row.matched_job_id = job_id
        row.status = "matched"
    elif action == "new":
        row.matched_job_id = None
        row.status = "new"
    elif action == "skip":
        row.status = "skipped"
    else:
        raise UnprocessableError(f"Unknown action: {action}")

    await db.commit()
    await db.refresh(row)
    return row


# ── Apply (commit) the batch ──────────────────────────────────────────────────

async def apply_batch(
    batch_id: str,
    user_email: str,
    db: AsyncSession,
    encoder: Any | None = None,
) -> ImportApplyResponse:
    result = await db.execute(select(ImportBatch).where(ImportBatch.id == batch_id))
    batch = result.scalar_one_or_none()
    if batch is None:
        raise NotFoundError("ImportBatch")

    result = await db.execute(select(User.id).where(User.email == user_email))
    user_id = result.scalar_one_or_none()

    rows_result = await db.execute(
        select(ImportRow).where(ImportRow.batch_id == batch_id)
    )
    rows = list(rows_result.scalars().all())

    jobs_created = 0
    jobs_updated = 0
    rows_skipped = 0
    now_iso = datetime.now(UTC).isoformat()

    for row in rows:
        if row.status == "skipped" or not row.mapped_data:
            rows_skipped += 1
            continue

        mapped: dict[str, Any] = json.loads(row.mapped_data)
        _normalise_mapped(mapped)

        # Skip rows where all mapped values are None (nothing useful to import)
        if not any(v is not None for v in mapped.values()):
            rows_skipped += 1
            continue

        if row.status == "matched" and row.matched_job_id:
            # Update existing job with any non-null imported fields
            job_result = await db.execute(select(Job).where(Job.id == row.matched_job_id))
            job = job_result.scalar_one_or_none()
            if job:
                embedding_dirty = False
                for field, val in mapped.items():
                    if val is not None and hasattr(job, field):
                        setattr(job, field, val)
                        if field in {"role", "location", "job_description"}:
                            embedding_dirty = True
                if encoder is not None and embedding_dirty:
                    from app.nlp.embedder import embed_job
                    job.embedding = embed_job(job, encoder)
                jobs_updated += 1

        elif row.status == "new":
            role = mapped.pop("role", None) or "Unknown Role"
            company_name = mapped.pop("company_name", None)
            job = Job(
                user_id=user_id,
                role=role,
                import_batch_id=batch.id,
                source="import",
                phase=mapped.pop("phase", None) or "applied",
                **{k: v for k, v in mapped.items() if hasattr(Job, k) and v is not None},
            )
            if encoder is not None:
                from app.nlp.embedder import encode, make_job_text
                text = make_job_text(role, company_name, job.location, job.job_description)
                job.embedding = encode(text, encoder)
            db.add(job)
            jobs_created += 1

    batch.matched_count = jobs_updated
    batch.created_count = jobs_created
    batch.status = "applied"
    await db.commit()

    return ImportApplyResponse(
        jobs_created=jobs_created,
        jobs_updated=jobs_updated,
        rows_skipped=rows_skipped,
    )


# ── Helpers ───────────────────────────────────────────────────────────────────

_PHASE_SYNONYMS: dict[str, str] = {
    # applied / saved
    "saved": "saved",
    "applied": "applied",
    "submitted": "applied",
    "application submitted": "applied",
    "applied for": "applied",
    # recruiter_screen
    "recruiter screen": "recruiter_screen",
    "recruiter": "recruiter_screen",
    "recruiter call": "recruiter_screen",
    "initial screen": "recruiter_screen",
    "screening": "recruiter_screen",
    # phone_screen
    "phone screen": "phone_screen",
    "phone interview": "phone_screen",
    "phone call": "phone_screen",
    "interview": "phone_screen",
    "interviewing": "phone_screen",
    "in progress": "phone_screen",
    # technical_screen
    "technical screen": "technical_screen",
    "technical": "technical_screen",
    "tech screen": "technical_screen",
    "technical interview": "technical_screen",
    "take home": "technical_screen",
    "coding challenge": "technical_screen",
    # onsite
    "onsite": "onsite",
    "on-site": "onsite",
    "on site": "onsite",
    "final round": "onsite",
    "final interview": "onsite",
    # offer
    "offer": "offer",
    "offer received": "offer",
    "offered": "offer",
    # accepted
    "accepted": "accepted",
    "offer accepted": "accepted",
    # rejected
    "rejected": "rejected",
    "rejection": "rejected",
    "declined": "rejected",
    "no offer": "rejected",
    "not selected": "rejected",
    "not moving forward": "rejected",
    # withdrawn
    "withdrawn": "withdrawn",
    "withdrew": "withdrawn",
    "withdrew application": "withdrawn",
    # ghosted
    "ghosted": "ghosted",
    "no response": "ghosted",
    "no reply": "ghosted",
}

_VALID_PHASES = {
    "saved", "applied", "recruiter_screen", "phone_screen",
    "technical_screen", "onsite", "offer", "accepted",
    "rejected", "withdrawn", "ghosted",
}


def _normalise_mapped(mapped: dict[str, Any]) -> None:
    """Coerce string values from CSV to proper Python types in-place."""
    int_fields = {"comp_min", "comp_max"}
    date_fields = {"application_date", "job_posting_date", "phase_date"}

    for field in list(mapped.keys()):
        val = mapped[field]
        if val == "" or val is None:
            mapped[field] = None
            continue
        if field in int_fields:
            try:
                # Strip $, commas, K suffix
                clean = str(val).replace("$", "").replace(",", "").strip()
                if clean.upper().endswith("K"):
                    mapped[field] = int(float(clean[:-1]) * 1000)
                else:
                    mapped[field] = int(float(clean))
            except (ValueError, TypeError):
                mapped[field] = None
        elif field in date_fields:
            try:
                mapped[field] = pd.to_datetime(str(val)).date().isoformat()
            except Exception:
                mapped[field] = None
        elif field == "phase":
            normalized = _PHASE_SYNONYMS.get(str(val).lower().strip())
            # If direct synonym not found, try fuzzy match against valid phases
            if normalized is None and str(val).lower().strip() in _VALID_PHASES:
                normalized = str(val).lower().strip()
            mapped[field] = normalized  # None → will default to "applied" in apply_batch
