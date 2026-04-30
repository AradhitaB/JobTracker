"""Gmail OAuth2 flow and IMAP email fetching.

OAuth2 flow:
    1. get_gmail_auth_url()  → redirect user to Google
    2. exchange_gmail_code() → swap code for tokens, store encrypted in DB
    3. _refresh_if_needed()  → called before every IMAP connection

Email fetching:
    fetch_emails()           → generator yielding (uid, subject, body, date)
"""
from __future__ import annotations

import base64
import email
import email.header
import imaplib
import logging
import re
from datetime import UTC, datetime, timedelta
from typing import Iterator

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.core.exceptions import UnprocessableError
from app.core.security import decrypt_secret, encrypt_secret
from app.models.email_account import EmailAccount
from app.models.user import User

log = logging.getLogger(__name__)

_GMAIL_IMAP_HOST = "imap.gmail.com"
_GMAIL_IMAP_PORT = 993
_SCOPES = [
    "https://www.googleapis.com/auth/gmail.readonly",
    "openid",
    "email",
]


# ── OAuth2 helpers ────────────────────────────────────────────────────────────

def _require_google_config() -> None:
    if not settings.google_client_id or not settings.google_client_secret:
        raise UnprocessableError(
            "Google OAuth2 is not configured. "
            "Set GOOGLE_CLIENT_ID and GOOGLE_CLIENT_SECRET in .env"
        )


def _client_config() -> dict:
    return {
        "web": {
            "client_id": settings.google_client_id,
            "client_secret": settings.google_client_secret,
            "redirect_uris": [settings.google_redirect_uri],
            "auth_uri": "https://accounts.google.com/o/oauth2/auth",
            "token_uri": "https://oauth2.googleapis.com/token",
        }
    }


def get_gmail_auth_url() -> str:
    """Return the Google OAuth2 authorization URL to redirect the user to."""
    _require_google_config()
    from google_auth_oauthlib.flow import Flow

    flow = Flow.from_client_config(
        _client_config(),
        scopes=_SCOPES,
        redirect_uri=settings.google_redirect_uri,
    )
    url, _ = flow.authorization_url(
        access_type="offline",
        include_granted_scopes="true",
        prompt="consent",       # force refresh token every time
    )
    return url


async def exchange_gmail_code(
    code: str,
    user_email: str,
    db: AsyncSession,
) -> EmailAccount:
    """Exchange an OAuth2 code for tokens and store a new EmailAccount."""
    _require_google_config()

    from google_auth_oauthlib.flow import Flow
    import asyncio

    def _exchange() -> tuple[str, str, str, datetime]:
        flow = Flow.from_client_config(
            _client_config(),
            scopes=_SCOPES,
            redirect_uri=settings.google_redirect_uri,
        )
        flow.fetch_token(code=code)
        creds = flow.credentials
        # Get the Gmail address from the userinfo endpoint
        import urllib.request, json as _json
        req = urllib.request.Request(
            "https://www.googleapis.com/oauth2/v3/userinfo",
            headers={"Authorization": f"Bearer {creds.token}"},
        )
        with urllib.request.urlopen(req, timeout=10) as resp:
            info = _json.loads(resp.read())
        gmail_address = info.get("email", "")
        expiry = creds.expiry or (datetime.now(UTC) + timedelta(hours=1))
        return creds.token, creds.refresh_token, gmail_address, expiry

    access_token, refresh_token, gmail_address, expiry = await asyncio.get_event_loop().run_in_executor(
        None, _exchange
    )

    # Resolve user_id
    uid_result = await db.execute(select(User.id).where(User.email == user_email))
    user_id = uid_result.scalar_one()

    # Upsert: if account for this Gmail address already exists, update tokens
    existing = await db.execute(
        select(EmailAccount).where(
            EmailAccount.user_id == user_id,
            EmailAccount.email_address == gmail_address,
        )
    )
    account = existing.scalar_one_or_none()

    if account is None:
        account = EmailAccount(
            user_id=user_id,
            email_address=gmail_address,
            provider="gmail",
            auth_type="oauth2",
        )
        db.add(account)

    account.oauth_access_token_enc = encrypt_secret(access_token)
    account.oauth_refresh_token_enc = encrypt_secret(refresh_token)
    account.oauth_token_expiry = expiry
    account.is_active = True

    await db.commit()
    await db.refresh(account)
    return account


