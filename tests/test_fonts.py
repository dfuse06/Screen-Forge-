import tempfile
import unittest
from pathlib import Path
from PIL import ImageChops
from screen_forge.fonts import installed_faces, load_font, font_path, read_face, local_path
from screen_forge.layers import new_layer
from screen_forge.themes import Theme, render
from screen_forge.factory import create_factory
from screen_forge.window_style import dark_titlebar

class FontTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        faces=installed_faces()
        cls.faces=[]
        families=set()
        for face in faces:
            if face.family not in families:
                cls.faces.append(face);families.add(face.family)
            if len(cls.faces)==2:break

    def two_faces(self):
        if len(self.faces)<2:self.skipTest("Two local font families required")
        return self.faces

    def test_discovery(self):
        a,b=self.two_faces()
        self.assertEqual(read_face(a.path),a)
        self.assertNotEqual(a.family,b.family)
        self.assertIsNotNone(load_font(a.path,22))

    def test_global_font_changes_all_text_modes(self):
        a,b=self.two_faces()
        for mode in ("Wave","Spectrum","Pulse","Dashboard","Gauges","Clock","Media","Solid","Custom"):
            t=Theme(mode=mode,title="Screen Forge 58°C",font_file=a.path,layers=[new_layer("Text",label="Screen Forge 58°C")])
            first=render(t,size=(1280,480),animation_time=1)
            t.font_file=b.path
            second=render(t,size=(1280,480),animation_time=1)
            self.assertIsNotNone(ImageChops.difference(first,second).getbbox(),mode)

    def test_layer_override(self):
        a,b=self.two_faces()
        t=Theme(mode="Custom",font_file=a.path,layers=[new_layer("Text",label="FONT 58°C",font_file=b.path)])
        first=render(t,animation_time=1)
        t.font_file=b.path
        self.assertEqual(first.tobytes(),render(t,animation_time=1).tobytes())
        t.font_file=a.path;t.layers[0]["font_file"]=""
        self.assertNotEqual(first.tobytes(),render(t,animation_time=1).tobytes())

    def test_saved_and_factory(self):
        a,b=self.two_faces()
        t=Theme(font_file=a.path,font_name=a.label,rotation=180)
        t=create_factory("Performance Rings",t)
        self.assertEqual(t.font_file,a.path)
        t.layers[0]["font_file"]=b.path;t.layers[0]["font_name"]=b.label
        with tempfile.TemporaryDirectory() as tmp:
            f=Path(tmp)/"theme.json";t.save(f);self.assertEqual(Theme.load(f),t)

    def test_missing_falls_back_and_unsupported_rejected(self):
        t=Theme(mode="Gauges")
        a=render(t,animation_time=1)
        with tempfile.TemporaryDirectory() as tmp:
            t.font_file=str(Path(tmp)/"missing.ttf")
            self.assertIsNone(load_font(t.font_file,16))
            self.assertEqual(a.tobytes(),render(t,animation_time=1).tobytes())
        self.assertEqual(local_path("script.exe"),"")
        self.assertEqual(local_path(r"\\server\share\font.ttf"),"")
        self.assertEqual(local_path("//server/font.otf"),"")
        self.assertTrue(font_path("foo.otf",Path.cwd()).endswith("foo.otf"))
