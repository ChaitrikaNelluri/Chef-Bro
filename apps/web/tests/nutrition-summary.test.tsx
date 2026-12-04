import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { NutritionSummary } from "@/components/nutrition-summary";

describe("NutritionSummary", () => {
  it("shows calories against the daily target", () => {
    render(
      <NutritionSummary
        totals={{ calories: 1200, protein_g: 60, carbs_g: 140, fat_g: 40, fiber_g: 18 }}
        targets={{ calories: 2000, protein_g: 90 }}
        label="Today"
      />,
    );

    expect(screen.getByText("1200")).toBeInTheDocument();
    expect(screen.getByText(/800 kcal left of/)).toBeInTheDocument();
    expect(screen.getByText("60g")).toBeInTheDocument();
  });

  it("reports partial data instead of hiding it", () => {
    render(<NutritionSummary totals={{ calories: 300 }} coverage={0.5} />);
    expect(screen.getByText(/Partial data: 50%/i)).toBeInTheDocument();
  });

  it("says so when no target is configured", () => {
    render(<NutritionSummary totals={{ calories: 300 }} />);
    expect(screen.getByText(/No daily target set/i)).toBeInTheDocument();
  });
});
