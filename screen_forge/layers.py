"""Original, local-only LCD layer compositor and media cache."""
import colorsys
import math
from pathlib import Path
import time

import numpy as np
from PIL import Image, ImageDraw, ImageOps, ImageFont
from functools import lru_cache
from .fonts import font_path,load_font
from .wallpaper import FIT_MODES, media_path, cached_fit_media
import os

KINDS = ("Text", "Gauge", "Wave", "Spectrum", "RGB strip", "Color Forge card", "Media", "Clock", "Solid", "Metric", "Backdrop", "Inline metric", "Temperature history", "Audio ribbon", "Neon rain", "Arc reactor", "Reactor energy", "Reactor metric")
EFFECTS = ("Static", "Gradient", "Chase", "Pulse", "Rainbow")
METRICS = ("cpu", "gpu", "ram", "cpu_temp", "gpu_temp", "fps", "fps_low", "frame_ms", "host_ping", "gpu_hotspot", "gpu_power", "cpu_power", "vram", "gpu_clock", "gpu_fan")
# Four columns: game performance, GPU thermals, GPU workload, CPU/system.
GAMING_KEYS=("fps","gpu_temp","gpu","cpu_temp",
             "frame_ms","gpu_hotspot","vram","cpu",
             "host_ping","gpu_fan","gpu_power","ram")
GAMING_LEGACY_KEYS=("fps","gpu_fan","frame_ms","host_ping","gpu_temp","gpu_hotspot","gpu","vram","cpu_temp","cpu","ram","gpu_power")
GAMING_NARROW_KEYS=("fps","frame_ms","host_ping","gpu",
                    "gpu_temp","gpu_hotspot","gpu_fan","gpu_power",
                    "vram","ram","cpu_temp","cpu")
DEVICES = ("Fans", "AIO", "GPU", "Other")
FONTS = ("Default", "Sans", "Mono", "Serif")
MAX_LAYERS = 24


def gaming_card_box(index):
    row,col=divmod(index,4)
    return dict(x=2+col*24.5,y=15+row*27,w=23.5,h=25)


def new_layer(kind, color="#b46cff", **kwargs):
    layer = dict(kind=kind, label=kind, x=10., y=10., w=35., h=35.,
                 color=color, opacity=100., audio=False, effect="Static",
                 metric="cpu_temp", device="Fans", source="", path="", fit="contain", focus_x=50., focus_y=50., layout_role="", visible=True)
    layer.update(kwargs)
    return validate_layer(layer)


def validate_layer(raw):
    if not isinstance(raw, dict) or raw.get("kind") not in KINDS:
        raise ValueError("Invalid layer type")
    out = dict(kind=raw["kind"], label=str(raw.get("label",raw["kind"]))[:80],
               color=raw.get("color","#b46cff"), audio=bool(raw.get("audio",False)),
               visible=bool(raw.get("visible",True)), effect=raw.get("effect","Static"),
               metric=raw.get("metric","cpu_temp"), device=raw.get("device","Fans"),
               source=str(raw.get("source",""))[:80], path=str(raw.get("path","")),
               fit=raw.get("fit","contain"), focus_x=raw.get("focus_x",50.), focus_y=raw.get("focus_y",50.), layout_role=raw.get("layout_role",""), font=raw.get("font","Default"), font_file=font_path(raw.get("font_file","")), font_name=str(raw.get("font_name",""))[:160])
    # Upgrade the factory gaming card in existing saved themes without moving or restyling it.
    if out["layout_role"] in ("gaming_fps_low","gaming_fps_avg"):
        out["layout_role"]="gaming_gpu_fan"
        if out["metric"] in ("fps_low","fps_avg"):out.update(metric="gpu_fan",label="GPU FAN")
    if out["layout_role"] not in ("","title","cpu","gpu","ram","accent","reactor_art","reactor_title","reactor_cpu","reactor_gpu","reactor_ram","gaming_title","gaming_accent",*("gaming_"+key for key in GAMING_KEYS)):
        raise ValueError("Invalid responsive layout role")
    c=out["color"]
    if not isinstance(c,str) or len(c)!=7 or c[0]!="#" or any(v not in "0123456789abcdefABCDEF" for v in c[1:]):
        raise ValueError("Invalid layer color")
    if out["effect"] not in EFFECTS or out["metric"] not in METRICS or out["device"] not in DEVICES or out["fit"] not in FIT_MODES or out["font"] not in FONTS:
        raise ValueError("Invalid layer settings")
    for key,default,lo,hi in (("x",10,0,100),("y",10,0,100),("w",35,2,100),("h",35,2,100),("opacity",100,0,100),("font_scale",100,50,150),("focus_x",50,0,100),("focus_y",50,0,100)):
        v=float(raw.get(key,default))
        if not math.isfinite(v):raise ValueError("Invalid layer geometry")
        out[key]=max(lo,min(hi,v))
    out["x"]=min(out["x"],100-out["w"]);out["y"]=min(out["y"],100-out["h"])
    return out


