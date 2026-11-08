@echo off
setlocal EnableExtensions
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0RUN_ANDROID_APP.ps1"
set "RESULT=%ERRORLEVEL%"
if not "%RESULT%"=="0" echo [ERROR] Android build or emulator startup failed. See above.
pause
exit /b %RESULT%
