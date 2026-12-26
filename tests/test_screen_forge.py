import math
import struct
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from PIL import Image
from screen_forge.themes import Theme, Media, render, MODES
from screen_forge.audio import AudioEnvelope
from screen_forge.device import LCD

class ScreenForgeTests(unittest.TestCase):
    def test_audio(self):
        samples=[int(math.sin(i*.1)*14000) for i in range(320)]
        env=AudioEnvelope()
        self.assertGreater(env.update(b"".join(struct.pack("<hh",x,x) for x in samples)),0)
        self.assertEqual(len(env.waveform),320)
        self.assertGreater(max(env.waveform),.4)

    def test_all_modes(self):
        for mode in MODES:
            with self.subTest(mode=mode):
                t=Theme(mode=mode)
                img=render(t,[math.sin(i*.1) for i in range(320)],.5,{"cpu":34,"ram":48},
                           Image.new("RGB",(128,128),"red") if mode=="Media" else None)
                self.assertEqual(img.size,(320,240))
                self.assertEqual(img.mode,"RGB")

    def test_music_reactivity(self):
        for mode in ("Wave","Spectrum","Pulse"):
            t=Theme(mode=mode)
            self.assertNotEqual(render(t).tobytes(),render(t,[math.sin(i*.2) for i in range(320)],.6).tobytes())

    def test_rotation_and_brightness(self):
        for rotation in (0,90,180,270):
            t=Theme(mode="Wave",rotation=rotation,brightness=0)
            img=render(t,size=(320,240))
            self.assertEqual(img.size,(320,240))
            self.assertEqual(img.getbbox(),None)

    def test_theme_roundtrip(self):
        with tempfile.TemporaryDirectory() as temp:
            path=Path(temp)/"theme.json";t=Theme(mode="Pulse",title="DFUSE")
            t.save(path);self.assertEqual(Theme.load(path),t)

    def test_image_and_gif(self):
        with tempfile.TemporaryDirectory() as temp:
            path=Path(temp)/"sample.gif"
            a=Image.new("RGB",(20,20),"red");b=Image.new("RGB",(20,20),"blue")
            a.save(path,save_all=True,append_images=[b],duration=100,loop=0)
            media=Media(path)
            try:self.assertNotEqual(media.frame(0).tobytes(),media.frame(.15).tobytes())
            finally:media.close()

    def test_hardware_transport(self):
        with patch("screen_forge.device.request") as req:
            req.side_effect=[{"ok":True},{"ok":True,"connected":True,"resolution":[320,240]},
                             {"ok":True},{"ok":True},{"ok":True}]
            lcd=LCD("0416:5302")
            self.assertEqual(lcd.connect(),(320,240))
            lcd.send(Image.new("RGB",(320,240),"purple"))
            self.assertIn(b"filename=\"frame.png\"",req.call_args.args[1])
            lcd.restore();lcd.disconnect()
            self.assertEqual(req.call_count,5)

    def test_unknown_device_and_geometry(self):
        with self.assertRaises(ValueError):LCD("0416:8001")
        with patch("screen_forge.device.request",side_effect=[{"ok":True},{"ok":True,"connected":True,"resolution":None}]):
            with self.assertRaises(RuntimeError):LCD("0416:5302").connect()

if __name__=="__main__":
    unittest.main()
