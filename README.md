# Screen Forge

**Windows-first LCD studio · v0.2.5**

Design your own PC hardware display, visualize desktop audio, monitor your system in real time, and automatically restore your favorite theme on Windows sign-in.

Screen Forge is a standalone, locally running application. It does not require Color Forge, the official Thermalright TRCC application, a cloud account, or an internet connection during normal use.

## Screenshots

Screen Forge in action:

![Screen Forge screenshot 1](Screenshot%202026-12-26%20123022.png)

![Screen Forge screenshot 2](Screenshot%202026-12-26%20123054.png)

![Screen Forge screenshot 3](Screenshot%202026-12-26%20123134.png)

## Features

### LCD Studio and custom themes

- Live, editable LCD preview with support for the connected panel's native resolution.
- Built-in themes in a categorized visual gallery, plus personal saved themes.
- Layer-based editor with drag-to-position, stacking order, visibility, opacity, sizes and positions.
- Custom images, animated GIFs and silent video backgrounds, including replaceable factory wallpapers.
- Searchable installed font picker, local TTF/OTF files, and per-layer font overrides.
- Editable colors, display text, brightness, playback sensitivity, text scale, rotation, fit and 5/10/15 FPS options.
- JSON theme save/open and PNG export.
- Dark Windows title bar and unobtrusive editing outlines that are never transmitted to the physical LCD.

### Live hardware monitoring

- CPU and GPU temperatures, CPU/GPU utilization, and RAM usage.
- Circular performance gauges, compact metric overlays and hardware dashboards.
- Automatic CPU temperature selection, prioritizing package/die sensors such as AMD Tctl/Tdie; optional manual sensor selection.
- Native Windows LibreHardwareMonitor sensor worker, with available LCD-helper readings as a fallback.
- Rolling CPU/GPU temperature history, sampled once per second (up to 60 samples).
- Missing or invalid measurements are displayed as unavailable, not fabricated. Gallery thumbnails are explicitly labeled as sample readings.

### Audio-reactive visuals

- Wave, mirrored spectrum, pulse, RGB strips and audio-reactive custom layers.
- Windows WASAPI playback-loopback capture through PyAudioWPatch.
- Local audio processing; no microphone capture, audio recordings or cloud upload.
- Linux playback-monitor support via PulseAudio/PipeWire compatibility remains a development/testing track.

### Windows startup and tray

- Opt-in startup at Windows sign-in, running in the notification area.
- Automatically connects to a supported native LCD, with bounded retries.
- Restores the last theme, media paths, fonts, colors, rotation, audio preference and CPU sensor selection.
- Minimize or close the editor to the tray without stopping the LCD.
- Click the tray icon to reopen the editor; right-click and select **Exit Screen Forge** to stop it.
- Single-instance protection and an editor fallback if the tray icon is unavailable.

## Factory themes

The Theme Gallery organizes factory presets into Gaming, Hardware, Music & Audio,
Automotive, Sci-Fi, Nature and Utilities. Choose **All themes** to browse everything,
or use **My Themes** for your own saved layouts.

| Theme | Description |
| --- | --- |
| Performance Rings | Circular CPU, GPU and memory gauges with live readings. |
| Neon Spectrum | Mirrored purple-to-cyan playback waveform and rounded amplitude bars. |
| Cyberpunk | Live CPU/GPU temperature history with cyan and violet line graphs. |
| Cyberpunk Supercar | Bundled neon supercar artwork with live CPU, GPU and RAM overlays. |
| Color Forge Cards | Animated fan, AIO and GPU cards with local RGB-style accents. |
| Custom Wallpaper | Your own image, GIF or video with hardware overlays. |
| Minimal Clock | Large digital clock, date and hardware readouts. |
| Ice Dashboard | Cool cyan hardware telemetry cards. |
| Crimson Pulse | Red and amber audio-reactive waveform with live readings. |

### Cyberpunk Supercar

![Cyberpunk Supercar wallpaper](screen_forge/assets/cyberpunk-supercar.png)

The original ultrawide car artwork is bundled locally. Choose **Theme gallery → Cyberpunk Supercar**, then customize the overlays or replace the wallpaper with your own media.

> Color Forge Cards currently render local animations. Live RGB device synchronization and shared mobile presets are planned, not implemented by Screen Forge v0.2.5.

## Windows installation

### Requirements

- Windows 11 (primary development and hardware test platform).
- Python **3.12 or 3.13** recommended, including Tcl/Tk.
- A supported Thermalright panel for physical output (optional; the editor works without one).
- Administrator privileges for compatible low-level hardware sensors and optional elevated startup registration.

Clone the repository:

```powershell
git clone https://github.com/dfuse06/Screen-Forge-.git Screen-Forge
cd Screen-Forge
.\Setup.cmd
```

Launch the application:

```powershell
.\Start.cmd
```

To use the audio visualizer, play music or other desktop audio and click **Enable playback audio**.

### Hardware sensors

Run **Setup-Sensors.cmd** to install the optional native sensor components. Follow its instructions, then launch Screen Forge from an administrator PowerShell window so that the hardware monitor can access supported sensors.

