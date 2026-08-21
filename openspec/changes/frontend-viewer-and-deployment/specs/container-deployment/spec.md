## Purpose

Defines container build configurations and service settings for deploying the frontend and backend on Railway.

## ADDED Requirements

### Requirement: Backend service containerization
The system SHALL provide a backend Dockerfile that installs Python dependencies, runs the FastAPI server via Uvicorn, and respects the PORT environment variable.

#### Scenario: Running backend container
- **WHEN** the backend container starts with a given PORT variable
- **THEN** Uvicorn binds to `0.0.0.0` on that port and handles HTTP requests

### Requirement: Frontend service containerization
The system SHALL provide a frontend Dockerfile (or standalone Next.js build) that compiles the Next.js client and serves it on the PORT environment variable.

#### Scenario: Running frontend container
- **WHEN** the frontend container starts with a given PORT variable
- **THEN** Next.js serves the application on that port and connects to the backend API

### Requirement: Independent monorepo deployments
The system SHALL support deploying backend and frontend as two separate services pointing to their respective subdirectories within the same repository.

#### Scenario: Building services independently
- **WHEN** changes are deployed to Railway
- **THEN** each service builds from its configured root directory without interference
