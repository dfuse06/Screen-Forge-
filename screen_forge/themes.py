"""Theme persistence, original audio-reactive rendering, optional media."""
from dataclasses import dataclass, asdict, fields, field
from functools import lru_cache
import json
import math
from pathlib import Path
import time
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageOps, ImageEnhance

from .layers import validate_layers, render_layers
from .fonts import font_path, load_font

MODES = ("Wave", "Spectrum", "Pulse", "Dashboard", "Gauges", "Clock", "Media", "Solid", "Custom")
COLORS = ("#b46cff", "#4bc6ff", "#ff6f91", "#57eac0")
@dataclass
class Theme:
    title: str = "DFUSE"
    mode: str = "Wave"
    primary: str = "#b46cff"
    secondary: str = "#4bc6ff"
    background: str = "#080712"
    brightness: int = 100
    sensitivity: float = 1.5
    fps: int = 10
    rotation: int = 0
    width: int = 320
    height: int = 240
    font_size: int = 16
    font_file: str = ""
    font_name: str = ""
    show_title: bool = True
    show_stats: bool = False
    media: str = ""
    fit: str = "cover"
    cpu_temp_source: str = "Auto (Tctl/Tdie preferred)"
    cpu_label: str = "CPU"
    gpu_label: str = "GPU"
    ram_label: str = "MEMORY"
    layers: list = field(default_factory=list)

    @classmethod
    def load(cls, path):
        raw = json.loads(Path(path).read_text(encoding="utf-8"))
        t = cls(**{f.name: raw[f.name] for f in fields(cls) if f.name in raw})
        if t.mode not in MODES or t.fit not in ("cover", "contain") or t.rotation not in (0,90,180,270):
            raise ValueError("Invalid theme mode, fit or rotation")
        for c in (t.primary, t.secondary, t.background):
            if not isinstance(c,str) or len(c)!=7 or c[0]!="#" or any(x not in "0123456789abcdefABCDEF" for x in c[1:]):
                raise ValueError("Invalid theme color")
        if not 64 <= t.width <= 4096 or not 64 <= t.height <= 4096 or not 1 <= t.fps <= 15 or not 0 <= t.brightness <= 100 or not .25 <= t.sensitivity <= 8 or not 8 <= t.font_size <= 60:
            raise ValueError("Invalid theme dimensions or settings")
        t.title = str(t.title)[:60]
        t.font_file=font_path(t.font_file,Path(path).parent)
        t.font_name=str(t.font_name)[:160]
        t.cpu_temp_source = str(t.cpu_temp_source)[:256]
        for name in ("cpu_label","gpu_label","ram_label"):
            setattr(t,name,str(getattr(t,name))[:36])
        t.layers=validate_layers(t.layers)
        for layer in t.layers:
            layer["font_file"]=font_path(layer["font_file"],Path(path).parent)
            if layer["path"] and not layer["path"].startswith("asset://") and not Path(layer["path"]).is_absolute():
                layer["path"]=str((Path(path).parent/layer["path"]).resolve())
        return t

    def save(self, path):
        path = Path(path)
        temp = path.with_suffix(path.suffix+".tmp")
        temp.write_text(json.dumps(asdict(self),indent=2),encoding="utf-8")
        temp.replace(path)


class Media:
    """Image/GIF playback, plus optional video decoder at media frame rate."""
    def __init__(self, path):
        self.path = str(path)
        self.started = time.monotonic()
        self.image = None
        self.reader = None
        self.duration = []
        self.last_index = -1
        self.last_image = None
        if Path(path).suffix.lower() in (".mp4",".mkv",".mov",".webm",".avi"):
            import imageio.v2 as iio
            self.reader = iio.get_reader(path)
            meta = self.reader.get_meta_data()
            self.fps = float(meta.get("fps", 24)) or 24
            self.count = None
        else:
            self.image = Image.open(path)
            for i in range(self.image.n_frames if hasattr(self.image,"n_frames") else 1):
                self.image.seek(i)
                self.duration.append(max(20, self.image.info.get("duration",100)))
            self.image.seek(0)

    def frame(self, elapsed=None):
        elapsed = time.monotonic()-self.started if elapsed is None else elapsed
        if self.reader:
            index = max(0,int(elapsed*self.fps))
            if self.count:
                index %= self.count
            if index != self.last_index:
                try:
                    frame = self.reader.get_data(index)
                except (IndexError, RuntimeError):
                    self.count = max(1, self.last_index+1)
                    index %= self.count
                    frame = self.reader.get_data(index)
                self.last_image = Image.fromarray(frame).convert("RGB")
                self.last_index = index
            return self.last_image
        index = 0
        ms = elapsed*1000 % sum(self.duration)
        for i, dur in enumerate(self.duration):
            if ms < dur:
                index=i;break
            ms-=dur
        if index != self.last_index:
            self.image.seek(index)
            self.last_image = self.image.convert("RGB")
            self.last_index = index
        return self.last_image

    def close(self):
        if self.image: self.image.close()
        if self.reader: self.reader.close()


