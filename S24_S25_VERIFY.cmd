@echo off
setlocal EnableExtensions
set "PYTHONIOENCODING=utf-8"
pushd "%~dp0pc_vision_backend" || exit /b 2
if not exist ".venv\Scripts\python.exe" goto :failed
set "PY=.venv\Scripts\python.exe"
"%PY%" -c "import django, fastmcp" || goto :failed
"%PY%" manage.py check || goto :failed
"%PY%" manage.py makemigrations vision --check --dry-run || goto :failed
"%PY%" -m unittest tests.test_s25_mcp_pipeline tests.test_s25_fastmcp_wire tests.test_s12_mcp_service tests.test_mcp_integrity_audit tests.test_s25_storage_regression tests.test_s13_server_registration tests.test_s22_s23_logic tests.test_s16_mcp_sdk_compat -v || goto :failed
"%PY%" manage.py test tests.test_s20_projects tests.test_s23_pipeline tests.test_s24_s25_django --verbosity 2 || goto :failed
"%PY%" manage.py migrate --noinput || goto :failed
popd
pushd "%~dp0pc-vision-android" || exit /b 2
call gradlew.bat :app:testDebugUnitTest :app:assembleDebug --no-daemon || goto :failed
popd
echo [PASS] Backend tests, migration and Android build completed.
exit /b 0
:failed
popd
echo [FAIL] See the first error above.
exit /b 1
