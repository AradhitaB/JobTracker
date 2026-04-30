"""Extract structured job fields from a classified email.

Uses spaCy NER (Phase 5 entity_extractor) + additional regex passes
specific to email bodies (subject lines often contain role / company).
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any


@dataclass
class EmailJobFields:
    role: str | None = None
    company_name: str | None = None
    location: str | None = None
    comp_min: int | None = None
    comp_max: int | None = None
    level: str | None = None
    sponsorship_status: str | None = None
    # Raw text used for fuzzy/semantic matching
    raw_text: str = ""


# ── Subject line patterns ──────────────────────────────────────────────────────

# "Software Engineer at Google"  /  "Your application to SWE @ Google"
# NOTE: intentionally excludes dash connectors (–, —, -) — those are handled
# exclusively by _CO_DASH_ROLE_RE below to avoid mis-parsing "Co – Role" subjects.
_ROLE_AT_CO_RE = re.compile(
    r"(?:application (?:to|for)|applying (?:to|for)|position[:\s]+)?"
    r"(?P<role>[A-Z][A-Za-z ,/&()-]{2,60}?)"
    r"\s+(?:at|@|with)\s+"
    r"(?P<company>[A-Z][A-Za-z0-9 ,.'&()-]{1,60}?)(?:\s|$|,|:)",
)

# "Your application – Google – Software Engineer"
_CO_DASH_ROLE_RE = re.compile(
    r"(?P<company>[A-Z][A-Za-z0-9 ,.'&()-]{1,50}?)"
    r"\s+[–—-]\s+"
    r"(?P<role>[A-Z][A-Za-z ,/&()-]{2,60}?)(?:\s*[–—-]|$)",
)


def _extract_from_subject(subject: str) -> tuple[str | None, str | None]:
    """Try to extract (role, company) from the email subject line."""
    for pattern in (_ROLE_AT_CO_RE, _CO_DASH_ROLE_RE):
        m = pattern.search(subject)
        if m:
            role = m.group("role").strip(" ,-")
            company = m.group("company").strip(" ,-")
            return role or None, company or None
    return None, None


# ── NLP-based extraction ──────────────────────────────────────────────────────

def extract(
    subject: str,
    body: str,
    nlp: Any | None = None,
) -> EmailJobFields:
    """Return structured job fields extracted from an email.

    *nlp* is the spaCy Language object (optional — falls back to regex-only).
    """
    raw_text = f"{subject}\n\n{body[:3_000]}"
    result = EmailJobFields(raw_text=raw_text)

    # Step 1: Try subject-line pattern first (usually most reliable)
    role_s, company_s = _extract_from_subject(subject)
    result.role = role_s
    result.company_name = company_s

    # Step 2: Run spaCy NER on combined text
    if nlp is not None:
        from app.nlp.entity_extractor import extract as ner_extract
        entities = ner_extract(raw_text, nlp)

        if result.role is None:
            result.role = entities.role
        if result.company_name is None:
            result.company_name = entities.company
        if result.location is None:
            result.location = entities.location
        if result.comp_min is None:
            result.comp_min = entities.comp_min
        if result.comp_max is None:
            result.comp_max = entities.comp_max
        if result.level is None:
            result.level = entities.level
        if result.sponsorship_status is None:
            result.sponsorship_status = entities.sponsorship_status

    return result
