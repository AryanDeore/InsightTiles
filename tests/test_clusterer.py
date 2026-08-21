"""Tests for Section 2 (Clusterer).

Covers:
    2.1 - the `clusterer` module exposes a `Clusterer` Protocol that a
          minimal stub implementation satisfies, and the module compiles.
    2.2 - the topic-overlap + vector-store sub-clustering strategy
          produces at least 3 non-trivial (size >= 2) clusters from a
          50-record sample with deliberate topic overlap, including at
          least one cross-source cluster.
    2.3 - the clusterer never produces a cluster with zero evidence_ids,
          and returns an empty list on empty input.
"""

from __future__ import annotations

import shutil
import tempfile
import unittest
from pathlib import Path
from typing import Any

from insighttiles.pipeline.card import Cluster
from insighttiles.pipeline import clusterer as clusterer_module
from insighttiles.pipeline.clusterer import (
    DEFAULT_CLUSTERER,
    SEED_TOPICS,
    Clusterer,
    cluster,
)


class _StubClusterer:
    """Minimal object that satisfies the Clusterer Protocol."""

    def cluster(self, evidence_records: list[dict[str, Any]]) -> list[Cluster]:
        return [
            Cluster(candidate_topic="stub", evidence_ids=[r["evidence_id"]])
            for r in evidence_records
        ]


def _record(evidence_id: str, source_id: str, exact_text: str) -> dict[str, Any]:
    return {
        "evidence_id": evidence_id,
        "source_id": source_id,
        "locator": "test-locator",
        "locator_detail": {},
        "exact_text": exact_text,
    }


def _sample_50_records() -> list[dict[str, Any]]:
    """Build a 50-record sample with deliberate topic overlap.

    Three groups of near-duplicate phrasing (so semantic similarity clears
    the 0.65 threshold within each group), spread across sources so at
    least one cluster is cross-source. The remaining records are noise
    that should not cluster with anything.
    """
    records: list[dict[str, Any]] = []

    # Group A: "Chronic Conditions" - obesity, cross KFF + CDC + MedPAC.
    chronic_texts = [
        ("cdc", "Percent of adults age 65 and older with obesity: 37.8 percent in 2023."),
        ("cdc", "Percent of adults age 65 and older with obesity: 36.1 percent in 2022."),
        ("medpac", "Obesity remains a common chronic condition among Medicare beneficiaries age 65 and older."),
        ("kff", "Obesity is a common chronic condition affecting adults age 65 and older nationwide."),
    ]
    for i, (src, text) in enumerate(chronic_texts):
        records.append(_record(f"chronic_{i}", src, text))

    # Group B: "Premium Burden" - KFF + MedPAC.
    premium_texts = [
        ("kff", "The average premium contribution for Medicare Advantage enrollees rose sharply this year."),
        ("kff", "Average premium contribution amounts for Medicare Advantage enrollees increased again."),
        ("medpac", "Premium contribution amounts for Medicare Advantage enrollees have increased over time."),
    ]
    for i, (src, text) in enumerate(premium_texts):
        records.append(_record(f"premium_{i}", src, text))

    # Group C: "Spending Growth" - MedPAC only, still non-trivial (2+).
    spending_texts = [
        ("medpac", "Medicare spending growth is projected to accelerate over the next decade."),
        ("medpac", "Projected Medicare spending growth remains a top concern for policymakers."),
    ]
    for i, (src, text) in enumerate(spending_texts):
        records.append(_record(f"spending_{i}", src, text))

    # Noise: unrelated single records that should not cluster with anything
    # or with each other (no shared seed-topic keywords, no shared vocabulary).
    noise_topics = [
        "Local weather patterns shifted unexpectedly across the region this spring.",
        "The museum unveiled a new exhibit on ancient maritime trade routes.",
        "A city council meeting addressed zoning changes for a downtown block.",
        "The novelist released a memoir detailing years spent abroad.",
        "A regional orchestra announced its upcoming winter concert season.",
    ]
    for i in range(50 - len(records)):
        text = noise_topics[i % len(noise_topics)] + f" (variant {i})"
        records.append(_record(f"noise_{i}", "kff", text))

    assert len(records) == 50
    return records


