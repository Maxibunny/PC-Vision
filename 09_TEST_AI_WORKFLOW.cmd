@echo off
setlocal
cd /d "%~dp0pc_vision_backend"
if not exist ".venv\Scripts\python.exe" (
  echo [PC Vision S16] Missing Python venv. First run 02_START_DJANGO.cmd.
  pause
  exit /b 1
)
echo [PC Vision S16] Start 02_START_DJANGO.cmd and 04_START_MCP.cmd in separate windows.
echo [PC Vision S16] Ollama and qwen3-vl:2b-instruct must be available.
echo [PC Vision S16] This runs a real approved 2-3 step chain, using CV tools.
".venv\Scripts\python.exe" -m vision.ai.workflow_smoke
set "CODE=%errorlevel%"
if not "%CODE%"=="0" echo [PC Vision S16] Failed. See message above.
pause
exit /b %CODE%
