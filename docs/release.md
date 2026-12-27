# Release and installation maintenance

OpenRouter Watch has two supported installation paths. This document explains what belongs to each path and what to keep in sync when releasing.

## Release rule — do not forget the bundles

**Every user-facing change on `main` must be published as a new GitHub Release.** The download links in the README use `/releases/latest/download/...`, and those bundle assets only change when a new `vX.Y.Z` tag is pushed and the Release workflow succeeds. Pushing a commit to `main` alone does **not** update the installers or wheels for end users.

After any feature, bug fix, UI change or documentation change that affects the app:

1. Bump the version everywhere listed in the checklist below.
2. Move the `Unreleased` changelog entries under the new version heading.
3. Run the validation commands.
4. Commit to `main`, push, create and push the annotated `vX.Y.Z` tag.
5. Wait for the **Release** workflow to finish, then verify `/releases/latest` and all bundle download links.

Do not leave user-facing changes sitting only on `main` without a release tag.

## 1. Release bundle (end users)

- **Purpose:** zero-tooling installation for people who only want to use the app. Requires only Python 3.11+.
- **Workflow:** [`.github/workflows/release.yml`](../.github/workflows/release.yml), triggered by pushing a `v*` tag (or manually).
- **What it builds:**
  1. Runs `npm ci` and `npm run build` in `web/`, writing the frontend into `src/openrouter_watch/web/`.
  2. Runs `uv build` for the wheel and sdist and verifies the wheel contains `openrouter_watch/web/index.html`.
  3. Bundles the wheel with the Windows, macOS and Linux installers under `installers/`.
  4. Publishes `OpenRouter-Watch-Windows.zip`, `OpenRouter-Watch-macOS.zip`, `OpenRouter-Watch-Linux.tar.gz`, the wheel and the sdist as GitHub Release assets.
- **Installers:** [installers/](../installers/) check Python 3.11+, create a local `.venv`, install the bundled wheel and create double-click launchers. They do not require Git, Node.js, `uv` or PyPI.
- **README links:** Option A in the README (Step 2) uses stable `/releases/latest/download/...` URLs, so bundle asset names must not change without updating the README.

## 2. Git clone from source (developers and source users)

- **Purpose:** working from a repository checkout. Requires Git, Python 3.11+ and Node.js 20.19+ (or 22+) for the frontend build; `uv` is not required.
- **Setup instructions:** README Step 2, Option B (`git clone`, `.venv`, `pip install -e .`, `npm ci`, `npm run build`).
- **Tracked launchers:** the repository root contains `OpenRouter Watch.bat`, `OpenRouter Watch.command` and `openrouter-watch.sh`. They start the `.venv` created by Option B and use the same launcher names as the release bundle installers.
- **Development tooling and checks:** see [CONTRIBUTING.md](../CONTRIBUTING.md).

## Keeping both paths in sync

- If launcher behavior changes, update the launcher templates written by the OS installers **and** the tracked root launchers (including their “not set up yet” messages, which refer to README Step 2, Option B).
- If the frontend build output location changes, update both the Vite config and the wheel verification step in `release.yml`.
- If runtime dependencies or Python requirements change, update `pyproject.toml`, re-lock with `uv lock` when using uv, and re-test both a release bundle install and a fresh clone setup.
- Do not assume end users have Git, Node.js, `uv` or a compiler. The release-bundle path must stay Python-only.
- Tests and docs that mention versions should stay aligned with the release tag.

## Version bump and release checklist

1. Update the version in:
   - `pyproject.toml`
   - `src/openrouter_watch/__init__.py`
   - `uv.lock` (`openrouter-watch` package entry)
   - `web/package.json` and both root entries in `web/package-lock.json`
   - `README.md` version badge
   - `tests/test_cli.py` version assertion
   - `CHANGELOG.md`
2. Run validation:
   ```bash
   .venv\Scripts\pytest.exe -q        # or: uv run pytest
   .venv\Scripts\ruff.exe check .
   .venv\Scripts\mypy.exe src
   cd web
   npm run i18n:check
   npm run check
   npm test
   npm run build
   ```
3. Commit the release, create an annotated tag `vX.Y.Z`, and push both `main` and the tag:
   ```bash
   git tag -a vX.Y.Z -m "OpenRouter Watch vX.Y.Z"
   git push origin main
   git push origin vX.Y.Z
   ```
4. Wait for the GitHub **Release** workflow to finish and verify:
   - `/releases/latest` points to the new tag.
   - All three bundle download links return HTTP 200.
   - A Windows/macOS/Linux bundle installs in a clean temporary folder using only Python.
5. Smoke-test a fresh clone using the README Step 2, Option B commands and start it through the tracked launcher.

## Documentation boundaries

- **Public for users and contributors:** `README.md`, `CHANGELOG.md`, `SECURITY.md`, `CONTRIBUTING.md`, `LICENSE`, `docs/`, `installers/README.md`.
- **Internal planning documents** (roadmaps, scratch notes) do not belong in the public repository; keep them outside the repo or in a private workspace. `SECURITY.md` stays public because GitHub uses it for vulnerability reporting and the local security model is relevant to users.
