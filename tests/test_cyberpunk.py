import math
import tempfile
import unittest
from pathlib import Path
from PIL import ImageChops
from screen_forge.history import SensorHistory
from screen_forge.factory import create_factory, set_wallpaper
from screen_forge.layers import LayerMedia
from screen_forge.themes import Theme, render

class CyberpunkTests(unittest.TestCase):
    def test_real_values_and_gaps(self):
        h=SensorHistory(capacity=4)
        h.sample({"cpu_temp":52,"gpu_temp":38},now=0)
        h.sample({"cpu_temp":99},now=.5)
        self.assertEqual(h.snapshot()["cpu_temp"],[52])
        h.sample({"cpu_temp":60,"gpu_temp":None},now=3)
        self.assertEqual(h.snapshot()["cpu_temp"],[52,None,None,60])
        self.assertEqual(h.snapshot()["gpu_temp"],[38,None,None,None])
        h.sample({"cpu_temp":0,"gpu_temp":float("nan")},now=4)
        self.assertEqual(h.snapshot()["cpu_temp"],[None,None,60,None])
        self.assertEqual(len(h.snapshot()["gpu_temp"]),4)
        h.reset()
        self.assertEqual(h.snapshot()["cpu_temp"],[])

    def test_history_graph_reacts_to_measurements(self):
        t=create_factory("Cyberpunk")
        a=render(t,metrics={"cpu_temp":50,"gpu_temp":40,"history":{"cpu_temp":[50,54,49],"gpu_temp":[40,42,39]}})
        b=render(t,metrics={"cpu_temp":50,"gpu_temp":40,"history":{"cpu_temp":[80,75,50],"gpu_temp":[45,43,40]}})
        self.assertIsNotNone(ImageChops.difference(a,b).getbbox())
        self.assertNotEqual(a.tobytes(),render(t).tobytes())

    def test_bundled_car_wallpaper_and_live_stats(self):
        t=create_factory("Cyberpunk Supercar")
        path=t.layers[0]["path"]
        self.assertTrue(Path(path).is_file())
        m=LayerMedia()
        try:
            frames=m.frames(t.layers)
            self.assertIn(path,frames)
            a=render(t,metrics={"cpu_temp":55,"gpu_temp":42,"ram":30},layer_frames=frames)
            b=render(t,metrics={"cpu_temp":66,"gpu_temp":48,"ram":45},layer_frames=frames)
            self.assertEqual(a.size,(1280,480))
            self.assertIsNotNone(ImageChops.difference(a,b).getbbox())
            with tempfile.TemporaryDirectory() as tmp:
                file=Path(tmp)/"theme.json";t.save(file);self.assertEqual(Theme.load(file),t)
            set_wallpaper(t,"my-car.png")
            self.assertEqual(t.layers[0]["path"],"my-car.png")
        finally:m.close()

    def test_audio_ribbon_not_fake(self):
        t=create_factory("Neon Spectrum")
        silence=render(t,[0]*320,0)
        sound=render(t,[.4*math.sin(i*.12) for i in range(320)],.5)
        self.assertIsNotNone(ImageChops.difference(silence,sound).getbbox())

if __name__=="__main__":unittest.main()