Under **Theme settings → CPU temperature source**, use **Auto (Tctl/Tdie preferred)** or choose a valid alternative sensor. If readings remain unavailable, check `sensor-worker.log`.

### Physical LCD

A single supported Thermalright / Winbond USBDISPLAY `0416:5302` (Type 2, 1280x480) connects automatically via native USB. Install dependencies with Setup.cmd, or Setup-Native-LCD.cmd for an existing installation. Close other LCD controllers first. Adjust rotation and frame rate normally. No driver changes or firmware flashing are performed.

To use the optional legacy helper for recovery, fully exit Screen Forge and run `Start.cmd --legacy-lcd` (Setup-LCD.cmd is required for this mode). To edit without USB, run `Start.cmd --preview-only`. Neither override affects normal startup.

### Start with Windows and connect automatically

1. Open Screen Forge and choose your theme. Native USB connects automatically.
2. Save your theme and exit Screen Forge from the tray.
3. Run the following from Administrator PowerShell using your normal Windows account:

```powershell
.\Enable-Startup.cmd
```

This installs the optional tray dependency and registers a per-user Task Scheduler logon task with the highest available privileges. Screen Forge launches with `--tray` approximately 15 seconds after sign-in.

Test without rebooting, while Screen Forge is fully exited:

```powershell
Start-ScheduledTask -TaskName "Screen Forge"
```

To remove automatic Windows startup:

```powershell
.\Disable-Startup.cmd
```

The last session is kept at `%LOCALAPPDATA%\ScreenForge\session.json`. Personal themes and media remain local; theme JSON references media and font paths. Keep the project and its dependencies in a trusted folder, and re-register the task if the project is moved.

## Compatibility and development status

- Native Windows GUI, custom fonts, live CPU/GPU readings and physical LCD output have been demonstrated on the development PC with Ryzen 9 9900X, Radeon RX 9070 XT and a 1280×480 Thermalright display.
- The Windows tray dependency and startup task have been installed on the development PC; full post-reboot validation remains in progress.
- Additional LCD models, Linux hardware access and broader compatibility require more testing.
- Screen Forge is an experimental Python development build, not a packaged installer or a replacement USB driver.

## Troubleshooting

| Issue | Check |
| --- | --- |
| LCD connection fails | Close other LCD software, confirm the device key, verify the helper install and inspect `lcd-helper.log`. |
| CPU temperature unavailable | Launch elevated, run sensor setup if needed and check the automatic/manual CPU source. |
| Audio visualizer is flat | Enable playback audio and verify the active Windows playback device. |
| Editor seems missing | Check the notification-area hidden icons menu. Click the Screen Forge icon to restore the editor. |
| Startup task fails to register | Run `Enable-Startup.cmd` as administrator. |
| Theme image or font is missing | Restore the original local file path or select a replacement. |

## Testing

From the repository root:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

Tests cover rendering, media, gauge and sensor mapping, CPU source selection, layer composition, factory themes, fonts, temperature history, session restoration, bounded connection retries and tray-control logic. Physical device behavior and Windows notification-area integration also require testing on real hardware.

## Roadmap

- Color Forge integration: shared lighting/LCD profiles and actual RGB synchronization.
- One-touch profile switching from Color Forge Mobile and remote controllers.
- Expanded LCD hardware support, including investigation of Lian Li LCD fans.
- Additional factory themes, device discovery and broader Linux support.

## Upstream dependencies and credits

