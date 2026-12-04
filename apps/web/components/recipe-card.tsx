"use client";

import { Bookmark, BookmarkCheck, Clock, Flame, Star, Users } from "lucide-react";
import Image from "next/image";
import Link from "next/link";

import { DishTile } from "@/components/dish-tile";
import { Badge } from "@/components/ui/badge";
import { api } from "@/lib/api";
import type { RecipeSummary } from "@chefbro/shared-types";
import { cn, DIFFICULTY_STYLES, titleCase } from "@/lib/utils";
import { useMutation, useQueryClient } from "@tanstack/react-query";

export function RecipeCard({
  recipe,
  showSave = true,
  className,
}: {
  recipe: RecipeSummary;
  showSave?: boolean;
  className?: string;
}) {
  const queryClient = useQueryClient();
  const saveMutation = useMutation({
    mutationFn: async () =>
      recipe.is_saved ? api.unsaveRecipe(recipe.id) : api.saveRecipe(recipe.id),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["recipes"] });
      void queryClient.invalidateQueries({ queryKey: ["recipe", recipe.id] });
      void queryClient.invalidateQueries({ queryKey: ["dashboard"] });
    },
  });

  const calories = recipe.nutrition?.per_serving?.calories;

  return (
    <article
      className={cn(
        "group relative flex flex-col overflow-hidden rounded-2xl border border-line bg-white shadow-card transition-transform duration-200 hover:-translate-y-0.5 hover:shadow-lift",
        className,
      )}
    >
      <Link href={`/recipes/${recipe.id}`} className="block focus-visible:outline-none">
        <div className="relative aspect-[16/10] w-full overflow-hidden bg-forest/10">
          {recipe.image_url ? (
            <Image
              src={recipe.image_url}
              alt={recipe.name}
              fill
              sizes="(max-width: 768px) 100vw, 320px"
              className="object-cover transition-transform duration-500 group-hover:scale-[1.03]"
            />
          ) : (
            <DishTile name={recipe.name} cuisine={recipe.cuisine} />
          )}
          <div className="absolute left-3 top-3 flex gap-1.5">
            <Badge tone="gold">{titleCase(recipe.cuisine)}</Badge>
            {recipe.is_generated ? <Badge tone="accent">AI recipe</Badge> : null}
          </div>
        </div>
      </Link>

      {showSave ? (
        <button
          type="button"
          onClick={(event) => {
            event.preventDefault();
            saveMutation.mutate();
          }}
          aria-label={recipe.is_saved ? `Remove ${recipe.name} from saved` : `Save ${recipe.name}`}
          aria-pressed={recipe.is_saved}
          className="absolute right-3 top-3 rounded-full bg-white/95 p-2 text-forest shadow-sm transition-colors hover:bg-white"
        >
          {recipe.is_saved ? (
            <BookmarkCheck className="h-4 w-4 text-accent-dark" />
          ) : (
            <Bookmark className="h-4 w-4" />
          )}
        </button>
      ) : null}

      <div className="flex flex-1 flex-col gap-2 p-4">
        <Link href={`/recipes/${recipe.id}`} className="focus-visible:outline-none">
          <h3 className="font-display text-lg leading-snug text-forest-deep group-hover:underline group-hover:decoration-accent group-hover:underline-offset-4">
            {recipe.name}
          </h3>
        </Link>
        <p className="line-clamp-2 text-sm text-muted">{recipe.description}</p>

        <div className="mt-auto flex flex-wrap items-center gap-x-3 gap-y-1.5 pt-1 text-xs font-medium text-muted">
          <span className="inline-flex items-center gap-1">
            <Clock className="h-3.5 w-3.5" /> {recipe.total_minutes} min
          </span>
          <span className="inline-flex items-center gap-1">
            <Users className="h-3.5 w-3.5" /> {recipe.servings}
          </span>
          {calories ? (
            <span className="inline-flex items-center gap-1">
              <Flame className="h-3.5 w-3.5" /> {Math.round(calories)} kcal
            </span>
          ) : (
            <span className="inline-flex items-center gap-1 text-muted/70">No nutrition data</span>
          )}
          {recipe.rating_count > 0 ? (
            <span className="inline-flex items-center gap-1">
              <Star className="h-3.5 w-3.5 fill-gold text-gold" />
              {(recipe.average_rating ?? 0).toFixed(1)} ({recipe.rating_count})
            </span>
          ) : null}
          <span
            className={cn(
              "ml-auto rounded-full px-2 py-0.5 text-[0.65rem] font-semibold uppercase",
              DIFFICULTY_STYLES[recipe.difficulty] ?? DIFFICULTY_STYLES.easy,
            )}
          >
            {recipe.difficulty}
          </span>
        </div>

        {recipe.allergens.length > 0 ? (
          <p className="text-[0.7rem] text-muted">
            Contains: {recipe.allergens.map(titleCase).join(", ")}
          </p>
        ) : null}
      </div>
    </article>
  );
}
