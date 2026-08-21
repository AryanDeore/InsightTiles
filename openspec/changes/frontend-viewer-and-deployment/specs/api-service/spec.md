## Purpose

Exposes HTTP REST endpoints for serving generated insight cards, managing review states, and checking service health.

## ADDED Requirements

### Requirement: List insight cards endpoint
The system SHALL provide a `GET /api/cards` endpoint returning candidate insight cards formatted according to the card schema and sorted by verification tier and confidence.

#### Scenario: Requesting insight cards
- **WHEN** a client sends a GET request to `/api/cards`
- **THEN** the API returns HTTP 200 with an array of insight cards ordered with all_verified first, mixed second, none_verified third

### Requirement: Record review decision endpoint
The system SHALL provide a `POST /api/cards/{card_id}/review` endpoint to record a reviewer's decision.

#### Scenario: Submitting a valid decision
- **WHEN** a client posts a decision with status `accepted` or `rejected` to `/api/cards/{card_id}/review`
- **THEN** the API records the decision and returns HTTP 200 with the updated card state

#### Scenario: Submitting an invalid card ID
- **WHEN** a client posts a review decision for a non-existent card ID
- **THEN** the API returns HTTP 404 with an error message

### Requirement: Service health and CORS
The system SHALL provide a `GET /health` endpoint and support configurable CORS origins.

#### Scenario: Container health probe
- **WHEN** an orchestrator sends a GET request to `/health`
- **THEN** the API returns HTTP 200 with status ok

#### Scenario: Cross-origin browser request
- **WHEN** the web client sends an API request from the allowed frontend origin
- **THEN** the API returns the appropriate CORS access control headers
