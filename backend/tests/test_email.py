"""Tests for Phase 6 email crawling: classifier, job_extractor, and HTTP endpoints."""
from __future__ import annotations

from unittest.mock import MagicMock, patch

import pytest
from httpx import AsyncClient

from app.email_parsers.classifier import classify, EMAIL_TYPE_TO_PHASE
from app.email_parsers.job_extractor import extract, EmailJobFields


# ===========================================================================
# classifier — pure unit tests
# ===========================================================================

class TestClassifyOffer:
    def test_offer_subject(self):
        assert classify("We are pleased to offer you the position", "") == "offer"

    def test_offer_body(self):
        assert classify("Congratulations", "We'd like to offer you this role formally.") == "offer"

    def test_offer_beats_rejection(self):
        # Offer patterns take priority over rejection
        assert classify("pleased to extend an offer", "unfortunately we regret") == "offer"


class TestClassifyRejection:
    def test_rejection_not_moving_forward(self):
        assert classify("Update on your application", "we are not moving forward with your candidacy") == "rejection"

    def test_rejection_regret(self):
        assert classify("", "We regret to inform you that we will not be proceeding") == "rejection"

    def test_rejection_position_filled(self):
        assert classify("Application update", "The position has been filled") == "rejection"

    def test_rejection_not_selected(self):
        assert classify("", "You were not selected for this role") == "rejection"


class TestClassifyPhoneScreen:
    def test_phone_screen_subject(self):
        assert classify("Phone screen invitation", "") == "phone_screen"

    def test_recruiter_call(self):
        assert classify("", "We'd like to schedule a phone screen with you") == "phone_screen"

    def test_intro_call(self):
        assert classify("", "We'd like to set up an intro call to discuss the role") == "phone_screen"


class TestClassifyTechnicalScreen:
    def test_technical_assessment_subject(self):
        assert classify("Technical assessment for your application", "") == "technical_screen"

    def test_coding_challenge(self):
        assert classify("", "Please complete our coding challenge on HackerRank") == "technical_screen"

    def test_take_home(self):
        assert classify("Take-home exercise", "") == "technical_screen"


class TestClassifyOnsite:
    def test_onsite_interview(self):
        assert classify("On-site interview invitation", "") == "onsite"

    def test_interview_loop(self):
        assert classify("", "We'd like to invite you to an interview loop at our office") == "onsite"

    def test_panel_interview(self):
        assert classify("", "You're invited to a final panel interview") == "onsite"


class TestClassifyInterview:
    def test_interview_invite_subject(self):
        # Generic "interview invitation" with no specific sub-type cue → interview_invite
        assert classify("Interview invitation for Software Engineer", "") == "interview_invite"

    def test_interview_next_step(self):
        assert classify("Next step in your application", "move you forward to the next round") == "interview_invite"


class TestClassifyApplicationConfirm:
    def test_thanks_for_applying(self):
        assert classify("Thank you for applying", "") == "application_confirm"

    def test_application_received(self):
        assert classify("", "We've received your application and will be in touch.") == "application_confirm"

    def test_successfully_applied(self):
        assert classify("", "You have successfully applied for this role") == "application_confirm"


class TestClassifyOther:
    def test_generic_email(self):
        assert classify("Newsletter", "Here is our weekly digest...") == "other"

    def test_empty_email(self):
        assert classify("", "") == "other"

    def test_irrelevant_content(self):
        assert classify("Your order has shipped", "Your package is on the way!") == "other"


