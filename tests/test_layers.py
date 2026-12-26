import math
import tempfile
import unittest
from pathlib import Path
from PIL import Image,ImageChops
from screen_forge.layers import LayerMedia,KINDS,new_layer,preset,validate_layer
from screen_forge.themes import Theme,render


class LayersTests(unittest.TestCase):
    def test_presets_native_and_rotated(self):
        for name in ("DFUSE gauges","Color Forge cards","Music studio"):
            for angle in (0,90,180,270):
                t=Theme(mode="Custom",layers=preset(name),rotation=angle)
                frame=render(t,metrics={"cpu_temp":64,"gpu_temp":39,"cpu":8,"gpu":4,"ram":39},size=(1280,480),animation_time=1)
                self.assertEqual(frame.size,(1280,480));self.assertEqual(frame.mode,"RGB")

    def test_rotation_actual_pixels(self):
        t=Theme(mode="Custom",layers=preset("Color Forge cards"))
        a=render(t,size=(1280,480),animation_time=1)
        t.rotation=180
        b=render(t,size=(1280,480),animation_time=1)
        self.assertIsNone(ImageChops.difference(a,b.rotate(180)).getbbox())

    def test_color_forge_animation_local(self):
        t=Theme(mode="Custom",layers=preset("Color Forge cards"))
        self.assertNotEqual(render(t,animation_time=0).tobytes(),render(t,animation_time=1).tobytes())

    def test_every_layer_audio_reactivity(self):
        source=Image.new("RGBA",(32,32),"red")
        for kind in KINDS:
            with self.subTest(kind=kind):
                l=new_layer(kind,"#fa80ff",audio=True,path="sample.png",label="Sample")
                t=Theme(mode="Custom",layers=[l])
                if kind=="Spectrum":samples=[math.sin(i*.2) for i in range(320)]
                else:samples=[.3]*320
                a=render(t,samples,0,layer_frames={"sample.png":source},animation_time=1)
                b=render(t,samples,1,layer_frames={"sample.png":source},animation_time=1)
                self.assertNotEqual(a.tobytes(),b.tobytes())

    def test_transparent_media_and_order(self):
        l=new_layer("Solid","#ff0000",x=0,y=0,w=100,h=100)
        m=new_layer("Media",path="transparent.png",x=0,y=0,w=100,h=100,fit="cover")
        frame=Image.new("RGBA",(32,24),(0,255,0,0));frame.putpixel((16,12),(0,255,0,255))
        t=Theme(mode="Custom",layers=[l,m]);im=render(t,size=(32,24),layer_frames={"transparent.png":frame})
        self.assertEqual(im.getpixel((0,0)),(255,0,0));self.assertEqual(im.getpixel((16,12)),(0,255,0))
        t.layers.reverse();self.assertEqual(render(t,size=(32,24),layer_frames={"transparent.png":frame}).getpixel((16,12)),(255,0,0))

    def test_roundtrip_old_and_new(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"theme.json";t=Theme(mode="Custom",layers=preset("Music studio"));t.save(p);self.assertEqual(Theme.load(p),t)
            p.write_text('{"mode":"Gauges"}');self.assertEqual(Theme.load(p).layers,[])

    def test_media_cache(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"image.png";Image.new("RGBA",(8,8),(10,20,30,0)).save(p)
            cache=LayerMedia()
            try:
                layer=new_layer("Media",path=str(p));frame=cache.frames([layer])[str(p)];self.assertEqual(frame.getpixel((0,0))[3],0)
                self.assertEqual(cache.frames([]),{});self.assertEqual(cache.sources,{})
            finally:cache.close()

    def test_bounds(self):
        l=validate_layer(dict(kind="Text",x=99,y=99,w=35,h=40));self.assertEqual((l["x"],l["y"]),(65,60))
        with self.assertRaises(ValueError):validate_layer(dict(kind="Gauge",x=float("nan")))


if __name__=="__main__":unittest.main()
