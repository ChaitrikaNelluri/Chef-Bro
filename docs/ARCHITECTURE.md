# Architecture

## 1. Shape: modular monolith

One FastAPI process, one Postgres database, one Redis. Boundaries are enforced by directory and
import direction:

```
api/  →  services/  →  repositories/  →  models/
                ↘  ai/, nutrition/, notifications/   (pure domain helpers, no HTTP)
```

- `api/` only parses/validates, calls a service, and maps errors. No SQL.
- `services/` owns business rules and transactions; raises domain errors from `core/errors.py`.
- `repositories/` owns queries; the only layer that knows SQLAlchemy.
- `ai/` may call tools, which themselves call services/repositories. It never opens a session.
- Nothing in `models/` imports FastAPI.

Why a monolith: one team, shared transactions (a meal plan and its items must commit together),
and 11 feature modules that would otherwise duplicate auth, rate limiting and serialization. The
seams above are where services get extracted if load ever requires it.

## 2. Request lifecycle

```mermaid
sequenceDiagram
  participant C as Client
  participant M as Middleware
  participant R as Router (api/v1)
  participant S as Service
  participant P as Repository
  participant D as Postgres
  C->>M: HTTP + Bearer access token
  M->>M: request id, CORS, security headers, rate limit
  M->>R: validated request
  R->>R: current_user dependency (JWT → DB user)
  R->>S: typed arguments
  S->>P: query with user_id scope
  P->>D: SELECT ... WHERE user_id = :me
  D-->>S: rows
  S-->>R: Pydantic response model
  R-->>C: JSON (no secrets, no other users' data)
```

Errors use a single envelope: `{"error": {"code", "message", "details"}}` produced by
`core/errors.py` handlers. Internal exception text never reaches clients when
`APP_ENV=production`.

## 3. Authentication design

- Passwords: bcrypt (`bcrypt` library directly, per-hash salt, cost 12). Minimum 8 chars, rejected
  if > 72 bytes (bcrypt limit) with an explicit message.
- Access token: JWT HS256, `sub` = user id, `typ=access`, `ver` = user's `token_version`,
  30 min TTL, validated on every request against the DB user (so deletion/version bump is instant).
- Refresh token: opaque 48-byte URL-safe secret, **stored only as SHA-256**, 30 days, rotated on every
  use. Reuse of an already-rotated token revokes the whole family (theft signal).
- Tokens are returned in JSON for mobile and also set as `HttpOnly` cookies for web; the web app
  keeps the access token in memory only.
- Password reset: single-use token row, hashed at rest, 30 min TTL. Email delivery is abstracted
  (`services/email.py`); with no provider configured the token is logged at INFO in non-production
  and the API says delivery is not configured — it never pretends an email was sent.

## 4. AI layer

```
ai/provider.py     OpenAI-compatible client (OpenAI or Gemini's /openai surface)
ai/chef/agent.py   intent → tool loop → grounded answer, streaming
ai/chef/tools.py   registry: JSON schema, auth, validation, audit log
ai/chef/prompts.py system prompt + persona rules (safety, uncertainty, no invented numbers)
ai/rag/            chunker, ingest, retriever (pgvector or cosine fallback)
ai/recommendations/  scoring + explanation
ai/vision/         image → candidate ingredients (structured JSON)
```

Decisions:

1. **One OpenAI-compatible client** instead of two SDKs. Gemini publishes an OpenAI-compatible
   endpoint, so provider switching is a base URL + model name. Fewer dependencies, identical tool
   calling semantics.
2. **No LangChain/LangGraph.** The orchestration we need is a bounded tool loop over a message
   array with Pydantic-validated tool outputs. A framework would add indirection without removing
   code; the loop is ~120 lines and fully testable with a fake provider.
3. **Tools, not database access.** The model can only call registered tools; each validates input,
   receives the authenticated `user_id` from the request context, and returns compact JSON.
4. **Numbers are computed, never generated.** `calculate_nutrition` runs deterministic math on
   `food_nutrients`. If composition rows are missing the tool returns `coverage` and the prompt
   requires the model to say so.
5. **Allergy guard is pre-emptive.** The service that assembles the prompt and the service that ranks
   recipes both exclude allergens at the SQL level (`services/safety.py`). The prompt is defence in
   depth, not the control.
6. **Streaming:** SSE (`text/event-stream`), frames `token`, `tool`, `citation`, `done`, `error`.
   Persisted assistant message is written at completion; if the client disconnects the generator
   commits what it produced.

`AI_PROVIDER=none` makes `provider.build()` raise `AIConfigurationError` → HTTP 503 with a message
naming the env vars to set. Non-AI modules keep working.

