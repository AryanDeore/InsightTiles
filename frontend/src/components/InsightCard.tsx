"use client";

import React, { useState } from "react";
import { InsightCard as InsightCardType, ReviewStatus } from "@/types/card";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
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
  MessageSquare,
  Sparkles,
} from "lucide-react";

interface InsightCardProps {
  card: InsightCardType;
  onReview: (cardId: string, status: ReviewStatus, notes?: string) => Promise<void>;
}

export function InsightCard({ card, onReview }: InsightCardProps) {
  const [expanded, setExpanded] = useState(false);
  const [showNotesInput, setShowNotesInput] = useState(false);
  const [notes, setNotes] = useState(card.review?.notes || "");
  const [isSubmitting, setIsSubmitting] = useState(false);

  const handleDecision = async (status: ReviewStatus) => {
    setIsSubmitting(true);
    try {
      await onReview(card.id, status, notes.trim() || undefined);
      setShowNotesInput(false);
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
    <article className="flex flex-col justify-between bg-white dark:bg-neutral-900 border border-neutral-200 dark:border-neutral-800 rounded-xl shadow-sm hover:shadow-md transition-shadow overflow-hidden">
      {/* Top Header & Status Badges */}
      <div className="p-6 pb-4">
        <div className="flex flex-wrap items-center justify-between gap-2 mb-3">
          <div className="flex flex-wrap items-center gap-2">
            {getTierBadge()}
            {getConfidenceBadge()}
          </div>

          {/* Review Decision Status Pill */}
          <div>
            {reviewStatus === "accepted" && (
              <Badge variant="accepted" className="flex items-center gap-1">
                <Check className="w-3 h-3" />
                <span>Accepted</span>
              </Badge>
            )}
            {reviewStatus === "rejected" && (
              <Badge variant="rejected" className="flex items-center gap-1">
                <X className="w-3 h-3" />
                <span>Rejected</span>
              </Badge>
            )}
            {reviewStatus === "pending" && (
              <Badge variant="pending">Pending Review</Badge>
            )}
          </div>
        </div>

        {/* Title */}
        <h3 className="font-serif text-lg sm:text-xl font-bold leading-snug tracking-tight text-neutral-900 dark:text-neutral-50 mb-3">
          {card.title}
        </h3>

        {/* Summary */}
        <p className="text-sm leading-relaxed text-neutral-600 dark:text-neutral-300 mb-4">
          {card.summary}
        </p>

        {/* Suggested Visual cue if present */}
        {card.suggested_visual && (
          <div className="flex items-start gap-2 bg-neutral-50 dark:bg-neutral-800/60 border border-neutral-200/70 dark:border-neutral-700/60 rounded-lg p-2.5 text-xs text-neutral-700 dark:text-neutral-300 mb-4">
            <BarChart3 className="w-4 h-4 text-indigo-500 shrink-0 mt-0.5" />
            <div>
              <span className="font-semibold text-neutral-900 dark:text-neutral-100">
                Suggested Visual:{" "}
              </span>
              <span>{card.suggested_visual}</span>
            </div>
          </div>
        )}

        {/* Open Questions Callout if present */}
        {card.open_questions && card.open_questions.length > 0 && (
          <div className="bg-amber-50/70 dark:bg-amber-950/20 border border-amber-200/80 dark:border-amber-800/40 rounded-lg p-3 text-xs mb-4">
            <div className="flex items-center gap-1.5 font-semibold text-amber-900 dark:text-amber-200 mb-1.5">
              <HelpCircle className="w-3.5 h-3.5 text-amber-600 dark:text-amber-400" />
              <span>Reviewer Open Questions ({card.open_questions.length})</span>
            </div>
            <ul className="space-y-1 pl-4 list-disc text-amber-800 dark:text-amber-300/90">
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
          className="w-full flex items-center justify-between py-2 text-xs font-medium text-neutral-500 hover:text-neutral-800 dark:hover:text-neutral-200 border-t border-neutral-100 dark:border-neutral-800 transition-colors"
        >
          <span className="flex items-center gap-1.5">
            <Sparkles className="w-3.5 h-3.5 text-neutral-400" />
            <span>
              {expanded ? "Hide" : "Show"} Evidence Claims ({card.claims.length})
            </span>
          </span>
          {expanded ? (
            <ChevronUp className="w-4 h-4" />
          ) : (
            <ChevronDown className="w-4 h-4" />
          )}
        </button>

        {/* Expandable Claims list */}
        {expanded && (
          <div className="mt-3 space-y-3 pt-2">
            {card.claims.map((claim, idx) => (
              <div
                key={claim.claim_id || idx}
                className={`p-3 rounded-lg border text-xs leading-normal transition-colors ${
                  claim.verified
                    ? "bg-emerald-50/40 dark:bg-emerald-950/15 border-emerald-200/70 dark:border-emerald-900/40"
                    : "bg-rose-50/40 dark:bg-rose-950/15 border-rose-200/70 dark:border-rose-900/40"
                }`}
              >
                <div className="flex items-start justify-between gap-2 mb-1.5">
                  <div className="flex items-center gap-1.5">
                    {claim.verified ? (
                      <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded text-[11px] font-semibold bg-emerald-100 dark:bg-emerald-900/60 text-emerald-800 dark:text-emerald-300">
                        <CheckCircle2 className="w-3 h-3" />
                        Verified
                      </span>
                    ) : (
                      <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded text-[11px] font-semibold bg-rose-100 dark:bg-rose-900/60 text-rose-800 dark:text-rose-300">
                        <AlertTriangle className="w-3 h-3" />
                        Unverified
                      </span>
                    )}
                  </div>

                  {claim.source_locator && (
                    <span className="text-[11px] text-neutral-500 font-mono">
                      {claim.source_locator}
                    </span>
                  )}
                </div>

                <p className="font-medium text-neutral-800 dark:text-neutral-200 mb-1.5">
                  &ldquo;{claim.text}&rdquo;
                </p>

                {claim.verification_method && (
                  <p className="text-[11px] text-neutral-500 dark:text-neutral-400 italic mb-1.5">
                    Note: {claim.verification_method}
                  </p>
                )}

                {claim.source_url && (
                  <a
                    href={claim.source_url}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="inline-flex items-center gap-1 text-[11px] text-indigo-600 dark:text-indigo-400 hover:underline"
                  >
                    <span>View primary source citation</span>
                    <ExternalLink className="w-3 h-3" />
                  </a>
                )}
              </div>
            ))}
          </div>
        )}
      </div>

      {/* Footer: Human Review Actions */}
      <div className="bg-neutral-50 dark:bg-neutral-800/40 p-4 border-t border-neutral-200/80 dark:border-neutral-800 flex flex-col gap-3">
        {showNotesInput && (
          <div className="space-y-2">
            <textarea
              value={notes}
              onChange={(e) => setNotes(e.target.value)}
              placeholder="Optional reviewer notes / feedback for this card..."
              rows={2}
              className="w-full p-2.5 text-xs bg-white dark:bg-neutral-900 border border-neutral-300 dark:border-neutral-700 rounded-md focus:outline-none focus:ring-1 focus:ring-neutral-800"
            />
          </div>
        )}

        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <Button
              size="sm"
              variant={reviewStatus === "accepted" ? "accept" : "outline"}
              disabled={isSubmitting}
              onClick={() => handleDecision("accepted")}
              className="text-xs h-8"
            >
              <Check className="w-3.5 h-3.5 mr-1" />
              Accept
            </Button>

            <Button
              size="sm"
              variant={reviewStatus === "rejected" ? "reject" : "outline"}
              disabled={isSubmitting}
              onClick={() => handleDecision("rejected")}
              className="text-xs h-8"
            >
              <X className="w-3.5 h-3.5 mr-1" />
              Reject
            </Button>

            <Button
              size="sm"
              variant="ghost"
              onClick={() => setShowNotesInput(!showNotesInput)}
              className="text-xs h-8 text-neutral-500"
            >
              <MessageSquare className="w-3.5 h-3.5 mr-1" />
              {showNotesInput ? "Hide note" : "Add note"}
            </Button>
          </div>

          <div className="text-[11px] text-neutral-400 font-mono">
            ID: {card.id}
          </div>
        </div>

        {card.review?.notes && !showNotesInput && (
          <div className="text-xs text-neutral-600 dark:text-neutral-400 italic bg-white dark:bg-neutral-900 p-2 rounded border border-neutral-200 dark:border-neutral-800">
            Reviewer note: &ldquo;{card.review.notes}&rdquo;
          </div>
        )}
      </div>
    </article>
  );
}