class TestClustererInterface(unittest.TestCase):
    """Task 2.1: Clusterer Protocol exists, stub compiles and conforms."""

    def test_clusterer_protocol_is_defined(self) -> None:
        self.assertTrue(callable(getattr(Clusterer, "cluster", None)))

    def test_stub_satisfies_protocol(self) -> None:
        impl = _StubClusterer()
        self.assertIsInstance(impl, Clusterer)

    def test_module_level_cluster_is_callable(self) -> None:
        # Empty input must return an empty list (task 2.3 invariant).
        result = cluster([])
        self.assertEqual(result, [])

    def test_default_clusterer_is_a_clusterer(self) -> None:
        self.assertIsNotNone(DEFAULT_CLUSTERER)


class TestTopicOverlapClustering(unittest.TestCase):
    """Task 2.2: first clustering strategy (topic-overlap + vector-store
    sub-clustering) produces non-trivial, cross-source clusters."""

    @classmethod
    def setUpClass(cls) -> None:
        # Use a temporary Qdrant storage path so tests don't pollute the
        # project's .qdrant/ directory and so each test run starts clean.
        cls._tmpdir = tempfile.mkdtemp(prefix="insighttiles-clusterer-test-")
        cls._original_qdrant_path = clusterer_module.QDRANT_STORAGE_PATH
        clusterer_module.QDRANT_STORAGE_PATH = Path(cls._tmpdir) / "qdrant"
        # Reset the lazy singleton so the new path takes effect.
        clusterer_module._qdrant_client = None

        cls.records = _sample_50_records()
        cls.clusters = cluster(cls.records)

    @classmethod
    def tearDownClass(cls) -> None:
        clusterer_module.QDRANT_STORAGE_PATH = cls._original_qdrant_path
        clusterer_module._qdrant_client = None
        shutil.rmtree(cls._tmpdir, ignore_errors=True)

    def test_produces_at_least_three_non_trivial_clusters(self) -> None:
        non_trivial = [c for c in self.clusters if len(c.evidence_ids) >= 2]
        self.assertGreaterEqual(
            len(non_trivial),
            3,
            f"expected >=3 non-trivial clusters, got {len(non_trivial)}: {self.clusters}",
        )

    def test_no_cluster_has_fewer_than_two_evidence_ids(self) -> None:
        # Task 2.3 invariant: the clusterer never emits a cluster it
        # wouldn't call non-trivial; true isolates are dropped rather than
        # emitted as singletons.
        for c in self.clusters:
            self.assertGreaterEqual(len(c.evidence_ids), 2)

    def test_at_least_one_cluster_is_cross_source(self) -> None:
        lookup = {r["evidence_id"]: r["source_id"] for r in self.records}
        cross_source_clusters = [
            c
            for c in self.clusters
            if len({lookup[eid] for eid in c.evidence_ids}) > 1
        ]
        self.assertGreaterEqual(
            len(cross_source_clusters),
            1,
            f"expected at least one cross-source cluster, got clusters: {self.clusters}",
        )

    def test_noise_records_do_not_form_spurious_clusters(self) -> None:
        clustered_ids = {eid for c in self.clusters for eid in c.evidence_ids}
        noise_ids_clustered = {eid for eid in clustered_ids if eid.startswith("noise_")}
        self.assertEqual(noise_ids_clustered, set())

    def test_cluster_topics_are_drawn_from_seed_topics(self) -> None:
        for c in self.clusters:
            self.assertIn(c.candidate_topic, SEED_TOPICS)


class TestEmptyInput(unittest.TestCase):
    """Task 2.3: clusterer returns an empty list on empty input."""

    def test_empty_input_returns_empty_list(self) -> None:
        self.assertEqual(cluster([]), [])


if __name__ == "__main__":
    unittest.main()
