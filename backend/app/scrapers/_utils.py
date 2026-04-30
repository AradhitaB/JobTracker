"""Shared helpers for all scrapers."""
from __future__ import annotations

import re

USER_AGENT = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/124.0.0.0 Safari/537.36"
)

# ── Compensation ──────────────────────────────────────────────────────────────
_COMP_RE = re.compile(
    r"\$\s*([\d,]+(?:\.\d+)?)\s*[Kk]?"
    r"(?:\s*[-–—to]+\s*\$?\s*([\d,]+(?:\.\d+)?)\s*[Kk]?)?",
)


def extract_comp_range(text: str) -> tuple[int | None, int | None]:
    """Return (comp_min, comp_max) in whole dollars. K suffix handled."""
    for m in _COMP_RE.finditer(text):
        raw_lo = m.group(1).replace(",", "")
        raw_hi = m.group(2)
        lo = float(raw_lo)
        if lo < 1000:  # likely "K" format
            lo *= 1000
        hi = float(raw_hi.replace(",", "")) if raw_hi else lo
        if hi < 1000:
            hi *= 1000
        if 20_000 <= lo <= 2_000_000:  # sanity range for annual salary
            return int(lo), int(hi)
    return None, None


# ── Level ─────────────────────────────────────────────────────────────────────
_LEVEL_PATTERNS = [
    (re.compile(r"\bstaff\b", re.I), "Staff"),
    (re.compile(r"\bprincipal\b", re.I), "Principal"),
    (re.compile(r"\bdirector\b", re.I), "Director"),
    (re.compile(r"\bsenior\b|\bsr\b\.?", re.I), "Senior"),
    (re.compile(r"\bjunior\b|\bjr\b\.?", re.I), "Junior"),
    (re.compile(r"\blead\b", re.I), "Lead"),
    (re.compile(r"\bmanager\b", re.I), "Manager"),
    (re.compile(r"\bL[3-9]\b"), "IC"),
    (re.compile(r"\bentry.?level\b", re.I), "Entry"),
    (re.compile(r"\bintern\b", re.I), "Intern"),
]


def extract_level(text: str) -> str | None:
    for pattern, label in _LEVEL_PATTERNS:
        if pattern.search(text):
            return label
    return None


# ── Remote type ───────────────────────────────────────────────────────────────
def extract_remote_type(text: str) -> str | None:
    t = text.lower()
    if "remote" in t and "hybrid" not in t:
        return "remote"
    if "hybrid" in t:
        return "hybrid"
    if "on-site" in t or "onsite" in t or "in-office" in t or "in office" in t:
        return "onsite"
    return None


# ── Sponsorship ───────────────────────────────────────────────────────────────
_NO_SPONSOR = re.compile(
    r"will not sponsor|not able to sponsor|unable to sponsor|"
    r"no.*visa.*sponsor|not.*provide.*sponsor|"
    r"must be.*authorized|must have.*authorization|"
    r"citizens.*only|permanent residents only",
    re.I,
)
_YES_SPONSOR = re.compile(
    r"will sponsor|h.?1.?b.*sponsor|visa.*sponsor|"
    r"sponsor.*visa|open to.*sponsor",
    re.I,
)


def extract_sponsorship(text: str) -> str | None:
    if _NO_SPONSOR.search(text):
        return "not_required"
    if _YES_SPONSOR.search(text):
        return "required"
    return None


# ── Misc ──────────────────────────────────────────────────────────────────────
def first_text(*elements: object) -> str | None:
    for el in elements:
        if el and hasattr(el, "get_text"):
            t = el.get_text(strip=True)
            if t:
                return t
    return None


def truncate(text: str | None, max_len: int) -> str | None:
    if text is None:
        return None
    return text[:max_len] if len(text) > max_len else text
