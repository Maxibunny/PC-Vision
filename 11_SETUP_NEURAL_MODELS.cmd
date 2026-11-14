@echo off
setlocal
cd /d "%~dp0pc_vision_backend" || exit /b 1
if not exist ".venv\Scripts\python.exe" (
  echo [PC Vision S17] .venv not found. Run 02_START_DJANGO.cmd first.
  pause
  exit /b 1
)
echo [PC Vision S17] Installing ONNX Runtime for Python Windows CPU...
".venv\Scripts\python.exe" -m pip install "onnxruntime>=1.23,<2"
if errorlevel 1 goto failed
echo [PC Vision S17] Downloading ONLY allowlisted ONNX models, validating SHA-256...
".venv\Scripts\python.exe" -m vision.neural.installer --model all
if errorlevel 1 goto failed
echo [PC Vision S17] Model setup done. Restart Django and MCP.
pause
exit /b 0
:failed
echo [PC Vision S17] Installation failed. See network and checksum errors above.
pause
exit /b 1
