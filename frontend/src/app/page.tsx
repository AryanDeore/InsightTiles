"use client";

import React, { useEffect, useState, useMemo } from "react";
import { InsightCard as InsightCardType, ReviewStatus } from "@/types/card";
import { fetchCards, recordReview } from "@/lib/api";
import { InsightCard } from "@/components/InsightCard";
import { ReviewStats } from "@/components/ReviewStats";
import { FilterBar } from "@/components/FilterBar";
import {
  RotateCw,
  Layers,
  Sparkles,
  AlertCircle,
  ExternalLink,
} from "lucide-react";
import { Button } from "@/components/ui/button";

// Fallback seed cards for demonstration if backend is not yet started
const SEED_CARDS: InsightCardType[] = [
  {
    id: "part-b-premium-share-of-income",
    title:
      "A meaningful slice of Part B enrollees spend over a tenth of their income on premiums alone",
    summary:
      "Millions of Medicare beneficiaries pay more than 10% of per-capita income just for Part B premiums, before any care is delivered. That is a fixed cost that lands hardest on the lowest-income enrollees.",
    confidence: "medium",
    verification_state: "mixed",
    suggested_visual:
      "Share of enrollees above the 10%-of-income threshold, by income decile",
    open_questions: [
      "Is the year-over-year trend claim supported anywhere, or should it be cut?",
      "Does 'per-capita income' here mean household or individual?",
    ],
    sources: [
      "https://www.kff.org/medicare/key-facts-about-health-care-affordability-for-people-with-medicare/",
    ],
    generated_at: "2026-08-21T12:00:00Z",
    claims: [
      {
        claim_id: "c1",
        text: "More than 7 million Part B enrollees spent over 10% of per-capita income on Part B premiums in 2024.",
        source_url:
          "https://www.kff.org/medicare/key-facts-about-health-care-affordability-for-people-with-medicare/",
        source_locator: "Section: Premium burden",
        verified: true,
        verification_method: "Exact figure located in fetched page text",
        evidence_ids: ["kff-afford-01"],
      },
      {
        claim_id: "c2",
        text: "This burden has grown every year since 2019.",
        source_url:
          "https://www.kff.org/medicare/key-facts-about-health-care-affordability-for-people-with-medicare/",
        source_locator: "Section: Spending trends",
        verified: false,
        verification_method:
          "Model asserted a trend the source does not state; retained at low confidence for reviewer check",
        evidence_ids: ["kff-afford-02"],
      },
    ],
  },
  {
    id: "medpac-nursing-home-spending",
    title:
      "Medicare nursing care facility share remains significantly lower than Medicaid",
    summary:
      "Medicare pays strictly for skilled nursing and rehabilitation services rather than long-term custodial care. As a result, Medicaid shoulders the dominant share of nursing facility expenditures.",
    confidence: "high",
    verification_state: "all_verified",
    suggested_visual: "Dual-bar comparison of Medicare vs Medicaid spending in SNFs",
    open_questions: [],
    sources: [
      "https://www.medpac.gov/wp-content/uploads/2026/07/July2026_MedPAC_DataBook_SEC.pdf",
    ],
    generated_at: "2026-08-21T12:00:00Z",
    claims: [
      {
        claim_id: "c3",
        text: "Medicare covers nursing care solely for beneficiaries requiring skilled nursing or post-acute rehab.",
        source_url:
          "https://www.medpac.gov/wp-content/uploads/2026/07/July2026_MedPAC_DataBook_SEC.pdf",
        source_locator: "Chart 1-2, Page 24",
        verified: true,
        verification_method: "Exact text match in MedPAC Section 1 data",
        evidence_ids: ["medpac-chart-1-2"],
      },
    ],
  },
  {
    id: "cdc-older-adults-hypertension",
    title:
      "Hypertension prevalence in adults aged 65 and over exceeds 70 percent nationally",
    summary:
      "Cardiovascular conditions remain the leading chronic burden among older Americans, with over 70% of older adults diagnosed with hypertension.",
    confidence: "high",
    verification_state: "all_verified",
    suggested_visual: "Prevalence breakdown of chronic conditions for age 65+",
    open_questions: [],
    sources: ["https://www.cdc.gov/nchs/fastats/older-american-health.htm"],
    generated_at: "2026-08-21T12:00:00Z",
    claims: [
      {
        claim_id: "c4",
        text: "More than 70 percent of adults aged 65 and older have diagnosed hypertension.",
        source_url: "https://www.cdc.gov/nchs/fastats/older-american-health.htm",
        source_locator: "Table: FastStats Older Persons Health",
        verified: true,
        verification_method: "Verified against CDC FastStats tables",
        evidence_ids: ["cdc-faststats-01"],
      },
    ],
  },
];

