@echo off
setlocal
cd /d "%~dp0"
title Screen Forge Setup
echo Installing Screen Forge into a local virtual environment...
if not exist ".venv\Scripts\python.exe" (
    py -3.12 -m venv .venv
    if errorlevel 1 py -3.13 -m venv .venv
    if errorlevel 1 py -3 -m venv .venv
    if errorlevel 1 python -m venv .venv
    if errorlevel 1 goto fail
)
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 goto fail
echo.
echo Setup complete. Run Start.cmd to open Screen Forge.
echo A supported native LCD connects automatically. Setup-LCD.cmd is optional legacy recovery only.
pause
exit /b 0
:fail
echo Setup failed. Install Python 3.12 or 3.13 for Windows with Tcl/Tk and try again.
pause
exit /b 1
