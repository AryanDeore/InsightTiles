"""Title/summary writer stage.

Contract (from design.md §"Title and summary are constrained to the claim set"):

    write(claims) -> (title, summary)

The title and summary may only state facts that appear in at least one
Claim. The constraint checker (task 4.2) enforces this before the card is
shipped; cards that fail are dropped, not published.

Real title/summary logic lands in task 4.1. The stub returns the first
claim's text as the title and concatenates the rest as the summary, which
is trivially claim-grounded and useful for verifying the rest of the
pipeline skeleton.
"""

from __future__ import annotations

from insighttiles.pipeline.card import Claim


def write(claims: list[Claim]) -> tuple[str, str]:
    """Produce a (title, summary) pair constrained to the claim set.

    Args:
        claims: The Claims the card will carry.

    Returns:
        A (title, summary) tuple. The stub keeps both derivations
        mechanical and trivially grounded in the claim set; the real
        writer (task 4.1) composes concise prose from the same facts.
    """
    if not claims:
        return ("", "")
    title = claims[0].text
    summary = " ".join(c.text for c in claims[1:]) if len(claims) > 1 else ""
    return (title, summary)