export default function HomePage() {
  const [cards, setCards] = useState<InsightCardType[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [selectedTier, setSelectedTier] = useState("all");
  const [selectedStatus, setSelectedStatus] = useState("all");
  const [searchQuery, setSearchQuery] = useState("");

  const loadCards = async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await fetchCards();
      setCards(data.length > 0 ? data : SEED_CARDS);
    } catch (err) {
      console.warn("Backend API unavailable, displaying seed cards:", err);
      setCards(SEED_CARDS);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadCards();
  }, []);

  const handleReview = async (
    cardId: string,
    status: ReviewStatus,
    notes?: string
  ) => {
    // Optimistic UI update
    setCards((prev) =>
      prev.map((c) => {
        if (c.id === cardId) {
          return {
            ...c,
            review: {
              card_id: cardId,
              status,
              notes: notes || null,
              decided_at: new Date().toISOString(),
            },
          };
        }
        return c;
      })
    );

    try {
      await recordReview(cardId, status, notes);
    } catch (err) {
      console.error("Failed to sync review decision to server:", err);
    }
  };

  // Filtered and searched cards
  const filteredCards = useMemo(() => {
    return cards.filter((card) => {
      // Tier filter
      if (selectedTier !== "all" && card.verification_state !== selectedTier) {
        return false;
      }

      // Review status filter
      const cardReviewStatus = card.review?.status || "pending";
      if (selectedStatus !== "all" && cardReviewStatus !== selectedStatus) {
        return false;
      }

      // Search query
      if (searchQuery.trim()) {
        const query = searchQuery.toLowerCase();
        const matchesTitle = card.title.toLowerCase().includes(query);
        const matchesSummary = card.summary.toLowerCase().includes(query);
        const matchesClaims = card.claims.some((c) =>
          c.text.toLowerCase().includes(query)
        );
        if (!matchesTitle && !matchesSummary && !matchesClaims) {
          return false;
        }
      }

      return true;
    });
  }, [cards, selectedTier, selectedStatus, searchQuery]);

  return (
    <main className="min-h-screen bg-neutral-50/50 dark:bg-neutral-950 text-neutral-900 dark:text-neutral-100">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-10">
        {/* Editorial Masthead Header */}
        <header className="border-b border-neutral-200 dark:border-neutral-800 pb-8 mb-8">
          <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-4">
            <div>
              <div className="flex items-center gap-2 mb-2">
                <span className="px-2.5 py-0.5 rounded-full text-xs font-semibold bg-neutral-900 text-white dark:bg-neutral-100 dark:text-neutral-900">
                  InsightTiles Reviewer
                </span>
                <span className="text-xs text-neutral-500 font-mono">
                  v0.1.0-alpha
                </span>
              </div>
              <h1 className="font-serif text-3xl sm:text-4xl font-extrabold tracking-tight text-neutral-900 dark:text-neutral-50">
                Healthcare Cost & Aging Intelligence
              </h1>
              <p className="mt-2 text-sm text-neutral-600 dark:text-neutral-400 max-w-3xl">
                AI-synthesized candidate insights grounded in verified public reporting from KFF, MedPAC, and CDC. Review claims, inspect exact evidence citations, and decide whether to accept or reject candidates.
              </p>
            </div>

            <div className="flex items-center gap-3">
              <Button
                variant="outline"
                size="sm"
                onClick={loadCards}
                className="text-xs"
              >
                <RotateCw className="w-3.5 h-3.5 mr-1.5" />
                Reload Feed
              </Button>
            </div>
          </div>
        </header>

        {/* Aggregate Stats */}
        <ReviewStats cards={cards} />

        {/* Filter and Search Bar */}
        <FilterBar
          selectedTier={selectedTier}
          onSelectTier={setSelectedTier}
          selectedStatus={selectedStatus}
          onSelectStatus={setSelectedStatus}
          searchQuery={searchQuery}
          onSearchChange={setSearchQuery}
        />

        {/* Feed / Cards Grid */}
        {loading ? (
          <div className="flex flex-col items-center justify-center py-20 text-neutral-400 space-y-3">
            <RotateCw className="w-8 h-8 animate-spin text-neutral-500" />
            <p className="text-sm">Loading candidate insight cards...</p>
          </div>
        ) : filteredCards.length === 0 ? (
          <div className="bg-white dark:bg-neutral-900 border border-neutral-200 dark:border-neutral-800 rounded-xl p-12 text-center max-w-lg mx-auto">
            <Layers className="w-10 h-10 text-neutral-400 mx-auto mb-3" />
            <h4 className="text-base font-semibold text-neutral-800 dark:text-neutral-200 mb-1">
              No matching insights found
            </h4>
            <p className="text-xs text-neutral-500 mb-4">
              Try adjusting your verification tier, review status filter, or search keywords.
            </p>
            <Button
              variant="outline"
              size="sm"
              onClick={() => {
                setSelectedTier("all");
                setSelectedStatus("all");
                setSearchQuery("");
              }}
              className="text-xs"
            >
              Reset Filters
            </Button>
          </div>
        ) : (
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            {filteredCards.map((card) => (
              <InsightCard key={card.id} card={card} onReview={handleReview} />
            ))}
          </div>
        )}

        {/* Footer */}
        <footer className="mt-16 pt-8 border-t border-neutral-200 dark:border-neutral-800 text-center text-xs text-neutral-500">
          <p>
            InsightTiles — Provenance-backed insight discovery for healthcare cost research.
          </p>
        </footer>
      </div>
    </main>
  );
}
