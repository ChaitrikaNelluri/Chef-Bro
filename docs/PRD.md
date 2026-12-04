# Chef Bro — Product Requirements Document

Version 1.0 · Owner: Product · Status: approved for build

## 1. Problem

People cook with what they have, but they lack (a) a chef who can answer "why did this go wrong?",
(b) a fast way to turn a fridge inventory into a balanced meal, (c) trustworthy numbers about what
they eat, and (d) a plan that survives a busy week. Existing recipe sites answer "what can I cook?"
but not "what can *I* cook tonight with *these* ingredients, given *my* allergies, budget and 25
minutes?".

## 2. Goals

| # | Goal | Measure |
| --- | --- | --- |
| G1 | A user gets a usable dinner answer in under 30 s | time-to-first-token < 2 s, full answer < 15 s |
| G2 | Nutrition numbers are never invented | 100 % of nutrition values trace to `food_nutrients` rows |
| G3 | Allergy safety is enforced outside the model | 0 allergy-violating recipes returned in API tests |
| G4 | Plans become shopping lists | plan → grocery list in one action, missing items only |
| G5 | Works offline-ish for dev/demo | app boots and all non-AI features work with `AI_PROVIDER=none` |

## 3. Non-goals (v1)

- Medical nutrition therapy, diagnosis, or treatment diets.
- Social feed, live-streaming, restaurant ordering, delivery.
- Automatic barcode scanning (schema supports it; UI is a later enhancement).
- Model training on user chat content.

## 4. Personas

1. **Riya, 21, student.** Shared kitchen, ₹ budget, 20 minutes, one pan. Needs substitutions and
   cheap, forgiving recipes.
2. **Arjun, 29, working professional.** Cooks 3×/week, wants a week plan and a grocery list that
   matches what he already owns.
3. **Meera, 34, parent.** Household of 4, one peanut allergy. Needs hard guarantees, scaling, and
   reminders for expiry.
4. **Sam, 26, fitness-focused.** Tracks protein/kcal, wants per-serving numbers and portion advice.

## 5. Jobs to be done

- "I have X, Y, Z — what can I make?" → ingredient search + chef chat with ranked results.
- "How do I fix this dish?" → chef chat with technique knowledge (RAG).
- "What should I eat this week?" → meal planner with variety + budget + nutrition targets.
- "What do I need to buy?" → grocery generator (plan − pantry).
- "What's about to spoil?" → pantry expiry alerts + "use it up" suggestions.
- "Is this balanced?" → nutrition dashboard with daily/weekly rollups.
- "What is in this photo?" → vision identification with confirmation loop.

## 6. Functional requirements (abridged; each is a tracked ticket)

**Auth** register/login/refresh/logout/reset, JWT access + rotated refresh, profile, preferences,
allergies, export, delete. Password ≥ 8 chars, hashed with bcrypt. Access tokens 30 min.

**Onboarding** dietary preference, allergies, cuisines, skill, household size, budget, goal, meal
timings, time zone. Skippable; resumable; stored on `user_profiles` + `user_preferences`.

**Chat** streaming answers, persisted messages, auto-titles, delete conversation, suggested
follow-ups, tool-grounded answers, beginner vs experienced depth, allergy guard.

**Recipes** list/filter/sort/paginate, detail with ingredients + steps + nutrition + allergens +
storage, ingredient-match search, save, rate, generate (AI, marked as generated).

**Recommendations** explainable score breakdown, allergy filter, feedback events.

**Nutrition** calculate for arbitrary ingredient lists, recipe totals, daily/weekly summaries,
targets vs actuals, uncertainty flags for missing composition data.

**Meal plan** day/week generation, replace one meal, servings, complete, nutrition preview,
plan-derived grocery list, no repeated recipe within a plan unless requested.

**Pantry** CRUD, expiry/low-stock flags, history, pantry-match suggestions.

**Grocery** generated/manual lists, categories, purchased flags, cost estimate, pantry subtraction.

**Notifications** preferences (categories, quiet hours, timezone, enable), device tokens,
scheduled rows, dispatcher with retries, delivery log. Real FCM when configured.

**Vision** upload (≤ 10 MiB, image mime only), identify candidates with confidence, confirm/correct,
then recipe suggestions.

**Cooking mode** ordered steps, timers derived from step metadata, progress, in-session Q&A.

## 7. Non-functional requirements

- p95 API latency < 300 ms for non-AI endpoints (local Postgres).
- All user data scoped by `user_id`; no cross-tenant reads (tested).
- Rate limits: 120 req/min general, 10 req/min auth, 30 req/min AI.
- Secrets only via env; no key ever reaches the browser bundle.
- Accessibility: WCAG AA contrast on the palette, focus rings, keyboard-operable dialogs.
- Mobile-first responsive web; native parity for Home, Discover, Chef, Kitchen, Profile.
- Deterministic seeds so demos and research runs are reproducible.

## 8. Success metrics (product)

Weekly active cooks, chat→saved-recipe rate, plan completion rate, grocery list conversion,
7-day retention, recommendation acceptance rate (research metric), p95 chat latency.

## 9. Risks & mitigations

| Risk | Impact | Mitigation |
| --- | --- | --- |
| LLM hallucinates nutrition | Safety/trust | Numbers only from the calculator; model receives computed values |
| LLM ignores an allergy | Safety | Database-level exclusion before ranking and before prompt assembly |
| AI key absent in review environment | Demo failure | `AI_PROVIDER=none` → explicit 503 + deterministic non-AI features |
| Recipe dataset licensing | Legal | Only self-authored seed recipes + user-generated; no scraped corpora |
| Photo misidentification | Safety | Confidence + confirmation loop, explicit "cannot detect quantities/allergens" copy |
| Scope creep across 11 phases | Unfinished modules | Phase gates in ROADMAP, STATUS doc updated per phase |

## 10. Release criteria

See the Definition of Done in `docs/ROADMAP.md` §Definition of Done. A module is only marked
"done" when it has: implementation, validation, authorisation check, tests, and docs.
