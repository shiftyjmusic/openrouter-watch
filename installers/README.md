# OpenRouter Watch installers

Small per-OS helpers for people who want to install OpenRouter Watch without typing virtual-environment commands.

| OS | Installer | Double-click launcher created |
| --- | --- | --- |
| Windows | [`windows/Install OpenRouter Watch.bat`](windows/Install%20OpenRouter%20Watch.bat) | `OpenRouter Watch.bat` |
| macOS | [`macos/Install OpenRouter Watch.command`](macos/Install%20OpenRouter%20Watch.command) | `OpenRouter Watch.command` |
| Linux | [`linux/install-openrouter-watch.sh`](linux/install-openrouter-watch.sh) | `openrouter-watch.sh` and `OpenRouter Watch.desktop` |

## What the installers do

1. Check that Python **3.11+** is available.
2. Ask where to install OpenRouter Watch (you can choose any folder; the default is `~/OpenRouterWatch` or `%USERPROFILE%\OpenRouterWatch`).
3. Create a local `.venv` in that folder.
4. Install the wheel sitting next to the installer when one is present; otherwise install `openrouter-watch` from PyPI.
5. Create a double-click launcher in the install folder and start OpenRouter Watch.

No administrator rights are required. Only **Python 3.11+** is needed; Git, Node.js and `uv` are not required for the release bundles. The first launch opens the dashboard in your browser; enter your OpenRouter Management API key under **Settings → Management key**. The app links directly to OpenRouter's Management Keys page.

Download the per-OS bundle from the [latest GitHub release](https://github.com/shiftyjmusic/openrouter-watch/releases/latest) and extract it completely before running the installer; keep the installer next to the bundled `openrouter_watch-*.whl`.

## Windows

1. Install Python 3.11+ if it is not already available: download from <https://www.python.org/downloads/windows/> and tick **Add python.exe to PATH**, or run `winget install -e --id Python.Python.3.12`.
2. Download and extract `OpenRouter-Watch-Windows.zip`. Keep `Install OpenRouter Watch.bat` and `openrouter_watch-*.whl` in the same folder.
3. Double-click `Install OpenRouter Watch.bat`.
4. Windows SmartScreen may show a warning for a downloaded script: choose **More info → Run anyway** if you trust the source.
5. After installation, double-click **`OpenRouter Watch.bat`** in the chosen folder whenever you want to start the app.

## macOS

1. Install Python 3.11+ if needed (<https://www.python.org/downloads/macos/> or `brew install python`).
2. Download and extract `OpenRouter-Watch-macOS.zip`.
3. Right-click `Install OpenRouter Watch.command` and choose **Open**. macOS may block downloaded scripts the first time: allow it in **System Settings → Privacy & Security** if needed.
4. Choose an install folder. The installer creates **`OpenRouter Watch.command`** there; double-click it to start the app.

If Terminal reports that the script is not executable after downloading, run:

```bash
chmod +x "Install OpenRouter Watch.command"
```

## Linux

1. Install Python 3.11+ and venv support if needed (for Debian/Ubuntu: `sudo apt install python3 python3-venv python3-pip`).
2. Download and extract `OpenRouter-Watch-Linux.tar.gz`, then make the installer executable:

   ```bash
   chmod +x install-openrouter-watch.sh
   ```

3. Run it by double-clicking (if your file manager allows executing scripts) or from a terminal:

   ```bash
   ./install-openrouter-watch.sh
   ```

4. Choose an install folder. Start OpenRouter Watch later with `openrouter-watch.sh` or `OpenRouter Watch.desktop` in that folder.

On Debian/Ubuntu, Python's `venv` support may need to be installed first:

```bash
sudo apt install python3 python3-venv python3-pip
```

The `.desktop` file is created with `Terminal=true`, so the app opens in a terminal window and you can close it to stop the server. Some file managers ask you to mark `.desktop` files as trusted the first time; that is normal for locally created launchers.

## Package source and offline bundles

When a wheel named `openrouter_watch-*.whl` is in the same folder as the installer, the installer uses that wheel. Release bundles always include the wheel; keep the installer and wheel together after extracting.

If no local wheel is present, the installer tries to install `openrouter-watch` from PyPI, which only works once the package is published there. The installer still downloads Python dependencies from PyPI unless they are already available in your pip cache, so an internet connection is needed for the first install.

## Development overrides

Maintainers: see [docs/release.md](../docs/release.md) for the release workflow and how to keep these installers in sync with the Git-clone launchers in the repository root.

The scripts accept these environment variables:

| Variable | Purpose |
| --- | --- |
| `OPENROUTER_WATCH_INSTALL_DIR` | Skip the folder selection and install into this directory. |
| `OPENROUTER_WATCH_PACKAGE` | Install this package spec, wheel path or URL instead of auto-detecting. |
| `OPENROUTER_WATCH_PYTHON` | Use a specific Python executable. |
| `OPENROUTER_WATCH_NO_LAUNCH` | Set to `1` to install without starting the app. |

## Notes

- The `.venv` inside the install folder contains absolute paths, so move the folder only before installing, or run the installer again afterwards.
- To uninstall, remove the key in **Settings → Management key**, then delete the install folder. Nothing is written to system directories or the registry.
- The browser dashboard is the default. The optional native desktop window (`pip install "openrouter-watch[desktop]"` inside the `.venv`) needs OS webview support; see the main README for platform notes.
