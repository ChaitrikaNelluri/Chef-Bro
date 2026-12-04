# Deployment

Three supported targets. All require the same env vars from `.env.example`; only `DATABASE_URL`,
`WEB_ORIGINS`, `PUBLIC_API_URL`, `COOKIE_SECURE` and the optional provider keys differ.

## 1. Local, no Docker (fastest loop)

```bash
python3 -m venv backend/.venv && source backend/.venv/bin/activate
pip install -e "backend[dev]"

# SQLite (no Postgres): vector search uses the cosine fallback
export DATABASE_URL="sqlite+aiosqlite:///$PWD/backend/var/chefbro.db"
export JWT_SECRET="$(python -c 'import secrets;print(secrets.token_urlsafe(48))')"
mkdir -p backend/var/uploads

cd backend && alembic upgrade head && python -m app.seed
uvicorn app.main:app --reload --port 8000
```

Web: `npm install && npm run dev:web` (`NEXT_PUBLIC_API_URL=http://localhost:8000/api/v1`).

## 2. Docker Compose (full stack)

```bash
cp .env.example .env            # set JWT_SECRET at minimum
docker compose up --build
# api http://localhost:8000/docs | web http://localhost:3000
```

The API container runs `alembic upgrade head` before starting. Seed once:

```bash
docker compose exec api python -m app.seed
```

Postgres uses the `pgvector/pgvector:pg16` image so `CREATE EXTENSION vector` succeeds; the initial
migration creates the extension and the IVFFlat index.

## 3. Managed cloud (reference: AWS)

| Component | Service | Notes |
| --- | --- | --- |
| API | ECS Fargate behind ALB | min 1, max 4 tasks; SSE needs idle timeout ≥ 120 s on the ALB |
| Worker/beat | two Fargate services, same image, different command | `celery -A app.worker worker` / `beat` |
| DB | RDS PostgreSQL 16 | enable `pgvector` (`CREATE EXTENSION vector`), automated backups |
| Cache | ElastiCache Redis | also the Celery broker |
| Uploads | S3 | private bucket, presigned GET, lifecycle 90 days |
| Web | Vercel or CloudFront + S3 (Next standalone) | set `NEXT_PUBLIC_API_URL` at build time |
| Secrets | AWS Secrets Manager → task env | never bake into images |
| TLS | ACM on ALB + CloudFront | set `COOKIE_SECURE=true`, real `WEB_ORIGINS` |

Migrations run as a one-off ECS task in the deploy pipeline, not on container start, when running
more than one task.

### Health checks

- ALB target group: `GET /healthz` (5 s interval, 3 failures).
- Readiness during rollouts: `GET /readyz` (DB + Redis).

### Scaling notes

- API is stateless except the in-process rate-limit fallback → use Redis in production.
- AI streaming holds a connection ~10–30 s: size concurrency for that, not for request rate.
- Postgres: index `knowledge_chunks.embedding` grows with the KB; switch to HNSW above ~1M chunks.

## Environment checklist before going live

- [ ] `APP_ENV=production`
- [ ] `JWT_SECRET` ≥ 32 random bytes, stored in a secret manager
- [ ] `WEB_ORIGINS` exact (no wildcard), HTTPS
- [ ] `COOKIE_SECURE=true`
- [ ] `AI_PROVIDER` + key set, and cost limits configured at the provider
- [ ] `FCM_CREDENTIALS_FILE` mounted read-only if push is required
- [ ] Backups + PITR verified with a restore drill
- [ ] Logs shipped with PII scrubbing; alerts on 5xx rate and AI 503 rate

## Rollback

Deploy previous task definition revision (images are immutable, tagged by commit SHA). Migrations are
forward-only; keep them backwards compatible for one release (add column → backfill → switch reads →
drop in a later release).
