"""Pipeline orchestrator.

Coordinates the four stages:
    [clusterer] -> [claim_extractor] -> [title_summary_writer] -> [verifier] -> Card

Enforces card immutability, constraint checks, and candidate card ranking
(prioritizing multi-source clusters to surface cross-source insights).
"""

from __future__ import annotations

import hashlib
import logging
from dataclasses import replace
from datetime import datetime, timezone
from typing import Any, Callable

from insighttiles.pipeline.card import Card, Claim
from insighttiles.pipeline.claim_extractor import extract
from insighttiles.pipeline.clusterer import cluster as default_cluster
from insighttiles.pipeline.title_summary_writer import (
    check_title_summary_grounding,
    write,
)
from insighttiles.pipeline.verifier import JudgeResult, verify

logger = logging.getLogger(__name__)


def _stable_insight_id(topic: str, evidence_ids: tuple[str, ...]) -> str:
    """Generate deterministic insight_id from topic and evidence_ids."""
    raw = f"{topic}::{','.join(sorted(evidence_ids))}"
    return "ins_" + hashlib.sha1(raw.encode("utf-8")).hexdigest()[:8]


def _violation_feedback(violations: list[Any]) -> str:
    """Render constraint violations as corrective instructions for the writer."""
    lines = [
        f"- {v.field}: {v.reason} (in: {v.sentence!r})"
        for v in violations
        if getattr(v, "sentence", "")
    ] or [f"- {v.field}: {v.reason}" for v in violations]
    return (
        "\nYour previous attempt failed the grounding check:\n"
        + "\n".join(lines)
        + "\n\nRewrite the title and summary using only facts that appear in the "
        "claims above. Do not introduce, round, or reword any number, year, or "
        "named entity that is not present verbatim in a claim. Return strict JSON."
    )


def _derive_confidence(card: Card) -> str:
    """Derive card confidence from verification state and source breadth.

    Verification is the dominant term: a card carrying unverified claims
    cannot be 'high' no matter how many sources back the verified ones.
    Source breadth only distinguishes a fully verified card from a merely
    adequate one.
    """
    if card.verification_state == "none_verified":
        return "low"
    if card.verification_state == "mixed":
        return "medium"
    if len(card.sources) > 1 and len(card.claims) >= 2:
        return "high"
    return "medium"


def _rank_clusters(
    clusters: list[Any],
    evidence_lookup: dict[str, dict[str, Any]],
) -> list[Any]:
    """Rank clusters prioritizing source diversity.

    Raw cluster/evidence size is deliberately not a scoring factor: it would
    reward claim *count* rather than claim quality, and the extractor's
    quality gate and near-duplicate dedup already determine how many usable
    claims a cluster yields.
    """
    scored: list[tuple[float, Any]] = []

    for c in clusters:
        eids = set(c.evidence_ids)
        sources = {
            evidence_lookup[eid].get("source_id", "unknown")
            for eid in eids
            if eid in evidence_lookup
        }
        # Multi-source clusters score significantly higher (spine + flavoring)
        source_score = len(sources) * 10.0
        scored.append((source_score, c))

    scored.sort(key=lambda item: -item[0])

    # Deduplicate clusters sharing more than 50% identical evidence IDs
    seen_eids: set[str] = set()
    selected: list[Any] = []

    for _, c in scored:
        c_eids = set(c.evidence_ids)
        overlap = c_eids & seen_eids
        if len(c_eids) > 0 and (len(overlap) / len(c_eids)) > 0.5 and len(selected) >= 6:
            continue
        selected.append(c)
        seen_eids.update(c_eids)

    return selected


