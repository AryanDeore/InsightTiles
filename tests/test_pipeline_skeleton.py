"""Tests for task 1 (Pipeline Skeleton).

Covers:
    1.1 - the four pipeline stage modules import cleanly and expose the
          documented public symbols.
    1.2 - Cluster, Claim, Card dataclasses match the PRD/proposal schema,
          Card carries the cached verification_state field, and a full
          round-trip through JSON preserves every field.
"""

from __future__ import annotations

import json
import unittest
from datetime import datetime, timezone

from insighttiles.pipeline import (
    card,
    claim_extractor,
    clusterer,
    title_summary_writer,
    verifier,
)
from insighttiles.pipeline.card import (
    Card,
    Claim,
    ClaimValue,
    Cluster,
    card_from_dict,
    card_from_json,
    card_to_json,
)


class TestStageModulesImport(unittest.TestCase):
    """Task 1.1: every stage module imports without error and exposes
    its documented public function."""

    def test_all_stage_modules_import(self) -> None:
        # Each module is reachable as an attribute of the package.
        for module in (clusterer, claim_extractor, title_summary_writer, verifier, card):
            self.assertIsNotNone(module)

    def test_clusterer_exposes_cluster(self) -> None:
        self.assertTrue(callable(getattr(clusterer, "cluster", None)))

    def test_claim_extractor_exposes_extract(self) -> None:
        self.assertTrue(callable(getattr(claim_extractor, "extract", None)))

    def test_title_summary_writer_exposes_write(self) -> None:
        self.assertTrue(callable(getattr(title_summary_writer, "write", None)))

    def test_verifier_exposes_verify(self) -> None:
        self.assertTrue(callable(getattr(verifier, "verify", None)))

    def test_clusterer_returns_a_list_of_clusters(self) -> None:
        # Detailed clustering behavior (topic-overlap + sub-clustering, task
        # 2.2) is covered in tests/test_clusterer.py. This is just the
        # task 1.1 interface smoke test: cluster() is callable and returns
        # Cluster instances, none with an empty evidence_ids list.
        records = [
            {"evidence_id": "abc123", "locator": "Chart 1-1", "exact_text": ""},
            {"evidence_id": "def456", "locator": "Chart 1-2", "exact_text": ""},
        ]
        clusters = clusterer.cluster(records)
        self.assertIsInstance(clusters, list)
        self.assertTrue(all(isinstance(c, Cluster) for c in clusters))
        self.assertTrue(all(len(c.evidence_ids) > 0 for c in clusters))


class TestCardSchema(unittest.TestCase):
    """Task 1.2: Cluster / Claim / Card match the spec schema and the
    cached verification_state is present."""

    def test_card_has_required_spec_fields(self) -> None:
        # Proposal/spec field names — the README's older `source_groups` /
        # `image` / `interpretation` / `caveats` / `review` are out of scope
        # for this change.
        expected_fields = {
            "insight_id",
            "title",
            "summary",
            "claims",
            "sources",
            "suggested_visual",
            "confidence",
            "open_questions",
            "generated_at",
            "verification_state",
        }
        actual_fields = {f for f in Card.__dataclass_fields__}
        self.assertTrue(expected_fields.issubset(actual_fields))

    def test_card_has_cached_verification_state(self) -> None:
        card = Card(insight_id="ins_test", title="t", summary="s")
        # The cached field exists; default is the safe one
        # (none_verified) so an unverified card is never silently treated
        # as grounded.
        self.assertIn("verification_state", card.__dataclass_fields__)
        self.assertEqual(card.verification_state, "none_verified")

    def test_claim_has_required_fields(self) -> None:
        expected = {"claim_id", "text", "evidence_ids", "values", "verified"}
        self.assertTrue(expected.issubset(set(Claim.__dataclass_fields__)))
        self.assertEqual(Claim(claim_id="c", text="t").verified, False)

    def test_cluster_has_required_fields(self) -> None:
        expected = {"candidate_topic", "evidence_ids"}
        self.assertTrue(expected.issubset(set(Cluster.__dataclass_fields__)))


class TestJSONRoundTrip(unittest.TestCase):
    """Task 1.2: a Card serializes to JSON and back without losing fields."""

    def _sample_card(self) -> Card:
        generated = datetime(2026, 8, 21, tzinfo=timezone.utc).isoformat()
        return Card(
            insight_id="ins_0142",
            title="Medicare's share of personal health care spending is rising",
            summary=(
                "Two or three sentences. Every number here appears in claims below."
            ),
            claims=[
                Claim(
                    claim_id="clm_0391",
                    text="Health care spending reached 19.7 percent of GDP in 2020.",
                    evidence_ids=["7b02e4a1b2c3d4e5"],
                    values=[ClaimValue(value=19.7, unit="percent", year=2020)],
                    verified=True,
                ),
                Claim(
                    claim_id="clm_0392",
                    text="Medicare covered 16 percent of people in the U.S. in 2024.",
                    evidence_ids=["867739203e64556c"],
                    values=[ClaimValue(value=16.0, unit="percent", year=2024)],
                    verified=False,
                ),
            ],
            sources=["medpac-databook-2026#chart-1-3", "cms-gv-2024#TOT_MDCR_STDZD_PYMT_PC"],
            suggested_visual="images/medpac/chart-1-3.png",
            confidence="high",
            open_questions=["Are post-2024 projections still consistent with 2020 baseline?"],
            generated_at=generated,
            verification_state="mixed",
        )

    def test_round_trip_preserves_all_fields(self) -> None:
        original = self._sample_card()

        payload = card_to_json(original)
        self.assertIsInstance(payload, str)
        # Must be valid JSON.
        json.loads(payload)

        restored = card_from_json(payload)

        # Top-level fields are equal.
        self.assertEqual(restored.insight_id, original.insight_id)
        self.assertEqual(restored.title, original.title)
        self.assertEqual(restored.summary, original.summary)
        self.assertEqual(restored.sources, original.sources)
        self.assertEqual(restored.suggested_visual, original.suggested_visual)
        self.assertEqual(restored.confidence, original.confidence)
        self.assertEqual(restored.open_questions, original.open_questions)
        self.assertEqual(restored.generated_at, original.generated_at)
        self.assertEqual(restored.verification_state, original.verification_state)

        # Claims preserved in order with their own fields.
        self.assertEqual(len(restored.claims), len(original.claims))
        for src, dst in zip(original.claims, restored.claims):
            self.assertEqual(dst.claim_id, src.claim_id)
            self.assertEqual(dst.text, src.text)
            self.assertEqual(dst.evidence_ids, src.evidence_ids)
            self.assertEqual(dst.verified, src.verified)
            self.assertEqual(len(dst.values), len(src.values))
            for v_src, v_dst in zip(src.values, dst.values):
                self.assertEqual(v_dst.value, v_src.value)
                self.assertEqual(v_dst.unit, v_src.unit)
                self.assertEqual(v_dst.year, v_src.year)

    def test_round_trip_through_dict_helper(self) -> None:
        original = self._sample_card()
        restored = card_from_dict(json.loads(card_to_json(original)))
        # Cheap structural equality check after the heavier test above.
        self.assertEqual(
            json.loads(card_to_json(restored)),
            json.loads(card_to_json(original)),
        )


if __name__ == "__main__":
    unittest.main()
