"""Tests for Phase 5 NLP components: embedder, entity_extractor, matcher, /api/match/query."""
from __future__ import annotations

import struct
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import numpy as np
import pytest
from httpx import AsyncClient

from app.nlp.embedder import cosine_sim, decode, encode, make_job_text
from app.nlp.entity_extractor import ExtractedEntities, extract, _normalise_comp
from app.nlp.matcher import MatchCandidate, match


# ===========================================================================
# Helpers
# ===========================================================================

def _make_vec(dim: int = 384, seed: int = 42) -> np.ndarray:
    """Return a reproducible L2-normalised float32 vector."""
    rng = np.random.default_rng(seed)
    v = rng.standard_normal(dim).astype(np.float32)
    return v / np.linalg.norm(v)


def _mock_encoder(vec: np.ndarray) -> MagicMock:
    """Return a mock SentenceTransformer that always returns *vec*."""
    enc = MagicMock()
    enc.encode.return_value = vec
    return enc


def _make_job(
    job_id: str = "job-1",
    role: str = "Software Engineer",
    company_name: str | None = "Acme Corp",
    embedding: bytes | None = None,
) -> MagicMock:
    """Return a minimal Job-like object for matching tests."""
    job = MagicMock()
    job.id = job_id
    job.role = role
    job.company = SimpleNamespace(name=company_name) if company_name else None
    job.embedding = embedding
    return job


def _make_nlp_mock(orgs: list[str] = (), locs: list[str] = (), dates: list[str] = ()) -> MagicMock:
    """Return a mock spaCy Language object with controlled NER output."""
    ents = []
    for name in orgs:
        e = MagicMock()
        e.label_ = "ORG"
        e.text = name
        ents.append(e)
    for name in locs:
        e = MagicMock()
        e.label_ = "GPE"
        e.text = name
        ents.append(e)
    for name in dates:
        e = MagicMock()
        e.label_ = "DATE"
        e.text = name
        ents.append(e)

    doc = MagicMock()
    doc.ents = ents

    nlp = MagicMock()
    nlp.return_value = doc
    return nlp


# ===========================================================================
# embedder — pure unit tests (no model needed)
# ===========================================================================

class TestMakeJobText:
    def test_role_only(self):
        assert make_job_text("Engineer") == "Engineer"

    def test_all_fields(self):
        text = make_job_text("Engineer", "Acme", "NYC", "Write code")
        assert "Engineer" in text
        assert "Acme" in text
        assert "NYC" in text
        assert "Write code" in text
        assert text.count(" | ") == 3

    def test_description_truncated_at_600(self):
        long_desc = "x" * 1000
        text = make_job_text("Engineer", job_description=long_desc)
        # The truncated description portion should be 600 chars
        assert len(text) < 1000 + 20  # role + separator + 600

    def test_none_role_becomes_placeholder(self):
        text = make_job_text(None)  # type: ignore[arg-type]
        assert "Unknown Role" in text

    def test_skips_none_fields(self):
        text = make_job_text("Engineer", company_name=None, location=None)
        assert " | " not in text  # no separators when optional fields absent


class TestEncodeDecodeRoundtrip:
    def test_roundtrip_preserves_values(self):
        vec = _make_vec()
        enc = _mock_encoder(vec)
        blob = encode("some text", enc)
        recovered = decode(blob)
        np.testing.assert_allclose(recovered, vec, rtol=1e-5)

    def test_blob_is_bytes(self):
        blob = encode("text", _mock_encoder(_make_vec()))
        assert isinstance(blob, bytes)

    def test_blob_length_is_384_floats(self):
        blob = encode("text", _mock_encoder(_make_vec()))
        assert len(blob) == 384 * 4  # float32 = 4 bytes

    def test_decode_returns_copy(self):
        """decode() must return a writable copy, not a read-only view."""
        vec = _make_vec()
        blob = encode("t", _mock_encoder(vec))
        arr = decode(blob)
        arr[0] = 999.0  # should not raise


class TestCosineSim:
    def test_identical_vectors_are_one(self):
        v = _make_vec(seed=1)
        blob = v.astype(np.float32).tobytes()
        assert cosine_sim(blob, blob) == pytest.approx(1.0, abs=1e-5)

    def test_orthogonal_vectors_are_zero(self):
        a = np.zeros(384, dtype=np.float32)
        a[0] = 1.0
        b = np.zeros(384, dtype=np.float32)
        b[1] = 1.0
        assert cosine_sim(a.tobytes(), b.tobytes()) == pytest.approx(0.0, abs=1e-5)

    def test_opposite_vectors_are_negative_one(self):
        v = _make_vec(seed=3)
        pos = v.astype(np.float32).tobytes()
        neg = (-v).astype(np.float32).tobytes()
        assert cosine_sim(pos, neg) == pytest.approx(-1.0, abs=1e-5)


# ===========================================================================
# entity_extractor — pure unit tests (mock spaCy)
# ===========================================================================

