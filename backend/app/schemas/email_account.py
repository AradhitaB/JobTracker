from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel


class EmailAccountResponse(BaseModel):
    id: str
    email_address: str
    provider: str
    auth_type: str
    is_active: bool
    last_crawl_at: datetime | None
    initial_lookback_days: int
    created_at: datetime

    model_config = {"from_attributes": True}


class ImapAccountCreate(BaseModel):
    email_address: str
    imap_host: str
    imap_port: int = 993
    app_password: str
    initial_lookback_days: int = 90


class EmailAccountSettingsUpdate(BaseModel):
    initial_lookback_days: int | None = None
    is_active: bool | None = None


class CrawlLogResponse(BaseModel):
    id: str
    email_account_id: str
    started_at: datetime
    completed_at: datetime | None
    status: str
    emails_processed: int
    jobs_created: int
    jobs_updated: int
    error_message: str | None

    model_config = {"from_attributes": True}
