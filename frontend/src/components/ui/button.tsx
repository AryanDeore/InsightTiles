import * as React from "react";
import { cva, type VariantProps } from "class-variance-authority";
import { cn } from "@/lib/utils";

const buttonVariants = cva(
  "inline-flex items-center justify-center whitespace-nowrap rounded-lg text-xs font-medium transition-all duration-150 focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-zinc-400 disabled:pointer-events-none disabled:opacity-50 select-none cursor-pointer",
  {
    variants: {
      variant: {
        default:
          "bg-zinc-100 text-zinc-900 shadow hover:bg-zinc-200 active:bg-zinc-300",
        destructive:
          "bg-rose-600 text-white shadow-sm hover:bg-rose-700 active:bg-rose-800",
        outline:
          "border border-zinc-800 bg-zinc-900/60 text-zinc-200 shadow-sm hover:bg-zinc-800 hover:border-zinc-700 active:bg-zinc-700",
        secondary:
          "bg-zinc-800 text-zinc-200 shadow-sm hover:bg-zinc-700 active:bg-zinc-650",
        ghost:
          "text-zinc-400 hover:bg-zinc-800/60 hover:text-zinc-100 active:bg-zinc-800",
        link: "text-zinc-300 underline-offset-4 hover:underline",
        accept:
          "border border-emerald-500/40 bg-emerald-600/90 text-white shadow-sm hover:bg-emerald-600 active:bg-emerald-700",
        reject:
          "border border-rose-500/40 bg-rose-600/90 text-white shadow-sm hover:bg-rose-600 active:bg-rose-700",
      },
      size: {
        default: "h-9 px-4 py-2 text-sm",
        sm: "h-8 rounded-lg px-3 text-xs",
        lg: "h-10 rounded-lg px-6 text-sm",
        icon: "h-8 w-8 p-0",
      },
    },
    defaultVariants: {
      variant: "default",
      size: "default",
    },
  }
);

export interface ButtonProps
  extends React.ButtonHTMLAttributes<HTMLButtonElement>,
    VariantProps<typeof buttonVariants> {}

const Button = React.forwardRef<HTMLButtonElement, ButtonProps>(
  ({ className, variant, size, ...props }, ref) => {
    return (
      <button
        className={cn(buttonVariants({ variant, size, className }))}
        ref={ref}
        {...props}
      />
    );
  }
);
Button.displayName = "Button";

export { Button, buttonVariants };
