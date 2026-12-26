SCREEN FORGE 0.2.2-dev | FONT SUPPORT + CLEAN PREVIEW PATCH
Requires the previous 0.2.1 Factory Themes patch. Close Screen Forge and back
up your local changes before extracting into the existing project directory.
No package installs, driver changes, firmware updates or Git pushes.

Theme font is at the top of the right settings panel. Choose theme font opens
a searchable list of installed TTF/OTF font faces. Open TTF / OTF file allows
a custom local font without installing it in Windows. Select the exact face,
including bold/italic variants where installed, and click Apply font.
Theme fonts affect the standard effects and inherited Custom canvas layers.
Select any custom layer and Choose layer font to override its font. Inherit
theme font restores the shared selection. Text scale remains per-layer.
Saved JSON includes font file paths; keep the fonts at those paths. Missing
or unsupported fonts fall back to the default; the picker does not download
or bundle font files. The chooser scans in a background thread.

The Windows native title bar uses the standard dark caption and border
attributes where supported; window resizing and buttons remain native.
The dotted layer selection outline is hidden during normal viewing. It appears
while dragging, or when Show layer editing outline is enabled under the live
canvas. Escape or clicking empty canvas deselects a layer. It is never sent to
the LCD. The correct panel aspect ratio is unchanged.

Tests:
  .\.venv\Scripts\python.exe -m unittest discover -s tests -v
37 tests passed in the build workspace, including font discovery, all built-in
render modes, font persistence, inheritance, missing-font fallback, and
previous rendering and sensor mapping tests. Native Windows title-bar styling,
font-picker GUI, and the connected display still require a local test.
Existing Start.cmd, LCD transport, audio capture, and sensor code are unchanged.
