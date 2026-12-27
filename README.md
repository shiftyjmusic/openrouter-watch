<p align="center">
  <img src="docs/logo-mark.svg" alt="OpenRouter Watch" width="132">
</p>

<h1 align="center">OpenRouter Watch</h1>

<p align="center">
  <strong>See which OpenRouter provider is actually cheapest — and lock it in with one guardrail.</strong>
</p>

<p align="center">
  A local, self-hosted comparison dashboard and agent-friendly CLI for OpenRouter.<br>
  Effective price comparison · Model &amp; Provider Access guardrails · API key limits &amp; credits
</p>

<p align="center">
  <img alt="version 2.0.3" src="https://img.shields.io/badge/version-2.0.3-7c3aed?style=flat-square">
  <img alt="license MIT" src="https://img.shields.io/badge/license-MIT-10b981?style=flat-square">
  <img alt="python 3.11+" src="https://img.shields.io/badge/python-3.11%2B-3776ab?style=flat-square&logo=python&logoColor=white">
  <img alt="FastAPI + Svelte 5" src="https://img.shields.io/badge/stack-FastAPI%20%2B%20Svelte%205-0f766e?style=flat-square">
</p>

<p align="center">
  <img src="docs/screenshots/analyze-dark.png" alt="OpenRouter Watch dark theme dashboard showing DeepSeek V4.1 Flash 1214 quickstarts and provider comparison KPIs" width="900">
</p>

<p align="center">
  <sub>Unofficial community tool — not affiliated with OpenRouter.</sub>
</p>

<h2 align="center"><a href="#install-and-run">Installation &amp; first steps ↓</a></h2>

<p align="center">
  <sub>Want to skip the overview? <a href="#install-and-run">Jump directly to installation and first steps ↓</a> — it starts with Step 1: installing Python.</sub>
</p>

## What is OpenRouter Watch?

**OpenRouter Watch is a comparison tool for OpenRouter.** It puts provider pricing, provider performance, API key limits and guardrail assignments in one local dashboard so you can answer a practical question quickly:

> *For this model, which provider gives me the best real-world value right now — and how do I make sure my API key actually uses it?*

OpenRouter is powerful, but tuning it from the web UI is repetitive. Effective prices, provider metrics, key limits and Model & Provider Access policies live on different pages, and setting up guardrails for several keys means clicking through provider lists again and again. OpenRouter Watch brings those tasks together:

- **Compare providers at effective prices**, not just headline list prices.
- **Choose a provider for your workload** using effective input/output cost, cache behavior, throughput, latency and uptime.
- **Apply provider guardrails to API keys** through a reviewed, two-column confirmation flow.
- **Keep an eye on credits and key limits** while you work.
- **Automate the same operations** with a JSON-friendly CLI for agents and scripts.

Everything runs locally on your machine. OpenRouter Watch is not an inference proxy, does not need an inference key, and never sees your prompts or model responses.

## The problem it solves

OpenRouter configuration gets tedious in practice:

- **List prices are not the whole story.** Cache hit rate and cache-read prices change the effective input price; output price, throughput and latency matter just as much for agentic workloads. Comparing raw list prices across providers can lead to the wrong choice.
- **Guardrail setup is scattered.** A guardrail belongs to a key, and assigning providers across multiple keys is manual, repetitive and easy to get wrong. Existing assignments and replacements are hard to review at a glance.
- **Provider ≠ endpoint.** A provider can expose several endpoints with different pricing models and precision levels. Guardrails only allow or block providers, while OpenRouter chooses the endpoint at request time. You need to see both levels before deciding.
- **Keys and credits are managed elsewhere.** Credit limits, reset intervals, current usage and credit balance are separate from the provider comparison, even though they belong to the same decision.

OpenRouter Watch turns this into one workflow: **compare → choose → assign → confirm**.

## How it works in practice

### Recommended workflow: one API key per model

OpenRouter lets a provider offer multiple models. When you put a **Model & Provider Access** guardrail on an API key, that key is restricted to the allowed providers — and in OpenRouter's model list for that key, you only see models offered by those providers. OpenRouter Watch is designed around that architecture.

