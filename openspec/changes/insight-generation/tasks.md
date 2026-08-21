## 1. Pipeline Skeleton

- [x] 1.1 Create `insighttiles/pipeline/` module with stage interfaces (clusterer, claim_extractor, title_summary_writer, verifier) and verify modules import without error
- [x] 1.2 Define `Cluster`, `Claim`, and `Card` dataclasses matching the PRD schema plus the cached `verification_state` field, and verify they serialize to/from JSON round-trip cleanly

## 2. Clusterer (Pluggable)

- [x] 2.1 Define the clusterer interface (`cluster(evidence_records) -> List[Cluster]`) in `insighttiles/pipeline/clusterer.py`, and verify the interface compiles with a stub implementation
- [x] 2.2 Implement a first clustering strategy (topic-overlap based, using evidence record topics/locators), and verify it produces at least 3 non-trivial clusters from a 50-record sample
- [x] 2.3 Write tests asserting the clusterer never produces a cluster with zero evidence_ids and verify the test fails when given empty input

## 3. Claim Extractor

- [x] 3.1 Implement the claim extractor that takes a cluster and produces one claim per evidence record with minimal rephrasing, and verify extracted claims preserve the exact numbers from source evidence (test with known figures)
- [x] 3.2 Write tests asserting every extracted claim carries at least one evidence_id and verify the test fails when the extractor produces an orphan claim

## 4. Title/Summary Writer

- [x] 4.1 Implement the title/summary writer that takes a set of claims and produces a title and summary constrained to facts in the claim set, and verify on a sample card that no title/summary fact lacks a supporting claim
- [x] 4.2 Write a constraint checker that validates every factual statement in the title/summary against the claim set, and verify the checker rejects cards with title facts absent from claims

## 5. Verifier

The verifier uses Google ADK 2.0 as an LLM-as-judge to classify each claim, with a deterministic string-match pre-filter that short-circuits to `verified` when every number in the claim appears in the cited evidence (so the LLM is called only when string-match is inconclusive). This keeps the LLM call budget tight on a 200-record run and makes the unverifiable-claim tests (5.4) cheap to run.

- [x] 5.1 Implement the verifier with three internal outcomes (verified, unverified, unverifiable) per claim using the ADK LLM-as-judge pattern (sensible default agent: name `verifier_judge`, model `gemini-2.5-pro`), and verify the verifier produces the correct verdict for known-good and known-bad test claims
- [x] 5.2 Implement the verification_state derivation (all_verified / mixed / none_verified) from per-claim verdicts, and verify the derivation matches expected output across the three states
- [x] 5.3 Write the `open_questions` field with a sharper question for unverifiable claims than for unverified claims, sourced from the ADK judge's `reasoning` output (sharper for unverifiable, factual for unverified), and verify the question content differs between the two cases
- [x] 5.4 Write tests with model-output-style claims including trend statements and cross-source synthesis, and verify these are classified as unverifiable with `verified: false`

### Judge input/output contract (5.1)

**Input to judge:**
```json
{
  "claim_text": "<claim text>",
  "evidence_records": [
    {"exact_text": "...", "source_id": "...", "locator": "..."}
  ],
  "claim_values": [{"value": 19.7, "unit": "percent", "year": 2020}]
}
```

**Output from judge:**
```json
{
  "verdict": "verified" | "unverified" | "unverifiable",
  "reasoning": "<short explanation the reviewer can read>"
}
```

### Pre-filter (5.1)

Before calling the judge, the verifier runs a deterministic number-presence check: extract numeric values from the claim (via `claim.values` plus any numbers in `claim.text`), check that each appears as a substring in the concatenated `exact_text` of the cited evidence. If every number is present, set `verified=True` without an LLM call. Otherwise invoke the ADK judge.

## 6. Pipeline Integration

- [ ] 6.1 Wire the four stages into a single `run_pipeline(evidence_records) -> List[Card]` function, and verify the pipeline produces 6-12 cards from a 200-record sample
- [ ] 6.2 Add the immutability guarantee (frozen dataclass or equivalent) to the Card type, and verify attempting to mutate a card raises an error
- [ ] 6.3 Add the cached `verification_state` computation at the end of the verifier stage, and verify the cached value is consistent with per-claim verdicts on 100 sample cards

## 7. Frontend Sorting

- [ ] 7.1 Implement the card sort: all_verified first, mixed second, none_verified third, then confidence (high → medium → low) within tier, and verify the sort produces the expected ordering on a mixed-state test set
- [ ] 7.2 Add a stable secondary key for ties within a tier and verify the ordering is deterministic across runs

## 8. End-to-End Validation

- [ ] 8.1 Run the full pipeline against the real evidence store (KFF + MedPAC + CDC) and verify it produces a candidate set with cards spanning all three verification states
- [ ] 8.2 Spot-check 5 generated cards by hand to confirm the title/summary facts are supported by claims and claims point at real evidence records, and verify the spot-check finds zero fabricated citations