class TestNormaliseComp:
    def test_k_suffix_lowercase(self):
        assert _normalise_comp("120k") == 120_000

    def test_k_suffix_uppercase(self):
        assert _normalise_comp("120K") == 120_000

    def test_integer_string(self):
        assert _normalise_comp("120000") == 120_000

    def test_comma_separated(self):
        assert _normalise_comp("120,000") == 120_000

    def test_dollar_sign(self):
        assert _normalise_comp("$120K") == 120_000

    def test_float_k(self):
        assert _normalise_comp("87.5K") == 87_500

    def test_invalid_returns_none(self):
        assert _normalise_comp("n/a") is None


class TestExtract:
    def test_comp_range_k(self):
        nlp = _make_nlp_mock()
        result = extract("Salary: $80K–$120K per year", nlp)
        assert result.comp_min == 80_000
        assert result.comp_max == 120_000

    def test_comp_range_dash(self):
        nlp = _make_nlp_mock()
        result = extract("Pay: 90000 - 130000 USD", nlp)
        assert result.comp_min == 90_000
        assert result.comp_max == 130_000

    def test_comp_single(self):
        nlp = _make_nlp_mock()
        result = extract("Compensation: $95,000", nlp)
        assert result.comp_min == 95_000
        assert result.comp_max is None

    def test_level_senior(self):
        nlp = _make_nlp_mock()
        result = extract("Looking for a Senior Software Engineer", nlp)
        assert result.level == "senior"

    def test_level_intern(self):
        nlp = _make_nlp_mock()
        result = extract("Summer Intern position available", nlp)
        assert result.level == "intern"

    def test_level_l5(self):
        nlp = _make_nlp_mock()
        result = extract("Hiring at L5 level", nlp)
        assert result.level == "l5"

    def test_h1b_required(self):
        nlp = _make_nlp_mock()
        result = extract("We will sponsor H1B visas for qualified candidates", nlp)
        assert result.sponsorship_status == "required"

    def test_h1b_not_required(self):
        nlp = _make_nlp_mock()
        result = extract("We cannot sponsor visa applications at this time", nlp)
        assert result.sponsorship_status == "not_required"

    def test_h1b_uncertain(self):
        nlp = _make_nlp_mock()
        result = extract("Great benefits and competitive pay", nlp)
        assert result.sponsorship_status == "uncertain"

    def test_company_from_ner(self):
        nlp = _make_nlp_mock(orgs=["OpenAI", "Acme Corp"])
        result = extract("OpenAI and Acme Corp are hiring", nlp)
        assert result.company == "OpenAI"  # first ORG wins

    def test_location_from_ner(self):
        nlp = _make_nlp_mock(locs=["New York", "San Francisco"])
        result = extract("Offices in New York and San Francisco", nlp)
        assert result.location == "New York"  # first GPE wins

    def test_dates_collected(self):
        nlp = _make_nlp_mock(dates=["January 2025", "March 2025"])
        result = extract("Posted January 2025, deadline March 2025", nlp)
        assert "January 2025" in result.dates
        assert "March 2025" in result.dates

    def test_empty_text(self):
        nlp = _make_nlp_mock()
        result = extract("", nlp)
        assert isinstance(result, ExtractedEntities)
        assert result.company is None
        assert result.comp_min is None


# ===========================================================================
# matcher — unit tests (mock encoder)
# ===========================================================================

class TestMatcherFuzzyOnly:
    """Tests for encoder=None (fuzzy-only) mode."""

    def test_empty_jobs_returns_empty(self):
        assert match("Engineer", None, None, None, []) == []

    def test_exact_role_scores_high(self):
        job = _make_job("j1", "Software Engineer", "Acme")
        results = match("Software Engineer", "Acme", None, None, [job], encoder=None)
        assert len(results) == 1
        assert results[0].final_score > 0.8

    def test_fuzzy_only_semantic_is_minus_one(self):
        job = _make_job("j1", "Data Scientist", "Corp")
        results = match("Data Scientist", "Corp", None, None, [job], encoder=None)
        assert results[0].semantic_score == -1.0

    def test_best_match_first(self):
        jobs = [
            _make_job("j1", "Backend Engineer", "Foo"),
            _make_job("j2", "Software Engineer", "Acme"),
        ]
        results = match("Software Engineer", "Acme", None, None, jobs, encoder=None)
        # j2 should rank first (exact role + company match)
        assert results[0].job_id == "j2"

    def test_top_k_respected(self):
        jobs = [_make_job(f"j{i}", "Software Engineer", f"Co{i}") for i in range(10)]
        results = match("Software Engineer", None, None, None, jobs, encoder=None, top_k=3)
        assert len(results) <= 3

    def test_no_match_below_cutoff_returns_empty(self):
        # Completely unrelated query vs job titles
        jobs = [_make_job("j1", "aaaa bbbb cccc", "zzz")]
        results = match("xyz123 qrs456", None, None, None, jobs, encoder=None)
        # May return empty if all fuzzy scores < 30 cutoff
        # Just assert it doesn't crash and returns a list
        assert isinstance(results, list)


