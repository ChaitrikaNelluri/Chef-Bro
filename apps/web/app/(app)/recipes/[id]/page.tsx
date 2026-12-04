"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  ArrowLeft,
  Bookmark,
  BookmarkCheck,
  ChefHat,
  Clock,
  Flame,
  Minus,
  Plus,
  Star,
  Timer,
  Users,
  Utensils,
} from "lucide-react";
import Link from "next/link";
import { useParams } from "next/navigation";
import { useState } from "react";

import { DishTile } from "@/components/dish-tile";
import { EmptyState } from "@/components/empty-state";
import { Badge } from "@/components/ui/badge";
import { Button, buttonStyles } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { api } from "@/lib/api";
import { cn, formatNumber, nutrientLabel, nutrientUnit, titleCase } from "@/lib/utils";
import type { RecipeDetail } from "@chefbro/shared-types";

export default function RecipeDetailPage() {
  const params = useParams<{ id: string }>();
  const recipeId = params.id;
  const queryClient = useQueryClient();
  const [servings, setServings] = useState<number | null>(null);
  const [rating, setRating] = useState<number | null>(null);

  const { data: recipe, isLoading, error } = useQuery<RecipeDetail>({
    queryKey: ["recipe", recipeId],
    queryFn: () => api.recipe(recipeId),
  });

  const save = useMutation({
    mutationFn: async () => (recipe?.is_saved ? api.unsaveRecipe(recipeId) : api.saveRecipe(recipeId)),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["recipe", recipeId] });
      void queryClient.invalidateQueries({ queryKey: ["recipes"] });
    },
  });

  const rate = useMutation({
    mutationFn: (value: number) => api.rateRecipe(recipeId, value),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["recipe", recipeId] });
      void queryClient.invalidateQueries({ queryKey: ["recipes"] });
    },
  });

  if (isLoading) {
    return (
      <div className="space-y-4">
        <div className="h-10 w-40 skeleton" />
        <div className="h-64 skeleton" />
        <div className="grid gap-4 lg:grid-cols-3">
          <div className="h-80 skeleton lg:col-span-2" />
          <div className="h-80 skeleton" />
        </div>
      </div>
    );
  }

  if (error || !recipe) {
    return (
      <EmptyState
        mood="thinking"
        title="Recipe not found"
        description={error instanceof Error ? error.message : "This recipe may have been removed."}
        action={
          <Link href="/recipes" className={buttonStyles({ variant: "outline" })}>
            Back to recipes
          </Link>
        }
      />
    );
  }

  const chosenServings = servings ?? recipe.servings;
  const factor = chosenServings / recipe.servings;
  const nutrition = recipe.nutrition;

  return (
    <div className="space-y-6">
      <Link href="/recipes" className="inline-flex items-center gap-1.5 text-sm font-medium text-muted hover:text-forest">
        <ArrowLeft className="h-4 w-4" aria-hidden /> All recipes
      </Link>

      <div className="surface overflow-hidden">
        <div className="grid lg:grid-cols-[1.1fr_1fr]">
          <div className="relative aspect-[16/10] w-full lg:aspect-auto lg:h-full lg:min-h-72">
            {recipe.image_url ? (
              // eslint-disable-next-line @next/next/no-img-element
              <img src={recipe.image_url} alt={recipe.name} className="h-full w-full object-cover" />
            ) : (
              <DishTile name={recipe.name} cuisine={recipe.cuisine} size="lg" />
            )}
          </div>
          <div className="flex flex-col p-6 sm:p-8">
            <div className="flex flex-wrap gap-1.5">
              <Badge tone="gold">{titleCase(recipe.cuisine)}</Badge>
              {recipe.meal_types.map((meal) => (
                <Badge key={meal} tone="neutral">{titleCase(meal)}</Badge>
              ))}
              {recipe.is_generated ? <Badge tone="accent">AI generated</Badge> : null}
            </div>
            <h1 className="mt-3 text-3xl sm:text-4xl">{recipe.name}</h1>
            <p className="mt-2 text-muted">{recipe.description}</p>

            <dl className="mt-5 grid grid-cols-2 gap-3 text-sm sm:grid-cols-4">
              <div>
                <dt className="text-xs uppercase tracking-wide text-muted">Total</dt>
                <dd className="mt-0.5 flex items-center gap-1 font-medium text-forest-deep">
                  <Clock className="h-3.5 w-3.5" aria-hidden /> {recipe.total_minutes} min
                </dd>
              </div>
              <div>
                <dt className="text-xs uppercase tracking-wide text-muted">Difficulty</dt>
                <dd className="mt-0.5 font-medium capitalize text-forest-deep">{recipe.difficulty}</dd>
              </div>
              <div>
                <dt className="text-xs uppercase tracking-wide text-muted">Rating</dt>
                <dd className="mt-0.5 flex items-center gap-1 font-medium text-forest-deep">
                  <Star className="h-3.5 w-3.5 fill-gold text-gold" aria-hidden />
                  {recipe.rating_count > 0
                    ? `${(recipe.average_rating ?? 0).toFixed(1)} (${recipe.rating_count})`
                    : "Not rated"}
                </dd>
              </div>
              <div>
                <dt className="text-xs uppercase tracking-wide text-muted">Cost / serving</dt>
                <dd className="mt-0.5 font-medium text-forest-deep">
                  {recipe.estimated_cost_per_serving !== null
                    ? `≈ ${recipe.estimated_cost_per_serving.toFixed(2)}`
                    : "No price data"}
                </dd>
              </div>
            </dl>

            {recipe.allergens.length > 0 ? (
              <p className="mt-4 rounded-xl border border-accent/30 bg-accent-soft/50 px-3.5 py-2.5 text-sm text-accent-dark">
                <strong>Contains:</strong> {recipe.allergens.map(titleCase).join(", ")}. Values are
                derived from ingredient records — always check packaging.
              </p>
            ) : null}

            <div className="mt-auto flex flex-wrap items-center gap-2 pt-6">
              <Link
                href={`/cook/${recipe.id}?servings=${chosenServings}`}
                className={buttonStyles({ size: "md" })}
              >
                <ChefHat className="h-4 w-4" aria-hidden /> Start cooking
              </Link>
              <Button variant="outline" onClick={() => save.mutate()} loading={save.isPending}>
                {recipe.is_saved ? (
                  <>
                    <BookmarkCheck className="h-4 w-4 text-accent-dark" aria-hidden /> Saved
                  </>
                ) : (
                  <>
                    <Bookmark className="h-4 w-4" aria-hidden /> Save
                  </>
                )}
              </Button>
            </div>
          </div>
        </div>
      </div>

      <div className="grid gap-4 lg:grid-cols-3">
        <Card className="lg:col-span-1">
          <CardHeader className="flex-row items-center justify-between">
            <CardTitle>Ingredients</CardTitle>
            <div className="flex items-center gap-1.5">
              <button
                type="button"
                aria-label="Fewer servings"
                onClick={() => setServings(Math.max(chosenServings - 1, 1))}
                className="rounded-full border border-line p-1 text-forest hover:bg-cream"
              >
                <Minus className="h-3.5 w-3.5" />
              </button>
              <span className="inline-flex items-center gap-1 text-sm font-medium text-forest">
                <Users className="h-3.5 w-3.5" aria-hidden /> {chosenServings}
              </span>
              <button
                type="button"
                aria-label="More servings"
                onClick={() => setServings(Math.min(chosenServings + 1, 12))}
                className="rounded-full border border-line p-1 text-forest hover:bg-cream"
              >
                <Plus className="h-3.5 w-3.5" />
              </button>
            </div>
          </CardHeader>
          <CardContent>
            <ul className="divide-y divide-line/70">
              {recipe.ingredients.map((ingredient) => (
                <li key={ingredient.id} className="flex items-baseline justify-between gap-3 py-2 text-sm">
                  <span className="capitalize text-forest-deep">
                    {ingredient.name}
                    {ingredient.optional ? <span className="ml-1 text-xs text-muted">(optional)</span> : null}
                  </span>
                  <span className="shrink-0 tabular-nums text-muted">
                    {formatNumber(ingredient.quantity * factor, ingredient.quantity * factor % 1 === 0 ? 0 : 1)}{" "}
                    {ingredient.unit}
                  </span>
                </li>
              ))}
            </ul>
            <p className="mt-3 text-xs text-muted">
              Quantities scaled for {chosenServings} serving{chosenServings === 1 ? "" : "s"}.
            </p>
          </CardContent>
        </Card>

        <Card className="lg:col-span-2">
          <CardHeader>
            <CardTitle>Method</CardTitle>
          </CardHeader>
          <CardContent>
            <ol className="space-y-4">
              {recipe.steps.map((step, index) => (
                <li key={index} className="flex gap-3">
                  <span className="flex h-7 w-7 shrink-0 items-center justify-center rounded-full bg-forest text-xs font-semibold text-cream">
                    {index + 1}
                  </span>
                  <div>
                    <p className="text-sm leading-relaxed text-ink">{step.text}</p>
                    <div className="mt-1 flex flex-wrap items-center gap-2">
                      {step.duration_seconds ? (
                        <span className="inline-flex items-center gap-1 text-xs text-muted">
                          <Timer className="h-3 w-3" aria-hidden /> {Math.round(step.duration_seconds / 60)} min
                        </span>
                      ) : null}
                      {step.tip ? (
                        <span className="rounded-full bg-gold-soft px-2 py-0.5 text-[0.68rem] text-forest">
                          Chef tip: {step.tip}
                        </span>
                      ) : null}
                    </div>
                  </div>
                </li>
              ))}
            </ol>
          </CardContent>
        </Card>
      </div>

      <div className="grid gap-4 lg:grid-cols-3">
        <Card className="lg:col-span-2">
          <CardHeader>
            <CardTitle>Estimated nutrition</CardTitle>
          </CardHeader>
          <CardContent>
            {nutrition && Object.keys(nutrition.per_serving).length > 0 ? (
              <>
                <p className="text-xs text-muted">Per serving, from ingredient food records.</p>
                <dl className="mt-3 grid grid-cols-2 gap-x-6 gap-y-3 sm:grid-cols-3">
                  {Object.entries(nutrition.per_serving)
                    .filter(([key]) => key !== "calories" || true)
                    .slice(0, 12)
                    .map(([key, value]) => (
                      <div key={key} className="border-b border-line/60 pb-2">
                        <dt className="text-xs uppercase tracking-wide text-muted">{nutrientLabel(key)}</dt>
                        <dd className="text-sm font-medium text-forest-deep">
                          {formatNumber(value, value % 1 === 0 ? 0 : 1)} {nutrientUnit(key)}
                        </dd>
                      </div>
                    ))}
                </dl>
                {nutrition.coverage < 1 ? (
                  <p className="mt-3 rounded-xl border border-gold/60 bg-gold-soft/40 px-3.5 py-2.5 text-xs text-forest">
                    Nutrition covers {Math.round(nutrition.coverage * 100)}% of the ingredients by weight.
                    Unmatched ingredients are excluded rather than estimated.
                  </p>
                ) : null}
              </>
            ) : (
              <p className="text-sm text-muted">
                No nutrition data is available for this recipe yet. Chef Bro never estimates numbers
                without food records.
              </p>
            )}
          </CardContent>
        </Card>

        <div className="space-y-4">
          <Card>
            <CardHeader>
              <CardTitle>Storage</CardTitle>
            </CardHeader>
            <CardContent>
              <p className="text-sm leading-relaxed text-muted">
                {recipe.storage_instructions || "No storage guidance recorded for this recipe."}
              </p>
            </CardContent>
          </Card>
          <Card>
            <CardHeader>
              <CardTitle>Rate this recipe</CardTitle>
            </CardHeader>
            <CardContent>
              <div className="flex gap-1">
                {[1, 2, 3, 4, 5].map((value) => (
                  <button
                    key={value}
                    type="button"
                    aria-label={`Rate ${value} out of 5`}
                    onClick={() => {
                      setRating(value);
                      rate.mutate(value);
                    }}
                    className="rounded p-0.5"
                  >
                    <Star
                      className={cn(
                        "h-6 w-6 transition-colors",
                        (rating ?? 0) >= value ? "fill-gold text-gold" : "text-line",
                      )}
                    />
                  </button>
                ))}
              </div>
              <p className="mt-2 text-xs text-muted">
                Ratings feed the popularity score in recommendations.
              </p>
              <p className="mt-3 flex items-center gap-1.5 text-xs text-muted">
                <Utensils className="h-3.5 w-3.5" aria-hidden /> Source: {recipe.source || "Chef Bro catalogue"}
              </p>
              <p className="mt-1 flex items-center gap-1.5 text-xs text-muted">
                <Flame className="h-3.5 w-3.5" aria-hidden /> Prep {recipe.prep_minutes} min · cook{" "}
                {recipe.cook_minutes} min
              </p>
            </CardContent>
          </Card>
        </div>
      </div>
    </div>
  );
}
