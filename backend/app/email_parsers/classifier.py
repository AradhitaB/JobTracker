"""Keyword-based email type classifier — no LLM required.

Given an email subject + plain-text body snippet, returns one of:
    "application_confirm"  — "thank you for applying"
    "rejection"            — "not moving forward"
    "phone_screen"         — recruiter/intro call
    "technical_screen"     — coding challenge, HackerRank, etc.
    "onsite"               — on-site, panel, interview loop
    "interview_invite"     — generic interview (fallback for unrecognised invite)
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

_OFFER = [
    r"(pleased|happy|excited|delighted) to (offer|extend an offer)",
    r"offer (of employment|letter)",
    r"job offer",
    r"we('d like| would like) to offer you",
    r"formal offer",
]

# More specific interview sub-types — checked before the generic fallback.

_ONSITE = [
    r"on.?site (interview|loop|visit|round|day)",
    r"in.?person (interview|meeting|visit)",
    r"interview (loop|panel|day)",
    r"(final|panel).{0,20}(round|interview)",
    r"fly.{0,15}(you|out|in).{0,20}(interview|us|office)",
    r"(virtual|zoom).{0,20}(final|panel|loop|onsite)",
]

_TECHNICAL_SCREEN = [
    r"(technical|coding|take.?home|online) (screen|assessment|challenge|test|exercise|interview)",
    r"hacker.?rank|code.?signal|code.?pair|karat|codility",
    r"coding (challenge|test|exercise|assessment)",
    r"technical (round|evaluation|screen)",
    r"(complete|finish).{0,30}(assessment|challenge|exercise)",
]

_PHONE_SCREEN = [
    r"phone (screen|interview|call|chat)",
    r"recruiter (call|screen|chat|interview)",
    r"intro(ductory)? (call|chat|conversation|screen)",
    r"(30|15|45).?min(ute)? (call|chat|conversation)",
    r"quick (call|chat|connect|sync)",
]

_INTERVIEW_GENERIC = [
    r"(would like|want) to (schedule|set up|arrange).{0,40}(interview|call|chat|conversation|meeting|screening)",
    r"(interview|screening) (request|invitation|invite)",
    r"(next step|next round)",
    r"we'd like to (speak|talk|connect|meet)",
    r"schedule.{0,40}(interview|call|phone|screen)",
    r"move (you |forward )?to the next",
]


def _match_any(patterns: list[str], text: str) -> bool:
    return any(re.search(p, text) for p in patterns)


def classify(subject: str, body_snippet: str) -> EmailType:
    """Return the email type for the given subject and body snippet.

    Priority order: offer > rejection > onsite > technical_screen >
    phone_screen > interview_invite > application_confirm > other
    """
    text = (subject + " " + body_snippet[:2_000]).lower()

    if _match_any(_OFFER, text):
        return "offer"
    if _match_any(_REJECTION, text):
        return "rejection"
    if _match_any(_ONSITE, text):
        return "onsite"
    if _match_any(_TECHNICAL_SCREEN, text):
        return "technical_screen"
    if _match_any(_PHONE_SCREEN, text):
        return "phone_screen"
    if _match_any(_INTERVIEW_GENERIC, text):
        return "interview_invite"
    if _match_any(_APPLICATION_CONFIRM, text):
        return "application_confirm"
    return "other"


# ── Map email type → job phase ────────────────────────────────────────────────

EMAIL_TYPE_TO_PHASE: dict[str, str] = {
    "application_confirm": "applied",
    "rejection":           "rejected",
    "phone_screen":        "phone_screen",
    "technical_screen":    "technical_screen",
    "onsite":              "onsite",
    "interview_invite":    "phone_screen",   # generic fallback
    "offer":               "offer",
}
