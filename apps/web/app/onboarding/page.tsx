"use client";

import { useQueryClient } from "@tanstack/react-query";
import { AlertCircle, ArrowLeft, ArrowRight, Check, Plus, X } from "lucide-react";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";

import { ChefBroMascot, Logo } from "@/components/brand";
import { useAuth } from "@/components/providers";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input, Select } from "@/components/ui/field";
import { api } from "@/lib/api";
import { cn, titleCase } from "@/lib/utils";
import {
  COMMON_ALLERGENS,
  CUISINES,
  DIETARY_PATTERNS,
  MEAL_TYPES,
  onboardingSchema,
} from "@chefbro/shared-types";

const EXPERIENCE = ["beginner", "intermediate", "advanced", "professional"] as const;
const GOALS = ["eat_healthier", "maintain", "lose_weight", "gain_muscle", "manage_condition"] as const;

function Chip({
  active,
  children,
  onClick,
}: {
  active: boolean;
  children: React.ReactNode;
  onClick: () => void;
}) {
  return (
    <button
      type="button"
      onClick={onClick}
      aria-pressed={active}
      className={cn(
        "inline-flex items-center gap-1.5 rounded-full border px-3 py-1.5 text-sm font-medium transition-colors",
        active
          ? "border-forest bg-forest text-cream"
          : "border-line bg-white text-forest/80 hover:border-forest/30",
      )}
    >
      {active ? <Check className="h-3.5 w-3.5" aria-hidden /> : null}
      {children}
    </button>
  );
}

