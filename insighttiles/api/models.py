"""Pydantic models for the InsightTiles HTTP API."""

from __future__ import annotations

from typing import List, Literal, Optional
from pydantic import BaseModel, Field

ReviewStatus = Literal["pending", "accepted", "rejected"]
Confidence = Literal["high", "medium", "low"]
VerificationState = Literal["all_verified", "mixed", "none_verified"]


class ClaimValueModel(BaseModel):
    value: float
    unit: str
    year: Optional[int] = None


class ClaimModel(BaseModel):
    claim_id: str
    text: str
    citation_text: Optional[str] = None
    source_url: Optional[str] = None
    source_locator: Optional[str] = None
    source_id: Optional[str] = None
    verified: bool = False
    verification_method: Optional[str] = None
    evidence_ids: List[str] = Field(default_factory=list)
    values: List[ClaimValueModel] = Field(default_factory=list)


class ReviewDecision(BaseModel):
    card_id: str
    status: ReviewStatus = "pending"
    notes: Optional[str] = None
    decided_at: str


class ReviewRequest(BaseModel):
    status: ReviewStatus
    notes: Optional[str] = None


class CardResponse(BaseModel):
    id: str
    title: str
    summary: str
    claims: List[ClaimModel] = Field(default_factory=list)
    sources: List[str] = Field(default_factory=list)
    suggested_visual: Optional[str] = None
    confidence: Confidence = "medium"
    open_questions: List[str] = Field(default_factory=list)
    generated_at: str
    verification_state: VerificationState = "none_verified"
    review: Optional[ReviewDecision] = None


class EvidenceModel(BaseModel):
    evidence_id: str
    source_id: str
    url: Optional[str] = None
    locator: Optional[str] = None
    exact_text: str
    topics: List[str] = Field(default_factory=list)


class HealthResponse(BaseModel):
    status: str = "ok"
    version: str = "0.1.0"
    cards_count: int = 0
