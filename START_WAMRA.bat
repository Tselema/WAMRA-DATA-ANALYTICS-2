@echo off
title WAMRA OPX
cd /d "%~dp0"
if not exist ".venv\Scripts\activate.bat" (
 echo Run INSTALL_WINDOWS.bat first.
 pause
 exit /b 1
)
call .venv\Scripts\activate.bat
python -m streamlit run app.py
pause