1. **Create or rename one API key per model or harness.**  
   Use a name that makes the key's purpose obvious, for example `deepseek-flash-prod`, `claude-sonnet-prod` or `qwen-agent-test`. You can create the key in OpenRouter; OpenRouter Watch manages its guardrail assignment and credit limits.

2. **Search the model and compare its providers.**  
   Open the model in **Analyze**. The provider table shows every available endpoint with effective input/output prices, cache hit rate, cache-read price, list prices, recent price changes, throughput, latency, uptime, precision, ZDR, tools and service tier.

3. **Pick the provider(s) that fit your workload.**  
   Use the *Cheapest input* and *Cheapest output* badges, the *Best price-performance* top 3, or the collapsible workload cost & speed chart. You can also click any provider name to jump to its row and briefly highlight it.

4. **Apply a guardrail to the matching API key(s).**  
   Select one or more providers, open **Apply guardrail**, choose an existing or new guardrail, and review the modal. The left side lists the guardrail with its providers and endpoints; the right side lists your API keys, their current guardrails and any replacements. Nothing changes until you confirm.

5. **Use that model-specific key in your harness.**  
   Requests made with the key can only go to the providers allowed by its guardrail. Your harness gets the provider choice you configured for that model, while OpenRouter still handles the request and chooses the concrete endpoint.

```text
Model: DeepSeek V4.1 Flash 1214
  └─ API key: deepseek-flash-1214-prod
       └─ Guardrail: DeepSeek V4.1 Flash 1214 — best value providers
            └─ Allowed providers: ModelRun, StepFun, Fireworks, …
                 └─ OpenRouter chooses the endpoint at request time
```

### Provider vs. endpoint: what guardrails can and cannot do

OpenRouter guardrails allow **providers**, not individual endpoint variants. If a provider such as Fireworks exposes seven endpoints with different prices, allowing Fireworks allows all of them, and OpenRouter decides which endpoint serves a request.

OpenRouter Watch makes this visible:

- Providers with more than one endpoint carry a **Multiple endpoints !** warning badge and a tooltip explaining the routing caveat.
- The Apply guardrail modal writes out every endpoint with its own precision, ZDR, tools and service-tier badges.
- Each endpoint tag has a copyable per-request `provider.only` routing snippet for cases where you want to pin one endpoint in a single API request. Guardrails themselves remain provider-level.

## Effective prices, not list prices

OpenRouter Watch is built around the prices OpenRouter reports as **effective** prices and the performance data that determines what a workload actually costs.

| Signal | Why it matters |
| --- | --- |
| **Effective input / output** | The comparison baseline OpenRouter reports for each endpoint, rather than the raw headline list price. |
| **Cache hit rate & cache-read price** | Cache hits can make input dramatically cheaper. Watch shows both and calculates cache savings as `hit rate × (1 − cache-read / list input)`. A free cache read (`$0`) is treated differently from an unsupported cache (`null`). |
| **List prices** | Input, output and cache-read list prices are kept alongside effective prices, including the latest price change. |
| **Throughput, latency & uptime** | For agentic and interactive workloads, a cheap provider that is slow or unreliable is not necessarily the best value. |
| **Precision, ZDR, tools & service tier** | Capability and compliance differences between providers and endpoints are color-coded; unknown precision is a red warning. |

The built-in **Best price-performance** recommendation ranks the top 3 unique providers with a transparent weighted score: **20% effective input, 30% effective output, 30% throughput and 20% cache savings**. A provider with multiple endpoints is represented by its best-scoring endpoint; rows missing a metric are skipped.

The **Workload cost & speed** chart compares estimated cost per 1M total tokens against throughput using editable profiles:

- **Agentic coding** — 80% input, 20% output, 70% cache hit rate
- **Input heavy** — 90% input, 10% output, 20% cache hit rate
- **Output heavy** — 20% input, 80% output, 10% cache hit rate
- **Custom** — your own input/output/cache mix

Hover or focus a point for provider, endpoint, cache-read and cache-savings details; click it to jump to the matching provider row.

## Features

### Compare and choose

