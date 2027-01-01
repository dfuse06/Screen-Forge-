"""Time-based transparent effects using the existing Pillow compositor."""
import math
import random
from functools import lru_cache
from PIL import Image, ImageDraw


def _rgb(color):
    return tuple(int(color[i:i+2],16) for i in (1,3,5))


def _load(metrics):
    try:
        value=float(metrics.get("gpu"))
        return max(0.,min(1.,value/100)) if math.isfinite(value) else 0.
    except (TypeError,ValueError):
        return 0.


@lru_cache(maxsize=1)
def _drops():
    rng=random.Random(9070)
    return tuple((rng.random(),rng.random(),rng.uniform(.25,.65),
                  rng.uniform(.025,.085),rng.random()) for _ in range(110))


def draw_animation(kind,size,t,primary,secondary,metrics):
    w,h=size
    im=Image.new("RGBA",size)
    d=ImageDraw.Draw(im)
    p,q=_rgb(primary),_rgb(secondary)
    scale=min(w,h)
    if kind=="Neon rain":
        for x0,y0,speed,length,tint in _drops():
            y=((y0+t*speed)%1.15-.1)*h
            x=((x0+(y/h)*.065)%1)*w
            dy=length*scale
            color=p if tint<.65 else q
            d.line((x,y,x-dy*.25,y-dy),fill=(*color,round(45+90*tint)),
                   width=max(1,round(scale*.002)))
            if tint>.82:
                d.point((x,y),fill=(*color,220))
    else:
        load=_load(metrics)
        # Center the core above the responsive cards on tall screens.
        cx=w*(.50 if w/h<1.5 else .48)
        cy=h*(.32 if w/h<1.5 else .52)
        radius=min(w*.40,h*(.25 if w/h<1.5 else .44))
        pulse=.5+.5*math.sin(t*2.5)
        def box(r):
            return (cx-r,cy-r,cx+r,cy+r)
        for j in range(6):
            r=radius*(.36+j*.125)
            d.ellipse(box(r),outline=(*p,32+j*9),width=max(1,round(scale*.003)))
        for j in range(3):
            r=radius*(.55+j*.20)
            direction=1 if j%2 else -1
            # Keep angle continuous even when utilization readings change.
            start=(t*(35+j*16)*direction)%360
            for k in range(4):
                a=start+k*90
                color=p if j%2==0 else q
                d.arc(box(r),a,a+25+load*42,fill=(*color,160+round(95*load)),
                      width=max(1,round(scale*(.008+j*.002))))
        for k in range(48):
            a=math.tau*k/48
            r1=radius*(1.07 if k%4==0 else 1.12)
            r2=radius*1.18
            d.line((cx+r1*math.cos(a),cy+r1*math.sin(a),
                    cx+r2*math.cos(a),cy+r2*math.sin(a)),fill=(*q,130),
                   width=max(1,round(scale*.003)))
        for j in range(9,0,-1):
            r=radius*j/25
            alpha=round(18+(9-j)*13+load*35+pulse*12)
            d.ellipse(box(r),fill=(*p,alpha))
        d.ellipse(box(radius*.10),fill=(220,242,255,220+round(35*pulse)))
    return im
