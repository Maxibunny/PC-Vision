@echo off
setlocal
cd /d "%~dp0pc_vision_backend"
if not exist ".venv\Scripts\python.exe" (
    echo [S15] Missing venv. Run 02_START_DJANGO.cmd first.
    pause
    exit /b 1
)
echo [S15] Live test: Django + Ollama + FastMCP must already be running.
".venv\Scripts\python.exe" -m vision.ai.agent_smoke
if errorlevel 1 (
    echo [S15] FAILED. Check 02_START_DJANGO.cmd, 04_START_MCP.cmd and Ollama.
    pause
    exit /b 1
)
echo [S15] PASSED.
pause