def run_pipeline(
    evidence_records: list[dict[str, Any]],
    *,
    clusterer_fn: Callable[[list[dict[str, Any]]], list[Any]] | None = None,
    llm_writer: Callable[[str, str], str] | None = None,
    llm_judge: Callable[[dict[str, Any], list[dict[str, Any]]], JudgeResult] | None = None,
    min_cards: int = 6,
    max_cards: int = 12,
    min_claims_per_card: int = 2,
    use_llm: bool = True,
) -> list[Card]:
    """Run the complete four-stage insight generation pipeline.

    Args:
        evidence_records: List of evidence records from adapters.
        clusterer_fn: Optional custom clustering strategy.
        llm_writer: Optional custom LLM caller for title/summary writer.
        llm_judge: Optional custom LLM judge caller for verifier.
        min_cards: Minimum target card count.
        max_cards: Maximum target card count.
        min_claims_per_card: Usable claims a cluster must retain after the
            extractor's quality gate for it to become a card.
        use_llm: Whether to invoke LLMs for writing and verification.

    Returns:
        A list of immutable Card instances (typically 6-12 cards).
    """
    if not evidence_records:
        return []

    evidence_lookup: dict[str, dict[str, Any]] = {
        str(r["evidence_id"]): r
        for r in evidence_records
        if "evidence_id" in r
    }

    # 1. Clustering stage
    cluster_func = clusterer_fn or default_cluster
    raw_clusters = cluster_func(evidence_records)
    if not raw_clusters:
        return []

    ranked_clusters = _rank_clusters(raw_clusters, evidence_lookup)

    cards: list[Card] = []
    generated_timestamp = datetime.now(timezone.utc).isoformat()

    for candidate_cluster in ranked_clusters:
        if len(cards) >= max_cards:
            break

        # 2. Claim extraction stage. The extractor drops unusable and
        # near-duplicate claims, so a cluster can come back thinner than its
        # evidence_ids suggest — or empty. An insight is a cross-claim
        # observation, so a cluster that survives with a single claim has
        # nothing to synthesize and is skipped.
        claims: list[Claim] = extract(candidate_cluster, evidence_lookup)
        if len(claims) < min_claims_per_card:
            logger.debug(
                "skipping cluster '%s': %d usable claim(s) after filtering, need %d",
                candidate_cluster.candidate_topic,
                len(claims),
                min_claims_per_card,
            )
            continue

        # 3. Title / summary writer stage
        try:
            title, summary = write(
                claims,
                candidate_topic=candidate_cluster.candidate_topic,
                llm_call=llm_writer,
                use_llm=use_llm,
            )
        except Exception as exc:
            logger.warning("Writer stage failed for cluster %s: %s", candidate_cluster, exc)
            continue

        # Constraint check (Task 4.2 enforcement)
        violations = check_title_summary_grounding(title, summary, claims)
        if violations:
            # Retry the writer with the violations fed back, so it can correct
            # the ungrounded tokens. Falling back to the stub here (the old
            # behaviour) silently turned every grounding failure into a
            # concatenated-claims card that passed the check trivially, because
            # stub output *is* claim text — which is how chart-caption titles
            # and restated-claim summaries reached the review queue.
            try:
                title, summary = write(
                    claims,
                    candidate_topic=candidate_cluster.candidate_topic,
                    llm_call=llm_writer,
                    use_llm=use_llm,
                    feedback=_violation_feedback(violations),
                )
            except Exception as exc:
                logger.warning("Writer retry failed for cluster %s: %s", candidate_cluster, exc)
                continue
            violations = check_title_summary_grounding(title, summary, claims)
            if violations:
                logger.info("Dropping card failing constraint check: %s", violations)
                continue

        # Extract sources and visual references
        cluster_records = [
            evidence_lookup[eid]
            for eid in candidate_cluster.evidence_ids
            if eid in evidence_lookup
        ]
        sources = sorted(list({
            f"{r.get('source_id', 'source')}#{r.get('locator', 'doc')}"
            for r in cluster_records
        }))
        suggested_visual = next(
            (
                r.get("locator_detail", {}).get("image") or r.get("image")
                for r in cluster_records
                if (r.get("locator_detail", {}).get("image") or r.get("image"))
            ),
            None,
        )

        insight_id = _stable_insight_id(candidate_cluster.candidate_topic, tuple(candidate_cluster.evidence_ids))

        initial_card = Card(
            insight_id=insight_id,
            title=title,
            summary=summary,
            claims=tuple(claims),
            sources=tuple(sources),
            suggested_visual=suggested_visual,
            confidence="medium",  # provisional; derived after verification
            open_questions=(),
            generated_at=generated_timestamp,
            verification_state="none_verified",
        )

        # 4. Verifier stage
        verified_card = verify(
            initial_card,
            evidence_lookup,
            judge_call=llm_judge,
            use_llm=use_llm,
        )

        # 5. Confidence is a function of verification, not just breadth.
        final_card = replace(
            verified_card,
            confidence=_derive_confidence(verified_card),
        )

        cards.append(final_card)

    return cards
