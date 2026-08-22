"""Claim extractor stage.

Contract (from design.md §"Pipeline as four sequential stages"):

    extract(cluster, evidence_lookup) -> List[Claim]

For each evidence record in the cluster, the extractor produces at most one
Claim with minimal rephrasing. Numbers from the source evidence must be
preserved verbatim (task 3.1 verification).

Not every record yields a claim. Records whose first sentence is a figure
label, a section heading, a table cell, or a truncated list fragment are
dropped by the quality gate below, and near-duplicate claims (the same
figure restated across years, which the clusterer groups together by
design) collapse to the richest single claim. Both filters run before the
writer stage so a card never shows a reviewer a claim they cannot act on.

Every extracted Claim must carry at least one `evidence_id` — orphan claims
fail the card-schema validation (insight-generation spec).

Rephrasing strategy (task 3.1):
    "Minimal rephrasing" without an LLM means a deterministic textual
    transform that preserves numbers. We take the first sentence of the
    source `exact_text` (the most quotable single statement) and strip
    leading boilerplate prefixes ("Note:", "Source:"). Anything past the
    first sentence is dropped — the title/summary writer's job (task 4.1)
    is to compose a short summary across multiple claims, not to
    summarize each one.

    This is deliberately not a paraphrase: every number in the first
    sentence appears verbatim in the claim text, because the verifier
    (task 5.1) uses number-presence string-matching as its deterministic
    pre-filter before falling back to the ADK LLM-as-judge.
"""

from __future__ import annotations

import hashlib
import logging
import re

from insighttiles.pipeline.card import Claim, ClaimValue, Cluster

logger = logging.getLogger(__name__)

# Prefixes commonly prepended to CDC/MedPAC/KFF record text that should
# not appear in the claim. Stripped case-insensitively, anchored to start.
_BOILERPLATE_PREFIXES = re.compile(
    r"^\s*(?:note|source|see|figure|chart|table)\s*:\s*",
    re.IGNORECASE,
)

# Sentence boundary: ".", "!", or "?" followed by whitespace or end-of-
# string. We don't try to handle abbreviations (e.g. "U.S.") — for the
# kinds of record text we're working with (CDC stat bullets, MedPAC chart
# bullets, KFF prose), abbreviations rarely end a bullet, and an over-
# aggressive split is worse than a slightly long first sentence.
_SENTENCE_END = re.compile(r"[.!?](?:\s|$)")

# --------------------------------------------------------------------------
# Claim quality gate
# --------------------------------------------------------------------------
#
# The extractor takes the first sentence of a record's `exact_text`. For
# prose records that yields a usable claim; for PDF table cells, chart
# captions and section headings it yields junk ("Diabetes", "Figure 6.17:
# Average Annual Premium Contributions...", "prevention (e.g., obesity,
# cancer); and"). A reviewer cannot act on any of those, so they are
# dropped here rather than shipped onto a card.

# Minimum token count for a claim to say anything a reviewer can check.
# Numbers count as tokens: "Obesity rate is 37.8 percent." is short but
# checkable, while "Diabetes" and "C-SNPs." are not.
MIN_CLAIM_TOKENS = 5

# Figure/chart/table labels, including numbered variants that the
# boilerplate-prefix regex above deliberately does not match because the
# number sits between the keyword and the colon ("Figure 6.17: ...").
_FIGURE_LABEL = re.compile(
    r"^\s*(?:figure|chart|table|exhibit|appendix|panel)\b[\s\d.–—-]*[:.)]",
    re.IGNORECASE,
)

# A trailing conjunction, preposition or list punctuation means the source
# text was cut mid-thought — a list continuation, not a statement.
_DANGLING_TAIL = re.compile(
    r"(?:\b(?:and|or|but|with|for|of|to|in|by|from|as|the|a|an)|[;,:])\s*$",
    re.IGNORECASE,
)

# Sentences describing the source document itself ("This chart collection
# explores NHE data...") are well-formed prose but carry no finding, so they
# survive every other check. Kept deliberately narrow — subject must be the
# artefact, verb must be an expository one — so real claims starting with
# "This" are not swept up.
_META_REFERENCE = re.compile(
    r"^\s*(?:this|the following|our)\s+"
    r"(?:chart\s+collection|chart|collection|brief|issue\s+brief|analysis|report|"
    r"page|section|tracker|slideshow|dashboard|post|piece|data\s+note)s?\b"
    r"[^.]*?\b(?:explores?|examines?|presents?|provides?|summari[sz]es?|reviews?|"
    r"describes?|collects?|compiles?|looks?\s+at|draws?\s+on)\b",
    re.IGNORECASE,
)

