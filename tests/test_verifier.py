"""Tests for Section 5 (Verifier Stage).

Covers:
    5.1 - Three internal outcomes (verified, unverified, unverifiable) with
          deterministic pre-filter and LLM-as-judge fallback. Tests known-good
          and known-bad claims.
    5.2 - Verification state derivation (all_verified / mixed / none_verified)
          from per-claim verdicts.
    5.3 - Open questions populated from judge reasoning, with sharper
          inquiries for unverifiable claims than factual notes for unverified.
    5.4 - Synthesis and trend statements classified as unverifiable with
          verified: false.
"""

from __future__ import annotations

import os
import unittest
from dotenv import load_dotenv

from insighttiles.pipeline.card import Card, Claim, ClaimValue
from insighttiles.pipeline.verifier import (
    JudgeResult,
    _deterministic_prefilter,
    derive_verification_state,
    verify,
    verify_claim,
)

load_dotenv()


def _make_claim(
    claim_id: str,
    text: str,
    evidence_ids: list[str] | None = None,
    values: list[ClaimValue] | None = None,
    verified: bool = False,
) -> Claim:
    return Claim(
        claim_id=claim_id,
        text=text,
        evidence_ids=evidence_ids or ["ev_1"],
        values=values or [],
        verified=verified,
    )


class TestDeterministicPreFilter(unittest.TestCase):
    """Task 5.1: Pre-filter fast path without LLM calls."""

    def test_exact_text_match_verifies(self) -> None:
        claim = _make_claim(
            "c1",
            "Obesity rate is 37.8 percent in 2023.",
            evidence_ids=["e1"],
            values=[ClaimValue(value=37.8, unit="percent", year=2023)],
        )
        records = [
            {"evidence_id": "e1", "exact_text": "Obesity rate is 37.8 percent in 2023."}
        ]
        res = _deterministic_prefilter(claim, records)
        self.assertIsNotNone(res)
        self.assertEqual(res.verdict, "verified")
        self.assertIsNone(res.open_question)

    def test_missing_evidence_records_unverified(self) -> None:
        claim = _make_claim("c1", "Some assertion.")
        res = _deterministic_prefilter(claim, [])
        self.assertIsNotNone(res)
        self.assertEqual(res.verdict, "unverified")
        self.assertIsNotNone(res.open_question)

    def test_rephrased_or_different_numbers_delegates_to_judge(self) -> None:
        claim = _make_claim(
            "c1",
            "Spending reached 25 percent in 2024.",
            evidence_ids=["e1"],
        )
        records = [
            {"evidence_id": "e1", "exact_text": "Spending reached 19.7 percent in 2024."}
        ]
        # Pre-filter should be None (inconclusive) so LLM judge gets to evaluate
        res = _deterministic_prefilter(claim, records)
        self.assertIsNone(res)


class TestVerificationStateDerivation(unittest.TestCase):
    """Task 5.2: Verification state computation."""

    def test_all_verified_state(self) -> None:
        claims = [
            _make_claim("c1", "Claim 1", verified=True),
            _make_claim("c2", "Claim 2", verified=True),
        ]
        self.assertEqual(derive_verification_state(claims), "all_verified")

    def test_mixed_state(self) -> None:
        claims = [
            _make_claim("c1", "Claim 1", verified=True),
            _make_claim("c2", "Claim 2", verified=False),
        ]
        self.assertEqual(derive_verification_state(claims), "mixed")

    def test_none_verified_state(self) -> None:
        claims = [
            _make_claim("c1", "Claim 1", verified=False),
            _make_claim("c2", "Claim 2", verified=False),
        ]
        self.assertEqual(derive_verification_state(claims), "none_verified")

    def test_empty_claims_none_verified(self) -> None:
        self.assertEqual(derive_verification_state([]), "none_verified")


