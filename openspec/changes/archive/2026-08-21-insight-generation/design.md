## Context

The InsightTile evidence store is in shape: KFF (32,611 records), MedPAC (chart bullets from the Data Book PDF), and CDC (FastStats). Adapters have already produced verbatim records with locators. What's missing is the synthesis step that reads across records and produces candidate insight cards a human can review.

The trust contract is explicit: every claim on a card must point at evidence, and the reviewer must know which claims are grounded vs. model-generated assertions. See `proposal.md` for the motivation.

## Goals / Non-Goals

**Goals:**
- Produce 6-12 candidate insight cards per run from evidence records
- Verify each claim against its cited evidence with a three-outcome verdict (verified, unverified, unverifiable)
- Cache a derived `verification_state` on each card (all_verified / mixed / none_verified)
- Keep the title and summary constrained to the claim set
- Make the clusterer swappable without touching downstream stages
- Support cross-source insights (KFF + MedPAC as spine, CDC as flavoring)

**Non-Goals:**
- Card enrichment or downstream modification after generation
- More than 3 sources (out of scope; adds order-of-magnitude complexity to clustering)
- Automated resolution of unverifiable claims (reviewer's job)
- Synthesis claims that cannot be grounded in evidence are kept on the card, not dropped

## Decisions

### Pipeline as four sequential stages

```
[clusterer] → [claim extractor] → [title/summary writer] → [verifier] → card
```

**Why this shape:** Each stage has a single responsibility and a clear input/output contract. The verifier is the terminus — once it writes the card, the card is immutable.

**Alternatives considered:** A monolithic "generate card" function. Rejected because it conflates the synthesis problem (which can be solved in multiple ways) with the verification problem (which is the load-bearing contract).

### Clusterer is pluggable

The clusterer exposes a `cluster(evidence_records) -> List[Cluster]` interface where `Cluster` is `{candidate_topic: str, evidence_ids: List[str]}`. Swapping clustering strategies (e.g., topic-model based, embedding-similarity based, template-based) means writing a new implementation of that interface.

**Why:** We don't yet know which clustering approach produces the best results. Locking in a strategy now would foreclose the experiment.

**Trade-off:** Adds an abstraction layer before we have evidence it pays off. Accepted because the cost is low (one interface) and the benefit (experimentation) is high.

### Verifier has three internal outcomes per claim

```
verified       →  claim text appears in (or follows from) cited evidence
unverified     →  claim text not found in evidence, no simple derivation
unverifiable   →  cross-source synthesis or trend statement, no automated check possible
```

The first two collapse to `verified: true` and `verified: false` on the card's claim. The third is the interesting case — the model produced a claim it cannot ground, and the reviewer must decide. The `open_questions` field on the card should be sharper for unverifiable claims than for unverified ones.

**Why three outcomes instead of two:** The distinction between "I checked and it's not there" (unverified) and "I can't check this kind of claim" (unverifiable) determines what question the reviewer gets handed. A card with an unverifiable claim needs a sharper question than a card with an unverified one.

**Alternatives considered:** Binary verified/unverified. Rejected because it loses the distinction that drives the quality of the reviewer's experience.

### Card-level verification_state is derived and cached, not part of the contract

```
all_verified   =  every claim.verified == true
mixed          =  at least one claim.verified == true AND at least one claim.verified == false
none_verified  =  every claim.verified == false
```

The generator computes this at the end of the verifier stage and writes it to the card. It's not in the schema contract — it's a convenience cache.

**Why cached and not always derived:** The frontend needs to sort cards by verification_state without walking every claim. A cached field avoids that work.

**Why not part of the contract:** The rule for computing it might change. If it does, we regenerate. If it were a contract field, we'd have to support multiple values and migration logic. Caching keeps the contract clean.

**Alternatives considered:** Storing it as a required field. Rejected because derivation rules are likely to evolve.

### Cards are immutable

Once the verifier writes a card, no process can modify it. No enrichment, no downstream updates, no analyst pass.

**Why:** The reviewer sees the card as generated. If the model produced a claim it couldn't verify, the reviewer sees that state and decides. The downstream-analyst enrichment idea was dropped because it complicates the lifecycle and shifts the trust model.

**Implication:** Mixed cards stay mixed forever. The reviewer rejects or accepts based on what's in front of them.

### Title and summary are constrained to the claim set

The title and summary may only state facts that appear in at least one claim on the card. This is a hard validation rule.

**Why:** If the title claims something no claim supports, the card fails the trust contract. The PRD is explicit about this.

**How to enforce:** Before writing the card, the verifier (or a post-processor) checks every factual claim in the title and summary against the claim set. Cards that fail are dropped, not shipped.

### Three sources, with KFF + MedPAC as spine

KFF and MedPAC carry the spine of cross-source insights (premium burden, spending growth, enrollment trends). CDC attaches as a third source where relevant (health status of older adults).

**Why:** CDC is small (~30 records) and does not contain dollar figures about Medicare spending. Trying to make CDC equal-weight would force false equivalence.

**Trade-off:** CDC insights will be flavoring on KFF+MedPAC cards rather than standalone. Accepted because the alternative (excluding CDC) loses the "older adults' health" dimension entirely.

## Risks / Trade-offs

[Verifier rubber-stamps model output] → The verifier must be a real check, not a paraphrase allowance. The current spec keeps verified=true only when the claim text (or a simple derivation) appears in evidence. The verifier's implementation needs test coverage with known-bad claims to catch silent failures.

[Clusterer produces trivial or empty clusters] → The pipeline should report cluster counts and surface zero-cluster or single-record clusters as diagnostics. If the clusterer is too aggressive, every card has one claim and verification is trivial; if too loose, cards bundle unrelated evidence.

[Clusterer produces far more clusters than 6-12 cards at full-corpus scale] → The task 2.2 strategy (keyword-seeded topic pools + size-capped TF-IDF sub-clustering) produces on the order of 300-450 clusters across the 6 seed topics when run against the full evidence store, not 6-12. This is expected at this stage: task 2.2 only needs to produce *candidate* clusters, and task 6.1 ("6-12 cards from a 200-record sample") must add a selection/ranking step on top of clustering (e.g. prioritizing cross-source clusters, since those are the harder-to-find synthesis insights the product exists to surface). Flagging here so it is not rediscovered as a surprise during 6.1.

[Title/summary writer introduces facts not in claims] → The constraint check must run before the card is written. If the check passes but the title still drifts, that's a model quality issue surfaced through review, not an automated failure.

[Immutability creates dead-end cards] → A card that the model could have grounded with one more evidence pass is shipped ungrounded. Accepted because the alternative (enrichment) violates the trust model. The reviewer can reject and a future run might produce a better card.

[Cross-source synthesis claims are unverifiable] → The PRD example explicitly keeps these with `verified: false` and a sharp open question. This is the intended behavior, not a failure mode. But the `open_questions` field must actually carry the question, or the reviewer loses the value.

## Migration Plan

Not applicable. This is a new capability; no existing system to migrate.

## Open Questions

- Exact clustering strategy: to be selected during implementation. The interface is fixed; the strategy is not.
- Secondary sort key within a verification tier: number of claims vs. source diversity vs. recency. To be decided when the frontend is built.
- Whether the verifier's "simple derivation" should be enumerated (e.g., unit conversion, percentage of percentage) or left as an implementation judgment. Left as implementation judgment for now.

## Future Scope

- The first clustering strategy (task 2.2) uses a hand-curated seed topic list validated against keyword hit-counts in the evidence store. A future iteration should replace hand-curated keywords with topic modeling per article per source (e.g., LDA/BERTopic over each source's `exact_text` corpus), removing the need to guess keyword lists by hand.
- Target topics were seeded from West Health Mosaic's published topic taxonomy (https://westhealthmosaic.com/all-topics) and cross-checked against corpus keyword hits. A future iteration should model target topics directly from West Health Mosaic's own articles (not just its topic category names), which may surface topic framing and terminology closer to what the evidence sources actually use.
