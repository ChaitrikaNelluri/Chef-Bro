# API reference

Base path: `/api/v1` · Content type: `application/json` · Auth: `Authorization: Bearer <access_token>`

Errors always look like:

```json
{ "error": { "code": "allergy_conflict", "message": "Recipe contains peanuts.", "details": {"ingredient": "peanut"} } }
```

| HTTP | code | meaning |
| --- | --- | --- |
| 400 | `validation_error` | malformed input (also 422 from Pydantic with `details`) |
| 401 | `invalid_credentials`, `token_expired` | auth failure |
| 403 | `forbidden` | authenticated but not allowed |
| 404 | `not_found` | resource missing or not owned by caller |
| 409 | `conflict` | duplicate email, duplicate plan |
| 429 | `rate_limited` | too many requests (`Retry-After`) |
| 503 | `ai_not_configured` | AI feature used without credentials |

## Health

| Method | Path | Auth | Description |
| --- | --- | --- | --- |
| GET | `/healthz` | – | liveness, `{"status":"ok"}` |
| GET | `/readyz` | – | DB (and Redis if configured) reachability |

## Auth

| Method | Path | Body | Response |
| --- | --- | --- | --- |
| POST | `/auth/register` | `{email, password, display_name?}` | `201 {user, tokens}` |
| POST | `/auth/login` | `{email, password}` | `{user, tokens}` |
| POST | `/auth/refresh` | `{refresh_token}` or cookie | `{tokens}` (rotated) |
| POST | `/auth/logout` | `{refresh_token}` | `204` |
| POST | `/auth/forgot-password` | `{email}` | `202 {detail, delivery_configured}` |
| POST | `/auth/reset-password` | `{token, new_password}` | `204` |

`tokens = {access_token, token_type: "bearer", expires_in, refresh_token}`.

```bash
curl -s -X POST localhost:8000/api/v1/auth/register \
  -H 'content-type: application/json' \
  -d '{"email":"riya@example.com","password":"saffron123","display_name":"Riya"}'
```

## Users

| Method | Path | Description |
| --- | --- | --- |
| GET | `/users/me` | profile + preferences + allergies |
| PUT | `/users/me` | update profile fields (partial) |
| GET | `/users/preferences` | dietary pattern, cuisines, exclusions, targets |
| PUT | `/users/preferences` | update preferences (partial) |
| GET | `/users/me/allergies` · POST · DELETE `/{id}` | allergy list management |
| POST | `/users/me/export` | `202 {export_id}` → `GET /users/me/export/{id}` returns JSON bundle |
| DELETE | `/users/me` | `{password}` confirmation → soft delete + token revocation |

## AI Chef

| Method | Path | Description |
| --- | --- | --- |
| POST | `/chat/stream` | SSE answer. Body `{message, conversation_id?, use_pantry?}` |
| POST | `/chat/messages` | non-streaming answer (same body) |
| GET | `/chat/conversations?limit&cursor` | list with titles, previews, counts |
| GET | `/chat/conversations/{id}` | conversation + messages (paginated) |
| PATCH | `/chat/conversations/{id}` | rename / archive |
| DELETE | `/chat/conversations/{id}` | delete conversation |
| POST | `/chat/conversations/{id}/save-recipe` | persist a recipe proposed in chat |
| GET | `/chat/suggestions` | contextual follow-up prompts |

SSE frames:

```
event: token
data: {"text":"That combination"}

event: tool
data: {"name":"search_recipes","status":"ok"}

event: citation
data: {"chunk_id":"…","document":"Knife skills","section":"Julienne","source":"Chef Bro kitchen notes"}

event: done
data: {"message_id":"…","conversation_id":"…","tokens":412}
```

## Recipes

| Method | Path | Description |
| --- | --- | --- |
| GET | `/recipes?q&cuisine&meal_type&difficulty&max_minutes&diet&sort&limit&offset` | search/browse |
| GET | `/recipes/{id}` | detail with ingredients, steps, nutrition, allergens |
| POST | `/recipes/search-by-ingredients` | `{ingredients:[…], limit, max_minutes?}` ranked matches |
| POST | `/recipes/generate` | AI-generated recipe, `is_generated=true`, requires AI |
| POST | `/recipes/{id}/save` · DELETE | bookmark |
| POST | `/recipes/{id}/rate` | `{rating:1..5}` upsert |
| GET | `/recipes/saved` | saved list |

`search-by-ingredients` response items include `matched_ingredients`, `missing_ingredients`,
`match_score`, and are filtered by the caller's allergies.

