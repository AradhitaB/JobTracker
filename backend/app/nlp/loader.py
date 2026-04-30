"""Load and cache NLP models at startup.

Both models are loaded once and stored in ``app.state.nlp``.  Downstream code
accesses them via the ``NLPDep`` FastAPI dependency.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Any

log = logging.getLogger(__name__)


@dataclass
class NLPModels:
    nlp: Any                    # spaCy Language object
    encoder: Any                # SentenceTransformer object


def load_models() -> NLPModels:
    """Load spaCy + SentenceTransformer.  Raises on failure (startup aborts)."""
    import spacy
    from sentence_transformers import SentenceTransformer

    log.info("Loading spaCy en_core_web_sm…")
    nlp = spacy.load("en_core_web_sm")

    log.info("Loading sentence-transformers all-MiniLM-L6-v2…")
    encoder = SentenceTransformer("all-MiniLM-L6-v2")

    log.info("NLP models loaded")
    return NLPModels(nlp=nlp, encoder=encoder)
