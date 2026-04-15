from __future__ import annotations

from pydantic import BaseModel, HttpUrl, field_validator


class ScrapeRequest(BaseModel):
    url: str

    @field_validator("url")
    @classmethod
    def validate_url(cls, v: str) -> str:
        # Basic scheme check before SSRF guard in service layer
        if not v.startswith(("http://", "https://")):
            raise ValueError("URL must start with http:// or https://")
        return v


class ScrapedJob(BaseModel):
    """Fields extracted from a job posting URL. All fields optional — scraping is best-effort."""
    url: str
    role: str | None = None
    company_name: str | None = None
    location: str | None = None
    remote_type: str | None = None  # "remote" | "hybrid" | "onsite"
    job_description: str | None = None
    comp_min: int | None = None
    comp_max: int | None = None
    comp_currency: str = "USD"
    level: str | None = None
    job_posting_date: str | None = None
    sponsorship_status: str | None = None
    industry: str | None = None
    scraper_used: str = "generic"  # which adapter handled it


class ScrapeSaveRequest(BaseModel):
    scraped: ScrapedJob
    company_id: str | None = None  # if user linked to existing company
    # User may override any field before saving
    role: str | None = None
    location: str | None = None
    remote_type: str | None = None
    comp_min: int | None = None
    comp_max: int | None = None
    level: str | None = None
    notes: str | None = None
    phase: str = "applied"
