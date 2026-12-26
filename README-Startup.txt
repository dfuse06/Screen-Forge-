Screen Forge 0.2.5 - Windows startup, system tray and LCD session restore
===========================================================

Requires the 0.2.2 Fonts and Borders update and existing working LCD helper.
Save the current theme to a JSON file and exit Screen Forge before installing.
If a tray icon is already present, right-click it and choose Exit Screen Forge.
Extract this patch into the existing Screen-Forge project folder.
This patch does not replace the LCD helper, drivers, sensor worker or Start.cmd.

First launch:
1. Close the official Thermalright TRCC application, including its tray icon.
   Disable its own automatic startup if it is enabled; do not run both LCD
   controllers at the same time.
2. Run Screen Forge the normal elevated way (for live CPU sensor access).
3. Open your saved theme, select your device and enable playback audio if desired.
4. Under Physical display, enable "Connect LCD on startup" and approve the
   one-time confirmation. It will connect immediately if not already connected.
5. Check that the display is correct. Wait a few seconds, then exit Screen Forge.
6. Run Enable-Startup.cmd as administrator and confirm. This explicitly registers
   a Task Scheduler logon task for the current administrator account. Run it
   using your normal Windows account's administrator approval, not a different
   administrator account. It starts Screen Forge in the notification area 15 seconds after sign-in.
   The script installs the optional Windows tray dependency (pystray).
   The task runs with the highest available rights for the hardware sensors.
   The project must remain in a trusted local folder.
7. To test before rebooting, run Start-ScheduledTask -TaskName "Screen Forge"
   in administrator PowerShell while Screen Forge is fully exited.

Click the Screen Forge tray icon to open the editor. Minimize or press X to
return to the tray without stopping LCD or sensor updates. Right-click the
icon and select Exit Screen Forge to completely stop the program. If the tray
icon is unavailable, the editor stays visible or reopens automatically.
Windows may place the icon in the hidden icons (^ arrow) menu.

The current theme (fonts, layers, colors, media paths, rotation, device key,
CPU source and playback audio preference) saves locally every two seconds
when changed, and on normal close. The session file is in
%LOCALAPPDATA%\ScreenForge\session.json. It is not intended for Git.

Automatic LCD connection is opt-in. After startup it will make up to three
attempts, waiting five seconds between failed attempts. Stop cancels further
attempts for this session. Uncheck the startup checkbox to disable future
automatic connections. Screen Forge never terminates the official TRCC app.
If the helper is missing or another app is using the display, the editor
remains available as a preview. A Windows session mutex prevents duplicates.

Run Disable-Startup.cmd as administrator to remove the scheduled task.
It does not remove the app or saved settings. If you move the project,
remove and register the task again from its new folder.

Validation: automated Python tests were run in the development environment.
Windows startup, hardware connection, and sensor readings from the scheduled
task must be verified on the physical target.
