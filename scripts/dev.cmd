@echo off
setlocal
cd /d "%~dp0.."
if not exist ".venv\Scripts\python.exe" (
  echo Python environment missing. Follow first-time setup in README.md.
  exit /b 1
)
".venv\Scripts\python.exe" scripts\dev.py %*
exit /b %errorlevel%
