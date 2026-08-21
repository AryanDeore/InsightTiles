"""Shared dataclasses for the insight generation pipeline.

`Cluster`, `Claim`, and `Card` model the artefacts that flow between the four
pipeline stages. They are immutable (frozen dataclasses) and JSON-serializable
so cards can be stored and transferred without risk of post-generation tampering.
"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from typing import Any, Literal, Sequence

# Type aliases used by every stage. Kept as plain strings (Literal) so they
# serialize to JSON naturally and survive a round-trip.
Confidence = Literal["high", "medium", "low"]
VerificationState = Literal["all_verified", "mixed", "none_verified"]


@dataclass(frozen=True)
class ClaimValue:
    """One parsed quantitative figure carried by a claim.

    Mirrors the `values` array already produced by the adapters.
    """

    value: float
    unit: str
    year: int | None = None


@dataclass(frozen=True)
class Cluster:
    """A grouping of evidence records that share a candidate topic.

    Output of the clusterer stage and input to the claim extractor.
    `evidence_ids` is non-empty by contract.
    """

    candidate_topic: str
    evidence_ids: tuple[str, ...] = field(default_factory=tuple)

    def __post_init__(self) -> None:
        if not isinstance(self.evidence_ids, tuple):
            object.__setattr__(self, "evidence_ids", tuple(self.evidence_ids))


@dataclass(frozen=True)
class Claim:
    """A single factual statement on a card, tied to supporting evidence.

    `evidence_ids` is non-empty by contract.
    `verified` is set by the verifier stage.
    """

    claim_id: str
    text: str
    evidence_ids: tuple[str, ...] = field(default_factory=tuple)
    values: tuple[ClaimValue, ...] = field(default_factory=tuple)
    verified: bool = False

    def __post_init__(self) -> None:
        if not isinstance(self.evidence_ids, tuple):
            object.__setattr__(self, "evidence_ids", tuple(self.evidence_ids))
        if not isinstance(self.values, tuple):
            object.__setattr__(self, "values", tuple(self.values))


@dataclass(frozen=True)
class Card:
    """An immutable candidate insight card produced by the pipeline.

    Field names follow the proposal and spec contract. Once constructed
    and returned by the verifier stage, all fields and internal collections
    are frozen against downstream mutation.
    """

    insight_id: str
    title: str
    summary: str
    claims: tuple[Claim, ...] = field(default_factory=tuple)
    sources: tuple[str, ...] = field(default_factory=tuple)
    suggested_visual: str | None = None
    confidence: Confidence = "medium"
    open_questions: tuple[str, ...] = field(default_factory=tuple)
    generated_at: str = ""
    verification_state: VerificationState = "none_verified"

    def __post_init__(self) -> None:
        if not isinstance(self.claims, tuple):
            object.__setattr__(self, "claims", tuple(self.claims))
        if not isinstance(self.sources, tuple):
            object.__setattr__(self, "sources", tuple(self.sources))
        if not isinstance(self.open_questions, tuple):
            object.__setattr__(self, "open_questions", tuple(self.open_questions))


# ---------------------------------------------------------------------------
# JSON round-trip helpers
# ---------------------------------------------------------------------------


def to_dict(obj: Any) -> dict[str, Any]:
    """Recursively convert a Card/Cluster/Claim to a dict."""
    return asdict(obj)


def card_from_dict(data: dict[str, Any]) -> Card:
    """Re-hydrate an immutable Card from a parsed JSON dict."""
    claims_raw = data.get("claims", [])
    claims = tuple(_claim_from_dict(c) for c in claims_raw)
    return Card(
        insight_id=data["insight_id"],
        title=data["title"],
        summary=data["summary"],
        claims=claims,
        sources=tuple(data.get("sources", [])),
        suggested_visual=data.get("suggested_visual"),
        confidence=data.get("confidence", "medium"),
        open_questions=tuple(data.get("open_questions", [])),
        generated_at=data.get("generated_at", ""),
        verification_state=data.get("verification_state", "none_verified"),
    )


def _claim_from_dict(data: dict[str, Any]) -> Claim:
    values_raw = data.get("values", [])
    values = tuple(
        ClaimValue(
            value=float(v["value"]),
            unit=str(v["unit"]),
            year=v.get("year"),
        )
        for v in values_raw
    )
    return Claim(
        claim_id=data["claim_id"],
        text=data["text"],
        evidence_ids=tuple(data.get("evidence_ids", [])),
        values=values,
        verified=bool(data.get("verified", False)),
    )


def card_to_json(card: Card) -> str:
    """Serialize an immutable Card to a JSON string."""
    return json.dumps(to_dict(card), ensure_ascii=False)


def card_from_json(text: str) -> Card:
    """Deserialize an immutable Card from a JSON string."""
    return card_from_dict(json.loads(text))
