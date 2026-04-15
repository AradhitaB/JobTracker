from __future__ import annotations

from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, field_validator, model_validator

VALID_PHASES = {
    "saved", "applied", "recruiter_screen", "phone_screen",
    "technical_screen", "onsite", "offer", "accepted",
    "rejected", "withdrawn", "ghosted",
}

VALID_REMOTE_TYPES = {"remote", "hybrid", "onsite"}
VALID_SOURCES = {"manual", "email", "import", "scraper"}
VALID_SPONSORSHIP = {"required", "not_required", "uncertain"}


class JobBase(BaseModel):
    role: str
    industry: str | None = None
    location: str | None = None
    remote_type: str | None = None
    website: str | None = None
    job_posting_url: str | None = None
    job_description: str | None = None
    comp_min: int | None = None
    comp_max: int | None = None
    comp_currency: str = "USD"
    level: str | None = None
    referral: str | None = None
    sponsorship_status: str | None = None
    application_date: date | None = None
    job_posting_date: date | None = None
    phase: str = "saved"
    phase_date: date | None = None
    notes: str | None = None
    company_id: str | None = None

    @field_validator("phase")
    @classmethod
    def validate_phase(cls, v: str) -> str:
        if v not in VALID_PHASES:
            raise ValueError(f"phase must be one of {sorted(VALID_PHASES)}")
        return v

    @field_validator("remote_type")
    @classmethod
    def validate_remote_type(cls, v: str | None) -> str | None:
        if v is not None and v not in VALID_REMOTE_TYPES:
            raise ValueError(f"remote_type must be one of {sorted(VALID_REMOTE_TYPES)}")
        return v

    @model_validator(mode="after")
    def comp_range_order(self) -> "JobBase":
        if self.comp_min is not None and self.comp_max is not None:
            if self.comp_min > self.comp_max:
                raise ValueError("comp_min must be <= comp_max")
        return self


class JobCreate(JobBase):
    source: str = "manual"

    @field_validator("source")
    @classmethod
    def validate_source(cls, v: str) -> str:
        if v not in VALID_SOURCES:
            raise ValueError(f"source must be one of {sorted(VALID_SOURCES)}")
        return v


class JobUpdate(BaseModel):
    role: str | None = None
    industry: str | None = None
    location: str | None = None
    remote_type: str | None = None
    website: str | None = None
    job_posting_url: str | None = None
    job_description: str | None = None
    comp_min: int | None = None
    comp_max: int | None = None
    comp_currency: str | None = None
    level: str | None = None
    referral: str | None = None
    sponsorship_status: str | None = None
    application_date: date | None = None
    job_posting_date: date | None = None
    phase: str | None = None
    phase_date: date | None = None
    notes: str | None = None
    company_id: str | None = None

    @field_validator("phase")
    @classmethod
    def validate_phase(cls, v: str | None) -> str | None:
        if v is not None and v not in VALID_PHASES:
            raise ValueError(f"phase must be one of {sorted(VALID_PHASES)}")
        return v


class PhaseUpdateRequest(BaseModel):
    phase: str
    notes: str | None = None

    @field_validator("phase")
    @classmethod
    def validate_phase(cls, v: str) -> str:
        if v not in VALID_PHASES:
            raise ValueError(f"phase must be one of {sorted(VALID_PHASES)}")
        return v


class ApplicationEventResponse(BaseModel):
    id: str
    job_id: str
    event_type: str
    from_phase: str | None
    to_phase: str | None
    notes: str | None
    occurred_at: str

    model_config = {"from_attributes": True}


class JobResponse(JobBase):
    id: str
    user_id: str
    source: str
    import_batch_id: str | None = None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class JobListResponse(BaseModel):
    items: list[JobResponse]
    total: int
    page: int
    page_size: int