- Full catalog search (`Ctrl K`) across text, image, audio, video, decision, embedding and rerank models, with unit-aware prices for non-text models.
- Sortable provider table with a highlighted sorted column, bold metric columns, compact price cells and no horizontal scrolling on desktop.
- Color-coded modality, precision, ZDR, tools and service-tier badges; guarded provider rows show a square gold lock badge in the left gutter outside the provider list on wide screens (with symmetric extra page spacing), falling back inline on narrow screens. All hover info texts use the shared HelpTip tooltip.
- Cheapest input, cheapest output and best price-performance badges with matching KPI colors.
- Color-coded quickstart chips for frequently used models: 20 curated defaults covering popular, budget/agent and frontier models (including DeepSeek V4.1 Flash 1214/1017, GLM 5.3 Flash, Kimi K3.1/K3.2, GPT-6, GPT-6.3 Astra, Claude 5.6 and Claude Fable 5.2 and latest aliases that resolve to the current model); add from search, remove on hover, rename, reorder and reset defaults. A displayed model that is not yet a quickstart shows a plus badge before its title to add it in one click.
- Copyable model slug and endpoint routing snippets.

### Guardrails and API keys

- Create and edit **Model & Provider Access** guardrails from Analyze or the API Keys page.
- Assign one guardrail to multiple API keys, remove assignments and preview which guardrails will be replaced.
- Apply guardrail review modal with provider groups, written-out endpoints and per-endpoint badges; current guardrails are green when they already match the target and red when they will be replaced. The API key list has a **Refresh keys** button for keys created after the cached snapshot was loaded.
- API keys and guardrails are cached across tab switches and only refetched automatically when the shared 15-minute refresh interval has elapsed; the API Keys page keeps its manual **Refresh** button, and applying/deleting guardrails or changing the management key invalidates the cache.
- A dedicated **API Keys** page for credit limits, reset intervals, BYOK limit status, usage and policy assignments.
- Every dialog uses the same modal shell, transition and confirmation behavior.

### Credits and refresh controls

- Credits pill with a dedicated balance refresh button. Auto-refresh runs at a configurable interval (1–1440 minutes; default 1 minute) and updates only the balance, not provider data.
- Provider-list refresh button in the provider section with spinner, last-updated timestamp, toast feedback and row highlight; optional auto-refresh every 15 minutes.
- Explicit feedback whenever analysis data is reloaded.

### Personalization

- **Four themes:** System, Light, Muted and Dark. *Muted* is a softer, lower-contrast dark theme for long sessions; choose it explicitly in Settings.
- Six accent palettes: Purple (default), Emerald, Blue, Orange, Yellow and Rose, each with coordinated primary/secondary/tertiary colors — plus a custom accent color picker that derives matching secondary/tertiary colors automatically and a custom background color that derives matching surfaces, borders and text.
- Custom OpenRouter Watch logo mark (filled theme-gradient iris, white chart bars and open eye arcs, without a back shape) and wordmark SVGs whose gradients follow the active theme; the app header renders both inline side by side, and a stacked lockup is available in [docs/logo.svg](docs/logo.svg) alongside [docs/logo-mark.svg](docs/logo-mark.svg) and [docs/logo-wordmark.svg](docs/logo-wordmark.svg).
- 20 complete locales (English, German, Spanish, French, Italian, Portuguese, Dutch, Polish, Russian, Swedish, Turkish, Arabic, Hindi, Vietnamese, Indonesian, Thai, Japanese, Korean, Simplified and Traditional Chinese). The top-bar flag/code button opens a searchable language modal; Arabic sets `dir="rtl"`.
- Collapsible workload chart remembers its open/closed state.

### CLI and agent interface

The CLI uses the same service layer as the dashboard and needs no running server:

```bash
openrouter-watch auth status --json
openrouter-watch models search "claude fable" --json
openrouter-watch providers anthropic/claude-fable-5.2 --sort effective-input --json
openrouter-watch credits --json

openrouter-watch policies apply \
  --policy "My Provider Lock" \
  --providers modelrun,fireworks \
  --keys "Production Key" \
  --dry-run --json

openrouter-watch keys set-limit "Production Key" --limit 25 --reset monthly --yes --json
```

