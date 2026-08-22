"""Tests for Section 3 (Claim Extractor).

Covers:
    3.1 - the claim extractor produces one Claim per evidence record with
          minimal rephrasing, and extracted claims preserve the exact
          numbers from source evidence (verified with known figures).
    3.2 - every extracted Claim carries at least one evidence_id, and the
          test fails when the extractor is given an opportunity to produce
          an orphan claim (covered by: the orphan test asserts the *bad*
          extractor behavior fails; we run it once with the good
          extractor to confirm it stays clean).
"""

from __future__ import annotations

import unittest
from typing import Any

from insighttiles.pipeline.card import Claim, Cluster
from insighttiles.pipeline.claim_extractor import (
    _first_sentence,
    claim_quality_issue,
    _stable_claim_id,
    _values_from_record,
    extract,
)


def _record(
    evidence_id: str,
    exact_text: str,
    values: list[dict] | None = None,
    source_id: str = "test",
) -> dict[str, Any]:
    return {
        "evidence_id": evidence_id,
        "source_id": source_id,
        "locator": "test-locator",
        "locator_detail": {},
        "exact_text": exact_text,
        "values": values or [],
    }


class TestFirstSentenceExtraction(unittest.TestCase):
    """Task 3.1: 'minimal rephrasing' = first sentence + boilerplate strip."""

    def test_first_sentence_takes_only_the_first(self) -> None:
        text = "The number reached 19.7 percent in 2024. Later it grew further."
        self.assertEqual(_first_sentence(text), "The number reached 19.7 percent in 2024.")

    def test_first_sentence_strips_note_prefix(self) -> None:
        text = "Note: Hospital costs rose 5 percent. Other text follows."
        self.assertEqual(_first_sentence(text), "Hospital costs rose 5 percent.")

    def test_first_sentence_strips_source_prefix(self) -> None:
        text = "Source: Medicare spending grew by 3 percent."
        self.assertEqual(_first_sentence(text), "Medicare spending grew by 3 percent.")

    def test_first_sentence_no_boundary_returns_whole_text(self) -> None:
        text = "A statistic with no terminal punctuation"
        self.assertEqual(_first_sentence(text), "A statistic with no terminal punctuation")


class TestValuesFromRecord(unittest.TestCase):
    """Task 3.1: Claim values come from the source record's parsed values."""

    def test_populates_values_from_record(self) -> None:
        record = _record("e1", "...", values=[{"value": 24.3, "unit": "percent", "year": 2024}])
        values = _values_from_record(record)
        self.assertEqual(len(values), 1)
        self.assertEqual(values[0].value, 24.3)
        self.assertEqual(values[0].unit, "percent")
        self.assertEqual(values[0].year, 2024)

    def test_drops_malformed_values_without_crashing(self) -> None:
        # The CDC adapter's parse_values is strict enough that this
        # shouldn't happen in practice, but a record with a malformed
        # entry shouldn't sink the whole claim.
        record = _record(
            "e1",
            "...",
            values=[
                {"value": "not-a-number", "unit": "percent"},  # bad
                {"value": 5.0, "unit": "percent", "year": 2023},  # good
            ],
        )
        values = _values_from_record(record)
        self.assertEqual(len(values), 1)
        self.assertEqual(values[0].value, 5.0)

    def test_handles_missing_values_field(self) -> None:
        record = {"evidence_id": "e1", "exact_text": "..."}  # no "values" key
        self.assertEqual(_values_from_record(record), [])


