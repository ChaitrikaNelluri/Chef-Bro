"use client";

import { useQuery } from "@tanstack/react-query";
import {
  ArrowRight,
  Bell,
  ChefHat,
  Clock,
  Flame,
  Package,
  ShoppingBasket,
  Sparkles,
} from "lucide-react";
import Link from "next/link";

import { ChefBroMascot } from "@/components/brand";
import { EmptyState, PageHeader } from "@/components/empty-state";
import { NutritionSummary } from "@/components/nutrition-summary";
import { RecipeCard } from "@/components/recipe-card";
import { Badge } from "@/components/ui/badge";
import { buttonStyles } from "@/components/ui/button";
import { api } from "@/lib/api";
import { titleCase } from "@/lib/utils";
import type { DashboardData, MealPlanItem } from "@chefbro/shared-types";

const SLOT_ORDER: Record<string, number> = { breakfast: 0, lunch: 1, snack: 2, dinner: 3 };

export default function DashboardPage() {
  const { data, isLoading, error } = useQuery<DashboardData>({
    queryKey: ["dashboard"],
    queryFn: () => api.dashboard(),
  });

  if (isLoading) {
    return (
      <div className="space-y-4">
        <div className="h-24 skeleton" />
        <div className="grid gap-4 lg:grid-cols-3">
          <div className="h-64 skeleton lg:col-span-2" />
          <div className="h-64 skeleton" />
        </div>
      </div>
    );
  }

  if (error || !data) {
    return (
      <EmptyState
        mood="thinking"
        title="The kitchen is quiet"
        description={
          error instanceof Error
            ? error.message
            : "We couldn't load your dashboard. Check that the API is running and try again."
        }
      />
    );
  }

  // The dashboard shows the current plan, which can span a week: only today's meals belong here.
  const todayItems = (data.plan?.items ?? []).filter((item) => item.plan_date === data.today);
  const orderedItems: MealPlanItem[] = [...todayItems].sort(
    (a, b) => (SLOT_ORDER[a.meal_type] ?? 9) - (SLOT_ORDER[b.meal_type] ?? 9),
  );

  return (
    <div className="space-y-8">
      <PageHeader
        eyebrow={new Date().toLocaleDateString(undefined, { weekday: "long", month: "long", day: "numeric" })}
        title={data.greeting.message}
        description={`Here's your kitchen today, ${data.greeting.name}.`}
        actions={
          <Link href="/chat" className={buttonStyles({ variant: "accent" })}>
            <ChefHat className="h-4 w-4" aria-hidden /> Ask Chef Bro
          </Link>
        }
      />

      <div className="grid gap-4 lg:grid-cols-3">
        <section className="surface p-5 sm:p-6 lg:col-span-2" aria-labelledby="today-plan">
          <div className="flex items-center justify-between">
            <h2 id="today-plan" className="text-lg">Today&apos;s plan</h2>
            <Link href="/planner" className="text-sm font-medium text-forest hover:underline">
              Open planner
            </Link>
          </div>

          {orderedItems.length === 0 ? (
            <EmptyState
              className="mt-4 border-0 bg-transparent px-0 py-8"
              title="Nothing planned yet"
              description="Generate a day or a week that fits your diet, budget and the time you have."
              action={
                <Link href="/planner" className={buttonStyles({ size: "sm" })}>
                  Plan my day
                </Link>
              }
            />
          ) : (
            <ul className="mt-4 divide-y divide-line">
              {orderedItems.map((item) => (
                <li key={item.id} className="flex items-center gap-4 py-3">
                  <div className="w-20 shrink-0">
                    <p className="text-[0.68rem] font-semibold uppercase tracking-wide text-muted">
                      {titleCase(item.meal_type)}
                    </p>
                    <p className="text-xs text-muted">
                      {item.servings} serving{item.servings === 1 ? "" : "s"}
                    </p>
                  </div>
                  <div className="min-w-0 flex-1">
                    <Link
                      href={`/recipes/${item.recipe.id}`}
                      className="truncate font-medium text-forest-deep hover:underline"
                    >
                      {item.recipe.name}
                    </Link>
                    <p className="flex flex-wrap items-center gap-2 text-xs text-muted">
                      <span className="inline-flex items-center gap-1">
                        <Clock className="h-3 w-3" /> {item.recipe.total_minutes} min
                      </span>
                      <span className="inline-flex items-center gap-1">
                        <Flame className="h-3 w-3" />
                        {item.recipe.nutrition?.per_serving?.calories
                          ? `${Math.round(item.recipe.nutrition.per_serving.calories * item.servings)} kcal`
                          : "No nutrition data"}
                      </span>
                      <span>· {item.servings} serving{item.servings === 1 ? "" : "s"}</span>
                    </p>
                  </div>
                  <Link
                    href={`/cook/${item.recipe.id}`}
                    className="hidden shrink-0 text-sm font-medium text-accent-dark hover:underline sm:block"
                  >
                    Cook
                  </Link>
                </li>
              ))}
            </ul>
          )}
        </section>

        <section className="surface p-5 sm:p-6" aria-labelledby="today-nutrition">
          <div className="flex items-center justify-between">
            <h2 id="today-nutrition" className="text-lg">Nutrition</h2>
            <Link href="/nutrition" className="text-sm font-medium text-forest hover:underline">
              Details
            </Link>
          </div>
          <NutritionSummary
            className="mt-4"
            compact
            totals={data.nutrition.totals}
            targets={data.nutrition.targets}
            coverage={data.nutrition.coverage}
          />
          <p className="mt-4 text-xs leading-relaxed text-muted">
            Calculated from food-composition records for each ingredient. Unmatched ingredients are
            reported, never estimated.
          </p>
        </section>
      </div>

      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <Link href="/pantry" className="surface group p-5 transition-shadow hover:shadow-lift">
          <Package className="h-5 w-5 text-forest" aria-hidden />
          <p className="mt-3 font-display text-2xl">{data.pantry.count}</p>
          <p className="text-sm text-muted">items in your pantry</p>
          <p className="mt-2 text-xs text-accent-dark">
            {data.pantry.expiring_soon > 0
              ? `${data.pantry.expiring_soon} expiring soon`
              : "Nothing expiring soon"}
          </p>
        </Link>
        <Link href="/grocery" className="surface group p-5 transition-shadow hover:shadow-lift">
          <ShoppingBasket className="h-5 w-5 text-forest" aria-hidden />
          <p className="mt-3 font-display text-2xl">{data.grocery.latest?.items ?? 0}</p>
          <p className="text-sm text-muted">
            {data.grocery.latest ? `items on ${data.grocery.latest.name}` : "No open grocery list"}
          </p>
          <p className="mt-2 text-xs text-muted">{data.grocery.open_lists} open list(s)</p>
        </Link>
        <Link href="/notifications" className="surface group p-5 transition-shadow hover:shadow-lift">
          <Bell className="h-5 w-5 text-forest" aria-hidden />
          <p className="mt-3 font-display text-2xl">{data.reminders.length}</p>
          <p className="text-sm text-muted">upcoming reminders</p>
          <p className="mt-2 truncate text-xs text-muted">
            {data.reminders[0]?.title ?? "None scheduled"}
          </p>
        </Link>
        <Link href="/recipes#saved" className="surface group p-5 transition-shadow hover:shadow-lift">
          <Sparkles className="h-5 w-5 text-forest" aria-hidden />
          <p className="mt-3 font-display text-2xl">{data.saved_recipes.length}</p>
          <p className="text-sm text-muted">saved recipes</p>
          <p className="mt-2 text-xs text-muted">Ready when you are</p>
        </Link>
      </div>

      <section aria-labelledby="picks">
        <div className="mb-3 flex items-center justify-between">
          <div className="flex items-center gap-2">
            <ChefBroMascot size={28} />
            <h2 id="picks" className="text-lg">Chef&apos;s picks for you</h2>
          </div>
          <Link href="/recipes" className="text-sm font-medium text-forest hover:underline">
            All recipes <ArrowRight className="inline h-3.5 w-3.5" aria-hidden />
          </Link>
        </div>
        {data.recommendations.length === 0 ? (
          <EmptyState
            title="No picks yet"
            description="Add a few pantry items or finish onboarding so recommendations have something to work with."
            action={
              <Link href="/pantry" className={buttonStyles({ size: "sm", variant: "outline" })}>
                Add pantry items
              </Link>
            }
          />
        ) : (
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {data.recommendations.slice(0, 3).map((item) => (
              <div key={item.recipe.id} className="flex flex-col gap-2">
                <RecipeCard recipe={item.recipe} />
                <div className="flex flex-wrap items-center gap-1.5">
                  <Badge tone="gold">Match {Math.round(item.score * 100)}%</Badge>
                  {item.reasons.slice(0, 2).map((reason) => (
                    <span key={reason} className="text-xs text-muted">{reason}</span>
                  ))}
                </div>
              </div>
            ))}
          </div>
        )}
      </section>
    </div>
  );
}
