@echo off
title OpenRouter Watch
cd /d "%~dp0"
if not exist ".venv\Scripts\openrouter-watch.exe" (
  echo OpenRouter Watch is not set up yet.
  echo Follow the "Step 2, Option B - Git clone" steps in README.md first.
  pause
  exit /b 1
)
echo Starting OpenRouter Watch...
echo Close this window to stop the application.
".venv\Scripts\openrouter-watch.exe"
if errorlevel 1 pause
exit /b 0
