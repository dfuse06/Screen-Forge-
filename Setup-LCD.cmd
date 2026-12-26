@echo off
setlocal
cd /d "%~dp0"
title Screen Forge LCD Helper Setup
echo This installs the separate open-source TRCC USB helper into .trcc-venv.
echo No device drivers or firmware will be changed.
if not exist ".venv\Scripts\python.exe" (
    echo Run Setup.cmd first.
    pause
    exit /b 1
)
if not exist ".trcc-venv\Scripts\python.exe" (
    ".venv\Scripts\python.exe" -m venv .trcc-venv
    if errorlevel 1 goto fail
)
".trcc-venv\Scripts\python.exe" -m pip install "trcc-linux>=9.12.0"
if errorlevel 1 goto fail
echo.
echo Installed. Close official TRCC before using Connect LCD in Screen Forge.
pause
exit /b 0
:fail
echo Helper installation failed. See the error above.
pause
exit /b 1
