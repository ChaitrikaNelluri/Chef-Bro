# Security and privacy

## Threat model (v1)

Assets: credentials, health-adjacent data (allergies, goals, budget), chat content, uploaded photos.
Adversaries: unauthenticated internet, a malicious authenticated user (IDOR / mass assignment),
credential stuffing, token theft via XSS, prompt-injection through ingredients or images.

## Controls

### Authentication
- bcrypt cost 12, per-hash salt, 72-byte input cap handled explicitly.
- Access JWT HS256, 30 min, `sub` + `typ` + `ver`; verified then re-checked against the user row so
  deactivation and `token_version` bumps take effect immediately.
- Refresh tokens: 48-byte random, SHA-256 at rest, rotated on use, family revocation on reuse.
- Login and password-reset responses are constant-ish (`"invalid_credentials"`, generic reset
  acknowledgement) to avoid account enumeration; forgot-password always returns 202.
- Password reset bumps `token_version` (all sessions die) and invalidates the token.

### Authorisation
- Every repository read/write of user data takes `user_id` from the verified token, never from the
  body or query. Path ids are then checked for ownership → 404 (not 403) to avoid existence leaks.
- Nested resources are resolved through their parent (`plan.items → plan.user_id`), so an item id
  from another tenant can never be mutated.
- Tests assert 404 on cross-tenant access for recipes, pantry, plans and grocery items.

### Input handling
- Pydantic v2 models with strict types, length and range bounds on every endpoint.
- SQLAlchemy Core/ORM parameter binding everywhere; no f-string SQL.
- Uploads: allowlist `image/jpeg|png|webp`, magic-byte sniff, 10 MiB cap, server-generated storage
  key, original filename never used as a path, served through an authenticated route.
- No HTML rendering of user text in the web app; React escapes by default, no `dangerouslySetInnerHTML`.

### Rate limiting and abuse
- Sliding window: Redis `INCR`+`EXPIRE` when configured; otherwise an in-process dict guarded by a
  lock (per-worker only — documented limitation, not a security control at scale).
- Stricter buckets for auth (10/min) and AI (30/min); vision 10/min because it costs money.
- 429 responses include `Retry-After`.

### AI-specific
- Prompt injection: the system prompt marks tool output and retrieved text as *data*; tools are the
  only write path, and every mutating tool requires the authenticated user and its own validation.
- The model cannot widen its own permissions: tools receive a `ToolContext` frozen by the request.
- Allergies and dietary exclusions are enforced in SQL before prompt assembly.
- No secrets in prompts; no chat content used for training; `personalization_enabled` gates only
  recommendation event recording, never health data needed for safety.

### Data protection
- Secrets only via environment; `.env` git-ignored; `.env.example` holds no real values.
- Responses use explicit schemas; `password_hash`, token hashes and internal ids never serialised.
- Logs: request id, route, status, latency, hashed user id. Bodies are not logged for `/auth/**` and
  `/chat/**`. Error tracebacks stay server-side when `APP_ENV=production`.
- Cookies (`refresh_token`) are `HttpOnly`, `SameSite=Lax`, `Secure` when `COOKIE_SECURE=true`.
- CORS is an explicit origin allowlist with credentials enabled only for those origins.

### Privacy rights
- `POST /users/me/export` → JSON bundle of profile, preferences, pantry, plans, logs, chats, ratings.
- `DELETE /users/me` → requires password, revokes tokens, soft-deletes, hard-delete job purges child
  rows after a grace period.
- `POST /recommendations/reset` clears interaction events.

## Known gaps (stated, not hidden)

1. In-process rate limiting without Redis is per-worker.
2. No email sender configured → reset tokens are logged in development only.
3. No virus scanning on uploads (mime sniffing + size cap + no execution path).
4. No WAF / bot defence; deploy behind a CDN with managed rules.
5. Refresh-token reuse detection is family-based; it does not notify the user out of band.

## Reporting

Open a private security advisory on the repository. Do not file public issues for vulnerabilities.
