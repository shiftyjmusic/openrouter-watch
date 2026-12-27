# Security Policy

## Supported versions

| Version | Supported |
| --- | --- |
| 2.x | Yes |
| 1.x | No (legacy local prototype) |

## Reporting a vulnerability

Please report suspected vulnerabilities privately via GitHub Security Advisories on the repository, or by opening a minimal issue that does not contain exploit details or secrets. Do not include management keys, API keys, or personal account data in public reports.

## Security model

OpenRouter Watch is a **local single-user tool**:

- The HTTP server binds to `127.0.0.1` by default. Do not expose it to untrusted networks.
- The server checks `Host` and `Origin` headers against allowed local hosts and requires the custom header `X-OpenRouter-Watch: 1` on all mutating requests (POST/PUT/PATCH/DELETE) to prevent CSRF and DNS-rebinding attacks.
- Responses include restrictive security headers (`Content-Security-Policy`, `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: no-referrer`, `Permissions-Policy`) and `Cache-Control: no-store` for API responses.
- There is no CORS support and no telemetry.
- Management keys are stored in the OS keychain when available. If unavailable, a fallback file with mode `0600` is used and marked as such in the UI. `OPENROUTER_MANAGEMENT_KEY` can override storage for headless setups.
- The full management key is never sent to the browser; the API only returns a masked form and storage kind.
- The frontend bundle contains no secrets. The key never appears in `localStorage` or logs.
- Error messages from OpenRouter are redacted before being returned where needed.

## Scope notes

- The app calls public OpenRouter frontend endpoints for catalog/pricing statistics in addition to the official Management API. These endpoints are unofficial and may change; adapters isolate them and fall back to list prices.
- OpenRouter access policies control providers, not individual endpoints. OpenRouter Watch does not attempt to bypass that limitation.
- Inference keys are not needed and are not supported as a substitute for a management key.
