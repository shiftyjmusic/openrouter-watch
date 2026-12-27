# CLI & agent interface

OpenRouter Watch ships with a non-interactive CLI built on the same service layer as the dashboard. It is designed for shell scripts, LLMs, and decision models as well as people.

## Installation and entry point

```bash
uvx openrouter-watch --help
# or
pipx install openrouter-watch
openrouter-watch --help
```

Running `openrouter-watch` with no subcommand starts the local dashboard. Use `serve` explicitly if you prefer:

```bash
openrouter-watch serve --no-browser --port 8788
openrouter-watch --no-browser --port 8788   # same behavior
```

### Credentials

The CLI resolves the management key in this order:

1. `OPENROUTER_MANAGEMENT_KEY` environment variable
2. OS keychain entry created via the dashboard Settings page
3. Local fallback file (`credentials.json`, mode `0600`)

Keys are never accepted as CLI arguments, so they do not end up in shell history.

`auth status --json` reports whether a key is configured and where it comes from.

## JSON envelope and exit codes

Every command supports `--json` and prints a single JSON object:

```json
{ "ok": true, "data": { } }
```

Errors:

```json
{
  "ok": false,
  "error": {
    "code": "confirmation_required",
    "message": "Pass --yes to apply changes, or use --dry-run to preview.",
    "params": {}
  }
}
```

Field names in `data` are stable English identifiers (snake_case for computed fields, matching the HTTP API and OpenRouter payload fields).

| Exit code | Meaning |
| --- | --- |
| `0` | Success |
| `1` | Other/unexpected error |
| `2` | Validation or usage error |
| `3` | Authentication/permission error (`management_key_missing`, `management_key_invalid`, `management_forbidden`) |
| `4` | Not found (`model_not_found`, `policy_not_found`, `key_not_found`, `quickstart_not_found`) |
| `5` | Upstream/network error (`upstream_error`, `network_error`) |

`--json` output never includes prompts, progress messages, or human tables.

## Commands

### Models

```bash
openrouter-watch models search "claude" [--limit 20] [--json]
```

Searches the full OpenRouter catalog, including audio, image, video, decisions, embeddings and rerank models. `data` is `{ "items": [...], "total": N, "query": "claude" }`; each item includes modalities and unit-aware display pricing (`display_price`, `display_unit`).

### Providers

```bash
openrouter-watch providers <model-id> \
  [--sort effective-input|effective-output|list-input|list-output|throughput|latency|uptime|provider] \
  [--refresh] [--json]
```

`data` is the provider analysis: model metadata, summary (`cheapest_input`, `cheapest_output`, weighted prices, endpoint/provider counts), warning list, and `providers` sorted by the requested key. Each provider row contains effective input/output prices and cache hit rate, list prices, p50 throughput/latency, uptime windows, quantization, ZDR flag, tool support, and the latest listed price change in the last three months.

### Credits

```bash
openrouter-watch credits [--json]
```

### Policies

```bash
openrouter-watch policies list [--json]
openrouter-watch policies show <id|name> [--json]
openrouter-watch policies apply \
  --policy <id|name|"new:Policy Name"> \
  --providers modelrun,fireworks \
  --keys "Key Name,key-hash" \
  [--dry-run] [--yes] [--json]
openrouter-watch policies delete <id|name> [--dry-run] [--yes] [--json]
```

- `policies list` returns `{ "policies": [...], "keys": [...], "workspace_id": ..., "warnings": [...], "keys_error": ... }`.
- `policies apply` and `policies delete` require `--yes` unless `--dry-run` is used. Without either, the command exits with code `2` and `confirmation_required` — no mutation is made.
- `--dry-run` performs read-only requests and returns the planned change (`added_providers`, `removed_providers`, `added_key_hashes`, `removed_key_hashes`, `legacy_migration`). No write request is sent.
- Applying to a legacy guardrail replaces it with a clean Model & Provider Access policy; budget and moderation policies are never created.
- `--providers` takes provider slugs. Individual endpoint variants cannot be selected (OpenRouter limitation).
- `--keys` accepts key names, labels, or hashes. At least one provider and one key are required.

### API key limits

```bash
openrouter-watch keys list [--json]
openrouter-watch keys set-limit <hash|name|label> \
  --limit <usd|0|none> \
  [--reset daily|weekly|monthly|none] \
  [--include-byok/--exclude-byok] \
  [--dry-run] [--yes] [--json]
```

- `--limit none` clears the limit (unlimited). `0` sets a zero budget.
- If `--reset` is omitted, the existing reset interval is left unchanged.
- Requires `--yes` unless `--dry-run` is used.

### Quickstarts

```bash
openrouter-watch quickstarts list [--json]
openrouter-watch quickstarts add <model-id> [--label "Label"] [--json]
openrouter-watch quickstarts remove <model-id> [--json]
openrouter-watch quickstarts reset [--json]
```

Quickstarts are local configuration (no OpenRouter request). The same list is shown as chips in the dashboard.

### Auth

```bash
openrouter-watch auth status [--json]
```

Returns `{ "configured": bool, "masked": "sk-or-v…d143" | null, "storage": "keyring" | "env" | "file" | null }`.

## Agent example: compare prices and lock providers

```bash
# 1. Find the model
openrouter-watch models search "deepseek v4.1 flash" --json

# 2. Compare providers, cheapest effective input first
openrouter-watch providers deepseek/deepseek-v4.1-flash-1214 --sort effective-input --json

# 3. Preview a policy change without writing
openrouter-watch policies apply \
  --policy "Deepseek v4.1 Flash Provider" \
  --providers modelrun,fireworks \
  --keys "DeepSeek v4 Flash @ ModelRun" \
  --dry-run --json

# 4. Review added/removed providers, then apply explicitly
openrouter-watch policies apply \
  --policy "Deepseek v4.1 Flash Provider" \
  --providers modelrun,fireworks \
  --keys "DeepSeek v4 Flash @ ModelRun" \
  --yes --json

# 5. Inspect the result
openrouter-watch policies show "Deepseek v4.1 Flash Provider" --json
```

Agents should check `ok` and exit codes, treat `--dry-run` as read-only, and only pass `--yes` after confirming the requested change. The CLI never switches providers automatically.

## Desktop and server options

```bash
openrouter-watch serve --host 127.0.0.1 --port 8788 --no-browser
openrouter-watch serve --desktop   # requires: pip install "openrouter-watch[desktop]"
```

If the requested port is busy, OpenRouter Watch tries the next 20 ports automatically.
