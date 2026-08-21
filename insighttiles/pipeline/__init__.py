"""Insight generation pipeline.

Four sequential stages transform verbatim evidence records into immutable
candidate insight cards:

    [clusterer] -> [claim extractor] -> [title/summary writer] -> [verifier]

The verifier is the terminus: once it writes a card, the card is immutable.
See openspec/changes/insight-generation/{proposal,design}.md for the contract.
"""

from insighttiles.pipeline import (
    card,
    claim_extractor,
    clusterer,
    title_summary_writer,
    verifier,
)

__all__ = [
    "card",
    "claim_extractor",
    "clusterer",
    "title_summary_writer",
    "verifier",
]
