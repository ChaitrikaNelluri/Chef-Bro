# Development roadmap

Each phase ends with: files listed, decisions explained, tests run, and any unresolved issue stated
before the next phase starts. A phase is not "done" while a critical failure is open.

| Phase | Scope | Exit criteria |
| --- | --- | --- |
| 1. Foundation | PRD, architecture, ERD, API contract, monorepo, env templates, CI skeleton, Docker | repo builds, docs reviewed, `docker compose config` valid |
| 2. Backend foundation | config, DB, migrations, auth, profiles, preferences, allergies, health, tests | register/login/refresh/logout + isolation tests green |
| 3. Frontend foundation | design system, landing, auth, onboarding, dashboard shell, API client, mobile tabs | web builds, auth flow wired to real API |
| 4. AI Chef | provider abstraction, prompt, tools, SSE streaming, history, error paths | fake-provider tests: tool loop, streaming, allergy guard, 503 path |
| 5. Recipe intelligence | recipe schema, seeds, search, ingredient match, save/rate, details | ingredient search returns deterministic ranked results |
| 6. RAG | knowledge docs, chunker, embeddings, pgvector, retrieval, citations, eval harness | ingest + retrieve tests; citation ids always come from retrieval |
| 7. Nutrition & planning | composition data, calculator, daily/weekly, meal plans, replacement, logs | calculator unit tests, plan generation respects allergies/budget/time |
| 8. Pantry & grocery | inventory, expiry/low stock, pantry suggestions, plan→list | plan→list contains only missing items, duplicate merge tested |
| 9. Notifications | preferences, device tokens, scheduler, quiet hours, FCM | scheduler materialises due rows; no-send path is explicit |
| 10. Multimodal & cooking | uploads, vision adapter, confirmation, cooking sessions, timers | upload validation tests, session state tests |
| 11. Hardening | full test sweep, security review, perf, CI, deployment docs | CI green, deploy guide verified step-by-step |

## Sequence rationale

Auth before everything (every table is user-scoped). Recipes before recommendations (needs a
catalogue). Nutrition before planning (plans display nutrition). Pantry before grocery (subtraction
needs inventory). Notifications last among backend modules because they depend on plans and pantry.
Web before mobile so the API contract stabilises against one consumer first.

## Definition of done (per module)

1. Endpoints implemented behind auth with ownership checks.
2. Pydantic request/response models, no ORM objects leaked.
3. Domain errors mapped to stable codes.
4. Tests: happy path, validation failure, authorisation failure.
5. No secrets in responses or logs; no invented data.
6. Documented in `docs/API.md` and reflected in `docs/STATUS.md`.
7. UI wired to the real endpoint (mocks only behind `NEXT_PUBLIC_USE_FIXTURES=true`).

## Overall acceptance checklist

- [x] register / login / refresh / logout / reset
- [x] preferences + allergies, with allergy enforced server-side
- [x] chef answers, streams, persists history (provider required for real answers)
- [x] ingredient-based search
- [x] preference-aware recommendations with explained scores
- [x] deterministic nutrition from composition data
- [x] daily + weekly meal plans, replace meals, servings, completion
- [x] pantry CRUD, expiry and low-stock alerts
- [x] grocery lists from plans minus pantry
- [x] notification preferences, device tokens, scheduler, quiet hours
- [x] image upload with confidence + confirmation
- [x] cooking mode with steps, timers, in-session Q&A
- [x] web + mobile clients on the same API
- [x] automated tests on critical paths
- [x] Docker + Compose + CI + deployment docs
- [ ] real FCM delivery and real provider answers (need credentials; see STATUS)

## Known follow-ups (not v1 blockers)

Barcode scanning, offline queue in mobile, recipe import from URL, collaborative filtering once
interaction volume exists, IVFFlat → HNSW tuning, per-locale ingredient names.