class TestExtract(unittest.TestCase):
    """Task 3.1: extract(cluster, evidence_lookup) returns one Claim per
    evidence record with numbers preserved verbatim."""

    def test_one_claim_per_evidence_id(self) -> None:
        cluster = Cluster(
            candidate_topic="Chronic Conditions",
            evidence_ids=["e1", "e2", "e3"],
        )
        records = {
            "e1": _record("e1", "Obesity rate among adults is 37.8 percent."),
            "e2": _record("e2", "Hypertension affects 60 percent of seniors."),
            "e3": _record("e3", "Diabetes prevalence rose 2 percent last year."),
        }
        claims = extract(cluster, records)
        self.assertEqual(len(claims), 3)
        self.assertEqual([c.evidence_ids[0] for c in claims], ["e1", "e2", "e3"])

    def test_numbers_preserved_verbatim(self) -> None:
        """The exact-figure test the task asks for: extract from a record
        with a known figure, assert the claim text contains that exact
        figure (not 'roughly X', not rounded)."""
        cluster = Cluster(candidate_topic="X", evidence_ids=["cdc_health"])
        records = {
            "cdc_health": _record(
                "cdc_health",
                "Percent of noninstitutionalized adults age 65 and older in fair or poor health: 24.3% (2024). Other text follows.",
                values=[{"value": 24.3, "unit": "percent", "year": 2024}],
            )
        }
        claims = extract(cluster, records)
        self.assertEqual(len(claims), 1)
        self.assertIn("24.3%", claims[0].text)
        self.assertIn("2024", claims[0].text)
        # And the parsed value carried through:
        self.assertEqual(len(claims[0].values), 1)
        self.assertEqual(claims[0].values[0].value, 24.3)

    def test_claim_id_is_stable_across_runs(self) -> None:
        cluster = Cluster(candidate_topic="X", evidence_ids=["abc"])
        records = {"abc": _record("abc", "Medicare spending rose 5 percent in 2024.")}
        c1 = extract(cluster, records)[0]
        c2 = extract(cluster, records)[0]
        self.assertEqual(c1.claim_id, c2.claim_id)
        # And it's prefixed with clm_ per spec convention:
        self.assertTrue(c1.claim_id.startswith("clm_"))

    def test_stable_claim_id_function_independently(self) -> None:
        # Documenting the format directly so a future schema change here
        # is an intentional decision, not an accident.
        self.assertEqual(_stable_claim_id("abc"), "clm_a9993e364706")
        self.assertTrue(len(_stable_claim_id("abc")) > 4)

    def test_claim_values_unchanged_by_extraction(self) -> None:
        """The claim's values list is a copy of the source record's values
        (no fabrication, no loss)."""
        cluster = Cluster(candidate_topic="X", evidence_ids=["e1"])
        records = {
            "e1": _record(
                "e1",
                "Medicare spent $1 trillion on hospital care.",
                values=[{"value": 1.0, "unit": "usd_trillion", "year": 2024}],
            )
        }
        claim = extract(cluster, records)[0]
        self.assertEqual(len(claim.values), 1)
        self.assertEqual(claim.values[0].unit, "usd_trillion")
        self.assertEqual(claim.values[0].year, 2024)

    def test_verified_defaults_to_false(self) -> None:
        # The verifier's job (task 5.x) is to set this; until then it
        # must be False so an unverified claim is never silently treated
        # as grounded.
        cluster = Cluster(candidate_topic="X", evidence_ids=["e1"])
        records = {"e1": _record("e1", "Enrollment grew by 12 percent in 2024.")}
        self.assertFalse(extract(cluster, records)[0].verified)


class TestEveryClaimHasEvidenceId(unittest.TestCase):
    """Task 3.2: every extracted Claim carries at least one evidence_id."""

    def test_every_claim_has_at_least_one_evidence_id(self) -> None:
        cluster = Cluster(candidate_topic="X", evidence_ids=["e1", "e2", "e3"])
        records = {
            f"e{i}": _record(f"e{i}", f"Program {i} enrollment grew by {i} percent in 2024.")
            for i in range(1, 4)
        }
        claims = extract(cluster, records)
        self.assertGreater(len(claims), 0)
        for claim in claims:
            self.assertGreaterEqual(
                len(claim.evidence_ids),
                1,
                f"orphan claim produced: {claim}",
            )

    def test_orphan_detection_with_bad_extractor_fails(self) -> None:
        """The task explicitly asks: 'verify the test fails when the
        extractor produces an orphan claim'. We model a broken extractor
        (one that drops the evidence_ids link) and assert that its output
        fails the invariant. This proves the *test* would catch an
        orphan-producing bug in extract()."""

        class _BrokenExtractor:
            """Mimics extract() but forgets to populate evidence_ids."""

            def __call__(self, cluster, evidence_lookup):
                out = []
                for evidence_id in cluster.evidence_ids:
                    record = evidence_lookup.get(evidence_id, {})
                    out.append(
                        Claim(
                            claim_id="broken",
                            text=str(record.get("exact_text", "")),
                            evidence_ids=[],  # BUG: orphan
                            values=[],
                            verified=False,
                        )
                    )
                return out

        cluster = Cluster(candidate_topic="X", evidence_ids=["e1"])
        records = {"e1": _record("e1", "Some text.")}

        broken_claims = _BrokenExtractor()(cluster, records)
        orphan_produced = any(len(c.evidence_ids) == 0 for c in broken_claims)
        self.assertTrue(
            orphan_produced,
            "broken extractor should produce an orphan claim",
        )

        # And the real extractor does NOT produce orphans (sanity check
        # that we're not testing the wrong thing):
        real_claims = extract(cluster, records)
        self.assertFalse(any(len(c.evidence_ids) == 0 for c in real_claims))


