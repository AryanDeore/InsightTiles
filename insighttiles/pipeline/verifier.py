"""Verifier stage.

Contract (from design.md §"Verifier has three internal outcomes per claim"):

    verify(card) -> Card

For each Claim, the verifier emits one of three internal outcomes:
    verified       -> claim text (or simple derivation) appears in evidence
    unverified     -> claim text not found in evidence, no simple derivation
    unverifiable   -> cross-source synthesis / trend statement, not checkable

Internally those collapse to the per-claim `verified: bool` field on the
Card. The third outcome produces a sharper `open_questions` entry than
the second (task 5.3).

The verifier is also where the cached `verification_state` on the Card
is computed (task 5.2 / 6.3).

Real verification logic lands in task 5.x. The stub leaves the per-claim
`verified` field at its default (False) and does not set `open_questions`,
which is the safe default for an unfinished verifier: nothing is silently
treated as grounded.
"""

from __future__ import annotations

from insighttiles.pipeline.card import Card


def verify(card: Card, evidence_lookup: dict[str, dict]) -> Card:
    """Annotate every Claim on the card with its verification verdict.

    Args:
        card: A Card with populated claims. The verifier mutates a copy
            (cards are treated as immutable from the caller's side once
            returned; the frozen-dataclass enforcement is task 6.2).
        evidence_lookup: Maps `evidence_id` -> full evidence record.

    Returns:
        A Card whose Claims carry `verified` booleans, whose
        `open_questions` list reflects unverifiable claims, and whose
        cached `verification_state` is derived from the per-claim
        verdicts.

    The stub returns the card unchanged. Real logic lands in task 5.x.
    """
    return card
