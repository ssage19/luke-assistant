@echo off
rem Luke's installer for Windows (2026-12-18, docs/setup-contract.md). Safe to run again: it skips what is already there.
rem
rem   install.bat              check, install what is missing (asking first for anything outside Luke's folder),
rem                            set Luke up, add the desktop shortcut, start him and open his window
rem   install.bat --dry-run    say what it would do, change nothing
rem   install.bat --yes        do not ask (for a scripted install); still says what it installs and why
rem
rem Outside Luke's folder it only ever installs Python 3.11 (with winget, Microsoft's package manager) and Claude Code
rem (with Anthropic's official installer), and only after you say yes. The rest happens in this folder.
setlocal EnableExtensions
set "ROOT=%~dp0"
set "IFACE=%ROOT%interface"
set "DRY="
set "YES="
:args
if "%~1"=="" goto args_done
if /I "%~1"=="--dry-run" set "DRY=1"
if /I "%~1"=="--yes" set "YES=1"
if /I "%~1"=="-y" set "YES=1"
if /I "%~1"=="--help" goto usage
if /I "%~1"=="-h" goto usage
shift
goto args
:args_done
if defined DRY echo [dry run] Nothing will be changed; each step says what it would do.
echo Luke: installing in %ROOT%
echo.

rem ---- 1. Python 3.11 -------------------------------------------------------------------------------------------
echo 1. Python 3.11 (Luke's server runs on it)
rem LUKE_INSTALL_PRETEND (tests, with --dry-run only): "python", "claude" or "python claude" act as if those were missing
set "PRETEND_PY="
set "PRETEND_CC="
if defined DRY if defined LUKE_INSTALL_PRETEND (
  echo %LUKE_INSTALL_PRETEND% | "%SystemRoot%\System32\findstr.exe" /I "python" >nul && set "PRETEND_PY=1"
  echo %LUKE_INSTALL_PRETEND% | "%SystemRoot%\System32\findstr.exe" /I "claude" >nul && set "PRETEND_CC=1"
)
if defined PRETEND_PY goto python_missing
py -3.11 -c "import sys" >nul 2>&1
if not errorlevel 1 (
  echo    found
  goto python_ok
)
:python_missing
echo    not found. Luke needs Python 3.11; winget can install it for this account:
echo      winget install -e --id Python.Python.3.11
if defined DRY (
  echo    [dry run] would ask, then run that
  goto python_ok
)
where winget >nul 2>&1
if errorlevel 1 (
  echo    winget is not on this PC. Install Python 3.11 from https://www.python.org/downloads/ ^(tick "py launcher"^),
  echo    then run install.bat again.
  goto fail
)
call :ask "   Install Python 3.11 now?"
if errorlevel 1 (
  echo    Stopped: Luke cannot run without Python 3.11.
  goto fail
)
winget install -e --id Python.Python.3.11 --accept-source-agreements --accept-package-agreements
py -3.11 -c "import sys" >nul 2>&1
if errorlevel 1 (
  echo    Python 3.11 is still not found. Open a new terminal and run install.bat again.
  goto fail
)
echo    installed
:python_ok
echo.

rem ---- 2. Claude Code ---------------------------------------------------------------------------------------------
echo 2. Claude Code (how Luke reaches Claude with your account or an API key, and the sessions he manages)
set "CLAUDE="
for /f "delims=" %%c in ('where claude 2^>nul') do if not defined CLAUDE set "CLAUDE=%%c"
if not defined CLAUDE if exist "%USERPROFILE%\.local\bin\claude.exe" set "CLAUDE=%USERPROFILE%\.local\bin\claude.exe"
if defined PRETEND_CC set "CLAUDE="
if defined CLAUDE (
  echo    found: %CLAUDE%
  goto claude_ok
)
echo    not found. Anthropic's official installer puts it in %USERPROFILE%\.local\bin ^(no administrator rights^):
echo      powershell -NoProfile -ExecutionPolicy Bypass -Command "irm https://claude.ai/install.ps1 | iex"
echo    You can skip it if Luke will use another model ^(an OpenAI or Gemini key, or a model on this PC^).
if defined DRY (
  echo    [dry run] would ask, then run that
  goto claude_ok
)
call :ask "   Install Claude Code now?"
if errorlevel 1 (
  echo    skipped: choose another model in Luke's first-run setup, or run install.bat again later
  goto claude_ok
)
powershell -NoProfile -ExecutionPolicy Bypass -Command "irm https://claude.ai/install.ps1 | iex"
if exist "%USERPROFILE%\.local\bin\claude.exe" (
  echo    installed. You sign in from Luke's first-run setup.
) else (
  echo    The installer did not leave claude.exe in %USERPROFILE%\.local\bin. Luke's setup can try again later.
)
:claude_ok
echo.

rem ---- 3. Luke's environment and speech models (interface\setup.py) ---------------------------------------------
echo 3. Luke's environment, libraries and speech models ^(interface\setup.py; several minutes the first time^)
if defined DRY (
  echo    [dry run] would run: py -3.11 "%IFACE%\setup.py" --no-profile
  goto setup_ok
)
py -3.11 "%IFACE%\setup.py" --no-profile
if errorlevel 1 (
  echo    Setup stopped with an error ^(above^). Fix that, then run install.bat again: finished parts are skipped.
  goto fail
)
:setup_ok
echo.

rem ---- 4. Desktop shortcut --------------------------------------------------------------------------------------
echo 4. Shortcuts ^(Desktop and Start: open Luke; Startup: his server starts quietly when you sign in^)
if defined DRY (
  echo    [dry run] would run: powershell -NoProfile -ExecutionPolicy Bypass -File "%IFACE%\install_desktop.ps1"
  goto shortcut_ok
)
powershell -NoProfile -ExecutionPolicy Bypass -File "%IFACE%\install_desktop.ps1"
if errorlevel 1 echo    The shortcuts could not be made ^(above^); Luke still works: interface\luke.ps1 starts him.
:shortcut_ok
echo.

rem ---- 5. Start Luke and open his window ------------------------------------------------------------------------
echo 5. Starting Luke and opening his window; his first-run setup takes it from there
if defined DRY (
  echo    [dry run] would run: "%IFACE%\server-venv\Scripts\python.exe" "%IFACE%\luke_ctl.py" start --hidden
  echo.
  echo [dry run] done: nothing was changed.
  exit /b 0
)
if not exist "%IFACE%\server-venv\Scripts\python.exe" (
  echo    The environment is missing ^(step 3 did not finish^). Run install.bat again.
  goto fail
)
"%IFACE%\server-venv\Scripts\python.exe" "%IFACE%\luke_ctl.py" start --hidden
if errorlevel 1 (
  echo    Luke did not start. "%IFACE%\server-venv\Scripts\python.exe" "%IFACE%\doctor.py" says why.
  goto fail
)
echo.
echo Done. Luke is at http://127.0.0.1:8750
exit /b 0

:ask
if defined YES exit /b 0
choice /C YN /N /M "%~1 [Y/N] "
if errorlevel 2 exit /b 1
exit /b 0

:usage
echo install.bat [--dry-run] [--yes]
exit /b 0

:fail
echo.
echo Luke is not installed yet. Nothing that was finished needs doing again: run install.bat once the line above is sorted.
exit /b 1
