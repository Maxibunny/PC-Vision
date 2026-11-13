@echo off
setlocal
cd /d "%~dp0pc_vision_backend"
if not exist ".venv\Scripts\python.exe" (
 echo [PC Vision AI] First run 02_START_DJANGO.cmd to create the Python environment.
 pause
 exit /b 1
)
echo [PC Vision AI] Testing real image-to-text inference via local Ollama...
.venv\Scripts\python.exe -m vision.ai.smoke
if errorlevel 1 (
 echo [PC Vision AI] FAILED. Check Ollama, model download and logs above.
 pause
 exit /b 1
)
echo [PC Vision AI] Model responded to the test image.
pause
endlocal
