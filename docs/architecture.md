# Architecture

OpenRouter Watch is a local FastAPI server plus a Svelte single-page frontend, with a Typer CLI sharing the same Python service layer.

## Components

```text
CLI (cli.py) ──┐
               ├── Services (services/)
HTTP API ──────┘         │
                         ├── OpenRouter adapters (openrouter/)
                         ├── secrets / config (keyring, platformdirs)
                         └── services: catalog, pricing, keys, policies, credits, quickstarts
```

- **`openrouter_watch/openrouter/`** — HTTP adapters. Official endpoints use `https://openrouter.ai/api/v1` with management-key authentication where needed; catalog and pricing statistics use the public frontend endpoints `https://openrouter.ai/api/frontend/v1/public`.
- **`openrouter_watch/services/`** — transport-agnostic business logic shared by HTTP and CLI:
  - `catalog`: normalizes models/variants, unit-aware display prices and modality search.
  - `pricing`: merges official endpoint metadata with effective pricing, endpoint stats and listed-price history; emits warning codes when statistics are unavailable.
  - `policies`: Model & Provider Access policy overview/apply/delete, task-oriented legacy guardrail migration.
  - `keys`: key listing, workspace resolution, limit/reset updates.
  - `credits`: balance computation.
  - `quickstarts`: local quickstart list with defaults and persistence.
- **`openrouter_watch/api/`** — FastAPI routers with Pydantic request models and the shared error envelope.
- **`openrouter_watch/cli.py`** — Typer command tree; emits human tables or stable JSON envelopes and maps `AppError` to exit codes.
- **`openrouter_watch/app.py`** — app factory, lifespan, static SPA serving, security middleware, exception handlers.
- **`web/`** — Svelte 5 runes + Vite + TypeScript. Built assets are emitted to `src/openrouter_watch/web/` and served by FastAPI. UI state is small and component-local; shared preferences (locale, theme, auto-refresh, selected model/policy) are persisted in `localStorage`.

## Error model

All application errors derive from `AppError` with:

- `code` — stable snake_case identifier (also used for UI translations `errors.<code>`)
- `message` — English fallback message
- `status_code` — HTTP status
- `exit_code` — CLI exit code (`0` success, `2` validation, `3` auth, `4` not found, `5` upstream, `1` other)
- optional `params`

HTTP returns `{ "error": { "code", "message", "params"? } }`; CLI `--json` returns `{ "ok": false, "error": {…} }`.

## Data flow: Analyze

1. User selects a model (search palette or quickstart chip) → `GET /api/providers?model_id=…`.
2. Backend resolves catalog entry and variant, fetches official endpoints and public stats in parallel (`asyncio.gather`), caches analysis for 60 seconds unless `refresh=true`.
3. Frontend renders KPIs and the provider table; `provider_slug` is the unit for policy selection and golden locks.
4. Selecting providers opens the policy modal; applying calls `POST /api/policies/apply`, which updates/creates a `model_availability` policy and assigns selected key hashes.

## Security boundary

- Server binds `127.0.0.1` by default.
- Middleware blocks unknown `Host`/`Origin`, requires `X-OpenRouter-Watch: 1` for mutations, and adds CSP/security headers plus `Cache-Control: no-store` on API routes.
- Secrets live only in the Python backend (`keyring`, env, protected fallback file). The frontend only receives masked key status and permissions.
- No CORS, no telemetry.

## Storage

- Config directory via `platformdirs` user config dir (`openrouter-watch`) or `OPENROUTER_WATCH_CONFIG_DIR`:
  - `config.json` — quickstart list (non-secret)
  - `credentials.json` — fallback management key only when no OS keychain is available (mode 0600)
- Browser `localStorage`: locale, theme, auto-refresh preference, selected model/policy, last key selection for the policy modal.