class TestEmailTypeToPhase:
    def test_all_types_have_phase(self):
        for email_type in (
            "application_confirm", "rejection", "interview_invite",
            "phone_screen", "technical_screen", "onsite", "offer",
        ):
            assert email_type in EMAIL_TYPE_TO_PHASE
            assert isinstance(EMAIL_TYPE_TO_PHASE[email_type], str)

    def test_offer_maps_to_offer(self):
        assert EMAIL_TYPE_TO_PHASE["offer"] == "offer"

    def test_rejection_maps_to_rejected(self):
        assert EMAIL_TYPE_TO_PHASE["rejection"] == "rejected"

    def test_interview_invite_maps_to_phone_screen(self):
        assert EMAIL_TYPE_TO_PHASE["interview_invite"] == "phone_screen"

    def test_phone_screen_maps_to_phone_screen(self):
        assert EMAIL_TYPE_TO_PHASE["phone_screen"] == "phone_screen"

    def test_technical_screen_maps_to_technical_screen(self):
        assert EMAIL_TYPE_TO_PHASE["technical_screen"] == "technical_screen"

    def test_onsite_maps_to_onsite(self):
        assert EMAIL_TYPE_TO_PHASE["onsite"] == "onsite"

    def test_confirm_maps_to_applied(self):
        assert EMAIL_TYPE_TO_PHASE["application_confirm"] == "applied"


# ===========================================================================
# job_extractor — pure unit tests (regex + mocked spaCy)
# ===========================================================================

def _make_nlp_mock(company: str | None = None, location: str | None = None) -> MagicMock:
    """Minimal spaCy Language mock for entity_extractor.extract()."""
    ents = []
    if company:
        e = MagicMock(); e.label_ = "ORG"; e.text = company
        ents.append(e)
    if location:
        e = MagicMock(); e.label_ = "GPE"; e.text = location
        ents.append(e)

    doc = MagicMock(); doc.ents = ents
    nlp = MagicMock(); nlp.return_value = doc
    return nlp


class TestExtractSubjectPatterns:
    def test_role_at_company(self):
        fields = extract("Software Engineer at Google", "", nlp=None)
        assert fields.role is not None and "Engineer" in fields.role
        assert fields.company_name == "Google"

    def test_company_dash_role(self):
        fields = extract("Google – Software Engineer", "", nlp=None)
        assert fields.company_name == "Google"
        assert fields.role is not None and "Engineer" in fields.role

    def test_application_to_role_at_company(self):
        fields = extract("Your application to Software Engineer at Meta", "", nlp=None)
        assert fields.company_name == "Meta"
        assert fields.role is not None

    def test_no_subject_pattern_returns_none(self):
        fields = extract("Thank you", "", nlp=None)
        assert fields.role is None
        assert fields.company_name is None

    def test_returns_emailjobfields_type(self):
        fields = extract("Engineer at Corp", "", nlp=None)
        assert isinstance(fields, EmailJobFields)

    def test_raw_text_contains_subject_and_body(self):
        fields = extract("Subject line", "Body content", nlp=None)
        assert "Subject line" in fields.raw_text
        assert "Body content" in fields.raw_text


class TestExtractWithNLP:
    def test_nlp_fills_location_when_subject_missing(self):
        nlp = _make_nlp_mock(location="New York")
        fields = extract("Thank you for applying", "We are based in New York", nlp=nlp)
        assert fields.location == "New York"

    def test_subject_company_takes_precedence_over_nlp(self):
        nlp = _make_nlp_mock(company="SomeCorp")
        fields = extract("Software Engineer at Google", "Company: SomeCorp", nlp=nlp)
        # Subject-extracted company wins
        assert fields.company_name == "Google"

    def test_nlp_provides_company_when_subject_has_none(self):
        nlp = _make_nlp_mock(company="OpenAI")
        fields = extract("Exciting opportunity awaits", "We at OpenAI are hiring", nlp=nlp)
        assert fields.company_name == "OpenAI"

    def test_nlp_none_still_returns_fields(self):
        fields = extract("Backend Engineer at Stripe", "Great role", nlp=None)
        assert isinstance(fields, EmailJobFields)
        assert fields.company_name == "Stripe"


# ===========================================================================
# Integration: email-accounts endpoints
# ===========================================================================

@pytest.mark.anyio
async def test_list_accounts_requires_auth(client: AsyncClient):
    r = await client.get("/api/email-accounts")
    assert r.status_code == 401


@pytest.mark.anyio
async def test_list_accounts_empty(client: AsyncClient, auth_headers: dict):
    r = await client.get("/api/email-accounts", headers=auth_headers)
    assert r.status_code == 200
    assert r.json() == []


