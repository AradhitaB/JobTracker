from __future__ import annotations

from typing import Any

from pydantic import BaseModel


class ColumnMapping(BaseModel):
    """Maps CSV/Excel header names to JobTracker field names.
    Keys are source column headers; values are job field names (or None to skip).
    """
    mapping: dict[str, str | None]


class ImportUploadResponse(BaseModel):
    batch_id: str
    filename: str
    file_type: str
    row_count: int
    headers: list[str]
    suggested_mapping: dict[str, str | None]
    preview_rows: list[dict[str, Any]]  # first 5 rows as raw dicts


class ImportRowResponse(BaseModel):
    id: str
    row_index: int
    raw_data: dict[str, Any]
    mapped_data: dict[str, Any] | None
    matched_job_id: str | None
    match_score: float | None
    status: str  # "unmatched" | "matched" | "new" | "skipped"

    model_config = {"from_attributes": True}


class ImportRowsResponse(BaseModel):
    items: list[ImportRowResponse]
    total: int
    page: int
    page_size: int


class ImportRowResolve(BaseModel):
    action: str  # "link" | "new" | "skip"
    job_id: str | None = None  # required when action == "link"


class ImportApplyResponse(BaseModel):
    jobs_created: int
    jobs_updated: int
    rows_skipped: int


class ImportBatchResponse(BaseModel):
    id: str
    filename: str
    file_type: str
    row_count: int
    matched_count: int
    created_count: int
    status: str
    created_at: str

    model_config = {"from_attributes": True}
