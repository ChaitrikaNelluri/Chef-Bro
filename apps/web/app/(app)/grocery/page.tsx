"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Check, Plus, ShoppingBasket, Trash2 } from "lucide-react";
import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useEffect, useState } from "react";

import { EmptyState, PageHeader } from "@/components/empty-state";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input, Select } from "@/components/ui/field";
import { api } from "@/lib/api";
import { cn, titleCase } from "@/lib/utils";
import type { GroceryList, GroceryListSummary, MealPlan } from "@chefbro/shared-types";

const UNITS = ["g", "kg", "ml", "l", "piece", "packet", "bunch", "can"];

function GroceryContent() {
  const params = useSearchParams();
  const router = useRouter();
  const queryClient = useQueryClient();

  const lists = useQuery({ queryKey: ["grocery-lists"], queryFn: () => api.groceryLists() });
  const plans = useQuery({ queryKey: ["meal-plans"], queryFn: () => api.mealPlans() });

  const [selectedId, setSelectedId] = useState<string | null>(params.get("list"));
  const [itemName, setItemName] = useState("");
  const [itemQty, setItemQty] = useState("1");
  const [itemUnit, setItemUnit] = useState("piece");
  const [planId, setPlanId] = useState("");
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const fromUrl = params.get("list");
    if (fromUrl) setSelectedId(fromUrl);
  }, [params]);

  useEffect(() => {
    if (!selectedId && lists.data && lists.data.length > 0) {
      setSelectedId(lists.data[0].id);
    }
  }, [lists.data, selectedId]);

  const list = useQuery<GroceryList>({
    queryKey: ["grocery-list", selectedId],
    queryFn: () => api.groceryList(selectedId as string),
    enabled: Boolean(selectedId),
  });

  const refresh = () => {
    void queryClient.invalidateQueries({ queryKey: ["grocery-lists"] });
    void queryClient.invalidateQueries({ queryKey: ["grocery-list", selectedId] });
    void queryClient.invalidateQueries({ queryKey: ["dashboard"] });
  };

  const createFromPlan = useMutation({
    mutationFn: () => api.createGroceryList({ meal_plan_id: planId || undefined }),
    onSuccess: (created) => {
      setSelectedId(created.id);
      setError(null);
      router.replace(`/grocery?list=${created.id}`);
      refresh();
    },
    onError: (err) => setError(err instanceof Error ? err.message : "Could not create the list."),
  });

  const addItem = useMutation({
    mutationFn: () =>
      api.addGroceryItem(selectedId as string, {
        name: itemName.trim(),
        quantity: Number(itemQty),
        unit: itemUnit,
      }),
    onSuccess: () => {
      setItemName("");
      setItemQty("1");
      setError(null);
      refresh();
    },
    onError: (err) => setError(err instanceof Error ? err.message : "Could not add that item."),
  });

  const toggleItem = useMutation({
    mutationFn: (payload: { id: string; purchased: boolean }) =>
      api.updateGroceryItem(selectedId as string, payload.id, { is_purchased: payload.purchased }),
    onSuccess: refresh,
  });

  const removeItem = useMutation({
    mutationFn: (id: string) => api.deleteGroceryItem(selectedId as string, id),
    onSuccess: refresh,
  });

  const removeList = useMutation({
    mutationFn: (id: string) => api.deleteGroceryList(id),
    onSuccess: () => {
      setSelectedId(null);
      refresh();
    },
  });

  const detail = list.data;
  const groups = detail ? Object.entries(detail.groups) : [];

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Grocery"
        title="Buy only what's missing"
        description="Lists are built from your meal plan minus the pantry, grouped by aisle when a category is known."
      />

      <div className="grid gap-4 lg:grid-cols-[1fr_1.6fr]">
        <div className="space-y-3">
          <section className="surface p-4">
            <h2 className="text-base">New list</h2>
            <div className="mt-3 space-y-2">
              <Select value={planId} onChange={(event) => setPlanId(event.target.value)} aria-label="Meal plan">
                <option value="">Empty list</option>
                {(plans.data ?? []).map((plan: MealPlan) => (
                  <option key={plan.id} value={plan.id}>
                    {plan.name} ({plan.start_date})
                  </option>
                ))}
              </Select>
              <Button className="w-full" onClick={() => createFromPlan.mutate()} loading={createFromPlan.isPending}>
                <Plus className="h-4 w-4" aria-hidden /> Create list
              </Button>
            </div>
          </section>

          <section className="surface overflow-hidden">
            <h2 className="border-b border-line px-4 py-3 text-base">Your lists</h2>
            {lists.isLoading ? (
              <div className="h-32 skeleton" />
            ) : (lists.data ?? []).length === 0 ? (
              <p className="px-4 py-4 text-sm text-muted">No lists yet.</p>
            ) : (
              <ul className="divide-y divide-line/70">
                {lists.data?.map((summary: GroceryListSummary) => (
                  <li key={summary.id}>
                    <button
                      type="button"
                      onClick={() => setSelectedId(summary.id)}
                      className={cn(
                        "flex w-full items-center justify-between gap-2 px-4 py-3 text-left text-sm transition-colors",
                        selectedId === summary.id ? "bg-cream" : "hover:bg-cream/60",
                      )}
                    >
                      <span className="min-w-0">
                        <span className="block truncate font-medium text-forest-deep">{summary.name}</span>
                        <span className="text-xs text-muted">
                          {summary.purchased_count}/{summary.item_count} bought
                        </span>
                      </span>
                      <Badge tone={summary.status === "completed" ? "success" : "neutral"}>
                        {titleCase(summary.status)}
                      </Badge>
                    </button>
                  </li>
                ))}
              </ul>
            )}
          </section>
        </div>

        <section className="surface flex flex-col overflow-hidden">
          {!selectedId ? (
            <EmptyState
              className="m-4 border-0"
              mood="wink"
              title="Pick a list"
              description="Create one from a meal plan and Chef Bro will subtract what you already have."
            />
          ) : list.isLoading ? (
            <div className="h-72 skeleton" />
          ) : list.error || !detail ? (
            <EmptyState
              className="m-4 border-0"
              mood="thinking"
              title="Couldn't load that list"
              description={list.error instanceof Error ? list.error.message : "Try again in a moment."}
            />
          ) : (
            <>
              <div className="flex flex-wrap items-center justify-between gap-2 border-b border-line px-5 py-4">
                <div>
                  <h2 className="text-lg">{detail.name}</h2>
                  <p className="text-sm text-muted">
                    {detail.purchased_count} of {detail.item_count} bought
                    {detail.estimated_total > 0
                      ? ` · ≈ ${detail.estimated_total.toFixed(2)} estimated`
                      : " · no price data"}
                  </p>
                </div>
                <Button
                  variant="ghost"
                  size="sm"
                  onClick={() => removeList.mutate(detail.id)}
                  loading={removeList.isPending}
                >
                  <Trash2 className="h-3.5 w-3.5" aria-hidden /> Delete list
                </Button>
              </div>

              <div className="min-h-0 flex-1 space-y-4 overflow-y-auto px-5 py-4">
                {groups.length === 0 ? (
                  <p className="text-sm text-muted">This list is empty. Add the first item below.</p>
                ) : (
                  groups.map(([category, items]) => (
                    <div key={category}>
                      <p className="eyebrow mb-2">{titleCase(category)}</p>
                      <ul className="space-y-1">
                        {items.map((item) => (
                          <li
                            key={item.id}
                            className="flex items-center gap-3 rounded-xl border border-line/70 px-3 py-2"
                          >
                            <button
                              type="button"
                              aria-label={item.is_purchased ? `Mark ${item.name} unbought` : `Mark ${item.name} bought`}
                              onClick={() => toggleItem.mutate({ id: item.id, purchased: !item.is_purchased })}
                              className={cn(
                                "flex h-5 w-5 shrink-0 items-center justify-center rounded-full border transition-colors",
                                item.is_purchased
                                  ? "border-forest bg-forest text-cream"
                                  : "border-line bg-white text-transparent hover:border-forest/40",
                              )}
                            >
                              <Check className="h-3 w-3" />
                            </button>
                            <span
                              className={cn(
                                "min-w-0 flex-1 truncate text-sm capitalize text-forest-deep",
                                item.is_purchased && "line-through opacity-60",
                              )}
                            >
                              {item.name}
                            </span>
                            <span className="shrink-0 text-xs tabular-nums text-muted">
                              {item.quantity} {item.unit}
                            </span>
                            <button
                              type="button"
                              aria-label={`Remove ${item.name}`}
                              onClick={() => removeItem.mutate(item.id)}
                              className="rounded p-1 text-muted hover:text-red-700"
                            >
                              <Trash2 className="h-3.5 w-3.5" />
                            </button>
                          </li>
                        ))}
                      </ul>
                    </div>
                  ))
                )}
              </div>

              <div className="border-t border-line bg-cream/40 px-5 py-3">
                {error ? (
                  <p role="alert" className="mb-2 text-sm text-red-700">{error}</p>
                ) : null}
                <form
                  className="flex flex-wrap gap-2"
                  onSubmit={(event) => {
                    event.preventDefault();
                    addItem.mutate();
                  }}
                >
                  <Input
                    value={itemName}
                    onChange={(event) => setItemName(event.target.value)}
                    placeholder="Add an item"
                    aria-label="Item name"
                    className="min-w-32 flex-1"
                  />
                  <Input
                    type="number"
                    min={0.1}
                    step="0.1"
                    value={itemQty}
                    onChange={(event) => setItemQty(event.target.value)}
                    aria-label="Quantity"
                    className="w-20"
                  />
                  <Select value={itemUnit} onChange={(event) => setItemUnit(event.target.value)} aria-label="Unit" className="w-24">
                    {UNITS.map((unit) => (
                      <option key={unit} value={unit}>{unit}</option>
                    ))}
                  </Select>
                  <Button type="submit" disabled={!itemName.trim()} loading={addItem.isPending}>
                    <ShoppingBasket className="h-4 w-4" aria-hidden /> Add
                  </Button>
                </form>
              </div>
            </>
          )}
        </section>
      </div>
    </div>
  );
}

export default function GroceryPage() {
  return (
    <Suspense fallback={<div className="h-64 skeleton" />}>
      <GroceryContent />
    </Suspense>
  );
}
