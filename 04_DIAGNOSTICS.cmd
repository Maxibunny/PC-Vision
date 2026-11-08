@echo off
setlocal
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0DIAGNOSE_PC_VISION.ps1"
pause
