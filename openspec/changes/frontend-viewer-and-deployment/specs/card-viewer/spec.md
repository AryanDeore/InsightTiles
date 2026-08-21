## Purpose

Provides an interactive user interface to display insight cards with provenance citations, verification status badges, confidence ratings, and reviewer questions.

## ADDED Requirements

### Requirement: Card tile layout
The system SHALL render insight cards in a responsive grid layout displaying title, summary, confidence badge, and verification state tier badge.

#### Scenario: Rendering card details
- **WHEN** cards are loaded into the viewer
- **THEN** each card renders its title, 2-3 sentence summary, confidence rating, and verification state badge

### Requirement: Provenance and claim inspection
The system SHALL render each claim belonging to a card with its verification status, verification method or reason, source URL, and source locator.

#### Scenario: Expanding claim evidence
- **WHEN** a user inspects a card's claims
- **THEN** the system displays each claim text alongside a verified indicator, the cited source URL as an external link, and the source locator if present

### Requirement: Reviewer open questions and suggested visual
The system SHALL display open questions and visual suggestions for cards that contain them.

#### Scenario: Displaying open questions on unverified or mixed cards
- **WHEN** a card contains items in its `open_questions` array
- **THEN** the system displays a reviewer callout listing each question to check

#### Scenario: Displaying suggested visual cue
- **WHEN** a card contains a `suggested_visual` description
- **THEN** the system displays a chart or visual hint indicating how to chart the data
