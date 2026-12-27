# Changelog

All notable changes to OpenRouter Watch are documented here.

## [2.0.3] - 2026-12-27

### Added

- A warning-colored (red) plus badge before the displayed model title in Analyze when that model is not yet a quickstart; hovering shows the existing translated tooltip and clicking adds it as a quick button.
- GPT-6.3 Astra (`openai/gpt-6.3-astra`) and Claude Fable 5.2 (`anthropic/claude-fable-5.2`) are now part of the 20 default quickstarts.

### Changed

- Corrected the state color semantics by swapping the existing palettes: warning is now red (most urgent), attention is the original warm orange/amber (notice), and success stays green; the Multiple endpoints badge and guardrail replacement status use the attention color again.
- The guardrail lock icon beside allowed provider rows now uses the success green instead of the separate gold color.

## [2.0.2] - 2026-12-27

### Changed

- Git-clone installs now include tracked launchers (`OpenRouter Watch.bat`, `OpenRouter Watch.command`, `openrouter-watch.sh`) with the same names and behavior as the release-bundle launchers.
- Removed the internal `ROADMAP.md` from the public repository (kept outside the repo); `SECURITY.md` remains public for vulnerability reporting and the local security model.
- Added [docs/release.md](docs/release.md) documenting both installation paths and the version/release maintenance checklist.
- Reorganized the README installation guide into three steps: Step 1 Python (all OS), Step 2 Option A release bundle vs Option B Git clone with per-option prerequisites, and Step 3 where to start the app later.
- Enlarged the README installation jump link and explained that it skips the overview directly to installation and first steps.

## [2.0.1] - 2026-12-27

### Fixed

- Fixed the Windows release-bundle installer when the folder picker is cancelled or unavailable: the `Install folder [...]` prompt now shows the actual default (`%USERPROFILE%\OpenRouterWatch`), and pressing Enter creates that folder correctly instead of failing with a path syntax error.

## [2.0.0]

Complete rebuild of OpenRouter Watch as a publishable application.

### Added

