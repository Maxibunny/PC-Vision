@echo off
setlocal EnableExtensions
cd /d "%~dp0pc_vision_backend" || (echo [PC Vision MCP] Backend not found & pause & exit /b 1)
set "VENV_PY=%CD%\.venv\Scripts\python.exe"
if not exist "%VENV_PY%" (
    echo [PC Vision MCP] Python environment missing. Run 02_START_DJANGO.cmd first.
    pause
    exit /b 1
)
rem Verify the exact Python interpreter used by this MCP server.
"%VENV_PY%" -c "from fastmcp import FastMCP, Client" >nul 2>&1
if errorlevel 1 (
    echo [PC Vision MCP] FastMCP is missing. Installing from requirements.txt...
    "%VENV_PY%" -m pip install -r requirements.txt
    if errorlevel 1 (
        echo [PC Vision MCP] Dependency installation failed.
        echo [PC Vision MCP] If you use a custom pip mirror, retry with:
        echo [PC Vision MCP] .venv\Scripts\python.exe -m pip install --index-url https://pypi.org/simple "fastmcp==4.1.8"
        pause
        exit /b 1
    )
)
"%VENV_PY%" -c "from fastmcp import FastMCP, Client; print('[PC Vision MCP] FastMCP imports OK')"
if errorlevel 1 (
    echo [PC Vision MCP] Package installation succeeded, but imports failed.
    pause
    exit /b 1
)
echo [PC Vision MCP] Starting local Streamable HTTP on 127.0.0.1:8765/mcp
echo [PC Vision MCP] Unauthenticated local POC. DO NOT forward port to Internet.
"%VENV_PY%" -m pcvision_mcp.server --port 8765
set "EXIT_CODE=%ERRORLEVEL%"
if not "%EXIT_CODE%"=="0" echo [PC Vision MCP] Server stopped with exit code %EXIT_CODE%.
pause
exit /b %EXIT_CODE%
