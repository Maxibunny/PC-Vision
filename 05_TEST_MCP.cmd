@echo off
setlocal EnableExtensions
cd /d "%~dp0pc_vision_backend" || (echo [PC Vision MCP] Backend not found & pause & exit /b 1)
set "VENV_PY=%CD%\.venv\Scripts\python.exe"
if not exist "%VENV_PY%" (
    echo [PC Vision MCP] Python environment missing. Run 02_START_DJANGO.cmd first.
    pause
    exit /b 1
)
"%VENV_PY%" -c "from fastmcp import Client" >nul 2>&1
if errorlevel 1 (
    echo [PC Vision MCP] FastMCP is not installed in pc_vision_backend\.venv.
    echo [PC Vision MCP] Run 04_START_MCP.cmd to install it and start the MCP server.
    pause
    exit /b 1
)
echo [PC Vision MCP] Running real MCP HTTP smoke tests...
echo [PC Vision MCP] Requires 04_START_MCP.cmd running in another window.
"%VENV_PY%" -m pcvision_mcp.smoke --url http://127.0.0.1:8765/mcp
if errorlevel 1 (echo [PC Vision MCP] FAILED & pause & exit /b 1)
echo [PC Vision MCP] PASS
pause
