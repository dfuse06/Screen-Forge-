@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\pythonw.exe" (
    echo Run Setup.cmd first.
    pause
    exit /b 1
)
echo This registers Screen Forge in the system tray at Windows sign-in.
echo It will run with administrator rights for hardware sensors, if your account is an administrator.
echo Keep the project in a trusted folder. Enable LCD startup inside Screen Forge.
choice /C YN /M "Enable Windows startup"
if errorlevel 2 exit /b 0
".venv\Scripts\python.exe" -m pip install -r requirements-tray.txt
if errorlevel 1 (
    echo Tray dependency could not be installed. Startup was not changed.
    pause
    exit /b 1
)
powershell.exe -NoProfile -Command "$ErrorActionPreference='Stop'; $id=[Security.Principal.WindowsIdentity]::GetCurrent(); if (-not ([Security.Principal.WindowsPrincipal]::new($id)).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) { throw 'Right-click Enable-Startup.cmd and choose Run as administrator.' }; $root=(Get-Location).Path; $exe=Join-Path $root '.venv\Scripts\pythonw.exe'; $action=New-ScheduledTaskAction -Execute $exe -Argument 'main.py --tray' -WorkingDirectory $root; $trigger=New-ScheduledTaskTrigger -AtLogOn -User $id.Name; $trigger.Delay='PT15S'; $principal=New-ScheduledTaskPrincipal -UserId $id.Name -LogonType Interactive -RunLevel Highest; $settings=New-ScheduledTaskSettingsSet -MultipleInstances IgnoreNew -ExecutionTimeLimit ([TimeSpan]::Zero) -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries; Register-ScheduledTask -TaskName 'Screen Forge' -Action $action -Trigger $trigger -Principal $principal -Settings $settings -Description 'Screen Forge LCD Studio at user sign-in' -Force | Out-Null; Get-ScheduledTask -TaskName 'Screen Forge' | Format-Table TaskName,State"
if errorlevel 1 (
    echo Startup registration failed.
    pause
    exit /b 1
)
echo Startup enabled. Screen Forge will launch in the system tray 15 seconds after sign-in.
pause
