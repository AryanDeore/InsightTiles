#!/usr/bin/env python
"""Regenerate the candidate insight cards in Data/cards.json.

Two modes:

    python scripts/regenerate_cards.py --audit
        Offline. Replays the claim quality gate and near-duplicate dedup over
        the claims already sitting in Data/cards.json and prints what would be
        dropped. No network, no LLM, nothing written.

    python scripts/regenerate_cards.py
        Full run. Re-clusters the evidence, re-extracts claims, calls the
        title/summary writer and the verifier judge, and rewrites the cards
        file. Requires OPENAI_API_KEY (loaded from .env) and network access.

The full run refuses to write without an API key, because the writer's
offline fallback emits concatenated claim text rather than a synthesized
insight, and that output must never become the durable cards file.
"""

from __future__ import annotations

import argparse
import json
import logging
import os
import sys
from pathlib import Path

from dotenv import load_dotenv

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))

from insighttiles.pipeline.card import card_from_dict, to_dict  # noqa: E402
from insighttiles.pipeline.claim_extractor import (  # noqa: E402
    _dedupe,
    claim_quality_issue,
)
from insighttiles.pipeline.orchestrator import run_pipeline  # noqa: E402

DEFAULT_CARDS = REPO_ROOT / "Data" / "cards.json"
DEFAULT_EVIDENCE = REPO_ROOT / "evidence"


def load_evidence(evidence_dir: Path) -> list[dict]:
    """Read every evidence record from the JSONL files in `evidence_dir`."""
    records: list[dict] = []
    for path in sorted(evidence_dir.glob("*.jsonl")):
        with open(path, "r", encoding="utf-8") as handle:
            for line in handle:
                line = line.strip()
                if line:
                    records.append(json.loads(line))
    return records


def audit(cards_path: Path) -> None:
    """Print the effect of the claim quality gate on the existing cards."""
    cards = [card_from_dict(c) for c in json.loads(cards_path.read_text("utf-8"))]

    total_before = total_after = 0
    for card in cards:
        kept = []
        dropped: list[tuple[str, str]] = []
        for claim in card.claims:
            issue = claim_quality_issue(claim.text)
            if issue:
                dropped.append((issue, claim.text))
            else:
                kept.append(claim)

        deduped = _dedupe(kept)
        removed_as_dupes = [c for c in kept if c not in deduped]

        total_before += len(card.claims)
        total_after += len(deduped)

        print(f"\n{card.insight_id}  {len(card.claims)} -> {len(deduped)} claims")
        print(f"  title: {card.title[:100]}")
        for issue, text in dropped:
            print(f"  DROP  [{issue}] {text[:90]}")
        for claim in removed_as_dupes:
            print(f"  DROP  [near-duplicate] {claim.text[:90]}")
        for claim in deduped:
            print(f"  KEEP  {claim.text[:90]}")
        if len(deduped) < 2:
            print("  => card would be dropped (fewer than 2 usable claims)")

    print(f"\nTotal claims: {total_before} -> {total_after}")


def regenerate(cards_path: Path, evidence_dir: Path, max_cards: int) -> None:
    """Run the full pipeline and rewrite the cards file."""
    if not os.getenv("OPENAI_API_KEY"):
        sys.exit(
            "OPENAI_API_KEY is not set. Refusing to regenerate: without it the "
            "writer emits concatenated claim text instead of an insight."
        )

    records = load_evidence(evidence_dir)
    print(f"loaded {len(records)} evidence records from {evidence_dir}")

    cards = run_pipeline(records, min_cards=6, max_cards=max_cards, use_llm=True)
    print(f"generated {len(cards)} cards")

    cards_path.parent.mkdir(parents=True, exist_ok=True)
    cards_path.write_text(
        json.dumps([to_dict(c) for c in cards], indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    print(f"wrote {cards_path}")

    for card in cards:
        print(
            f"  {card.insight_id}  {len(card.claims)} claims  "
            f"{card.verification_state}/{card.confidence}  {card.title[:70]}"
        )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--audit",
        action="store_true",
        help="offline: show what the claim quality gate drops, write nothing",
    )
    parser.add_argument("--cards", type=Path, default=DEFAULT_CARDS)
    parser.add_argument("--evidence", type=Path, default=DEFAULT_EVIDENCE)
    parser.add_argument("--max-cards", type=int, default=12)
    parser.add_argument("-v", "--verbose", action="store_true")
    args = parser.parse_args()

    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(levelname)s %(name)s: %(message)s",
    )
    load_dotenv(REPO_ROOT / ".env")

    if args.audit:
        audit(args.cards)
    else:
        regenerate(args.cards, args.evidence, args.max_cards)


if __name__ == "__main__":
    main()
