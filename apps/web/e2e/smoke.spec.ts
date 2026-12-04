import { expect, test } from "@playwright/test";

const DEMO = { email: "demo@chefbro.app", password: "chefbro123" };

test.describe("chef bro web", () => {
  test("landing page explains the product", async ({ page }) => {
    await page.goto("/");
    await expect(page.getByRole("heading", { level: 1 })).toContainText("Your Kitchen.");
    await expect(page.getByRole("link", { name: /start cooking/i })).toBeVisible();
    await page.screenshot({ path: "../../docs/screenshots/landing.png", fullPage: false });
  });

  test("demo user can sign in and see the dashboard", async ({ page }) => {
    await page.goto("/login");
    await page.getByLabel("Email").fill(DEMO.email);
    await page.getByLabel("Password").fill(DEMO.password);
    await page.getByRole("button", { name: /^sign in$/i }).click();

    await expect(page).toHaveURL(/\/dashboard$/, { timeout: 20_000 });
    await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
    await expect(page.getByText(/Today's plan/i)).toBeVisible();
    await page.waitForTimeout(600);
    await page.screenshot({ path: "../../docs/screenshots/dashboard.png", fullPage: false });
  });

  test("recipes list loads real catalogue data and opens a recipe", async ({ page }) => {
    await page.goto("/login");
    await page.getByLabel("Email").fill(DEMO.email);
    await page.getByLabel("Password").fill(DEMO.password);
    await page.getByRole("button", { name: /^sign in$/i }).click();
    await expect(page).toHaveURL(/\/dashboard$/, { timeout: 20_000 });

    await page.goto("/recipes");
    const firstRecipe = page.locator("article h3").first();
    await expect(firstRecipe).toBeVisible({ timeout: 15_000 });
    const name = (await firstRecipe.textContent())?.trim() ?? "";
    expect(name.length).toBeGreaterThan(2);
    await page.screenshot({ path: "../../docs/screenshots/recipes.png", fullPage: false });

    await firstRecipe.click();
    await expect(page.getByRole("heading", { level: 1 })).toContainText(name);
    await expect(page.getByText(/Method/i)).toBeVisible();
    await page.screenshot({ path: "../../docs/screenshots/recipe-detail.png", fullPage: false });
  });

  test("chat surfaces the AI configuration error instead of a fake answer", async ({ page }) => {
    await page.goto("/login");
    await page.getByLabel("Email").fill(DEMO.email);
    await page.getByLabel("Password").fill(DEMO.password);
    await page.getByRole("button", { name: /^sign in$/i }).click();
    await expect(page).toHaveURL(/\/dashboard$/, { timeout: 20_000 });

    await page.goto("/chat");
    await page.getByLabel("Message Chef Bro").fill("What can I cook with eggs?");
    await page.getByRole("button", { name: /send message/i }).click();
    await expect(page.getByText(/AI chef is not configured/i)).toBeVisible({ timeout: 20_000 });
  });
});
