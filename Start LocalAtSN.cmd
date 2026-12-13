@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo The local Python environment is missing. See docs\INSTALLATION.md.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" -I -B -S launch.py %*
if errorlevel 1 pause
