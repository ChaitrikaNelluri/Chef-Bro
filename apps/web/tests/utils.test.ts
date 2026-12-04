import { describe, expect, it } from "vitest";

import { addDays, initials, nutrientUnit, relativeExpiry, titleCase } from "@/lib/utils";

describe("expiry helpers", () => {
  it("describes upcoming and past expiry in plain language", () => {
    expect(relativeExpiry(null)).toMatch(/no expiry/i);
    expect(relativeExpiry(0)).toBe("Expires today");
    expect(relativeExpiry(1)).toBe("Expires tomorrow");
    expect(relativeExpiry(5)).toBe("5 days left");
    expect(relativeExpiry(-2)).toBe("Expired 2 days ago");
  });

  it("adds days across a month boundary in UTC", () => {
    expect(addDays("2026-01-30", 3)).toBe("2026-02-02");
    expect(addDays("2026-02-28", 1)).toBe("2026-03-01");
  });
});

describe("presentation helpers", () => {
  it("builds initials from a name", () => {
    expect(initials("Alex Morgan")).toBe("AM");
    expect(initials("chef")).toBe("C");
  });

  it("turns snake_case nutrient keys into units", () => {
    expect(nutrientUnit("protein_g")).toBe("g");
    expect(nutrientUnit("sodium_mg")).toBe("mg");
    expect(titleCase("south-indian")).toBe("South Indian");
  });
});
