"use client";

import React, { useState } from "react";
import { InsightCard as InsightCardType, ReviewStatus } from "@/types/card";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { buildPrimarySourceUrl } from "@/lib/citation";
import {
  CheckCircle2,
  AlertTriangle,
  XCircle,
  ExternalLink,
  ChevronDown,
  ChevronUp,
  BarChart3,
  HelpCircle,
  Check,
  X,
  Sparkles,
} from "lucide-react";

interface InsightCardProps {
  card: InsightCardType;
  onReview: (cardId: string, status: ReviewStatus, notes?: string) => Promise<void>;
}

const SOURCE_LABELS: Record<string, string> = {
  kff: "KFF",
  cms: "CMS",
  medpac: "MedPAC",
  cdc: "CDC",
};

function getSourceLabel(sourceId?: string | null): string | null {
  if (!sourceId) return null;
  const prefix = sourceId.split(/[-_]/)[0].toLowerCase();
  return SOURCE_LABELS[prefix] ?? sourceId;
}

export function InsightCard({ card, onReview }: InsightCardProps) {
  const [expanded, setExpanded] = useState(false);
  const [isSubmitting, setIsSubmitting] = useState(false);

  const handleDecision = async (status: ReviewStatus) => {
    setIsSubmitting(true);
    try {
      await onReview(card.id, status);
    } finally {
      setIsSubmitting(false);
    }
  };

  const getTierBadge = () => {
    switch (card.verification_state) {
      case "all_verified":
        return (
          <Badge variant="all_verified" className="flex items-center gap-1">
            <CheckCircle2 className="w-3.5 h-3.5" />
            <span>All Verified (100% Grounded)</span>
          </Badge>
        );
      case "mixed":
        return (
          <Badge variant="mixed" className="flex items-center gap-1">
            <AlertTriangle className="w-3.5 h-3.5" />
            <span>Mixed Provenance</span>
          </Badge>
        );
      case "none_verified":
        return (
          <Badge variant="none_verified" className="flex items-center gap-1">
            <XCircle className="w-3.5 h-3.5" />
            <span>Unverified Claims</span>
          </Badge>
        );
    }
  };

  const getConfidenceBadge = () => {
    switch (card.confidence) {
      case "high":
        return <Badge variant="confidence_high">High Confidence</Badge>;
      case "medium":
        return <Badge variant="confidence_medium">Medium Confidence</Badge>;
      case "low":
        return <Badge variant="confidence_low">Low Confidence</Badge>;
    }
  };

  const reviewStatus = card.review?.status || "pending";

  return (
    <article className="group flex flex-col justify-between rounded-2xl border border-zinc-800/80 bg-zinc-900/40 hover:border-zinc-700/90 transition-all duration-200 backdrop-blur-sm shadow-sm hover:shadow-xl hover:shadow-black/30 overflow-hidden">
      {/* Top Header & Status Badges */}
      <div className="p-5 sm:p-6 pb-4">
        <div className="flex flex-wrap items-center justify-between gap-2 mb-3.5">
          <div className="flex flex-wrap items-center gap-2">
            {getTierBadge()}
            {getConfidenceBadge()}
          </div>

          {/* Review Decision Status Pill */}
          <div>
            {reviewStatus === "accepted" && (
              <Badge variant="accepted" className="flex items-center gap-1">
                <Check className="w-3.5 h-3.5 text-emerald-100 stroke-[2.5]" />
                <span>Accepted</span>
              </Badge>
            )}
            {reviewStatus === "rejected" && (
              <Badge variant="rejected" className="flex items-center gap-1">
                <X className="w-3.5 h-3.5 text-rose-100 stroke-[2.5]" />
                <span>Rejected</span>
              </Badge>
            )}
            {reviewStatus === "pending" && (
              <Badge variant="pending">Pending Review</Badge>
            )}
          </div>
        </div>

        {/* Title */}
        <h3 className="font-sans text-lg sm:text-xl font-semibold leading-snug tracking-tight text-zinc-100 group-hover:text-white mb-3 transition-colors">
          {card.title}
        </h3>

        {/* Summary Description with Justified Alignment */}
        <p className="text-sm text-justify leading-relaxed text-zinc-300 mb-4">
          {card.summary}
        </p>

        {/* Suggested Visual cue if present */}
        {card.suggested_visual && (
          <div className="flex items-start gap-2.5 bg-zinc-950/60 border border-zinc-800/80 rounded-xl p-3 text-xs text-zinc-300 mb-4">
            <BarChart3 className="w-4 h-4 text-indigo-400 shrink-0 mt-0.5" />
            <div>
              <span className="font-semibold text-zinc-200">
                Suggested Visual:{" "}
              </span>
              <span className="text-zinc-400">{card.suggested_visual}</span>
            </div>
          </div>
        )}

        {/* Open Questions Callout if present */}
        {card.open_questions && card.open_questions.length > 0 && (
          <div className="bg-amber-500/5 border border-amber-500/20 rounded-xl p-3.5 text-xs mb-4">
            <div className="flex items-center gap-1.5 font-semibold text-amber-300 mb-2">
              <HelpCircle className="w-3.5 h-3.5 text-amber-400 shrink-0" />
              <span>Review Questions ({card.open_questions.length})</span>
            </div>
            <ul className="space-y-1.5 pl-4 list-disc text-amber-200/80 text-justify">
              {card.open_questions.map((q, idx) => (
                <li key={idx}>{q}</li>
              ))}
            </ul>
          </div>
        )}

        {/* Toggle Claim Provenance Accordion */}
        <button
          type="button"
          onClick={() => setExpanded(!expanded)}
          className="w-full flex items-center justify-between py-2.5 text-xs font-medium text-zinc-400 hover:text-zinc-200 border-t border-zinc-800/70 transition-colors cursor-pointer"
        >
          <span className="flex items-center gap-1.5">
            <Sparkles className="w-3.5 h-3.5 text-zinc-500" />
            <span>
              {expanded ? "Hide" : "Inspect"} Evidence Claims ({card.claims.length})
            </span>
          </span>
          {expanded ? (
            <ChevronUp className="w-4 h-4 text-zinc-400" />
          ) : (
            <ChevronDown className="w-4 h-4 text-zinc-400" />
          )}
        </button>

        {/* Expandable Claims list */}
        {expanded && (
          <div className="mt-3 space-y-3 pt-2">
            {card.claims.map((claim, idx) => (
              <div
                key={claim.claim_id || idx}
                className={`p-3.5 rounded-xl border text-xs leading-relaxed transition-colors ${
                  claim.verified
                    ? "bg-emerald-950/20 border-emerald-500/20 text-zinc-200"
                    : "bg-rose-950/20 border-rose-500/20 text-zinc-200"
                }`}
              >
                <div className="flex items-start justify-between gap-2 mb-2">
                  <div className="flex items-center gap-1.5">
                    {claim.verified ? (
                      <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-md text-[11px] font-medium bg-emerald-500/20 text-emerald-300 border border-emerald-500/30">
                        <CheckCircle2 className="w-3 h-3" />
                        Verified
                      </span>
                    ) : (
                      <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-md text-[11px] font-medium bg-rose-500/20 text-rose-300 border border-rose-500/30">
                        <AlertTriangle className="w-3 h-3" />
                        Unverified
                      </span>
                    )}
                    {getSourceLabel(claim.source_id) && (
                      <Badge variant="pill">{getSourceLabel(claim.source_id)}</Badge>
                    )}
                  </div>

                  {claim.source_locator && (
                    <span className="text-[11px] text-zinc-400 font-mono bg-zinc-900/80 px-2 py-0.5 rounded border border-zinc-800">
                      {claim.source_locator}
                    </span>
                  )}
                </div>

                <p className="text-zinc-200 text-justify mb-2">
                  &ldquo;{claim.text}&rdquo;
                </p>

                {claim.verification_method && (
                  <p className="text-[11px] text-zinc-400 italic mb-2">
                    Verification Note: {claim.verification_method}
                  </p>
                )}

                {(() => {
                  const primarySourceUrl = buildPrimarySourceUrl(claim);
                  if (!primarySourceUrl) return null;

                  return (
                    <a
                      href={primarySourceUrl}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="inline-flex items-center gap-1 text-[11px] text-sky-400 hover:text-sky-300 hover:underline"
                    >
                      <span>View primary source citation</span>
                      <ExternalLink className="w-3 h-3" />
                    </a>
                  );
                })()}
              </div>
            ))}
          </div>
        )}
      </div>

      {/* Footer: Human Review Actions */}
      <div className="bg-zinc-950/60 p-4 border-t border-zinc-800/80 flex items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <Button
            size="sm"
            variant={reviewStatus === "accepted" ? "accept" : "outline"}
            disabled={isSubmitting}
            onClick={() => handleDecision("accepted")}
            className={`text-xs h-8 ${
              reviewStatus !== "accepted"
                ? "hover:border-emerald-500/50 hover:bg-emerald-950/30"
                : ""
            }`}
          >
            <Check className="w-3.5 h-3.5 mr-1 text-emerald-400 stroke-[2.5]" />
            Accept
          </Button>

          <Button
            size="sm"
            variant={reviewStatus === "rejected" ? "reject" : "outline"}
            disabled={isSubmitting}
            onClick={() => handleDecision("rejected")}
            className={`text-xs h-8 ${
              reviewStatus !== "rejected"
                ? "hover:border-rose-500/50 hover:bg-rose-950/30"
                : ""
            }`}
          >
            <X className="w-3.5 h-3.5 mr-1 text-rose-400 stroke-[2.5]" />
            Reject
          </Button>
        </div>

        <div className="text-[11px] text-zinc-500 font-mono">
          ID: {card.id}
        </div>
      </div>
    </article>
  );
}
