@echo off
setlocal EnableExtensions
cd /d "%~dp0pc_vision_backend" || (
  echo [PC Vision AI] Project backend not found.
  pause
  exit /b 1
)
set "VENV_PY=%CD%\.venv\Scripts\python.exe"
if not exist "%VENV_PY%" (
  echo [PC Vision AI] Python environment missing. Run 02_START_DJANGO.cmd first.
  pause
  exit /b 1
)
echo [PC Vision AI] Checking and starting local Ollama when necessary...
"%VENV_PY%" -m vision.ai.ollama_start
set "CODE=%ERRORLEVEL%"
if not "%CODE%"=="0" (
  echo [PC Vision AI] NOT READY. Read the error above.
) else (
  echo [PC Vision AI] Ollama is ready for requests from Django.
)
pause
exit /b %CODE%
