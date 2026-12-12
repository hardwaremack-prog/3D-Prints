@echo off
title A1 mini Print Helper
cd /d "%~dp0"
where python >nul 2>nul
if errorlevel 1 (
  echo Python is not installed. Installing it with winget...
  winget install -e --id Python.Python.3.12 --accept-source-agreements --accept-package-agreements
  echo.
  echo Python installed. Close this window and double-click start-print-helper.bat again.
  pause
  exit /b
)
python -m pip install --quiet --disable-pip-version-check paho-mqtt
python print_helper.py
pause
