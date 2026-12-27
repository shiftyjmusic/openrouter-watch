#!/bin/bash
set -e
cd "$(dirname "$0")" || exit 1
if [ ! -x ".venv/bin/openrouter-watch" ]; then
  echo "OpenRouter Watch is not set up yet."
  echo "Follow the \"Step 2, Option B - Git clone\" steps in README.md first."
  read -r -p "Press Return to close..." _
  exit 1
fi
echo "Starting OpenRouter Watch..."
echo "Close this window to stop the application."
exec ".venv/bin/openrouter-watch"
