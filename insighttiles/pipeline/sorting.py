"""Card sorting stage for frontend review queue.

Sorts candidate insight cards so reviewers see the most grounded and reliable
insights first:
    1. Verification state tier:
       all_verified (Tier 1) -> mixed (Tier 2) -> none_verified (Tier 3)
    2. Confidence level within tier:
       high -> medium -> low
    3. Stable secondary keys for ties:
       Source diversity (-len(sources)) -> insight_id

Claim count is deliberately not a sort key: the extractor's quality gate and
near-duplicate dedup already determine how many usable claims a card has, so
using raw count again here would just reward quantity over quality.
"""

from __future__ import annotations

from typing import Any, Sequence

from insighttiles.pipeline.card import Card, Confidence, VerificationState

VERIFICATION_TIER_ORDER: dict[VerificationState, int] = {
    "all_verified": 0,
    "mixed": 1,
    "none_verified": 2,
}

CONFIDENCE_ORDER: dict[Confidence, int] = {
    "high": 0,
    "medium": 1,
    "low": 2,
}


def card_sort_key(card: Card) -> tuple[int, int, int, str]:
    """Compute the deterministic 4-tuple sorting key for a card."""
    tier = VERIFICATION_TIER_ORDER.get(card.verification_state, 99)
    conf = CONFIDENCE_ORDER.get(card.confidence, 99)
    source_count = -len(card.sources)
    stable_id = card.insight_id
    return (tier, conf, source_count, stable_id)


def sort_cards(cards: Sequence[Card]) -> list[Card]:
    """Sort candidate insight cards by verification tier, confidence, and stable secondary keys.

    Args:
        cards: Sequence of Card instances.

    Returns:
        A new list of Card instances in ranked review order.
    """
    return sorted(cards, key=card_sort_key)
