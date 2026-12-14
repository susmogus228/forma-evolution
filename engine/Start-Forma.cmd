@echo off
setlocal
cd /d "%~dp0"
set "PY=python"
if exist "..\.venv\Scripts\python.exe" set "PY=..\.venv\Scripts\python.exe"
if exist ".venv\Scripts\python.exe" set "PY=.venv\Scripts\python.exe"
"%PY%" -B -c "import mujoco,numpy" 2>nul
if errorlevel 1 (
  echo Python dependencies missing. Follow README.md.
  pause
  exit /b 1
)
"%PY%" -B server.py --port 0 --open
if errorlevel 1 pause
