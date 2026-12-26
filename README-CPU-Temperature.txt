Screen Forge — CPU temperature source patch

Close Screen Forge and official TRCC before applying. Extract into existing
Screen-Forge project, replacing the four Python files. Requires the existing
Gauges patch and successfully installed local sensor library. No new download
of dependencies, no driver install, no Git operations.

Start Screen Forge. Under Theme settings, use CPU temperature source.
Auto chooses a valid CPU Tctl/Tdie reading first, then CPU package/die average,
or the LCD helper's CPU temperature. Individually named core/CCD or motherboard
CPU readings are selectable manually only, not silently used as package temp.
The status text shows the selected source's value or unavailable.
A motherboard CPU sensor measures a different location from Tctl/Tdie.
Zero, missing and invalid temperatures are not displayed as valid measurements.
The selected source is saved when you save a theme.

If the native CPU sensor remains unavailable, close Screen Forge and TRCC,
open Administrator PowerShell, then run:
    .\.venv\Scripts\python.exe -m screen_forge.sensor_worker --temps
This prints three candidate snapshots and stops. No GUI required. If elevation
is needed for live monitoring, launch Screen Forge as Administrator for an
explicit test. Don't change any Windows security settings.
The source selection and rendering have automated tests; actual sensor access
and motherboard compatibility are not confirmed on the target PC.