if __name__ == "__main__":
    unittest.main()


class TestClaimQualityGate(unittest.TestCase):
    """The extractor drops source text that cannot function as a claim.

    Every string below was pulled from a card that actually shipped to the
    review queue, which is how the gate's thresholds were chosen.
    """

    def test_drops_bare_terms(self) -> None:
        self.assertEqual(claim_quality_issue("Diabetes"), "too_short")
        self.assertEqual(claim_quality_issue("Obesity"), "too_short")
        self.assertEqual(claim_quality_issue("C-SNPs."), "too_short")

    def test_drops_numbered_figure_labels(self) -> None:
        text = (
            "Figure 6.17: Average Annual Premium Contributions Paid by Covered "
            "Workers for Single and Family Coverage, by Firm Characteristics, 2023"
        )
        self.assertEqual(claim_quality_issue(text), "figure_label")

    def test_drops_truncated_list_fragments(self) -> None:
        self.assertEqual(
            claim_quality_issue("prevention (e.g., obesity, cancer); and"),
            "fragment",
        )

    def test_drops_section_headings(self) -> None:
        self.assertEqual(
            claim_quality_issue("US National Health Spending Growth by Type of Spending, 2022-2024"),
            "heading",
        )

    def test_drops_document_self_reference(self) -> None:
        text = (
            "This chart collection explores National Health Expenditure (NHE) data "
            "from the Centers for Medicare and Medicaid Services (CMS)."
        )
        self.assertEqual(claim_quality_issue(text), "meta_reference")

    def test_keeps_short_but_checkable_statements(self) -> None:
        self.assertIsNone(claim_quality_issue("Obesity rate is 37.8 percent."))
        self.assertIsNone(
            claim_quality_issue("Diabetes is the most common cause of renal failure.")
        )

    def test_keeps_sentences_starting_with_proper_nouns(self) -> None:
        # The heading check must not fire on real sentences that happen to
        # open with capitalized entities.
        text = "Medicare and Medicaid spending grew faster than GDP in 2024."
        self.assertIsNone(claim_quality_issue(text))

    def test_unusable_records_produce_no_claim(self) -> None:
        cluster = Cluster(candidate_topic="X", evidence_ids=["e1", "e2"])
        records = {
            "e1": _record("e1", "Diabetes"),
            "e2": _record("e2", "Diabetes is the most common cause of renal failure."),
        }
        claims = extract(cluster, records)
        self.assertEqual(len(claims), 1)
        self.assertEqual(claims[0].evidence_ids[0], "e2")


class TestNearDuplicateDedup(unittest.TestCase):
    """The clusterer groups restatements of one figure by design; the
    extractor collapses them so a card does not repeat itself."""

    def test_collapses_restatements_keeping_the_richer_claim(self) -> None:
        cluster = Cluster(candidate_topic="X", evidence_ids=["e1", "e2"])
        records = {
            "e1": _record(
                "e1",
                "The coronavirus pandemic generated both a public health crisis and "
                "an economic crisis, with major implications for Medicaid.",
            ),
            "e2": _record(
                "e2",
                "In March 2020, the COVID-19 pandemic generated both a public health "
                "crisis and an economic crisis, with major implications for Medicaid "
                "and its beneficiaries.",
            ),
        }
        claims = extract(cluster, records)
        self.assertEqual(len(claims), 1)
        self.assertIn("March 2020", claims[0].text)

    def test_keeps_genuinely_different_claims(self) -> None:
        cluster = Cluster(candidate_topic="X", evidence_ids=["e1", "e2"])
        records = {
            "e1": _record(
                "e1",
                "Promoting evidence-based, measurable interventions to improve "
                "prevention and chronic disease management.",
            ),
            "e2": _record(
                "e2",
                "Promoting consumer-facing, technology-driven solutions for the "
                "prevention and management of chronic diseases.",
            ),
        }
        self.assertEqual(len(extract(cluster, records)), 2)

    def test_prefers_the_claim_carrying_numbers(self) -> None:
        cluster = Cluster(candidate_topic="X", evidence_ids=["e1", "e2"])
        records = {
            "e1": _record("e1", "Medicare spending on hospital care grew last year."),
            "e2": _record(
                "e2",
                "Medicare spending on hospital care grew 5 percent last year.",
                values=[{"value": 5.0, "unit": "percent", "year": 2024}],
            ),
        }
        claims = extract(cluster, records)
        self.assertEqual(len(claims), 1)
        self.assertEqual(len(claims[0].values), 1)
