@echo off
title Decoding Visual Style
cd /d "%~dp0"
python -c "import sys; sys.exit(sys.version_info < (3, 10))"
if errorlevel 1 (
  echo Python 3.10 or newer is required: https://www.python.org/downloads/
  pause
  exit /b 1
)
python src\setup_check.py
if errorlevel 1 (
  pause
  exit /b 1
)
start "" /b cmd /c "timeout /t 3 /nobreak >nul & start http://127.0.0.1:8000"
python src\app.py
pause
