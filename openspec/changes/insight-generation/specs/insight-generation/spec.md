## Purpose

Produces candidate insight cards from evidence records extracted by the adapters, executing a four-stage pipeline (clusterer, claim extractor, title/summary writer, verifier) that produces cards with verifiable claims pointing at specific evidence.

## ADDED Requirements

### Requirement: Four-stage pipeline produces candidate insight cards
The system SHALL execute a four-stage pipeline (clusterer, claim extractor, title/summary writer, verifier) that reads evidence records and produces candidate insight cards.

#### Scenario: Pipeline reads evidence and produces cards
- **WHEN** the pipeline receives evidence records from the evidence store
- **THEN** the system produces a list of candidate insight cards, each with id, title, summary, claims[], sources[], suggested_visual, confidence, open_questions, and generated_at fields

#### Scenario: Clusterer is pluggable
- **WHEN** the system is configured with a different clustering strategy
- **THEN** the rest of the pipeline operates without modification, accepting the new clusterer's output as input to the claim extractor

### Requirement: Cards are immutable once generated
The system SHALL treat cards as immutable after the verifier completes. No enrichment, modification, or downstream update of the card is permitted.

#### Scenario: Card cannot be modified after generation
- **WHEN** a card has been written to the output
- **THEN** no subsequent process can add, remove, or modify claims, evidence_ids, verification status, or any other field on that card

### Requirement: Title and summary constraints
The system SHALL ensure that every fact stated in the card's title or summary appears in at least one of the card's claims, and that every claim points to at least one evidence_id.

#### Scenario: Title fact without claim support fails
- **WHEN** the title or summary contains a factual claim
- **THEN** at least one claim in the card must support that fact, otherwise the card fails validation

#### Scenario: Claim without evidence fails
- **WHEN** a claim is added to a card
- **THEN** the claim must have at least one evidence_id, otherwise the card fails validation
