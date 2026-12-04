"use client";

import { useMutation, useQuery } from "@tanstack/react-query";
import { Apple, Calculator, Info, Plus, Trash2 } from "lucide-react";
import { useState } from "react";

import { EmptyState, PageHeader } from "@/components/empty-state";
import { NutritionSummary } from "@/components/nutrition-summary";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Field, Input, Select } from "@/components/ui/field";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { api } from "@/lib/api";
import { cn, formatDate, formatNumber, nutrientLabel, nutrientUnit, titleCase, todayIso } from "@/lib/utils";
import type { DailyNutrition, NutritionResult, WeeklyNutrition } from "@chefbro/shared-types";

const UNITS = ["g", "ml", "cup", "tbsp", "tsp", "piece", "slice", "bowl"];

export default function NutritionPage() {
  const [date, setDate] = useState(todayIso());

  const daily = useQuery<DailyNutrition>({
    queryKey: ["nutrition", "daily", date],
    queryFn: () => api.dailyNutrition(date),
  });
  const weekly = useQuery<WeeklyNutrition>({
    queryKey: ["nutrition", "weekly", date],
    queryFn: () => api.weeklyNutrition(date),
  });

  const [rows, setRows] = useState([{ food: "", quantity: "", unit: "g" }]);
  const [servings, setServings] = useState("1");
  const [result, setResult] = useState<NutritionResult | null>(null);
  const [calcError, setCalcError] = useState<string | null>(null);

  const calculate = useMutation({
    mutationFn: () =>
      api.calculateNutrition({
        servings: Number(servings) || 1,
        items: rows
          .filter((row) => row.food.trim() && row.quantity)
          .map((row) => ({
            food: row.food.trim(),
            quantity: Number(row.quantity),
            unit: row.unit,
          })),
      }),
    onSuccess: (data) => {
      setCalcError(null);
      setResult(data);
    },
    onError: (err) => setCalcError(err instanceof Error ? err.message : "Could not calculate nutrition."),
  });

  const maxWeekCalories = Math.max(
    1,
    ...(weekly.data?.days ?? []).map((day) => day.totals.calories ?? 0),
  );

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Nutrition"
        title="Numbers with receipts"
        description="Totals are calculated from food-composition records. Anything unmatched is listed, never guessed."
        actions={
          <label className="flex items-center gap-2 text-sm text-muted">
            <span className="hidden sm:inline">Day</span>
            <Input type="date" value={date} onChange={(event) => setDate(event.target.value)} className="w-40" />
          </label>
        }
      />

      <Tabs defaultValue="daily">
        <TabsList>
          <TabsTrigger value="daily">Daily</TabsTrigger>
          <TabsTrigger value="weekly">Weekly</TabsTrigger>
          <TabsTrigger value="calculator">Calculator</TabsTrigger>
        </TabsList>

        <TabsContent value="daily" className="space-y-4">
          {daily.isLoading ? (
            <div className="h-64 skeleton" />
          ) : daily.error || !daily.data ? (
            <EmptyState
              mood="thinking"
              title="Couldn't load your day"
              description={daily.error instanceof Error ? daily.error.message : "Try again in a moment."}
            />
          ) : (
            <>
              <Card>
                <CardHeader>
                  <CardTitle>{formatDate(daily.data.date, { weekday: "long", month: "long", day: "numeric" })}</CardTitle>
                </CardHeader>
                <CardContent>
                  <NutritionSummary
                    totals={daily.data.totals}
                    targets={daily.data.targets}
                    coverage={daily.data.coverage}
                  />
                </CardContent>
              </Card>

              <Card>
                <CardHeader>
                  <CardTitle>Meals counted</CardTitle>
                </CardHeader>
                <CardContent>
                  {daily.data.meals.length === 0 ? (
                    <p className="text-sm text-muted">
                      No planned or completed meals on this day yet. Your planner is the source for
                      these totals.
                    </p>
                  ) : (
                    <ul className="divide-y divide-line/70">
                      {daily.data.meals.map((meal, index) => (
                        <li key={`${meal.meal_type}-${index}`} className="flex items-center justify-between gap-3 py-2.5 text-sm">
                          <div className="min-w-0">
                            <p className="text-[0.68rem] font-semibold uppercase tracking-wide text-muted">
                              {titleCase(meal.meal_type)}
                            </p>
                            <p className="truncate font-medium text-forest-deep">{meal.name}</p>
                          </div>
                          <div className="shrink-0 text-right text-xs text-muted">
                            <p>{Math.round(meal.nutrients.calories ?? 0)} kcal</p>
                            <p>
                              {formatNumber(meal.nutrients.protein_g ?? 0, 1)} g protein ·{" "}
                              {meal.servings} serving{meal.servings === 1 ? "" : "s"}
                            </p>
                          </div>
                        </li>
                      ))}
                    </ul>
                  )}
                </CardContent>
              </Card>

              <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
                {Object.entries(daily.data.totals).slice(0, 8).map(([key, value]) => (
                  <div key={key} className="surface p-4">
                    <p className="text-[0.68rem] font-semibold uppercase tracking-wide text-muted">
                      {nutrientLabel(key)}
                    </p>
                    <p className="mt-1 font-display text-2xl text-forest-deep">
                      {formatNumber(value, value % 1 === 0 ? 0 : 1)}
                      <span className="ml-1 text-sm text-muted">{nutrientUnit(key)}</span>
                    </p>
                    {daily.data.targets[key] ? (
                      <p className="text-xs text-muted">
                        of {formatNumber(daily.data.targets[key])} target
                      </p>
                    ) : null}
                  </div>
                ))}
              </div>
            </>
          )}
        </TabsContent>

        <TabsContent value="weekly" className="space-y-4">
          {weekly.isLoading ? (
            <div className="h-64 skeleton" />
          ) : weekly.error || !weekly.data ? (
            <EmptyState
              mood="thinking"
              title="Couldn't load the week"
              description={weekly.error instanceof Error ? weekly.error.message : "Try again in a moment."}
            />
          ) : (
            <>
              <Card>
                <CardHeader>
                  <CardTitle>Week from {formatDate(weekly.data.start)}</CardTitle>
                </CardHeader>
                <CardContent>
                  <ul className="space-y-3">
                    {weekly.data.days.map((day) => {
                      const calories = day.totals.calories ?? 0;
                      return (
                        <li key={day.date} className="flex items-center gap-3">
                          <span className="w-24 shrink-0 text-sm text-muted">
                            {formatDate(day.date, { weekday: "short", day: "numeric" })}
                          </span>
                          <div className="h-2.5 flex-1 overflow-hidden rounded-full bg-line/60">
                            <div
                              className={cn("h-full rounded-full", calories > 0 ? "bg-forest" : "bg-transparent")}
                              style={{ width: `${(calories / maxWeekCalories) * 100}%` }}
                            />
                          </div>
                          <span className="w-24 shrink-0 text-right text-sm tabular-nums text-forest-deep">
                            {Math.round(calories)} kcal
                          </span>
                          <span className="hidden w-20 shrink-0 text-right text-xs text-muted sm:block">
                            {formatNumber(day.totals.protein_g ?? 0)} g P
                          </span>
                        </li>
                      );
                    })}
                  </ul>
                </CardContent>
              </Card>

              <div className="grid gap-4 sm:grid-cols-3">
                {[
                  { key: "calories", label: "Avg calories" },
                  { key: "protein_g", label: "Avg protein" },
                  { key: "fiber_g", label: "Avg fibre" },
                ].map((item) => (
                  <div key={item.key} className="surface p-5">
                    <p className="eyebrow">{item.label}</p>
                    <p className="mt-1 font-display text-3xl text-forest-deep">
                      {formatNumber(weekly.data.averages[item.key] ?? 0)}
                      <span className="ml-1 text-sm text-muted">{nutrientUnit(item.key)}</span>
                    </p>
                  </div>
                ))}
              </div>

              <p className="flex items-start gap-2 rounded-xl border border-line bg-cream/50 px-3.5 py-3 text-xs text-muted">
                <Info className="mt-0.5 h-3.5 w-3.5 shrink-0" aria-hidden />
                Weekly averages include only days with planned meals. Empty days are not treated as
                zero intake.
              </p>
            </>
          )}
        </TabsContent>

        <TabsContent value="calculator" className="space-y-4">
          <Card>
            <CardHeader>
              <CardTitle>Calculate a dish</CardTitle>
            </CardHeader>
            <CardContent>
              <form
                className="space-y-3"
                onSubmit={(event) => {
                  event.preventDefault();
                  calculate.mutate();
                }}
              >
                {rows.map((row, index) => (
                  <div key={index} className="grid grid-cols-[1fr_6rem_7rem_2.5rem] gap-2">
                    <Input
                      aria-label={`Food ${index + 1}`}
                      value={row.food}
                      onChange={(event) =>
                        setRows((current) =>
                          current.map((entry, position) =>
                            position === index ? { ...entry, food: event.target.value } : entry,
                          ),
                        )
                      }
                      placeholder="Ingredient, e.g. paneer"
                    />
                    <Input
                      aria-label={`Quantity ${index + 1}`}
                      type="number"
                      min={0.1}
                      step="0.1"
                      value={row.quantity}
                      onChange={(event) =>
                        setRows((current) =>
                          current.map((entry, position) =>
                            position === index ? { ...entry, quantity: event.target.value } : entry,
                          ),
                        )
                      }
                      placeholder="100"
                    />
                    <Select
                      aria-label={`Unit ${index + 1}`}
                      value={row.unit}
                      onChange={(event) =>
                        setRows((current) =>
                          current.map((entry, position) =>
                            position === index ? { ...entry, unit: event.target.value } : entry,
                          ),
                        )
                      }
                    >
                      {UNITS.map((unit) => (
                        <option key={unit} value={unit}>{unit}</option>
                      ))}
                    </Select>
                    <Button
                      type="button"
                      variant="ghost"
                      size="icon"
                      aria-label={`Remove ingredient ${index + 1}`}
                      onClick={() => setRows((current) => current.filter((_, position) => position !== index))}
                      disabled={rows.length === 1}
                    >
                      <Trash2 className="h-4 w-4" />
                    </Button>
                  </div>
                ))}

                <div className="flex flex-wrap items-end gap-3">
                  <Button
                    type="button"
                    variant="outline"
                    onClick={() => setRows((current) => [...current, { food: "", quantity: "", unit: "g" }])}
                  >
                    <Plus className="h-4 w-4" aria-hidden /> Add ingredient
                  </Button>
                  <Field label="Servings" htmlFor="calc-servings" className="w-28">
                    <Input
                      id="calc-servings"
                      type="number"
                      min={1}
                      max={50}
                      value={servings}
                      onChange={(event) => setServings(event.target.value)}
                    />
                  </Field>
                  <Button type="submit" loading={calculate.isPending}>
                    <Calculator className="h-4 w-4" aria-hidden /> Calculate
                  </Button>
                </div>
              </form>

              {calcError ? (
                <p role="alert" className="mt-3 rounded-xl border border-red-200 bg-red-50 px-3.5 py-2.5 text-sm text-red-700">
                  {calcError}
                </p>
              ) : null}

              {result ? (
                <div className="mt-5 rounded-xl border border-line bg-cream/40 p-4">
                  <div className="flex flex-wrap items-center gap-2">
                    <Badge tone="neutral">{formatNumber(result.total_grams)} g total</Badge>
                    <Badge tone="neutral">{result.servings} serving(s)</Badge>
                    <Badge tone={result.coverage === 1 ? "success" : "gold"}>
                      {Math.round(result.coverage * 100)}% matched
                    </Badge>
                    {result.approximate ? <Badge tone="accent">Approximate units</Badge> : null}
                  </div>

                  <dl className="mt-3 grid grid-cols-2 gap-x-5 gap-y-2 sm:grid-cols-4">
                    {Object.entries(result.per_serving).map(([key, value]) => (
                      <div key={key}>
                        <dt className="text-[0.68rem] uppercase tracking-wide text-muted">{nutrientLabel(key)}</dt>
                        <dd className="text-sm font-medium text-forest-deep">
                          {formatNumber(value, value % 1 === 0 ? 0 : 1)} {nutrientUnit(key)}
                        </dd>
                      </div>
                    ))}
                  </dl>

                  {result.missing.length > 0 ? (
                    <p className="mt-3 text-xs text-accent-dark">
                      No food record matched: {result.missing.join(", ")}. These are excluded from the
                      totals, so the numbers are a lower bound.
                    </p>
                  ) : null}
                </div>
              ) : null}
            </CardContent>
          </Card>

          <p className="flex items-start gap-2 rounded-xl border border-line bg-cream/50 px-3.5 py-3 text-xs text-muted">
            <Apple className="mt-0.5 h-3.5 w-3.5 shrink-0" aria-hidden />
            Values come from the bundled food-composition table (USDA-derived and Indian food tables
            where noted). Cooking losses and edible-portion factors are not modelled yet, so treat
            results as estimates.
          </p>
        </TabsContent>
      </Tabs>
    </div>
  );
}
