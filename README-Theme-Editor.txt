SCREEN FORGE 0.2.0-dev - LOCAL TEST PATCH
Baseline: 6ebde8d (LCD gauges and working CPU/GPU temperature monitoring).

Close Screen Forge before extracting. Extract into the existing Screen-Forge
project root, on a local development branch. No new packages, no helper setup,
no driver changes, no firmware changes, no automatic Git push.

Start the existing app using Start.cmd for a preview-only test first.
The Color Forge cards button loads a 1280x480 custom layout. Custom opens the
layer editor. Use Load canvas preset for DFUSE gauges, Music studio or cards.
The layer list is foreground-first; Up brings a layer in front. Select an item,
drag on the preview or edit geometry percentages in the inspector. Adjust color,
animation, opacity and optional audio reactivity. Press Apply layer settings.
Add a Media layer for custom PNG/JPG/GIF/video. Choose the source file in the
inspector; transparency is preserved for PNG/GIF. The theme references files by
path; it does not bundle them. Save a theme to JSON to retain its layout.
Use the normal playback audio button for real playback analysis. The Color
Forge cards show editable local animations, not a connection to RGB hardware.
The source labels are descriptive, not detected header assignments.
The selection outline is preview-only; rotation is still applied to the LCD.

Tests: run .\.venv\Scripts\python.exe -m unittest discover -s tests -v
26 tests passed in the build environment; physical LCD, native Windows GUI,
Windows playback capture and video-layer playback still require local testing.
The existing LCD transport, sensor worker, monitor, and helper are unchanged.

No Git pushes are required. Use git status and git diff before committing.
