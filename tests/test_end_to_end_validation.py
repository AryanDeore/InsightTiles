"""Tests for Section 8 (End-to-End Validation against Real Evidence Store).

Covers:
    8.1 - Run full pipeline against real evidence files (KFF + MedPAC + CDC)
          producing a ranked candidate set.
    8.2 - Spot-check 5 generated cards:
          - Confirm title/summary facts are supported by claims.
          - Confirm all claim citations resolve to real evidence records (zero
            fabricated citations).
"""

from __future__ import annotations

import json
import os
import unittest
from pathlib import Path
from dotenv import load_dotenv

from insighttiles.pipeline.card import Card
from insighttiles.pipeline.orchestrator import run_pipeline
from insighttiles.pipeline.sorting import sort_cards
from insighttiles.pipeline.title_summary_writer import check_title_summary_grounding

load_dotenv()


def _load_real_evidence_store() -> list[dict]:
    """Load all records from real JSONL evidence files."""
    records: list[dict] = []
    base_path = Path(__file__).resolve().parents[1] / "evidence"

    files = [
        base_path / "cdc.jsonl",
        base_path / "medpac.jsonl",
        base_path / "kff.discovery.union.selected.jsonl",
    ]

    for file_path in files:
        if not file_path.exists():
            continue
        with open(file_path, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line:
                    records.append(json.loads(line))

    return records


class TestEndToEndValidation(unittest.TestCase):
    """Tasks 8.1 & 8.2: End-to-end execution on real multi-source corpus."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.all_records = _load_real_evidence_store()
        cls.evidence_lookup = {
            str(r["evidence_id"]): r
            for r in cls.all_records
            if "evidence_id" in r
        }

    def test_full_corpus_loaded(self) -> None:
        self.assertGreater(
            len(self.all_records),
            30000,
            f"Expected >30,000 real evidence records, got {len(self.all_records)}",
        )

    def test_end_to_end_pipeline_generates_cards(self) -> None:
        """Task 8.1: Run full pipeline against real evidence store."""
        cards = run_pipeline(
            self.all_records,
            min_cards=6,
            max_cards=12,
            use_llm=bool(os.getenv("OPENAI_API_KEY")),
        )

        self.assertGreaterEqual(len(cards), 6, f"Expected >=6 cards, got {len(cards)}")
        self.assertLessEqual(len(cards), 12, f"Expected <=12 cards, got {len(cards)}")

        sorted_cards = sort_cards(cards)
        self.assertEqual(len(sorted_cards), len(cards))

        # Check that cards have valid verification states
        states = {c.verification_state for c in sorted_cards}
        self.assertTrue(states.issubset({"all_verified", "mixed", "none_verified"}))

    def test_spot_check_five_generated_cards(self) -> None:
        """Task 8.2: Spot check 5 generated cards for real citations & grounding."""
        cards = run_pipeline(
            self.all_records,
            min_cards=6,
            max_cards=10,
            use_llm=bool(os.getenv("OPENAI_API_KEY")),
        )
        self.assertGreaterEqual(len(cards), 5, "Need at least 5 cards for spot-check")

        sample_5 = cards[:5]

        for idx, card in enumerate(sample_5, 1):
            # 1. Check title & summary grounding against claims
            violations = check_title_summary_grounding(card.title, card.summary, list(card.claims))
            self.assertEqual(
                violations,
                [],
                f"Card {idx} ({card.insight_id}) failed constraint grounding: {violations}",
            )

            # 2. Check that every claim points to real evidence records (zero fabricated citations)
            for claim in card.claims:
                self.assertGreaterEqual(
                    len(claim.evidence_ids),
                    1,
                    f"Card {idx} claim {claim.claim_id} has no cited evidence IDs",
                )
                for eid in claim.evidence_ids:
                    self.assertIn(
                        eid,
                        self.evidence_lookup,
                        f"Fabricated citation detected! {eid} not found in evidence store.",
                    )
                    evidence_rec = self.evidence_lookup[eid]
                    self.assertTrue(
                        len(evidence_rec.get("exact_text", "")) > 0,
                        f"Evidence record {eid} has empty text.",
                    )

            # 3. Check sources array points to real source names
            self.assertGreaterEqual(len(card.sources), 1)
            for s in card.sources:
                self.assertTrue(any(src in s for src in ("kff", "medpac", "cdc", "cms")))


if __name__ == "__main__":
    unittest.main()
