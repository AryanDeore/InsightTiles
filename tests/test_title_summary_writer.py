"""Tests for Section 4 (Title/Summary Writer + Constraint Checker).

Covers:
    4.1 - Title/summary writer generates title and summary constrained to facts in
          the claim set. Tests deterministic stub, mocked LLM calls, and live OpenAI
          calls when API key is available.
    4.2 - Constraint checker validates factual grounding and rejects cards with
          facts or numbers absent from claims.
"""

from __future__ import annotations

import json
import os
import unittest
from dotenv import load_dotenv

from insighttiles.pipeline.card import Claim, ClaimValue
from insighttiles.pipeline.title_summary_writer import (
    ConstraintViolation,
    TitleSummaryWriterError,
    check_title_summary_grounding,
    write,
)

load_dotenv()


def _claim(
    claim_id: str,
    text: str,
    *,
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


PRD_EXAMPLE_CLAIMS = [
    _claim(
        "clm_premium_share",
        "More than 7 million Part B enrollees spent over 10% of per-capita income on Part B premiums in 2024.",
        values=[
            ClaimValue(value=7_000_000, unit="people", year=2024),
            ClaimValue(value=10, unit="percent_of_income"),
        ],
        verified=True,
    ),
    _claim(
        "clm_premium_trend",
        "This burden has grown every year since 2019.",
        verified=False,
    ),
]

PRD_EXAMPLE_EXPECTED = {
    "title": (
        "A meaningful slice of Part B enrollees spend over a tenth of "
        "their income on premiums alone"
    ),
    "summary": (
        "Millions of Medicare beneficiaries pay more than 10% of "
        "per-capita income just for Part B premiums, before any care is "
        "delivered. That is a fixed cost that lands hardest on the "
        "lowest-income enrollees."
    ),
}


class TestDeterministicStub(unittest.TestCase):
    """Task 4.1: When LLM is disabled or unavailable, write() returns stub."""

    def test_stub_returns_first_claim_as_title(self) -> None:
        claims = [_claim("c1", "First claim text.")]
        title, summary = write(claims, use_llm=False)
        self.assertEqual(title, "First claim text.")
        self.assertEqual(summary, "")

    def test_stub_joins_remaining_claims_as_summary(self) -> None:
        claims = [
            _claim("c1", "First."),
            _claim("c2", "Second."),
            _claim("c3", "Third."),
        ]
        title, summary = write(claims, use_llm=False)
        self.assertEqual(title, "First.")
        self.assertEqual(summary, "Second. Third.")

    def test_empty_claims_raises(self) -> None:
        with self.assertRaises(ValueError):
            write([], use_llm=False)


class TestLLMPath(unittest.TestCase):
    """Task 4.1: write() with custom or mocked LLM caller."""

    def test_writes_returns_llm_output(self) -> None:
        captured: dict[str, str] = {}

        def llm_call(system: str, user: str) -> str:
            captured["system"] = system
            captured["user"] = user
            return json.dumps(PRD_EXAMPLE_EXPECTED)

        title, summary = write(
            PRD_EXAMPLE_CLAIMS,
            candidate_topic="Premium Burden",
            llm_call=llm_call,
        )
        self.assertEqual(title, PRD_EXAMPLE_EXPECTED["title"])
        self.assertEqual(summary, PRD_EXAMPLE_EXPECTED["summary"])
        self.assertIn("trust contract", captured["system"])
        self.assertIn("Premium Burden", captured["user"])
        self.assertIn("clm_premium_share", captured["user"])
        self.assertIn("clm_premium_trend", captured["user"])

    def test_user_prompt_marks_unverified_claims(self) -> None:
        captured: list[str] = []

        def capturing(system: str, user: str) -> str:
            captured.append(user)
            return json.dumps({"title": "Sample title", "summary": "Sample summary"})

        write(PRD_EXAMPLE_CLAIMS, candidate_topic="", llm_call=capturing)
        self.assertIn("verified: false", captured[0])

    def test_invalid_json_raises_writer_error(self) -> None:
        def llm_call(system: str, user: str) -> str:
            return "not json at all"

        with self.assertRaises(TitleSummaryWriterError):
            write(PRD_EXAMPLE_CLAIMS, llm_call=llm_call)

    def test_missing_keys_raise_writer_error(self) -> None:
        def llm_call(system: str, user: str) -> str:
            return json.dumps({"title": "only a title"})

        with self.assertRaises(TitleSummaryWriterError):
            write(PRD_EXAMPLE_CLAIMS, llm_call=llm_call)

    def test_non_string_keys_raise_writer_error(self) -> None:
        def llm_call(system: str, user: str) -> str:
            return json.dumps({"title": 42, "summary": "ok"})

        with self.assertRaises(TitleSummaryWriterError):
            write(PRD_EXAMPLE_CLAIMS, llm_call=llm_call)


class TestLiveLLMCall(unittest.TestCase):
    """Task 4.1: Live test with OpenAI API if key is present."""

    def test_live_openai_generation(self) -> None:
        if not os.getenv("OPENAI_API_KEY"):
            self.skipTest("OPENAI_API_KEY not configured")

        title, summary = write(PRD_EXAMPLE_CLAIMS, candidate_topic="Premium Burden")
        self.assertTrue(len(title) > 0)
        self.assertTrue(len(summary) > 0)

        violations = check_title_summary_grounding(title, summary, PRD_EXAMPLE_CLAIMS)
        self.assertEqual(
            violations,
            [],
            f"Live LLM generated ungrounded facts: {violations}",
        )


class TestConstraintCheckerAcceptsGrounded(unittest.TestCase):
    """Task 4.2: constraint checker passes grounded title and summary."""

    def test_passes_when_every_fact_is_in_claims(self) -> None:
        title = "7 million Part B enrollees face high premium burden"
        summary = (
            "More than 7 million Part B enrollees spent over 10% of "
            "per-capita income on Part B premiums in 2024. The burden "
            "has grown rapidly."
        )
        violations = check_title_summary_grounding(title, summary, PRD_EXAMPLE_CLAIMS)
        self.assertEqual(violations, [])

    def test_passes_the_prd_example(self) -> None:
        title = PRD_EXAMPLE_EXPECTED["title"]
        summary = PRD_EXAMPLE_EXPECTED["summary"]
        violations = check_title_summary_grounding(title, summary, PRD_EXAMPLE_CLAIMS)
        self.assertEqual(violations, [])

    def test_passes_stub_output(self) -> None:
        title, summary = write(PRD_EXAMPLE_CLAIMS, use_llm=False)
        violations = check_title_summary_grounding(title, summary, PRD_EXAMPLE_CLAIMS)
        self.assertEqual(violations, [])


class TestConstraintCheckerRejectsUngrounded(unittest.TestCase):
    """Task 4.2: constraint checker rejects title/summary with facts not in claims."""

    def test_rejects_fabricated_number_in_title(self) -> None:
        claims = [_claim("c1", "Spending was 19.7 percent of GDP in 2020.")]
        title = "Spending hit 25 percent of GDP"
        summary = ""
        violations = check_title_summary_grounding(title, summary, claims)
        self.assertEqual(len(violations), 1)
        self.assertEqual(violations[0].field, "title")
        self.assertIn("25", violations[0].reason)

    def test_rejects_fabricated_year_in_summary(self) -> None:
        claims = [_claim("c1", "Spending was 19.7 percent of GDP in 2020.")]
        title = "Spending was 19.7 percent of GDP"
        summary = "By 2025, this had risen sharply."
        violations = check_title_summary_grounding(title, summary, claims)
        self.assertEqual(len(violations), 1)
        self.assertEqual(violations[0].field, "summary")
        self.assertIn("2025", violations[0].reason)

    def test_rejects_empty_title(self) -> None:
        violations = check_title_summary_grounding("", "summary text", PRD_EXAMPLE_CLAIMS)
        self.assertEqual(len(violations), 1)
        self.assertEqual(violations[0].field, "title")

    def test_rejects_empty_summary_when_multiple_claims(self) -> None:
        violations = check_title_summary_grounding("Title here", "", PRD_EXAMPLE_CLAIMS)
        self.assertEqual(len(violations), 1)
        self.assertEqual(violations[0].field, "summary")

    def test_allows_empty_summary_for_single_claim(self) -> None:
        single = [_claim("c1", "Only one claim text.")]
        violations = check_title_summary_grounding("Only one claim text.", "", single)
        summary_violations = [v for v in violations if v.field == "summary"]
        self.assertEqual(summary_violations, [])


if __name__ == "__main__":
    unittest.main()
