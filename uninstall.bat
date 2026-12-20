@echo off
rem Removes Luke from this PC (2026-12-19): interface\luke_uninstall.py says every step and asks first.
rem
rem   uninstall.bat                 stop Luke, take out his hooks, shortcuts and profile block, keep your data in a
rem                                 dated folder in your home folder (asked), remove the program
rem   uninstall.bat --dry-run       say what it would do, change nothing
rem   uninstall.bat --delete-data   delete your profile, settings and memories instead of keeping them
rem   uninstall.bat --yes           do not ask (your data is kept unless --delete-data)
setlocal EnableExtensions
set "ROOT=%~dp0"
set "PY="
rem The Python Luke's environment was made from (pyvenv.cfg "home"): the environment itself is about to be removed.
if exist "%ROOT%interface\server-venv\pyvenv.cfg" (
  for /f "usebackq tokens=1,* delims==" %%a in ("%ROOT%interface\server-venv\pyvenv.cfg") do (
    if /I "%%~a"=="home " set "PYHOME=%%~b"
  )
)
if defined PYHOME (
  for /f "tokens=* delims= " %%h in ("%PYHOME%") do set "PYHOME=%%h"
)
if defined PYHOME if exist "%PYHOME%\python.exe" set PY="%PYHOME%\python.exe"
if not defined PY (
  py -3.11 -c "import sys" >nul 2>&1 && set "PY=py -3.11"
)
if not defined PY (
  where python >nul 2>&1 && set "PY=python"
)
if not defined PY (
  echo Python is needed to remove Luke cleanly, and none was found. Delete the folder %ROOT% by hand; then remove
  echo the shortcuts named Luke from the Desktop, Start and Startup folders.
  exit /b 1
)
%PY% "%ROOT%interface\luke_uninstall.py" %*
