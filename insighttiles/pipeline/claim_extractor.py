"""Claim extractor stage.

Contract (from design.md §"Pipeline as four sequential stages"):

    extract(cluster) -> List[Claim]

For each evidence record in the cluster, the extractor produces one Claim
with minimal rephrasing. Numbers from the source evidence must be preserved
verbatim (task 3.1 verification).

Every extracted Claim must carry at least one `evidence_id` — orphan claims
fail the card-schema validation (insight-generation spec).
"""

from __future__ import annotations

from insighttiles.pipeline.card import Claim, Cluster


def extract(cluster: Cluster, evidence_lookup: dict[str, dict]) -> list[Claim]:
    """Produce one Claim per evidence_id in the cluster.

    Args:
        cluster: A Cluster from the clusterer stage.
        evidence_lookup: Maps `evidence_id` -> full evidence record, so
            the extractor can pull `exact_text` and `values` to populate
            the Claim without re-walking the store.

    Returns:
        A list of Claims, one per evidence_id in the cluster.

    The stub returns one claim per evidence_id with the verbatim
    `exact_text` and the evidence_id link. Real extraction logic
    (minimal rephrasing, value preservation) lands in task 3.1.
    """
    claims: list[Claim] = []
    for evidence_id in cluster.evidence_ids:
        record = evidence_lookup.get(evidence_id, {})
        claims.append(
            Claim(
                claim_id=f"clm_{evidence_id[:8]}",
                text=str(record.get("exact_text", "")),
                evidence_ids=[evidence_id],
                values=[],  # populated in task 3.1 from record["values"]
                verified=False,  # set by verifier in task 5.x
            )
        )
    return claims