_TERMINAL_PUNCT = re.compile(r"[.!?][\"')\]]?\s*$")
_WORD = re.compile(r"[A-Za-z][A-Za-z'’-]*")
_TOKEN = re.compile(r"[A-Za-z][A-Za-z'’-]*|\$?\d[\d,.]*%?")
_NUMERIC_TOKEN = re.compile(r"^\$?\d[\d,.]*%?$")

# PDF/chart table extraction sometimes glues an entire table's cells and
# footnote into one "sentence" (e.g. a MedPAC databook row dump: "4.00
# 18,311 25 29 0 40 0 6 Eligibility status Aged 49,550 15 23..."). These
# pass every other check above (long enough, no dangling tail, not a
# heading) but are unreadable as a claim because they're mostly bare
# numbers. Tuned against the real corpus: every genuine claim tops out
# around a 0.23 numeric-token ratio even at 50+ tokens; table dumps run
# 0.55-0.76.
_TABLE_DUMP_MIN_TOKENS = 20
_TABLE_DUMP_NUMERIC_RATIO = 0.3

# Function words are lowercase in headings too, so they are excluded from
# the title-case ratio rather than counted as evidence against it.
_TITLE_CASE_STOPWORDS = frozenset(
    {
        "a", "an", "and", "as", "at", "by", "for", "from", "in", "of", "on",
        "or", "per", "the", "to", "vs", "with",
    }
)

# Above this share of capitalized content words, an unpunctuated line is a
# heading rather than a sentence.
_TITLE_CASE_RATIO = 0.6

# Two claims count as redundant when their content-word sets overlap this
# much (Jaccard), or when one is almost entirely contained in the other —
# the near-duplicate shape the clusterer produces when it groups the same
# figure across years.
_DUPLICATE_JACCARD = 0.7
_DUPLICATE_CONTAINMENT = 0.85
_MIN_TOKENS_FOR_CONTAINMENT = 5


def _looks_like_heading(text: str) -> bool:
    """True when `text` reads as a title/heading rather than a statement.

    Requires both signals: no sentence-terminating punctuation AND mostly
    capitalized content words. Either alone produces false positives —
    plenty of real sentences start with proper nouns, and plenty of source
    bullets omit the final period.
    """
    if _TERMINAL_PUNCT.search(text):
        return False
    words = _WORD.findall(text)
    content = [w for w in words if w.lower() not in _TITLE_CASE_STOPWORDS]
    if len(content) < 3:
        return False
    capitalized = sum(1 for w in content if w[:1].isupper())
    return (capitalized / len(content)) >= _TITLE_CASE_RATIO


def _looks_like_table_dump(tokens: list[str]) -> bool:
    """True when `tokens` reads as raw table cells rather than a sentence."""
    if len(tokens) < _TABLE_DUMP_MIN_TOKENS:
        return False
    numeric = sum(1 for t in tokens if _NUMERIC_TOKEN.match(t))
    return (numeric / len(tokens)) >= _TABLE_DUMP_NUMERIC_RATIO


def claim_quality_issue(text: str) -> str | None:
    """Return a reason string if `text` is unusable as a claim, else None.

    Exposed (rather than private) so the reasons show up in pipeline logs
    and can be asserted on in tests.
    """
    stripped = text.strip()
    if not stripped:
        return "empty"
    if _FIGURE_LABEL.match(stripped):
        return "figure_label"
    tokens = _TOKEN.findall(stripped)
    if len(tokens) < MIN_CLAIM_TOKENS:
        return "too_short"
    if _looks_like_table_dump(tokens):
        return "table_dump"
    if _DANGLING_TAIL.search(stripped):
        return "fragment"
    if _looks_like_heading(stripped):
        return "heading"
    if _META_REFERENCE.match(stripped):
        return "meta_reference"
    return None


def _content_tokens(text: str) -> frozenset[str]:
    """Content-word token set used for near-duplicate comparison."""
    return frozenset(
        w.lower()
        for w in _WORD.findall(text)
        if len(w) > 2 and w.lower() not in _TITLE_CASE_STOPWORDS
    )


def _is_near_duplicate(a: frozenset[str], b: frozenset[str]) -> bool:
    """True when two claim token sets say substantially the same thing."""
    if not a or not b:
        return False
    overlap = len(a & b)
    if overlap == 0:
        return False
    if overlap / len(a | b) >= _DUPLICATE_JACCARD:
        return True
    smaller = min(len(a), len(b))
    if smaller >= _MIN_TOKENS_FOR_CONTAINMENT:
        return (overlap / smaller) >= _DUPLICATE_CONTAINMENT
    return False


