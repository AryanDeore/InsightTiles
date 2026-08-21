"use client";

import React from "react";
import { Search, SlidersHorizontal } from "lucide-react";

interface FilterBarProps {
  selectedTier: string;
  onSelectTier: (tier: string) => void;
  selectedStatus: string;
  onSelectStatus: (status: string) => void;
  searchQuery: string;
  onSearchChange: (query: string) => void;
}

export function FilterBar({
  selectedTier,
  onSelectTier,
  selectedStatus,
  onSelectStatus,
  searchQuery,
  onSearchChange,
}: FilterBarProps) {
  const tiers = [
    { id: "all", label: "All Tiers" },
    { id: "all_verified", label: "All Verified" },
    { id: "mixed", label: "Mixed" },
    { id: "none_verified", label: "Unverified" },
  ];

  const statuses = [
    { id: "all", label: "All Status" },
    { id: "pending", label: "Pending" },
    { id: "accepted", label: "Accepted" },
    { id: "rejected", label: "Rejected" },
  ];

  return (
    <div className="bg-white dark:bg-neutral-900 border border-neutral-200 dark:border-neutral-800 rounded-xl p-4 mb-8 shadow-sm space-y-4">
      <div className="flex flex-col sm:flex-row gap-3 items-stretch sm:items-center justify-between">
        {/* Search Bar */}
        <div className="relative flex-1 max-w-md">
          <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-neutral-400" />
          <input
            type="text"
            value={searchQuery}
            onChange={(e) => onSearchChange(e.target.value)}
            placeholder="Search insights, claims, topics..."
            className="w-full pl-9 pr-4 py-2 text-sm bg-neutral-50 dark:bg-neutral-800 border border-neutral-200 dark:border-neutral-700 rounded-lg text-neutral-900 dark:text-neutral-100 placeholder-neutral-400 focus:outline-none focus:ring-2 focus:ring-neutral-950 dark:focus:ring-neutral-300"
          />
        </div>

        {/* Verification Tier Pills */}
        <div className="flex items-center gap-1.5 overflow-x-auto pb-1 sm:pb-0">
          <span className="text-xs font-semibold text-neutral-500 mr-1 flex items-center gap-1">
            <SlidersHorizontal className="w-3.5 h-3.5" /> Tier:
          </span>
          {tiers.map((t) => (
            <button
              key={t.id}
              onClick={() => onSelectTier(t.id)}
              className={`px-3 py-1.5 rounded-lg text-xs font-medium transition-colors whitespace-nowrap ${
                selectedTier === t.id
                  ? "bg-neutral-900 text-white dark:bg-neutral-100 dark:text-neutral-900 shadow-xs"
                  : "bg-neutral-100 dark:bg-neutral-800 text-neutral-600 dark:text-neutral-300 hover:bg-neutral-200 dark:hover:bg-neutral-700"
              }`}
            >
              {t.label}
            </button>
          ))}
        </div>
      </div>

      {/* Review Decision Pills */}
      <div className="flex items-center gap-1.5 pt-2 border-t border-neutral-100 dark:border-neutral-800 overflow-x-auto">
        <span className="text-xs font-semibold text-neutral-500 mr-1">
          Review Status:
        </span>
        {statuses.map((s) => (
          <button
            key={s.id}
            onClick={() => onSelectStatus(s.id)}
            className={`px-3 py-1 rounded-md text-xs font-medium transition-colors whitespace-nowrap ${
              selectedStatus === s.id
                ? "bg-indigo-600 text-white shadow-xs"
                : "bg-neutral-100 dark:bg-neutral-800 text-neutral-600 dark:text-neutral-300 hover:bg-neutral-200 dark:hover:bg-neutral-700"
            }`}
          >
            {s.label}
          </button>
        ))}
      </div>
    </div>
  );
}
