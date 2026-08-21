"use client";

import React, { useEffect, useState, useMemo, useCallback } from "react";
import { InsightCard as InsightCardType, ReviewStatus } from "@/types/card";
import { fetchCards, recordReview } from "@/lib/api";
import { InsightCard } from "@/components/InsightCard";
import { ReviewStats } from "@/components/ReviewStats";
import { FilterBar } from "@/components/FilterBar";
import { Masonry } from "@/components/ui/responsive-masonry-layout";
import { RotateCw, Layers } from "lucide-react";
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
  const [selectedTier, setSelectedTier] = useState("all");
  const [selectedStatus, setSelectedStatus] = useState("all");
  const [selectedSource, setSelectedSource] = useState("all");
  const [searchQuery, setSearchQuery] = useState("");

  const loadCards = useCallback(async () => {
    setLoading(true);
    try {
      const data = await fetchCards();
      setCards(data.length > 0 ? data : SEED_CARDS);
    } catch (err) {
      console.warn("Backend API unavailable, displaying seed cards:", err);
      setCards(SEED_CARDS);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    let ignore = false;
    async function init() {
      try {
        const data = await fetchCards();
        if (!ignore) {
          setCards(data.length > 0 ? data : SEED_CARDS);
        }
      } catch (err) {
        console.warn("Backend API unavailable, displaying seed cards:", err);
        if (!ignore) {
          setCards(SEED_CARDS);
        }
      } finally {
        if (!ignore) {
          setLoading(false);
        }
      }
    }
    init();
    return () => {
      ignore = true;
    };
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

      // Source filter
      if (selectedSource !== "all") {
        const srcQuery = selectedSource.toLowerCase();
        const matchesSourceUrl = card.sources.some((src) =>
          src.toLowerCase().includes(srcQuery)
        );
        const matchesClaimSource = card.claims.some(
          (c) => c.source_url && c.source_url.toLowerCase().includes(srcQuery)
        );
        if (!matchesSourceUrl && !matchesClaimSource) {
          return false;
        }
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
  }, [cards, selectedTier, selectedStatus, selectedSource, searchQuery]);

  return (
    <main className="min-h-screen bg-[#09090b] text-zinc-100 font-sans">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8 sm:py-10">
        {/* Centered Top Header */}
        <header className="relative flex items-center justify-between pb-6 mb-8 border-b border-zinc-800/80">
          <div className="flex-1" />
          <h1 className="text-xl sm:text-2xl font-bold tracking-tight text-white text-center">
            InsightTiles
          </h1>
          <div className="flex-1 flex justify-end">
            <Button
              variant="outline"
              size="sm"
              onClick={loadCards}
              disabled={loading}
              className="text-xs cursor-pointer"
            >
              <RotateCw
                className={`w-3.5 h-3.5 mr-1.5 ${loading ? "animate-spin" : ""}`}
              />
              Reload Feed
            </Button>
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
          selectedSource={selectedSource}
          onSelectSource={setSelectedSource}
          searchQuery={searchQuery}
          onSearchChange={setSearchQuery}
        />

        {/* Feed with Responsive Masonry Grid */}
        {loading ? (
          <div className="flex flex-col items-center justify-center py-20 text-zinc-400 space-y-3">
            <RotateCw className="w-8 h-8 animate-spin text-zinc-500" />
            <p className="text-sm">Loading candidate insight cards...</p>
          </div>
        ) : filteredCards.length === 0 ? (
          <div className="rounded-2xl border border-zinc-800/80 bg-zinc-900/40 p-12 text-center max-w-lg mx-auto backdrop-blur-sm">
            <Layers className="w-10 h-10 text-zinc-500 mx-auto mb-3" />
            <h4 className="text-base font-semibold text-zinc-200 mb-1">
              No matching insights found
            </h4>
            <p className="text-xs text-zinc-400 mb-4">
              Try adjusting your verification tier, source, review status filter, or search keywords.
            </p>
            <Button
              variant="outline"
              size="sm"
              onClick={() => {
                setSelectedTier("all");
                setSelectedStatus("all");
                setSelectedSource("all");
                setSearchQuery("");
              }}
              className="text-xs cursor-pointer"
            >
              Reset Filters
            </Button>
          </div>
        ) : (
          <Masonry columns={{ 640: 1, 1024: 2 }} gap="gap-6">
            {filteredCards.map((card) => (
              <InsightCard key={card.id} card={card} onReview={handleReview} />
            ))}
          </Masonry>
        )}

        {/* Footer */}
        <footer className="mt-16 pt-8 border-t border-zinc-800/80 text-center text-xs text-zinc-400">
          <p>
            InsightTiles. Provenance-backed insight discovery for healthcare cost research.
          </p>
        </footer>
      </div>
    </main>
  );
}
