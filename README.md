# Screen Forge 0.1.0 — Windows-first LCD studio

Standalone local development build. No Color Forge installation is required.
No Git or GitHub setup is included.

## Windows: first run

1. Extract this ZIP into a new folder, e.g. `C:\Users\dfuse43\Projects\Screen-Forge`.
2. Run **Setup.cmd** (Python 3.12/3.13 recommended, with tkinter).
3. Run **Start.cmd**. Pick Wave, Spectrum or Pulse and click **Enable playback audio** while Spotify or another app plays.
4. Try the dashboard, clock, color controls, media picker, theme save/open and PNG export. The display preview is independent of hardware.

## Physical Thermalright LCD test

Target device: Winbond USBDISPLAY USB **0416:5302** (HID Type 2). Its real panel
resolution is obtained by a device handshake; 320×240 is only the initial preview size.

1. Run **Setup-LCD.cmd** once. This installs a separate upstream TRCC helper
   (GPL-3.0-or-later, 9.12+), not the official Windows TRCC application.
2. Quit official Thermalright TRCC, including its system tray icon.
3. Open Screen Forge. Keep the device key 0416:5302 unless you have multiple identical panels.
4. Start at 5 FPS, then click **Connect LCD**. The app launches the helper on
   loopback port 8474 and performs the handshake. It does not replace any USB driver.
5. Try audio visuals. Click **Stop** to restore the helper's last saved
   theme and release the LCD. Official TRCC can then be reopened.

If a connection fails, send the status message and `lcd-helper.log`. Do not
install a replacement USB driver without first confirming which interface is needed.
The helper is deliberately separate from Screen Forge; Screen Forge supplies its
own renderer, themes and UI, calling the documented upstream API for hardware
transport. This is not yet a fully standalone USB driver. Live panel throughput
and orientation are unverified on actual Windows hardware. Theme restoration
uses the helper's saved state, not necessarily the theme from official TRCC.
No firmware or boot animation flashing is performed.

## Features / limitations

- Wave, spectrum, circular pulse from actual desktop playback (WASAPI on Windows,
  PulseAudio/PipeWire monitor on Linux). No microphone, audio recordings or cloud access.
- CPU utilization and memory from psutil. On Windows, optional running
  LibreHardwareMonitor WMI provider supplies compatible temperature and GPU sensors;
  unavailable data show an em dash, never fake metrics.
- Images, animated GIFs and silent videos. Video uses imageio/FFmpeg; local playback
  only, no audio is emitted.
- Live original theme controls: text, colors, brightness (software dimming),
  sensitivity, font size, rotation, overlays, fit, frame rate (5/10/15 FPS).
- JSON theme files reference local media paths. PNG export captures the current frame.
- This is an experimental development build, not a packaged EXE.
- Native Windows GUI and physical USB are not yet verified. The source is compatible
  with Python on CachyOS, but Linux setup and LCD access are later testing tasks.

## Sources of protocol compatibility

[TRCC Linux](https://github.com/Lexonight1/thermalright-trcc-linux) is a separately
installed upstream dependency, not bundled source. Its documented REST API and
device registry are used for the USB interface. Recent helper versions fix
persistent upload accumulation (issue #306); the app rejects helper versions
below 9.12 before attempting frame output.

## Tests

From the project directory:

    .venv\Scripts\python.exe -m unittest discover -s tests -v
