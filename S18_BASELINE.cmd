@echo off
setlocal
chcp 65001 >nul
cd /d "%~dp0"
if exist "pc_vision_backend\.venv\Scripts\python.exe" (
  "pc_vision_backend\.venv\Scripts\python.exe" "pc_vision_backend\s18_baseline.py"
) else (
  py -3 "pc_vision_backend\s18_baseline.py"
)
exit /b %ERRORLEVEL%
