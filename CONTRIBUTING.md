# Contributing

Thanks for considering a contribution to OpenRouter Watch.

For the two supported installation paths and what to keep in sync when releasing, see [docs/release.md](docs/release.md).

## Development setup

Prerequisites: Python 3.11+, [uv](https://docs.astral.sh/uv/), Node.js 20.19+ (or 22+). For a setup without `uv`, use the Python `venv` + `pip` commands in README Step 2, Option B.

```bash
uv sync --extra dev
cd web
npm install
npm run build
cd ..
uv run openrouter-watch --no-browser --port 8788
```

For frontend HMR, run `npm run dev` inside `web/` and the backend separately on port 8788; Vite proxies `/api` to it.

## Quality checks

```bash
uv run ruff check .
uv run mypy src
uv run pytest

cd web
npm run i18n:check
npm run check
npm test
npm run build
```

Add focused tests for new behavior in the existing test files (`tests/test_*.py`, CLI tests in `tests/test_cli.py`).

## Translations

- All UI strings live in `web/src/i18n/en.json` (default) and `de.json`.
- Use tokens only — avoid hardcoded strings in Svelte components.
- Both files must contain the same keys; `npm run i18n:check` enforces this.
- Use `$t('key')` inside templates so text updates when the language changes.
- Backend error codes are translated via `errors.<code>`; add translations when adding a new error code.

## API and CLI conventions

- Backend and CLI share the service layer in `src/openrouter_watch/services/`.
- HTTP errors use the envelope `{ "error": { "code", "message", "params"? } }`.
- CLI `--json` output uses `{ "ok": true, "data": ... }` or `{ "ok": false, "error": ... }` with deterministic exit codes (see `docs/cli.md`).
- Mutating CLI commands require `--yes`; support `--dry-run` where practical.
- Never log or return full API keys.

## Pull requests

- Keep changes focused and update related docs (`docs/cli.md`, `docs/permissions.md`, README) when behavior changes.
- Make sure all quality checks pass.
- User-facing changes must be released with a new version bump and tag; pushing to `main` alone does not update the GitHub release bundles. See [docs/release.md](docs/release.md#release-rule--do-not-forget-the-bundles).
- Describe the user-visible effect and any OpenRouter API limitation involved.

By contributing, you agree that your contributions are licensed under the MIT License.
