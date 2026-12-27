# Management key permissions

OpenRouter Watch only needs an OpenRouter **Management API key**. It does **not** need an inference key and never performs model inference.

## Recommended setup

For full functionality, use a management key with read/write access to the resources below. A workspace management key works out of the box; a fine-grained management key can be limited to just these capabilities.

| Capability | Used for | OpenRouter endpoint | Permission needed |
| --- | --- | --- | --- |
| Read credits | Header balance pill, Settings | `GET /api/v1/credits` | Credits/account read |
| Read policies | Analyze locks, policy modal, Keys page | `GET /api/v1/guardrails/policies/model-availability` and `GET …/model-availability/{id}` | Guardrails read |
| Write policies | Apply/update a model & provider access policy | `POST /api/v1/guardrails/policies/model-availability`, `PUT …/model-availability/{id}` | Guardrails write |
| Delete policies / migrate legacy guardrails | Delete a policy or replace a legacy guardrail | `DELETE …/model-availability/{id}`, `DELETE /api/v1/guardrails/{id}` | Guardrails write |
| Read API keys | Key list, policy key assignments | `GET /api/v1/keys` | API keys read |
| Update key limits | Keys page, CLI `keys set-limit` | `PATCH /api/v1/keys/{hash}` | API keys write |
| Public catalog & pricing statistics | Model search, effective pricing, performance | Public endpoints under `openrouter.ai/api/…` | None (no key) |

OpenRouter policies allow **providers** (for example `fireworks`), not individual endpoint variants (`fireworks/flex`, `fireworks/ultra`, …). OpenRouter Watch reflects that limitation in the policy modal.

## Read-only mode

If a key can read data but not write, OpenRouter Watch stays usable for browsing:

- Credits, catalog, provider analysis, policies and keys remain visible.
- Settings → Permissions probes the three read capabilities live and shows **Allowed** or **Denied** per capability.
- OpenRouter only reveals write permissions when a write is attempted. Write actions therefore show a clear `403` error (`management_forbidden`) if the corresponding grant is missing. Nothing is changed in that case.

> The exact wording of fine-grained permission toggles in OpenRouter's UI can change. If a capability is missing, compare the endpoint column above with the grants available for your management key.

## How the key is stored

1. **OS keychain** (preferred): Windows Credential Manager, macOS Keychain, or Linux Secret Service via `keyring`.
2. **Environment override**: `OPENROUTER_MANAGEMENT_KEY`. Useful for headless/CI environments. It takes precedence over stored keys and is never persisted by the app.
3. **Fallback file**: if no OS keychain is available, the key is written to the app config directory (`credentials.json`, mode `0600`) and the UI shows a warning.

The config directory follows `platformdirs` (`%APPDATA%\openrouter-watch` on Windows, `~/.config/openrouter-watch` on Linux, `~/Library/Application Support/openrouter-watch` on macOS) and can be overridden with `OPENROUTER_WATCH_CONFIG_DIR`.

## Handling guarantees

- The full key is never returned by the HTTP API — only a masked form such as `sk-or-v…d143` and the storage kind (`keyring`, `env`, `file`).
- The key is never stored in `localStorage`, the frontend bundle, or logs.
- Removing the key deletes the keychain entry and the fallback file.
- The local server binds to `127.0.0.1`, validates `Host` and `Origin`, requires the `X-OpenRouter-Watch: 1` header for mutations, and sends restrictive security headers.
- OpenRouter Watch has no telemetry and no third-party analytics.

## Rotating or revoking a key

1. Create a replacement management key in OpenRouter.
2. Paste it in **Settings → Management key** and save.
3. Revoke the old management key in OpenRouter.
4. Optionally click **Refresh** in Settings → Permissions to confirm the new key's capabilities.
