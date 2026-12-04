import { cva, type VariantProps } from "class-variance-authority";
import { Loader2 } from "lucide-react";
import * as React from "react";

import { cn } from "@/lib/utils";

export const buttonStyles = cva(
  "inline-flex items-center justify-center gap-2 whitespace-nowrap rounded-full text-sm font-semibold transition-all disabled:pointer-events-none disabled:opacity-50 active:translate-y-px",
  {
    variants: {
      variant: {
        primary:
          "bg-forest text-cream shadow-[0_10px_24px_-12px_rgba(23,59,50,0.7)] hover:bg-forest-deep",
        accent: "bg-accent text-white shadow-[0_10px_24px_-12px_rgba(242,140,69,0.8)] hover:bg-accent-dark",
        outline: "border border-forest/20 bg-white text-forest hover:border-forest/40 hover:bg-cream/60",
        ghost: "text-forest hover:bg-forest/5",
        subtle: "bg-forest/5 text-forest hover:bg-forest/10",
        danger: "bg-red-600 text-white hover:bg-red-700",
        link: "text-forest underline-offset-4 hover:underline",
      },
      size: {
        sm: "h-9 px-3.5 text-[0.8rem]",
        md: "h-11 px-5",
        lg: "h-12 px-7 text-base",
        icon: "h-10 w-10 p-0",
      },
    },
    defaultVariants: { variant: "primary", size: "md" },
  },
);

export interface ButtonProps
  extends React.ButtonHTMLAttributes<HTMLButtonElement>,
    VariantProps<typeof buttonStyles> {
  loading?: boolean;
}

export const Button = React.forwardRef<HTMLButtonElement, ButtonProps>(
  ({ className, variant, size, loading, children, disabled, ...props }, ref) => (
    <button
      ref={ref}
      className={cn(buttonStyles({ variant, size }), className)}
      disabled={disabled || loading}
      {...props}
    >
      {loading ? <Loader2 aria-hidden className="h-4 w-4 animate-spin" /> : null}
      {children}
    </button>
  ),
);
Button.displayName = "Button";
