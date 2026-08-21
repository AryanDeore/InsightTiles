"""Verifier stage.

Implements the three-outcome verification engine for candidate insight cards:
    - verified: claim text and numbers appear in / follow from cited evidence.
    - unverified: claim text not found or numbers mismatch in cited evidence.
    - unverifiable: cross-source synthesis or trend statements that cannot be
      substantiated from isolated evidence records alone.

Includes a deterministic number pre-filter that short-circuits when exact
numbers and source text match without invoking the LLM judge.
"""

from __future__ import annotations

import json
import logging
import os
import re
from dataclasses import dataclass
from typing import Any, Callable, Literal

from insighttiles.pipeline.card import Card, Claim, VerificationState
from insighttiles.pipeline.prompts import (
    VERIFIER_JUDGE_SYSTEM_PROMPT,
    render_verifier_judge_user_prompt,
)

logger = logging.getLogger(__name__)

Verdict = Literal["verified", "unverified", "unverifiable"]


@dataclass
class JudgeResult:
    """Outcome produced by the verifier judge for a single claim."""

    verdict: Verdict
    reasoning: str
    open_question: str | None = None


# ---------------------------------------------------------------------------
# Deterministic Pre-filter
# ---------------------------------------------------------------------------

_NUMBER_RE = re.compile(r"\b\d+(?:[.,]\d+)*\b")


def _extract_numbers(text: str) -> set[str]:
    """Extract normalized numeric substrings from text."""
    raw = _NUMBER_RE.findall(text)
    return {n.replace(",", "").rstrip("%").lower() for n in raw if n}


def _deterministic_prefilter(
    claim: Claim,
    evidence_records: list[dict[str, Any]],
) -> JudgeResult | None:
    """Fast deterministic check before calling the LLM judge.

    Returns JudgeResult if conclusive, or None if LLM judgment is needed.
    """
    if not evidence_records:
        return JudgeResult(
            verdict="unverified",
            reasoning="No evidence records were cited for this claim.",
            open_question=f"What evidence supports the claim: '{claim.text}'?",
        )

    # Concatenate all exact_text from cited evidence
    concat_evidence = " ".join(
        str(r.get("exact_text", "") or "") for r in evidence_records
    ).strip()

    if not concat_evidence:
        return JudgeResult(
            verdict="unverified",
            reasoning="Cited evidence records contain empty text.",
            open_question=f"Where is the source text for: '{claim.text}'?",
        )

    claim_numbers = _extract_numbers(claim.text)
    evidence_numbers = _extract_numbers(concat_evidence)

    # If claim text mentions numbers completely absent from cited evidence,
    # it is unverified.
    if claim_numbers and not claim_numbers.issubset(evidence_numbers):
        missing_nums = claim_numbers - evidence_numbers
        return JudgeResult(
            verdict="unverified",
            reasoning=f"Claim numbers {sorted(missing_nums)} do not appear in cited evidence.",
            open_question=f"Confirm whether the figures {sorted(missing_nums)} appear in another source.",
        )

    # If claim text is an exact substring or near-verbatim match in evidence:
    norm_claim = re.sub(r"\s+", " ", claim.text.strip().lower()).rstrip(".!?")
    norm_evidence = re.sub(r"\s+", " ", concat_evidence.lower())

    if norm_claim and norm_claim in norm_evidence:
        return JudgeResult(
            verdict="verified",
            reasoning="Deterministic pre-filter: claim text appears verbatim in cited evidence.",
            open_question=None,
        )

    # Inconclusive - let the LLM judge decide (e.g. rephrased, trend, or synthesis)
    return None


# ---------------------------------------------------------------------------
# Direct LLM Judge caller
# ---------------------------------------------------------------------------