def _richness(claim: Claim) -> tuple[int, int]:
    """Sort key deciding which of two redundant claims to keep.

    More parsed numeric values wins first (a claim carrying figures is
    more checkable), then longer text (more specific wording).
    """
    return (len(claim.values), len(claim.text))


def _dedupe(claims: list[Claim]) -> list[Claim]:
    """Drop near-duplicate claims, keeping the richest of each group."""
    kept: list[Claim] = []
    kept_tokens: list[frozenset[str]] = []

    for claim in claims:
        tokens = _content_tokens(claim.text)
        duplicate_index = next(
            (i for i, seen in enumerate(kept_tokens) if _is_near_duplicate(tokens, seen)),
            None,
        )
        if duplicate_index is None:
            kept.append(claim)
            kept_tokens.append(tokens)
            continue
        incumbent = kept[duplicate_index]
        if _richness(claim) > _richness(incumbent):
            kept[duplicate_index] = claim
            kept_tokens[duplicate_index] = tokens

    return kept


def _first_sentence(text: str) -> str:
    """Return the first sentence of `text` with leading boilerplate stripped.

    Falls back to the whole text if no sentence boundary is found.
    """
    stripped = _BOILERPLATE_PREFIXES.sub("", text.strip())
    match = _SENTENCE_END.search(stripped)
    if match is None:
        return stripped
    first = stripped[: match.end()].rstrip()
    return first


def _stable_claim_id(evidence_id: str) -> str:
    """Deterministic short claim ID derived from the evidence_id.

    Stable across runs so re-clustering produces stable claim IDs (useful
    for diffing cards across runs).
    """
    return "clm_" + hashlib.sha1(evidence_id.encode("utf-8")).hexdigest()[:12]


def _values_from_record(record: dict) -> list[ClaimValue]:
    """Convert a record's parsed `values` array into ClaimValue instances.

    Records carry `{value, unit, year?}` dicts (see adapters/cdc_adapter.py
    ::parse_values). Silently drops malformed entries rather than crashing
    the pipeline on one bad record — a claim with missing values is still
    usable, and one record's parser hiccup shouldn't sink a whole cluster.
    """
    out: list[ClaimValue] = []
    for raw in record.get("values", []) or []:
        try:
            out.append(
                ClaimValue(
                    value=float(raw["value"]),
                    unit=str(raw["unit"]),
                    year=raw.get("year"),
                )
            )
        except (KeyError, TypeError, ValueError):
            continue
    return out


def extract(cluster: Cluster, evidence_lookup: dict[str, dict]) -> list[Claim]:
    """Produce one Claim per evidence_id in the cluster.

    Args:
        cluster: A Cluster from the clusterer stage.
        evidence_lookup: Maps `evidence_id` -> full evidence record, so
            the extractor can pull `exact_text` and `values` to populate
            the Claim without re-walking the store.

    Returns:
        A list of Claims, one per evidence_id in the cluster, each carrying
        at least one evidence_id (invariant from the insight-generation
        spec) and the parsed numeric values from the source record (so the
        verifier's pre-filter in task 5.1 can short-circuit on number-
        presence).

    Invariants enforced:
        - Every Claim has len(evidence_ids) >= 1 (no orphan claims).
        - Every Claim's `values` are a subset of the source record's
          parsed numeric values (no fabricated numbers).
    """
    claims: list[Claim] = []
    for evidence_id in cluster.evidence_ids:
        record = evidence_lookup.get(evidence_id, {})
        exact_text = str(record.get("exact_text", "") or "")
        text = _first_sentence(exact_text)

        issue = claim_quality_issue(text)
        if issue is not None:
            logger.debug(
                "dropping claim from %s (%s): %r", evidence_id, issue, text[:80]
            )
            continue

        claims.append(
            Claim(
                claim_id=_stable_claim_id(evidence_id),
                text=text,
                evidence_ids=[evidence_id],
                values=_values_from_record(record),
                verified=False,  # set by verifier in task 5.x
            )
        )

    deduped = _dedupe(claims)
    if len(deduped) < len(claims):
        logger.debug(
            "dropped %d near-duplicate claim(s) from cluster '%s'",
            len(claims) - len(deduped),
            cluster.candidate_topic,
        )
    return deduped
