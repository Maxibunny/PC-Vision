@echo off
setlocal
cd /d "%~dp0pc_vision_backend" || exit /b 1
".venv\Scripts\python.exe" -m vision.neural.smoke
if errorlevel 1 (
  echo [PC Vision S17] Neural smoke test FAILED.
  pause
  exit /b 1
)
echo [PC Vision S17] Neural smoke test PASSED.
pause
