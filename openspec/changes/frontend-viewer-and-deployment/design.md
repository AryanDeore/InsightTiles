## Context

The Python pipeline in `insighttiles` extracts evidence and generates candidate insight cards adhering to the PRD schema. To complete the human-in-the-loop review workflow, we need a frontend viewer where users can inspect evidence chains and record review decisions, backed by an API and deployable via Railway.

## Goals / Non-Goals

**Goals:**
- Provide a responsive, tile-based web interface for browsing insight cards with provenance details.
- Render verification states clearly with visual tier indicators (`all_verified`, `mixed`, `none_verified`).
- Enable one-click accept/reject actions that persist decisions.
- Expose a lightweight FastAPI backend for data retrieval and persistence.
- Package both services into container configurations ready for Railway deployment.

**Non-Goals:**
- Multi-user authentication, OAuth, or role-based access control.
- Full vector database search UI (adapters and pipeline handle retrieval).
- Complex analytics dashboard beyond card review and inspection.

## Decisions

### 1. Monorepo folder layout with Next.js in `/frontend`
- **Decision:** Place the Next.js app in a `/frontend` directory alongside the Python package at the repository root.
- **Rationale:** Keeps frontend and backend code in the same Git history while keeping dependencies isolated (`pyproject.toml` at root, `package.json` in `/frontend`).
- **Alternatives considered:** Separate Git repositories (adds repo management overhead without benefit for a small team).

### 2. UI design and component library
- **Decision:** Use Next.js 15 (App Router), Tailwind CSS, Lucide icons, and shadcn/ui primitives.
- **Rationale:** Delivers a clean, typography-focused editorial layout (inspired by tdd.cat) with accessible modals, badges, and accordions.
- **Alternatives considered:** Plain React SPA with Vite (lacks SSR/static generation benefits and standard Next.js deployment primitives).

### 3. Review decision persistence
- **Decision:** Store reviewer decisions in a simple JSON file or SQLite database managed by FastAPI.
- **Rationale:** Zero external database dependency needed for the review viewer; matches the PRD requirement that JSON persistence is sufficient.
- **Alternatives considered:** Hosted PostgreSQL (unnecessary operational complexity for single-reviewer evaluation).

### 4. Railway multi-service deployment strategy
- **Decision:** Use two Railway services in one project with custom multi-stage Dockerfiles.
  - `backend.Dockerfile` (or root Dockerfile) uses Python 3.11/3.12 slim, installs dependencies via uv/pip, and runs Uvicorn.
  - `frontend/Dockerfile` uses Node alpine multi-stage build with Next.js standalone output.
- **Rationale:** Multi-stage Dockerfiles produce small production images, deterministic builds, and fast deploy times on Railway.
- **Alternatives considered:** Single container bundling static frontend into FastAPI (slower rebuilds when only frontend changes and loses SSR).

## Risks / Trade-offs

- **[Cold starts / Memory in Python container]** → Use a lightweight base image (`python:3.11-slim`) and exclude heavy dev dependencies from the production image.
- **[CORS configuration across separate service domains]** → Configure FastAPI `CORSMiddleware` with wildcard/configurable `CORS_ORIGINS` environment variable.
- **[Next.js standalone build configuration]** → Enable `output: "standalone"` in `next.config.ts` to bundle minimal Node dependencies for the container.
