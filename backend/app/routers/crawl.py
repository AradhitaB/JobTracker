from __future__ import annotations

from fastapi import APIRouter
from fastapi.responses import StreamingResponse
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.core.exceptions import NotFoundError
from app.dependencies import CurrentUser, DBSession, NLPDep
from app.models.email_account import EmailCrawlLog
from app.models.user import User
from app.schemas.email_account import CrawlLogResponse
from app.services import crawl_service

router = APIRouter(prefix="/crawl", tags=["crawl"])


@router.post("/trigger", response_model=CrawlLogResponse, status_code=201)
async def trigger_crawl(
    account_id: str,
    current_user: CurrentUser,
    db: DBSession,
    nlp: NLPDep,
) -> CrawlLogResponse:
    """Start an email crawl for the specified account."""
    crawl_log = await crawl_service.trigger_crawl(account_id, current_user, db, nlp)
    return CrawlLogResponse.model_validate(crawl_log)


@router.get("/logs", response_model=list[CrawlLogResponse])
async def list_logs(current_user: CurrentUser, db: DBSession) -> list[CrawlLogResponse]:
    uid = (await db.execute(select(User.id).where(User.email == current_user))).scalar_one()
    result = await db.execute(
        select(EmailCrawlLog)
        .join(EmailCrawlLog.account)
        .where(EmailCrawlLog.account.has(user_id=uid))
        .order_by(EmailCrawlLog.started_at.desc())
        .limit(50)
    )
    logs = result.scalars().all()
    return [CrawlLogResponse.model_validate(lg) for lg in logs]


@router.get("/{log_id}/progress")
async def crawl_progress(
    log_id: str,
    current_user: CurrentUser,
    db: DBSession,
) -> StreamingResponse:
    """Server-Sent Events stream for real-time crawl progress."""
    uid = (await db.execute(select(User.id).where(User.email == current_user))).scalar_one()
    log = (await db.execute(
        select(EmailCrawlLog)
        .options(selectinload(EmailCrawlLog.account))
        .where(EmailCrawlLog.id == log_id)
    )).scalar_one_or_none()
    if log is None or log.account is None or log.account.user_id != uid:
        raise NotFoundError("EmailCrawlLog")

    return StreamingResponse(
        crawl_service.progress_stream(log_id),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",   # disable nginx buffering
        },
    )
