## Purpose

Defines the frontend's card ordering behavior so reviewers see the most reliable insights first, with mixed and unverified cards deprioritized.

## ADDED Requirements

### Requirement: Cards sort by verification state tier
The system SHALL sort cards in the review queue so that `all_verified` cards appear first, `mixed` cards appear second, and `none_verified` cards appear third.

#### Scenario: All-verified cards ranked first
- **WHEN** the review queue is rendered
- **THEN** cards with `verification_state: all_verified` appear before any card with `verification_state: mixed` or `none_verified`

#### Scenario: Mixed cards ranked after all-verified
- **WHEN** the review queue is rendered
- **THEN** cards with `verification_state: mixed` appear after all `all_verified` cards and before any `none_verified` cards

#### Scenario: None-verified cards ranked last
- **WHEN** the review queue is rendered
- **THEN** cards with `verification_state: none_verified` appear after all other cards

### Requirement: Within a tier, cards sort by confidence then stable key
The system SHALL sort cards within the same verification_state tier first by confidence (high → medium → low) and then by a stable secondary key.

#### Scenario: Confidence ordering within tier
- **WHEN** two cards share the same `verification_state`
- **THEN** the card with higher confidence appears first

#### Scenario: Stable secondary key for ties
- **WHEN** two cards share the same `verification_state` and the same confidence level
- **THEN** the system applies a stable secondary key (such as number of claims or source diversity) to produce a deterministic ordering
