Screen Forge local integrated sensor patch

Stop Screen Forge before extracting the contents of this ZIP into the existing
C:\Users\dfuse43\Projects\Screen-Forge folder. Overwrite screen_forge/monitor.py.
Your app.py (including your rotation fix), themes, virtual environments, and
LCD helper are not replaced. Run Setup-Sensors.cmd then Start.cmd.

Screen Forge starts a private, headless Python worker that loads the upstream
LibreHardwareMonitorLib DLL. It never launches LibreHardwareMonitor.exe.
The pinned upstream v0.9.6 .NET Framework distribution is downloaded during
setup from the official repository, with release digest checked when provided.
The project keeps the original library/license files. LibreHardwareMonitor
is MPL-2.0; no upstream code is bundled in this patch.

CPU package temperatures require hardware/driver access. Some machines need
administrator rights and the upstream supported signed driver (PawnIO).
This patch does not install drivers or change Windows security settings.
If readings are missing, test the built-in worker in an administrator terminal:

  .\.venv\Scripts\python.exe -m screen_forge.sensor_worker --once

Send the output and sensor-worker.log. Do not disable Windows protections.
Windows hardware readings are unverified; unit tests cover sensor mapping only.
