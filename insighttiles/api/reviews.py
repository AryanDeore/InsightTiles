"""Review decision persistence store for InsightTiles."""

from __future__ import annotations

import json
import logging
from datetime import datetime, timezone
from pathlib import Path
from threading import Lock
from typing import Dict, Optional, Union

from insighttiles.api.models import ReviewDecision, ReviewStatus

logger = logging.getLogger(__name__)


class ReviewStore:
    """Thread-safe review persistence store backed by a JSON file."""

    def __init__(self, file_path: Union[str, Path] = "data/reviews.json") -> None:
        self.file_path = Path(file_path)
        self._lock = Lock()
        self._reviews: Dict[str, ReviewDecision] = {}
        self._load()

    def _load(self) -> None:
        """Load reviews from disk if the file exists."""
        with self._lock:
            if not self.file_path.exists():
                self._reviews = {}
                return

            try:
                with open(self.file_path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    self._reviews = {
                        k: ReviewDecision(**v) for k, v in data.items()
                    }
            except Exception as e:
                logger.error(f"Failed to load reviews from {self.file_path}: {e}")
                self._reviews = {}

    def _save(self) -> None:
        """Persist reviews to disk atomically."""
        self.file_path.parent.mkdir(parents=True, exist_ok=True)
        temp_path = self.file_path.with_suffix(".tmp")
        data = {k: v.model_dump() for k, v in self._reviews.items()}
        with open(temp_path, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
        temp_path.replace(self.file_path)

    def get(self, card_id: str) -> Optional[ReviewDecision]:
        """Get the review decision for a card."""
        with self._lock:
            return self._reviews.get(card_id)

    def get_all(self) -> Dict[str, ReviewDecision]:
        """Get all review decisions."""
        with self._lock:
            return dict(self._reviews)

    def record_decision(
        self,
        card_id: str,
        status: ReviewStatus,
        notes: Optional[str] = None,
    ) -> ReviewDecision:
        """Record or update a reviewer decision."""
        with self._lock:
            decision = ReviewDecision(
                card_id=card_id,
                status=status,
                notes=notes,
                decided_at=datetime.now(timezone.utc).isoformat(),
            )
            self._reviews[card_id] = decision
            self._save()
            return decision

    def clear(self) -> None:
        """Clear all decisions (used in tests)."""
        with self._lock:
            self._reviews.clear()
            if self.file_path.exists():
                self.file_path.unlink()
