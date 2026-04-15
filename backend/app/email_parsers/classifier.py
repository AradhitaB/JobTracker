"""Keyword-based email type classifier — no LLM required.

Given an email subject + plain-text body snippet, returns one of:
    "application_confirm"  — "thank you for applying"
    "rejection"            — "not moving forward"
    "interview_invite"     — "schedule an interview"
    "offer"                — "pleased to offer"
    "other"                — unrecognised / generic
"""
from __future__ import annotations

import re

EmailType = str  # one of the strings above

# ── Keyword lists (checked against subject + first 2 kB of body, lowercase) ──

_APPLICATION_CONFIRM = [
    r"thank(s| you) for (your )?(applying|application|interest)",
    r"we('ve| have) received your application",
    r"application (received|submitted|confirmed)",
    r"your application (to|for|has been)",
    r"successfully applied",
]

_REJECTION = [
    r"unfortunately.{0,80}(not|unable|will not)",
    r"(we regret|we'?re sorry).{0,60}(inform|let you know|tell you)",
    r"not (be )?moving forward",
    r"(decided|chosen) (to|not) (pursue|move forward|proceed)",
    r"we('ve| have) decided not",
    r"your (application|candidacy|profile) (has been|was) (reviewed|considered)",
    r"(not|no longer) a (fit|match|good fit)",
    r"position has been filled",
    r"not selected",
    r"not be proceeding",
]

_INTERVIEW_INVITE = [
    r"(would like|want) to (schedule|set up|arrange).{0,40}(interview|call|chat|conversation|meeting)",
    r"(interview|screening) (request|invitation|invite)",
    r"(next step|next round)",
    r"we'd like to (speak|talk|connect|meet)",
    r"schedule.{0,40}(interview|call|phone|screen)",
    r"move (you |forward )?to the next",
    r"(technical|coding|take.?home) (screen|assessment|challenge|test)",
    r"(phone|video) (screen|interview)",
]

_OFFER = [
    r"(pleased|happy|excited|delighted) to (offer|extend an offer)",
    r"offer (of employment|letter)",
    r"job offer",
    r"we('d like| would like) to offer you",
    r"formal offer",
]


def _match_any(patterns: list[str], text: str) -> bool:
    return any(re.search(p, text) for p in patterns)


def classify(subject: str, body_snippet: str) -> EmailType:
    """Return the email type for the given subject and body snippet."""
    text = (subject + " " + body_snippet[:2_000]).lower()

    if _match_any(_OFFER, text):
        return "offer"
    if _match_any(_REJECTION, text):
        return "rejection"
    if _match_any(_INTERVIEW_INVITE, text):
        return "interview_invite"
    if _match_any(_APPLICATION_CONFIRM, text):
        return "application_confirm"
    return "other"


# ── Map email type → job phase ────────────────────────────────────────────────

EMAIL_TYPE_TO_PHASE: dict[str, str] = {
    "application_confirm": "applied",
    "rejection":           "rejected",
    "interview_invite":    "phone_screen",
    "offer":               "offer",
    "other":               "applied",
}