## 5. RAG

- Chunking: markdown-aware, ~900 chars with 120-char overlap, headings kept as metadata.
- Storage: `knowledge_chunks.content` + `embedding` (`vector(384)` on Postgres).
- Retrieval: cosine similarity via pgvector `<=>`; on SQLite (tests/local) the retriever loads
  candidate chunks for the category filter and scores with numpy. Same interface, documented
  difference in cost.
- Embeddings: API embeddings in production; `EMBEDDING_PROVIDER=local` uses deterministic hashed
  bag-of-words vectors (real vectors, much weaker semantics) so ingestion/retrieval tests run
  offline. This is labelled in `docs/STATUS.md`, never presented as production quality.
- Every citation includes `document title`, `source`, `section` straight from stored metadata — the
  model is instructed to cite only provided `chunk_id`s, and the API returns citations from the
  retrievals that actually happened (citation accuracy is therefore enforced server-side).

## 6. Nutrition engine

- `food_nutrients`: one row per (food, nutrient), amount per 100 g edible portion, with `source`.
- `nutrition/calculator.py`: unit → grams conversion using per-food `grams_per_unit` (cup, tbsp,
  piece…) plus density-free defaults; edible-portion factor per food; sums nutrients; scales by
  servings; returns per-nutrient `coverage` = share of ingredient mass with composition data.
- Any nutrient with `coverage < 1` is flagged `approximate=true` and the UI shows "estimated".
- No macro derivation shortcuts (e.g. 4/4/9 kcal) are used unless a food only has macros; that path
  is explicit and flagged.

## 7. Recommendations

`recommendations/engine.py` computes, per candidate recipe:

```
0.30 ingredient_compatibility  (pantry/asked ingredients coverage, Jaccard + coverage)
0.20 nutrition_suitability     (distance of per-serving macros to remaining daily targets)
0.20 user_preference           (cuisine, dietary match, skill fit, rating history)
0.15 time_suitability          (linear decay vs available minutes)
0.10 budget_suitability        (estimated cost per serving vs budget)
0.05 popularity                (Bayesian-smoothed rating)
```

Weights live in `RecommendationWeights` (configurable, exposed in the API response for
transparency). Hard filters run first: allergies, dietary pattern, disliked ingredients, time cap.
With no interaction data, collaborative signals are simply absent (weight renormalised), which is
why the baseline comparison in `research/` matters.

## 8. Notifications

`notifications/scheduler.py` runs on Celery beat (falls back to an in-process asyncio task when
`REDIS_URL` is unset, guarded by a lock). It materialises due `notifications` rows, honours quiet
hours in the user's time zone (`zoneinfo`), and dispatches through `notifications/fcm.py`:

- FCM configured → HTTP v1 send with the service-account JWT; invalid tokens are deactivated.
- Not configured → row marked `outbox` with a reason; nothing is claimed as delivered.

## 9. Data storage

- Uploaded images: filesystem in dev (`UPLOAD_DIR`), S3-compatible object storage in production.
  Only metadata (`storage_key`, mime, size, analysis) lives in Postgres, per the brief.
- Upload validation: extension + magic-byte sniffing, size cap, randomised key, no user path input.

## 10. Frontend architecture

- Server components for shells and static content; client components for interactive islands.
- TanStack Query for all server state, with an auth-aware fetch wrapper that refreshes once on 401
  and retries the original request.
- Forms: React Hook Form + Zod, schemas in `packages/shared-types` shared with the API client.
- Design tokens in `apps/web/app/globals.css` + `tailwind.config.ts`; components in
  `components/ui` (Radix-based primitives) and `components/<domain>`.
- Mobile mirrors the same API client; tokens in `expo-secure-store`.

## 11. Observability

- Structured JSON logs with `request_id`, route, status, duration; user id hashed; no bodies for
  auth/chat endpoints.
- `/healthz` (liveness) and `/readyz` (DB + Redis check).
- Optional Sentry via `SENTRY_DSN`.

## 12. Testing strategy

| Layer | Tool | What it proves |
| --- | --- | --- |
| Unit | pytest | nutrition math, scoring, chunking, unit conversion, token hashing |
| API | pytest + httpx ASGI | auth flows, authorisation isolation, validation, allergy filter |
| AI | pytest + fake provider | tool loop, streaming frames, AI-not-configured path |
| Component | Vitest + RTL | form validation, chat rendering, planner interactions |
| E2E | Playwright | register → onboard → chat → save recipe → plan → grocery |
| Research | harness in `research/` | metric computation on a fixed labelled set |
