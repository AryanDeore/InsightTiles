"use client";

import React from "react";
import { Search, X, SlidersHorizontal, Filter, Globe } from "lucide-react";

interface FilterBarProps {
  selectedTier: string;
  onSelectTier: (tier: string) => void;
  selectedStatus: string;
  onSelectStatus: (status: string) => void;
  selectedSource: string;
  onSelectSource: (source: string) => void;
  searchQuery: string;
  onSearchChange: (query: string) => void;
}

export function FilterBar({
  selectedTier,
  onSelectTier,
  selectedStatus,
  onSelectStatus,
  selectedSource,
  onSelectSource,
  searchQuery,
  onSearchChange,
}: FilterBarProps) {
  const tiers = [
    { id: "all", label: "All Tiers" },
    { id: "all_verified", label: "All Verified" },
    { id: "mixed", label: "Mixed" },
    { id: "none_verified", label: "Unverified" },
  ];

  const sources = [
    { id: "all", label: "All Sources" },
    { id: "kff", label: "KFF" },
    { id: "cdc", label: "CDC" },
    { id: "medpac", label: "MedPAC" },
  ];

  const statuses = [
    { id: "all", label: "All Status" },
    { id: "pending", label: "Pending" },
    { id: "accepted", label: "Accepted" },
    { id: "rejected", label: "Rejected" },
  ];

  return (
    <div className="rounded-2xl border border-zinc-800/80 bg-zinc-900/40 p-4 mb-8 backdrop-blur-sm shadow-sm space-y-3.5">
      {/* Search and Tier Row */}
      <div className="flex flex-col md:flex-row gap-3 items-stretch md:items-center justify-between">
        {/* Search Bar */}
        <div className="relative flex-1 max-w-lg">
          <Search className="absolute left-3.5 top-1/2 -translate-y-1/2 w-4 h-4 text-zinc-400" />
          <input
            type="text"
            value={searchQuery}
            onChange={(e) => onSearchChange(e.target.value)}
            placeholder="Search insights, claims, or citations..."
            className="w-full pl-10 pr-9 py-2 text-xs bg-zinc-950/60 border border-zinc-800 rounded-xl text-zinc-100 placeholder-zinc-500 focus:outline-none focus:border-zinc-600 focus:ring-1 focus:ring-zinc-600 transition-colors"
          />
          {searchQuery && (
            <button
              type="button"
              onClick={() => onSearchChange("")}
              className="absolute right-3 top-1/2 -translate-y-1/2 text-zinc-500 hover:text-zinc-300 transition-colors cursor-pointer"
            >
              <X className="w-3.5 h-3.5" />
            </button>
          )}
        </div>

        {/* Verification Tier Filter */}
        <div className="flex items-center gap-1.5 overflow-x-auto pb-1 md:pb-0">
          <span className="text-xs font-medium text-zinc-400 mr-1 flex items-center gap-1 shrink-0">
            <SlidersHorizontal className="w-3.5 h-3.5" /> Tier:
          </span>
          <div className="inline-flex bg-zinc-950/60 p-1 rounded-xl border border-zinc-800/80 gap-1">
            {tiers.map((t) => (
              <button
                key={t.id}
                type="button"
                onClick={() => onSelectTier(t.id)}
                className={`px-3 py-1 rounded-lg text-xs font-medium transition-all duration-150 whitespace-nowrap cursor-pointer ${
                  selectedTier === t.id
                    ? "bg-zinc-800 text-white shadow-xs"
                    : "text-zinc-400 hover:text-zinc-200 hover:bg-zinc-900/60"
                }`}
              >
                {t.label}
              </button>
            ))}
          </div>
        </div>
      </div>

      {/* Source and Status Row */}
      <div className="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-3 pt-3 border-t border-zinc-800/60">
        {/* Source Filter */}
        <div className="flex items-center gap-1.5 overflow-x-auto">
          <span className="text-xs font-medium text-zinc-400 mr-1 flex items-center gap-1 shrink-0">
            <Globe className="w-3.5 h-3.5" /> Source:
          </span>
          <div className="inline-flex bg-zinc-950/60 p-1 rounded-xl border border-zinc-800/80 gap-1">
            {sources.map((src) => (
              <button
                key={src.id}
                type="button"
                onClick={() => onSelectSource(src.id)}
                className={`px-3 py-1 rounded-lg text-xs font-medium transition-all duration-150 whitespace-nowrap cursor-pointer ${
                  selectedSource === src.id
                    ? "bg-zinc-800 text-white shadow-xs"
                    : "text-zinc-400 hover:text-zinc-200 hover:bg-zinc-900/60"
                }`}
              >
                {src.label}
              </button>
            ))}
          </div>
        </div>

        {/* Review Status Filter */}
        <div className="flex items-center gap-1.5 overflow-x-auto">
          <span className="text-xs font-medium text-zinc-400 mr-1 flex items-center gap-1 shrink-0">
            <Filter className="w-3.5 h-3.5" /> Review:
          </span>
          <div className="inline-flex bg-zinc-950/60 p-1 rounded-xl border border-zinc-800/80 gap-1">
            {statuses.map((s) => (
              <button
                key={s.id}
                type="button"
                onClick={() => onSelectStatus(s.id)}
                className={`px-3 py-1 rounded-lg text-xs font-medium transition-all duration-150 whitespace-nowrap cursor-pointer ${
                  selectedStatus === s.id
                    ? "bg-zinc-800 text-white shadow-xs"
                    : "text-zinc-400 hover:text-zinc-200 hover:bg-zinc-900/60"
                }`}
              >
                {s.label}
              </button>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}