def validate_layers(raw):
    if not isinstance(raw,list) or len(raw)>MAX_LAYERS:raise ValueError("Invalid layer list")
    layers=[validate_layer(x) for x in raw]
    # Reposition only the full, untouched legacy factory grid. User-edited layouts
    # must not be partly rearranged into overlapping cards.
    cards=[l for l in layers if l["layout_role"] in ("gaming_"+key for key in GAMING_LEGACY_KEYS)]
    by_key={l["layout_role"][7:]:l for l in cards}
    if len(cards)==len(GAMING_LEGACY_KEYS) and len(by_key)==len(GAMING_LEGACY_KEYS) and all(
        all(math.isclose(by_key[key][k],v,abs_tol=.001) for k,v in gaming_card_box(i).items())
        for i,key in enumerate(GAMING_LEGACY_KEYS)):
        for i,key in enumerate(GAMING_KEYS):by_key[key].update(gaming_card_box(i))
    return layers


def preset(name):
    if name=="Color Forge cards":
        return [new_layer("Text", "#f5f1ff",label="DFUSE / COLOR FORGE",x=5,y=1,w=90,h=15),
                new_layer("Color Forge card",label="CASE FANS",x=2,y=18,w=31,h=74,effect="Chase",source="ARGB Header 1",device="Fans"),
                new_layer("Color Forge card","#4bc6ff",label="FROZEN NOTTE AIO",x=34.5,y=18,w=31,h=74,effect="Gradient",source="ARGB Header 2",device="AIO"),
                new_layer("Color Forge card","#df79ff",label="RX 9070 XT",x=67,y=18,w=31,h=74,effect="Rainbow",source="Gigabyte RGB",device="GPU")]
    if name=="Music studio":
        return [new_layer("Text","#f5f1ff",label="DFUSE / MUSIC",x=5,y=2,w=90,h=16),
                new_layer("Spectrum",x=4,y=21,w=92,h=61,audio=True,effect="Gradient"),
                new_layer("RGB strip",x=4,y=86,w=92,h=9,effect="Chase",audio=True)]
    return [new_layer("Text","#f5f1ff",label="D F U S E",x=5,y=2,w=90,h=15),
            new_layer("Gauge",label="CPU",x=2,y=19,w=31,h=76,metric="cpu_temp"),
            new_layer("Gauge","#4bc6ff",label="GPU",x=34.5,y=19,w=31,h=76,metric="gpu_temp"),
            new_layer("Gauge",label="MEMORY",x=67,y=19,w=31,h=76,metric="ram")]


class LayerMedia:
    """Owns file handles, keeps transparency on PNG/GIF and reuses video decoder."""
    def __init__(self):self.sources={};self.errors={}

    def frames(self,layers):
        paths={l["path"] for l in layers if l["kind"]=="Media" and l["visible"] and l["path"]}
        for p in set(self.sources)-paths:self.sources.pop(p).close()
        for p in set(self.errors)-paths:self.errors.pop(p,None)
        result={}
        for p in paths:
            if p in self.errors:continue
            try:
                if p not in self.sources:
                    if Path(p).suffix.lower() in (".mp4",".mkv",".mov",".webm",".avi"):
                        from .themes import Media
                        self.sources[p]=Media(media_path(p))
                    else:self.sources[p]=_ImageSource(media_path(p))
                result[p]=self.sources[p].frame()
            except Exception as exc:
                self.errors[p]=str(exc)
                if p in self.sources:self.sources.pop(p).close()
        return result

    def close(self):
        for s in self.sources.values():s.close()
        self.sources.clear();self.errors.clear()


