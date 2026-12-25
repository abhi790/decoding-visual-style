@echo off
setlocal
cd /d "%~dp0.."
set "VENV=%TEMP%\dvs_test_venv"
if exist "%VENV%" rmdir /s /q "%VENV%"
echo Creating a temporary Python environment...
python -m venv "%VENV%"
if errorlevel 1 exit /b 1

echo.
echo === 1. Fresh PC simulation, nothing gets installed ===
set "OLDPATH=%PATH%"
set "PATH=%SystemRoot%\System32;%LOCALAPPDATA%\Microsoft\WindowsApps"
"%VENV%\Scripts\python.exe" src\setup_check.py --dry-run
set "PATH=%OLDPATH%"

echo.
echo === 2. Automated tests ===
"%VENV%\Scripts\python.exe" -m pip install -q -r requirements.txt httpx
if errorlevel 1 exit /b 1
"%VENV%\Scripts\python.exe" -m unittest discover -s tests -v
set "RESULT=%errorlevel%"

rmdir /s /q "%VENV%"
exit /b %RESULT%
