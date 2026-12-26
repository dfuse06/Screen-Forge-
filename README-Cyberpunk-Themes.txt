Screen Forge 0.2.5 - Cyberpunk Themes and Tray
====================================
Requires the Screen Forge 0.2.2 Fonts and Borders update.

This cumulative patch includes the startup/session and system tray features.

Theme gallery now has nine factory themes:
- Cyberpunk Supercar: original bundled ultrawide neon car artwork with actual
  CPU and GPU temperature and memory readings. Editable image and metric layers.
- Cyberpunk: rolling 60-sample CPU and GPU temperature history (one sample per
  second, gaps for unavailable readings). No fabricated live telemetry.
- Neon Spectrum: updated mirrored, rounded playback amplitude bars and waveform
  using editable primary and accent colors.
The other six factory themes are preserved.

Thumbnails use labeled sample data. The live canvas uses real readings and
playback capture. The car artwork is included at
screen_forge/assets/cyberpunk-supercar.png; no external image downloads needed.
You can replace it using Set custom theme wallpaper.

Save your current theme and close Screen Forge. Extract the zip into the project
folder, then run Start.cmd using your usual elevated launch for CPU monitoring.
Click Theme gallery, select your desired theme, and enable playback audio for
audio-reactive effects. Existing saved themes are preserved.
See README-Startup.txt for automatic sign-in/LCD setup.

No changes to the LCD driver, helper or sensor worker. The card animations
remain local previews; hardware RGB synchronization is a separate feature.