class _ImageSource:
    def __init__(self,path):
        self.image=Image.open(path);self.start=time.monotonic();self.idx=-1;self.last=None
        try:
            self.durations=[]
            for i in range(getattr(self.image,"n_frames",1)):
                self.image.seek(i);self.durations.append(max(20,self.image.info.get("duration",100)))
            self.image.seek(0)
        except Exception:self.image.close();raise

    def frame(self):
        t=(time.monotonic()-self.start)*1000%sum(self.durations);i=0
        for i,v in enumerate(self.durations):
            if t<v:break
            t-=v
        if self.idx!=i:self.image.seek(i);self.last=self.image.convert("RGBA");self.idx=i
        return self.last

    def close(self):self.image.close()


def _effect(layer,t,pos=0,level=0):
    rgb=tuple(int(layer["color"][i:i+2],16)/255 for i in (1,3,5))
    hue,sat,val=colorsys.rgb_to_hsv(*rgb);e=layer["effect"]
    if e=="Rainbow":hue=(pos+t*.12)%1;sat=.8;val=1
    elif e=="Gradient":hue=(hue+.15*math.sin(pos*math.pi+t))%1
    elif e=="Chase":val*=.25+.75*max(0,math.cos(pos*12-t*5))
    elif e=="Pulse":val*=.45+.55*(1+math.sin(t*3))/2
    return tuple(round(255*c) for c in colorsys.hsv_to_rgb(hue,sat,val))+(255,)


def _metric(metrics,key):
    try:v=float(metrics[key]);return v if math.isfinite(v) else None
    except (KeyError,TypeError,ValueError):return None


def metric_text(key,value,estimated=False):
    if value is None:return "—"
    if key in ("fps","fps_low"):return f"{value:.0f}"
    if key=="host_ping" and value==0:return "<1 ms"
    if key in ("frame_ms","host_ping"):return ("~" if key=="frame_ms" and estimated else "")+f"{value:.1f} ms"
    if key.endswith("_power"):return f"{value:.0f} W"
    if key=="gpu_clock":return f"{value:.0f} MHz"
    if key=="gpu_fan":return f"{value:.0f} RPM"
    if key.endswith("temp") or key=="gpu_hotspot":return f"{value:.0f}°C"
    return f"{value:.0f}%"


@lru_cache(maxsize=192)
def _layer_font(family,size,bold):
    from .themes import _font
    if family=="Default":return _font(size,bold)
    windows=Path(os.environ.get("WINDIR","C:/Windows"))/"Fonts"
    names={"Sans":("arialbd.ttf" if bold else "arial.ttf","DejaVuSans"),
           "Mono":("consolab.ttf" if bold else "consola.ttf","DejaVuSansMono"),
           "Serif":("timesbd.ttf" if bold else "times.ttf","DejaVuSerif")}
    win,linux=names[family];linux+=("-Bold" if bold else "")+".ttf"
    for p in (windows/win,Path("/usr/share/fonts/truetype/dejavu")/linux,linux):
        try:return ImageFont.truetype(str(p),size)
        except OSError:pass
    return _font(size,bold)

