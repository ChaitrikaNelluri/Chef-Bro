import type { ReactNode } from "react";

import { ChefBroMascot } from "@/components/brand";
import { cn } from "@/lib/utils";

export function EmptyState({
  title,
  description,
  action,
  mood = "happy",
  className,
}: {
  title: string;
  description: string;
  action?: ReactNode;
  mood?: "happy" | "wink" | "thinking";
  className?: string;
}) {
  return (
    <div
      className={cn(
        "flex flex-col items-center justify-center gap-3 rounded-2xl border border-dashed border-line bg-cream/50 px-6 py-12 text-center",
        className,
      )}
    >
      <ChefBroMascot size={56} mood={mood} />
      <h3 className="font-display text-lg text-forest-deep">{title}</h3>
      <p className="max-w-sm text-sm text-muted">{description}</p>
      {action ? <div className="mt-2">{action}</div> : null}
    </div>
  );
}

export function PageHeader({
  eyebrow,
  title,
  description,
  actions,
  className,
}: {
  eyebrow?: string;
  title: string;
  description?: string;
  actions?: ReactNode;
  className?: string;
}) {
  return (
    <header className={cn("flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between", className)}>
      <div>
        {eyebrow ? <p className="eyebrow mb-1.5">{eyebrow}</p> : null}
        <h1 className="text-2xl sm:text-3xl">{title}</h1>
        {description ? <p className="mt-1.5 max-w-2xl text-sm text-muted">{description}</p> : null}
      </div>
      {actions ? <div className="flex flex-wrap items-center gap-2">{actions}</div> : null}
    </header>
  );
}
