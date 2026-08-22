import { Claim } from "@/types/card";
import { buildPrimarySourceUrl } from "@/lib/citation";

function clean(text: string): string {
  return text.replace(/\s+/g, " ").trim();
}

export function getCitationTrace(
  claim: Pick<Claim, "claim_id" | "text" | "citation_text" | "source_url" | "source_locator" | "evidence_ids">
) {
  const citationText = clean(claim.citation_text || "");
  const highlightText = citationText.length >= 20 ? citationText : clean(claim.text || "");

  return {
    claimId: claim.claim_id,
    evidenceIds: claim.evidence_ids,
    sourceUrl: claim.source_url ?? null,
    sourceLocator: claim.source_locator ?? null,
    claimText: claim.text,
    citationText: claim.citation_text ?? null,
    chosenHighlightText: highlightText,
    generatedUrl: buildPrimarySourceUrl(claim),
  };
}