# ── Token refresh ─────────────────────────────────────────────────────────────

def _refresh_access_token(account: EmailAccount) -> str:
    """Return a valid access token, refreshing via the Google token endpoint if needed.

    This is synchronous — call from a thread-pool executor.
    """
    from google.oauth2.credentials import Credentials
    from google.auth.transport.requests import Request

    access_token = decrypt_secret(account.oauth_access_token_enc)  # type: ignore[arg-type]
    refresh_token = decrypt_secret(account.oauth_refresh_token_enc)  # type: ignore[arg-type]

    expiry = account.oauth_token_expiry
    creds = Credentials(
        token=access_token,
        refresh_token=refresh_token,
        client_id=settings.google_client_id,
        client_secret=settings.google_client_secret,
        token_uri="https://oauth2.googleapis.com/token",
        expiry=expiry,
    )

    if not creds.valid or creds.expired:
        creds.refresh(Request())
        # Caller is responsible for persisting the new token
        account.oauth_access_token_enc = encrypt_secret(creds.token)
        if creds.expiry:
            account.oauth_token_expiry = creds.expiry

    return creds.token


# ── IMAP helpers ──────────────────────────────────────────────────────────────

def _xoauth2_bytes(user_email: str, access_token: str) -> bytes:
    s = f"user={user_email}\x01auth=Bearer {access_token}\x01\x01"
    return base64.b64encode(s.encode())


def _connect_gmail_imap(email_address: str, access_token: str) -> imaplib.IMAP4_SSL:
    conn = imaplib.IMAP4_SSL(_GMAIL_IMAP_HOST, _GMAIL_IMAP_PORT)
    conn.authenticate("XOAUTH2", lambda _: _xoauth2_bytes(email_address, access_token))
    conn.select("INBOX")
    return conn


def _decode_header(raw: str) -> str:
    parts = email.header.decode_header(raw)
    decoded = []
    for part, enc in parts:
        if isinstance(part, bytes):
            decoded.append(part.decode(enc or "utf-8", errors="replace"))
        else:
            decoded.append(part)
    return "".join(decoded)


def _get_body(msg: email.message.Message) -> str:
    """Extract plain-text body from a MIME email message."""
    body_parts: list[str] = []
    for part in msg.walk():
        ct = part.get_content_type()
        cd = str(part.get("Content-Disposition", ""))
        if ct == "text/plain" and "attachment" not in cd:
            charset = part.get_content_charset() or "utf-8"
            payload = part.get_payload(decode=True)
            if payload:
                body_parts.append(payload.decode(charset, errors="replace"))
        elif ct == "text/html" and not body_parts and "attachment" not in cd:
            charset = part.get_content_charset() or "utf-8"
            payload = part.get_payload(decode=True)
            if payload:
                html = payload.decode(charset, errors="replace")
                # Strip tags very simply
                text = re.sub(r"<[^>]+>", " ", html)
                text = re.sub(r"\s+", " ", text)
                body_parts.append(text)
    return "\n".join(body_parts)


# ── Public API for fetching emails ────────────────────────────────────────────

FetchedEmail = tuple[str, str, str, str, str]  # (uid, subject, body, date_str, message_id)


