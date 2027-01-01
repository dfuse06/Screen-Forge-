"""Cinematic effects registered against the bundled Crimson Engine Core artwork."""
import math
import random
from functools import lru_cache
from PIL import Image, ImageDraw, ImageFilter
from .animations import _rgb, _load

# Normalized position and extent measured from the existing 2048x768 illustration.
ASPECT=2048/768
CENTER=(.267,.467)


def geometry(size):
    w,h=size
    # Match the cover crop used by the factory media layer, including portrait.
    sw,sh=2048.,768.
    scale=max(w/sw,h/sh)
    cw,ch=w/scale,h/scale
    left=max(0,min(sw-cw,.27*sw-cw/2))
    top=max(0,min(sh-ch,.47*sh-ch/2))
    return ((CENTER[0]*sw-left)*scale,(CENTER[1]*sh-top)*scale,scale)


@lru_cache(maxsize=1)
def seeds():
    r=random.Random(9800)
    return tuple((r.random(),r.random(),r.uniform(.7,1.6),r.random()) for _ in range(72))


def energy(size,t,primary,secondary,metrics):
    w,h=size
    cx,cy,s=geometry(size)
    p,q=_rgb(primary),_rgb(secondary)
    load=_load(metrics)
    pulse=.5+.5*math.sin(t*2.8)
    im=Image.new("RGBA",size)
    d=ImageDraw.Draw(im)
    # Draw a small glow field and upscale, keeping the expensive blur off native pixels.
    gs=min(1.,320/max(w,h))
    glow=Image.new("RGBA",(max(1,round(w*gs)),max(1,round(h*gs))))
    gd=ImageDraw.Draw(glow)
    def gr(r):return ((cx-r*s)*gs,(cy-r*s)*gs,(cx+r*s)*gs,(cy+r*s)*gs)
    if s*gs>.01:
        gd.ellipse(gr(82+18*pulse+20*load),fill=(*p,round(54+58*pulse+55*load)))
        gd.ellipse(gr(30+8*pulse),fill=(*q,round(100+70*pulse)))
        glow=glow.filter(ImageFilter.GaussianBlur(max(1,round(18*s*gs)))).resize(size,Image.Resampling.BILINEAR)
        im.alpha_composite(glow)
    # Bright traveling segments sit directly on the illustrated inner and outer coils.
    for radius,rate,n in ((96,69,3),(185,-42,4)):
        r=radius*s
        box=(cx-r,cy-r,cx+r,cy+r)
        for k in range(n):
            a=(t*rate+k*360/n)%360
            length=16+load*22
            d.arc(box,a,a+length,fill=(*p,160),width=max(1,round(8*s)))
            d.arc(box,a+3,a+length-3,fill=(*q,220),width=max(1,round(3*s)))
            d.arc(box,a+length-7,a+length-3,fill=(255,247,217,255),width=max(1,round(3*s)))
    # Coherent branching plasma filaments, confined to the actual illustrated core.
    for j in range(5):
        phase=t*(.8+j*.11)+j*math.tau/5
        pts=[]
        for k in range(13):
            u=k/12
            r=(15+u*75)*s
            a=phase+.27*math.sin(u*17-t*3+j)+.10*math.sin(u*38+t*5)
            pts.append((cx+r*math.cos(a),cy+r*math.sin(a)))
        d.line(pts,fill=(*p,round(95+95*load)),width=max(1,round(4*s)))
        d.line(pts,fill=(*q,round(135+85*pulse)),width=max(1,round(1.5*s)))
    # Sparks leave the reactor, some flowing along the horizontal conduit.
    for i,(a0,b0,v,brightness) in enumerate(seeds()):
        age=(t*v*.42+b0)%1
        if i<42:
            a=a0*math.tau+age*.30
            r=(72+age*390)*s
            x,y=cx+r*math.cos(a),cy+r*math.sin(a)
            dx,dy=math.cos(a),math.sin(a)
        else:
            direction=1 if i%2 else -1
            x=cx+direction*(110+age*1050)*s
            y=cy+(a0-.5)*15*s
            dx,dy=direction,0
        alpha=round((1-age)*(.65+.35*load)*(85+170*brightness))
        tail=(4+brightness*19)*s
        d.line((x-dx*tail,y-dy*tail,x,y),fill=(*q,alpha),width=max(1,round(s*1.4)))
        if brightness>.72:
            rr=max(.7,1.5*s)
            d.ellipse((x-rr,y-rr,x+rr,y+rr),fill=(255,238,198,alpha))
    return im


def telemetry(size,layer,metrics):
    from .layers import _metric,_layer_font
    w,h=size
    im=Image.new("RGBA",size)
    d=ImageDraw.Draw(im)
    color=_rgb(layer["color"])
    key=layer["metric"]
    value=_metric(metrics,key)
    utilization=_metric(metrics,key.replace("_temp",""))
    if key=="ram":utilization=value
    pad=max(2,round(w*.04))
    line=max(1,round(h*.018))
    # Thin instrument rail and subtle translucent dark scrim, not boxed cards.
    d.rectangle((0,0,w-1,h-1),fill=(9,5,4,169))
    d.line((0,0,0,h-1),fill=(*color,230),width=max(line,2))
    def text(x,y,s,fs,fill,bold=False,anchor="lm",limit=None):
        n=max(8,round(fs))
        font=_layer_font("Mono",n,bold)
        while n>8 and d.textlength(s,font=font)>(limit or w-pad*2):
            n-=1;font=_layer_font("Mono",n,bold)
        d.text((x,y),s,font=font,fill=fill,anchor=anchor)
    text(pad,h*.20,layer["label"].upper(),h*.20,(255,197,161,245),limit=w*.60)
    suffix="°C" if key.endswith("_temp") else "%"
    text(pad,h*.57,"--" if value is None else f"{value:.0f}{suffix}",h*.50,(255,246,226,255),True,limit=w*.60)
    if key.endswith("_temp"):
        text(w-pad,h*.57,"--" if utilization is None else f"{utilization:.0f}% LOAD",h*.17,(*color,255),anchor="rm",limit=w*.35)
    # Real load on a segmented rail.
    n=24;y0=h*.86;y1=h*.94
    for i in range(n):
        x0=pad+i*(w-pad*2)/n;x1=x0+(w-pad*2)/n*.72
        enabled=utilization is not None and (i+.5)/n<=utilization/100
        d.rectangle((x0,y0,x1,y1),fill=(*color,245) if enabled else (92,56,46,155))
    return im
