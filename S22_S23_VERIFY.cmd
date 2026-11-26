@echo off
setlocal EnableExtensions
set "PYTHONIOENCODING=utf-8"
pushd "%~dp0pc_vision_backend" || exit /b 2
if not exist ".venv\Scripts\python.exe" (
  echo [ERROR] Backend venv missing. Run 02_START_DJANGO.cmd first.
  popd
  exit /b 1
)
set "PY=.venv\Scripts\python.exe"
"%PY%" manage.py check || goto :failed
"%PY%" manage.py makemigrations vision --check --dry-run || goto :failed
"%PY%" -m unittest tests.test_s22_s23_logic -v || goto :failed
"%PY%" manage.py test tests.test_s20_projects tests.test_s23_pipeline --verbosity 2 || goto :failed
popd
 echo [PASS] Local checks and test database passed. Run PCVISION_START_ALL.cmd for live services.
exit /b 0
:failed
popd
 echo [FAIL] See the first error above.
exit /b 1
