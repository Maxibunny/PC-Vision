@echo off
setlocal
chcp 65001 >nul
set PYTHONIOENCODING=utf-8
cd /d "%~dp0pc_vision_backend"
if not exist ".venv\Scripts\python.exe" (
    echo [PC Vision AUDIT] No backend virtual environment: .venv\Scripts\python.exe
    echo Run 02_START_DJANGO.cmd first to install dependencies.
    pause
    exit /b 1
)
echo [PC Vision AUDIT] Django, MCP, Ollama and batch worker should be running in separate windows.
echo [PC Vision AUDIT] Checking real ONNX models, Python tests, DB tests and service APIs.
".venv\Scripts\python.exe" -m vision.audit --full --require-services
set AUDIT_RC=%ERRORLEVEL%
echo.
if not "%AUDIT_RC%"=="0" (
    echo [PC Vision AUDIT] FAILED or services unavailable. See pc_vision_backend\PCVISION_FINAL_AUDIT.json
) else (
    echo [PC Vision AUDIT] Backend checks PASSED.
)
echo.
echo [PC Vision AUDIT] Checking Android Gradle compilation (requires configured Android SDK)...
cd /d "%~dp0pc-vision-android"
call gradlew.bat :app:assembleDebug --no-daemon
set GRADLE_RC=%ERRORLEVEL%
if not "%GRADLE_RC%"=="0" (
    echo [PC Vision AUDIT] Android assembly FAILED. Check Gradle output above.
) else (
    echo [PC Vision AUDIT] Android :app:assembleDebug PASSED.
)
if not "%AUDIT_RC%"=="0" (pause & exit /b 1)
if not "%GRADLE_RC%"=="0" (pause & exit /b 1)
echo [PC Vision AUDIT] ALL automated checks passed. Manual device tests and quality measurements still required.
pause
exit /b 0
