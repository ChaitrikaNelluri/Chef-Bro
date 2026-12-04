# Contributing

## Setup

```bash
python3 -m venv backend/.venv && source backend/.venv/bin/activate
pip install -e "backend[dev]"
npm install
cp .env.example .env
```

## Branching and commits

`feat/<scope>`, `fix/<scope>`, `docs/<scope>`, `refactor/<scope>`, `test/<scope>`.
Commits are imperative, ≤ 72 chars in the subject, and explain *why* in the body. One logical change
per commit so `git bisect` stays useful.

## Backend conventions

- Layering is not optional: `api/` never imports `models/` for queries; `services/` never raises
  `HTTPException`; `repositories/` never commit (the service or request dependency commits).
- Annotate functions you add; Pydantic models for every boundary.
- New table → new Alembic revision (`alembic revision --autogenerate -m "..."`) + a `docs/DATABASE.md`
  row. Never edit an applied migration.
- Add tests next to the behaviour: `tests/test_<module>.py`. Authorisation tests are required for any
  new user-scoped endpoint (`tests/test_authorization.py` pattern).
- Errors: raise from `core/errors.py` so the envelope stays consistent.

## Frontend conventions

- Server components by default. Add `"use client"` only where interaction/state requires it.
- All server state through TanStack Query hooks in `hooks/`; no ad-hoc `fetch` in components.
- Design tokens only — no raw hex in components. Use `components/ui` primitives before writing a new
  one.
- Forms: Zod schema in `packages/shared-types`, `zodResolver` in React Hook Form.
- Accessibility: every icon-only button gets an `aria-label`; dialogs trap focus; colour is never the
  only signal.

## Definition of done for a PR

```
cd backend && pytest -q
npm run typecheck
npm run lint:web
```

Plus: docs updated when the contract changes, and `docs/STATUS.md` touched when a module changes
state.

## Code review checklist

1. Does it read like the surrounding code?
2. Any secret, token or personal data in logs or responses?
3. Is the user id taken from the token (never the body)?
4. Are new inputs validated and bounded?
5. Is the failure path explicit (no silent fallback that looks like success)?
6. Test that would fail if this regressed?
