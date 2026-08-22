"""Title/summary writer stage.

Produces a title and summary constrained to the facts present in the card's
claims set. The constraint checker validates every factual statement in the
output against the claims before the card is accepted.
"""

from __future__ import annotations

import json
import logging
import os
import re
from dataclasses import dataclass
from typing import Callable

from insighttiles.pipeline.card import Claim, ClaimValue
from insighttiles.pipeline.prompts import (
    TITLE_SUMMARY_SYSTEM_PROMPT,
    render_title_summary_user_prompt,
)

logger = logging.getLogger(__name__)


class TitleSummaryWriterError(Exception):
    """Raised when the title/summary writer fails to produce a valid output."""

# ---------------------------------------------------------------------------
# Formatting helpers
# ---------------------------------------------------------------------------


def _format_value(v: ClaimValue) -> str:
    """Render a single ClaimValue for prompt formatting."""
    if v.year is not None:
        return f"{{value: {v.value}, unit: {v.unit!r}, year: {v.year}}}"
    return f"{{value: {v.value}, unit: {v.unit!r}}}"


def _format_claims_block(claims: list[Claim]) -> str:
    """Build the text representation of claims for the LLM prompt."""
    parts: list[str] = []
    for c in claims:
        values_str = ", ".join(_format_value(v) for v in c.values) if c.values else ""
        values_line = f"  values: [{values_str}]" if values_str else "  values: []"
        parts.append(
            f"- claim_id: {c.claim_id}\n"
            f"  text: {c.text}\n"
            f"  evidence_ids: {list(c.evidence_ids)}\n"
            f"{values_line}\n"
            f"  verified: {str(c.verified).lower()}"
        )
    return "\n\n".join(parts)


# ---------------------------------------------------------------------------
# Default LLM agent
# ---------------------------------------------------------------------------


def openai_llm_call(
    system_prompt: str,
    user_prompt: str,
    *,
    model: str | None = None,
    timeout: float = 30.0,
) -> str:
    """Execute a chat completion request against OpenAI API using httpx."""
    import httpx

    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        raise TitleSummaryWriterError("OPENAI_API_KEY is not set in environment")

    selected_model = model or os.getenv("INSIGHTTILES_WRITER_MODEL", "gpt-4o-mini")
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }
    payload = {
        "model": selected_model,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        "response_format": {"type": "json_object"},
        "temperature": 0.2,
    }

    try:
        response = httpx.post(
            "https://api.openai.com/v1/chat/completions",
            headers=headers,
            json=payload,
            timeout=timeout,
        )
        response.raise_for_status()
        data = response.json()
        return data["choices"][0]["message"]["content"]
    except Exception as exc:
        raise TitleSummaryWriterError(f"OpenAI API call failed: {exc}") from exc


# ---------------------------------------------------------------------------
# Main writer function
# ---------------------------------------------------------------------------


def write(
    claims: list[Claim],
    candidate_topic: str = "",
    *,
    llm_call: Callable[[str, str], str] | None = None,
    use_llm: bool = True,
    feedback: str = "",
) -> tuple[str, str]:
    """Produce a (title, summary) pair constrained to the claim set.

    Args:
        claims: The Claims the card will carry. Must be non-empty.
        candidate_topic: Cluster candidate topic hint.
        llm_call: Optional callable `(system_prompt, user_prompt) -> json_string`.
        use_llm: If True and OPENAI_API_KEY is set (and no llm_call passed),
            uses the default OpenAI agent. If False, falls back to the stub.
        feedback: Grounding violations from a previous attempt, fed back into
            the prompt so the retry can correct itself instead of repeating
            the same ungrounded output. Ignored on the stub path.

    Returns:
        A (title, summary) tuple.

    Raises:
        ValueError: If `claims` is empty.
        TitleSummaryWriterError: If the LLM response is not valid JSON
            or missing required string fields.
    """
    if not claims:
        raise ValueError("write() requires at least one claim")

    caller = llm_call
    if caller is None and use_llm and os.getenv("OPENAI_API_KEY"):
        caller = openai_llm_call

    if caller is None:
        # Degraded path: no synthesis happens here. The "title" is just the
        # first claim and the "summary" is the remaining claims concatenated,
        # which is why stub-generated cards read as chart captions followed by
        # a wall of restated claims. Only acceptable for tests and offline
        # smoke runs — never for cards a reviewer will see.
        logger.warning(
            "title/summary writer running in STUB mode (no LLM caller and no "
            "OPENAI_API_KEY): output is concatenated claim text, not a synthesized "
            "insight. Card will read as a summary, not an insight."
        )
        title = claims[0].text
        summary = " ".join(c.text for c in claims[1:]) if len(claims) > 1 else ""
        return (title, summary)

    claims_block = _format_claims_block(claims)
    user_prompt = render_title_summary_user_prompt(claims_block, candidate_topic)
    if feedback:
        user_prompt = f"{user_prompt}\n{feedback}"
    raw_response = caller(TITLE_SUMMARY_SYSTEM_PROMPT, user_prompt)

    try:
        parsed = json.loads(raw_response)
    except json.JSONDecodeError as exc:
        raise TitleSummaryWriterError(
            f"LLM returned non-JSON response: {raw_response!r}"
        ) from exc

    if not isinstance(parsed, dict):
        raise TitleSummaryWriterError(
            f"LLM response must be a JSON object: {raw_response!r}"
        )

    title = parsed.get("title")
    summary = parsed.get("summary")
    if not isinstance(title, str) or not isinstance(summary, str):
        raise TitleSummaryWriterError(
            f"LLM response missing string 'title' or 'summary': {parsed!r}"
        )

    return (title.strip(), summary.strip())