def openai_judge_call(
    claim_dict: dict[str, Any],
    evidence_records: list[dict[str, Any]],
    *,
    model: str | None = None,
    timeout: float = 30.0,
) -> JudgeResult:
    """Execute verifier judgment via OpenAI chat completion."""
    import httpx

    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        return JudgeResult(
            verdict="unverified",
            reasoning="OPENAI_API_KEY not set for verifier judge.",
            open_question=f"Verify claim: {claim_dict.get('text', '')}",
        )

    selected_model = model or os.getenv("INSIGHTTILES_VERIFIER_MODEL", "gpt-4o-mini")
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }

    user_prompt = render_verifier_judge_user_prompt(claim_dict, evidence_records)
    payload = {
        "model": selected_model,
        "messages": [
            {"role": "system", "content": VERIFIER_JUDGE_SYSTEM_PROMPT},
            {"role": "user", "content": user_prompt},
        ],
        "response_format": {"type": "json_object"},
        "temperature": 0.0,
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
        content = json.loads(data["choices"][0]["message"]["content"])

        raw_verdict = content.get("verdict", "unverified")
        verdict: Verdict = (
            raw_verdict if raw_verdict in ("verified", "unverified", "unverifiable") else "unverified"
        )
        reasoning = content.get("reasoning", "")
        open_q = content.get("open_question")

        return JudgeResult(
            verdict=verdict,
            reasoning=reasoning,
            open_question=open_q if verdict != "verified" else None,
        )
    except Exception as exc:
        logger.warning("Verifier judge call failed: %s", exc)
        return JudgeResult(
            verdict="unverified",
            reasoning=f"Verifier judge call failed: {exc}",
            open_question=f"Check supporting evidence for claim: {claim_dict.get('text', '')}",
        )


# ---------------------------------------------------------------------------
# Verification Logic
# ---------------------------------------------------------------------------


def verify_claim(
    claim: Claim,
    evidence_records: list[dict[str, Any]],
    *,
    judge_call: Callable[[dict[str, Any], list[dict[str, Any]]], JudgeResult] | None = None,
    use_llm: bool = True,
) -> JudgeResult:
    """Verify a single claim against its cited evidence records."""
    prefilter_result = _deterministic_prefilter(claim, evidence_records)
    if prefilter_result is not None:
        return prefilter_result

    claim_dict = {
        "claim_id": claim.claim_id,
        "text": claim.text,
        "values": [
            {"value": v.value, "unit": v.unit, "year": v.year}
            for v in claim.values
        ],
        "evidence_ids": claim.evidence_ids,
    }

    if judge_call is not None:
        return judge_call(claim_dict, evidence_records)

    if use_llm and os.getenv("OPENAI_API_KEY"):
        return openai_judge_call(claim_dict, evidence_records)

    return JudgeResult(
        verdict="unverified",
        reasoning="No LLM judge configured and pre-filter was inconclusive.",
        open_question=f"Verify grounding for: {claim.text}",
    )


def derive_verification_state(claims: list[Claim]) -> VerificationState:
    """Compute the cached verification_state for a card based on its claims.

    - all_verified: every claim is verified (len > 0)
    - mixed: at least one verified and at least one unverified
    - none_verified: no claims verified (or empty claims)
    """
    if not claims:
        return "none_verified"

    verified_count = sum(1 for c in claims if c.verified)
    if verified_count == len(claims):
        return "all_verified"
    elif verified_count == 0:
        return "none_verified"
    return "mixed"


def verify(
    card: Card,
    evidence_lookup: dict[str, dict[str, Any]],
    *,
    judge_call: Callable[[dict[str, Any], list[dict[str, Any]]], JudgeResult] | None = None,
    use_llm: bool = True,
) -> Card:
    """Annotate every Claim on the card with its verification verdict.

    Args:
        card: A Card with populated claims.
        evidence_lookup: Maps evidence_id -> full evidence record dict.
        judge_call: Optional custom judge callable.
        use_llm: Whether to invoke the LLM judge when pre-filter is inconclusive.

    Returns:
        The updated Card with verified booleans, derived verification_state,
        and populated open_questions.
    """
    questions: list[str] = list(card.open_questions)

    for claim in card.claims:
        cited_records = [
            evidence_lookup[eid]
            for eid in claim.evidence_ids
            if eid in evidence_lookup
        ]

        result = verify_claim(
            claim,
            cited_records,
            judge_call=judge_call,
            use_llm=use_llm,
        )

        claim.verified = (result.verdict == "verified")

        if result.open_question and result.open_question not in questions:
            questions.append(result.open_question)

    card.open_questions = questions
    card.verification_state = derive_verification_state(card.claims)
    return card
