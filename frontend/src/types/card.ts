export type Confidence = "high" | "medium" | "low";
export type VerificationState = "all_verified" | "mixed" | "none_verified";
export type ReviewStatus = "pending" | "accepted" | "rejected";

export interface ClaimValue {
  value: number;
  unit: string;
  year?: number | null;
}

export interface Claim {
  claim_id: string;
  text: string;
  citation_text?: string | null;
  source_url?: string | null;
  source_locator?: string | null;
  source_id?: string | null;
  verified: boolean;
  verification_method?: string | null;
  evidence_ids: string[];
  values?: ClaimValue[];
}

export interface ReviewDecision {
  card_id: string;
  status: ReviewStatus;
  notes?: string | null;
  decided_at: string;
}

export interface InsightCard {
  id: string;
  title: string;
  summary: string;
  claims: Claim[];
  sources: string[];
  suggested_visual?: string | null;
  confidence: Confidence;
  open_questions: string[];
  generated_at: string;
  verification_state: VerificationState;
  review?: ReviewDecision | null;
}

export interface EvidenceRecord {
  evidence_id: string;
  source_id: string;
  url?: string | null;
  locator?: string | null;
  exact_text: string;
  topics: string[];
}

export interface HealthStatus {
  status: string;
  version: string;
  cards_count: number;
}
