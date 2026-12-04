# Chef Bro 🍳

**Your Kitchen. Your Buddy. Your Chef.**

Chef Bro is an AI-powered personal chef, smart-kitchen and nutrition assistant. It combines a
chef-persona conversational assistant, grounded recipe retrieval (RAG), ingredient-based recipe
search, deterministic nutrition analysis, meal planning, pantry tracking, grocery generation,
scheduled reminders and food-image recognition in one product across web and mobile.

> Status: this repository is being built phase by phase. See
> [Implementation status](#implementation-status) for exactly what is implemented, what is
> verified by tests, and what still requires external credentials (AI key, Firebase, FCM).

---

## Table of contents

1. [Feature overview](#feature-overview)
2. [Architecture](#architecture)
3. [Technology stack](#technology-stack)
4. [Monorepo layout](#monorepo-layout)
5. [Quick start](#quick-start)
6. [Configuration](#configuration)
7. [API](#api)
8. [Testing](#testing)
9. [Deployment](#deployment)
10. [Implementation status](#implementation-status)
11. [Roadmap](#roadmap)

---

## Feature overview

| Module | What it does |
| --- | --- |
| Auth & accounts | Register, login, refresh-token rotation, logout, password reset tokens, profile, preferences, account deletion, data export |
| AI Chef chat | Streaming (SSE) chef-persona assistant with tool calling, conversation history, titles, follow-ups |
| Recipe intelligence | Search/filter, ingredient-match search, detail view, save, rate, generated recipes |
| Recommendations | Transparent weighted hybrid ranking (content + popularity + preference + time + budget + nutrition), allergy hard filter |
| Nutrition | Deterministic per-100 g food composition math, recipe totals, per-serving values, daily/weekly summaries |
| Meal planner | Daily + weekly plans, meal replacement, serving edits, completion tracking, plan → grocery list |
| Pantry | Stock, quantities, purchase/expiry dates, low-stock and expiry alerts, "cook from pantry" suggestions |
| Grocery | Auto-generated from plans minus pantry, grouped by aisle, purchase state, cost estimates |
| Notifications | Server-side scheduler, category preferences, quiet hours, time zones, device tokens, FCM delivery or outbox |
| Food vision | Image upload → ingredient candidates with explicit uncertainty + user confirmation |
| Cooking mode | Step-by-step session, timers, progress, in-session chef Q&A |
| Personalisation | Interaction events, personalisation settings, reset and delete |

## Screenshots

Captured from the running web app (seeded demo account, real API data):

| Landing | Dashboard |
| --- | --- |
| ![Landing page](docs/screenshots/landing.png) | ![Dashboard](docs/screenshots/dashboard.png) |

| Recipe discovery |
| --- |
| ![Recipe discovery](docs/screenshots/recipes.png) |

## Architecture

```mermaid
flowchart LR
  subgraph Clients
    W[Next.js web]
    M[Expo mobile]
  end
  W -->|HTTPS / SSE| A[FastAPI monolith]
  M -->|HTTPS / SSE| A
  A --> P[(PostgreSQL + pgvector)]
  A --> R[(Redis)]
  A --> S[Object storage / local uploads]
  A -->|tool calling| L[LLM provider<br/>OpenAI / Gemini]
  A -->|embeddings| E[Embedding provider]
  A -->|push| F[Firebase Cloud Messaging]
  A -->|scheduled jobs| C[Celery worker + beat]
  C --> P
  C --> F
```

The backend is a **modular monolith**: one deployable unit with hard internal boundaries
(`api/` → `services/` → `repositories/` → `models/`). The LLM never touches the database; it can
only call registered, validated, authorised tools (`app/ai/chef/tools.py`).

## Technology stack

- **Web:** Next.js (App Router), React, TypeScript, Tailwind CSS, Radix primitives, TanStack Query,
  React Hook Form + Zod, Lucide icons.
- **Mobile:** React Native + Expo Router, TypeScript, SecureStore, Expo Notifications, ImagePicker.
- **API:** Python 3.12, FastAPI, Pydantic v2, SQLAlchemy 2 async, Alembic, PyJWT, bcrypt, httpx.
- **Data:** PostgreSQL 16 + pgvector, Redis 7, Celery.
- **AI:** provider-abstracted OpenAI-compatible client (OpenAI or Gemini OpenAI-compatible endpoint),
  function calling, SSE streaming, RAG with pgvector, deterministic fallback embeddings for offline dev.
- **Infra:** Docker, Docker Compose, GitHub Actions.
- **Tests:** Pytest (+ anyio), Vitest + React Testing Library, Playwright.

Rationale for each choice is recorded in [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md).

## Monorepo layout

```
chef-bro/
├── apps/
│   ├── web/                 # Next.js application
│   └── mobile/              # Expo application
├── backend/
│   ├── app/
│   │   ├── api/v1/          # HTTP layer
│   │   ├── core/            # config, db, security, errors, rate limiting
│   │   ├── models/          # SQLAlchemy ORM
│   │   ├── schemas/         # Pydantic contracts
│   │   ├── repositories/    # persistence queries
│   │   ├── services/        # business logic
│   │   ├── ai/              # provider, chef orchestrator, tools, rag, recommendations, vision
│   │   ├── nutrition/       # deterministic composition math
│   │   ├── notifications/   # scheduler + FCM
│   │   └── main.py
│   ├── migrations/          # Alembic
│   └── tests/
├── packages/
│   ├── shared-types/        # TS types mirroring API contracts
│   └── api-client/          # typed fetch client + SSE helper
├── data/
│   ├── recipes/             # seed recipes (JSON)
│   ├── nutrition/           # food composition table (per 100 g)
│   └── knowledge_base/      # licensed/own-text culinary knowledge for RAG
├── research/                # experiments, evaluation harness, reports
├── infrastructure/docker/
├── docs/
├── docker-compose.yml
└── .env.example
```

## Quick start

### 1. Backend (no Docker needed for a first run)

```bash
cd backend
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"          # installs app + test/lint extras
cp ../.env.example ../.env       # then edit DATABASE_URL / JWT_SECRET
# SQLite quick start (no Postgres): DATABASE_URL=sqlite+aiosqlite:///./var/chefbro.db
alembic upgrade head
python -m app.seed               # loads data/nutrition + data/recipes
uvicorn app.main:app --reload --port 8000
```

Interactive API docs: <http://localhost:8000/docs>

### 2. Web

```bash
npm install
npm run dev:web                  # http://localhost:3000
```

### 3. Mobile

```bash
npm install                      # from the repo root (npm workspaces)
npm run dev:mobile               # expo start
```

Set `EXPO_PUBLIC_API_URL` to a URL your phone can reach (e.g. `http://192.168.1.20:8000/api/v1`);
the default is `http://localhost:8000/api/v1`, which only works in a simulator on the same machine.
It has been typechecked and bundled (`expo export`), but not yet run on a device in this
environment — see [docs/STATUS.md](docs/STATUS.md).

### 4. Full stack with Docker

```bash
cp .env.example .env
docker compose up --build        # web :3000, api :8000, db :5432, redis :6379
```

## Configuration

Every variable is documented inline in [`.env.example`](.env.example). The important ones:

| Variable | Purpose | Required |
| --- | --- | --- |
| `DATABASE_URL` | async SQLAlchemy URL | yes |
| `JWT_SECRET` | signs access tokens; rotating it logs everyone out | yes |
| `AI_PROVIDER` + key | `openai`/`gemini`; `none` disables AI with a clear 503 | for AI features |
| `EMBEDDING_PROVIDER` | `local` works offline; `openai`/`gemini` for semantic quality | no |
| `REDIS_URL` | cache + Celery broker | for jobs |
| `FCM_CREDENTIALS_FILE` | Firebase service account for real push | for push |
| `UPLOAD_DIR` | food-image storage | no |

Missing AI credentials **never** produce fabricated answers: the chat endpoint returns
`503 ai_not_configured` with remediation text.

## API

Versioned prefix `/api/v1`. Full reference: [`docs/API.md`](docs/API.md) and the generated
OpenAPI schema at `/openapi.json`.

## Testing

```bash
cd backend && pytest -q          # 76 API/unit tests, SQLite, no external services
npm run typecheck                # TS typecheck for web, mobile and both packages
npm run test:web                 # 11 Vitest + React Testing Library tests
npm run build:web                # production Next.js build (22 static pages)
cd apps/web && npx playwright test   # E2E smoke suite (needs the servers running)
```

The E2E suite (`apps/web/e2e/smoke.spec.ts`) drives landing → login → dashboard → recipes → chat.
It needs Playwright's system libraries; on a bare VM without root, install them with
`npx playwright install --with-deps chromium` on a machine that has apt. The same flows were
exercised manually through a browser during development, but the automated suite has not been run
in the environment this repository was built in — see [docs/STATUS.md](docs/STATUS.md).

## Deployment

See [`docs/DEPLOYMENT.md`](docs/DEPLOYMENT.md). CI runs lint, typecheck, backend tests and a
production build on every push.

## Implementation status

Honest, per-module state is tracked in [`docs/STATUS.md`](docs/STATUS.md): each row says whether the
module is implemented, covered by tests, or blocked on external credentials that cannot be created
in this environment.

## Roadmap

Phase list and acceptance criteria: [`docs/ROADMAP.md`](docs/ROADMAP.md).
Research plan and metrics: [`docs/RESEARCH.md`](docs/RESEARCH.md).