- Minimalist OpenRouter-inspired dashboard with System, Light, Muted (softer lower-contrast dark theme) and Dark themes, plus English/German UI (token-based i18n).
- Provider analysis with effective input/output prices, cache hit rate, list prices including spelled-out cache-read price, price-change history, p50 throughput/latency, uptime, quantization and ZDR labels; precision, ZDR, tools and service-tier tags are color-coded and unknown precision is shown as a red warning badge with icon. Metric columns are bold and Last change stays regular.
- Configurable, color-coded quickstart chips stored locally; add from search results, remove via hover X, manage labels/order and reset to a curated 18-model default list based on OpenRouter's December 2026 usage rankings and validated against the live catalog (DeepSeek V4.1 Flash 1214/1017, GLM 5.3 Flash, Tencent Hy4, Kimi K3.1/K3.2, Muse Ember, MiniMax M3.1, NVIDIA Nemotron 3.5, GPT-6 Luna/Sol, Claude Opus/Sonnet/Haiku 5.6 and latest aliases). Latest aliases (`~openai/gpt-sol-latest`, `~anthropic/claude-opus-latest`, `~anthropic/claude-sonnet-latest`) resolve automatically through OpenRouter's `alias_target` to the current model before provider analysis.
- Guardrail modal with editable provider allowlist, existing/new guardrail choice, multi-key assignment, replacement warnings for other guardrails on selected keys, diff preview, legacy guardrail warning and shared access from Analyze and API Keys. Copyable per-request `provider.only` endpoint routing snippets clarify OpenRouter's provider-level guardrail limitation.
- Apply guardrail review modal for table-selection flow: left column shows target guardrail with allowed providers and every endpoint written out underneath, each with per-endpoint precision, ZDR, tools and service-tier badges; right column shows API keys with current guardrails (green when matching the target guardrail, red when replaced), replacement/unassign warnings and selection; connecting arrow, summary footer and explicit confirmation before applying.
- Shared modal shell transition/appearance for all dialogs, plus `--state-warning`, `--state-attention` and `--state-success` CSS tokens.
- Inline Multiple endpoints warning badge ahead of cheapest/best-value badges when a provider has multiple endpoints/pricing models, using the shared tooltip instead of native title text.
- Best price-performance recommendation: top 3 providers by a weighted score of effective input/output prices, throughput and cache savings (cache hit rate × cache price impact; best endpoint per provider), shown in a KPI card and as table badges; endpoints missing any metric are skipped.
- Collapsible workload cost & speed scatter chart with Agentic coding, Input heavy, Output heavy and Custom profiles, log-scale cost axis, per-endpoint hover/focus tooltips, hovered-point top z-order overlay, click-to-row scrolling with row flash, smooth slide transition, borderless presentation, default-collapsed state and persisted collapse state; gap-separated search, chart and hard-facts sections.
- Distinct table badges for cheapest input, cheapest output and best value, matching their KPI accent colors; guarded provider rows show a square gold lock badge in the extra left page gutter beside the provider list on wide screens (inline fallback on narrow screens), with matching right-side page spacing to keep the layout centered.
- Six distinct accent color palettes with Purple first and coordinated primary/secondary/tertiary colors for controls, input and output prices; accent picker in Preferences (Teal removed as too similar to Emerald), plus custom accent color with automatically derived secondary/tertiary colors and a custom background color with derived surfaces, borders and text.
- Direct external links to OpenRouter Management Keys in Settings and Manage API keys on the API Keys page.
- Responsive HelpTip tooltips render in a body portal with fixed, viewport-clamped positioning above modals, sticky cells and overflow containers so tooltips are never clipped at the window edge or inside the provider list; all remaining hover info texts (precision, ZDR, lock, copy buttons, quickstart chips, price-change timestamps and toolbar controls) use the shared HelpTip instead of native `title` attributes. Primary buttons keep white text and icons across all themes and custom backgrounds.
- Clickable provider names in KPI cards, performance leaders, table and chart scroll to and briefly highlight the matching provider row; model slug copy button; configurable credits auto-refresh interval in Settings (1–1440 minutes, persisted); fixed tooltip stacking above sorted-column highlights and row flash z-index compatibility.
- Sortable provider table with accent-highlighted sorted column, compact two-line price cells and full-width desktop layout that avoids horizontal scrolling.
- Performance leaders KPI combining highest throughput, lowest latency and highest uptime with their respective providers; color-coded modality badges.
- Dedicated API Keys page with per-key credit limits, reset intervals and policy assignments.
- Settings page with secure management key storage (OS keychain, environment override, protected file fallback), live permission checks, theme/language and auto-refresh controls.
- Credits pill with dedicated balance refresh button (auto-refreshes at the configured minute interval, default 1 minute); provider refresh button moved into the provider-list section with spinner, updated time, toast and highlight (auto-refresh every 15 minutes, persisted).
- Weighted average input/output moved into subtle footnotes under the cheapest input/output cards; provider list fits without horizontal scrolling, with quick-button removal on hover and live-refresh feedback.
- Full catalog search including audio, image, video, decisions, embeddings and rerank models with unit-aware pricing.
- Muted theme option in Settings and a dedicated GitHub landing page with logo, workflow explanation, security FAQ, compatibility notes and a refreshed dark-theme screenshot set using DeepSeek V4.1 Flash 1214, partial section crops and sanitized example API key data.
- Packaged frontend assets in wheels/sdists, per-OS double-click installers (Windows batch, macOS command, Linux shell/desktop entry) with Python 3.11+ checks, freely selectable install folders, local `.venv` creation and generated launchers, plus a release workflow that bundles wheels with installers.
- Custom OpenRouter Watch logo mark and wordmark separated into standalone SVGs plus a stacked variant; app header combines both inline with theme-driven gradients and no background plate.
- Settings now include a copyable CLI quick-reference block for terminals/LLM agents and a License & about section with version, MIT license text and copyright; choosing a theme clears a custom background override so the theme applies immediately.
- Smooth view fade-in transitions between Analyze/API Keys/Settings and model changes, module-level analysis caching with stale-while-revalidate so cached model switches never flash a skeleton, and previous-model retention with dimmed loading state for uncached switches.
- Language scaffold with 20 JSON locales (English, German, Spanish, French, Italian, Portuguese, Dutch, Polish, Russian, Swedish, Turkish, Arabic, Hindi, Vietnamese, Indonesian, Thai, Japanese, Korean, Simplified/Traditional Chinese), native names/flags/short codes, RTL groundwork for Arabic, a searchable language modal opened from the top-bar flag/code button and Settings, and auto-discovered locale validation in `i18n:check`.
- Completed translations for all 18 additional locales from the English and German reference dictionaries, with full key and placeholder parity.
- Updated logo mark with a filled theme-gradient iris, white chart bars and open eye arcs; removed the semi-transparent capsule back shape so the mark sits directly on the header.
- Shared API keys/guardrails cache with the 15-minute refresh interval as single source of truth: tab switches reuse fresh data instead of refetching every time, management-key changes invalidate the cache, API Keys keeps a force Refresh button, and the Apply guardrail modal gets a Refresh keys button for newly created keys.
- Step-by-step README quick start for setting up the first guardrail with DeepSeek V4.1 Flash 1214, covering the Management API key, creating a model-specific inference key, choosing providers, applying the guardrail and verifying the key in a harness, plus quick troubleshooting.
- Non-interactive CLI and agent interface (`models`, `providers`, `credits`, `policies`, `keys`, `quickstarts`, `auth`) with `--json`, deterministic exit codes, `--dry-run` and `--yes`.
- FastAPI security middleware: local host/origin checks, custom mutation header, CSP and security headers, `Cache-Control: no-store` for API responses.
- Structured error codes, backend tests, CLI tests, CI matrix and project documentation.

### Changed

- Old prototype remains untouched; 2.0 lives in the `openrouter-watch/` project with Svelte 5 + Vite + TypeScript frontend and shared service layer for HTTP API and CLI.
- Repository documentation is English-only (the separate German README was removed) while the app keeps its complete 20-locale UI translation system.
- Installation docs reworked for fresh machines: the release-bundle path (Python only, no Git/Node/uv) is now Option A with direct bundle downloads, the unavailable PyPI/`uvx` instructions were removed, and the Git-clone path (Option B) lists explicit OS prerequisites and uses a standard Python venv plus pip.
- Guardrail management is limited to Model & Provider Access policies; budget and moderation policies stay in OpenRouter.

### Known limitations

- OpenRouter provider policies are provider-level; individual endpoint variants cannot be selected.
- Effective pricing and performance statistics use OpenRouter's public frontend endpoints and can change without notice; list-price fallback is shown with warnings.
- Fine-grained management key permission labels depend on OpenRouter; the Settings page shows live read checks and surfaces write failures on demand.
