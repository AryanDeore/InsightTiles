"""Card service managing card loading, evidence lookup, and sorting."""

from __future__ import annotations

import json
import logging
import os
from pathlib import Path
from typing import Any, Dict, List, Optional, Union

from dotenv import load_dotenv

from insighttiles.api.models import CardResponse, ClaimModel, ClaimValueModel, EvidenceModel
from insighttiles.api.reviews import ReviewStore
from insighttiles.pipeline.card import Card, card_from_dict, to_dict
from insighttiles.pipeline.orchestrator import run_pipeline
from insighttiles.pipeline.sorting import sort_cards

logger = logging.getLogger(__name__)

# The pipeline reads OPENAI_API_KEY straight from the environment, so the
# .env file has to be loaded before any stage runs. Without this the writer
# and the verifier judge both silently degrade to their offline fallbacks.
load_dotenv()


class CardService:
    """Manages insight cards and evidence records for the API."""

    def __init__(
        self,
        cards_file: Union[str, Path] = "Data/cards.json",
        evidence_dir: Union[str, Path] = "evidence",
        review_store: Optional[ReviewStore] = None,
    ) -> None:
        self.cards_file = Path(cards_file)
        self.evidence_dir = Path(evidence_dir)
        self.review_store = review_store or ReviewStore()
        self.evidence_lookup: Dict[str, dict[str, Any]] = {}
        self._cards: List[Card] = []

        self._load_evidence()
        self._load_or_generate_cards()

    def _load_evidence(self) -> None:
        """Load evidence records from JSONL files into lookup dictionary."""
        self.evidence_lookup.clear()
        if not self.evidence_dir.exists():
            return

        for path in self.evidence_dir.glob("*.jsonl"):
            try:
                with open(path, "r", encoding="utf-8") as f:
                    for line in f:
                        line = line.strip()
                        if line:
                            rec = json.loads(line)
                            eid = str(rec.get("evidence_id"))
                            if eid:
                                self.evidence_lookup[eid] = rec
            except Exception as e:
                logger.error(f"Failed to read evidence file {path}: {e}")

    def _load_or_generate_cards(self) -> None:
        """Load cards from JSON or generate initial card pool from evidence."""
        if self.cards_file.exists():
            try:
                with open(self.cards_file, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    self._cards = [card_from_dict(c) for c in data]
                    return
            except Exception as e:
                logger.warning(f"Could not load cards from {self.cards_file}: {e}")

        # If evidence exists, run pipeline to generate candidate cards.
        # use_llm must stay True: with it off, the title/summary writer falls
        # back to its stub, which sets title = first claim and summary =
        # remaining claims concatenated. That produces chart-caption titles and
        # summaries that merely restate the claims, with no synthesis anywhere
        # in the card.
        if self.evidence_lookup:
            records = list(self.evidence_lookup.values())
            has_llm = bool(os.getenv("OPENAI_API_KEY"))
            if not has_llm:
                logger.error(
                    "OPENAI_API_KEY is not set: generating DEGRADED stub cards and "
                    "NOT persisting them to %s. Set the key and restart to produce "
                    "real cards.",
                    self.cards_file,
                )
            try:
                self._cards = run_pipeline(
                    records, min_cards=6, max_cards=12, use_llm=has_llm
                )
                # Never let stub output become the durable artifact — that is
                # how a cards.json of concatenated claim text survives across
                # restarts and looks like real pipeline output.
                if has_llm:
                    self._save_cards()
            except Exception as e:
                logger.error(f"Pipeline card generation failed: {e}")
                self._cards = []

    def _save_cards(self) -> None:
        """Persist generated cards to JSON."""
        self.cards_file.parent.mkdir(parents=True, exist_ok=True)
        data = [to_dict(c) for c in self._cards]
        with open(self.cards_file, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)

    def set_cards(self, cards: List[Card]) -> None:
        """Explicitly set cards in memory and save to disk (useful for tests/seed)."""
        self._cards = list(cards)
        self._save_cards()

    def get_evidence(self, evidence_id: str) -> Optional[EvidenceModel]:
        """Fetch a single evidence record by ID."""
        rec = self.evidence_lookup.get(evidence_id)
        if not rec:
            return None
        return EvidenceModel(
            evidence_id=str(rec.get("evidence_id", evidence_id)),
            source_id=str(rec.get("source_id", "unknown")),
            url=rec.get("source_url") or rec.get("url"),
            locator=rec.get("locator"),
            exact_text=rec.get("exact_text", ""),
            topics=rec.get("topics", []),
        )

    def _card_to_response(self, card: Card) -> CardResponse:
        """Convert an internal Card dataclass into an API CardResponse with provenance."""
        claims_models: list[ClaimModel] = []
        for c in card.claims:
            source_url = None
            source_locator = None
            citation_text = None
            source_id = None
            if c.evidence_ids:
                first_eid = c.evidence_ids[0]
                ev = self.evidence_lookup.get(first_eid)
                if ev:
                    source_url = ev.get("source_url") or ev.get("url")
                    source_locator = ev.get("locator")
                    citation_text = ev.get("exact_text")
                    source_id = ev.get("source_id")

            verification_method = (
                "Verified against cited evidence source"
                if c.verified
                else "Unverified or inconclusive against cited evidence"
            )

            claims_models.append(
                ClaimModel(
                    claim_id=c.claim_id,
                    text=c.text,
                    citation_text=citation_text,
                    source_url=(
                        source_url
                        or next(
                            (
                                src
                                for src in card.sources
                                if isinstance(src, str)
                                and (src.startswith("http://") or src.startswith("https://"))
                            ),
                            None,
                        )
                    ),
                    source_locator=source_locator,
                    source_id=source_id,
                    verified=c.verified,
                    verification_method=verification_method,
                    evidence_ids=list(c.evidence_ids),
                    values=[
                        ClaimValueModel(value=v.value, unit=v.unit, year=v.year)
                        for v in c.values
                    ],
                )
            )

        review = self.review_store.get(card.insight_id)

        return CardResponse(
            id=card.insight_id,
            title=card.title,
            summary=card.summary,
            claims=claims_models,
            sources=list(card.sources),
            suggested_visual=card.suggested_visual,
            confidence=card.confidence,
            open_questions=list(card.open_questions),
            generated_at=card.generated_at,
            verification_state=card.verification_state,
            review=review,
        )

    def list_cards(
        self,
        verification_state: Optional[str] = None,
        review_status: Optional[str] = None,
    ) -> List[CardResponse]:
        """List all cards, sorted by verification tier and confidence, with optional filtering."""
        sorted_cards = sort_cards(self._cards)
        responses = [self._card_to_response(c) for c in sorted_cards]

        if verification_state:
            responses = [r for r in responses if r.verification_state == verification_state]

        if review_status:
            if review_status == "pending":
                responses = [r for r in responses if r.review is None or r.review.status == "pending"]
            else:
                responses = [r for r in responses if r.review and r.review.status == review_status]

        return responses

    def get_card(self, card_id: str) -> Optional[CardResponse]:
        """Get a single card by its ID."""
        for card in self._cards:
            if card.insight_id == card_id:
                return self._card_to_response(card)
        return None
