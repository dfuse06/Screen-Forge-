SCREEN FORGE 0.2.1-dev | FACTORY THEMES LOCAL TEST PATCH

Based on the prior Screen Forge 0.2.0 Theme Editor patch. Close the app before
installing. Back up or commit your current local work before extracting into
the existing Screen-Forge project directory. No Git push, driver or dependency
installation, firmware updates, changes to Start.cmd, USB helper, native sensor
worker or monitor code are required.

Open Theme gallery beside Live canvas. Choose from Performance Rings, Neon
Spectrum, Color Forge Cards, Custom Wallpaper, Minimal Clock, Ice Dashboard,
and Crimson Pulse. Apply a theme to create an independent editable layer stack.
Factory thumbnail data are examples; the applied layout uses actual metrics.
The preset selection preserves CPU sensor source, rotation, brightness, FPS and
audio sensitivity. Preview defaults to 1280x480 until a physical LCD connects.

Use Custom canvas to reposition, recolor, resize and edit layers, choose font
family and text scale, set animation and audio reactivity, and add other layers.
Set custom theme wallpaper places user-selected image/GIF/video behind the
existing layout. Theme JSON files reference media paths; they do not embed them.
Enable playback audio to see actual audio-driven effects. The Color Forge Cards
show local animated patterns and descriptive hardware labels, not synchronized
hardware RGB state. Live Color Forge integration is not part of this patch.

My Themes provides a personal theme directory under LocalAppData/Screen Forge/
Themes (Linux: ~/.local/share/Screen Forge/Themes). Save or load custom themes
there, or use the existing Open/Save theme buttons for arbitrary JSON files.
No existing user themes get deleted.

Testing:
  .\.venv\Scripts\python.exe -m unittest discover -s tests -v
All 32 tests passed in the build workspace. Actual Windows GUI, physical LCD,
live audio capture and sensor hardware require local testing. The existing
display transport, sensor worker and monitor remain unchanged.

Archive contains changed UI/renderer modules, supporting existing editor
renderer, new gallery and preset module, and a new test module. No virtualenv,
vendor executables, personal media files or Git metadata are included.
