# Railway Multi-Service Deployment Guide

This project runs two containerized services inside a single Railway project from one Git repository.

## Architecture

1. **Backend Service (FastAPI & Pipeline)**
   - **Root Directory:** `/`
   - **Dockerfile:** `Dockerfile`
   - **Health Check Path:** `/health`
   - **Environment Variables:**
     - `PORT`: (Auto-provided by Railway)
     - `CORS_ORIGINS`: `https://<your-frontend-service>.up.railway.app,http://localhost:3000`
     - `OPENAI_API_KEY`: (Only needed to run `scripts/regenerate_cards.py`; the deployed service just serves the pinned `Data/cards.json`, it doesn't call the LLM at request time)

2. **Frontend Service (Next.js 15 & UI)**
   - **Root Directory:** `/frontend`
   - **Dockerfile:** `frontend/Dockerfile`
   - **Health Check Path:** `/`
   - **Environment Variables:**
     - `PORT`: (Auto-provided by Railway)
     - `NEXT_PUBLIC_API_URL`: `https://<your-backend-service>.up.railway.app`

## Steps to Deploy on Railway

1. **Create a new Railway Project**
   - Go to [Railway](https://railway.com) and click **New Project** -> **Deploy from GitHub repo**.
   - Select the `InsightTiles` repository.

2. **Configure Service 1: Backend**
   - Name the service `insighttiles-backend`.
   - Under **Settings** -> **Build**:
     - Root directory: `/`
     - Builder: Dockerfile (`Dockerfile`)
   - Under **Settings** -> **Networking**:
     - Click **Generate Domain**.
   - Note the generated domain (e.g. `https://insighttiles-backend-production.up.railway.app`).

3. **Configure Service 2: Frontend**
   - Click **+ New** -> **GitHub Repo** -> select `InsightTiles` again.
   - Name the service `insighttiles-frontend`.
   - Under **Settings** -> **Build**:
     - Root directory: `/frontend`
     - Builder: Dockerfile (`Dockerfile`)
   - Under **Variables**:
     - Add `NEXT_PUBLIC_API_URL` set to the backend domain from Step 2.
   - Under **Settings** -> **Networking**:
     - Click **Generate Domain**.

4. **Update Backend CORS**
   - Go back to `insighttiles-backend` -> **Variables**.
   - Add `CORS_ORIGINS` with your frontend domain from Step 3.
