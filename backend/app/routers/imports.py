from __future__ import annotations

import json
from typing import Any

from fastapi import APIRouter, Query, UploadFile, File

from app.core.exceptions import UnprocessableError
from app.dependencies import CurrentUser, DBSession, NLPDep
from app.schemas.imports import (
    ColumnMapping,
    ImportApplyResponse,
    ImportBatchResponse,
    ImportRowResolve,
    ImportRowResponse,
    ImportRowsResponse,
    ImportUploadResponse,
)
from app.services import import_service

router = APIRouter(prefix="/imports", tags=["imports"])

_ALLOWED_EXTENSIONS = {"csv", "xls", "xlsx", "xlsm"}
_MAX_FILE_SIZE = 10 * 1024 * 1024  # 10 MB
# Magic bytes for allowed file types
_MAGIC: list[tuple[bytes, str]] = [
    (b"PK\x03\x04", "xlsx/xlsm"),          # ZIP-based Office Open XML
    (b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1", "xls"),  # Compound Document (old Excel)
]


def _validate_upload(file: UploadFile, content: bytes) -> str:
    """Validate extension + magic bytes. Returns lowercase extension."""
    filename = file.filename or ""
    ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    if ext not in _ALLOWED_EXTENSIONS:
        raise UnprocessableError(f"Unsupported file type '.{ext}'. Use CSV or Excel.")
    if len(content) > _MAX_FILE_SIZE:
        raise UnprocessableError("File too large (max 10 MB).")

    # Magic byte check for non-CSV files
    if ext != "csv":
        if not any(content.startswith(magic) for magic, _ in _MAGIC):
            raise UnprocessableError("File content does not match a valid Excel format.")

    return ext


@router.post("/upload", response_model=ImportUploadResponse, status_code=201)
async def upload_file(
    current_user: CurrentUser,
    db: DBSession,
    file: UploadFile = File(...),
) -> ImportUploadResponse:
    content = await file.read()
    ext = _validate_upload(file, content)
    filename = file.filename or f"upload.{ext}"

    headers, rows = import_service.parse_file(content, filename)
    suggested = import_service.detect_column_mapping(headers)

    batch = await import_service.create_batch(
        user_email=current_user,
        filename=filename,
        file_type=ext,
        rows=rows,
        db=db,
    )

    return ImportUploadResponse(
        batch_id=batch.id,
        filename=filename,
        file_type=ext,
        row_count=len(rows),
        headers=headers,
        suggested_mapping=suggested,
        preview_rows=rows[:5],
    )


@router.get("/{batch_id}", response_model=ImportBatchResponse)
async def get_batch(batch_id: str, _: CurrentUser, db: DBSession) -> ImportBatchResponse:
    from sqlalchemy import select
    from app.models.import_batch import ImportBatch
    result = await db.execute(select(ImportBatch).where(ImportBatch.id == batch_id))
    batch = result.scalar_one_or_none()
    if batch is None:
        from app.core.exceptions import NotFoundError
        raise NotFoundError("ImportBatch")
    return ImportBatchResponse(
        id=batch.id,
        filename=batch.filename,
        file_type=batch.file_type,
        row_count=batch.row_count,
        matched_count=batch.matched_count,
        created_count=batch.created_count,
        status=batch.status,
        created_at=batch.created_at.isoformat(),
    )


@router.post("/{batch_id}/column-mapping", status_code=200)
async def apply_column_mapping(
    batch_id: str,
    body: ColumnMapping,
    current_user: CurrentUser,
    db: DBSession,
    nlp: NLPDep,
) -> dict:
    encoder = nlp.encoder if nlp else None
    await import_service.apply_mapping(batch_id, body.mapping, current_user, db, encoder=encoder)
    return {"detail": "Column mapping applied. Rows are ready for review."}


@router.get("/{batch_id}/rows", response_model=ImportRowsResponse)
async def get_rows(
    batch_id: str,
    _: CurrentUser,
    db: DBSession,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=200),
) -> ImportRowsResponse:
    rows, total = await import_service.get_rows(batch_id, db, page, page_size)

    def _row_to_response(r: Any) -> ImportRowResponse:
        return ImportRowResponse(
            id=r.id,
            row_index=r.row_index,
            raw_data=json.loads(r.raw_data) if r.raw_data else {},
            mapped_data=json.loads(r.mapped_data) if r.mapped_data else None,
            matched_job_id=r.matched_job_id,
            match_score=r.match_score,
            status=r.status,
        )

    return ImportRowsResponse(
        items=[_row_to_response(r) for r in rows],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.post("/{batch_id}/rows/{row_id}/resolve", response_model=ImportRowResponse)
async def resolve_row(
    batch_id: str,
    row_id: str,
    body: ImportRowResolve,
    _: CurrentUser,
    db: DBSession,
) -> ImportRowResponse:
    row = await import_service.resolve_row(row_id, body.action, body.job_id, db)
    return ImportRowResponse(
        id=row.id,
        row_index=row.row_index,
        raw_data=json.loads(row.raw_data) if row.raw_data else {},
        mapped_data=json.loads(row.mapped_data) if row.mapped_data else None,
        matched_job_id=row.matched_job_id,
        match_score=row.match_score,
        status=row.status,
    )


@router.post("/{batch_id}/apply", response_model=ImportApplyResponse)
async def apply_batch(
    batch_id: str,
    current_user: CurrentUser,
    db: DBSession,
    nlp: NLPDep,
) -> ImportApplyResponse:
    encoder = nlp.encoder if nlp else None
    return await import_service.apply_batch(batch_id, current_user, db, encoder=encoder)
