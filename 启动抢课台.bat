@echo off
cd /d "%~dp0"
where python >nul 2>&1
if errorlevel 1 (
  echo Python 3.10+ was not found in PATH. Install Python and try again.
  pause
  exit /b 1
)
start "" "%~dp0qt\build\AutoClassQt.exe"
