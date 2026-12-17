@echo off
title WAMRA OPX Installer
cd /d "%~dp0"
where py >nul 2>nul
if errorlevel 1 (
 echo Python 3.10 or newer is required. Install from https://www.python.org/downloads/
 echo Tick "Add Python to PATH" during installation.
 pause
 exit /b 1
)
py -3 -m venv .venv
call .venv\Scripts\activate.bat
python -m pip install --upgrade pip
pip install -r requirements.txt
if errorlevel 1 (
 echo Installation failed. Check your internet connection and try again.
 pause
 exit /b 1
)
echo.
echo WAMRA OPX installed. Use START_WAMRA.bat to launch.
pause
