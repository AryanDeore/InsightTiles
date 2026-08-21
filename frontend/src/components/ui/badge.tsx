import * as React from "react";
import { cva, type VariantProps } from "class-variance-authority";
import { cn } from "@/lib/utils";

const badgeVariants = cva(
  "inline-flex items-center gap-1 rounded-full border px-2.5 py-0.5 text-xs font-medium tracking-tight transition-colors focus:outline-none focus:ring-1 focus:ring-zinc-400",
  {
    variants: {
      variant: {
        default:
          "border-zinc-700 bg-zinc-800 text-zinc-100 hover:bg-zinc-700",
        secondary:
          "border-zinc-800 bg-zinc-900 text-zinc-300 hover:bg-zinc-800",
        destructive:
          "border-rose-500/30 bg-rose-500/10 text-rose-300 hover:bg-rose-500/20",
        outline:
          "border-zinc-700 text-zinc-300 hover:bg-zinc-800",
        all_verified:
          "border-emerald-500/30 bg-emerald-500/10 text-emerald-300",
        mixed:
          "border-amber-500/30 bg-amber-500/10 text-amber-300",
        none_verified:
          "border-rose-500/30 bg-rose-500/10 text-rose-300",
        accepted:
          "border-emerald-500/40 bg-emerald-600/90 text-white font-medium shadow-sm",
        rejected:
          "border-rose-500/40 bg-rose-600/90 text-white font-medium shadow-sm",
        pending:
          "border-zinc-700 bg-zinc-800/80 text-zinc-300",
        confidence_high:
          "border-blue-500/30 bg-blue-500/10 text-blue-300",
        confidence_medium:
          "border-indigo-500/30 bg-indigo-500/10 text-indigo-300",
        confidence_low:
          "border-zinc-700 bg-zinc-800/60 text-zinc-400",
        pill:
          "border-zinc-800 bg-zinc-900/90 text-zinc-300 font-mono text-[11px]",
      },
    },
    defaultVariants: {
      variant: "default",
    },
  }
);

export interface BadgeProps
  extends React.HTMLAttributes<HTMLDivElement>,
    VariantProps<typeof badgeVariants> {}

function Badge({ className, variant, ...props }: BadgeProps) {
  return (
    <div className={cn(badgeVariants({ variant }), className)} {...props} />
  );
}

export { Badge, badgeVariants };
