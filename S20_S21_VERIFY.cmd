@echo off
setlocal EnableExtensions
set "ROOT=%~dp0"
set "BACK=%ROOT%pc_vision_backend"
set "ANDROID=%ROOT%pc-vision-android"
set "PY=%BACK%\.venv\Scripts\python.exe"
if not exist "%PY%" set "PY=python"
if not exist "%BACK%\manage.py" (
  echo [ERROR] No pc_vision_backend\manage.py
  exit /b 2
)
pushd "%BACK%"
echo [S20] Checking Django settings...
"%PY%" manage.py check
if errorlevel 1 goto :failed
echo [S20] Checking that migrations match models...
"%PY%" manage.py makemigrations vision --check --dry-run
if errorlevel 1 goto :failed
echo [S20] Applying migrations...
"%PY%" manage.py migrate --noinput
if errorlevel 1 goto :failed
echo [S20] Running image-project API tests...
"%PY%" manage.py test tests.test_s20_projects --verbosity 2
if errorlevel 1 goto :failed
popd
if not exist "%ANDROID%\gradlew.bat" (
  echo [ERROR] Android Gradle wrapper not found
  exit /b 2
)
pushd "%ANDROID%"
echo [S21] Running Android unit tests and building APK...
call gradlew.bat :app:testDebugUnitTest :app:assembleDebug --no-daemon
if errorlevel 1 goto :android_failed
popd
echo.
echo [SUCCESS] S20 Django and S21 Android checks passed.
exit /b 0
:android_failed
popd
echo [ERROR] Android build/test failed. Inspect the Gradle output above.
exit /b 1
:failed
popd
echo [ERROR] Django check/migration/tests failed. Inspect output above.
exit /b 1
