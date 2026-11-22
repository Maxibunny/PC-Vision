@echo off
setlocal EnableExtensions
chcp 65001 >nul
set "ROOT=%~dp0"

if /I "%~1"=="status" goto :status
if /I "%~1"=="audit" goto :audit
if /I "%~1"=="help" goto :help
if not "%~1"=="" goto :help

echo ================================================================
echo  PC VISION - ONE COMMAND LOCAL STARTUP ^(Windows developer mode^)
echo ================================================================
echo  Root: %ROOT%
echo  Django: 127.0.0.1:8000

echo  MCP:    127.0.0.1:8765/mcp
echo  Ollama: 127.0.0.1:11434

echo  ONNX models are loaded by Django; no separate ONNX server.
echo.

for %%F in (02_START_DJANGO.cmd 04_START_MCP.cmd 10_START_OLLAMA.cmd 03_START_BATCH_WORKER.cmd) do (
  if not exist "%ROOT%%%F" (
    echo [ERROR] Missing script: %%F
    exit /b 2
  )
)
if not exist "%ROOT%pc_vision_backend\.venv\Scripts\python.exe" (
  echo [ERROR] Python virtual environment is missing.
  echo Run 02_START_DJANGO.cmd manually once to set up dependencies.
  exit /b 2
)

call :port_open 8000
if errorlevel 1 (
  echo [START] Django in a separate CMD window...
  start "PC Vision Django" /D "%ROOT%" cmd.exe /k "title PC Vision - Django ^& call 02_START_DJANGO.cmd"
) else (
  echo [SKIP] TCP 8000 is already occupied. Checking Django health below.
)

call :wait_django
if errorlevel 1 (
  echo [WARN] Django health did not become ready within 25 seconds.
  echo [WARN] Review Django CMD; batch worker will not be started now.
  set "DJANGO_READY=0"
) else (
  echo [READY] Django /api/health/ returned PC Vision status=ok.
  set "DJANGO_READY=1"
)

call :port_open 11434
if errorlevel 1 (
  echo [START] Ollama setup / service in a separate CMD window...
  start "PC Vision Ollama" /D "%ROOT%" cmd.exe /k "title PC Vision - Ollama ^& call 10_START_OLLAMA.cmd"
) else (
  echo [SKIP] TCP 11434 already occupied. Checking model below.
)

call :port_open 8765
if errorlevel 1 (
  echo [START] FastMCP in a separate CMD window...
  start "PC Vision MCP" /D "%ROOT%" cmd.exe /k "title PC Vision - MCP ^& call 04_START_MCP.cmd"
) else (
  echo [SKIP] TCP 8765 already occupied. Verify with 05_TEST_MCP.cmd.
)

if "%DJANGO_READY%"=="1" (
  call :worker_running
  if errorlevel 1 (
    echo [START] Batch queue worker in a separate CMD window...
    echo [INFO] The worker also holds an OS-level single-process lock.
    start "PC Vision Batch" /D "%ROOT%" cmd.exe /k "title PC Vision - Batch ^& call 03_START_BATCH_WORKER.cmd"
  ) else (
    echo [SKIP] A Python batch worker is already running.
  )
) else (
  echo [SKIP] Batch worker: waiting for Django readiness / migrations.
)

echo.
echo [INFO] Services may require extra time before they are ready.
echo [INFO] The VLM weights load on demand, not at service start.
echo [INFO] Close each OWNED service with Ctrl+C in its CMD window.
echo [INFO] This launcher does not stop services or kill processes.
echo.
call :status
exit /b 0

:status
echo ---------------------------------------------------------------
echo PC VISION SERVICE STATUS ^(quick checks^)
powershell.exe -NoProfile -NonInteractive -Command "try { $x=Invoke-RestMethod -Uri 'http://127.0.0.1:8000/api/health/' -TimeoutSec 2; if($x.status -eq 'ok'){exit 0} } catch {}; exit 1" >nul 2>&1
if errorlevel 1 (echo Django:  NOT READY / DIFFERENT SERVICE) else (echo Django:  READY ^(/api/health/^))
call :port_open 8765
if errorlevel 1 (echo FastMCP: NOT LISTENING) else (echo FastMCP: PORT OPEN ^(run 05_TEST_MCP.cmd for tools/list^))
powershell.exe -NoProfile -NonInteractive -Command "try { $x=Invoke-RestMethod -Uri 'http://127.0.0.1:11434/api/tags' -TimeoutSec 3; if(@($x.models | Where-Object { $_.name -eq 'qwen3-vl:2b-instruct' -or $_.model -eq 'qwen3-vl:2b-instruct' }).Count -gt 0){exit 0} } catch {}; exit 1" >nul 2>&1
if errorlevel 1 (echo Ollama:  MODEL NOT CONFIRMED / SERVICE UNAVAILABLE) else (echo Ollama:  qwen3-vl:2b-instruct INSTALLED)
call :worker_running
if errorlevel 1 (echo Batch:   NOT DETECTED ^(or CIM access unavailable^)) else (echo Batch:   RUNNING)
echo ---------------------------------------------------------------
exit /b 0

:audit
if not exist "%ROOT%13_FINAL_AUDIT.cmd" (
  echo [ERROR] 13_FINAL_AUDIT.cmd not found.
  exit /b 2
)
call "%ROOT%13_FINAL_AUDIT.cmd"
exit /b %ERRORLEVEL%

:help
echo Usage:
echo   PCVISION_START_ALL.cmd         - starts missing local services

echo   PCVISION_START_ALL.cmd status  - quick service status

echo   PCVISION_START_ALL.cmd audit   - full existing audit
exit /b 2

:port_open
powershell.exe -NoProfile -NonInteractive -Command "try { $c=[Net.Sockets.TcpClient]::new('127.0.0.1',%~1); $c.Close(); exit 0 } catch { exit 1 }" >nul 2>&1
exit /b %ERRORLEVEL%

:wait_django
set /a WAIT_COUNT=0
:django_wait_loop
powershell.exe -NoProfile -NonInteractive -Command "try { $x=Invoke-RestMethod -Uri 'http://127.0.0.1:8000/api/health/' -TimeoutSec 2; if($x.status -eq 'ok'){exit 0} } catch {}; exit 1" >nul 2>&1
if not errorlevel 1 exit /b 0
set /a WAIT_COUNT+=1
if %WAIT_COUNT% GEQ 25 exit /b 1
timeout /t 1 /nobreak >nul
goto :django_wait_loop

:worker_running
powershell.exe -NoProfile -NonInteractive -Command "$p=Get-CimInstance Win32_Process | Where-Object { ($_.Name -match '^python(w)?\.exe$') -and ($_.CommandLine -match 'manage\.py\s+run_batch_worker') }; if(@($p).Count -gt 0){exit 0}; exit 1" >nul 2>&1
exit /b %ERRORLEVEL%
