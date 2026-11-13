@echo off
setlocal
cd /d "%~dp0pc_vision_backend" || (echo [PC Vision] Backend folder not found & exit /b 1)
if not exist ".venv\Scripts\python.exe" (
  echo [PC Vision] Missing venv. Run 02_START_DJANGO.cmd first.
  pause
  exit /b 1
)
echo [PC Vision] Checking database migrations...
".venv\Scripts\python.exe" manage.py migrate --noinput || (pause & exit /b 1)
echo [PC Vision] Server queue worker. Keep this window open.
echo [PC Vision] Use Ctrl+C to stop. Restart resumes pending jobs.
".venv\Scripts\python.exe" manage.py run_batch_worker
pause
