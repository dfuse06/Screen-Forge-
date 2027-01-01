import unittest
from PIL import ImageChops
from screen_forge.factory import create_factory
from screen_forge.layers import LayerMedia
from screen_forge.themes import render
from screen_forge.reactor import energy,geometry

class ReactorTests(unittest.TestCase):
    def test_alignment(self):
        x,y,s=geometry((1280,480))
        self.assertAlmostEqual(x,342,delta=2)
        self.assertAlmostEqual(y,224,delta=2)
        x,y,s=geometry((480,678))
        self.assertTrue(0<x<480 and 0<y<678)

    def test_energy_varies(self):
        args=((1280,480),1.0,"#ff552c","#ffc36b")
        self.assertNotEqual(energy(*args,{"gpu":0}).tobytes(),energy(*args,{"gpu":100}).tobytes())

    def test_factory_render(self):
        t=create_factory("Arc Reactor")
        self.assertEqual(t.layers[0]["path"],"asset://crimson-core.webp")
        m=LayerMedia()
        try:
            frames=m.frames(t.layers)
            self.assertFalse(m.errors)
            for size in ((1280,480),(480,1280),(320,240)):
                a=render(t,size=size,metrics={"cpu_temp":65,"gpu_temp":45,"gpu":70,"ram":24},layer_frames=frames,animation_time=1)
                b=render(t,size=size,metrics={"cpu_temp":65,"gpu_temp":45,"gpu":70,"ram":24},layer_frames=frames,animation_time=2)
                self.assertIsNotNone(ImageChops.difference(a,b).getbbox())
        finally:m.close()