def _fetch_from_imap(
    conn: imaplib.IMAP4_SSL,
    since: datetime,
    batch_size: int,
) -> Iterator[FetchedEmail]:
    """Core IMAP fetch logic shared by Gmail and generic IMAP."""
    since_str = since.strftime("%d-%b-%Y")
    _, data = conn.search(None, f"SINCE {since_str}")
    uid_list: list[bytes] = data[0].split() if data[0] else []
    log.info(f"Found {len(uid_list)} emails since {since_str}")

    for i in range(0, len(uid_list), batch_size):
        chunk = uid_list[i : i + batch_size]
        uid_str = ",".join(u.decode() for u in chunk)
        _, fetch_data = conn.fetch(uid_str, "(RFC822)")  # type: ignore[arg-type]

        # Enumerate only tuple items (the non-tuple b')' separators are skipped).
        # Preserving insertion order maps chunk[uid_idx] to the correct message.
        uid_idx = 0
        for item in fetch_data:
            if not isinstance(item, tuple):
                continue
            uid = chunk[uid_idx].decode() if uid_idx < len(chunk) else "?"
            uid_idx += 1
            msg = email.message_from_bytes(item[1])
            subject = _decode_header(msg.get("Subject", ""))
            date_str = msg.get("Date", "")
            message_id = msg.get("Message-ID", "").strip()
            body = _get_body(msg)
            yield uid, subject, body, date_str, message_id


def _connect_imap_generic(
    host: str,
    port: int,
    email_address: str,
    app_password: str,
) -> imaplib.IMAP4_SSL:
    """Connect to a generic IMAP server using LOGIN authentication."""
    conn = imaplib.IMAP4_SSL(host, port)
    conn.login(email_address, app_password)
    conn.select("INBOX")
    return conn


async def add_imap_account(
    email_address: str,
    imap_host: str,
    imap_port: int,
    app_password: str,
    user_email: str,
    db: AsyncSession,
    initial_lookback_days: int = 90,
) -> EmailAccount:
    """Store a new generic IMAP account with an encrypted app password.

    Validates the credentials by opening a test connection first.
    """
    import asyncio

    def _test_connect() -> None:
        conn = _connect_imap_generic(imap_host, imap_port, email_address, app_password)
        try:
            conn.logout()
        except Exception:
            pass

    try:
        await asyncio.get_event_loop().run_in_executor(None, _test_connect)
    except (imaplib.IMAP4.error, OSError, Exception) as exc:
        raise UnprocessableError(f"IMAP connection failed: {exc}") from exc

    uid_result = await db.execute(select(User.id).where(User.email == user_email))
    user_id = uid_result.scalar_one()

    existing = await db.execute(
        select(EmailAccount).where(
            EmailAccount.user_id == user_id,
            EmailAccount.email_address == email_address,
            EmailAccount.provider == "imap_generic",
        )
    )
    account = existing.scalar_one_or_none()

    if account is None:
        account = EmailAccount(
            user_id=user_id,
            email_address=email_address,
            provider="imap_generic",
            auth_type="app_password",
            imap_host=imap_host,
            imap_port=imap_port,
            initial_lookback_days=initial_lookback_days,
        )
        db.add(account)

    account.app_password_enc = encrypt_secret(app_password)
    account.imap_host = imap_host
    account.imap_port = imap_port
    account.is_active = True

    await db.commit()
    await db.refresh(account)
    return account


def fetch_emails_since(
    account: EmailAccount,
    since: datetime,
    batch_size: int = 50,
) -> Iterator[FetchedEmail]:
    """Synchronous generator: yields (uid, subject, body, date_str) for each email.

    Dispatches to Gmail XOAUTH2 or generic IMAP LOGIN based on account.auth_type.
    Run inside ``asyncio.get_event_loop().run_in_executor(None, ...)``.
    """
    if account.auth_type == "oauth2":
        access_token = _refresh_access_token(account)
        conn = _connect_gmail_imap(account.email_address, access_token)
    else:
        # app_password / generic IMAP
        if not account.imap_host or not account.app_password_enc:
            raise UnprocessableError("IMAP host or app password not configured for this account")
        app_password = decrypt_secret(account.app_password_enc)
        conn = _connect_imap_generic(
            account.imap_host,
            account.imap_port or 993,
            account.email_address,
            app_password,
        )

    try:
        yield from _fetch_from_imap(conn, since, batch_size)
    finally:
        try:
            conn.logout()
        except Exception:
            pass
