"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  Check,
  ChevronRight,
  Loader2,
  RefreshCw,
  ShoppingBasket,
  Sparkles,
  Trash2,
  Users,
} from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useMemo, useState } from "react";

import { EmptyState, PageHeader } from "@/components/empty-state";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Field, Input, Select } from "@/components/ui/field";
import { api } from "@/lib/api";
import { cn, formatDate, titleCase, todayIso } from "@/lib/utils";
import type { MealPlan, MealPlanItem, Recommendation } from "@chefbro/shared-types";

const MEALS = ["breakfast", "lunch", "snack", "dinner"] as const;

export default function PlannerPage() {
  const queryClient = useQueryClient();
  const router = useRouter();
  const [startDate, setStartDate] = useState(todayIso());
  const [days, setDays] = useState("7");
  const [meals, setMeals] = useState<string[]>(["breakfast", "lunch", "dinner"]);
  const [selected, setSelected] = useState<MealPlanItem | null>(null);
  const [error, setError] = useState<string | null>(null);

  const plans = useQuery({ queryKey: ["meal-plans"], queryFn: () => api.mealPlans() });
  const plan: MealPlan | undefined =
    plans.data?.find((item) => item.status === "active") ?? plans.data?.[0];

  const recommendations = useQuery({
    queryKey: ["recommendations", "planner"],
    queryFn: () => api.recommendations({ limit: 6 }),
    enabled: Boolean(selected),
  });

  const generate = useMutation({
    mutationFn: () =>
      api.createMealPlan({
        start_date: startDate,
        days: Number(days),
        meal_types: meals,
      }),
    onSuccess: () => {
      setError(null);
      void queryClient.invalidateQueries({ queryKey: ["meal-plans"] });
      void queryClient.invalidateQueries({ queryKey: ["dashboard"] });
    },
    onError: (err) => setError(err instanceof Error ? err.message : "Could not generate a plan."),
  });

  const updateItem = useMutation({
    mutationFn: (payload: { itemId: string; servings?: number; is_completed?: boolean; recipe_id?: string }) =>
      api.updateMealPlanItem(plan!.id, payload.itemId, {
        servings: payload.servings,
        is_completed: payload.is_completed,
        recipe_id: payload.recipe_id,
      }),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["meal-plans"] });
      void queryClient.invalidateQueries({ queryKey: ["dashboard"] });
    },
  });

  const removeItem = useMutation({
    mutationFn: (itemId: string) => api.deleteMealPlanItem(plan!.id, itemId),
    onSuccess: () => {
      setSelected(null);
      void queryClient.invalidateQueries({ queryKey: ["meal-plans"] });
    },
  });

  const makeGrocery = useMutation({
    mutationFn: () => api.groceryFromPlan(plan!.id),
    onSuccess: (list) => {
      void queryClient.invalidateQueries({ queryKey: ["grocery-lists"] });
      router.push(`/grocery?list=${list.id}`);
    },
    onError: (err) => setError(err instanceof Error ? err.message : "Could not build the grocery list."),
  });

  const grouped = useMemo(() => {
    const map = new Map<string, MealPlanItem[]>();
    for (const item of plan?.items ?? []) {
      const list = map.get(item.plan_date) ?? [];
      list.push(item);
      map.set(item.plan_date, list);
    }
    return [...map.entries()].sort(([a], [b]) => a.localeCompare(b));
  }, [plan]);

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Meal planner"
        title="Plan the week once, eat well all of it"
        description="Plans respect your diet, allergies, budget, pantry and the time you have. Every meal can be swapped."
        actions={
          plan ? (
            <Button variant="accent" onClick={() => makeGrocery.mutate()} loading={makeGrocery.isPending}>
              <ShoppingBasket className="h-4 w-4" aria-hidden /> Grocery list
            </Button>
          ) : undefined
        }
      />

      <section className="surface p-5 sm:p-6" aria-labelledby="generate">
        <h2 id="generate" className="text-lg">Generate a plan</h2>
        <div className="mt-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          <Field label="Start date" htmlFor="start">
            <Input id="start" type="date" value={startDate} onChange={(event) => setStartDate(event.target.value)} />
          </Field>
          <Field label="Length" htmlFor="days">
            <Select id="days" value={days} onChange={(event) => setDays(event.target.value)}>
              <option value="1">A single day</option>
              <option value="3">3 days</option>
              <option value="7">A full week</option>
            </Select>
          </Field>
          <div className="sm:col-span-2">
            <p className="field-label">Meals to include</p>
            <div className="flex flex-wrap gap-1.5">
              {MEALS.map((meal) => {
                const active = meals.includes(meal);
                return (
                  <button
                    key={meal}
                    type="button"
                    aria-pressed={active}
                    onClick={() =>
                      setMeals((current) =>
                        current.includes(meal) ? current.filter((item) => item !== meal) : [...current, meal],
                      )
                    }
                    className={cn(
                      "rounded-full border px-3 py-1.5 text-sm font-medium transition-colors",
                      active
                        ? "border-forest bg-forest text-cream"
                        : "border-line bg-white text-forest/80 hover:border-forest/30",
                    )}
                  >
                    {titleCase(meal)}
                  </button>
                );
              })}
            </div>
          </div>
        </div>

        {error ? (
          <p role="alert" className="mt-3 rounded-xl border border-red-200 bg-red-50 px-3.5 py-2.5 text-sm text-red-700">
            {error}
          </p>
        ) : null}

        <Button
          className="mt-4"
          onClick={() => generate.mutate()}
          loading={generate.isPending}
          disabled={meals.length === 0}
        >
          <Sparkles className="h-4 w-4" aria-hidden /> Generate plan
        </Button>
        <p className="mt-2 text-xs text-muted">
          Generating a new plan replaces the current active plan for those dates.
        </p>
      </section>

      {plans.isLoading ? (
        <div className="h-72 skeleton" />
      ) : !plan ? (
        <EmptyState
          title="No plan yet"
          description="Pick your dates and meals above, and Chef Bro will build a varied plan around your preferences."
        />
      ) : (
        <section className="space-y-3" aria-labelledby="current-plan">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <h2 id="current-plan" className="text-lg">{plan.name}</h2>
              <p className="text-sm text-muted">
                {formatDate(plan.start_date)} → {formatDate(plan.end_date)} ·{" "}
                {plan.items.length} meal{plan.items.length === 1 ? "" : "s"} ·{" "}
                {Math.round(plan.nutrition_preview?.calories ?? 0)} kcal / day
              </p>
            </div>
            <div className="flex gap-2">
              <Button variant="outline" size="sm" onClick={() => generate.mutate()} loading={generate.isPending}>
                <RefreshCw className="h-3.5 w-3.5" aria-hidden /> Regenerate
              </Button>
              <Button
                variant="ghost"
                size="sm"
                onClick={() => {
                  if (confirm("Delete this plan? Your saved recipes stay.")) {
                    void api.deleteMealPlan(plan.id).then(() => {
                      void queryClient.invalidateQueries({ queryKey: ["meal-plans"] });
                    });
                  }
                }}
              >
                <Trash2 className="h-3.5 w-3.5" aria-hidden /> Delete
              </Button>
            </div>
          </div>

          <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
            {grouped.map(([date, items]) => (
              <div key={date} className="surface overflow-hidden">
                <div className="flex items-center justify-between border-b border-line bg-cream/50 px-4 py-2.5">
                  <p className="text-sm font-semibold text-forest-deep">{formatDate(date)}</p>
                  <span className="text-xs text-muted">
                    {items.length} meal{items.length === 1 ? "" : "s"}
                  </span>
                </div>
                <ul className="divide-y divide-line/70">
                  {items
                    .sort((a, b) => MEALS.indexOf(a.meal_type as (typeof MEALS)[number]) - MEALS.indexOf(b.meal_type as (typeof MEALS)[number]))
                    .map((item) => (
                      <li key={item.id} className="px-4 py-3">
                        <div className="flex items-start gap-2">
                          <button
                            type="button"
                            aria-label={item.is_completed ? "Mark not eaten" : "Mark eaten"}
                            onClick={() =>
                              updateItem.mutate({ itemId: item.id, is_completed: !item.is_completed })
                            }
                            className={cn(
                              "mt-0.5 flex h-5 w-5 shrink-0 items-center justify-center rounded-full border transition-colors",
                              item.is_completed
                                ? "border-forest bg-forest text-cream"
                                : "border-line bg-white text-transparent hover:border-forest/40",
                            )}
                          >
                            <Check className="h-3 w-3" />
                          </button>
                          <div className="min-w-0 flex-1">
                            <p className="text-[0.68rem] font-semibold uppercase tracking-wide text-muted">
                              {titleCase(item.meal_type)}
                            </p>
                            <Link
                              href={`/recipes/${item.recipe.id}`}
                              className={cn(
                                "block truncate text-sm font-medium text-forest-deep hover:underline",
                                item.is_completed && "line-through opacity-70",
                              )}
                            >
                              {item.recipe.name}
                            </Link>
                            <div className="mt-1 flex flex-wrap items-center gap-1.5">
                              <span className="inline-flex items-center gap-1 text-xs text-muted">
                                <Users className="h-3 w-3" aria-hidden /> {item.servings}
                              </span>
                              <span className="text-xs text-muted">{item.recipe.total_minutes} min</span>
                              <button
                                type="button"
                                onClick={() => setSelected(item)}
                                className="ml-auto text-xs font-medium text-accent-dark hover:underline"
                              >
                                Change
                              </button>
                            </div>
                          </div>
                        </div>
                      </li>
                    ))}
                </ul>
              </div>
            ))}
          </div>
        </section>
      )}

      <Dialog open={Boolean(selected)} onOpenChange={(open) => !open && setSelected(null)}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>{selected?.recipe.name}</DialogTitle>
            <DialogDescription>
              {selected ? `${formatDate(selected.plan_date)} · ${titleCase(selected.meal_type)}` : ""}
            </DialogDescription>
          </DialogHeader>

          {selected ? (
            <div className="space-y-5">
              <div>
                <p className="field-label">Servings</p>
                <div className="flex items-center gap-2">
                  {[1, 2, 3, 4].map((count) => (
                    <button
                      key={count}
                      type="button"
                      onClick={() => updateItem.mutate({ itemId: selected.id, servings: count })}
                      className={cn(
                        "h-9 w-9 rounded-full border text-sm font-medium",
                        selected.servings === count
                          ? "border-forest bg-forest text-cream"
                          : "border-line bg-white text-forest",
                      )}
                    >
                      {count}
                    </button>
                  ))}
                </div>
              </div>

              <div>
                <p className="field-label">Swap for something else</p>
                {recommendations.isLoading ? (
                  <div className="flex items-center gap-2 text-sm text-muted">
                    <Loader2 className="h-4 w-4 animate-spin" aria-hidden /> Finding alternatives…
                  </div>
                ) : (
                  <ul className="space-y-1.5">
                    {(recommendations.data?.items ?? [])
                      .filter((option: Recommendation) => option.recipe.id !== selected.recipe.id)
                      .slice(0, 4)
                      .map((option: Recommendation) => (
                        <li key={option.recipe.id}>
                          <button
                            type="button"
                            onClick={() => {
                              updateItem.mutate({ itemId: selected.id, recipe_id: option.recipe.id });
                              setSelected(null);
                            }}
                            className="flex w-full items-center justify-between gap-3 rounded-xl border border-line px-3 py-2 text-left text-sm hover:border-forest/30 hover:bg-cream/50"
                          >
                            <span className="min-w-0">
                              <span className="block truncate font-medium text-forest-deep">
                                {option.recipe.name}
                              </span>
                              <span className="text-xs text-muted">
                                {option.recipe.total_minutes} min · {Math.round(option.score * 100)}% match
                              </span>
                            </span>
                            <ChevronRight className="h-4 w-4 shrink-0 text-muted" aria-hidden />
                          </button>
                        </li>
                      ))}
                  </ul>
                )}
              </div>

              <div className="flex gap-2">
                <Link href={`/recipes/${selected.recipe.id}`} className="flex-1">
                  <Button variant="outline" className="w-full">Open recipe</Button>
                </Link>
                <Button
                  variant="ghost"
                  onClick={() => removeItem.mutate(selected.id)}
                  loading={removeItem.isPending}
                >
                  <Trash2 className="h-4 w-4" aria-hidden /> Remove
                </Button>
              </div>
            </div>
          ) : null}
        </DialogContent>
      </Dialog>

    </div>
  );
}
