"""Insight generation pipeline.

Four sequential stages transform verbatim evidence records into immutable
candidate insight cards:

    [clusterer] -> [claim extractor] -> [title_summary_writer] -> [verifier]

The verifier is the terminus: once it writes a card, the card is immutable.
See openspec/changes/insight-generation/{proposal,design}.md for the contract.
"""

from insighttiles.pipeline import (
    card,
    claim_extractor,
    clusterer,
    orchestrator,
    prompts,
    sorting,
    title_summary_writer,
    verifier,
)
from insighttiles.pipeline.orchestrator import run_pipeline
from insighttiles.pipeline.sorting import sort_cards

__all__ = [
    "card",
    "claim_extractor",
    "clusterer",
    "orchestrator",
    "prompts",
    "run_pipeline",
    "sort_cards",
    "sorting",
    "title_summary_writer",
    "verifier",
]
