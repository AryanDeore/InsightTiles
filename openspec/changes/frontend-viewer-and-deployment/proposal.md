## Why

The backend pipeline generates verified insight cards from public healthcare data, but users currently lack an interface to inspect, verify, and decide on candidate cards. We need a web-based card viewer that presents cards with provenance citations and lets human reviewers accept or reject insights, along with production-ready containerization for deployment on Railway.

## What Changes

- Initialize a Next.js 15 application in `/frontend` with TypeScript, Tailwind CSS, and shadcn/ui components.
- Build the insight card viewer UI with tile-based card layouts, verification state badges, expandable claims with source locators, suggested visual cues, and reviewer open questions.
- Implement human review actions allowing reviewers to accept or reject cards and persist decisions.
- Create a FastAPI backend service in `/insighttiles/api` (or `/api`) exposing endpoints for listing cards, fetching source evidence, and recording review decisions.
- Add Dockerfiles and Railway configuration for deploying both the backend API and frontend web app as two independent services within a single Railway project.

## Capabilities

### New Capabilities
- `card-viewer`: Interactive card layout displaying summary, confidence, verification tier, claims, exact source locators, and open questions.
- `human-review`: Reviewer workflow to accept, reject, or filter cards with decision persistence.
- `api-service`: FastAPI endpoints providing card queries, evidence lookup, review state management, and health checks.
- `container-deployment`: Docker container specifications and Railway service configurations for independent frontend and backend builds from the monorepo.

### Modified Capabilities
<!-- None: existing card-schema, card-sorting, and insight-generation specs remain unchanged. -->

## Impact

- **Frontend**: Adds `/frontend` directory containing Next.js, React, Tailwind, Lucide icons, and shadcn/ui primitives.
- **Backend**: Adds FastAPI and Uvicorn dependencies to `pyproject.toml`, plus an API layer wrapping the pipeline output and persistence store.
- **Deployment**: Adds `Dockerfile` (or `backend.Dockerfile` / `frontend/Dockerfile`) and `railway.json` configs for multi-service builds.
