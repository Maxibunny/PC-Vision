@echo off
setlocal
cd /d "%~dp0"
where ollama >nul 2>&1
if errorlevel 1 (
 echo [PC Vision AI] Ollama is not installed or not in PATH.
 echo [PC Vision AI] Install from https://ollama.com/download/windows
 echo [PC Vision AI] Restart CMD after installation.
 pause
 exit /b 1
)
ollama --version
set "PCVISION_VLM_MODEL=qwen3-vl:2b-instruct"
echo [PC Vision AI] Model: %PCVISION_VLM_MODEL%
echo [PC Vision AI] Official Qwen3-VL 2B vision model; approx. 1.9 GB download.
choice /m "Download the model now (requires Internet)?"
if errorlevel 2 exit /b 0
ollama pull %PCVISION_VLM_MODEL%
if errorlevel 1 (
 echo [PC Vision AI] Download failed. Check Ollama/Internet.
 pause
 exit /b 1
)
echo [PC Vision AI] Model downloaded. Check the running Ollama app.
ollama list
pause
endlocal
