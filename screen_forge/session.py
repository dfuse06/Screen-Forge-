"""Local, per-user startup preferences and last active theme."""
from dataclasses import asdict
import json
import os
from pathlib import Path
import re
from .themes import Theme

DEFAULT_KEY = "0416:5302"
BACKENDS = ("legacy", "native")

def session_path():
    base = Path(os.environ.get("LOCALAPPDATA") or Path.home() / ".config")
    return base / "ScreenForge" / "session.json"

def device_key(value):
    return value if isinstance(value, str) and re.fullmatch(
        r"[0-9a-f]{4}:[0-9a-f]{4}(?:@[a-z0-9._:-]+)?", value, re.I) else DEFAULT_KEY

class Session:
    def __init__(self, path=None):
        self.path = Path(path) if path is not None else session_path()
        self.key = DEFAULT_KEY
        self.backend = "native"
        self.auto_connect = True
        self.audio = False
        self.error = ""
        self.last = None

    def load(self):
        if not self.path.exists():
            return Theme()
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
            theme = Theme.load(self.path)
            self.key = device_key(raw.get("device_key"))
            # Old connection preferences must not override automatic native mode.
            self.backend = "native"
            self.auto_connect = True
            self.audio = raw.get("audio_enabled") is True
            return theme
        except (OSError, ValueError, TypeError, AttributeError, KeyError) as exc:
            self.error = "Last session could not be restored: " + str(exc)
            self.auto_connect = True
            self.audio = False
            self.backend = "native"
            return Theme()

    def save(self, theme, key, auto_connect, audio, backend="native"):
        if backend not in BACKENDS:
            raise ValueError("Invalid LCD backend")
        data = asdict(theme)
        if data["media"]:
            data["media"] = str(Path(data["media"]).resolve())
        for layer in data["layers"]:
            for field in ("path", "font_file"):
                if layer.get(field) and not (field == "path" and layer[field].startswith("asset://")):
                    layer[field] = str(Path(layer[field]).resolve())
        if data["font_file"]:
            data["font_file"] = str(Path(data["font_file"]).resolve())
        data.update(device_key=device_key(key), lcd_backend=backend, auto_connect=bool(auto_connect),
                    audio_enabled=bool(audio))
        value = json.dumps(data, indent=2)
        if value == self.last:
            return
        self.path.parent.mkdir(parents=True, exist_ok=True)
        temp = self.path.with_suffix(".tmp")
        temp.write_text(value, encoding="utf-8")
        temp.replace(self.path)
        self.last = value
