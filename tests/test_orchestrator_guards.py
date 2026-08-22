"""Guards against the two silent-degradation paths in the orchestrator.

Both are regressions we actually shipped:

  1. A grounding-check failure fell back to the stub writer, whose output is
     concatenated claim text — which passes the grounding check trivially,
     because it *is* claim text. Every LLM failure therefore became a card
     titled with a chart caption and summarized by restating its own claims.

  2. Confidence was computed from source breadth alone, before verification
     ran, so a card carrying unverified claims still read "high".
"""

from __future__ import annotations

import json
import unittest
from typing import Any

from insighttiles.pipeline.card import Card, Claim
from insighttiles.pipeline.orchestrator import _derive_confidence, run_pipeline
from insighttiles.pipeline.verifier import JudgeResult


def _record(evidence_id: str, text: str, source_id: str, values: list | None = None) -> dict[str, Any]:
    return {
        "evidence_id": evidence_id,
        "source_id": source_id,
        "locator": f"loc-{evidence_id}",
        "locator_detail": {},
        "exact_text": text,
        "values": values or [],
    }


RECORDS = [
    _record("e1", "Medicare spending on hospital care grew 5 percent in 2024.", "kff"),
    _record("e2", "Part D enrollment reached 54 million beneficiaries in 2024.", "medpac"),
]


def _single_cluster(_records: list[dict[str, Any]]):
    from insighttiles.pipeline.card import Cluster

    return [Cluster(candidate_topic="Spending", evidence_ids=["e1", "e2"])]


class TestNoStubFallbackOnGroundingFailure(unittest.TestCase):
    def test_retry_receives_the_violation_feedback(self) -> None:
        prompts: list[str] = []

        def writer(_system: str, user: str) -> str:
            prompts.append(user)
            if len(prompts) == 1:
                # Ungrounded: 99 appears in no claim.
                return json.dumps({"title": "Spending rose 99 percent", "summary": "It rose 99 percent."})
            return json.dumps(
                {
                    "title": "Hospital spending grew 5 percent as Part D enrollment reached 54 million",
                    "summary": "Medicare spending on hospital care grew 5 percent in 2024.",
                }
            )

        cards = run_pipeline(
            RECORDS,
            clusterer_fn=_single_cluster,
            llm_writer=writer,
            use_llm=True,
        )

        self.assertEqual(len(prompts), 2, "writer should be retried, not stubbed")
        self.assertIn("failed the grounding check", prompts[1])
        self.assertEqual(len(cards), 1)
        self.assertNotEqual(
            cards[0].title,
            cards[0].claims[0].text,
            "title must not be a verbatim claim (that is the stub signature)",
        )

    def test_card_is_dropped_when_the_retry_also_fails(self) -> None:
        def writer(_system: str, _user: str) -> str:
            return json.dumps({"title": "Spending rose 99 percent", "summary": "It rose 99 percent."})

        cards = run_pipeline(
            RECORDS,
            clusterer_fn=_single_cluster,
            llm_writer=writer,
            use_llm=True,
        )
        self.assertEqual(cards, [], "an ungrounded card must be dropped, not stubbed")


class TestConfidenceFollowsVerification(unittest.TestCase):
    def _card(self, state: str, sources: int = 2, claims: int = 2) -> Card:
        return Card(
            insight_id="ins_test",
            title="t",
            summary="s",
            claims=tuple(
                Claim(claim_id=f"clm_{i}", text="x", evidence_ids=(f"e{i}",), verified=True)
                for i in range(claims)
            ),
            sources=tuple(f"src{i}" for i in range(sources)),
            verification_state=state,  # type: ignore[arg-type]
        )

    def test_all_verified_multi_source_is_high(self) -> None:
        self.assertEqual(_derive_confidence(self._card("all_verified")), "high")

    def test_mixed_verification_caps_at_medium(self) -> None:
        self.assertEqual(_derive_confidence(self._card("mixed")), "medium")

    def test_no_verified_claims_is_low(self) -> None:
        self.assertEqual(_derive_confidence(self._card("none_verified")), "low")

    def test_single_source_is_medium_even_when_verified(self) -> None:
        self.assertEqual(_derive_confidence(self._card("all_verified", sources=1)), "medium")

    def test_unverified_claim_downgrades_the_card(self) -> None:
        """The PRD behaviour: an unverified claim stays on the card, the card
        drops to medium, and the reviewer gets the question to resolve.

        Note the claim below does NOT appear in the cited evidence — it is a
        synthesized trend statement. That is the only shape that can reach the
        judge, because the deterministic pre-filter verifies anything quoted
        verbatim from its source. See
        `TestVerbatimClaimsCannotFailVerification` for why that currently
        makes this path unreachable from `run_pipeline`.
        """
        card = Card(
            insight_id="ins_test",
            title="Hospital spending drove the increase",
            summary="Hospital care grew faster than other categories.",
            claims=(
                Claim(
                    claim_id="clm_1",
                    text="Medicare spending on hospital care grew 5 percent in 2024.",
                    evidence_ids=("e1",),
                ),
                Claim(
                    claim_id="clm_2",
                    text="This growth has accelerated every year since 2019.",
                    evidence_ids=("e1",),
                ),
            ),
            sources=("kff#a", "medpac#b"),
        )

        def judge(claim: dict[str, Any], _evidence: list[dict[str, Any]]) -> JudgeResult:
            return JudgeResult(
                verdict="unverifiable",
                reasoning="Trend statement not substantiated by the cited snippet.",
                open_question="Which source establishes year-over-year growth since 2019?",
            )

        from insighttiles.pipeline.verifier import verify

        lookup = {r["evidence_id"]: r for r in RECORDS}
        verified = verify(card, lookup, judge_call=judge, use_llm=True)

        self.assertEqual(len(verified.claims), 2, "the unverified claim stays on the card")
        self.assertEqual(verified.verification_state, "mixed")
        self.assertEqual(_derive_confidence(verified), "medium")
        self.assertTrue(verified.open_questions, "reviewer must get the question to resolve")


class TestVerbatimClaimsCannotFailVerification(unittest.TestCase):
    """Documents why no card in the review queue has ever shown a mixed state.

    The extractor copies the first sentence of a record verbatim, and the
    verifier's deterministic pre-filter marks any verbatim substring of the
    cited evidence as verified without consulting the judge. Verification is
    therefore tautological for every claim the pipeline currently produces.

    This test asserts the current behaviour so that adding a claim-synthesis
    stage (which is what makes unverified claims possible) forces a
    deliberate update here rather than silently changing the trust model.
    """

    def test_judge_is_never_reached_for_extracted_claims(self) -> None:
        judge_calls: list[dict[str, Any]] = []

        def judge(claim: dict[str, Any], _evidence: list[dict[str, Any]]) -> JudgeResult:
            judge_calls.append(claim)
            return JudgeResult(verdict="unverified", reasoning="should not be reached")

        def writer(_system: str, _user: str) -> str:
            return json.dumps(
                {
                    "title": "Hospital spending grew 5 percent as Part D enrollment reached 54 million",
                    "summary": "Medicare spending on hospital care grew 5 percent in 2024.",
                }
            )

        cards = run_pipeline(
            RECORDS,
            clusterer_fn=_single_cluster,
            llm_writer=writer,
            llm_judge=judge,
            use_llm=True,
        )

        self.assertEqual(judge_calls, [], "verbatim claims short-circuit the judge")
        self.assertEqual(cards[0].verification_state, "all_verified")
        self.assertEqual(cards[0].open_questions, ())


if __name__ == "__main__":
    unittest.main()
