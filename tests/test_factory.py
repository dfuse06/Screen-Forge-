import unittest
import tempfile
import math
from pathlib import Path
from PIL import Image,ImageChops
from screen_forge.factory import FACTORY,THEME_CATEGORIES,factory_themes,create_factory,set_wallpaper,recolor
from screen_forge.themes import Theme,render

class FactoryTests(unittest.TestCase):
    def test_gallery_categories(self):
        self.assertEqual(factory_themes(),FACTORY)
        grouped=[]
        for category in THEME_CATEGORIES:
            themes=factory_themes(category)
            self.assertTrue(themes,category)
            self.assertTrue(all(theme.category==category for theme in themes))
            grouped.extend(theme.name for theme in themes)
        self.assertCountEqual(grouped,[theme.name for theme in FACTORY])
        self.assertEqual(len(set(grouped)),len(grouped))
        self.assertIn("Gaming Dashboard",[theme.name for theme in factory_themes("Gaming")])
        self.assertIn("Neon R34 Animated",[theme.name for theme in factory_themes("Automotive")])
        self.assertEqual(factory_themes("Not a category"),())

    def test_all_presets(self):
        sample={"cpu":16,"gpu":24,"ram":34,"cpu_temp":58,"gpu_temp":41}
        for spec in FACTORY:
            with self.subTest(theme=spec.name):
                t=create_factory(spec.name,Theme(rotation=180,cpu_temp_source="my sensor",fps=15,brightness=90))
                self.assertEqual((t.rotation,t.cpu_temp_source,t.fps,t.brightness),(180,"my sensor",15,90))
                for angle in (0,90,180,270):
                    t.rotation=angle
                    a=render(t,metrics=sample,size=(1280,480),animation_time=1)
                    self.assertEqual(a.size,(1280,480))
                    self.assertGreater(len(a.getcolors(1280*480)),5)
                with tempfile.TemporaryDirectory() as tmp:
                    p=Path(tmp)/"test.json";t.save(p);self.assertEqual(Theme.load(p),t)
    def test_live_readings(self):
        for name in ("Performance Rings","Custom Wallpaper","Minimal Clock","Ice Dashboard","Crimson Pulse"):
            t=create_factory(name)
            a=render(t,metrics={"cpu_temp":40,"gpu_temp":40,"ram":30},animation_time=0)
            b=render(t,metrics={"cpu_temp":65,"gpu_temp":48,"ram":45},animation_time=0)
            self.assertIsNotNone(ImageChops.difference(a,b).getbbox(),name)
    def test_audio_reaction_all_themes(self):
        wave=[math.sin(i*.1)*.4 for i in range(320)]
        for spec in FACTORY:
            t=create_factory(spec.name)
            a=render(t,wave,0,animation_time=1)
            b=render(t,wave,.65,animation_time=1)
            self.assertNotEqual(a.tobytes(),b.tobytes(),spec.name)
    def test_wallpaper(self):
        for spec in FACTORY:
            t=create_factory(spec.name)
            set_wallpaper(t,"one.png");set_wallpaper(t,"two.png")
            self.assertEqual(t.layers[0]["path"],"two.png")
            self.assertEqual(sum(l["kind"]=="Media" for l in t.layers),1)
            self.assertFalse(any(l["kind"]=="Backdrop" for l in t.layers))
            a=render(t,layer_frames={"two.png":Image.new("RGB",(100,100),"red")},animation_time=1)
            self.assertEqual(a.getpixel((0,0)),(255,0,0))
    def test_independent_and_palette(self):
        a=create_factory("Performance Rings");b=create_factory("Performance Rings")
        recolor(a,a.primary,"#ff0000")
        self.assertEqual(a.layers[1]["color"],"#ff0000")
        self.assertNotEqual(b.layers[1]["color"],"#ff0000")
    def test_font_preferences(self):
        t=create_factory("Performance Rings")
        t.layers[0]["font"]="Mono";t.layers[0]["font_scale"]=120
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"test.json";t.save(p);a=Theme.load(p)
            self.assertEqual(a.layers[0]["font"],"Mono")
            self.assertEqual(a.layers[0]["font_scale"],120)
            self.assertEqual(render(a).size,(1280,480))
