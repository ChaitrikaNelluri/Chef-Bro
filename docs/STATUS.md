# Implementation status

Last updated: 2026-12-03. This page is deliberately blunt: it separates **built**, **verified** and
**blocked on credentials that cannot be created here**. If a feature is not in the "verified" column,
treat it as untested no matter how finished the code looks.

## Verification legend

- **Verified** — exercised by an automated test or by a real HTTP/browser run in this environment.
- **Built, not run** — code and types are in place (typecheck/build pass) but the behaviour needs a
  credential, device or service this environment cannot provide.
- **Not built** — does not exist yet.

## Backend

| Area | State | Evidence |
| --- | --- | --- |
| Auth (register, login, refresh rotation, logout, reset) | Verified | `backend/tests/test_auth.py`, `test_authorization.py` |
| Profiles, preferences, allergies | Verified | `backend/tests/test_auth.py`, `test_safety.py` |
| Recipe catalogue, search, filters, detail | Verified | `test_recipes.py` |
| Ingredient matching + allergy blocking | Verified | `test_recipes.py`, `test_safety.py` |
| Hybrid recommendations + weights in response | Verified | `test_recipes.py`, research harness run |
| Nutrition (unit→gram, coverage, missing) | Verified | `test_nutrition.py` |
| Meal plans (daily/weekly, swap, servings, complete) | Verified | `test_meal_plans.py` |
| Grocery lists from plan minus pantry | Verified | `test_meal_plans.py` |
| Pantry CRUD, expiry/low-stock alerts | Verified | `test_pantry.py` |
| Notification scheduling, quiet hours, dedupe | Verified (DB + tick) | `test_notifications.py` |
| RAG ingestion (6 docs → 49 chunks) + retrieval | Verified (local embedder) | `test_rag.py` |
| Chat with tool calling | Verified against a fake provider | `test_chat.py` |
| Real LLM answers / streaming from a real model | **Built, not run** | needs `AI_PROVIDER` + key |
| Real recipe generation | **Built, not run** | needs `AI_PROVIDER` + key |
| Vision analysis | **Built, not run** | needs a vision-capable key; upload path is tested |
| FCM push delivery | **Built, not run** | needs `FCM_CREDENTIALS_FILE`; unconfigured sends are recorded as `outbox` / `fcm_not_configured` |
| Email password-reset delivery | **Built, not run** | no email provider configured → response says `delivery_configured: false` |
| PostgreSQL + pgvector runtime | **Built, not run** | no Docker/Postgres in this environment; SQLite is used for tests, pgvector branch unexercised |
| Celery worker/beat | **Built, not run** | needs Redis; the in-process scheduler is what runs in dev |

Backend suite: **76 passed** (`cd backend && .venv/bin/pytest -q`), ruff clean.

## Web (`apps/web`)

| Page | State |
| --- | --- |
| Landing | Verified in the cloud browser (screenshot) |
| Sign up / login / forgot / reset | Login + session verified in the browser; reset link page renders but no email can be delivered here |
| Onboarding (3 steps, allergies, targets) | Built; typechecked and rendered, form submit covered only by unit-level schema tests |
| Dashboard | Verified in the browser with seeded data (today's meals, nutrition, picks) |
| AI Chef chat (SSE, tools, citations, save-as-recipe) | Verified to the point of the API's honest `503 ai_not_configured`; a real streamed answer needs a key |
| Recipes (browse, filters, ingredient search, saved, generate dialog) | Verified in the browser (13 cards from the API); generation blocked on a key |
| Recipe detail (scaling, rating, save, nutrition coverage) | Built; typechecked; rendered |
| Meal planner (generate, swap, servings, complete, grocery) | Built; API covered by backend tests |
| Nutrition (daily, weekly, calculator) | Built; calculator API covered by backend tests |
| Pantry (CRUD, alerts, suggestions, photo confirm) | Built; APIs covered by backend tests |
| Grocery (lists from plan, aisle groups, purchase state) | Built; API covered by backend tests |
| Cooking mode (steps, timers, checklist, ask) | Built; sessions API covered by backend tests |
| Notifications (prefs, scheduled, history, test) | Built; API covered by backend tests |
| Profile / settings (export, delete account, reset personalisation) | Built; export/delete covered by backend tests |

Checks: `npm run typecheck --workspace @chefbro/web` → clean; `next build` → 22 static pages;
`vitest --run` → **11 passed**.

Playwright: `apps/web/e2e/smoke.spec.ts` + `playwright.config.ts` exist, but the headless browser
cannot start in this VM (`libglib-2.0.so.0` missing, no root to install deps), so the suite has
**not been executed**. The same flows were exercised manually through the cloud browser instead.

## Mobile (`apps/mobile`)

| Screen | State |
| --- | --- |
| Auth (SecureStore refresh token, login/register) | Built; typechecked |
| Onboarding (diet, allergies, household) | Built; typechecked |
| Home (today's plan, nutrition, pantry counts, picks) | Built; typechecked |
| Discover (search, recipe list) | Built; typechecked |
| AI Chef (streaming SSE) | Built; typechecked |
| Kitchen (pantry, camera scan + confirm, alerts) | Built; typechecked |
| Profile (push registration, sign out) | Built; typechecked |
| Recipe detail | Built; typechecked |

Checks: `tsc --noEmit` clean; `expo export --platform ios` bundles successfully (3.35 MB Hermes
bundle). **It has not been run on a simulator or device**, so layout, camera, permissions and push
behaviour are unverified. Push tokens also need an EAS project id and FCM credentials.

## Not built

- Voice interaction in cooking mode (requires a speech SDK and device testing).
- Barcode scanning for pantry entry (planned enhancement, explicitly out of the first release).
- Collaborative filtering (no interaction data yet; events are recorded for later).
- RAG and vision evaluation harnesses (protocols documented in `docs/RESEARCH.md`; only the
  recommendation harness is implemented).
- Web push (needs a service worker + VAPID keys); the in-app reminder list is the reliable surface.

## Next actions (in order)

1. Add `AI_PROVIDER` + key to `.env` and run the chat, generation and vision paths end-to-end.
2. Create a Firebase project, add `FCM_CREDENTIALS_FILE`, and verify delivery on a real device.
3. Bring up Postgres 16 + pgvector with `docker compose up db` and run `alembic upgrade head` to
   exercise the vector column and IVFFlat index.
4. Install Playwright's system dependencies on a machine with root (or in CI) and run
   `npx playwright test`.
5. Run the Expo app on a device, then wire Expo push tokens through the existing `/notifications/devices`
   endpoint.
