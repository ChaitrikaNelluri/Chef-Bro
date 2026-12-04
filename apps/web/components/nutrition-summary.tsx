import { cn, formatNumber, nutrientUnit } from "@/lib/utils";

const MACROS = [
  { key: "protein_g", label: "Protein", colour: "bg-forest" },
  { key: "carbs_g", label: "Carbs", colour: "bg-gold" },
  { key: "fat_g", label: "Fat", colour: "bg-accent" },
  { key: "fiber_g", label: "Fibre", colour: "bg-emerald-600" },
];

function Ring({ value, target }: { value: number; target?: number }) {
  const pct = target && target > 0 ? Math.min(value / target, 1) : 0;
  const radius = 34;
  const circumference = 2 * Math.PI * radius;
  return (
    <div className="relative h-24 w-24">
      <svg viewBox="0 0 84 84" className="h-full w-full -rotate-90">
        <circle cx="42" cy="42" r={radius} fill="none" stroke="#E4DECD" strokeWidth="8" />
        <circle
          cx="42"
          cy="42"
          r={radius}
          fill="none"
          stroke="#F28C45"
          strokeWidth="8"
          strokeLinecap="round"
          strokeDasharray={circumference}
          strokeDashoffset={circumference * (1 - pct)}
          className="transition-[stroke-dashoffset] duration-700"
        />
      </svg>
      <div className="absolute inset-0 flex flex-col items-center justify-center">
        <span className="font-display text-xl leading-none text-forest-deep">{formatNumber(value)}</span>
        <span className="text-[0.62rem] uppercase tracking-wide text-muted">kcal</span>
      </div>
    </div>
  );
}

export function NutritionSummary({
  totals,
  targets = {},
  label,
  coverage,
  compact = false,
  className,
}: {
  totals: Record<string, number>;
  targets?: Record<string, number>;
  label?: string;
  coverage?: number;
  /** Stack the ring above a two-column macro grid — for narrow cards like the dashboard. */
  compact?: boolean;
  className?: string;
}) {
  const calories = totals.calories ?? 0;
  const calorieTarget = targets.calories;
  return (
    <div
      className={cn(
        "flex flex-col gap-4",
        compact ? "items-start" : "sm:flex-row sm:items-center",
        className,
      )}
    >
      <div className="flex items-center gap-4">
        <Ring value={calories} target={calorieTarget} />
        <div className="text-sm">
          {label ? <p className="font-medium text-forest-deep">{label}</p> : null}
          {calorieTarget ? (
            <p className="text-muted">
              {formatNumber(Math.max(calorieTarget - calories, 0))} kcal left of{" "}
              {formatNumber(calorieTarget)}
            </p>
          ) : (
            <p className="text-muted">No daily target set</p>
          )}
          {coverage !== undefined && coverage < 1 ? (
            <p className="mt-1 text-xs text-accent-dark">
              Partial data: {Math.round(coverage * 100)}% of ingredients matched a food record.
            </p>
          ) : null}
        </div>
      </div>

      <dl
        className={cn(
          "grid flex-1 gap-x-4 gap-y-3",
          compact ? "w-full grid-cols-2" : "grid-cols-2 sm:grid-cols-4",
        )}
      >
        {MACROS.map((macro) => {
          const value = totals[macro.key] ?? 0;
          const target = targets[macro.key];
          const pct = target && target > 0 ? Math.min((value / target) * 100, 100) : 0;
          return (
            <div key={macro.key} className="min-w-0">
              <dt className="text-[0.68rem] font-semibold uppercase tracking-wide text-muted">
                {macro.label}
              </dt>
              <dd className="truncate text-sm font-medium text-forest-deep">
                {formatNumber(value, value % 1 === 0 ? 0 : 1)}
                {nutrientUnit(macro.key)}
                {target ? <span className="text-xs text-muted"> / {formatNumber(target)}</span> : null}
              </dd>
              <div className="mt-1 h-1.5 overflow-hidden rounded-full bg-line/70">
                <div className={cn("h-full rounded-full", macro.colour)} style={{ width: `${pct}%` }} />
              </div>
            </div>
          );
        })}
      </dl>
    </div>
  );
}