Screen Forge provides its own renderer, theme editor and interface. Optional legacy recovery transport is handled by [TRCC Linux](https://github.com/Lexonight1/thermalright-trcc-linux), a separately installed upstream project licensed GPL-3.0-or-later. Legacy recovery requires helper version 9.12 or later for its frame-upload API.

[LibreHardwareMonitor](https://github.com/LibreHardwareMonitor/LibreHardwareMonitor) supplies optional native hardware monitoring. Other dependencies include Pillow, NumPy, psutil, imageio/FFmpeg, PyAudioWPatch and pystray.

Screen Forge is not affiliated with Thermalright, AMD, ASUS or Lian Li.

## Additional documentation

- [CPU temperature sources](README-CPU-Temperature.txt)
- [Sensor setup](README-Sensors.txt)
- [LCD gauges](README-Gauges.txt)
- [Custom theme editor](README-Theme-Editor.txt)
- [Factory themes](README-Factory-Themes.txt)
- [Fonts and borders](README-Fonts-And-Borders.txt)
- [Cyberpunk themes](README-Cyberpunk-Themes.txt)
- [Windows startup and tray](README-Startup.txt)

## Bundled artwork and screen sizes

The Theme Gallery includes five editable artwork themes: Neon R34, Silver Skyline,
Aurora Lake, Neon Rain Coupe and Crimson Engine Core. Their original WebP files
ship in `screen_forge/assets/wallpapers` and work offline.

Choose a theme in the gallery, then use **Size preview** to try a preset or enter
a custom width and height. The preview is scaled and leaves the connected LCD
unchanged. On narrow panels the bundled themes stack the CPU, GPU and memory
cards. Rotation remains controlled by the editor's Rotate setting.

Select a Media layer in the layer editor to choose Auto, Cover, Contain or
Stretch. Auto crops modest aspect differences and otherwise preserves the full
artwork over a dark blurred fill. Cover uses the X/Y focal point percentages
to keep the subject in view. Stretch deliberately changes the image proportions.
Actual LCD output uses the resolution reported by a supported device and its
installed helper. The preview can also be used for screens not connected yet.

## Native USB LCD backend

Screen Forge can now attempt a direct USB connection without starting TRCC or its
HTTP helper. The first supported target is a single `0416:5302` Type-2 panel
which identifies itself as PM 128, SUB 1 or 2 (1280x480 JPEG).

1. Fully exit Screen Forge and any other LCD controllers.
2. Run `Setup-Native-LCD.cmd` to install the two USB transport dependencies into
   Screen Forge's own virtual environment (PyUSB and bundled libusb).
3. Launch `Start.cmd`. Native USB connects automatically. Allow up to several seconds for identity detection.
4. Confirm the physical image, rotation, and frame delivery rate. The status
   displays USB transfer throughput, not a hardware display-refresh measurement.
5. Exit Screen Forge via the tray to release USB. Use `Start.cmd --legacy-lcd` only for recovery.

Native USB is the default for all normal launches, including older saved sessions.
There are no manual connection controls in the main editor. No silent fallback is attempted.
Use `Start.cmd --preview-only` for editing without USB.
It refuses ambiguous devices, unknown identities, and unsolicited streaming-only
firmware replies. No USB configuration changes, driver replacement, firmware
flashing or USB resets are performed. The existing panel is revision 4.07, which
has firmware variants; even the normal identity handshake can reboot some of
those variants. On failure use the legacy backend rather than repeatedly trying.
The native mode releases USB on stop; the panel may retain the last frame.
Physical backlight/power commands, device-specific restoration, multi-panel
routing, and sleep/wake are not implemented. The existing brightness and
rotation settings still operate on rendered pixels. The development PC confirmed
the native handshake and live USB frame transfers at 1280x480. Physical screen
refresh and startup after reboot still need validation.

Wire-format reference: [thermalright-trcc-linux 9.12.10](https://github.com/Lexonight1/thermalright-trcc-linux),
GPL-3.0-or-later. This backend does not import TRCC.

## Gaming Dashboard

Choose **Gaming Dashboard** in the Theme Gallery. The 1280x480 layout shows
presented FPS, GPU fan RPM, frame time, network ICMP RTT, GPU edge/hotspot,
GPU load, VRAM utilization, CPU package temperature, CPU usage, RAM and GPU power.
The widescreen grid groups related metrics in columns: game performance,
GPU cooling, GPU load/memory/power, and CPU/system. Untouched older factory
layouts receive the new positions on load; manually positioned cards are preserved.
Unavailable metrics remain blank rather than showing demo data. The gallery
thumbnails use explicitly labeled sample data. Native sensor availability
varies with device and permissions.

The default FPS source is AMD's installed ADLX driver library. Screen Forge
uses one low-priority worker to read its reference-counted FPS history once per
second, without repeatedly launching PresentMon, injecting into games, changing
driver settings, or requiring administrator privileges. AMD documents FPS
support for exclusive fullscreen mode; the driver may not report FPS in other
display modes. Frame time is estimated as `1000 / FPS` and prefixed with `~`.
The API does not provide individual frame intervals, so the factory dashboard
uses GPU fan RPM in place of 1% low. Existing factory gaming layouts migrate
that card automatically. A genuine zero-RPM fan reading remains zero rather
than being treated as missing.
The gaming dashboard caps the auxiliary LCD refresh at 5 FPS to reduce render
and USB work; it does not cap the game or desktop monitor's frame rate.

The former PresentMon collector is disabled by default. The explicit
`SCREEN_FORGE_EXPERIMENTAL_FPS=1` setting enables it for troubleshooting only;
do not use it for normal gameplay until overhead has been measured.
See [AMD ADLX FPS history](https://gpuopen.com/manuals/adlx/adlx-sdk-references/adlx-interfaces/performance-monitoring/iadlxperformancemonitoringservices/getfpshistory/).

Network ping defaults to an ICMP round trip to `1.1.1.1` while the gaming theme
is active. Set `SCREEN_FORGE_PING_HOST` to a different hostname/IP before launch
to change the endpoint, or set it to `off` to disable probing. This is general network
latency, not in-game server latency or packet loss. No universal game-specific
latency API has been verified.

The experimental collector calculates FPS from one process/swap chain's present
intervals, with 1% low from the slowest 1% of at least 100 intervals. Neither
backend counts LCD refreshes as game FPS. Real-game FPS and gameplay overhead
require validation on the target PC.

If FPS remains blank, exit Screen Forge from the tray and run the following in
an administrator PowerShell while the game is running. Switch to the game when
prompted; the diagnostic captures all presenting processes for eight seconds,
then prints the selected game, ETW status, CSV header and frame counts.

```powershell
.\.venv\Scripts\python.exe -m screen_forge.gaming --diagnose
```