def _rgb(value):
    return tuple(int(value[i:i+2],16) for i in (1,3,5))


def _mix(a,b,f):
    return tuple(round(x+(y-x)*f) for x,y in zip(a,b))


@lru_cache(maxsize=128)
def _font(size, bold=False, font_file=""):
    custom=load_font(font_file,max(8,int(size)))
    if custom is not None:return custom
    import os
    base=Path(os.environ.get("WINDIR","C:/Windows"))/"Fonts"
    names=[base/("segoeuib.ttf" if bold else "segoeui.ttf"),
           Path("/usr/share/fonts/truetype/dejavu")/("DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf"),
           "DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf"]
    for font in names:
        try: return ImageFont.truetype(str(font),max(8,int(size)))
        except OSError: pass
    return ImageFont.load_default()


def _metric(m, key):
    try:
        value=float(m[key])
    except (KeyError, TypeError, ValueError):
        return None
    return value if math.isfinite(value) else None


def _fit_font(draw, text, size, width, bold=False, font_file=""):
    font=_font(size,bold,font_file)
    while size>8 and draw.textlength(text,font=font)>width:
        size-=max(1,size//12)
        font=_font(size,bold,font_file)
    return font


def _gauges(img, theme, metrics, primary, bg):
    """Usage fills the ring; CPU/GPU center shows measured temperature."""
    w,h=img.size
    d=ImageDraw.Draw(img)
    vertical=h>w*1.2
    title_h=h*.15 if theme.show_title else h*.045
    bottom=h*.04
    area=h-title_h-bottom
    if theme.show_title:
        title=theme.title[:60]
        font=_fit_font(d,title,min(h*.10,theme.font_size*h/240*1.6),w*.9,True,theme.font_file)
        d.text((w/2,title_h*.53),title,font=font,fill="#f5f1ff",anchor="mm")
    items=((theme.cpu_label or "CPU","cpu","cpu_temp"),
           (theme.gpu_label or "GPU","gpu","gpu_temp"),
           (theme.ram_label or "MEMORY","ram",None))
    track=_mix(bg,(150,140,174),.23)
    text="#f5f1ff"
    muted="#bcb4cb"
    for i,(label,usage_key,temp_key) in enumerate(items):
        cell_w=w*.96 if vertical else w*.94/3
        cell_h=area/3 if vertical else area
        x=w/2 if vertical else w*.03+(i+.5)*cell_w
        top=title_h+i*cell_h if vertical else title_h
        diameter=min(cell_w*.77,cell_h*.67)
        radius=diameter/2
        y=top+cell_h*.50
        stroke=max(2,round(diameter*.065))
        box=(round(x-radius),round(y-radius),round(x+radius),round(y+radius))
        d.ellipse(box,outline=track,width=stroke)
        usage=_metric(metrics,usage_key)
        if usage is not None and usage>0:
            fraction=min(1,max(0,usage/100))
            if fraction>=1:
                d.ellipse(box,outline=primary,width=stroke)
            else:
                end=-90+360*fraction
                d.arc(box,-90,end,fill=primary,width=stroke)
                mid=radius-stroke/2+.5
                for angle in (-90,end):
                    a=math.radians(angle)
                    px=x+mid*math.cos(a); py=y+mid*math.sin(a)
                    r=stroke/2
                    d.ellipse((px-r,py-r,px+r,py+r),fill=primary)
        value=_metric(metrics,temp_key) if temp_key else usage
        central="—" if value is None else f"{value:.0f}"+("°C" if temp_key else "%")
        bottom_label="Usage —" if usage is None else f"{usage:.0f}% usage"
        font=_fit_font(d,label.upper(),max(8,cell_h*.075),cell_w*.94,font_file=theme.font_file)
        d.text((x,top+cell_h*.075),label.upper(),font=font,fill=muted,anchor="mm")
        font=_fit_font(d,central,max(8,diameter*.24),diameter*.78,True,theme.font_file)
        d.text((x,y),central,font=font,fill=text if value is not None else muted,anchor="mm")
        font=_fit_font(d,bottom_label,max(8,cell_h*.075),cell_w*.92,font_file=theme.font_file)
        d.text((x,top+cell_h*.93),bottom_label,font=font,fill=muted,anchor="mm")

def render(theme, samples=(), level=0, metrics=None, media=None, size=None, now=None, *, layer_frames=None, animation_time=None):
    w,h=size or (theme.width,theme.height)
    # Work in native oriented content geometry, then rotate to the physical panel.
    rotated = theme.rotation in (90,270)
    cw,ch=(h,w) if rotated else (w,h)
    img=Image.new("RGB",(cw,ch),theme.background)
    d=ImageDraw.Draw(img)
    p,q,bg=map(_rgb,(theme.primary,theme.secondary,theme.background))
    scale=min(cw,ch)/240
    center=ch*.49
    wave=np.array(list(samples) or [0.0],dtype=float)
    wave=np.nan_to_num(wave,nan=0,posinf=0,neginf=0)
    wave=np.clip(wave*theme.sensitivity,-1,1)
    level=max(0,min(1,level*theme.sensitivity))
    if theme.mode=="Custom":
        img=render_layers(img,theme.layers,wave,level,metrics or {},layer_frames,animation_time,font_file=theme.font_file,accent_color=theme.secondary)
        d=ImageDraw.Draw(img)
    elif media is not None and theme.mode=="Media":
        if theme.fit=="cover":
            img=ImageOps.fit(media.convert("RGB"),(cw,ch),method=Image.Resampling.LANCZOS)
        else:
            fitted=ImageOps.contain(media.convert("RGB"),(cw,ch))
            img.paste(fitted,((cw-fitted.width)//2,(ch-fitted.height)//2))
        d=ImageDraw.Draw(img)
    elif theme.mode=="Wave":
        vals=np.interp(np.linspace(0,len(wave)-1,cw),np.arange(len(wave)),wave)
        for j in range(4,-1,-1):
            color=_mix(bg,_mix(p,q,j/4),.22+.15*(4-j))
            pts=[(x,center+float(y)*ch*.29+(j-2)*2.5*scale) for x,y in enumerate(vals)]
            d.line(pts,fill=color,width=max(1,round((2 if j==0 else 1)*scale)))
    elif theme.mode=="Spectrum":
        if len(wave)<2: wave=np.zeros(320)
        mag=np.abs(np.fft.rfft(wave*np.hanning(len(wave))))*2/len(wave)
        edges=np.unique(np.geomspace(1,max(2,len(mag)),28).astype(int))
        n=len(edges)-1
        for i,(lo,hi) in enumerate(zip(edges,edges[1:])):
            a=min(1,float(np.max(mag[lo:hi],initial=0))*6)
            left=round(cw*(.055+.89*i/n)); right=max(left,round(cw*(.035+.89*(i+1)/n)))
            bottom=round(ch*.79); top=bottom-max(2,round(a*ch*.57))
            d.rounded_rectangle((left,top,right,bottom),radius=max(1,round(scale*2)),fill=_mix(p,q,i/max(1,n-1)))
    elif theme.mode=="Pulse":
        for j in range(3):
            points=[]
            for i in range(181):
                a=math.tau*i/180
                r=min(cw,ch)*(.15+.07*level+j*.043+float(wave[i%len(wave)])*.03)
                points.append((cw/2+math.cos(a)*r,ch*.52+math.sin(a)*r))
            d.line(points,fill=_mix(p,q,j/2),width=max(1,round(scale*2)))
    elif theme.mode=="Gauges":
        _gauges(img,theme,metrics or {},p,bg)
    elif theme.mode=="Dashboard":
        m=metrics or {}
        items=[("CPU LOAD",m.get("cpu")),("GPU LOAD",m.get("gpu")),
               ("MEMORY",m.get("ram")),("CPU TEMP",m.get("cpu_temp")),
               ("GPU TEMP",m.get("gpu_temp"))]
        for i,(name,value) in enumerate(items):
            y=ch*(.22+i*.135)
            d.text((cw*.08,y),name,font=_font(11*scale,font_file=theme.font_file),fill="#c8bed7",anchor="lm")
            suffix="°C" if name.endswith("TEMP") else "%"
            val="—" if value is None else f"{value:.0f}{suffix}"
            d.text((cw*.92,y),val,font=_font(19*scale,True,theme.font_file),fill=p if value is not None else "#827a91",anchor="rm")
            if value is not None:
                d.line((cw*.08,y+ch*.046,cw*(.08+.84*min(100,max(0,value))/100),y+ch*.046),fill=q,width=max(1,round(scale*2)))
    elif theme.mode=="Clock":
        now=now or time.localtime()
        d.text((cw/2,ch*.45),time.strftime("%I:%M",now),font=_font(48*scale,True,theme.font_file),fill=p,anchor="mm")
        d.text((cw/2,ch*.66),time.strftime("%a, %b %d",now),font=_font(15*scale,font_file=theme.font_file),fill="#ddd2ef",anchor="mm")
    elif theme.mode=="Solid":
        d.rectangle((0,0,cw,ch),fill=p)
    if theme.show_title and theme.mode not in ("Gauges","Custom"):
        d.text((cw/2,ch*.09),theme.title[:60],font=_fit_font(d,theme.title[:60],theme.font_size*scale,cw*.92,True,theme.font_file),fill="#f5f1ff",anchor="mm")
    if theme.show_stats and theme.mode not in ("Dashboard","Gauges","Custom"):
        m=metrics or {}
        info="   ".join(f"{n} {m[k]:.0f}%" if m.get(k) is not None else f"{n} —" for n,k in (("CPU","cpu"),("GPU","gpu"),("RAM","ram")))
        d.text((cw/2,ch*.91),info,font=_fit_font(d,info,10*scale,cw*.92,font_file=theme.font_file),fill="#e4dbef",anchor="mm")
    if theme.rotation:
        img=img.rotate(-theme.rotation,expand=True)
    if theme.brightness!=100:
        img=ImageEnhance.Brightness(img).enhance(theme.brightness/100)
    return img

