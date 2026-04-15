from __future__ import annotations

from datetime import date, datetime

from pydantic import BaseModel, field_validator

VALID_OUTREACH_STATUSES = {"not_contacted", "messaged", "replied", "met", "referred"}
VALID_JOB_CONTACT_ROLES = {"recruiter", "hiring_manager", "referral", "other"}


class ContactBase(BaseModel):
    name: str
    email: str | None = None
    phone: str | None = None
    title: str | None = None
    linkedin_url: str | None = None
    outreach_status: str = "not_contacted"
    last_contact_date: date | None = None
    notes: str | None = None
    company_id: str | None = None

    @field_validator("outreach_status")
    @classmethod
    def validate_outreach_status(cls, v: str) -> str:
        if v not in VALID_OUTREACH_STATUSES:
            raise ValueError(f"outreach_status must be one of {sorted(VALID_OUTREACH_STATUSES)}")
        return v


class ContactCreate(ContactBase):
    pass


class ContactUpdate(BaseModel):
    name: str | None = None
    email: str | None = None
    phone: str | None = None
    title: str | None = None
    linkedin_url: str | None = None
    outreach_status: str | None = None
    last_contact_date: date | None = None
    notes: str | None = None
    company_id: str | None = None

    @field_validator("outreach_status")
    @classmethod
    def validate_outreach_status(cls, v: str | None) -> str | None:
        if v is not None and v not in VALID_OUTREACH_STATUSES:
            raise ValueError(f"outreach_status must be one of {sorted(VALID_OUTREACH_STATUSES)}")
        return v


class OutreachStatusUpdate(BaseModel):
    outreach_status: str

    @field_validator("outreach_status")
    @classmethod
    def validate_outreach_status(cls, v: str) -> str:
        if v not in VALID_OUTREACH_STATUSES:
            raise ValueError(f"outreach_status must be one of {sorted(VALID_OUTREACH_STATUSES)}")
        return v


class ContactResponse(ContactBase):
    id: str
    user_id: str
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class JobContactCreate(BaseModel):
    contact_id: str
    role: str | None = None

    @field_validator("role")
    @classmethod
    def validate_role(cls, v: str | None) -> str | None:
        if v is not None and v not in VALID_JOB_CONTACT_ROLES:
            raise ValueError(f"role must be one of {sorted(VALID_JOB_CONTACT_ROLES)}")
        return v
