"use client";

import { useMutation, useQuery } from "@tanstack/react-query";
import { ChefHat, Plus, Search, Sparkles, X } from "lucide-react";
import { useRouter } from "next/navigation";
import { useMemo, useState } from "react";

import { EmptyState, PageHeader } from "@/components/empty-state";
import { RecipeCard } from "@/components/recipe-card";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
  DialogTrigger,
} from "@/components/ui/dialog";
import { Field, Input, Select, Textarea } from "@/components/ui/field";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { api } from "@/lib/api";
import { titleCase } from "@/lib/utils";
import type { IngredientSearchResponse, RecipeSummary } from "@chefbro/shared-types";

const CUISINES = ["indian", "south-indian", "indo-chinese", "asian", "mediterranean", "italian", "global"];
const MEALS = ["breakfast", "lunch", "snack", "dinner"];
const DIFFICULTIES = ["easy", "medium", "hard"];

export default function RecipesPage() {
  const router = useRouter();
  const [q, setQ] = useState("");
  const [cuisine, setCuisine] = useState("");
  const [mealType, setMealType] = useState("");
  const [difficulty, setDifficulty] = useState("");
  const [maxMinutes, setMaxMinutes] = useState("");
  const [sort, setSort] = useState("relevance");

  const [ingredientInput, setIngredientInput] = useState("");
  const [ingredients, setIngredients] = useState<string[]>([]);
  const [usePantry, setUsePantry] = useState(true);
  const [ingredientMeal, setIngredientMeal] = useState("");
  const [ingredientMax, setIngredientMax] = useState("");
  const [matches, setMatches] = useState<IngredientSearchResponse | null>(null);

  const [generateOpen, setGenerateOpen] = useState(false);
  const [prompt, setPrompt] = useState("");
  const [servings, setServings] = useState("2");
  const [generateMinutes, setGenerateMinutes] = useState("30");
  const [generateError, setGenerateError] = useState<string | null>(null);

  const params = useMemo(
    () => ({
      q: q || undefined,
      cuisine: cuisine || undefined,
      meal_type: mealType || undefined,
      difficulty: difficulty || undefined,
      max_minutes: maxMinutes || undefined,
      sort,
      limit: 30,
    }),
    [q, cuisine, mealType, difficulty, maxMinutes, sort],
  );

  const recipes = useQuery({
    queryKey: ["recipes", params],
    queryFn: () => api.recipes(params),
  });

  const saved = useQuery({ queryKey: ["recipes", "saved"], queryFn: () => api.savedRecipes() });

  const searchIngredients = useMutation({
    mutationFn: () =>
      api.searchByIngredients({
        ingredients,
        include_pantry: usePantry,
        meal_type: ingredientMeal || undefined,
        max_minutes: ingredientMax ? Number(ingredientMax) : undefined,
        limit: 12,
      }),
    onSuccess: (data) => setMatches(data),
  });

  const generate = useMutation({
    mutationFn: () =>
      api.generateRecipe({
        prompt,
        servings: Number(servings),
        max_minutes: generateMinutes ? Number(generateMinutes) : undefined,
      }),
    onSuccess: (recipe) => {
      setGenerateOpen(false);
      setPrompt("");
      router.push(`/recipes/${recipe.id}`);
    },
    onError: (err) => setGenerateError(err instanceof Error ? err.message : "Could not generate a recipe."),
  });

  function addIngredient() {
    const clean = ingredientInput.trim().toLowerCase();
    if (!clean || ingredients.includes(clean)) {
      setIngredientInput("");
      return;
    }
    setIngredients([...ingredients, clean]);
    setIngredientInput("");
  }

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Discover"
        title="What are we cooking?"
        description="Search the catalogue, match what's already in your kitchen, or ask for something new."
        actions={
          <Dialog open={generateOpen} onOpenChange={setGenerateOpen}>
            <DialogTrigger asChild>
              <Button variant="accent">
                <Sparkles className="h-4 w-4" aria-hidden /> Generate a recipe
              </Button>
            </DialogTrigger>
            <DialogContent>
              <DialogHeader>
                <DialogTitle>Ask Chef Bro for a recipe</DialogTitle>
                <DialogDescription>
                  Generated recipes are saved to your catalogue, checked against your allergies and
                  nutrition-labelled from real ingredient data.
                </DialogDescription>
              </DialogHeader>
              <form
                className="space-y-4"
                onSubmit={(event) => {
                  event.preventDefault();
                  setGenerateError(null);
                  generate.mutate();
                }}
              >
                <Field label="What do you feel like?" htmlFor="prompt">
                  <Textarea
                    id="prompt"
                    required
                    minLength={5}
                    maxLength={500}
                    value={prompt}
                    onChange={(event) => setPrompt(event.target.value)}
                    placeholder="A high-protein vegetarian dinner with paneer, under 30 minutes"
                  />
                </Field>
                <div className="grid grid-cols-2 gap-3">
                  <Field label="Servings" htmlFor="servings">
                    <Input
                      id="servings"
                      type="number"
                      min={1}
                      max={12}
                      value={servings}
                      onChange={(event) => setServings(event.target.value)}
                    />
                  </Field>
                  <Field label="Max minutes" htmlFor="generate-minutes">
                    <Input
                      id="generate-minutes"
                      type="number"
                      min={5}
                      max={480}
                      value={generateMinutes}
                      onChange={(event) => setGenerateMinutes(event.target.value)}
                    />
                  </Field>
                </div>
                {generateError ? (
                  <p role="alert" className="rounded-xl border border-red-200 bg-red-50 px-3.5 py-2.5 text-sm text-red-700">
                    {generateError}
                  </p>
                ) : null}
                <Button type="submit" className="w-full" loading={generate.isPending}>
                  Generate with AI
                </Button>
                <p className="text-xs text-muted">
                  Needs a configured AI provider. Without one, the request fails with a clear
                  configuration error instead of a made-up recipe.
                </p>
              </form>
            </DialogContent>
          </Dialog>
        }
      />

      <Tabs defaultValue="discover">
        <TabsList>
          <TabsTrigger value="discover">Browse</TabsTrigger>
          <TabsTrigger value="ingredients">Cook what I have</TabsTrigger>
          <TabsTrigger value="saved">Saved</TabsTrigger>
        </TabsList>

        <TabsContent value="discover" className="space-y-4">
          <div className="surface grid gap-3 p-4 sm:grid-cols-2 lg:grid-cols-6">
            <div className="relative sm:col-span-2">
              <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted" aria-hidden />
              <Input
                value={q}
                onChange={(event) => setQ(event.target.value)}
                placeholder="Search recipes, ingredients…"
                className="pl-9"
                aria-label="Search recipes"
              />
            </div>
            <Select value={cuisine} onChange={(event) => setCuisine(event.target.value)} aria-label="Cuisine">
              <option value="">All cuisines</option>
              {CUISINES.map((item) => (
                <option key={item} value={item}>{titleCase(item)}</option>
              ))}
            </Select>
            <Select value={mealType} onChange={(event) => setMealType(event.target.value)} aria-label="Meal">
              <option value="">Any meal</option>
              {MEALS.map((item) => (
                <option key={item} value={item}>{titleCase(item)}</option>
              ))}
            </Select>
            <Select value={difficulty} onChange={(event) => setDifficulty(event.target.value)} aria-label="Difficulty">
              <option value="">Any difficulty</option>
              {DIFFICULTIES.map((item) => (
                <option key={item} value={item}>{titleCase(item)}</option>
              ))}
            </Select>
            <div className="grid grid-cols-2 gap-2">
              <Input
                type="number"
                min={5}
                max={480}
                value={maxMinutes}
                onChange={(event) => setMaxMinutes(event.target.value)}
                placeholder="Max min"
                aria-label="Maximum minutes"
              />
              <Select value={sort} onChange={(event) => setSort(event.target.value)} aria-label="Sort">
                <option value="relevance">Best</option>
                <option value="rating">Rated</option>
                <option value="quick">Quickest</option>
                <option value="newest">Newest</option>
              </Select>
            </div>
          </div>

          {recipes.isLoading ? (
            <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
              {Array.from({ length: 6 }).map((_, index) => (
                <div key={index} className="h-72 skeleton" />
              ))}
            </div>
          ) : recipes.error ? (
            <EmptyState
              mood="thinking"
              title="Couldn't load recipes"
              description={recipes.error instanceof Error ? recipes.error.message : "Check the API and try again."}
            />
          ) : recipes.data && recipes.data.items.length > 0 ? (
            <>
              <p className="text-sm text-muted">
                {recipes.data.total} recipe{recipes.data.total === 1 ? "" : "s"}
              </p>
              <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
                {recipes.data.items.map((recipe: RecipeSummary) => (
                  <RecipeCard key={recipe.id} recipe={recipe} />
                ))}
              </div>
            </>
          ) : (
            <EmptyState
              title="Nothing matched those filters"
              description="Try fewer filters, or tell Chef Bro what you have and let it suggest something."
            />
          )}
        </TabsContent>

        <TabsContent value="ingredients" className="space-y-4">
          <div className="surface p-5">
            <h2 className="text-lg">Ingredients you have</h2>
            <p className="mt-1 text-sm text-muted">
              Results are filtered against your allergies before ranking. Pantry items can be included
              automatically.
            </p>

            <form
              className="mt-4 flex flex-col gap-2 sm:flex-row"
              onSubmit={(event) => {
                event.preventDefault();
                addIngredient();
              }}
            >
              <Input
                value={ingredientInput}
                onChange={(event) => setIngredientInput(event.target.value)}
                placeholder="e.g. tomatoes"
                aria-label="Add an ingredient"
                className="flex-1"
              />
              <Button type="button" variant="outline" onClick={addIngredient}>
                <Plus className="h-4 w-4" aria-hidden /> Add
              </Button>
            </form>

            {ingredients.length > 0 ? (
              <div className="mt-3 flex flex-wrap gap-1.5">
                {ingredients.map((item) => (
                  <span
                    key={item}
                    className="inline-flex items-center gap-1 rounded-full bg-forest/5 px-2.5 py-1 text-xs font-medium text-forest"
                  >
                    {item}
                    <button
                      type="button"
                      onClick={() => setIngredients(ingredients.filter((entry) => entry !== item))}
                      aria-label={`Remove ${item}`}
                    >
                      <X className="h-3 w-3" />
                    </button>
                  </span>
                ))}
              </div>
            ) : null}

            <div className="mt-4 grid gap-3 sm:grid-cols-3">
              <Select value={ingredientMeal} onChange={(event) => setIngredientMeal(event.target.value)} aria-label="Meal">
                <option value="">Any meal</option>
                {MEALS.map((item) => (
                  <option key={item} value={item}>{titleCase(item)}</option>
                ))}
              </Select>
              <Input
                type="number"
                min={5}
                max={480}
                value={ingredientMax}
                onChange={(event) => setIngredientMax(event.target.value)}
                placeholder="Max minutes"
                aria-label="Maximum minutes"
              />
              <label className="inline-flex items-center gap-2 text-sm text-forest">
                <input
                  type="checkbox"
                  checked={usePantry}
                  onChange={(event) => setUsePantry(event.target.checked)}
                  className="h-4 w-4 rounded border-line accent-[#173B32]"
                />
                Include my pantry
              </label>
            </div>

            <Button
              className="mt-4"
              onClick={() => searchIngredients.mutate()}
              loading={searchIngredients.isPending}
              disabled={ingredients.length === 0}
            >
              <ChefHat className="h-4 w-4" aria-hidden /> Find recipes
            </Button>
          </div>

          {matches ? (
            matches.items.length === 0 ? (
              <EmptyState
                title="No recipe fits those ingredients yet"
                description="Try adding a staple like rice, eggs or onion, or ask Chef Bro to invent something."
              />
            ) : (
              <div className="space-y-3">
                {matches.blocked_by_allergy.length > 0 ? (
                  <p className="rounded-xl border border-gold/60 bg-gold-soft/50 px-3.5 py-2.5 text-sm text-forest">
                    Excluded because they conflict with your allergies:{" "}
                    {matches.blocked_by_allergy.map(titleCase).join(", ")}.
                  </p>
                ) : null}
                <div className="grid gap-4 sm:grid-cols-2">
                  {matches.items.map((match) => (
                    <div key={match.recipe.id} className="surface overflow-hidden">
                      <div className="flex items-center justify-between gap-2 border-b border-line bg-cream/40 px-4 py-2.5">
                        <Badge tone="gold">{Math.round(match.match_score * 100)}% match</Badge>
                        <span className="text-xs text-muted">{match.recipe.total_minutes} min</span>
                      </div>
                      <div className="p-4">
                        <h3 className="font-display text-lg">
                          <a href={`/recipes/${match.recipe.id}`} className="hover:underline">
                            {match.recipe.name}
                          </a>
                        </h3>
                        {match.matched_ingredients.length > 0 ? (
                          <p className="mt-2 text-xs text-muted">
                            <span className="font-semibold text-forest">You have:</span>{" "}
                            {match.matched_ingredients.join(", ")}
                          </p>
                        ) : null}
                        {match.missing_ingredients.length > 0 ? (
                          <p className="mt-1 text-xs text-muted">
                            <span className="font-semibold text-accent-dark">Still needed:</span>{" "}
                            {match.missing_ingredients.join(", ")}
                          </p>
                        ) : null}
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            )
          ) : null}
        </TabsContent>

        <TabsContent value="saved" className="space-y-4" id="saved">
          {saved.isLoading ? (
            <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
              {Array.from({ length: 3 }).map((_, index) => (
                <div key={index} className="h-72 skeleton" />
              ))}
            </div>
          ) : saved.data && saved.data.length > 0 ? (
            <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
              {saved.data.map((recipe) => (
                <RecipeCard key={recipe.id} recipe={recipe} />
              ))}
            </div>
          ) : (
            <EmptyState
              title="No saved recipes yet"
              description="Tap the bookmark on any recipe and it will wait for you here."
            />
          )}
        </TabsContent>
      </Tabs>
    </div>
  );
}
