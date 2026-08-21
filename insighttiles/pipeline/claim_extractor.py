"""Claim extractor stage.

Contract (from design.md §"Pipeline as four sequential stages"):

    extract(cluster, evidence_lookup) -> List[Claim]

For each evidence record in the cluster, the extractor produces one Claim
with minimal rephrasing. Numbers from the source evidence must be preserved
verbatim (task 3.1 verification).

Every extracted Claim must carry at least one `evidence_id` — orphan claims
fail the card-schema validation (insight-generation spec).

Rephrasing strategy (task 3.1):
    "Minimal rephrasing" without an LLM means a deterministic textual
    transform that preserves numbers. We take the first sentence of the
    source `exact_text` (the most quotable single statement) and strip
    leading boilerplate prefixes ("Note:", "Source:"). Anything past the
    first sentence is dropped — the title/summary writer's job (task 4.1)
    is to compose a short summary across multiple claims, not to
    summarize each one.

    This is deliberately not a paraphrase: every number in the first
    sentence appears verbatim in the claim text, because the verifier
    (task 5.1) uses number-presence string-matching as its deterministic
    pre-filter before falling back to the ADK LLM-as-judge.
"""

from __future__ import annotations

import hashlib
import re

from insighttiles.pipeline.card import Claim, ClaimValue, Cluster

# Prefixes commonly prepended to CDC/MedPAC/KFF record text that should
# not appear in the claim. Stripped case-insensitively, anchored to start.
_BOILERPLATE_PREFIXES = re.compile(
    r"^\s*(?:note|source|see|figure|chart|table)\s*:\s*",
    re.IGNORECASE,
)

# Sentence boundary: ".", "!", or "?" followed by whitespace or end-of-
# string. We don't try to handle abbreviations (e.g. "U.S.") — for the
# kinds of record text we're working with (CDC stat bullets, MedPAC chart
# bullets, KFF prose), abbreviations rarely end a bullet, and an over-
# aggressive split is worse than a slightly long first sentence.
_SENTENCE_END = re.compile(r"[.!?](?:\s|$)")


def _first_sentence(text: str) -> str:
    """Return the first sentence of `text` with leading boilerplate stripped.

    Falls back to the whole text if no sentence boundary is found.
    """
    stripped = _BOILERPLATE_PREFIXES.sub("", text.strip())
    match = _SENTENCE_END.search(stripped)
    if match is None:
        return stripped
    first = stripped[: match.end()].rstrip()
    return first


def _stable_claim_id(evidence_id: str) -> str:
    """Deterministic short claim ID derived from the evidence_id.

    Stable across runs so re-clustering produces stable claim IDs (useful
    for diffing cards across runs).
    """
    return "clm_" + hashlib.sha1(evidence_id.encode("utf-8")).hexdigest()[:12]


def _values_from_record(record: dict) -> list[ClaimValue]:
    """Convert a record's parsed `values` array into ClaimValue instances.

    Records carry `{value, unit, year?}` dicts (see adapters/cdc_adapter.py
    ::parse_values). Silently drops malformed entries rather than crashing
    the pipeline on one bad record — a claim with missing values is still
    usable, and one record's parser hiccup shouldn't sink a whole cluster.
    """
    out: list[ClaimValue] = []
    for raw in record.get("values", []) or []:
        try:
            out.append(
                ClaimValue(
                    value=float(raw["value"]),
                    unit=str(raw["unit"]),
                    year=raw.get("year"),
                )
            )
        except (KeyError, TypeError, ValueError):
            continue
    return out


def extract(cluster: Cluster, evidence_lookup: dict[str, dict]) -> list[Claim]:
    """Produce one Claim per evidence_id in the cluster.

    Args:
        cluster: A Cluster from the clusterer stage.
        evidence_lookup: Maps `evidence_id` -> full evidence record, so
            the extractor can pull `exact_text` and `values` to populate
            the Claim without re-walking the store.

    Returns:
        A list of Claims, one per evidence_id in the cluster, each carrying
        at least one evidence_id (invariant from the insight-generation
        spec) and the parsed numeric values from the source record (so the
        verifier's pre-filter in task 5.1 can short-circuit on number-
        presence).

    Invariants enforced:
        - Every Claim has len(evidence_ids) >= 1 (no orphan claims).
        - Every Claim's `values` are a subset of the source record's
          parsed numeric values (no fabricated numbers).
    """
    claims: list[Claim] = []
    for evidence_id in cluster.evidence_ids:
        record = evidence_lookup.get(evidence_id, {})
        exact_text = str(record.get("exact_text", "") or "")
        claims.append(
            Claim(
                claim_id=_stable_claim_id(evidence_id),
                text=_first_sentence(exact_text),
                evidence_ids=[evidence_id],
                values=_values_from_record(record),
                verified=False,  # set by verifier in task 5.x
            )
        )
    return claims
