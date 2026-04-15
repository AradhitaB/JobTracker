from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, HttpUrl


class CompanyBase(BaseModel):
    name: str
    industry: str | None = None
    website: str | None = None
    notes: str | None = None


class CompanyCreate(CompanyBase):
    pass


class CompanyUpdate(BaseModel):
    name: str | None = None
    industry: str | None = None
    website: str | None = None
    notes: str | None = None


class CompanyResponse(CompanyBase):
    id: str
    h1b_status: str | None = None
    h1b_count: int | None = None
    h1b_approval_rate: str | None = None
    h1b_last_scraped: datetime | None = None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class H1BResponse(BaseModel):
    company_id: str
    company_name: str
    h1b_status: str | None
    h1b_count: int | None
    h1b_approval_rate: str | None
    h1b_last_scraped: datetime | None
    source: str  # "myvisajobs" | "h1bgrader" | "cache"