@pytest.mark.anyio
async def test_gmail_auth_url_requires_google_config(client: AsyncClient, auth_headers: dict):
    # In test env, GOOGLE_CLIENT_ID is not set → 422 UnprocessableError
    r = await client.get("/api/email-accounts/gmail/auth-url", headers=auth_headers)
    assert r.status_code in (422, 500)


@pytest.mark.anyio
async def test_imap_add_validates_connection(client: AsyncClient, auth_headers: dict):
    """Adding an IMAP account with bad credentials should fail (connection refused)."""
    r = await client.post(
        "/api/email-accounts/imap",
        json={
            "email_address": "test@example.com",
            "imap_host": "127.0.0.1",
            "imap_port": 19999,   # nothing listening here
            "app_password": "bad-password",
        },
        headers=auth_headers,
    )
    # Connection will be refused → 422
    assert r.status_code == 422


@pytest.mark.anyio
async def test_imap_add_with_mocked_connection(client: AsyncClient, auth_headers: dict):
    """With a mocked IMAP connection, the account should be created successfully."""
    with patch("app.services.email_service._connect_imap_generic") as mock_connect:
        mock_conn = MagicMock()
        mock_conn.logout.return_value = None
        mock_connect.return_value = mock_conn

        r = await client.post(
            "/api/email-accounts/imap",
            json={
                "email_address": "work@example.com",
                "imap_host": "imap.example.com",
                "imap_port": 993,
                "app_password": "secret123",
                "initial_lookback_days": 30,
            },
            headers=auth_headers,
        )

    assert r.status_code == 201
    data = r.json()
    assert data["email_address"] == "work@example.com"
    assert data["provider"] == "imap_generic"
    assert data["auth_type"] == "app_password"
    assert data["initial_lookback_days"] == 30


@pytest.mark.anyio
async def test_imap_upsert_updates_existing(client: AsyncClient, auth_headers: dict):
    """Re-connecting the same IMAP address updates rather than creating a duplicate."""
    with patch("app.services.email_service._connect_imap_generic"):
        for _ in range(2):
            r = await client.post(
                "/api/email-accounts/imap",
                json={
                    "email_address": "dup@example.com",
                    "imap_host": "imap.example.com",
                    "imap_port": 993,
                    "app_password": "pw",
                },
                headers=auth_headers,
            )
            assert r.status_code == 201

    r = await client.get("/api/email-accounts", headers=auth_headers)
    matching = [a for a in r.json() if a["email_address"] == "dup@example.com"]
    assert len(matching) == 1   # not duplicated


@pytest.mark.anyio
async def test_update_account_settings(client: AsyncClient, auth_headers: dict):
    with patch("app.services.email_service._connect_imap_generic"):
        create_r = await client.post(
            "/api/email-accounts/imap",
            json={
                "email_address": "settings@example.com",
                "imap_host": "imap.example.com",
                "imap_port": 993,
                "app_password": "pw",
                "initial_lookback_days": 90,
            },
            headers=auth_headers,
        )
    account_id = create_r.json()["id"]

    r = await client.patch(
        f"/api/email-accounts/{account_id}",
        json={"initial_lookback_days": 30, "is_active": False},
        headers=auth_headers,
    )
    assert r.status_code == 200
    data = r.json()
    assert data["initial_lookback_days"] == 30
    assert data["is_active"] is False


@pytest.mark.anyio
async def test_delete_account(client: AsyncClient, auth_headers: dict):
    with patch("app.services.email_service._connect_imap_generic"):
        create_r = await client.post(
            "/api/email-accounts/imap",
            json={
                "email_address": "delete@example.com",
                "imap_host": "imap.example.com",
                "imap_port": 993,
                "app_password": "pw",
            },
            headers=auth_headers,
        )
    account_id = create_r.json()["id"]

    r = await client.delete(f"/api/email-accounts/{account_id}", headers=auth_headers)
    assert r.status_code == 204

    r = await client.get("/api/email-accounts", headers=auth_headers)
    ids = [a["id"] for a in r.json()]
    assert account_id not in ids