export default function OnboardingPage() {
  const { me, loading, refreshMe } = useAuth();
  const router = useRouter();
  const queryClient = useQueryClient();
  const [step, setStep] = useState(0);
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  const [displayName, setDisplayName] = useState("");
  const [age, setAge] = useState("");
  const [household, setHousehold] = useState("2");
  const [experience, setExperience] = useState<string>("beginner");
  const [timezone, setTimezone] = useState("UTC");
  const [currency, setCurrency] = useState("USD");
  const [budget, setBudget] = useState("");

  const [diet, setDiet] = useState<string>("omnivore");
  const [cuisines, setCuisines] = useState<string[]>([]);
  const [allergies, setAllergies] = useState<string[]>([]);
  const [allergyDraft, setAllergyDraft] = useState("");
  const [exclusions, setExclusions] = useState<string[]>([]);
  const [exclusionDraft, setExclusionDraft] = useState("");

  const [goal, setGoal] = useState<string>("eat_healthier");
  const [maxMinutes, setMaxMinutes] = useState(30);
  const [calories, setCalories] = useState("");
  const [protein, setProtein] = useState("");
  const [mealTimes, setMealTimes] = useState<Record<string, string>>({
    breakfast: "08:00",
    lunch: "13:00",
    snack: "17:00",
    dinner: "20:00",
  });

  useEffect(() => {
    if (me) {
      setDisplayName(me.profile.display_name ?? "");
      setAge(me.profile.age ? String(me.profile.age) : "");
      setHousehold(String(me.profile.household_size ?? 2));
      setExperience(me.profile.cooking_experience ?? "beginner");
      setTimezone(me.profile.timezone || Intl.DateTimeFormat().resolvedOptions().timeZone || "UTC");
      setCurrency(me.profile.currency || "USD");
      setBudget(me.profile.daily_food_budget ? String(me.profile.daily_food_budget) : "");
      setDiet(me.preferences.dietary_pattern ?? "omnivore");
      setCuisines(me.preferences.preferred_cuisines ?? []);
      setExclusions(me.preferences.excluded_ingredients ?? []);
      setAllergies(me.allergies.map((allergy) => allergy.ingredient_name));
      setMaxMinutes(me.preferences.max_prep_minutes ?? 30);
      setGoal(me.profile.fitness_goal ?? "eat_healthier");
    }
  }, [me]);

  useEffect(() => {
    if (!loading && !me) router.replace("/login?next=/onboarding");
  }, [loading, me, router]);

  const steps = ["You & your kitchen", "How you eat", "Goals & timing"];

  function addTag(value: string, list: string[], setList: (next: string[]) => void) {
    const clean = value.trim().toLowerCase();
    if (!clean || list.includes(clean)) return;
    setList([...list, clean]);
  }

  async function finish() {
    setError(null);
    const parsed = onboardingSchema.safeParse({
      display_name: displayName || me?.email.split("@")[0] || "Friend",
      age: age || undefined,
      cooking_experience: experience,
      household_size: household || 1,
      daily_food_budget: budget || undefined,
      currency,
      fitness_goal: goal,
      timezone,
      dietary_pattern: diet,
      preferred_cuisines: cuisines,
      excluded_ingredients: exclusions,
      allergies,
      max_prep_minutes: maxMinutes,
      calories_target: calories || undefined,
      protein_target: protein || undefined,
    });
    if (!parsed.success) {
      setError(parsed.error.issues[0]?.message ?? "Please check the highlighted fields.");
      return;
    }
    const values = parsed.data;
    setSaving(true);
    try {
      const targets: Record<string, number> = {};
      if (values.calories_target) targets.calories = values.calories_target;
      if (values.protein_target) targets.protein_g = values.protein_target;

      await api.updateMe({
        profile: {
          display_name: values.display_name,
          age: values.age ?? null,
          cooking_experience: values.cooking_experience,
          household_size: values.household_size,
          daily_food_budget: values.daily_food_budget ?? null,
          currency: values.currency.toUpperCase(),
          fitness_goal: values.fitness_goal,
          timezone: values.timezone,
          preferred_meal_times: Object.fromEntries(
            MEAL_TYPES.filter((slot) => mealTimes[slot]).map((slot) => [slot, mealTimes[slot]]),
          ),
          onboarding_completed: true,
        },
        preferences: {
          dietary_pattern: values.dietary_pattern,
          preferred_cuisines: values.preferred_cuisines,
          excluded_ingredients: values.excluded_ingredients,
          max_prep_minutes: values.max_prep_minutes,
          nutrition_targets: targets,
        },
      });

      const existing = new Set(me?.allergies.map((item) => item.ingredient_name) ?? []);
      await Promise.all(
        values.allergies
          .filter((name) => !existing.has(name))
          .map((name) => api.addAllergy(name)),
      );

      await refreshMe();
      queryClient.clear();
      router.replace("/dashboard");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not save your preferences.");
    } finally {
      setSaving(false);
    }
  }

  return (
    <div className="mx-auto flex min-h-screen w-full max-w-3xl flex-col px-4 py-8 sm:px-6">
      <header className="flex items-center justify-between">
        <Logo size={34} />
        <span className="text-xs font-medium text-muted">Step {step + 1} of {steps.length}</span>
      </header>

      <div className="mt-6 flex gap-2" aria-hidden>
        {steps.map((label, index) => (
          <div
            key={label}
            className={cn("h-1.5 flex-1 rounded-full", index <= step ? "bg-accent" : "bg-line")}
          />
        ))}
      </div>

      <div className="mt-8 flex-1">
        <div className="flex items-start gap-4">
          <ChefBroMascot size={56} mood={step === 2 ? "wink" : "happy"} />
          <div>
            <h1 className="text-2xl sm:text-3xl">{steps[step]}</h1>
            <p className="mt-1.5 text-sm text-muted">
              {step === 0
                ? "So portions, timings and shopping lists make sense from the first meal."
                : step === 1
                  ? "Chef Bro filters recipes on these rules in the backend — the AI can't override them."
                  : "Last bit: what you're aiming for and when you usually eat."}
            </p>
          </div>
        </div>

        <div className="mt-8 space-y-6">
          {step === 0 ? (
            <div className="grid gap-4 sm:grid-cols-2">
              <label className="block">
                <span className="field-label">Your name</span>
                <Input value={displayName} onChange={(event) => setDisplayName(event.target.value)} placeholder="Alex" />
              </label>
              <label className="block">
                <span className="field-label">Age (optional)</span>
                <Input
                  type="number"
                  min={13}
                  max={120}
                  value={age}
                  onChange={(event) => setAge(event.target.value)}
                  placeholder="22"
                />
              </label>
              <label className="block">
                <span className="field-label">Cooking for how many?</span>
                <Input
                  type="number"
                  min={1}
                  max={20}
                  value={household}
                  onChange={(event) => setHousehold(event.target.value)}
                />
              </label>
              <label className="block">
                <span className="field-label">Cooking experience</span>
                <Select value={experience} onChange={(event) => setExperience(event.target.value)}>
                  {EXPERIENCE.map((level) => (
                    <option key={level} value={level}>{titleCase(level)}</option>
                  ))}
                </Select>
              </label>
              <label className="block">
                <span className="field-label">Daily food budget (optional)</span>
                <div className="flex gap-2">
                  <Select value={currency} onChange={(event) => setCurrency(event.target.value)} className="w-28">
                    {["USD", "EUR", "GBP", "INR", "AUD", "CAD", "SGD", "AED"].map((code) => (
                      <option key={code} value={code}>{code}</option>
                    ))}
                  </Select>
                  <Input
                    type="number"
                    min={0}
                    value={budget}
                    onChange={(event) => setBudget(event.target.value)}
                    placeholder="15"
                  />
                </div>
              </label>
              <label className="block">
                <span className="field-label">Time zone</span>
                <Input value={timezone} onChange={(event) => setTimezone(event.target.value)} />
                <span className="mt-1 block text-xs text-muted">Used for reminders and meal days.</span>
              </label>
            </div>
          ) : null}

          {step === 1 ? (
            <div className="space-y-6">
              <div>
                <p className="field-label">Dietary pattern</p>
                <div className="flex flex-wrap gap-2">
                  {DIETARY_PATTERNS.map((pattern) => (
                    <Chip key={pattern} active={diet === pattern} onClick={() => setDiet(pattern)}>
                      {titleCase(pattern)}
                    </Chip>
                  ))}
                </div>
              </div>

              <div>
                <p className="field-label">Allergies (enforced, not suggested)</p>
                <div className="flex flex-wrap gap-2">
                  {COMMON_ALLERGENS.map((allergen) => (
                    <Chip
                      key={allergen}
                      active={allergies.includes(allergen)}
                      onClick={() =>
                        setAllergies((current) =>
                          current.includes(allergen)
                            ? current.filter((item) => item !== allergen)
                            : [...current, allergen],
                        )
                      }
                    >
                      {titleCase(allergen)}
                    </Chip>
                  ))}
                </div>
                <div className="mt-3 flex gap-2">
                  <Input
                    value={allergyDraft}
                    onChange={(event) => setAllergyDraft(event.target.value)}
                    placeholder="Something else, e.g. mustard"
                    onKeyDown={(event) => {
                      if (event.key === "Enter") {
                        event.preventDefault();
                        addTag(allergyDraft, allergies, setAllergies);
                        setAllergyDraft("");
                      }
                    }}
                  />
                  <Button
                    type="button"
                    variant="outline"
                    onClick={() => {
                      addTag(allergyDraft, allergies, setAllergies);
                      setAllergyDraft("");
                    }}
                  >
                    <Plus className="h-4 w-4" aria-hidden /> Add
                  </Button>
                </div>
                {allergies.length > 0 ? (
                  <div className="mt-3 flex flex-wrap gap-1.5">
                    {allergies.map((allergen) => (
                      <button
                        key={allergen}
                        type="button"
                        onClick={() => setAllergies((current) => current.filter((item) => item !== allergen))}
                        className="inline-flex items-center gap-1 rounded-full bg-accent-soft px-2.5 py-1 text-xs font-medium text-accent-dark"
                      >
                        {titleCase(allergen)}
                        <X className="h-3 w-3" aria-hidden />
                        <span className="sr-only">Remove</span>
                      </button>
                    ))}
                  </div>
                ) : null}
              </div>

              <div>
                <p className="field-label">Cuisines you enjoy</p>
                <div className="flex flex-wrap gap-2">
                  {CUISINES.map((cuisine) => (
                    <Chip
                      key={cuisine}
                      active={cuisines.includes(cuisine)}
                      onClick={() =>
                        setCuisines((current) =>
                          current.includes(cuisine)
                            ? current.filter((item) => item !== cuisine)
                            : [...current, cuisine],
                        )
                      }
                    >
                      {titleCase(cuisine)}
                    </Chip>
                  ))}
                </div>
              </div>

              <div>
                <p className="field-label">Ingredients you&apos;d rather avoid</p>
                <div className="flex gap-2">
                  <Input
                    value={exclusionDraft}
                    onChange={(event) => setExclusionDraft(event.target.value)}
                    placeholder="e.g. mushrooms, olives"
                    onKeyDown={(event) => {
                      if (event.key === "Enter") {
                        event.preventDefault();
                        addTag(exclusionDraft, exclusions, setExclusions);
                        setExclusionDraft("");
                      }
                    }}
                  />
                  <Button
                    type="button"
                    variant="outline"
                    onClick={() => {
                      addTag(exclusionDraft, exclusions, setExclusions);
                      setExclusionDraft("");
                    }}
                  >
                    Add
                  </Button>
                </div>
                {exclusions.length > 0 ? (
                  <div className="mt-2 flex flex-wrap gap-1.5">
                    {exclusions.map((item) => (
                      <button
                        key={item}
                        type="button"
                        onClick={() => setExclusions((current) => current.filter((entry) => entry !== item))}
                        className="inline-flex items-center gap-1 rounded-full border border-line bg-white px-2.5 py-1 text-xs text-forest"
                      >
                        {item}
                        <X className="h-3 w-3" aria-hidden />
                      </button>
                    ))}
                  </div>
                ) : null}
              </div>
            </div>
          ) : null}

          {step === 2 ? (
            <div className="space-y-6">
              <div>
                <p className="field-label">What are you working towards?</p>
                <div className="flex flex-wrap gap-2">
                  {GOALS.map((option) => (
                    <Chip key={option} active={goal === option} onClick={() => setGoal(option)}>
                      {titleCase(option)}
                    </Chip>
                  ))}
                </div>
              </div>

              <label className="block">
                <span className="field-label">
                  Time you&apos;ll spend cooking: <strong className="text-forest">{maxMinutes} min</strong>
                </span>
                <input
                  type="range"
                  min={10}
                  max={120}
                  step={5}
                  value={maxMinutes}
                  onChange={(event) => setMaxMinutes(Number(event.target.value))}
                  className="w-full accent-[#F28C45]"
                />
              </label>

              <div className="grid gap-4 sm:grid-cols-2">
                <label className="block">
                  <span className="field-label">Daily calorie target (optional)</span>
                  <Input
                    type="number"
                    min={800}
                    max={6000}
                    value={calories}
                    onChange={(event) => setCalories(event.target.value)}
                    placeholder="Leave blank to skip"
                  />
                </label>
                <label className="block">
                  <span className="field-label">Daily protein target, g (optional)</span>
                  <Input
                    type="number"
                    min={0}
                    max={400}
                    value={protein}
                    onChange={(event) => setProtein(event.target.value)}
                    placeholder="e.g. 90"
                  />
                </label>
              </div>

              <div>
                <p className="field-label">When do you usually eat?</p>
                <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
                  {MEAL_TYPES.map((slot) => (
                    <label key={slot} className="block">
                      <span className="mb-1 block text-xs font-medium text-muted">{titleCase(slot)}</span>
                      <Input
                        type="time"
                        value={mealTimes[slot] ?? ""}
                        onChange={(event) =>
                          setMealTimes((current) => ({ ...current, [slot]: event.target.value }))
                        }
                      />
                    </label>
                  ))}
                </div>
              </div>

              <div className="flex gap-2 rounded-xl border border-line bg-cream/60 px-3.5 py-3 text-xs text-muted">
                <Badge tone="neutral" className="h-fit">Note</Badge>
                Targets are optional. Chef Bro shows general wellness guidance and never diagnoses or
                prescribes a therapeutic diet.
              </div>
            </div>
          ) : null}
        </div>

        {error ? (
          <p role="alert" className="mt-6 flex items-start gap-2 rounded-xl border border-red-200 bg-red-50 px-3.5 py-2.5 text-sm text-red-700">
            <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden />
            {error}
          </p>
        ) : null}
      </div>

      <footer className="mt-8 flex items-center justify-between gap-3 border-t border-line pt-5">
        <Button
          type="button"
          variant="ghost"
          onClick={() => setStep((current) => Math.max(current - 1, 0))}
          disabled={step === 0}
        >
          <ArrowLeft className="h-4 w-4" aria-hidden /> Back
        </Button>
        {step < steps.length - 1 ? (
          <Button type="button" onClick={() => setStep((current) => current + 1)}>
            Continue <ArrowRight className="h-4 w-4" aria-hidden />
          </Button>
        ) : (
          <Button type="button" onClick={finish} loading={saving} size="lg">
            Start cooking
          </Button>
        )}
      </footer>
    </div>
  );
}
