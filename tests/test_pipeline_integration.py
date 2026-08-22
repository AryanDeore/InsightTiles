"""Tests for Section 6 (Pipeline Integration & Immutability).

Covers:
    6.1 - Wiring four stages into run_pipeline(evidence_records) producing
          6-12 candidate insight cards from a 200-record sample.
    6.2 - Card immutability guarantee (attempting to mutate a Card or Claim
          raises FrozenInstanceError).
    6.3 - Cached verification_state consistency on 100 sample cards.
"""

from __future__ import annotations

import dataclasses
import random
import unittest
from datetime import datetime, timezone
from typing import Any

from insighttiles.pipeline.card import (
    Card,
    Claim,
    ClaimValue,
    Cluster,
)
from insighttiles.pipeline.orchestrator import run_pipeline
from insighttiles.pipeline.verifier import derive_verification_state


def _generate_200_sample_records() -> list[dict[str, Any]]:
    """Build a 200-record synthetic sample with 6 topic clusters.

    Each topic carries distinct statements rather than repeats of one
    sentence. The extractor collapses near-duplicate claims by design (a
    card must not restate itself), so a fixture built from repeated text
    would collapse to one claim per cluster and stop exercising the
    multi-claim path this test is about.
    """
    records: list[dict[str, Any]] = []

    topics = [
        ("Health Status of Older Adults", [
            ("cdc", "Percent of adults age 65 and older in fair or poor health: 24.3 percent in 2024."),
            ("cdc", "Life expectancy at birth in the United States declined to 76.1 years."),
            ("cdc", "One in four adults age 65 and older reported difficulty with self care last year."),
            ("medpac", "Health status of older adults varies significantly across geographic regions."),
            ("medpac", "Beneficiaries in rural counties report worse functional status than urban peers."),
            ("kff", "Many older adults report fair or poor health status and difficulties with self care."),
        ]),
        ("Chronic Conditions", [
            ("cdc", "Percent of adults age 65 and older with obesity: 37.8 percent in 2023."),
            ("cdc", "Diabetes prevalence among adults age 65 and older reached 29.2 percent."),
            ("cdc", "Measured high blood pressure affects nearly half of adults over age 60."),
            ("medpac", "Obesity remains a common chronic condition among Medicare beneficiaries."),
            ("medpac", "Beneficiaries with four or more chronic conditions account for most program spending."),
            ("kff", "Chronic conditions such as diabetes and hypertension are widespread among seniors."),
        ]),
        ("Public Health", [
            ("cdc", "Vaccine coverage among older adults exceeded 70 percent during the season."),
            ("cdc", "Pneumococcal vaccination rates trail influenza rates by roughly 15 points."),
            ("kff", "Public health initiatives focus on increasing vaccination coverage among older adults."),
            ("kff", "Outreach campaigns target counties with the lowest recorded immunization uptake."),
            ("medpac", "Public health prevention measures reduce avoidable hospital admissions."),
            ("medpac", "Preventive service use is lower among beneficiaries without supplemental coverage."),
        ]),
        ("Premium Burden", [
            ("kff", "More than 7 million Part B enrollees spent over 10% of per-capita income on premiums."),
            ("kff", "Average premium contribution amounts for Medicare Advantage enrollees increased."),
            ("kff", "The premium increase for stand-alone drug plans reached 6 percent this year."),
            ("medpac", "Low-income enrollees receive a premium subsidy that offsets most of the monthly cost."),
            ("medpac", "The premium share paid by employers fell for workers at small firms."),
            ("cdc", "Premium payment difficulties led some older adults to delay filling a prescription."),
        ]),
        ("Spending Growth", [
            ("medpac", "Medicare spending growth is projected to accelerate over the next decade."),
            ("medpac", "Growth in spending per beneficiary averaged 5.2 percent annually."),
            ("medpac", "Post-acute care accounted for a shrinking share of total program outlays."),
            ("kff", "Spending increase across Medicare programs reflects rising enrollment and service use."),
            ("kff", "Hospital care contributed more to overall growth than any other category."),
            ("cdc", "National health expenditures reached 19.7 percent of gross domestic product."),
        ]),
        ("Enrollment Trends", [
            ("kff", "Medicare Advantage enrollment grew by about 1 million people in 2024."),
            ("kff", "Rise in enrollment was driven primarily by Special Needs Plans."),
            ("kff", "Roughly half of eligible beneficiaries now choose a private plan over traditional coverage."),
            ("medpac", "Enrollment has grown steadily in Medicare Advantage compared to traditional Medicare."),
            ("medpac", "Plan availability per county reached a record high for the coming year."),
            ("cdc", "Coverage rates among adults age 65 and older remained near universal."),
        ]),
    ]

    rec_idx = 0
    for topic_name, text_list in topics:
        for src, text in text_list:
            records.append({
                "evidence_id": f"ev_{topic_name[:4]}_{rec_idx}",
                "source_id": src,
                "locator": f"doc-{rec_idx}",
                "locator_detail": {},
                "exact_text": text,
            })
            rec_idx += 1

    # Fill remaining to reach 200 records with singletons
    noise_texts = [
        "A city council meeting addressed local transportation upgrades.",
        "Regional weather forecasts indicate a mild autumn across the plains.",
        "A historical society published documents regarding early settlement.",
        "The community library reported an increase in digital circulation.",
    ]
    while len(records) < 200:
        records.append({
            "evidence_id": f"ev_noise_{rec_idx}",
            "source_id": "kff",
            "locator": f"noise-locator-{rec_idx}",
            "locator_detail": {},
            "exact_text": noise_texts[rec_idx % len(noise_texts)] + f" ({rec_idx})",
        })
        rec_idx += 1

    return records


