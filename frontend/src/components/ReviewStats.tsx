"use client";

import React from "react";
import { InsightCard } from "@/types/card";
import {
  Layers,
  ThumbsUp,
  ThumbsDown,
  Clock,
} from "lucide-react";
import { Badge } from "@/components/ui/badge";

interface ReviewStatsProps {
  cards: InsightCard[];
}

export function ReviewStats({ cards }: ReviewStatsProps) {
  const total = cards.length;
  const accepted = cards.filter((c) => c.review?.status === "accepted").length;
  const rejected = cards.filter((c) => c.review?.status === "rejected").length;
  const pending = total - (accepted + rejected);

  const acceptedPercent = total > 0 ? Math.round((accepted / total) * 100) : 0;
  const rejectedPercent = total > 0 ? Math.round((rejected / total) * 100) : 0;
  const pendingPercent = total > 0 ? Math.round((pending / total) * 100) : 0;

  return (
    <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4 mb-8">
      {/* 1. Insights */}
      <div className="rounded-2xl border border-zinc-800/80 bg-zinc-900/40 p-5 backdrop-blur-sm flex flex-col justify-between transition-all duration-200 hover:border-zinc-700/80">
        <div>
          <div className="flex items-center justify-between mb-2">
            <span className="text-xs font-medium uppercase tracking-wider text-zinc-400">
              Insights
            </span>
            <Layers className="w-4 h-4 text-zinc-400" />
          </div>

          <div className="flex items-baseline gap-2.5 my-2">
            <span className="text-3xl font-semibold tracking-tight text-white">
              {total}
            </span>
            <Badge variant="secondary" className="text-[11px] py-0.5 px-2">
              Total Feed
            </Badge>
          </div>
        </div>

        <div className="text-xs text-zinc-400 border-t border-zinc-800/80 pt-2.5 flex items-center justify-between">
          <span>Active candidate cards</span>
          <span className="font-mono text-zinc-300 font-medium">100% indexed</span>
        </div>
      </div>

      {/* 2. Accepted */}
      <div className="rounded-2xl border border-zinc-800/80 bg-zinc-900/40 p-5 backdrop-blur-sm flex flex-col justify-between transition-all duration-200 hover:border-zinc-700/80">
        <div>
          <div className="flex items-center justify-between mb-2">
            <span className="text-xs font-medium uppercase tracking-wider text-zinc-400">
              Accepted
            </span>
            <ThumbsUp className="w-4 h-4 text-emerald-400" />
          </div>

          <div className="flex items-baseline gap-2.5 my-2">
            <span className="text-3xl font-semibold tracking-tight text-white">
              {accepted}
            </span>
            <Badge variant="all_verified" className="text-[11px] py-0.5 px-2">
              {acceptedPercent}%
            </Badge>
          </div>
        </div>

        <div className="text-xs text-zinc-400 border-t border-zinc-800/80 pt-2.5 flex items-center justify-between">
          <span>Approved for feed</span>
          <span className="font-mono text-emerald-400 font-medium">{accepted} cards</span>
        </div>
      </div>

      {/* 3. Rejected */}
      <div className="rounded-2xl border border-zinc-800/80 bg-zinc-900/40 p-5 backdrop-blur-sm flex flex-col justify-between transition-all duration-200 hover:border-zinc-700/80">
        <div>
          <div className="flex items-center justify-between mb-2">
            <span className="text-xs font-medium uppercase tracking-wider text-zinc-400">
              Rejected
            </span>
            <ThumbsDown className="w-4 h-4 text-rose-400" />
          </div>

          <div className="flex items-baseline gap-2.5 my-2">
            <span className="text-3xl font-semibold tracking-tight text-white">
              {rejected}
            </span>
            <Badge variant="none_verified" className="text-[11px] py-0.5 px-2">
              {rejectedPercent}%
            </Badge>
          </div>
        </div>

        <div className="text-xs text-zinc-400 border-t border-zinc-800/80 pt-2.5 flex items-center justify-between">
          <span>Excluded from feed</span>
          <span className="font-mono text-rose-400 font-medium">{rejected} cards</span>
        </div>
      </div>

      {/* 4. Need Review */}
      <div className="rounded-2xl border border-zinc-800/80 bg-zinc-900/40 p-5 backdrop-blur-sm flex flex-col justify-between transition-all duration-200 hover:border-zinc-700/80">
        <div>
          <div className="flex items-center justify-between mb-2">
            <span className="text-xs font-medium uppercase tracking-wider text-zinc-400">
              Need Review
            </span>
            <Clock className="w-4 h-4 text-amber-400" />
          </div>

          <div className="flex items-baseline gap-2.5 my-2">
            <span className="text-3xl font-semibold tracking-tight text-white">
              {pending}
            </span>
            <Badge variant="mixed" className="text-[11px] py-0.5 px-2">
              {pendingPercent}%
            </Badge>
          </div>
        </div>

        <div className="text-xs text-zinc-400 border-t border-zinc-800/80 pt-2.5 flex items-center justify-between">
          <span>Awaiting decision</span>
          <span className="font-mono text-amber-400 font-medium">{pending} cards</span>
        </div>
      </div>
    </div>
  );
}
