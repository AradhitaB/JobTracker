"""spaCy NER-based entity extraction for job-related text.

Used by Phase 6 email parsing to pull structured fields out of free text.
Can also be called on job descriptions to enrich scraped/imported jobs.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any


# ── Regex patterns ───────────────────────────────────────────────────────────

_COMP_RANGE_RE = re.compile(
    r"\$?\s*(\d[\d,.]*)\s*[Kk]?\s*[-–—to]+\s*\$?\s*(\d[\d,.]*)\s*[Kk]?",
    re.IGNORECASE,
)
_COMP_SINGLE_RE = re.compile(r"\$\s*(\d[\d,.]*)\s*[Kk]?")
_LEVEL_KEYWORDS = re.compile(
    r"\b(intern|junior|mid[\s-]?level|senior|staff|principal|lead|director|vp|"
    r"l[1-9]|ic[1-9]|e[1-9])\b",
    re.IGNORECASE,
)
_H1B_KEYWORDS = re.compile(
    r"\b(h[\s-]?1b|h1b|visa\s+sponsor|sponsorship\s+available|will\s+sponsor)\b",
    re.IGNORECASE,
)
_NO_SPONSOR_RE = re.compile(
    r"\b(no\s+(h[\s-]?1b|visa)\s*sponsor|not\s+sponsor|cannot\s+sponsor)\b",
    re.IGNORECASE,
)


def _normalise_comp(val: str) -> int | None:
    """Convert a salary string like '$120K' or '120,000' to an integer."""
    clean = val.replace(",", "").replace("$", "").strip()
    try:
        if clean.upper().endswith("K"):
            return int(float(clean[:-1]) * 1000)
        return int(float(clean))
    except ValueError:
        return None


# ── Result dataclass ─────────────────────────────────────────────────────────

@dataclass
class ExtractedEntities:
    company: str | None = None
    location: str | None = None
    role: str | None = None
    comp_min: int | None = None
    comp_max: int | None = None
    level: str | None = None
    sponsorship_status: str | None = None   # "required" | "not_required" | "uncertain"
    dates: list[str] = field(default_factory=list)


# ── Main extractor ───────────────────────────────────────────────────────────

def extract(text: str, nlp: Any) -> ExtractedEntities:
    """Run spaCy NER + regex passes on *text* and return structured entities."""
    doc = nlp(text[:10_000])  # cap for performance
    result = ExtractedEntities()

    orgs: list[str] = []
    locs: list[str] = []

    for ent in doc.ents:
        label = ent.label_
        t = ent.text.strip()
        if label == "ORG":
            orgs.append(t)
        elif label in ("GPE", "LOC"):
            locs.append(t)
        elif label == "DATE" and len(t) > 3:
            result.dates.append(t)

    # Heuristic: first ORG is usually the company
    if orgs:
        result.company = orgs[0]
    if locs:
        result.location = locs[0]

    # Compensation range
    m = _COMP_RANGE_RE.search(text)
    if m:
        result.comp_min = _normalise_comp(m.group(1))
        result.comp_max = _normalise_comp(m.group(2))
    else:
        # Single comp figure
        m2 = _COMP_SINGLE_RE.search(text)
        if m2:
            result.comp_min = _normalise_comp(m2.group(1))

    # Level / seniority
    lm = _LEVEL_KEYWORDS.search(text)
    if lm:
        result.level = lm.group(0).lower()

    # Sponsorship
    if _NO_SPONSOR_RE.search(text):
        result.sponsorship_status = "not_required"
    elif _H1B_KEYWORDS.search(text):
        result.sponsorship_status = "required"
    else:
        result.sponsorship_status = "uncertain"

    return result