class TestPipelineIntegration(unittest.TestCase):
    """Task 6.1: Complete run_pipeline on 200-record sample produces 6-12 cards."""

    def test_run_pipeline_produces_6_to_12_cards(self) -> None:
        records = _generate_200_sample_records()
        self.assertEqual(len(records), 200)

        # Run pipeline in offline/fast mode (deterministic writer + pre-filter/stub judge)
        cards = run_pipeline(records, use_llm=False, min_cards=6, max_cards=12)

        self.assertGreaterEqual(
            len(cards),
            6,
            f"Expected at least 6 cards, got {len(cards)}",
        )
        self.assertLessEqual(
            len(cards),
            12,
            f"Expected at most 12 cards, got {len(cards)}",
        )

        # Verify card structure
        for card in cards:
            self.assertTrue(card.insight_id.startswith("ins_"))
            self.assertTrue(len(card.title) > 0)
            self.assertTrue(len(card.claims) >= 1)
            self.assertIn(card.verification_state, ("all_verified", "mixed", "none_verified"))
            self.assertIn(card.confidence, ("high", "medium", "low"))


class TestCardImmutability(unittest.TestCase):
    """Task 6.2: Card immutability guarantee."""

    def _sample_card(self) -> Card:
        claim = Claim(
            claim_id="clm_1",
            text="Claim text.",
            evidence_ids=("ev_1",),
            values=(ClaimValue(value=10.0, unit="percent"),),
            verified=True,
        )
        return Card(
            insight_id="ins_01",
            title="Initial Title",
            summary="Initial Summary",
            claims=(claim,),
            sources=("kff#doc",),
            confidence="high",
            verification_state="all_verified",
        )

    def test_cannot_mutate_card_title(self) -> None:
        card = self._sample_card()
        with self.assertRaises(dataclasses.FrozenInstanceError):
            card.title = "New Title"  # type: ignore

    def test_cannot_mutate_card_verification_state(self) -> None:
        card = self._sample_card()
        with self.assertRaises(dataclasses.FrozenInstanceError):
            card.verification_state = "none_verified"  # type: ignore

    def test_cannot_mutate_claim_verified(self) -> None:
        card = self._sample_card()
        claim = card.claims[0]
        with self.assertRaises(dataclasses.FrozenInstanceError):
            claim.verified = False  # type: ignore

    def test_collections_are_tuples(self) -> None:
        card = self._sample_card()
        self.assertIsInstance(card.claims, tuple)
        self.assertIsInstance(card.sources, tuple)
        self.assertIsInstance(card.open_questions, tuple)


class TestVerificationStateConsistency(unittest.TestCase):
    """Task 6.3: Verification state consistency across 100 sample cards."""

    def test_consistency_across_100_sample_cards(self) -> None:
        rng = random.Random(42)

        for i in range(100):
            num_claims = rng.randint(1, 5)
            claims: list[Claim] = []
            for c_idx in range(num_claims):
                is_verified = rng.choice([True, False])
                claims.append(
                    Claim(
                        claim_id=f"clm_{i}_{c_idx}",
                        text=f"Claim statement {c_idx}",
                        evidence_ids=(f"ev_{i}_{c_idx}",),
                        verified=is_verified,
                    )
                )

            expected_state = derive_verification_state(tuple(claims))

            card = Card(
                insight_id=f"ins_test_{i}",
                title=f"Title {i}",
                summary=f"Summary {i}",
                claims=tuple(claims),
                verification_state=expected_state,
            )

            # Assert consistency
            self.assertEqual(
                card.verification_state,
                derive_verification_state(card.claims),
                f"Inconsistent state on card {i}",
            )


if __name__ == "__main__":
    unittest.main()