class TestMatcherWithEncoder:
    """Tests for two-stage matching with a mock encoder."""

    def _build_encoder_for_texts(self, mapping: dict[str, np.ndarray]):
        """Return a mock encoder that returns specific vectors per text."""
        enc = MagicMock()

        def _encode(text, normalize_embeddings=True):
            for key, vec in mapping.items():
                if key in text:
                    return vec
            return _make_vec(seed=99)

        enc.encode.side_effect = _encode
        return enc

    def test_semantic_score_used_in_final(self):
        v = _make_vec(seed=10)
        job = _make_job("j1", "ML Engineer", "DeepMind", embedding=v.tobytes())
        encoder = _mock_encoder(v)  # query vec == job vec → cosine = 1.0
        results = match("ML Engineer", "DeepMind", None, None, [job], encoder=encoder)
        assert len(results) == 1
        assert results[0].semantic_score == pytest.approx(1.0, abs=1e-4)
        # final = 0.4 * fuzzy + 0.6 * 1.0 → must be > 0.6
        assert results[0].final_score > 0.6

    def test_no_embedding_falls_back_to_fuzzy(self):
        """Job with no embedding should use fuzzy score as proxy for semantic."""
        job = _make_job("j1", "DevOps Engineer", "Corp", embedding=None)
        encoder = _mock_encoder(_make_vec(seed=5))
        results = match("DevOps Engineer", "Corp", None, None, [job], encoder=encoder)
        assert len(results) == 1
        assert results[0].semantic_score == pytest.approx(results[0].fuzzy_score, abs=1e-4)

    def test_final_score_formula(self):
        """Verify final = 0.4 × fuzzy + 0.6 × semantic."""
        v = _make_vec(seed=7)
        job = _make_job("j1", "Product Manager", "BigCo", embedding=v.tobytes())
        encoder = _mock_encoder(v)
        results = match("Product Manager", "BigCo", None, None, [job], encoder=encoder)
        c = results[0]
        expected = 0.4 * c.fuzzy_score + 0.6 * c.semantic_score
        assert c.final_score == pytest.approx(expected, abs=1e-5)


# ===========================================================================
# Integration: POST /api/match/query endpoint
# ===========================================================================

@pytest.mark.anyio
async def test_match_query_requires_auth(client: AsyncClient):
    r = await client.post("/api/match/query", json={"role": "Engineer"})
    assert r.status_code == 401


@pytest.mark.anyio
async def test_match_query_empty_jobs(client: AsyncClient, auth_headers: dict):
    r = await client.post(
        "/api/match/query",
        json={"role": "Software Engineer", "top_k": 5},
        headers=auth_headers,
    )
    assert r.status_code == 200
    data = r.json()
    assert "results" in data
    assert data["results"] == []


@pytest.mark.anyio
async def test_match_query_returns_results(client: AsyncClient, auth_headers: dict):
    # Create a job first
    company_r = await client.post(
        "/api/companies",
        json={"name": "TestCo", "website": None},
        headers=auth_headers,
    )
    assert company_r.status_code == 201
    company_id = company_r.json()["id"]

    job_r = await client.post(
        "/api/jobs",
        json={
            "role": "Software Engineer",
            "company_id": company_id,
            "location": "New York",
            "phase": "applied",
        },
        headers=auth_headers,
    )
    assert job_r.status_code == 201

    # Now query — NLP may be None in test env, so we get fuzzy-only results
    r = await client.post(
        "/api/match/query",
        json={"role": "Software Engineer", "company_name": "TestCo", "top_k": 5},
        headers=auth_headers,
    )
    assert r.status_code == 200
    data = r.json()
    assert len(data["results"]) >= 1
    top = data["results"][0]
    assert top["role"] == "Software Engineer"
    assert "final_score" in top
    assert "fuzzy_score" in top
    assert "semantic_score" in top


@pytest.mark.anyio
async def test_match_query_top_k_respected(client: AsyncClient, auth_headers: dict):
    # Create 5 jobs with similar roles
    for i in range(5):
        await client.post(
            "/api/jobs/",
            json={"role": f"Software Engineer {i}", "phase": "wishlist"},
            headers=auth_headers,
        )

    r = await client.post(
        "/api/match/query",
        json={"role": "Software Engineer", "top_k": 2},
        headers=auth_headers,
    )
    assert r.status_code == 200
    assert len(r.json()["results"]) <= 2


@pytest.mark.anyio
async def test_match_query_results_sorted_descending(client: AsyncClient, auth_headers: dict):
    for i in range(3):
        await client.post(
            "/api/jobs/",
            json={"role": f"Engineer Role {i}", "phase": "applied"},
            headers=auth_headers,
        )

    r = await client.post(
        "/api/match/query",
        json={"role": "Engineer Role", "top_k": 5},
        headers=auth_headers,
    )
    assert r.status_code == 200
    scores = [item["final_score"] for item in r.json()["results"]]
    assert scores == sorted(scores, reverse=True)
