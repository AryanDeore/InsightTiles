"""Tests for Section 7 (Frontend Card Sorting).

Covers:
    7.1 - Card sort by verification_state tier (all_verified -> mixed -> none_verified)
          and confidence (high -> medium -> low) within tier.
    7.2 - Stable secondary keys for ties (-source_count, insight_id) ensuring
          deterministic ordering across runs. Claim count is not a sort key.
"""

from __future__ import annotations

import random
import unittest

from insighttiles.pipeline.card import Card, Claim
from insighttiles.pipeline.sorting import card_sort_key, sort_cards


def _card(
    insight_id: str,
    verification_state: str,
    confidence: str = "medium",
    num_sources: int = 1,
    num_claims: int = 1,
) -> Card:
    claims = tuple(
        Claim(claim_id=f"clm_{insight_id}_{i}", text=f"Claim {i}")
        for i in range(num_claims)
    )
    sources = tuple(f"src_{i}" for i in range(num_sources))
    return Card(
        insight_id=insight_id,
        title=f"Card {insight_id}",
        summary="Summary",
        claims=claims,
        sources=sources,
        confidence=confidence,  # type: ignore
        verification_state=verification_state,  # type: ignore
    )


class TestCardSortingTiers(unittest.TestCase):
    """Task 7.1: Verification state tier and confidence ordering."""

    def test_sorts_by_verification_tier(self) -> None:
        c_none = _card("card_none", "none_verified", confidence="high")
        c_mixed = _card("card_mixed", "mixed", confidence="high")
        c_all = _card("card_all", "all_verified", confidence="high")

        unordered = [c_none, c_all, c_mixed]
        sorted_cards = sort_cards(unordered)

        expected_order = [c_all, c_mixed, c_none]
        self.assertEqual(
            [c.insight_id for c in sorted_cards],
            [c.insight_id for c in expected_order],
        )

    def test_sorts_by_confidence_within_tier(self) -> None:
        c_low = _card("c_low", "all_verified", confidence="low")
        c_high = _card("c_high", "all_verified", confidence="high")
        c_med = _card("c_med", "all_verified", confidence="medium")

        unordered = [c_low, c_high, c_med]
        sorted_cards = sort_cards(unordered)

        expected_order = [c_high, c_med, c_low]
        self.assertEqual(
            [c.insight_id for c in sorted_cards],
            [c.insight_id for c in expected_order],
        )

    def test_mixed_state_test_set_full_ordering(self) -> None:
        c1 = _card("1_all_high", "all_verified", "high")
        c2 = _card("2_all_med", "all_verified", "medium")
        c3 = _card("3_all_low", "all_verified", "low")
        c4 = _card("4_mixed_high", "mixed", "high")
        c5 = _card("5_mixed_med", "mixed", "medium")
        c6 = _card("6_none_high", "none_verified", "high")
        c7 = _card("7_none_low", "none_verified", "low")

        expected = [c1, c2, c3, c4, c5, c6, c7]

        # Shuffle input multiple times
        rng = random.Random(12345)
        for _ in range(10):
            shuffled = list(expected)
            rng.shuffle(shuffled)
            result = sort_cards(shuffled)
            self.assertEqual(
                [c.insight_id for c in result],
                [c.insight_id for c in expected],
            )


class TestStableSecondaryKey(unittest.TestCase):
    """Task 7.2: Deterministic secondary tie-breaking."""

    def test_ties_broken_by_source_count(self) -> None:
        # Same tier & confidence, different source counts
        c_2src = _card("c_2src", "all_verified", "high", num_sources=2, num_claims=2)
        c_1src = _card("c_1src", "all_verified", "high", num_sources=1, num_claims=2)

        sorted_cards = sort_cards([c_1src, c_2src])
        self.assertEqual(sorted_cards[0].insight_id, "c_2src")
        self.assertEqual(sorted_cards[1].insight_id, "c_1src")

    def test_claim_count_does_not_affect_order(self) -> None:
        # Same tier, confidence, and source count but different claim counts:
        # order must fall through to insight_id, not favor the larger card.
        c_3clm = _card("ins_b", "all_verified", "high", num_sources=2, num_claims=3)
        c_1clm = _card("ins_a", "all_verified", "high", num_sources=2, num_claims=1)

        sorted_cards = sort_cards([c_3clm, c_1clm])
        self.assertEqual(sorted_cards[0].insight_id, "ins_a")
        self.assertEqual(sorted_cards[1].insight_id, "ins_b")

    def test_ties_broken_by_insight_id_if_all_else_equal(self) -> None:
        c_a = _card("ins_aaa", "all_verified", "high", num_sources=1, num_claims=1)
        c_b = _card("ins_bbb", "all_verified", "high", num_sources=1, num_claims=1)

        sorted_cards = sort_cards([c_b, c_a])
        self.assertEqual(sorted_cards[0].insight_id, "ins_aaa")
        self.assertEqual(sorted_cards[1].insight_id, "ins_bbb")

    def test_ordering_is_strictly_deterministic(self) -> None:
        cards = [
            _card(f"ins_{i:03d}", "mixed", "medium", num_sources=(i % 3) + 1, num_claims=(i % 4) + 1)
            for i in range(20)
        ]
        reference_order = [c.insight_id for c in sort_cards(cards)]

        rng = random.Random(999)
        for _ in range(20):
            shuffled = list(cards)
            rng.shuffle(shuffled)
            run_order = [c.insight_id for c in sort_cards(shuffled)]
            self.assertEqual(run_order, reference_order)


if __name__ == "__main__":
    unittest.main()