# ---------------------------------------------------------------------------
# Constraint checker (Task 4.2)
# ---------------------------------------------------------------------------

_NUMBER_RE = re.compile(r"\b\d+(?:[.,]\d+)*\b")
_YEAR_RE = re.compile(r"\b(?:19|20)\d{2}\b")
_QUOTED_RE = re.compile(r"'[^']{2,}'|\"[^\"]{2,}\"")
_SENTENCE_END_RE = re.compile(r"[.!?](?:\s+|$)")


@dataclass
class ConstraintViolation:
    """Grounding violation identified by the constraint checker."""

    field: str
    sentence: str
    reason: str


def _extract_load_bearing_tokens(text: str) -> set[str]:
    """Extract numbers, years, and quoted terms as load-bearing tokens."""
    raw_numbers = _NUMBER_RE.findall(text)
    raw_years = _YEAR_RE.findall(text)
    raw_quoted = _QUOTED_RE.findall(text)

    numbers: set[str] = set()
    for n in raw_numbers + raw_years:
        cleaned = n.rstrip("%").replace(",", "").lower()
        if cleaned:
            numbers.add(cleaned)

    quoted = {q.lower() for q in raw_quoted}
    return numbers | quoted


def _split_sentences(text: str) -> list[str]:
    """Split text into individual sentences."""
    if not text.strip():
        return []
    parts = _SENTENCE_END_RE.split(text.strip())
    return [p.strip() for p in parts if p.strip()]


def _claim_corpus(claims: list[Claim]) -> str:
    """Build unified lowercased corpus of claim texts."""
    return " ".join(c.text for c in claims).lower()


def _violation_for_sentence(
    sentence: str,
    field: str,
    corpus: str,
) -> ConstraintViolation | None:
    """Check if all load-bearing tokens in a sentence exist in the claims corpus."""
    tokens = _extract_load_bearing_tokens(sentence)
    if not tokens:
        return None
    missing = [t for t in tokens if t not in corpus]
    if not missing:
        return None
    return ConstraintViolation(
        field=field,
        sentence=sentence,
        reason=f"tokens not found in claims: {sorted(missing)}",
    )


def check_title_summary_grounding(
    title: str,
    summary: str,
    claims: list[Claim],
) -> list[ConstraintViolation]:
    """Validate that facts in title and summary are supported by the claims.

    Returns:
        List of ConstraintViolation instances (empty if all rules pass).
    """
    violations: list[ConstraintViolation] = []

    if not title.strip():
        violations.append(
            ConstraintViolation(
                field="title",
                sentence="",
                reason="title is empty",
            )
        )

    if len(claims) >= 2 and not summary.strip():
        violations.append(
            ConstraintViolation(
                field="summary",
                sentence="",
                reason="summary is empty but card has multiple claims",
            )
        )

    corpus = _claim_corpus(claims)

    for sentence in _split_sentences(title):
        v = _violation_for_sentence(sentence, "title", corpus)
        if v is not None:
            violations.append(v)

    for sentence in _split_sentences(summary):
        v = _violation_for_sentence(sentence, "summary", corpus)
        if v is not None:
            violations.append(v)

    return violations