## Recommendations

| Method | Path | Description |
| --- | --- | --- |
| GET | `/recommendations?limit&meal_type&max_minutes` | ranked list with `score`, `components`, `reasons` |
| POST | `/recommendations/feedback` | `{recipe_id, event, context?}` records accept/reject/view |
| POST | `/recommendations/reset` | clears interaction events |

## Nutrition

| Method | Path | Description |
| --- | --- | --- |
| POST | `/nutrition/calculate` | `{items:[{food, grams} | {food, quantity, unit}], servings}` → totals, per serving, coverage, `approximate` |
| GET | `/nutrition/daily?date=` | totals vs targets for a day (plan + logs) |
| GET | `/nutrition/weekly?start=` | 7-day series + averages |
| GET | `/nutrition/foods?q=` | composition search (per 100 g) |

## Meal plans

| Method | Path | Description |
| --- | --- | --- |
| GET | `/meal-plans?start&end` | plans in range |
| POST | `/meal-plans` | `{start_date, days, meals_per_day, name?}` generated, or `{items:[…]}` manual |
| GET | `/meal-plans/{id}` | plan + items + nutrition preview |
| PUT | `/meal-plans/{id}` | rename/status |
| DELETE | `/meal-plans/{id}` | delete |
| POST | `/meal-plans/{id}/items` | add item |
| PUT | `/meal-plans/{id}/items/{item_id}` | servings / is_completed / swap `{recipe_id}` |
| DELETE | `/meal-plans/{id}/items/{item_id}` | remove |
| POST | `/meal-plans/{id}/grocery-list` | create grocery list from plan minus pantry |

## Pantry

| Method | Path | Description |
| --- | --- | --- |
| GET | `/pantry/items?status` | items with `expires_in_days`, `is_low_stock` |
| POST | `/pantry/items` | add (`name`, `quantity`, `unit`, dates optional) |
| PUT | `/pantry/items/{id}` | update / mark consumed |
| DELETE | `/pantry/items/{id}` | remove |
| GET | `/pantry/alerts` | expiring + low stock |
| GET | `/pantry/suggestions` | recipes ranked by pantry coverage |

## Grocery

| Method | Path | Description |
| --- | --- | --- |
| GET | `/grocery-lists` | lists with item counts |
| POST | `/grocery-lists` | `{name, meal_plan_id?}`; with plan → auto-fill from missing ingredients |
| GET | `/grocery-lists/{id}` | items grouped by category |
| PUT | `/grocery-lists/{id}` | rename / status |
| DELETE | `/grocery-lists/{id}` | delete |
| POST | `/grocery-lists/{id}/items` | manual add |
| PUT | `/grocery-lists/{id}/items/{item_id}` | purchased toggle, quantity |
| DELETE | `/grocery-lists/{id}/items/{item_id}` | remove |

## Notifications

| Method | Path | Description |
| --- | --- | --- |
| GET | `/notifications?state` | scheduled + recent |
| GET | `/notifications/preferences` | toggles, quiet hours, timezone |
| PUT | `/notifications/preferences` | update |
| POST | `/notifications/devices` | `{token, platform}` register/refresh |
| DELETE | `/notifications/devices/{token}` | unregister |
| POST | `/notifications/test` | enqueue a test reminder (honours quiet hours) |
| POST | `/notifications/dispatch-now` | dev-only manual scheduler tick (403 in production) |

## Food recognition

| Method | Path | Description |
| --- | --- | --- |
| POST | `/food-recognition/analyze` | multipart `file` (+ optional `confirm[]` names) → candidates with confidence, uncertainty notes, suggested recipes |
| POST | `/food-recognition/{upload_id}/confirm` | `{confirmed:[names], rejected:[names]}` → recipes for confirmed items |

## Cooking mode

| Method | Path | Description |
| --- | --- | --- |
| POST | `/cooking/sessions` | `{recipe_id, servings}` → steps, timers, checklist |
| GET | `/cooking/sessions/{id}` | resume |
| PATCH | `/cooking/sessions/{id}` | `{current_step, completed_steps}` |
| POST | `/cooking/sessions/{id}/ask` | in-session question (grounded, scoped to the recipe) |
| POST | `/cooking/sessions/{id}/complete` | writes `cooking_history` |

## Rate limits

General `120/min`, auth `10/min`, AI `30/min`, vision `10/min`, keyed by user id when authenticated
else by IP. Limits are returned in `X-RateLimit-*` headers; the limiter uses Redis when available
and a per-process sliding window otherwise (documented in `SECURITY.md`).
