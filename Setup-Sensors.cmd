@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
    echo Screen Forge is not installed here. Extract this patch into its project folder.
    pause
    exit /b 1
)
".venv\Scripts\python.exe" -m pip install "pythonnet>=3.0,<4"
if errorlevel 1 goto failed
".venv\Scripts\python.exe" setup_sensors.py
if errorlevel 1 goto failed
echo.
echo Integrated sensor backend installed. Restart Screen Forge.
echo If CPU temperatures remain unavailable, run a sensor test as Administrator.
pause
exit /b 0
:failed
echo Sensor setup failed. Please send the error.
pause
exit /b 1
