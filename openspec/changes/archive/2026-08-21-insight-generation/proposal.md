## Why

The InsightTile pipeline currently has evidence extraction (adapters producing verbatim records from KFF, CDC, and MedPAC sources) but no insight generation step. We need a pipeline that reads across these evidence records, proposes candidate insight cards, and produces them with verifiable claims pointing at specific evidence — so a human reviewer can accept or reject them with confidence that each number traces back to a source.

The hard requirement is honest provenance: every claim on a card must point at the evidence that supports it, and the reviewer must know which claims are grounded and which are model-generated assertions that no automated check could verify.

## What Changes

- Add a four-stage insight generation pipeline: clusterer (pluggable), claim extractor, title/summary writer, verifier
- Each stage produces a card skeleton with the PRD-mandated schema (id, title, summary, claims[], sources[], suggested_visual, confidence, open_questions, generated_at)
- The verifier produces per-claim verification (true/false) and a cached `verification_state` field on the card (all_verified / mixed / none_verified)
- The verifier has three internal outcomes per claim: `verified` (claim appears in evidence), `unverified` (claim text not found in evidence, no simple derivation possible), `unverifiable` (cross-source synthesis or trend statement that no automated check can confirm)
- The frontend sorts cards by verification_state (all_verified first, then mixed, then none_verified), then by confidence
- Cards are immutable once generated — no enrichment pass, no downstream analyst modification
- The title and summary may only state facts that appear in the card's claims
- Scope is limited to 3 sources: KFF (spine), MedPAC (spine), CDC (flavoring)

## Capabilities

### New Capabilities

- `insight-generation`: The four-stage pipeline that produces candidate insight cards from evidence records, including the verifier contract, the card-level verification_state derivation, and the immutability guarantee
- `card-schema`: The card shape including the cached verification_state field, the per-claim verification booleans, and the constraint that title/summary facts must appear in claims
- `card-sorting`: The frontend's card ordering behavior (verification_state tier, then confidence, then stable secondary key)

### Modified Capabilities

<!-- No existing specs to modify; this is a new capability. -->

## Impact

- New code under `insighttiles/` for the four pipeline stages
- New module for the verifier with the three-outcome contract
- Frontend changes to consume the cached `verification_state` field for sorting
- The card schema gains a non-required `verification_state` field (derived and cached, not part of the contract)
- No changes to evidence extraction (adapters remain as-is)
- No changes to existing KFF, CDC, or MedPAC adapters
