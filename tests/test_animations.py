import tempfile
import unittest
from pathlib import Path
from PIL import ImageChops
from screen_forge.factory import create_factory
from screen_forge.layers import LayerMedia
from screen_forge.themes import Theme, render
from screen_forge.animations import draw_animation


class AnimationTests(unittest.TestCase):
    def test_frames_and_roundtrip(self):
        for name in ("Neon R34 Animated","Arc Reactor"):
            t=create_factory(name)
            media=LayerMedia()
            try:
                frames=media.frames(t.layers)
                self.assertFalse(media.errors)
                for size in ((1280,480),(480,1280),(320,240)):
                    for rotation in (0,90):
                        t.rotation=rotation
                        a=render(t,size=size,layer_frames=frames,animation_time=1)
                        b=render(t,size=size,layer_frames=frames,animation_time=1.5)
                        self.assertEqual(a.size,size)
                        self.assertIsNotNone(ImageChops.difference(a,b).getbbox())
                with tempfile.TemporaryDirectory() as tmp:
                    p=Path(tmp)/"theme.json"
                    t.save(p)
                    self.assertEqual(Theme.load(p),t)
            finally:
                media.close()

    def test_startup_preserves_wallpaper(self):
        from screen_forge.session import Session
        theme=create_factory("Neon R34 Animated")
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"session.json"
            Session(path).save(theme,"0416:5302",True,False)
            restored=Session(path).load()
            self.assertEqual(restored.layers[0]["path"],theme.layers[0]["path"])

    def test_reactor_tracks_load(self):
        args=("Arc reactor",(640,480),1.5,"#38dfff","#906bff")
        self.assertNotEqual(draw_animation(*args,{"gpu":0}).tobytes(),
                            draw_animation(*args,{"gpu":100}).tobytes())
        self.assertEqual(draw_animation(*args,{"gpu":None}).size,(640,480))

    def test_deterministic_rain(self):
        args=("Neon rain",(640,480),2.0,"#38dfff","#906bff",{})
        self.assertEqual(draw_animation(*args).tobytes(),draw_animation(*args).tobytes())
