@echo off
setlocal EnableExtensions
rem Portable developer launcher. Run from the repository root or by double click.
rem Python dependencies are installed only in pc_vision_backend\.venv.
set "BACKEND=%~dp0pc_vision_backend"
if not exist "%BACKEND%\manage.py" (
    echo [ERROR] Missing "%BACKEND%\manage.py"
    echo Extract the complete update into the folder containing pc_vision_backend.
    goto :failed
)
pushd "%BACKEND%" || goto :failed
set "VENV_PY=%CD%\.venv\Scripts\python.exe"
if not exist "%VENV_PY%" (
    echo [PC Vision] Creating isolated Python environment in pc_vision_backend\.venv ...
    call :create_venv
    if errorlevel 1 goto :failed_in_backend
)
"%VENV_PY%" -c "import sys; assert sys.version_info >= (3,10)" >nul 2>&1
if errorlevel 1 (
    echo [ERROR] The existing .venv has an unsupported or broken Python interpreter.
    echo [INFO] Back up and recreate pc_vision_backend\.venv using Python 3.10+.
    goto :failed_in_backend
)
echo [PC Vision] Checking required packages...
"%VENV_PY%" -c "import django, corsheaders, PIL, numpy, pydantic, cv2, pytesseract" >nul 2>&1
if errorlevel 1 (
    echo [PC Vision] Installing dependencies from requirements.txt into .venv ...
    "%VENV_PY%" -m pip install -r requirements.txt
    if errorlevel 1 (
        echo [ERROR] Dependency installation failed. Check internet access and pip output.
        goto :failed_in_backend
    )
)
"%VENV_PY%" -c "import django, corsheaders, PIL, numpy, pydantic, cv2, pytesseract" >nul 2>&1
if errorlevel 1 (
    echo [ERROR] One or more required Python packages are still unavailable.
    goto :failed_in_backend
)
rem MCP is optional for the REST app; missing it must not prevent Django from starting.
rem Old launchers checked only Django/CV dependencies, so fastmcp could remain absent.
"%VENV_PY%" -c "from fastmcp import FastMCP, Client" >nul 2>&1
if errorlevel 1 (
    echo [PC Vision] FastMCP not available. Installing MCP dependencies...
    "%VENV_PY%" -m pip install "fastmcp==4.1.8"
    if errorlevel 1 (
        echo [WARN] FastMCP install failed. Django will continue without MCP.
        echo [WARN] To retry: cd /d "%BACKEND%"
        echo [WARN] Then run: .venv\Scripts\python.exe -m pip install "fastmcp==4.1.8"
    )
)
echo [PC Vision] Checking Django configuration...
"%VENV_PY%" manage.py check
if errorlevel 1 goto :failed_in_backend
rem Migrations are idempotent, avoid the 18 unapplied built-in Django migrations warning.
echo [PC Vision] Applying database migrations...
"%VENV_PY%" manage.py migrate --noinput
if errorlevel 1 goto :failed_in_backend

echo [PC Vision] Django: http://127.0.0.1:8000/
echo [PC Vision] Android emulator to backend: http://10.0.2.2:8000/
echo [PC Vision] Stop server with Ctrl+C.
"%VENV_PY%" manage.py runserver 127.0.0.1:8000
set "EXIT_CODE=%ERRORLEVEL%"
popd
if not "%EXIT_CODE%"=="0" pause
exit /b %EXIT_CODE%

:create_venv
set "PY_COMMAND="
for %%V in (3.12 3.11 3.10 3.13) do (
    if not defined PY_COMMAND (
        py -%%V -c "import sys; assert sys.version_info >= (3,10)" >nul 2>&1
        if not errorlevel 1 set "PY_COMMAND=py -%%V"
    )
)
if not defined PY_COMMAND (
    py -3 -c "import sys; assert sys.version_info >= (3,10)" >nul 2>&1
    if not errorlevel 1 set "PY_COMMAND=py -3"
)
if not defined PY_COMMAND (
    python -c "import sys; assert sys.version_info >= (3,10)" >nul 2>&1
    if not errorlevel 1 set "PY_COMMAND=python"
)
if not defined PY_COMMAND (
    echo [ERROR] Could not find Python 3.10 or newer.
    echo [INFO] Install a supported Python version, then rerun this file.
    exit /b 3
)
%PY_COMMAND% -m venv .venv
if errorlevel 1 (
    echo [ERROR] Failed to create Python virtual environment.
    exit /b 4
)
if not exist "%VENV_PY%" (
    echo [ERROR] Python was not found in newly created .venv.
    exit /b 4
)
exit /b 0

:failed_in_backend
popd
:failed
pause
exit /b 1
