"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { AlertCircle, Plus, ShieldAlert, X } from "lucide-react";
import { useEffect, useState } from "react";

import { useAuth } from "@/components/providers";
import { PageHeader } from "@/components/empty-state";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Field, Input, Select } from "@/components/ui/field";
import { api } from "@/lib/api";
import { titleCase } from "@/lib/utils";
import { CUISINES, DIETARY_PATTERNS } from "@chefbro/shared-types";

const EXPERIENCE = ["beginner", "intermediate", "advanced", "professional"];
const GOALS = ["eat_healthier", "maintain", "lose_weight", "gain_muscle", "manage_condition"];

export default function ProfilePage() {
  const { me, refreshMe } = useAuth();
  const queryClient = useQueryClient();
  const [status, setStatus] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const [displayName, setDisplayName] = useState("");
  const [age, setAge] = useState("");
  const [household, setHousehold] = useState("2");
  const [experience, setExperience] = useState("beginner");
  const [goal, setGoal] = useState("eat_healthier");
  const [budget, setBudget] = useState("");
  const [currency, setCurrency] = useState("USD");
  const [timezone, setTimezone] = useState("UTC");

  const [diet, setDiet] = useState("omnivore");
  const [cuisines, setCuisines] = useState<string[]>([]);
  const [maxMinutes, setMaxMinutes] = useState("30");
  const [calories, setCalories] = useState("");
  const [protein, setProtein] = useState("");
  const [allergyDraft, setAllergyDraft] = useState("");

  useEffect(() => {
    if (!me) return;
    setDisplayName(me.profile.display_name ?? "");
    setAge(me.profile.age ? String(me.profile.age) : "");
    setHousehold(String(me.profile.household_size));
    setExperience(me.profile.cooking_experience);
    setGoal(me.profile.fitness_goal);
    setBudget(me.profile.daily_food_budget ? String(me.profile.daily_food_budget) : "");
    setCurrency(me.profile.currency);
    setTimezone(me.profile.timezone);
    setDiet(me.preferences.dietary_pattern);
    setCuisines(me.preferences.preferred_cuisines);
    setMaxMinutes(String(me.preferences.max_prep_minutes));
    setCalories(me.preferences.nutrition_targets.calories ? String(me.preferences.nutrition_targets.calories) : "");
    setProtein(me.preferences.nutrition_targets.protein_g ? String(me.preferences.nutrition_targets.protein_g) : "");
  }, [me]);

  const done = (message: string) => {
    setStatus(message);
    setError(null);
    window.setTimeout(() => setStatus(null), 2500);
    void refreshMe();
    void queryClient.invalidateQueries({ queryKey: ["dashboard"] });
  };

  const saveProfile = useMutation({
    mutationFn: () =>
      api.updateProfile({
        display_name: displayName,
        age: age ? Number(age) : null,
        household_size: Number(household),
        cooking_experience: experience,
        fitness_goal: goal,
        daily_food_budget: budget ? Number(budget) : null,
        currency: currency.toUpperCase(),
        timezone,
      }),
    onSuccess: () => done("Profile updated."),
    onError: (err) => setError(err instanceof Error ? err.message : "Could not save your profile."),
  });

  const savePreferences = useMutation({
    mutationFn: () => {
      const targets: Record<string, number> = {};
      if (calories) targets.calories = Number(calories);
      if (protein) targets.protein_g = Number(protein);
      return api.updatePreferences({
        dietary_pattern: diet,
        preferred_cuisines: cuisines,
        max_prep_minutes: Number(maxMinutes),
        nutrition_targets: targets,
      });
    },
    onSuccess: () => done("Food preferences updated."),
    onError: (err) => setError(err instanceof Error ? err.message : "Could not save your preferences."),
  });

  const addAllergy = useMutation({
    mutationFn: (name: string) => api.addAllergy(name),
    onSuccess: () => {
      setAllergyDraft("");
      done("Allergy added. It now blocks matching recipes everywhere.");
    },
    onError: (err) => setError(err instanceof Error ? err.message : "Could not add that allergy."),
  });

  const removeAllergy = useMutation({
    mutationFn: (id: string) => api.removeAllergy(id),
    onSuccess: () => done("Allergy removed."),
    onError: (err) => setError(err instanceof Error ? err.message : "Could not remove that allergy."),
  });

  if (!me) return <div className="h-64 skeleton" />;

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Profile"
        title={`Hello, ${me.profile.display_name || "chef"}`}
        description="These details drive portions, timings, filters and recommendations."
      />

      {status ? (
        <p role="status" className="rounded-xl border border-emerald-200 bg-emerald-50 px-3.5 py-2.5 text-sm text-emerald-800">
          {status}
        </p>
      ) : null}
      {error ? (
        <p role="alert" className="flex items-start gap-2 rounded-xl border border-red-200 bg-red-50 px-3.5 py-2.5 text-sm text-red-700">
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden /> {error}
        </p>
      ) : null}

      <div className="grid gap-4 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle>About you</CardTitle>
          </CardHeader>
          <CardContent>
            <form
              className="grid gap-3 sm:grid-cols-2"
              onSubmit={(event) => {
                event.preventDefault();
                saveProfile.mutate();
              }}
            >
              <Field label="Name" htmlFor="display-name" className="sm:col-span-2">
                <Input id="display-name" value={displayName} onChange={(event) => setDisplayName(event.target.value)} />
              </Field>
              <Field label="Age" htmlFor="age">
                <Input id="age" type="number" min={13} max={120} value={age} onChange={(event) => setAge(event.target.value)} />
              </Field>
              <Field label="Household size" htmlFor="household">
                <Input id="household" type="number" min={1} max={20} value={household} onChange={(event) => setHousehold(event.target.value)} />
              </Field>
              <Field label="Cooking experience" htmlFor="experience">
                <Select id="experience" value={experience} onChange={(event) => setExperience(event.target.value)}>
                  {EXPERIENCE.map((level) => (
                    <option key={level} value={level}>{titleCase(level)}</option>
                  ))}
                </Select>
              </Field>
              <Field label="Goal" htmlFor="goal">
                <Select id="goal" value={goal} onChange={(event) => setGoal(event.target.value)}>
                  {GOALS.map((option) => (
                    <option key={option} value={option}>{titleCase(option)}</option>
                  ))}
                </Select>
              </Field>
              <Field label="Daily food budget" htmlFor="budget">
                <Input id="budget" type="number" min={0} value={budget} onChange={(event) => setBudget(event.target.value)} placeholder="Optional" />
              </Field>
              <Field label="Currency" htmlFor="currency">
                <Select id="currency" value={currency} onChange={(event) => setCurrency(event.target.value)}>
                  {["USD", "EUR", "GBP", "INR", "AUD", "CAD", "SGD", "AED"].map((code) => (
                    <option key={code} value={code}>{code}</option>
                  ))}
                </Select>
              </Field>
              <Field label="Time zone" htmlFor="timezone" className="sm:col-span-2">
                <Input id="timezone" value={timezone} onChange={(event) => setTimezone(event.target.value)} />
              </Field>
              <div className="sm:col-span-2">
                <Button type="submit" loading={saveProfile.isPending}>Save profile</Button>
              </div>
            </form>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Food rules</CardTitle>
          </CardHeader>
          <CardContent>
            <form
              className="space-y-4"
              onSubmit={(event) => {
                event.preventDefault();
                savePreferences.mutate();
              }}
            >
              <Field label="Dietary pattern" htmlFor="diet">
                <Select id="diet" value={diet} onChange={(event) => setDiet(event.target.value)}>
                  {DIETARY_PATTERNS.map((pattern) => (
                    <option key={pattern} value={pattern}>{titleCase(pattern)}</option>
                  ))}
                </Select>
              </Field>

              <div>
                <p className="field-label">Cuisines you enjoy</p>
                <div className="flex flex-wrap gap-1.5">
                  {CUISINES.map((cuisine) => {
                    const active = cuisines.includes(cuisine);
                    return (
                      <button
                        key={cuisine}
                        type="button"
                        aria-pressed={active}
                        onClick={() =>
                          setCuisines((current) =>
                            current.includes(cuisine)
                              ? current.filter((item) => item !== cuisine)
                              : [...current, cuisine],
                          )
                        }
                        className={
                          active
                            ? "rounded-full border border-forest bg-forest px-3 py-1.5 text-xs font-medium text-cream"
                            : "rounded-full border border-line bg-white px-3 py-1.5 text-xs font-medium text-forest"
                        }
                      >
                        {titleCase(cuisine)}
                      </button>
                    );
                  })}
                </div>
              </div>

              <div className="grid grid-cols-2 gap-3">
                <Field label="Max cooking minutes" htmlFor="max-minutes">
                  <Input id="max-minutes" type="number" min={5} max={480} value={maxMinutes} onChange={(event) => setMaxMinutes(event.target.value)} />
                </Field>
                <Field label="Calorie target" htmlFor="calories">
                  <Input id="calories" type="number" min={800} max={6000} value={calories} onChange={(event) => setCalories(event.target.value)} placeholder="Optional" />
                </Field>
                <Field label="Protein target (g)" htmlFor="protein">
                  <Input id="protein" type="number" min={0} max={400} value={protein} onChange={(event) => setProtein(event.target.value)} placeholder="Optional" />
                </Field>
              </div>

              <Button type="submit" loading={savePreferences.isPending}>Save food rules</Button>
            </form>
          </CardContent>
        </Card>
      </div>

      <Card>
        <CardHeader>
          <CardTitle>Allergies — enforced server-side</CardTitle>
        </CardHeader>
        <CardContent>
          <p className="flex items-start gap-2 text-sm text-muted">
            <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0 text-accent-dark" aria-hidden />
            These are hard filters applied to search, planning, recommendations and chat. Keep them
            current — and still read packaging, since recipes use ingredient-level data.
          </p>

          <div className="mt-4 flex flex-wrap gap-1.5">
            {me.allergies.length === 0 ? (
              <p className="text-sm text-muted">No allergies recorded.</p>
            ) : (
              me.allergies.map((allergy) => (
                <span
                  key={allergy.id}
                  className="inline-flex items-center gap-1.5 rounded-full bg-accent-soft px-3 py-1 text-sm font-medium text-accent-dark"
                >
                  {titleCase(allergy.ingredient_name)}
                  <Badge tone="outline" className="bg-white/60">{allergy.severity}</Badge>
                  <button
                    type="button"
                    aria-label={`Remove ${allergy.ingredient_name} allergy`}
                    onClick={() => removeAllergy.mutate(allergy.id)}
                  >
                    <X className="h-3.5 w-3.5" />
                  </button>
                </span>
              ))
            )}
          </div>

          <form
            className="mt-4 flex gap-2 sm:max-w-md"
            onSubmit={(event) => {
              event.preventDefault();
              if (allergyDraft.trim().length >= 2) addAllergy.mutate(allergyDraft.trim().toLowerCase());
            }}
          >
            <Input
              value={allergyDraft}
              onChange={(event) => setAllergyDraft(event.target.value)}
              placeholder="e.g. peanuts"
              aria-label="Add an allergy"
            />
            <Button type="submit" variant="outline" loading={addAllergy.isPending}>
              <Plus className="h-4 w-4" aria-hidden /> Add
            </Button>
          </form>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Account</CardTitle>
        </CardHeader>
        <CardContent className="flex flex-wrap items-center gap-3 text-sm">
          <p className="text-muted">
            Signed in as <strong className="text-forest-deep">{me.email}</strong> · joined{" "}
            {new Date(me.created_at).toLocaleDateString()}
          </p>
          <Button
            variant="outline"
            className="ml-auto"
            onClick={async () => {
              try {
                const data = await api.exportData();
                const blob = new Blob([JSON.stringify(data.export, null, 2)], { type: "application/json" });
                const url = URL.createObjectURL(blob);
                const anchor = document.createElement("a");
                anchor.href = url;
                anchor.download = "chef-bro-export.json";
                anchor.click();
                URL.revokeObjectURL(url);
              } catch (err) {
                setError(err instanceof Error ? err.message : "Could not export your data.");
              }
            }}
          >
            Export my data
          </Button>
        </CardContent>
      </Card>
    </div>
  );
}