@pytest.mark.anyio
async def test_imap_add_validates_active_toggle(client: AsyncClient, auth_headers: dict):
    """is_active defaults to True on creation."""
    with patch("app.services.email_service._connect_imap_generic"):
        r = await client.post(
            "/api/email-accounts/imap",
            json={
                "email_address": "active@example.com",
                "imap_host": "imap.example.com",
                "imap_port": 993,
                "app_password": "pw",
            },
            headers=auth_headers,
        )
    assert r.json()["is_active"] is True


@pytest.mark.anyio
async def test_list_logs_empty(client: AsyncClient, auth_headers: dict):
    r = await client.get("/api/crawl/logs", headers=auth_headers)
    assert r.status_code == 200
    assert r.json() == []


@pytest.mark.anyio
async def test_trigger_crawl_not_found(client: AsyncClient, auth_headers: dict):
    """Triggering a crawl for a non-existent account returns 404."""
    r = await client.post(
        "/api/crawl/trigger",
        params={"account_id": "00000000-0000-0000-0000-000000000000"},
        headers=auth_headers,
    )
    assert r.status_code == 404


@pytest.mark.anyio
async def test_trigger_crawl_creates_log(client: AsyncClient, auth_headers: dict):
    """Triggering a crawl creates an EmailCrawlLog and returns it."""
    with patch("app.services.email_service._connect_imap_generic"):
        create_r = await client.post(
            "/api/email-accounts/imap",
            json={
                "email_address": "crawl@example.com",
                "imap_host": "imap.example.com",
                "imap_port": 993,
                "app_password": "pw",
            },
            headers=auth_headers,
        )
    account_id = create_r.json()["id"]

    # Patch fetch_emails_since so the background task finishes immediately
    with patch("app.services.crawl_service._run_crawl", return_value=None):
        r = await client.post(
            "/api/crawl/trigger",
            params={"account_id": account_id},
            headers=auth_headers,
        )

    assert r.status_code == 201
    data = r.json()
    assert data["email_account_id"] == account_id
    assert data["status"] == "running"
    assert "id" in data


@pytest.mark.anyio
async def test_trigger_crawl_rejects_concurrent(client: AsyncClient, auth_headers: dict):
    """Triggering a second crawl while one is running returns 422."""
    with patch("app.services.email_service._connect_imap_generic"):
        create_r = await client.post(
            "/api/email-accounts/imap",
            json={
                "email_address": "concurrent@example.com",
                "imap_host": "imap.example.com",
                "imap_port": 993,
                "app_password": "pw",
            },
            headers=auth_headers,
        )
    account_id = create_r.json()["id"]

    # First trigger — runs immediately (background task patched)
    with patch("app.services.crawl_service._run_crawl", return_value=None):
        r1 = await client.post(
            "/api/crawl/trigger",
            params={"account_id": account_id},
            headers=auth_headers,
        )
    assert r1.status_code == 201

    # Second trigger — should be rejected because first is still "running"
    with patch("app.services.crawl_service._run_crawl", return_value=None):
        r2 = await client.post(
            "/api/crawl/trigger",
            params={"account_id": account_id},
            headers=auth_headers,
        )
    assert r2.status_code == 422


@pytest.mark.anyio
async def test_crawl_progress_endpoint_returns_sse(client: AsyncClient, auth_headers: dict):
    """The SSE progress endpoint returns event-stream content-type."""
    with patch("app.services.email_service._connect_imap_generic"):
        create_r = await client.post(
            "/api/email-accounts/imap",
            json={
                "email_address": "sse@example.com",
                "imap_host": "imap.example.com",
                "imap_port": 993,
                "app_password": "pw",
            },
            headers=auth_headers,
        )
    account_id = create_r.json()["id"]

    with patch("app.services.crawl_service._run_crawl", return_value=None):
        trigger_r = await client.post(
            "/api/crawl/trigger",
            params={"account_id": account_id},
            headers=auth_headers,
        )
    log_id = trigger_r.json()["id"]

    r = await client.get(f"/api/crawl/{log_id}/progress", headers=auth_headers)
    assert r.status_code == 200
    assert "text/event-stream" in r.headers["content-type"]
