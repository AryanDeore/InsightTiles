import { InsightCard, HealthStatus, ReviewStatus } from "@/types/card";

const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

export async function fetchCards(filters?: {
  verification_state?: string;
  review_status?: string;
}): Promise<InsightCard[]> {
  const params = new URLSearchParams();
  if (filters?.verification_state && filters.verification_state !== "all") {
    params.set("verification_state", filters.verification_state);
  }
  if (filters?.review_status && filters.review_status !== "all") {
    params.set("review_status", filters.review_status);
  }

  const queryString = params.toString();
  const url = `${API_BASE_URL}/api/cards${queryString ? `?${queryString}` : ""}`;

  const res = await fetch(url, {
    cache: "no-store",
  });

  if (!res.ok) {
    throw new Error(`Failed to fetch cards: ${res.statusText}`);
  }

  return res.json();
}

export async function fetchCard(id: string): Promise<InsightCard> {
  const res = await fetch(`${API_BASE_URL}/api/cards/${id}`, {
    cache: "no-store",
  });

  if (!res.ok) {
    throw new Error(`Failed to fetch card ${id}: ${res.statusText}`);
  }

  return res.json();
}

export async function recordReview(
  id: string,
  status: ReviewStatus,
  notes?: string
): Promise<InsightCard> {
  const res = await fetch(`${API_BASE_URL}/api/cards/${id}/review`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
    },
    body: JSON.stringify({ status, notes }),
  });

  if (!res.ok) {
    throw new Error(`Failed to update review for card ${id}: ${res.statusText}`);
  }

  return res.json();
}

export async function fetchHealth(): Promise<HealthStatus> {
  const res = await fetch(`${API_BASE_URL}/health`, {
    cache: "no-store",
  });

  if (!res.ok) {
    throw new Error("Failed to reach API health endpoint");
  }

  return res.json();
}
