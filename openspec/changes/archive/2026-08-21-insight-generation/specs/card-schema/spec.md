## Purpose

Defines the card schema including the per-claim verification field, the cached card-level verification_state field, and the rule that the title and summary may only state facts present in the claims.

## ADDED Requirements

### Requirement: Card includes per-claim verification
The system SHALL attach a `verified` boolean to each claim on the card, indicating whether that claim was verified against its cited evidence by the verifier.

#### Scenario: Claim with verified evidence
- **WHEN** a claim's text (or a simple derivation of it) appears in the cited evidence
- **THEN** the claim's `verified` field is set to `true`

#### Scenario: Claim without verified evidence
- **WHEN** a claim's text does not appear in the cited evidence and no simple derivation produces it
- **THEN** the claim's `verified` field is set to `false`

### Requirement: Card includes cached verification_state
The system SHALL compute and cache a `verification_state` field on the card with one of three values: `all_verified`, `mixed`, or `none_verified`.

#### Scenario: All claims verified
- **WHEN** every claim on the card has `verified: true`
- **THEN** the card's `verification_state` is `all_verified`

#### Scenario: Some claims verified, some not
- **WHEN** at least one claim has `verified: true` and at least one has `verified: false`
- **THEN** the card's `verification_state` is `mixed`

#### Scenario: No claims verified
- **WHEN** every claim on the card has `verified: false`
- **THEN** the card's `verification_state` is `none_verified`

### Requirement: Verification state is derived, not required
The `verification_state` field SHALL be derived at generation time and cached on the card for convenience. It is not part of the schema contract and can be recomputed from the claims array.

#### Scenario: Verification state consistency
- **WHEN** the `verification_state` is read from a card
- **THEN** it SHALL be consistent with the per-claim `verified` booleans, as defined by the derivation rules above
