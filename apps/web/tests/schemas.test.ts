import { describe, expect, it } from "vitest";

import { loginSchema, onboardingSchema, registerSchema } from "@chefbro/shared-types";

describe("auth schemas", () => {
  it("rejects a malformed email and short password", () => {
    const result = registerSchema.safeParse({
      email: "not-an-email",
      password: "short",
      display_name: "Alex",
    });
    expect(result.success).toBe(false);
    if (!result.success) {
      const fields = result.error.issues.map((issue) => issue.path[0]);
      expect(fields).toContain("email");
      expect(fields).toContain("password");
    }
  });

  it("accepts a valid login", () => {
    expect(loginSchema.safeParse({ email: "demo@chefbro.app", password: "chefbro123" }).success).toBe(true);
  });
});

describe("onboarding schema", () => {
  const base = {
    display_name: "Alex",
    cooking_experience: "beginner",
    household_size: "2",
    currency: "usd",
    fitness_goal: "eat_healthier",
    timezone: "UTC",
    dietary_pattern: "vegetarian",
    preferred_cuisines: ["indian"],
    excluded_ingredients: [],
    allergies: ["peanut"],
    max_prep_minutes: "30",
  };

  it("coerces numeric form fields", () => {
    const parsed = onboardingSchema.safeParse(base);
    expect(parsed.success).toBe(true);
    if (parsed.success) {
      expect(parsed.data.household_size).toBe(2);
      expect(parsed.data.max_prep_minutes).toBe(30);
    }
  });

  it("rejects an unknown dietary pattern", () => {
    const parsed = onboardingSchema.safeParse({ ...base, dietary_pattern: "carnivore-only" });
    expect(parsed.success).toBe(false);
  });
});
