"use client";

import React from "react";
import { InsightCard } from "@/types/card";
import { CheckCircle2, AlertTriangle, XCircle, FileCheck, ThumbsUp, ThumbsDown, Clock } from "lucide-react";

interface ReviewStatsProps {
  cards: InsightCard[];
}

export function ReviewStats({ cards }: ReviewStatsProps) {
  const total = cards.length;
  const allVerified = cards.filter((c) => c.verification_state === "all_verified").length;
  const mixed = cards.filter((c) => c.verification_state === "mixed").length;
  const noneVerified = cards.filter((c) => c.verification_state === "none_verified").length;

  const accepted = cards.filter((c) => c.review?.status === "accepted").length;
  const rejected = cards.filter((c) => c.review?.status === "rejected").length;
  const pending = total - (accepted + rejected);

  return (
    <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-3 mb-8">
      <div className="bg-white dark:bg-neutral-900 border border-neutral-200 dark:border-neutral-800 rounded-lg p-3.5 flex flex-col justify-between">
        <div className="flex items-center justify-between text-neutral-500 text-xs font-medium mb-1">
          <span>Total Insights</span>
          <FileCheck className="w-4 h-4 text-neutral-400" />
        </div>
        <div className="text-2xl font-bold text-neutral-900 dark:text-neutral-50">{total}</div>
      </div>

      <div className="bg-emerald-50/60 dark:bg-emerald-950/20 border border-emerald-200/80 dark:border-emerald-800/50 rounded-lg p-3.5 flex flex-col justify-between">
        <div className="flex items-center justify-between text-emerald-800 dark:text-emerald-300 text-xs font-medium mb-1">
          <span>All Verified</span>
          <CheckCircle2 className="w-4 h-4 text-emerald-600 dark:text-emerald-400" />
        </div>
        <div className="text-2xl font-bold text-emerald-900 dark:text-emerald-200">{allVerified}</div>
      </div>

      <div className="bg-amber-50/60 dark:bg-amber-950/20 border border-amber-200/80 dark:border-amber-800/50 rounded-lg p-3.5 flex flex-col justify-between">
        <div className="flex items-center justify-between text-amber-800 dark:text-amber-300 text-xs font-medium mb-1">
          <span>Mixed Provenance</span>
          <AlertTriangle className="w-4 h-4 text-amber-600 dark:text-amber-400" />
        </div>
        <div className="text-2xl font-bold text-amber-900 dark:text-amber-200">{mixed}</div>
      </div>

      <div className="bg-white dark:bg-neutral-900 border border-neutral-200 dark:border-neutral-800 rounded-lg p-3.5 flex flex-col justify-between">
        <div className="flex items-center justify-between text-emerald-700 dark:text-emerald-400 text-xs font-medium mb-1">
          <span>Accepted</span>
          <ThumbsUp className="w-4 h-4 text-emerald-600" />
        </div>
        <div className="text-2xl font-bold text-emerald-700 dark:text-emerald-300">{accepted}</div>
      </div>

      <div className="bg-white dark:bg-neutral-900 border border-neutral-200 dark:border-neutral-800 rounded-lg p-3.5 flex flex-col justify-between">
        <div className="flex items-center justify-between text-rose-700 dark:text-rose-400 text-xs font-medium mb-1">
          <span>Rejected</span>
          <ThumbsDown className="w-4 h-4 text-rose-600" />
        </div>
        <div className="text-2xl font-bold text-rose-700 dark:text-rose-300">{rejected}</div>
      </div>

      <div className="bg-white dark:bg-neutral-900 border border-neutral-200 dark:border-neutral-800 rounded-lg p-3.5 flex flex-col justify-between">
        <div className="flex items-center justify-between text-neutral-600 dark:text-neutral-400 text-xs font-medium mb-1">
          <span>Pending Review</span>
          <Clock className="w-4 h-4 text-neutral-400" />
        </div>
        <div className="text-2xl font-bold text-neutral-800 dark:text-neutral-200">{pending}</div>
      </div>
    </div>
  );
}
