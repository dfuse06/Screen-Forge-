@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
    echo Run Setup.cmd first.
    pause
    exit /b 1
)
".venv\Scripts\python.exe" -m pip install -r requirements-native-lcd.txt
if errorlevel 1 (
    echo Native USB installation failed. The legacy helper remains available.
    pause
    exit /b 1
)
echo Native USB dependencies installed. Select Native USB in Screen Forge.
pause
