@echo off
setlocal
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\stop_local_services.ps1" %*
if errorlevel 1 (
  echo.
  echo Some ports are still in use. Close the remaining windows and retry.
  pause
  exit /b 1
)
echo.
echo Local services stopped.
pause