All commands return a stable JSON envelope (`{ "ok": true, "data": … }` or `{ "ok": false, "error": { "code", "message" } }`) and support `--json`; mutating commands require `--yes` or run read-only with `--dry-run`. See [docs/cli.md](docs/cli.md) for the full reference. The Settings page includes a copyable CLI quick-reference block for handing to an LLM agent, plus a **License & about** section with version, MIT license text and copyright.

## Screenshots

All screenshots use the dark theme and the **DeepSeek V4.1 Flash 1214** example model. API key names, hashes, limits and credits shown in the screenshots are sanitized example data.

| Analyze — DeepSeek V4.1 Flash 1214 | Workload cost & speed |
| --- | --- |
| ![Analyze view in dark theme with DeepSeek V4.1 Flash 1214](docs/screenshots/analyze-dark.png) | ![Workload cost and speed scatter plot with DeepSeek V4.1 Flash 1214 endpoints](docs/screenshots/workload-dark.png) |

| Provider comparison and guardrail locks | Apply guardrail review |
| --- | --- |
| ![Provider table in dark theme with effective prices, endpoint badges and guardrail locks](docs/screenshots/providers-dark.png) | ![Apply guardrail review modal with providers, endpoints, sanitized API keys and replacement warning](docs/screenshots/policy-modal-dark.png) |

| API keys and guardrails | Settings and themes |
| --- | --- |
| ![API keys and guardrails in dark theme with sanitized example key names](docs/screenshots/keys-dark.png) | ![Settings preferences in dark theme with theme and accent selectors](docs/screenshots/settings-dark.png) |

## Install and run

Follow these **three steps in order**. Step 1 is required for everyone. In Step 2 you choose **Option A** (release bundle) or **Option B** (Git clone); Step 3 shows where to open the app later.

### Step 1 — Install Python 3.11 or newer (required on every OS)

OpenRouter Watch runs on Python. **Install Python 3.11 or newer before downloading the app.** To check whether a suitable Python is already installed, open a new terminal and run the command in the **Verify** column.

| OS | Install Python 3.11+ | Verify |
| --- | --- | --- |
| **Windows** | Download the Windows installer from <https://www.python.org/downloads/windows/>. Run it, tick **Add python.exe to PATH** on the first screen, then click **Install Now**. On Windows 10/11 you can alternatively run `winget install -e --id Python.Python.3.12` in PowerShell. | Open a **new** PowerShell window and run `py --version` (or `python --version`). It must show **3.11 or newer**. |
| **macOS** | Download the macOS installer from <https://www.python.org/downloads/macos/> and run the `.pkg`. If Homebrew is already installed, `brew install python` also works. | Open Terminal and run `python3 --version`. It must show **3.11 or newer**. |
| **Linux** | Debian/Ubuntu: `sudo apt update && sudo apt install -y python3 python3-venv python3-pip`<br>Fedora: `sudo dnf install -y python3 python3-pip`<br>Arch: `sudo pacman -S python` | Open a terminal and run `python3 --version`. It must show **3.11 or newer**. |

If Python is missing or the reported version is older than 3.11, finish installing it before continuing to Step 2.

### Step 2 — Choose Option A or Option B

Pick the path that fits you. **Option A is recommended if you just want to use OpenRouter Watch.** Both options need the Python 3.11+ installation from Step 1.

| Component | Option A — Release bundle (recommended) | Option B — Git clone |
| --- | --- | --- |
| **Python 3.11+** | Required (from Step 1) | Required (from Step 1) |
| **Git** | Not needed | Required |
| **Node.js 20.19+ (or 22+)** | Not needed | Required once to build the dashboard |
| **uv** | Not needed | Not needed |

#### Option A — Release bundle (recommended; no Git, Node.js or uv)

**What else is needed?** Only Python 3.11+ from Step 1. No administrator rights, Git, Node.js or `uv` are required. The first install needs an internet connection for Python dependencies; the bundled wheel works without PyPI.

