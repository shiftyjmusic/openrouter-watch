#!/bin/bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$SCRIPT_DIR"

echo "=================================================="
echo " OpenRouter Watch - Installer"
echo "=================================================="
echo

PYTHON="${OPENROUTER_WATCH_PYTHON:-}"
if [ -z "$PYTHON" ]; then
  for candidate in python3.13 python3.12 python3.11 python3 python; do
    if command -v "$candidate" >/dev/null 2>&1 && "$candidate" -c 'import sys; raise SystemExit(0 if sys.version_info >= (3, 11) else 1)' >/dev/null 2>&1; then
      PYTHON="$candidate"
      break
    fi
  done
fi

if [ -z "$PYTHON" ] || ! "$PYTHON" -c 'import sys; raise SystemExit(0 if sys.version_info >= (3, 11) else 1)' >/dev/null 2>&1; then
  echo "Python 3.11 or newer was not found."
  echo
  echo "Install Python from https://www.python.org/downloads/"
  echo "or with Homebrew: brew install python"
  echo
  read -r -p "Press Return to close..." _
  exit 1
fi

echo "Using Python: $($PYTHON -c 'import sys; print(sys.version.split()[0])')"
echo

INSTALL_DIR="${OPENROUTER_WATCH_INSTALL_DIR:-}"
if [ -z "$INSTALL_DIR" ]; then
  DEFAULT_DIR="$HOME/OpenRouterWatch"
  if command -v osascript >/dev/null 2>&1; then
    INSTALL_DIR="$(osascript -e 'POSIX path of (choose folder with prompt "Choose a folder for OpenRouter Watch")' 2>/dev/null || true)"
  fi
  if [ -z "$INSTALL_DIR" ]; then
    read -r -p "Install folder [$DEFAULT_DIR]: " INSTALL_DIR || true
  fi
  if [ -z "$INSTALL_DIR" ]; then
    INSTALL_DIR="$DEFAULT_DIR"
  fi
fi
case "$INSTALL_DIR" in
  "~/"*) INSTALL_DIR="$HOME/${INSTALL_DIR#~/}" ;;
esac
INSTALL_DIR="${INSTALL_DIR%/}"
if [ -z "$INSTALL_DIR" ]; then INSTALL_DIR="/"; fi

mkdir -p "$INSTALL_DIR"
echo "Installing into: $INSTALL_DIR"
echo

VENV_DIR="$INSTALL_DIR/.venv"
if [ ! -x "$VENV_DIR/bin/python" ]; then
  echo "Creating Python virtual environment..."
  if ! "$PYTHON" -m venv "$VENV_DIR"; then
    echo "Failed to create the virtual environment."
    read -r -p "Press Return to close..." _
    exit 1
  fi
fi

VENV_PY="$VENV_DIR/bin/python"
PACKAGE="${OPENROUTER_WATCH_PACKAGE:-openrouter-watch}"
if [ -z "${OPENROUTER_WATCH_PACKAGE:-}" ]; then
  for wheel in "$SCRIPT_DIR"/openrouter_watch-*.whl; do
    if [ -f "$wheel" ]; then
      PACKAGE="$wheel"
      break
    fi
  done
fi

echo "Installing OpenRouter Watch..."
echo "  Package: $PACKAGE"
if ! "$VENV_PY" -m pip install --disable-pip-version-check --upgrade "$PACKAGE"; then
  echo
  echo "Installation failed. Check your internet connection and try again,"
  echo "or download a release bundle with openrouter_watch-*.whl next to this installer."
  read -r -p "Press Return to close..." _
  exit 1
fi

LAUNCHER="$INSTALL_DIR/OpenRouter Watch.command"
cat > "$LAUNCHER" <<'EOF'
#!/bin/bash
cd "$(dirname "$0")" || exit 1
if [ ! -x ".venv/bin/openrouter-watch" ]; then
  echo "OpenRouter Watch is not installed correctly. Run the installer again."
  read -r -p "Press Return to close..." _
  exit 1
fi
echo "Starting OpenRouter Watch..."
echo "Close this window to stop the application."
exec ".venv/bin/openrouter-watch"
EOF
chmod +x "$LAUNCHER"

echo
echo "Installation complete."
echo "Launcher: $LAUNCHER"
if [ "${OPENROUTER_WATCH_NO_LAUNCH:-0}" = "1" ]; then
  echo "Launch skipped: OPENROUTER_WATCH_NO_LAUNCH=1"
else
  echo "Starting OpenRouter Watch..."
  open "$LAUNCHER"
fi
