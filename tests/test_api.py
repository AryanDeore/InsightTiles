"""Tests for InsightTiles FastAPI backend and review persistence."""

from __future__ import annotations

import tempfile
from pathlib import Path
import pytest
from fastapi.testclient import TestClient

import insighttiles.api.main as api_module
from insighttiles.api.main import app
from insighttiles.api.reviews import ReviewStore
from insighttiles.api.service import CardService
from insighttiles.pipeline.card import Card, Claim, ClaimValue


@pytest.fixture
def test_setup():
    """Create isolated test environment with temporary files."""
    with tempfile.TemporaryDirectory() as tmpdir:
        tmp_path = Path(tmpdir)
        reviews_file = tmp_path / "reviews.json"
        cards_file = tmp_path / "cards.json"

        # Create mock cards spanning all three verification states and confidences
        c1 = Card(
            insight_id="ins_001",
            title="All Verified High Confidence",
            summary="This is an all-verified high confidence card.",
            claims=(
                Claim(
                    claim_id="c1",
                    text="Claim 1 verified fact",
                    evidence_ids=("ev1",),
                    values=(ClaimValue(value=10.0, unit="%"),),
                    verified=True,
                ),
            ),
            sources=("https://kff.org/test",),
            suggested_visual="Bar chart of 10% share",
            confidence="high",
            verification_state="all_verified",
            generated_at="2026-08-21T00:00:00Z",
        )

        c2 = Card(
            insight_id="ins_002",
            title="Mixed State Medium Confidence",
            summary="This is a mixed state card.",
            claims=(
                Claim(
                    claim_id="c2_1",
                    text="Claim 1 verified",
                    evidence_ids=("ev2",),
                    verified=True,
                ),
                Claim(
                    claim_id="c2_2",
                    text="Claim 2 unverified",
                    evidence_ids=("ev3",),
                    verified=False,
                ),
            ),
            sources=("https://medpac.gov/test",),
            confidence="medium",
            open_questions=("Can this be verified?",),
            verification_state="mixed",
            generated_at="2026-08-21T00:00:00Z",
        )

        c3 = Card(
            insight_id="ins_003",
            title="None Verified Low Confidence",
            summary="This is an unverified card.",
            claims=(
                Claim(
                    claim_id="c3_1",
                    text="Claim unverified",
                    evidence_ids=("ev4",),
                    verified=False,
                ),
            ),
            sources=("https://cdc.gov/test",),
            confidence="low",
            open_questions=("Is this true?",),
            verification_state="none_verified",
            generated_at="2026-08-21T00:00:00Z",
        )

        c4 = Card(
            insight_id="ins_004",
            title="All Verified Medium Confidence",
            summary="This is an all-verified medium confidence card.",
            claims=(
                Claim(
                    claim_id="c4_1",
                    text="Claim verified",
                    evidence_ids=("ev5",),
                    verified=True,
                ),
            ),
            sources=("https://kff.org/test2",),
            confidence="medium",
            verification_state="all_verified",
            generated_at="2026-08-21T00:00:00Z",
        )

        store = ReviewStore(file_path=reviews_file)
        service = CardService(
            cards_file=cards_file,
            evidence_dir=tmp_path / "empty_evidence",
            review_store=store,
        )
        service.set_cards([c3, c1, c2, c4])  # Unordered seed

        # Patch global module instances
        orig_store = api_module.review_store
        orig_service = api_module.card_service
        api_module.review_store = store
        api_module.card_service = service

        client = TestClient(app)
        yield client, store, service, [c1, c2, c3, c4]

        # Teardown
        api_module.review_store = orig_store
        api_module.card_service = orig_service


def test_health_endpoint(test_setup):
    client, _, _, _ = test_setup
    resp = client.get("/health")
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "ok"
    assert data["cards_count"] == 4


def test_list_cards_sorting(test_setup):
    client, _, _, _ = test_setup
    resp = client.get("/api/cards")
    assert resp.status_code == 200
    cards = resp.json()
    assert len(cards) == 4

    # 1. Tier sorting: all_verified -> mixed -> none_verified
    assert cards[0]["verification_state"] == "all_verified"
    assert cards[1]["verification_state"] == "all_verified"
    assert cards[2]["verification_state"] == "mixed"
    assert cards[3]["verification_state"] == "none_verified"

    # 2. Within all_verified: high confidence before medium
    assert cards[0]["confidence"] == "high"
    assert cards[1]["confidence"] == "medium"
    assert cards[0]["id"] == "ins_001"
    assert cards[1]["id"] == "ins_004"


def test_get_single_card(test_setup):
    client, _, _, _ = test_setup
    resp = client.get("/api/cards/ins_001")
    assert resp.status_code == 200
    card = resp.json()
    assert card["id"] == "ins_001"
    assert card["title"] == "All Verified High Confidence"
    assert len(card["claims"]) == 1
    assert card["claims"][0]["verified"] is True

    # 404 for missing
    resp_404 = client.get("/api/cards/nonexistent")
    assert resp_404.status_code == 404


def test_record_review_decision_and_persistence(test_setup):
    client, store, service, _ = test_setup

    # Initial state should have no review or pending
    resp = client.get("/api/cards/ins_001")
    assert resp.status_code == 200
    assert resp.json().get("review") is None

    # Accept card
    review_payload = {"status": "accepted", "notes": "Approved for publication."}
    resp_post = client.post("/api/cards/ins_001/review", json=review_payload)
    assert resp_post.status_code == 200
    data = resp_post.json()
    assert data["review"]["status"] == "accepted"
    assert data["review"]["notes"] == "Approved for publication."
    assert "decided_at" in data["review"]

    # Reject another card
    client.post("/api/cards/ins_002/review", json={"status": "rejected", "notes": "Missing source link."})

    # Test persistence by instantiating a fresh ReviewStore pointing at same file
    fresh_store = ReviewStore(file_path=store.file_path)
    d1 = fresh_store.get("ins_001")
    assert d1 is not None
    assert d1.status == "accepted"
    assert d1.notes == "Approved for publication."

    d2 = fresh_store.get("ins_002")
    assert d2 is not None
    assert d2.status == "rejected"


def test_filter_cards_by_tier_and_review_status(test_setup):
    client, _, _, _ = test_setup

    # Record some reviews
    client.post("/api/cards/ins_001/review", json={"status": "accepted"})
    client.post("/api/cards/ins_002/review", json={"status": "rejected"})

    # Filter by tier
    resp_tier = client.get("/api/cards?verification_state=all_verified")
    assert resp_tier.status_code == 200
    assert len(resp_tier.json()) == 2
    for card in resp_tier.json():
        assert card["verification_state"] == "all_verified"

    # Filter by accepted
    resp_accepted = client.get("/api/cards?review_status=accepted")
    assert resp_accepted.status_code == 200
    assert len(resp_accepted.json()) == 1
    assert resp_accepted.json()[0]["id"] == "ins_001"

    # Filter by pending
    resp_pending = client.get("/api/cards?review_status=pending")
    assert resp_pending.status_code == 200
    assert len(resp_pending.json()) == 2
    pending_ids = {c["id"] for c in resp_pending.json()}
    assert pending_ids == {"ins_004", "ins_003"}


def test_review_nonexistent_card_returns_404(test_setup):
    client, _, _, _ = test_setup
    resp = client.post("/api/cards/missing_id/review", json={"status": "accepted"})
    assert resp.status_code == 404
