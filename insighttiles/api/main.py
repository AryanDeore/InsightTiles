"""FastAPI application entrypoint for InsightTiles."""

from __future__ import annotations

import os
from typing import List, Optional
from fastapi import FastAPI, HTTPException, Query, status
from fastapi.middleware.cors import CORSMiddleware

from insighttiles.api.models import (
    CardResponse,
    EvidenceModel,
    HealthResponse,
    ReviewDecision,
    ReviewRequest,
)
from insighttiles.api.pdfs import router as pdfs_router
from insighttiles.api.reviews import ReviewStore
from insighttiles.api.service import CardService

app = FastAPI(
    title="InsightTiles API",
    description="Backend API serving verified healthcare insight cards with provenance.",
    version="0.1.0",
)

# Configure CORS for frontend access
cors_origins_env = os.getenv("CORS_ORIGINS", "*")
origins = [origin.strip() for origin in cors_origins_env.split(",") if origin.strip()]

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins if origins else ["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(pdfs_router)

# Global service instance
review_store = ReviewStore()
card_service = CardService(review_store=review_store)


@app.get("/health", response_model=HealthResponse)
def get_health() -> HealthResponse:
    """Service health probe endpoint."""
    return HealthResponse(
        status="ok",
        version="0.1.0",
        cards_count=len(card_service._cards),
    )


@app.get("/api/cards", response_model=List[CardResponse])
def list_cards(
    verification_state: Optional[str] = Query(
        None,
        description="Filter by tier: all_verified, mixed, none_verified",
    ),
    review_status: Optional[str] = Query(
        None,
        description="Filter by review status: pending, accepted, rejected",
    ),
) -> List[CardResponse]:
    """Retrieve all candidate insight cards sorted by verification tier."""
    return card_service.list_cards(
        verification_state=verification_state,
        review_status=review_status,
    )


@app.get("/api/cards/{card_id}", response_model=CardResponse)
def get_card(card_id: str) -> CardResponse:
    """Retrieve a single insight card by ID."""
    card = card_service.get_card(card_id)
    if not card:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Card with ID '{card_id}' not found",
        )
    return card


@app.post("/api/cards/{card_id}/review", response_model=CardResponse)
def record_review(card_id: str, payload: ReviewRequest) -> CardResponse:
    """Record or update an accept/reject review decision on a card."""
    card = card_service.get_card(card_id)
    if not card:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Card with ID '{card_id}' not found",
        )

    review_store.record_decision(
        card_id=card_id,
        status=payload.status,
        notes=payload.notes,
    )

    updated_card = card_service.get_card(card_id)
    if not updated_card:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve updated card",
        )
    return updated_card


@app.get("/api/evidence/{evidence_id}", response_model=EvidenceModel)
def get_evidence(evidence_id: str) -> EvidenceModel:
    """Fetch raw evidence record details."""
    evidence = card_service.get_evidence(evidence_id)
    if not evidence:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Evidence with ID '{evidence_id}' not found",
        )
    return evidence