def _tile(layer,size,samples,level,metrics,media_frames,t,font_file="",accent_color="#d88cff"):
    from .themes import _fit_font
    w,h=size;im=Image.new("RGBA",size);d=ImageDraw.Draw(im);kind=layer["kind"];col=_effect(layer,t,level=level)
    def label(s,x,y,fs,color="#f4f0ff",bold=False,maxw=None):
        size=max(8,int(fs*layer.get("font_scale",100)/100));limit=maxw or w*.9
        family=layer.get("font","Default");selected=layer.get("font_file") or (font_file if family=="Default" else "")
        font=load_font(selected,size) or _layer_font(family,size,bold)
        while size>8 and d.textlength(s,font=font)>limit:
            size-=max(1,size//12);font=load_font(selected,size) or _layer_font(family,size,bold)
        d.text((x,y),s,font=font,fill=color,anchor="mm")
    if kind=="Text":label(layer["label"],w/2,h/2,h*.70,col,True)
    elif kind=="Solid":d.rectangle((0,0,w,h),fill=col)
    elif kind=="Clock":label(time.strftime("%I:%M"),w/2,h*.4,h*.48,col,True);label(time.strftime("%a, %b %d"),w/2,h*.78,h*.20)
    elif kind=="Backdrop":
        # Original abstract fallback when the user has not selected a wallpaper.
        for y in range(h):
            a=y/max(1,h-1)
            d.line((0,y,w,y),fill=(int(9+10*a),int(13+14*a),int(27+22*a),255))
        for j in range(5):
            left=round(w*(.13+j*.25)); span=round(w*.55)
            d.line((left-span,h,left+span,0),fill=(27+j*4,35+j*4,63+j*5,255),width=max(1,round(w*.002)))
        d.line((0,h*.62,w,h*.62),fill=(42,57,84,255),width=max(1,round(h*.003)))
    elif kind=="Inline metric":
        key=layer["metric"];value=_metric(metrics,key)
        radius=max(1,round(min(w,h)*.18))
        d.rounded_rectangle((0,0,w-1,h-1),radius=radius,fill=(6,10,20,212))
        label(layer["label"].upper()+"  "+(metric_text(key,value,metrics.get("frame_ms_estimated",False))),
              w/2,h/2,h*.49,col,True,maxw=w*.93)
    elif kind=="Temperature history":
        # Plot the recorded samples on a fixed 0–120 °C axis; no fabricated line.
        history=metrics.get("history",{})
        count=max(2,min(240,int(metrics.get("history_capacity",60))))
        left,right=w*.035,w*.965;top,bottom=h*.10,h*.88
        for v in range(0,121,20):
            y=bottom-v/120*(bottom-top)
            d.line((left,y,right,y),fill=(29,47,63,255),width=max(1,round(h*.003)))
        thickness=max(1,round(h*.014))
        for key,color in (("cpu_temp",col),("gpu_temp",tuple(int(accent_color[i:i+2],16) for i in (1,3,5))+(255,))):
            values=history.get(key,[])[-count:]
            points=[]
            for i,val in enumerate(values):
                try:n=float(val)
                except (TypeError,ValueError):n=float("nan")
                if not math.isfinite(n) or n<=0:
                    if len(points)>1:d.line(points,fill=color,width=thickness,joint="curve")
                    points=[];continue
                x=right-(len(values)-1-i)/(count-1)*(right-left)
                y=bottom-min(120,n)/120*(bottom-top)
                points.append((x,y))
                r=max(1,thickness//2);d.ellipse((x-r,y-r,x+r,y+r),fill=color)
            if len(points)>1:d.line(points,fill=color,width=thickness,joint="curve")
        if not any(v is not None for k in ("cpu_temp","gpu_temp") for v in history.get(k,[])):
            label("Waiting for sensor history",w/2,h/2,h*.10,"#93a9ba")
    elif kind=="Audio ribbon":
        # Mirror real per-window waveform RMS about the center, with rounded caps.
        wave=np.nan_to_num(np.asarray(samples,dtype=float).reshape(-1),nan=0,posinf=0,neginf=0)
        if wave.size<2:wave=np.zeros(2)
        wave=np.clip(wave,-1,1)
        n=min(50,max(8,w//12))
        # Interpolate a measured waveform to enough samples for each envelope bar.
        vals=np.interp(np.linspace(0,len(wave)-1,n*16),np.arange(len(wave)),wave)
        env=np.sqrt(np.mean(vals.reshape(n,16)**2,axis=1))
        cy=h*.52;spacing=w/n
        primary=tuple(int(layer["color"][i:i+2],16) for i in (1,3,5))
        secondary=tuple(int(accent_color[i:i+2],16) for i in (1,3,5))
        def mix(pos):return tuple(round(a+(b-a)*pos) for a,b in zip(primary,secondary))+(255,)
        for j,amp in enumerate(env):
            x=(j+.5)*spacing
            half=max(1,min(h*.45,float(amp)*h*.72))
            halfw=max(1,spacing*.29)
            d.rounded_rectangle((int(x-halfw),int(cy-half),int(x+halfw),int(cy+half)),
                                radius=max(1,int(min(halfw,half))),fill=mix(j/max(1,n-1)))
        # Overlay a thin, smoothed copy of the actual playback waveform.
        trace=np.interp(np.linspace(0,len(wave)-1,max(2,w)),np.arange(len(wave)),wave)
        kernel=max(1,min(25,w//30))
        if kernel>1:trace=np.convolve(trace,np.ones(kernel)/kernel,mode="same")
        for j in range(1,len(trace)):
            d.line((j-1,cy-float(trace[j-1])*h*.36,j,cy-float(trace[j])*h*.36),
                   fill=mix(j/max(1,w-1)),width=max(1,round(h*.009)))
    elif kind=="Metric":
        key=layer["metric"];value=_metric(metrics,key)
        radius=max(2,round(min(w,h)*.09))
        d.rounded_rectangle((0,0,w-1,h-1),radius=radius,fill=(17,24,39,235),outline=(53,62,83,255),width=max(1,round(h*.012)))
        d.rounded_rectangle((w*.05,h*.08,w*.95,h*.115),radius=max(1,int(h*.02)),fill=col)
        label(layer["label"].upper(),w/2,h*.30,h*.17,"#b5c1d5",maxw=w*.88)
        label(metric_text(key,value,metrics.get("frame_ms_estimated",False)),w/2,h*.58,h*.36,"#f7f8ff",True,maxw=w*.88)
        track=(w*.1,h*.83,w*.9,h*.90)
        if key in ("cpu","gpu","ram","vram","cpu_temp","gpu_temp","gpu_hotspot"):
            d.rounded_rectangle(track,radius=max(1,int(h*.025)),fill="#333d52")
        if value is not None and value>0 and key in ("cpu","gpu","ram","vram","cpu_temp","gpu_temp","gpu_hotspot"):
            d.rounded_rectangle((track[0],track[1],track[0]+(track[2]-track[0])*min(1,max(0,value/100)),track[3]),radius=max(1,int(h*.025)),fill=col)
    elif kind=="Gauge":
        key=layer["metric"];usage=_metric(metrics,key.replace("_temp","")) if key in ("cpu","gpu","ram","vram","cpu_temp","gpu_temp") else None;value=_metric(metrics,key);r=min(w*.37,h*.30);cx=w/2;cy=h*.49;stroke=max(1,round(r*.13));box=(cx-r,cy-r,cx+r,cy+r)
        d.ellipse(box,outline="#343044",width=stroke)
        if usage is not None and usage>0:d.arc(box,-90,-90+360*min(100,usage)/100,fill=col,width=stroke)
        label(layer["label"],cx,h*.09,h*.085);label(metric_text(key,value,metrics.get("frame_ms_estimated",False)),cx,cy,r*.50,"#f5f1ff",True,maxw=r*1.65);label("Usage -" if usage is None else f"{usage:.0f}% usage",cx,h*.91,h*.08)
    elif kind in ("Wave","Spectrum"):
        wave=np.nan_to_num(np.asarray(samples,dtype=float).reshape(-1),nan=0,posinf=0,neginf=0)
        if wave.size<2:wave=np.zeros(2)
        wave=np.clip(wave,-1,1)
        if kind=="Wave":
            vals=np.interp(np.linspace(0,len(wave)-1,max(2,w)),np.arange(len(wave)),wave)
            d.line([(i,h*.5+float(v)*h*.45) for i,v in enumerate(vals)],fill=col,width=max(1,round(h*.03)))
        else:
            mag=np.abs(np.fft.rfft(wave*np.hanning(len(wave))))*2/len(wave);n=min(32,max(1,len(mag)-1));edges=np.linspace(1,len(mag),n+1,dtype=int)
            for j,(lo,hi) in enumerate(zip(edges,edges[1:])):
                amp=min(1,float(np.max(mag[lo:hi],initial=0))*6);left=round(j*w/n);right=max(left,round((j+.75)*w/n)-1);bottom=h-1;top=max(0,bottom-max(1,round(amp*h*.94)));d.rectangle((left,top,right,bottom),fill=_effect(layer,t,j/max(1,n-1),level))
    elif kind=="RGB strip":
        n=min(48,max(1,w//6));
        for j in range(n):
            x=round(j*w/n);right=max(x,round((j+.8)*w/n)-1);d.rounded_rectangle((x,0,right,h-1),radius=max(0,min(4,(right-x)//2)),fill=_effect(layer,t,j/max(1,n-1),level))
    elif kind=="Color Forge card":
        radius=max(1,round(min(w,h)*.06));d.rounded_rectangle((0,0,w-1,h-1),radius=radius,fill="#171624",outline="#39334a",width=max(1,round(h*.007)))
        n=36
        for j in range(n):d.rectangle((round(j*w/n),0,max(round(j*w/n),round((j+1)*w/n)-1),max(1,round(h*.035))),fill=_effect(layer,t,j/n,level))
        label(layer["label"],w/2,h*.17,h*.09,"#f5f1ff",True);label(layer["source"],w/2,h*.28,h*.065,"#c4bcd4")
        def fan(cx,cy,r):
            if r<3:return
            box=(cx-r,cy-r,cx+r,cy+r);stroke=max(1,round(r*.17));d.ellipse(box,fill="#0c0b16")
            for j in range(24):d.arc(box,j*15,j*15+13,fill=_effect(layer,t,j/24,level),width=stroke)
            for j in range(5):
                a=j*72+t*16;d.pieslice((cx-r*.74,cy-r*.74,cx+r*.74,cy+r*.74),a,a+38,fill="#353347")
            rr=r*.23;d.ellipse((cx-rr,cy-rr,cx+rr,cy+rr),fill=col)
        count={"Fans":2,"AIO":1,"GPU":3,"Other":1}[layer["device"]];r=min(w/(count*2.6),h*.18)
        for j in range(count):fan(w/2+(j-(count-1)/2)*r*2.3,h*.52,r)
        for j in range(28):
            x=w*.10+j*w*.8/28;right=x+w*.8/28*.75;d.rectangle((x,h*.76,right,h*.80),fill=_effect(layer,t,j/28,level))
        label(layer["effect"].upper()+(" / AUDIO" if layer["audio"] else ""),w/2,h*.91,h*.065,"#e8e0f4",True)
    elif kind=="Reactor metric":
        from .reactor import telemetry
        im=telemetry(size,layer,metrics)
    elif kind=="Reactor energy":
        from .reactor import energy
        im=energy(size,t,layer["color"],accent_color,metrics)
    elif kind in ("Neon rain", "Arc reactor"):
        from .animations import draw_animation
        im=draw_animation(kind,size,t,layer["color"],accent_color,metrics)
    elif kind=="Media":
        frame=media_frames.get(layer["path"])
        if frame is None:label("Media unavailable",w/2,h/2,min(h*.14,w*.10),"#c4bcd4")
        else:
            im=cached_fit_media(frame,size,layer["fit"],(layer.get("focus_x",50)/100,layer.get("focus_y",50)/100))
    opacity=layer["opacity"]/100
    if layer["audio"]:opacity*=.68+.32*max(0,min(1,level))
    if opacity<1:im.putalpha(im.getchannel("A").point(lambda x:round(x*opacity)))
    return im


def render_layers(img,layers,samples,level,metrics,media_frames=None,animation_time=None,*,font_file="",accent_color="#4bc6ff"):
    t=time.monotonic() if animation_time is None else animation_time
    out=img.convert("RGBA");w,h=out.size
    for l in layers:
        if not l["visible"]:continue
        l=responsive_layer(l,w,h)
        x=min(w-1,round(w*l["x"]/100));y=min(h-1,round(h*l["y"]/100))
        tw=max(1,min(w-x,round(w*l["w"]/100)));th=max(1,min(h-y,round(h*l["h"]/100)))
        out.alpha_composite(_tile(l,(tw,th),samples,level,metrics,media_frames or {},t,font_file,accent_color),(x,y))
    return out.convert("RGB")


def responsive_layer(layer, width, height):
    """Arrange only explicitly marked artwork overlays for narrow panels."""
    role=layer.get("layout_role","")
    if not role or width / height >= 1.5:
        return layer
    if role.startswith("gaming_"):
        if role=="gaming_title":box=(4,1,92,8)
        elif role=="gaming_accent":box=(4,98,92,1)
        else:
            index=GAMING_NARROW_KEYS.index(role[7:]);col=index%2;row=index//2
            box=(3+col*48,10+row*14.5,46,13.5)
        return dict(layer,x=box[0],y=box[1],w=box[2],h=box[3])
    if role.startswith("reactor_"):
        if role=="reactor_art":
            box=(0,0,100,53)
        elif role=="reactor_title":
            box=(6,53,88,8)
        else:
            index={"reactor_cpu":0,"reactor_gpu":1,"reactor_ram":2}[role]
            box=(6,62+index*12,88,11)
        if role=="reactor_art" and layer["kind"]=="Media":
            return dict(layer,x=box[0],y=box[1],w=box[2],h=box[3],fit="cover")
        return dict(layer,x=box[0],y=box[1],w=box[2],h=box[3])
    if role == "title":
        box=(5,3,90,12)
    elif role == "accent":
        box=(4,97,92,2)
    else:
        index={"cpu":0,"gpu":1,"ram":2}[role]
        box=(8,51+index*15,84,13)
    return dict(layer, x=box[0],y=box[1],w=box[2],h=box[3])
