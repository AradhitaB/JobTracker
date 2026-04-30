from __future__ import annotations

from fastapi import APIRouter
from fastapi.responses import RedirectResponse
from sqlalchemy import select

from app.config import settings
from app.core.exceptions import NotFoundError
from app.dependencies import CurrentUser, DBSession
from app.models.email_account import EmailAccount, EmailCrawlLog
from app.models.user import User
from app.schemas.email_account import EmailAccountResponse, EmailAccountSettingsUpdate, CrawlLogResponse, ImapAccountCreate
from app.services import email_service

router = APIRouter(prefix="/email-accounts", tags=["email-accounts"])


# ── List connected accounts ───────────────────────────────────────────────────

@router.get("", response_model=list[EmailAccountResponse])
async def list_accounts(current_user: CurrentUser, db: DBSession) -> list[EmailAccountResponse]:
    uid = (await db.execute(select(User.id).where(User.email == current_user))).scalar_one()
    result = await db.execute(
        select(EmailAccount).where(EmailAccount.user_id == uid).order_by(EmailAccount.created_at)
    )
    accounts = result.scalars().all()
    return [EmailAccountResponse.model_validate(a) for a in accounts]


# ── Gmail OAuth2 flow ─────────────────────────────────────────────────────────

@router.get("/gmail/auth-url")
async def gmail_auth_url(_: CurrentUser) -> dict:
    """Return the Google authorization URL for the frontend to redirect to."""
    url = email_service.get_gmail_auth_url()
    return {"auth_url": url}


@router.get("/gmail/callback")
async def gmail_callback(
    code: str,
    current_user: CurrentUser,
    db: DBSession,
) -> RedirectResponse:
    """Exchange the OAuth2 code for tokens; redirect back to the frontend."""
    await email_service.exchange_gmail_code(code, current_user, db)
    frontend = settings.allowed_origins_list[0]
    return RedirectResponse(url=f"{frontend}/email?connected=1", status_code=302)


# ── Generic IMAP account ─────────────────────────────────────────────────────

@router.post("/imap", response_model=EmailAccountResponse, status_code=201)
async def add_imap_account(
    body: ImapAccountCreate,
    current_user: CurrentUser,
    db: DBSession,
) -> EmailAccountResponse:
    """Add a generic IMAP account (e.g. Outlook, custom mail server) using an app password.

    The credentials are validated by opening a test IMAP connection before saving.
    """
    account = await email_service.add_imap_account(
        email_address=body.email_address,
        imap_host=body.imap_host,
        imap_port=body.imap_port,
        app_password=body.app_password,
        user_email=current_user,
        db=db,
        initial_lookback_days=body.initial_lookback_days,
    )
    return EmailAccountResponse.model_validate(account)


# ── Account settings & deletion ───────────────────────────────────────────────

@router.patch("/{account_id}", response_model=EmailAccountResponse)
async def update_account_settings(
    account_id: str,
    body: EmailAccountSettingsUpdate,
    current_user: CurrentUser,
    db: DBSession,
) -> EmailAccountResponse:
    uid = (await db.execute(select(User.id).where(User.email == current_user))).scalar_one()
    result = await db.execute(
        select(EmailAccount).where(EmailAccount.id == account_id, EmailAccount.user_id == uid)
    )
    account = result.scalar_one_or_none()
    if account is None:
        raise NotFoundError("EmailAccount")

    if body.initial_lookback_days is not None:
        account.initial_lookback_days = body.initial_lookback_days
    if body.is_active is not None:
        account.is_active = body.is_active

    await db.commit()
    await db.refresh(account)
    return EmailAccountResponse.model_validate(account)


@router.delete("/{account_id}", status_code=204)
async def delete_account(account_id: str, current_user: CurrentUser, db: DBSession) -> None:
    uid = (await db.execute(select(User.id).where(User.email == current_user))).scalar_one()
    result = await db.execute(
        select(EmailAccount).where(EmailAccount.id == account_id, EmailAccount.user_id == uid)
    )
    account = result.scalar_one_or_none()
    if account is None:
        raise NotFoundError("EmailAccount")
    await db.delete(account)
    await db.commit()
