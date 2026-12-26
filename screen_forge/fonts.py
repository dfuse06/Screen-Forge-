"""Local TrueType/OpenType discovery and cached Pillow font rendering."""
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
import os
from PIL import ImageFont

EXTENSIONS={".ttf",".otf"}
DEFAULT_NAME="Default (system)"
@dataclass(frozen=True)
class FontFace:
    family:str
    style:str
    path:str
    @property
    def label(self):return self.family+" · "+self.style

def local_path(raw):
    """Reject network paths and unsupported font types from imported themes."""
    if not isinstance(raw,str) or len(raw)>4096 or "\x00" in raw or raw.startswith(("\\\\","//")):return ""
    if not raw or Path(raw).suffix.lower() not in EXTENSIONS:return ""
    return raw

def font_path(raw,base=None):
    raw=local_path(raw)
    if not raw:return ""
    p=Path(raw).expanduser()
    if not p.is_absolute() and base is not None:p=Path(base)/p
    return str(p)

def font_roots():
    if os.name=="nt":
        return [Path(os.environ.get("WINDIR","C:/Windows"))/"Fonts",
                Path(os.environ.get("LOCALAPPDATA",str(Path.home()/ "AppData/Local")))/"Microsoft/Windows/Fonts"]
    return [Path("/usr/share/fonts"),Path("/usr/local/share/fonts"),
            Path.home()/".local/share/fonts",Path.home()/".fonts"]

def read_face(path):
    p=font_path(str(path))
    if not p:raise ValueError("Choose a local TTF or OTF font")
    f=ImageFont.truetype(p,24)
    family,style=f.getname()
    return FontFace(str(family),str(style),p)

@lru_cache(maxsize=1)
def installed_faces():
    result=[];seen=set()
    for root in font_roots():
        if not root.is_dir():continue
        try:
            for p in root.rglob("*"):
                if p.suffix.lower() not in EXTENSIONS or not p.is_file():continue
                try:
                    face=read_face(p)
                    key=(face.family.casefold(),face.style.casefold())
                    if key not in seen:result.append(face);seen.add(key)
                except (OSError,ValueError):pass
        except OSError:pass
    return tuple(sorted(result,key=lambda f:(f.family.casefold(),f.style.casefold())))

@lru_cache(maxsize=256)
def load_font(path,size):
    p=local_path(path)
    if p:
        try:return ImageFont.truetype(p,max(8,int(size)))
        except (OSError,ValueError):pass
    return None

def name_display(name,path):
    if not path:return DEFAULT_NAME
    label=name or Path(path).stem
    try:exists=Path(path).is_file()
    except OSError:exists=False
    return label if exists else label+" (missing; using default)"
