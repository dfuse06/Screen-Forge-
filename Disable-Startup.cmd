@echo off
setlocal
powershell.exe -NoProfile -Command "$ErrorActionPreference='Stop'; if (Get-ScheduledTask -TaskName 'Screen Forge' -ErrorAction SilentlyContinue) { Unregister-ScheduledTask -TaskName 'Screen Forge' -Confirm:$false }; Write-Host 'Screen Forge Windows startup removed.'"
if errorlevel 1 echo Run this file as administrator and try again.
pause
