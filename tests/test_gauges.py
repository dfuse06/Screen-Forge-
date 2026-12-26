import unittest
from pathlib import Path
from screen_forge.themes import Theme, render

class GaugesTests(unittest.TestCase):
    def test_gauges_live_values(self):
        t=Theme(mode="Gauges",width=1280,height=480)
        first=render(t,metrics={"cpu":15,"cpu_temp":58,"gpu":23,"gpu_temp":48,"ram":34})
        second=render(t,metrics={"cpu":95,"cpu_temp":70,"gpu":90,"gpu_temp":65,"ram":55})
        self.assertNotEqual(first.tobytes(),second.tobytes())
        self.assertNotEqual(first.tobytes(),render(t,metrics={}).tobytes())

    def test_orientations(self):
        for rotation in (0,90,180,270):
            t=Theme(mode="Gauges",rotation=rotation)
            image=render(t,size=(1280,480),metrics={"cpu":0,"gpu":100,"ram":34})
            self.assertEqual(image.size,(1280,480))
            t.rotation=0
            self.assertEqual(image.rotate(rotation,expand=True).tobytes(),
                render(t,size=(480,1280) if rotation in (90,270) else (1280,480),
                       metrics={"cpu":0,"gpu":100,"ram":34}).tobytes())

    def test_preset(self):
        t=Theme.load(Path(__file__).resolve().parents[1]/"DFUSE-Gauges.json")
        self.assertEqual(t.mode,"Gauges")
        self.assertEqual(t.cpu_label,"RYZEN 9 9900X")
        self.assertEqual(t.rotation,180)
