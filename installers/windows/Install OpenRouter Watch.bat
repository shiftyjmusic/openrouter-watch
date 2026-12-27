@echo off
chcp 65001 >nul
setlocal EnableExtensions
title OpenRouter Watch Installer
cd /d "%~dp0"

echo ==================================================
echo  OpenRouter Watch - Installer
echo ==================================================
echo.

set "PYTHON_CMD="
call :try_python py -3.13
call :try_python py -3.12
call :try_python py -3.11
call :try_python py -3
call :try_python python3
call :try_python python

if not defined PYTHON_CMD (
  echo Python 3.11 or newer was not found.
  echo.
  echo Install Python from https://www.python.org/downloads/
  echo and enable "Add python.exe to PATH" during setup.
  echo.
  pause
  exit /b 1
)

for /f "delims=" %%V in ('%PYTHON_CMD% -c "import sys; print(sys.version.split()[0])"') do set "PY_VERSION=%%V"
echo Using Python %PY_VERSION%.
echo.

if defined OPENROUTER_WATCH_INSTALL_DIR (
  set "INSTALL_DIR=%OPENROUTER_WATCH_INSTALL_DIR%"
  goto :install_dir_ready
)

set "DEFAULT_DIR=%USERPROFILE%\OpenRouterWatch"
set "INSTALL_DIR="
set "DIR_FILE=%TEMP%\orwatch-install-dir.txt"
if exist "%DIR_FILE%" del /q "%DIR_FILE%" >nul 2>nul
powershell -NoProfile -STA -Command "Add-Type -AssemblyName System.Windows.Forms; $dialog = New-Object System.Windows.Forms.FolderBrowserDialog; $dialog.Description = 'Choose a folder for OpenRouter Watch'; if (Test-Path (Join-Path $env:USERPROFILE 'OpenRouterWatch')) { $dialog.SelectedPath = Join-Path $env:USERPROFILE 'OpenRouterWatch' } else { $dialog.SelectedPath = $env:USERPROFILE }; if ($dialog.ShowDialog() -eq 'OK') { [System.IO.File]::WriteAllText((Join-Path $env:TEMP 'orwatch-install-dir.txt'), $dialog.SelectedPath) }" >nul 2>nul
if exist "%DIR_FILE%" set /p "INSTALL_DIR="<"%DIR_FILE%"
if exist "%DIR_FILE%" del /q "%DIR_FILE%" >nul 2>nul
if defined INSTALL_DIR goto :install_dir_ready

set /p "INSTALL_DIR=Install folder [%DEFAULT_DIR%]: "
if not defined INSTALL_DIR set "INSTALL_DIR=%DEFAULT_DIR%"
set "INSTALL_DIR=%INSTALL_DIR:"=%"

:install_dir_ready

if not exist "%INSTALL_DIR%" mkdir "%INSTALL_DIR%"
if errorlevel 1 (
  echo Could not create installation folder:
  echo   %INSTALL_DIR%
  pause
  exit /b 1
)
for %%I in ("%INSTALL_DIR%") do set "INSTALL_DIR=%%~fI"
echo Installing into: %INSTALL_DIR%
echo.

set "VENV_DIR=%INSTALL_DIR%\.venv"
set "VENV_PY=%VENV_DIR%\Scripts\python.exe"
if not exist "%VENV_PY%" (
  echo Creating Python virtual environment...
  %PYTHON_CMD% -m venv "%VENV_DIR%"
  if errorlevel 1 (
    echo Failed to create the virtual environment.
    echo Make sure Python 3.11+ is installed correctly and try again.
    pause
    exit /b 1
  )
)

set "PACKAGE=openrouter-watch"
if defined OPENROUTER_WATCH_PACKAGE set "PACKAGE=%OPENROUTER_WATCH_PACKAGE%"
if not defined OPENROUTER_WATCH_PACKAGE (
  for %%F in ("%~dp0openrouter_watch-*.whl") do if exist "%%~fF" set "PACKAGE=%%~fF"
)

echo Installing OpenRouter Watch...
echo   Package: %PACKAGE%
"%VENV_PY%" -m pip install --disable-pip-version-check --upgrade "%PACKAGE%"
if errorlevel 1 (
  echo.
  echo Installation failed. Check your internet connection and try again,
  echo or download a release bundle with openrouter_watch-*.whl next to this installer.
  pause
  exit /b 1
)

set "LAUNCHER=%INSTALL_DIR%\OpenRouter Watch.bat"
> "%LAUNCHER%" (
  echo @echo off
  echo title OpenRouter Watch
  echo cd /d "%%~dp0"
  echo if not exist ".venv\Scripts\openrouter-watch.exe" goto missing
  echo echo Starting OpenRouter Watch...
  echo echo Close this window to stop the application.
  echo ".venv\Scripts\openrouter-watch.exe"
  echo if errorlevel 1 pause
  echo exit /b 0
  echo :missing
  echo echo OpenRouter Watch is not installed correctly. Run the installer again.
  echo pause
  echo exit /b 1
)

echo.
echo Installation complete.
echo Launcher: %LAUNCHER%
if /i "%OPENROUTER_WATCH_NO_LAUNCH%"=="1" (
  echo Launch skipped: OPENROUTER_WATCH_NO_LAUNCH=1
) else (
  echo Starting OpenRouter Watch...
  start "" "%LAUNCHER%"
)
exit /b 0

:try_python
if defined PYTHON_CMD goto :eof
%* -c "import sys; sys.exit(0 if sys.version_info >= (3, 11) else 1)" >nul 2>nul
if not errorlevel 1 set "PYTHON_CMD=%*"
goto :eof
