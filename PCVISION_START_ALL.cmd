@echo off
setlocal EnableExtensions
set "ROOT=%~dp0"
set "PYTHONIOENCODING=utf-8"
set "ACTION=%~1"
if not defined ACTION set "ACTION=start"
if /i "%ACTION%"=="audit" (
  call "%ROOT%13_FINAL_AUDIT.cmd"
  exit /b
)
if /i "%ACTION%"=="start" set "ACTION=start"
if /i "%ACTION%"=="status" set "ACTION=status"
if not "%ACTION%"=="start" if not "%ACTION%"=="status" (
  echo Usage: PCVISION_START_ALL.cmd [start^|status^|audit]
  exit /b 2
)
pushd "%ROOT%pc_vision_backend" || exit /b 2
if not exist ".venv\Scripts\python.exe" (
  echo [ERROR] Backend venv missing. Run 02_START_DJANGO.cmd once to prepare dependencies.
  popd
  exit /b 1
)
".venv\Scripts\python.exe" s22_services.py %ACTION%
set "RC=%ERRORLEVEL%"
popd
exit /b %RC%