1. **Download the bundle for your OS** from the [latest GitHub release](https://github.com/shiftyjmusic/openrouter-watch/releases/latest):
   | OS | Release bundle | Run after extracting | Launcher created |
   | --- | --- | --- | --- |
   | **Windows** | [OpenRouter-Watch-Windows.zip](https://github.com/shiftyjmusic/openrouter-watch/releases/latest/download/OpenRouter-Watch-Windows.zip) | `Install OpenRouter Watch.bat` | `OpenRouter Watch.bat` |
   | **macOS** | [OpenRouter-Watch-macOS.zip](https://github.com/shiftyjmusic/openrouter-watch/releases/latest/download/OpenRouter-Watch-macOS.zip) | `Install OpenRouter Watch.command` | `OpenRouter Watch.command` |
   | **Linux** | [OpenRouter-Watch-Linux.tar.gz](https://github.com/shiftyjmusic/openrouter-watch/releases/latest/download/OpenRouter-Watch-Linux.tar.gz) | `install-openrouter-watch.sh` | `openrouter-watch.sh` + desktop entry |
2. **Extract the archive completely** — do not run the installer from inside the ZIP preview — and keep the installer together with the `openrouter_watch-*.whl` file from the bundle.
3. **Run the installer:**
   - **Windows:** double-click `Install OpenRouter Watch.bat`. If SmartScreen warns about a downloaded script, choose **More info → Run anyway**.
   - **macOS:** right-click `Install OpenRouter Watch.command` → **Open**. If Gatekeeper blocks it, allow it under **System Settings → Privacy & Security**.
   - **Linux:** run `chmod +x install-openrouter-watch.sh`, then run `./install-openrouter-watch.sh`.
4. Choose an install folder. The installer creates a local `.venv`, installs the bundled wheel and creates a double-click launcher. The dashboard opens in your browser when installation finishes.

See [installers/README.md](installers/README.md) for troubleshooting. Continue with [Step 3](#step-3--start-openrouter-watch-later) to start the app again later.

#### Option B — Git clone (only if you want to work with the source code)

**What else is needed?** Python 3.11+ from Step 1, plus **Git** and **Node.js 20.19+ (or 22+)**. `uv` is not needed.

**Install the additional prerequisites for Option B:**

| OS | Install Git | Install Node.js 20.19+ (or 22+) |
| --- | --- | --- |
| **Windows** | Download and run the installer from <https://git-scm.com/download/win>, or run `winget install -e --id Git.Git` in PowerShell. | Download the **LTS** installer from <https://nodejs.org/en/download> and run it, or run `winget install -e --id OpenJS.NodeJS.LTS` in PowerShell. |
| **macOS** | Run `git --version`; if Git is missing, macOS prompts you to install the Apple Command Line Tools, or download from <https://git-scm.com/download/mac>. | Download the **LTS** `.pkg` from <https://nodejs.org/en/download>, or run `brew install node` if Homebrew is already installed. |
| **Linux** | Debian/Ubuntu: `sudo apt install -y git`<br>Fedora: `sudo dnf install -y git` | Install Node.js 20.19+ (or 22+) via your package manager or from <https://nodejs.org/en/download>. Verify with `node --version`; Debian/Ubuntu packages can be older than required. |

After installing Git and Node.js, close and reopen the terminal. Verify with `git --version`, `node --version` and `npm --version`.

**Clone, build once and start (Windows PowerShell):**

```powershell
git clone https://github.com/shiftyjmusic/openrouter-watch.git
cd openrouter-watch
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -e .
cd web
npm ci
npm run build
cd ..
.\.venv\Scripts\openrouter-watch.exe
```

**Clone, build once and start (macOS / Linux):**

```bash
git clone https://github.com/shiftyjmusic/openrouter-watch.git
cd openrouter-watch
python3 -m venv .venv
.venv/bin/python -m pip install --upgrade pip
.venv/bin/python -m pip install -e .
cd web
npm ci
npm run build
cd ..
.venv/bin/openrouter-watch
```

Continue with [Step 3](#step-3--start-openrouter-watch-later) to start the app again later.

### Step 3 — Start OpenRouter Watch later

Option A opens the dashboard in your browser automatically after the installer finishes; Option B starts it at the end of the setup commands. The dashboard address is normally <http://127.0.0.1:8788>.

Use the matching launcher or command whenever you want to start OpenRouter Watch again:

| OS | Option A — Release bundle | Option B — Git clone |
| --- | --- | --- |
| **Windows** | Open the folder you chose during installation and double-click **`OpenRouter Watch.bat`**. | Open the cloned `openrouter-watch` folder and double-click **`OpenRouter Watch.bat`**. Alternatively run `.\.venv\Scripts\openrouter-watch.exe` in that folder. |
| **macOS** | Open the folder you chose during installation and double-click **`OpenRouter Watch.command`**. | Open the cloned `openrouter-watch` folder and double-click **`OpenRouter Watch.command`**. Alternatively run `.venv/bin/openrouter-watch` in that folder. |
| **Linux** | Open the folder you chose during installation and run **`openrouter-watch.sh`** (or double-click **`OpenRouter Watch.desktop`**). | Open the cloned `openrouter-watch` folder and run **`./openrouter-watch.sh`**. Alternatively run `.venv/bin/openrouter-watch` in that folder. |

Close the launcher's terminal window (or press <kbd>Ctrl</kbd>+<kbd>C</kbd> in it) to stop OpenRouter Watch. For Option B, after a `git pull` that changes frontend code, run `npm ci` and `npm run build` inside `web/` again; for tests and development tools see [CONTRIBUTING.md](CONTRIBUTING.md).

Ready to configure your first guardrail? Continue with [Quick start: your first guardrail](#quick-start-your-first-guardrail-deepseek-v41-flash-1214).

### Compatibility

| Area | Support |
| --- | --- |
| **Operating systems** | Windows, macOS and Linux. The browser-based dashboard is the primary interface and works wherever Python runs. |
| **Desktop window (optional)** | Provided by `pywebview` (`openrouter-watch[desktop]`); uses the operating system's webview. On Linux this needs GTK/WebKit2GTK support; the browser UI needs no extra desktop toolkit. |
| **Credential storage** | Prefers the OS keychain: Windows Credential Manager, macOS Keychain or Linux Secret Service. If no keychain is available, a restricted fallback file is used and the UI shows a warning. `OPENROUTER_MANAGEMENT_KEY` overrides stored credentials. |
| **Headless / server use** | Use `--no-browser` with `OPENROUTER_MANAGEMENT_KEY`; the CLI works without a running server. |
| **Git clone (Option B) / source builds** | Python 3.11+, Git and Node.js 20.19+ (or 22+) for the frontend build; no `uv` required. |

## Quick start: your first guardrail (DeepSeek V4.1 Flash 1214)

This walkthrough starts right after you installed and opened OpenRouter Watch for the first time. It uses **DeepSeek V4.1 Flash 1214** (`deepseek/deepseek-v4.1-flash-1214`) as the example model.

You need two different keys in OpenRouter:

- a **Management API key** for OpenRouter Watch itself (read/write access to credits, API keys and guardrails), and
- a normal **inference API key** for your harness. Create it in OpenRouter; it is not pasted into OpenRouter Watch.

### Step 1 — Get a Management API key

1. Open OpenRouter Watch in your browser — normally `http://127.0.0.1:8788`.
2. Click **Settings** (the sliders icon in the top right, or the **Settings** tab).
3. In the **Management key** section, click **OpenRouter Management Keys** (or open <https://openrouter.ai/settings/management-keys>).
4. Create a Management API key. For full functionality it needs read/write access to credits, API keys and guardrails. A workspace management key works out of the box; for a fine-grained key enable **Credits read**, **API keys read/write** and **Guardrails read/write** (see [docs/permissions.md](docs/permissions.md)).
5. Copy the Management key.

### Step 2 — Connect the Management key

1. Back in OpenRouter Watch, paste the key into **Management API key** and click **Save key**.
2. The badge should change to **Configured**. In **Permissions**, the read checks for **Credits**, **API keys** and **Policies** should show **Allowed**. If one is denied, adjust the key scopes in OpenRouter and save the key again.
3. The **Credits** pill in the header should now show your balance instead of **Connect key**.

### Step 3 — Create a model-specific API key in OpenRouter

The recommended workflow is one inference key per model or harness, for example `deepseek-flash-1214-prod`.

1. Open the **API Keys** tab in OpenRouter Watch and click **Manage API keys** (or open <https://openrouter.ai/workspaces/default/keys>).
2. Create a normal inference key named `deepseek-flash-1214-prod` and copy it into your harness. Do not paste this inference key into OpenRouter Watch.
3. Return to OpenRouter Watch. The new key can be loaded with **Refresh** on the API Keys page or **Refresh keys** inside the Apply guardrail modal in Step 6.

### Step 4 — Open DeepSeek V4.1 Flash 1214 in Analyze

1. Click **Analyze**.
2. Click the quickstart chip **DeepSeek V4.1 Flash 1214**. If it is not visible, press <kbd>Ctrl</kbd>+<kbd>K</kbd> (or click the search field), type `DeepSeek V4.1 Flash 1214`, and choose `deepseek/deepseek-v4.1-flash-1214`.
3. The provider table now lists every provider endpoint for this model with effective input/output prices, cache hit rate, list prices, performance data and capability badges. Use the **Cheapest input**, **Cheapest output** and **Best price-performance** badges, sort by **Effective input**, or expand **Workload cost & speed** to compare.

### Step 5 — Select the providers you want

1. Tick the checkbox on the left of each provider you want to allow. Start with the cheapest provider for your workload; optionally add one or two backup providers. Clicking a provider name in a KPI card or chart jumps to its row.
2. Remember that OpenRouter guardrails work at **provider** level, not endpoint level. If a provider shows **Multiple endpoints !**, allowing it allows all of its endpoints and OpenRouter chooses the concrete endpoint per request.
3. With at least one provider selected, a bar appears at the bottom showing **N providers selected**. Click **Apply guardrail**.

### Step 6 — Review and apply the guardrail

The **Apply guardrail** modal opens. Nothing has changed on OpenRouter yet.

1. **Left column — Guardrail:**
   - Choose **New guardrail** for your first setup and enter a clear name, for example `DeepSeek V4.1 Flash 1214 - best providers`.
   - Check **Allowed providers & endpoints**: every selected provider and every endpoint are written out with their precision, ZDR, tools and service-tier badges.
   - If a suitable guardrail already exists, choose **Existing guardrail** instead.
2. **Right column — API keys:**
   - Tick your key, for example `deepseek-flash-1214-prod`.
   - If the key is missing, click **Refresh keys** in the card header. Otherwise the key list is cached for up to 15 minutes.
   - Check the **Current guardrail** label under each key: green means it already matches the target, red means it will be replaced. If a replacement warning appears, review it before continuing.
3. Verify the footer summary (`N providers · 1 key selected`) and click **Apply guardrail** to confirm.
4. Wait for the success toast (**Guardrail created and assigned.**). The allowed provider rows now show a gold lock badge to the left of the provider list.

### Step 7 — Verify and use the key in your harness

1. Open **API Keys** and confirm your key now shows the guardrail name in the **Guardrails** column. Use **Edit limit** on the key to set a credit limit and reset interval if needed.
2. In **Analyze**, choose your guardrail in the **Guardrail** dropdown. Allowed rows carry the gold lock; enable **Only allowed by guardrail** to hide everything else.
3. In your harness or agent, use the inference key from Step 3 with model ID `deepseek/deepseek-v4.1-flash-1214`. Requests with that key can only go to the providers allowed by its guardrail; OpenRouter still chooses the exact endpoint at request time.

### Quick troubleshooting

- **Credits show "Connect key"** — no Management API key is saved; repeat Step 2.
- **"Management key required" on API Keys** — open Settings and save a Management API key; if permissions are denied, check the key scopes.
- **A newly created API key does not appear** — click **Refresh keys** in the Apply guardrail modal, or **Refresh** on the API Keys page.
- **No lock appears on a provider row** — select the guardrail in the Analyze **Guardrail** dropdown. A guardrail is only applied after you confirm the modal.
- **A write action returns a permission error** — the Management API key lacks write access for guardrails or API keys; update its scopes in OpenRouter and save it again (see [docs/permissions.md](docs/permissions.md)).

## Management key and security

OpenRouter Watch needs an OpenRouter **Management API key** — **not an inference key**. You do not need to give the app your inference key or route your prompts through it. The Settings page links directly to [OpenRouter Management Keys](https://openrouter.ai/settings/management-keys), and the API Keys page links to [OpenRouter API keys](https://openrouter.ai/workspaces/default/keys) so you can create or manage keys in OpenRouter itself.

- **Where is the key stored?** When a keychain is available it is stored there (Windows Credential Manager, macOS Keychain, Linux Secret Service). `OPENROUTER_MANAGEMENT_KEY` can override stored credentials for headless setups. If no keychain is available, a fallback file with restricted permissions is used and the UI clearly warns you.
- **What is visible in the browser?** The full key is never returned by the HTTP API — only a masked form such as `sk-or-v…d143` and the storage kind (`keyring`, `env`, `file`).
- **Where does it go?** The local backend binds to `127.0.0.1` and talks to OpenRouter's API over HTTPS. There is no telemetry, no third-party service and no inference traffic passing through the app. Your prompts and model responses stay in your own harness.
- **What can it change?** Mutating actions are previewed and require explicit confirmation; the CLI requires `--yes` or runs with `--dry-run`. Settings probes permissions live and shows a clear error if a write grant is missing — read-only usage works without write permissions.
- **Can I remove or rotate it?** Yes. Remove the key in Settings to delete the stored credential; rotate it in OpenRouter at any time and paste the new one.
- **Is it open?** Yes — MIT licensed, self-hosted and auditable. See [SECURITY.md](SECURITY.md) and [docs/permissions.md](docs/permissions.md) for the local security model and permission matrix.

## Configuration

| Variable | Purpose |
| --- | --- |
| `OPENROUTER_MANAGEMENT_KEY` | Management key override (takes precedence over stored keys). |
| `OPENROUTER_WATCH_CONFIG_DIR` | Override the config directory used for config and fallback credentials. |
| `OPENROUTER_WATCH_HOST` / `--host` | Bind address (default `127.0.0.1`). |
| `OPENROUTER_WATCH_PORT` / `--port` | Preferred port (default `8788`; the next 20 free ports are tried). |
| `OPENROUTER_WATCH_NO_BROWSER` / `--no-browser` | Do not open the browser on start. |

## Important limitations

- OpenRouter policies allow **providers**, not individual endpoint variants. Selecting `fireworks` allows all Fireworks endpoints (`flex`, `spot`, `ultra`, `us`, …); OpenRouter decides the endpoint at request time. OpenRouter Watch flags multi-endpoint providers and provides a copyable per-request `provider.only` route snippet, but guardrails cannot enforce endpoint selection.
- Only **Model & Provider Access** policies are managed. Budget and moderation policies stay in OpenRouter.
- Effective pricing and performance use OpenRouter's public frontend endpoints; when unavailable, the app falls back to list prices and shows a warning. Data can change without notice.
- Fine-grained management key permissions depend on OpenRouter. Write permissions are verified on demand; read access is probed live.
- The app does not switch providers automatically and does not proxy inference — it only applies explicit changes you confirm.

## Documentation and development

- [docs/cli.md](docs/cli.md) — CLI reference
- [docs/permissions.md](docs/permissions.md) — management key permissions and storage
- [docs/release.md](docs/release.md) — release process and maintenance of both installation paths
- [SECURITY.md](SECURITY.md) — local security model and vulnerability reporting
- [CONTRIBUTING.md](CONTRIBUTING.md) — development workflow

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

```text
openrouter-watch/
├─ src/openrouter_watch/   FastAPI app, CLI, services, OpenRouter adapters
├─ web/                    Svelte 5 + Vite + TypeScript frontend
├─ tests/                  pytest tests (services, API, CLI)
├─ docs/                   CLI reference, permissions matrix, release notes, screenshots
├─ installers/             per-OS bundle installers
├─ OpenRouter Watch.*      launchers for Git-clone installs (Windows/macOS)
├─ openrouter-watch.sh     launcher for Git-clone installs (Linux)
└─ .github/                CI, issue/PR templates
```

### Translations

UI strings live as flat JSON dictionaries in `web/src/i18n/<locale>.json`. All 20 locales are translated; `en.json` and `de.json` are the reference dictionaries, and the additional 18 locales cover European, Asian and RTL languages. When adding or changing a string, update all locale files and run `npm run i18n:check` to verify that every locale has exactly the same keys and placeholders as `en.json`. Locale metadata (native name, flag, short code, text direction) lives in `web/src/i18n/index.ts`.

## License

MIT — see [LICENSE](LICENSE).
