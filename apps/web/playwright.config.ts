import { defineConfig, devices } from "@playwright/test";

/**
 * End-to-end smoke tests. They need the API and the web dev server running:
 *
 *   backend: uvicorn app.main:app --port 8000   (seeded with `python -m app.seed --demo`)
 *   web:     npm run dev:web
 *
 * Override the target with PLAYWRIGHT_BASE_URL.
 */
export default defineConfig({
  testDir: "./e2e",
  timeout: 45_000,
  expect: { timeout: 10_000 },
  fullyParallel: false,
  retries: process.env.CI ? 1 : 0,
  workers: 1,
  reporter: [["list"]],
  use: {
    baseURL: process.env.PLAYWRIGHT_BASE_URL ?? "http://127.0.0.1:3000",
    trace: "retain-on-failure",
    screenshot: "only-on-failure",
    viewport: { width: 1440, height: 960 },
  },
  projects: [{ name: "chromium", use: { ...devices["Desktop Chrome"] } }],
});
