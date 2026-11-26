@echo off
setlocal
cd /d "%~dp0"

where uv >nul 2>&1
if errorlevel 1 (
  echo uv not found. Install: https://docs.astral.sh/uv/
  exit /b 1
)

uv sync --all-groups
if errorlevel 1 exit /b 1

uv run mugitus
exit /b %ERRORLEVEL%
