SCREEN FORGE — GAUGES TEST PATCH
Local test only. No Git operations and no changes to LCD USB transport.

1. Close Screen Forge completely before extracting.
2. Extract this ZIP directly into your existing Projects\Screen-Forge directory.
3. If the previous Sensors Patch has not been installed, install that patch first
   (including Setup-Sensors.cmd), then apply this Gauges patch again.
4. Run Start.cmd. Choose Open theme and select DFUSE-Gauges.json for the
   Ryzen 9 9900X / RX 9070 XT / 32 GB DDR5 1280x480 layout.
5. Quit official TRCC, connect LCD, and play a game or other workload.
   The Gauges effect is also available separately with editable labels.
   Rings represent utilization; CPU/GPU center values are temperatures.
   Unknown readings are shown as dashes. Preview and exported PNG remain
   upright at all four physical rotation settings.

The preset uses 180-degree rotation to match the previously tested mounting.
Change Rotate if needed. CPU/RAM polling and the native sensor worker refresh
approximately once per second. The preview reports sensor source and status.
If the CPU temperature still shows a dash, run this in a separate PowerShell:
    .\.venv\Scripts\python.exe -m screen_forge.sensor_worker --once
or inspect sensor-worker.log while Screen Forge runs. This patch cannot
guarantee unavailable temperature sensors become accessible. Real Windows
hardware and actual LCD refresh remain to be verified on your PC.
