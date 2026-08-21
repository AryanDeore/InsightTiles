## 1. Backend API & Review Store

- [x] 1.1 Add `fastapi`, `uvicorn`, and `pydantic` to `pyproject.toml` and verify installation succeeds
- [x] 1.2 Implement FastAPI application in `insighttiles/api/main.py` with `/health`, `/api/cards`, and CORS middleware, and verify `GET /api/cards` returns candidate cards sorted by verification tier
- [x] 1.3 Implement review decision persistence store in `insighttiles/api/reviews.py` and add `POST /api/cards/{card_id}/review`, and verify recorded decisions persist across requests
- [x] 1.4 Write unit tests in `tests/test_api.py` covering health check, card listing sorting order, and review decision endpoints, and verify all tests pass with pytest

## 2. Next.js Frontend Initialization

- [x] 2.1 Initialize Next.js 15 application in `/frontend` with TypeScript, Tailwind CSS, and App Router, and verify `npm run build` succeeds
- [x] 2.2 Configure UI design tokens, Lucide icons, and base UI components (Button, Badge, Card, Accordion/Collapsible), and verify components build cleanly
- [x] 2.3 Define TypeScript types for InsightCard, Claim, VerificationState, and ReviewDecision matching the backend schema, and verify type checking passes with `npm run type-check`

## 3. Insight Card Component & Viewer Layout

- [x] 3.1 Implement `InsightCard` tile component displaying title, summary, confidence badge, and verification tier badge, and verify it renders cards across all three verification states
- [x] 3.2 Implement expandable claim provenance section showing claim text, verification status tag, verification method/reason, source locator, and source URL link, and verify claims toggle open and close
- [x] 3.3 Implement reviewer callout box for `open_questions` and visual suggestion badge (`suggested_visual`), and verify they render cleanly on cards containing them
- [x] 3.4 Implement main feed page in `/frontend/src/app/page.tsx` with header summary stats and filter controls (by verification tier and review status), and verify filtering updates the card list immediately

## 4. Human Review & Decision Workflow

- [x] 4.1 Implement accept and reject action controls on cards with optimistic UI updates, and verify clicking actions invokes the backend review API
- [x] 4.2 Implement reviewer decision status badges (Accepted, Rejected, Pending) and decision summary counters, and verify counts reflect current state
- [x] 4.3 Add persistence sync so refreshing the page retains reviewer decisions from the backend, and verify state consistency after reload

## 5. Containerization & Railway Deployment

- [x] 5.1 Create `Dockerfile` for the Python FastAPI backend service and verify the Docker image builds and starts
- [x] 5.2 Configure `output: "standalone"` in `next.config.ts` and create `frontend/Dockerfile` for the Next.js service, and verify the frontend container builds and runs
- [x] 5.3 Create `railway.json` and deployment documentation describing the multi-service Railway configuration, and verify configuration paths are correct