class TestJudgeOutcomesAndOpenQuestions(unittest.TestCase):
    """Task 5.1 & 5.3: Three outcomes and differing open questions."""

    def test_mock_judge_produces_three_outcomes(self) -> None:
        def mock_judge(claim_dict: dict, evidence_records: list[dict]) -> JudgeResult:
            text = claim_dict.get("text", "")
            if "grounded" in text:
                return JudgeResult(verdict="verified", reasoning="Matches evidence.")
            elif "contradiction" in text:
                return JudgeResult(
                    verdict="unverified",
                    reasoning="Contradicts cited figure.",
                    open_question="Check why the figure differs from the source text.",
                )
            else:
                return JudgeResult(
                    verdict="unverifiable",
                    reasoning="Longitudinal trend assertion without baseline data.",
                    open_question="What specific multi-year dataset proves this year-over-year increase?",
                )

        c1 = _make_claim("c1", "grounded statement", evidence_ids=["e1"])
        c2 = _make_claim("c2", "contradiction statement", evidence_ids=["e2"])
        c3 = _make_claim("c3", "trend statement", evidence_ids=["e3"])

        records = {
            "e1": {"evidence_id": "e1", "exact_text": "text 1"},
            "e2": {"evidence_id": "e2", "exact_text": "text 2"},
            "e3": {"evidence_id": "e3", "exact_text": "text 3"},
        }

        card = Card(
            insight_id="ins_1",
            title="Title",
            summary="Summary",
            claims=[c1, c2, c3],
        )

        verified_card = verify(card, records, judge_call=mock_judge)

        self.assertTrue(verified_card.claims[0].verified)
        self.assertFalse(verified_card.claims[1].verified)
        self.assertFalse(verified_card.claims[2].verified)
        self.assertEqual(verified_card.verification_state, "mixed")

        # Open questions populated:
        self.assertEqual(len(verified_card.open_questions), 2)
        # Verify sharpness difference between unverifiable and unverified
        unverified_q = verified_card.open_questions[0]
        unverifiable_q = verified_card.open_questions[1]
        self.assertIn("differs", unverified_q)
        self.assertIn("multi-year dataset", unverifiable_q)


class TestLiveLLMVerifierAndTrends(unittest.TestCase):
    """Task 5.1 & 5.4: Live LLM judge on synthesis and trend claims."""

    def test_live_judge_on_known_good_and_trend_claims(self) -> None:
        if not os.getenv("OPENAI_API_KEY"):
            self.skipTest("OPENAI_API_KEY not set")

        evidence = {
            "kff_01": {
                "evidence_id": "kff_01",
                "exact_text": (
                    "More than 7 million Medicare beneficiaries enrolled in Medicare "
                    "Part B in 2024 spent more than 10% of their annual per capita income "
                    "on Part B premiums alone."
                ),
                "source_id": "kff",
                "locator": "premium-burden",
            }
        }

        # 1. Known-good claim
        claim_good = _make_claim(
            "c_good",
            "More than 7 million Part B enrollees spent over 10% of per-capita income on Part B premiums in 2024.",
            evidence_ids=["kff_01"],
            values=[
                ClaimValue(value=7000000, unit="people", year=2024),
                ClaimValue(value=10, unit="percent_of_income"),
            ],
        )

        # 2. Known-bad claim (mismatched numbers/date)
        claim_bad = _make_claim(
            "c_bad",
            "More than 15 million enrollees spent over 25% of their income on Part B in 2020.",
            evidence_ids=["kff_01"],
            values=[
                ClaimValue(value=15000000, unit="people", year=2020),
                ClaimValue(value=25, unit="percent_of_income"),
            ],
        )

        # 3. Trend / synthesis statement (cannot be confirmed from single 2024 snippet)
        claim_trend = _make_claim(
            "c_trend",
            "This premium burden has grown steadily every single year since 2015 across all states.",
            evidence_ids=["kff_01"],
        )

        card = Card(
            insight_id="ins_test",
            title="Premium burden analysis",
            summary="Summary text",
            claims=[claim_good, claim_bad, claim_trend],
        )

        verified_card = verify(card, evidence)

        # claim_good verified=True
        self.assertTrue(verified_card.claims[0].verified)
        # claim_bad verified=False
        self.assertFalse(verified_card.claims[1].verified)
        # claim_trend verified=False
        self.assertFalse(verified_card.claims[2].verified)

        # Verification state should be mixed
        self.assertEqual(verified_card.verification_state, "mixed")
        self.assertGreaterEqual(len(verified_card.open_questions), 1)


if __name__ == "__main__":
    unittest.main()
