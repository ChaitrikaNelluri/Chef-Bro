import { cva, type VariantProps } from "class-variance-authority";
import * as React from "react";

import { cn } from "@/lib/utils";

const badgeStyles = cva(
  "inline-flex items-center gap-1 rounded-full px-2.5 py-1 text-[0.7rem] font-semibold uppercase tracking-wide",
  {
    variants: {
      tone: {
        neutral: "bg-forest/5 text-forest",
        accent: "bg-accent-soft text-accent-dark",
        gold: "bg-gold-soft text-forest",
        danger: "bg-red-100 text-red-700",
        success: "bg-emerald-100 text-emerald-800",
        outline: "border border-line bg-white text-muted",
      },
    },
    defaultVariants: { tone: "neutral" },
  },
);

export interface BadgeProps
  extends React.HTMLAttributes<HTMLSpanElement>,
    VariantProps<typeof badgeStyles> {}

export function Badge({ className, tone, ...props }: BadgeProps) {
  return <span className={cn(badgeStyles({ tone }), className)} {...props} />;
}
