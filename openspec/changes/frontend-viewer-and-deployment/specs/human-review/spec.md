## Purpose

Enables human reviewers to accept or reject generated insight cards and persist review decisions across sessions.

## ADDED Requirements

### Requirement: Review decision actions
The system SHALL provide interactive controls on each card allowing a reviewer to accept or reject the candidate card.

#### Scenario: Accepting a card
- **WHEN** a reviewer clicks the accept action on a card
- **THEN** the system updates the card's review state to accepted and persists the change

#### Scenario: Rejecting a card
- **WHEN** a reviewer clicks the reject action on a card
- **THEN** the system updates the card's review state to rejected and persists the change

### Requirement: Filter by review decision
The system SHALL allow filtering the card feed by review status including pending, accepted, and rejected.

#### Scenario: Filtering to pending cards
- **WHEN** a user selects the pending filter
- **THEN** only cards awaiting review decision are displayed in the queue

#### Scenario: Filtering to accepted insights
- **WHEN** a user selects the accepted filter
- **THEN** only cards marked accepted are displayed in the queue
