"""Factory layouts and personal theme storage (no hardware or network access)."""
from dataclasses import dataclass, replace
from pathlib import Path
import os
from .themes import Theme
from .layers import new_layer, preset, MAX_LAYERS, GAMING_KEYS, gaming_card_box
from .wallpaper import bundled_wallpaper

@dataclass(frozen=True)
class FactoryPreset:
    name: str
    description: str
    primary: str
    secondary: str
    background: str
    category: str

THEME_CATEGORIES = ("Gaming", "Hardware", "Music & Audio", "Automotive", "Sci-Fi", "Nature", "Utilities")

ASSET_DIR=Path(__file__).resolve().parent/"assets"
ARTWORK = {
    "Neon R34": ("neon-r34.webp", "#409cff", "#d76aff", 34, 50, "Automotive"),
    "Silver Skyline": ("silver-skyline.webp", "#34d8ff", "#d88cff", 31, 50, "Automotive"),
    "Aurora Lake": ("aurora-lake.webp", "#42e6ce", "#60baff", 35, 45, "Nature"),
    "Neon Rain Coupe": ("neon-rain-coupe.webp", "#38dfff", "#e36cff", 43, 50, "Automotive"),
    "Crimson Engine Core": ("crimson-core.webp", "#ff463d", "#ffae47", 27, 50, "Sci-Fi"),
}

FACTORY = (
    FactoryPreset("Gaming Dashboard", "Live game frame rate, frame time, host latency and CPU/GPU telemetry.", "#b46cff", "#4bc6ff", "#080d19", "Gaming"),
    FactoryPreset("Performance Rings", "CPU and GPU temperatures, live utilization rings and memory.", "#b46cff", "#4bc6ff", "#080a13", "Hardware"),
    FactoryPreset("Neon Spectrum", "Playback-driven spectrum and waveform with a gradient accent.", "#b46cff", "#4bc6ff", "#070a17", "Music & Audio"),
    FactoryPreset("Cyberpunk", "Live CPU/GPU temperature history with cyan and violet line graphs.", "#35d8ff", "#d88cff", "#08111b", "Hardware"),
    FactoryPreset("Cyberpunk Supercar", "Original neon supercar wallpaper with live CPU, GPU and memory overlays.", "#34d8ff", "#d88cff", "#080a13", "Automotive"),
    FactoryPreset("Color Forge Cards", "Animated fans, AIO and GPU lighting cards; local preview.", "#b46cff", "#4bc6ff", "#0b0b17", "Hardware"),
    FactoryPreset("Custom Wallpaper", "Add your own image, GIF or video behind live hardware readings.", "#56d9ff", "#a78bfa", "#10192b", "Utilities"),
    FactoryPreset("Minimal Clock", "Large clock, date and live hardware readouts.", "#f2f5ff", "#6dd5ff", "#090d14", "Utilities"),
    FactoryPreset("Ice Dashboard", "Clean hardware cards with cool cyan accents and audio response.", "#67e8f9", "#a5b4fc", "#07141f", "Hardware"),
    FactoryPreset("Crimson Pulse", "Music-reactive wave and temperature readouts in red and amber.", "#ff466f", "#ffb347", "#18080e", "Music & Audio"),
    FactoryPreset("Neon R34 Animated", "Animated neon rain over the R34 with live hardware cards.", "#409cff", "#d76aff", "#080a13", "Automotive"),
    FactoryPreset("Arc Reactor", "Cinematic molten core, flowing energy, sparks and integrated hardware telemetry.", "#ff552c", "#ffc36b", "#100703", "Sci-Fi"),
    *(FactoryPreset(name, "Bundled artwork with adaptive framing and live hardware cards.",
                    data[1], data[2], "#080a13", data[5]) for name,data in ARTWORK.items()),
)

def factory_themes(category="All themes"):
    return tuple(p for p in FACTORY if category == "All themes" or p.category == category)

