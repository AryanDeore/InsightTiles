"use client";

import React, { useSyncExternalStore, useMemo } from "react";
import { cn } from "@/lib/utils";

interface ResponsiveMasonryProps {
  children: React.ReactNode;
  columns?: { [breakpoint: number]: number } | number;
  gap?: string;
  className?: string;
}

const DEFAULT_BREAKPOINTS: { [breakpoint: number]: number } = {
  640: 1,
  1024: 2,
};

function subscribe(callback: () => void) {
  window.addEventListener("resize", callback);
  return () => window.removeEventListener("resize", callback);
}

function getColumnCount(columns: { [breakpoint: number]: number } | number): number {
  if (typeof window === "undefined") {
    return typeof columns === "number" ? columns : 2;
  }
  if (typeof columns === "number") {
    return columns;
  }
  const width = window.innerWidth;
  const breakpoints = Object.keys(columns)
    .map(Number)
    .sort((a, b) => a - b);

  let matchedCols = 1;
  for (const bp of breakpoints) {
    if (width >= bp) {
      matchedCols = columns[bp];
    }
  }
  return matchedCols;
}

export function Masonry({
  children,
  columns = DEFAULT_BREAKPOINTS,
  gap = "gap-6",
  className,
}: ResponsiveMasonryProps) {
  const columnCount = useSyncExternalStore(
    subscribe,
    () => getColumnCount(columns),
    () => (typeof columns === "number" ? columns : 2)
  );

  const childArray = React.Children.toArray(children);

  const columnBuckets = useMemo(() => {
    const buckets: React.ReactNode[][] = Array.from(
      { length: Math.max(1, columnCount) },
      () => []
    );
    childArray.forEach((child, index) => {
      buckets[index % columnCount].push(child);
    });
    return buckets;
  }, [childArray, columnCount]);

  return (
    <div className={cn("flex items-start", gap, className)}>
      {columnBuckets.map((col, colIdx) => (
        <div key={colIdx} className={cn("flex flex-1 min-w-0 flex-col", gap)}>
          {col}
        </div>
      ))}
    </div>
  );
}

export { Masonry as ResponsiveMasonry };
