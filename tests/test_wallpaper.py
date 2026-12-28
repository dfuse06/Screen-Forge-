import tempfile
import unittest
from pathlib import Path
from PIL import Image
from screen_forge.factory import ARTWORK, create_factory
from screen_forge.layers import LayerMedia, responsive_layer
from screen_forge.themes import Theme, render
from screen_forge.wallpaper import bundled_wallpaper, media_path, fit_media, cached_fit_media
from screen_forge.size_preview import preview_size


class WallpaperTests(unittest.TestCase):
    def test_bundled_artwork_and_portable_themes(self):
        self.assertEqual(len(ARTWORK), 5)
        for name, (filename, *_) in ARTWORK.items():
            with self.subTest(name=name):
                path = media_path(bundled_wallpaper(filename))
                with Image.open(path) as image:
                    image.load()
                    self.assertGreater(image.width, image.height)
                theme = create_factory(name)
                self.assertEqual(theme.layers[0]["path"], bundled_wallpaper(filename))
                with tempfile.TemporaryDirectory() as directory:
                    file = Path(directory) / "theme.json"
                    theme.save(file)
                    self.assertEqual(Theme.load(file), theme)
                media = LayerMedia()
                try:
                    frames = media.frames(theme.layers)
                    self.assertFalse(media.errors)
                    for size in ((1280, 480), (320, 800), (800, 320), (640, 480)):
                        output = render(theme, metrics={"cpu_temp": 60, "gpu_temp": 42, "ram": 30},
                                        size=size, layer_frames=frames, animation_time=1)
                        self.assertEqual(output.size, size)
                finally:
                    media.close()

    def test_focus_and_fit_modes(self):
        source = Image.new("RGB", (200, 100), "red")
        source.paste("blue", (100, 0, 200, 100))
        left = fit_media(source, (50, 100), "cover", (0, .5))
        right = fit_media(source, (50, 100), "cover", (1, .5))
        self.assertEqual(left.getpixel((25, 50)), (255, 0, 0, 255))
        self.assertEqual(right.getpixel((25, 50)), (0, 0, 255, 255))
        auto = fit_media(source, (50, 100), "auto")
        self.assertGreater(auto.getpixel((25, 50))[2], 0)
        contain = fit_media(source, (50, 100), "contain")
        self.assertEqual(contain.getpixel((0, 0))[3], 0)
        self.assertEqual(fit_media(source, (50, 100), "stretch").size, (50, 100))
        first = cached_fit_media(source, (50, 100), "auto", (.5, .5))
        first.putpixel((25, 50), (0, 0, 0, 0))
        self.assertNotEqual(first.getpixel((25, 50)),
                            cached_fit_media(source, (50, 100), "auto", (.5, .5)).getpixel((25, 50)))
        with self.assertRaises(ValueError):
            bundled_wallpaper("../outside.webp")

    def test_responsive_cards_and_rotation(self):
        theme = create_factory("Neon R34")
        cpu = theme.layers[2]
        self.assertEqual(responsive_layer(cpu, 1280, 480), cpu)
        self.assertNotEqual(responsive_layer(cpu, 480, 1280)["y"], cpu["y"])
        theme.rotation = 90
        media = LayerMedia()
        try:
            self.assertEqual(render(theme, size=(320, 800), layer_frames=media.frames(theme.layers)).size,
                             (320, 800))
        finally:
            media.close()

    def test_preview_dimensions(self):
        self.assertEqual(preview_size(3840, 2160), (960, 540))
        self.assertEqual(preview_size(480, 1280), (202, 540))
        with self.assertRaises(ValueError):
            preview_size(1, 480)

    def test_large_theme_dimensions_persist(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "large.json"
            Theme(width=3840, height=2160).save(path)
            self.assertEqual(Theme.load(path).width, 3840)


if __name__ == "__main__":
    unittest.main()