def create_factory(name, current=None):
    spec=next((x for x in FACTORY if x.name==name),None)
    if spec is None:raise ValueError("Unknown factory theme")
    p,q=spec.primary,spec.secondary
    source=current or Theme(width=1280,height=480)
    t=replace(source,mode="Custom",media="",primary=p,secondary=q,background=spec.background,layers=[])
    def layer(kind,color=p,**kw):return new_layer(kind,color,**kw)
    title=source.title or "SCREEN FORGE"
    heading=lambda label=title:layer("Text","#f5f1ff",label=label,x=5,y=1,w=90,h=15)
    def metric(key,label,x,y,w,h,color=p):
        return layer("Metric",color,label=label,metric=key,x=x,y=y,w=w,h=h)
    def stats(y=75,h=22):
        return [metric("cpu_temp",source.cpu_label,3,y,30,h,p),metric("gpu_temp",source.gpu_label,35,y,30,h,q),metric("ram",source.ram_label,67,y,30,h,p)]
    def accent(y=96):
        return layer("RGB strip",q,x=4,y=y,w=92,h=2,effect="Gradient",audio=True,label="Audio accent")
    if name=="Gaming Dashboard":
        labels=("FPS", "GPU TEMP", "GPU LOAD", "CPU TEMP",
                "FRAME TIME", "GPU HOTSPOT", "VRAM", "CPU LOAD",
                "NETWORK PING", "GPU FAN", "GPU POWER", "RAM")
        t.layers=[layer("Text","#f0f5ff",label=title.upper()+" / GAMING",x=3,y=1,w=94,h=12,font="Mono",layout_role="gaming_title")]
        for i,(key,label_text) in enumerate(zip(GAMING_KEYS,labels)):
            row,col=divmod(i,4)
            t.layers.append(layer("Metric",p if row!=1 else q,label=label_text,metric=key,
                **gaming_card_box(i),font="Mono",layout_role="gaming_"+key))
        strip=accent(97);strip["layout_role"]="gaming_accent";t.layers.append(strip)
    elif name=="Arc Reactor":
        t.layers=[
            layer("Media",label="Wallpaper",x=0,y=0,w=100,h=100,fit="cover",
                  path=bundled_wallpaper("crimson-core.webp"),focus_x=27,focus_y=47,layout_role="reactor_art"),
            layer("Reactor energy",p,label="Animated plasma",x=0,y=0,w=100,h=100,
                  layout_role="reactor_art",audio=True),
            layer("Text","#ffe5cc",label=title.upper(),x=55,y=3,w=40,h=12,
                  font="Mono",layout_role="reactor_title"),
            layer("Reactor metric",p,label=source.cpu_label,x=55,y=18,w=40,h=23,
                  metric="cpu_temp",font="Mono",layout_role="reactor_cpu"),
            layer("Reactor metric",q,label=source.gpu_label,x=55,y=42,w=40,h=23,
                  metric="gpu_temp",font="Mono",layout_role="reactor_gpu"),
            layer("Reactor metric",p,label=source.ram_label,x=55,y=66,w=40,h=23,
                  metric="ram",font="Mono",layout_role="reactor_ram"),
        ]
    elif name=="Neon R34 Animated":
        t.layers=[layer("Media",label="Wallpaper",x=0,y=0,w=100,h=100,fit="auto",
                        path=bundled_wallpaper("neon-r34.webp"),focus_x=34,focus_y=50),
                  layer("Neon rain",p,label="Neon rain",x=1,y=1,w=98,h=98,opacity=70)]
        t.layers.extend([
            layer("Text","#f5f1ff",label=title,x=68,y=5,w=28,h=14,layout_role="title"),
            *stats(76,20),accent(97)])
        for item,role in zip(t.layers[-4:],("cpu","gpu","ram","accent")):
            item["layout_role"]=role
    elif name in ARTWORK:
        filename,_,_,fx,fy,_=ARTWORK[name]
        t.layers=[
            layer("Media",label="Wallpaper",x=0,y=0,w=100,h=100,fit="auto",
                  path=bundled_wallpaper(filename),focus_x=fx,focus_y=fy),
            layer("Text","#f5f1ff",label=title,x=68,y=5,w=28,h=14,layout_role="title"),
            metric("cpu_temp",source.cpu_label,3,76,30,20,p),
            metric("gpu_temp",source.gpu_label,35,76,30,20,q),
            metric("ram",source.ram_label,67,76,30,20,p),
            accent(97),
        ]
        for item,role in zip(t.layers[2:],("cpu","gpu","ram","accent")):
            item["layout_role"]=role
    elif name=="Performance Rings":
        t.layers=[heading(),layer("Gauge",p,label=source.cpu_label,x=2,y=17,w=31,h=76,metric="cpu_temp"),
                  layer("Gauge",q,label=source.gpu_label,x=34.5,y=17,w=31,h=76,metric="gpu_temp"),
                  layer("Gauge",p,label=source.ram_label,x=67,y=17,w=31,h=76,metric="ram"),accent()]
    elif name=="Neon Spectrum":
        t.layers=[heading(),layer("Audio ribbon",p,label="Playback ribbon",x=5,y=22,w=90,h=72,
                                  effect="Gradient",audio=True)]
    elif name=="Cyberpunk":
        t.layers=[layer("Text",p,label="CYBERPUNK",x=3,y=2,w=29,h=12),
                  layer("Text","#cdd9e7",label="TEMPERATURE HISTORY",x=38,y=2,w=59,h=12),
                  layer("Temperature history",p,label="CPU / GPU history",x=3,y=17,w=94,h=62,audio=True),
                  layer("Inline metric",p,label=source.cpu_label,x=3,y=80,w=35,h=15,metric="cpu_temp"),
                  layer("Inline metric",q,label=source.gpu_label,x=62,y=80,w=35,h=15,metric="gpu_temp")]
    elif name=="Cyberpunk Supercar":
        t.layers=[layer("Media",label="Wallpaper",x=0,y=0,w=100,h=100,fit="cover",
                        path=str(ASSET_DIR/"cyberpunk-supercar.png")),
                  layer("Inline metric","#f5f1ff",label=source.cpu_label,x=4,y=5,w=21,h=15,metric="cpu_temp"),
                  layer("Inline metric","#f5f1ff",label=source.gpu_label,x=26,y=5,w=21,h=15,metric="gpu_temp"),
                  layer("Inline metric","#f5f1ff",label=source.ram_label,x=48,y=5,w=25,h=15,metric="ram"),
                  layer("Solid",q,x=0,y=98,w=100,h=2,audio=True,label="Audio accent")]
    elif name=="Color Forge Cards":
        t.layers=preset("Color Forge cards")
        t.layers[0]["label"]=title+" / COLOR FORGE"
        for l in t.layers[1:]:l["audio"]=True
    elif name=="Custom Wallpaper":
        t.layers=[layer("Backdrop",p,label="Default wallpaper",x=0,y=0,w=100,h=100),heading(),*stats(72,22),accent()]
    elif name=="Minimal Clock":
        t.layers=[layer("Clock",p,x=8,y=5,w=84,h=62,label="Clock"),*stats(72,23),accent()]
    elif name=="Ice Dashboard":
        t.layers=[heading(),metric("cpu_temp",source.cpu_label+" TEMP",3,19,46,35,p),
                  metric("gpu_temp",source.gpu_label+" TEMP",51,19,46,35,q),
                  metric("cpu","CPU LOAD",3,57,30,35,p),metric("gpu","GPU LOAD",35,57,30,35,q),
                  metric("ram",source.ram_label,67,57,30,35,p),accent()]
    else:
        t.layers=[heading(),layer("Wave",p,x=5,y=19,w=90,h=47,label="Playback wave",audio=True,effect="Pulse"),*stats(72,23),accent()]
    return t

