@echo off
setlocal
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0PREPARE_ANDROID.ps1"
set "RESULT=%ERRORLEVEL%"
if not "%RESULT%"=="0" echo [ERROR] Android preparation failed. Read messages above.
pause
exit /b %RESULT%
