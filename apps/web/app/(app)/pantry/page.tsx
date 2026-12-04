"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { AlertTriangle, Camera, Check, ChefHat, Clock3, Package, Plus, Trash2 } from "lucide-react";
import Link from "next/link";
import { useState } from "react";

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
import { cn, relativeExpiry, titleCase } from "@/lib/utils";
import type { PantryAlerts, PantryItem, RecipeSummary, VisionAnalysis } from "@chefbro/shared-types";

const UNITS = ["g", "kg", "ml", "l", "piece", "packet", "cup", "tbsp", "tsp"];

export default function PantryPage() {
  const queryClient = useQueryClient();
  const [name, setName] = useState("");
  const [quantity, setQuantity] = useState("1");
  const [unit, setUnit] = useState("g");
  const [expiry, setExpiry] = useState("");
  const [threshold, setThreshold] = useState("");
  const [formError, setFormError] = useState<string | null>(null);
  const [editing, setEditing] = useState<PantryItem | null>(null);
  const [editQuantity, setEditQuantity] = useState("");
  const [editExpiry, setEditExpiry] = useState("");
  const [scanOpen, setScanOpen] = useState(false);
  const [analysis, setAnalysis] = useState<VisionAnalysis | null>(null);
  const [scanError, setScanError] = useState<string | null>(null);
  const [selectedCandidates, setSelectedCandidates] = useState<string[]>([]);
  const [scanning, setScanning] = useState(false);

  const items = useQuery({ queryKey: ["pantry"], queryFn: () => api.pantry() });
  const alerts = useQuery<PantryAlerts>({ queryKey: ["pantry", "alerts"], queryFn: () => api.pantryAlerts() });
  const suggestions = useQuery({
    queryKey: ["pantry", "suggestions"],
    queryFn: () => api.pantrySuggestions(),
  });

  const invalidate = () => {
    void queryClient.invalidateQueries({ queryKey: ["pantry"] });
    void queryClient.invalidateQueries({ queryKey: ["dashboard"] });
  };

  const addItem = useMutation({
    mutationFn: () =>
      api.addPantryItem({
        name: name.trim(),
        quantity: Number(quantity),
        unit,
        expiry_date: expiry || null,
        low_stock_threshold: threshold ? Number(threshold) : null,
      }),
    onSuccess: () => {
      setName("");
      setQuantity("1");
      setExpiry("");
      setThreshold("");
      setFormError(null);
      invalidate();
    },
    onError: (err) => setFormError(err instanceof Error ? err.message : "Could not add that item."),
  });

  const updateItem = useMutation({
    mutationFn: (payload: { id: string; body: Record<string, unknown> }) =>
      api.updatePantryItem(payload.id, payload.body),
    onSuccess: () => {
      setEditing(null);
      invalidate();
    },
  });

  const deleteItem = useMutation({
    mutationFn: (id: string) => api.deletePantryItem(id),
    onSuccess: invalidate,
  });

  const live = (items.data ?? []).filter((item) => !item.consumed_at);
  const consumed = (items.data ?? []).filter((item) => item.consumed_at);

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="My kitchen"
        title="Pantry"
        description="What you own, what's about to turn, and what that makes possible tonight."
        actions={
          <>
            <Button
              variant="outline"
              onClick={() => {
                setScanOpen(true);
                setAnalysis(null);
                setScanError(null);
                setSelectedCandidates([]);
              }}
            >
              <Camera className="h-4 w-4" aria-hidden /> Scan a photo
            </Button>
            <Link href="/recipes" className="hidden sm:block">
              <Button variant="ghost">
                <ChefHat className="h-4 w-4" aria-hidden /> Cook from pantry
              </Button>
            </Link>
          </>
        }
      />

      <div className="grid gap-4 lg:grid-cols-[1.4fr_1fr]">
        <section className="surface p-5" aria-labelledby="add-item">
          <h2 id="add-item" className="text-lg">Add an item</h2>
          <form
            className="mt-3 grid gap-3 sm:grid-cols-2"
            onSubmit={(event) => {
              event.preventDefault();
              addItem.mutate();
            }}
          >
            <Field label="Ingredient" htmlFor="pantry-name" className="sm:col-span-2">
              <Input
                id="pantry-name"
                required
                maxLength={120}
                value={name}
                onChange={(event) => setName(event.target.value)}
                placeholder="Tomatoes"
              />
            </Field>
            <Field label="Quantity" htmlFor="pantry-qty">
              <Input
                id="pantry-qty"
                type="number"
                min={0.1}
                step="0.1"
                required
                value={quantity}
                onChange={(event) => setQuantity(event.target.value)}
              />
            </Field>
            <Field label="Unit" htmlFor="pantry-unit">
              <Select id="pantry-unit" value={unit} onChange={(event) => setUnit(event.target.value)}>
                {UNITS.map((option) => (
                  <option key={option} value={option}>{option}</option>
                ))}
              </Select>
            </Field>
            <Field label="Expiry date (optional)" htmlFor="pantry-expiry" hint="Left blank means unknown — Chef Bro won't guess it.">
              <Input
                id="pantry-expiry"
                type="date"
                value={expiry}
                onChange={(event) => setExpiry(event.target.value)}
              />
            </Field>
            <Field label="Low-stock alert below" htmlFor="pantry-threshold">
              <Input
                id="pantry-threshold"
                type="number"
                min={0}
                step="0.1"
                value={threshold}
                onChange={(event) => setThreshold(event.target.value)}
                placeholder="e.g. 200"
              />
            </Field>

            {formError ? (
              <p role="alert" className="sm:col-span-2 rounded-xl border border-red-200 bg-red-50 px-3.5 py-2.5 text-sm text-red-700">
                {formError}
              </p>
            ) : null}

            <div className="sm:col-span-2">
              <Button type="submit" loading={addItem.isPending} disabled={!name.trim()}>
                <Plus className="h-4 w-4" aria-hidden /> Add to pantry
              </Button>
            </div>
          </form>
        </section>

        <section className="space-y-3" aria-labelledby="alerts">
          <h2 id="alerts" className="text-lg">Needs attention</h2>
          {alerts.isLoading ? (
            <div className="h-40 skeleton" />
          ) : (
            <div className="space-y-2">
              {(alerts.data?.expired ?? []).slice(0, 3).map((item) => (
                <div key={item.id} className="flex items-start gap-2.5 rounded-xl border border-red-200 bg-red-50 px-3.5 py-2.5">
                  <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-red-700" aria-hidden />
                  <p className="text-sm text-red-800">
                    <strong className="capitalize">{item.name}</strong> {relativeExpiry(item.expires_in_days).toLowerCase()}.
                  </p>
                </div>
              ))}
              {(alerts.data?.expiring_soon ?? []).slice(0, 3).map((item) => (
                <div key={item.id} className="flex items-start gap-2.5 rounded-xl border border-gold/70 bg-gold-soft/50 px-3.5 py-2.5">
                  <Clock3 className="mt-0.5 h-4 w-4 shrink-0 text-forest" aria-hidden />
                  <p className="text-sm text-forest">
                    <strong className="capitalize">{item.name}</strong> — {relativeExpiry(item.expires_in_days).toLowerCase()}.
                  </p>
                </div>
              ))}
              {(alerts.data?.low_stock ?? []).slice(0, 3).map((item) => (
                <div key={item.id} className="flex items-start gap-2.5 rounded-xl border border-line bg-white px-3.5 py-2.5">
                  <Package className="mt-0.5 h-4 w-4 shrink-0 text-muted" aria-hidden />
                  <p className="text-sm text-forest">
                    <strong className="capitalize">{item.name}</strong> is running low ({item.quantity} {item.unit}).
                  </p>
                </div>
              ))}
              {(alerts.data?.expired.length ?? 0) +
                (alerts.data?.expiring_soon.length ?? 0) +
                (alerts.data?.low_stock.length ?? 0) ===
              0 ? (
                <p className="rounded-xl border border-line bg-cream/50 px-3.5 py-3 text-sm text-muted">
                  Nothing expiring or running low. Nicely stocked.
                </p>
              ) : null}
            </div>
          )}
        </section>
      </div>

      <section aria-labelledby="items">
        <h2 id="items" className="text-lg">In the pantry</h2>
        {items.isLoading ? (
          <div className="mt-3 h-56 skeleton" />
        ) : live.length === 0 ? (
          <EmptyState
            className="mt-3"
            title="Your pantry is empty"
            description="Add what's in the fridge and Chef Bro can rank recipes by what you can cook right now."
          />
        ) : (
          <div className="mt-3 overflow-hidden rounded-2xl border border-line bg-white">
            <table className="w-full text-sm">
              <thead className="bg-cream/60 text-left text-xs uppercase tracking-wide text-muted">
                <tr>
                  <th scope="col" className="px-4 py-2.5 font-semibold">Item</th>
                  <th scope="col" className="px-4 py-2.5 font-semibold">Quantity</th>
                  <th scope="col" className="hidden px-4 py-2.5 font-semibold sm:table-cell">Expiry</th>
                  <th scope="col" className="px-4 py-2.5 text-right font-semibold">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-line/70">
                {live.map((item) => (
                  <tr key={item.id} className={cn(item.is_expired && "bg-red-50/40")}>
                    <td className="px-4 py-2.5">
                      <p className="font-medium capitalize text-forest-deep">{item.name}</p>
                      <p className="text-xs text-muted">{titleCase(item.category)}</p>
                    </td>
                    <td className="px-4 py-2.5 tabular-nums text-forest">
                      {item.quantity} {item.unit}
                      {item.is_low_stock ? (
                        <Badge tone="accent" className="ml-2">Low</Badge>
                      ) : null}
                    </td>
                    <td className="hidden px-4 py-2.5 text-xs sm:table-cell">
                      <span
                        className={cn(
                          item.is_expired
                            ? "text-red-700"
                            : (item.expires_in_days ?? 99) <= 3
                              ? "text-accent-dark"
                              : "text-muted",
                        )}
                      >
                        {relativeExpiry(item.expires_in_days)}
                      </span>
                    </td>
                    <td className="px-4 py-2.5">
                      <div className="flex items-center justify-end gap-1">
                        <Button
                          variant="ghost"
                          size="icon"
                          aria-label={`Mark ${item.name} consumed`}
                          onClick={() => updateItem.mutate({ id: item.id, body: { consumed: true } })}
                        >
                          <Check className="h-4 w-4" />
                        </Button>
                        <Button
                          variant="ghost"
                          size="sm"
                          onClick={() => {
                            setEditing(item);
                            setEditQuantity(String(item.quantity));
                            setEditExpiry(item.expiry_date ?? "");
                          }}
                        >
                          Edit
                        </Button>
                        <Button
                          variant="ghost"
                          size="icon"
                          aria-label={`Delete ${item.name}`}
                          onClick={() => deleteItem.mutate(item.id)}
                        >
                          <Trash2 className="h-4 w-4" />
                        </Button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>

      {suggestions.data && suggestions.data.length > 0 ? (
        <section aria-labelledby="pantry-recipes">
          <h2 id="pantry-recipes" className="text-lg">Cook this before it turns</h2>
          <ul className="mt-3 grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
            {suggestions.data.slice(0, 6).map((suggestion: { recipe: RecipeSummary; coverage: number; missing_ingredients: string[] }) => (
              <li key={suggestion.recipe.id} className="surface p-4">
                <div className="flex items-center justify-between">
                  <Badge tone="gold">{Math.round(suggestion.coverage * 100)}% from pantry</Badge>
                  <span className="text-xs text-muted">{suggestion.recipe.total_minutes} min</span>
                </div>
                <Link href={`/recipes/${suggestion.recipe.id}`} className="mt-2 block font-medium text-forest-deep hover:underline">
                  {suggestion.recipe.name}
                </Link>
                {suggestion.missing_ingredients.length > 0 ? (
                  <p className="mt-1 text-xs text-muted">Need: {suggestion.missing_ingredients.join(", ")}</p>
                ) : (
                  <p className="mt-1 text-xs text-emerald-700">Everything&apos;s in the pantry.</p>
                )}
              </li>
            ))}
          </ul>
        </section>
      ) : null}

      {consumed.length > 0 ? (
        <details className="surface p-4">
          <summary className="cursor-pointer text-sm font-medium text-forest">
            Consumed items ({consumed.length})
          </summary>
          <ul className="mt-3 space-y-1.5">
            {consumed.map((item) => (
              <li key={item.id} className="flex items-center justify-between text-sm text-muted">
                <span className="capitalize">{item.name}</span>
                <span className="text-xs">
                  {item.consumed_at ? new Date(item.consumed_at).toLocaleDateString() : ""}
                </span>
              </li>
            ))}
          </ul>
        </details>
      ) : null}

      <Dialog open={Boolean(editing)} onOpenChange={(open) => !open && setEditing(null)}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Edit {editing?.name}</DialogTitle>
            <DialogDescription>Update the amount left or correct the expiry date.</DialogDescription>
          </DialogHeader>
          {editing ? (
            <form
              className="space-y-4"
              onSubmit={(event) => {
                event.preventDefault();
                updateItem.mutate({
                  id: editing.id,
                  body: {
                    quantity: Number(editQuantity),
                    expiry_date: editExpiry || null,
                  },
                });
              }}
            >
              <Field label="Quantity" htmlFor="edit-qty" hint={`Currently measured in ${editing.unit}.`}>
                <Input
                  id="edit-qty"
                  type="number"
                  min={0.1}
                  step="0.1"
                  required
                  value={editQuantity}
                  onChange={(event) => setEditQuantity(event.target.value)}
                />
              </Field>
              <Field label="Expiry date" htmlFor="edit-expiry">
                <Input
                  id="edit-expiry"
                  type="date"
                  value={editExpiry}
                  onChange={(event) => setEditExpiry(event.target.value)}
                />
              </Field>
              <Button type="submit" className="w-full" loading={updateItem.isPending}>
                Save changes
              </Button>
            </form>
          ) : null}
        </DialogContent>
      </Dialog>

      <Dialog open={scanOpen} onOpenChange={setScanOpen}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Scan ingredients</DialogTitle>
            <DialogDescription>
              Chef Bro names what it can see and asks you to confirm. A photo cannot reveal quantities,
              hidden ingredients or allergens.
            </DialogDescription>
          </DialogHeader>

          <label className="flex cursor-pointer flex-col items-center gap-2 rounded-xl border border-dashed border-line bg-cream/50 px-4 py-6 text-center text-sm text-muted">
            <Camera className="h-6 w-6 text-forest" aria-hidden />
            <span className="font-medium text-forest">Choose a photo of your ingredients</span>
            <span className="text-xs">JPEG, PNG or WebP · up to 8 MB</span>
            <input
              type="file"
              accept="image/jpeg,image/png,image/webp"
              className="sr-only"
              onChange={async (event) => {
                const file = event.target.files?.[0];
                if (!file) return;
                setScanning(true);
                setScanError(null);
                setAnalysis(null);
                try {
                  const result = await api.analyzeImage(file);
                  setAnalysis(result);
                  setSelectedCandidates(result.candidates.map((candidate) => candidate.name));
                } catch (err) {
                  setScanError(
                    err instanceof Error
                      ? err.message
                      : "Could not analyse that image. Check that a vision-capable provider is configured.",
                  );
                } finally {
                  setScanning(false);
                }
              }}
            />
          </label>

          {scanning ? <p className="mt-3 text-sm text-muted">Looking closely…</p> : null}
          {scanError ? (
            <p role="alert" className="mt-3 rounded-xl border border-red-200 bg-red-50 px-3.5 py-2.5 text-sm text-red-700">
              {scanError}
            </p>
          ) : null}

          {analysis ? (
            <div className="mt-4 space-y-3">
              <div className="space-y-1.5">
                {analysis.candidates.length === 0 ? (
                  <p className="text-sm text-muted">No ingredients were identified with confidence.</p>
                ) : (
                  analysis.candidates.map((candidate) => {
                    const active = selectedCandidates.includes(candidate.name);
                    return (
                      <label
                        key={candidate.name}
                        className="flex items-center gap-2.5 rounded-xl border border-line px-3 py-2 text-sm"
                      >
                        <input
                          type="checkbox"
                          checked={active}
                          onChange={() =>
                            setSelectedCandidates((current) =>
                              current.includes(candidate.name)
                                ? current.filter((name) => name !== candidate.name)
                                : [...current, candidate.name],
                            )
                          }
                          className="h-4 w-4 rounded border-line accent-[#173B32]"
                        />
                        <span className="flex-1 capitalize text-forest-deep">{candidate.name}</span>
                        <Badge tone={candidate.confidence >= 0.75 ? "success" : "gold"}>
                          {Math.round(candidate.confidence * 100)}%
                        </Badge>
                      </label>
                    );
                  })
                )}
              </div>

              {analysis.uncertainties.length > 0 ? (
                <ul className="space-y-1 rounded-xl bg-gold-soft/50 px-3.5 py-2.5 text-xs text-forest">
                  {analysis.uncertainties.map((note) => (
                    <li key={note}>• {note}</li>
                  ))}
                </ul>
              ) : null}

              <p className="text-xs text-muted">{analysis.disclaimer}</p>

              <Button
                className="w-full"
                disabled={selectedCandidates.length === 0}
                onClick={async () => {
                  setScanning(true);
                  try {
                    await api.confirmImage(analysis.upload_id, selectedCandidates);
                    await Promise.all(
                      selectedCandidates.map((name) =>
                        api.addPantryItem({ name, quantity: 1, unit: "piece" }),
                      ),
                    );
                    setScanOpen(false);
                    invalidate();
                  } catch (err) {
                    setScanError(err instanceof Error ? err.message : "Could not add those items.");
                  } finally {
                    setScanning(false);
                  }
                }}
                loading={scanning}
              >
                <Plus className="h-4 w-4" aria-hidden /> Add {selectedCandidates.length} to pantry
              </Button>
              <p className="text-center text-[0.7rem] text-muted">
                Items are added as 1 piece each — adjust the quantities afterwards.
              </p>
            </div>
          ) : null}
        </DialogContent>
      </Dialog>
    </div>
  );
}