def set_wallpaper(theme,path):
    """Put a user-owned file behind the foreground; no media copy or network."""
    if theme.mode!="Custom":raise ValueError("Load a factory/custom theme first")
    bg=next((l for l in theme.layers if l["kind"]=="Media" and l["label"]=="Wallpaper"),None)
    if bg:
        if bg["path"].startswith("asset://"):
            bg["fit"]="cover"
            bg["focus_x"]=bg["focus_y"]=50.
        bg["path"]=str(path);bg["visible"]=True
    else:
        if len(theme.layers)>=MAX_LAYERS:raise ValueError("Maximum number of layers reached")
        bg=new_layer("Media",label="Wallpaper",x=0,y=0,w=100,h=100,fit="cover",path=str(path))
        # A stock Backdrop should not cover the chosen wallpaper.
        theme.layers=[l for l in theme.layers if l["kind"]!="Backdrop"]
        theme.layers.insert(0,bg)

def recolor(theme,old,new):
    """Retint matching editable layers without losing custom per-layer colors."""
    for l in theme.layers:
        if l["color"].lower()==old.lower():l["color"]=new

def personal_dir():
    root=Path(os.environ.get("LOCALAPPDATA",str(Path.home()/".local"/"share")))
    return root/"Screen Forge"/"Themes"
