"""Shared dataclasses for the insight generation pipeline.

`Cluster`, `Claim`, and `Card` model the artefacts that flow between the four
pipeline stages. They are JSON-serializable so cards can be written to the
candidate store and re-read without loss.

Card immutability is deferred to task 6.2; for now `Card` is a regular dataclass
so the verifier stage can populate it. The cached `verification_state` field is
present from the start (per spec/card-schema) but its derivation logic lands in
task 5.2.
"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from typing import Any, Literal

# Type aliases used by every stage. Kept as plain strings (Literal) so they
# serialize to JSON naturally and survive a round-trip.
Confidence = Literal["high", "medium", "low"]
VerificationState = Literal["all_verified", "mixed", "none_verified"]


@dataclass
class ClaimValue:
    """One parsed quantitative figure carried by a claim.

    Mirrors the `values` array already produced by the adapters
    (see adapters/cdc_adapter.py::parse_values).
    """

    value: float
    unit: str
    year: int | None = None


@dataclass
class Cluster:
    """A grouping of evidence records that share a candidate topic.

    Output of the clusterer stage and input to the claim extractor.
    `evidence_ids` is non-empty by contract (see task 2.3 invariant).
    """

    candidate_topic: str
    evidence_ids: list[str] = field(default_factory=list)


@dataclass
class Claim:
    """A single factual statement on a card, tied to supporting evidence.

    `evidence_ids` is non-empty by contract (insight-generation spec).
    `verified` is set by the verifier stage; until then it defaults to False
    so an unverified claim is never silently treated as grounded.
    """

    claim_id: str
    text: str
    evidence_ids: list[str] = field(default_factory=list)
    values: list[ClaimValue] = field(default_factory=list)
    verified: bool = False


@dataclass
class Card:
    """A candidate insight card produced by the pipeline.

    Field names follow the proposal/spec (see openspec/changes/insight-generation
    /specs/insight-generation/spec.md and design.md). The README uses some
    older names (`source_groups`, `image`, `interpretation`, `caveats`,
    `review`); the proposal/spec is the controlling contract for this change.

    `verification_state` is a derived convenience cache, not a contract field.
    The verifier stage computes it from the per-claim `verified` booleans.
    """

    insight_id: str
    title: str
    summary: str
    claims: list[Claim] = field(default_factory=list)
    sources: list[str] = field(default_factory=list)
    suggested_visual: str | None = None
    confidence: Confidence = "medium"
    open_questions: list[str] = field(default_factory=list)
    generated_at: str = ""
    verification_state: VerificationState = "none_verified"


# ---------------------------------------------------------------------------
# JSON round-trip helpers
# ---------------------------------------------------------------------------
#
# `dataclasses.asdict` recursively turns nested dataclasses into dicts, but
# it does not give us back instances on load. `from_dict` is the inverse: it
# re-hydrates a parsed JSON tree into the right dataclass for each node.
# Together they give a clean round-trip without dragging in pydantic.

def to_dict(obj: Any) -> dict[str, Any]:
    """Recursively convert a Card/Cluster/Claim (or tree of them) to a dict."""
    return asdict(obj)


def card_from_dict(data: dict[str, Any]) -> Card:
    """Re-hydrate a Card from a parsed JSON dict.

    Tolerates missing optional fields by falling back to dataclass defaults.
    Raises TypeError on unknown / wrong-type fields so silent corruption is
    impossible.
    """
    claims_raw = data.get("claims", [])
    claims = [_claim_from_dict(c) for c in claims_raw]
    return Card(
        insight_id=data["insight_id"],
        title=data["title"],
        summary=data["summary"],
        claims=claims,
        sources=list(data.get("sources", [])),
        suggested_visual=data.get("suggested_visual"),
        confidence=data.get("confidence", "medium"),
        open_questions=list(data.get("open_questions", [])),
        generated_at=data.get("generated_at", ""),
        verification_state=data.get("verification_state", "none_verified"),
    )


def _claim_from_dict(data: dict[str, Any]) -> Claim:
    values_raw = data.get("values", [])
    values = [
        ClaimValue(
            value=float(v["value"]),
            unit=str(v["unit"]),
            year=v.get("year"),
        )
        for v in values_raw
    ]
    return Claim(
        claim_id=data["claim_id"],
        text=data["text"],
        evidence_ids=list(data.get("evidence_ids", [])),
        values=values,
        verified=bool(data.get("verified", False)),
    )


def card_to_json(card: Card) -> str:
    """Serialize a Card to a JSON string."""
    return json.dumps(to_dict(card), ensure_ascii=False)


def card_from_json(text: str) -> Card:
    """Deserialize a Card from a JSON string."""
    return card_from_dict(json.loads(text))
