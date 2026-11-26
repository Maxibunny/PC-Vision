@echo off
setlocal EnableExtensions
set "PYTHONIOENCODING=utf-8"
pushd "%~dp0pc_vision_backend" || exit /b 2
if not exist ".venv\Scripts\python.exe" (
  echo [ERROR] Backend venv missing.
  popd
  exit /b 1
)
".venv\Scripts\python.exe" s23_smoke.py
set "RC=%ERRORLEVEL%"
popd
exit /b %RC%
