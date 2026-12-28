"""Portable bundled artwork paths and aspect-aware media fitting."""
from pathlib import Path
from collections import OrderedDict
from PIL import Image, ImageOps, ImageFilter, ImageEnhance

WALLPAPER_DIR = Path(__file__).resolve().parent / "assets" / "wallpapers"
FIT_MODES = ("auto", "cover", "contain", "stretch")


def bundled_wallpaper(name):
    """Reference bundled media independently of the installation directory."""
    if not name or Path(name).name != name or "/" in name or "\\" in name:
        raise ValueError("Invalid bundled wallpaper name")
    return "asset://" + name


def media_path(path):
    path = str(path)
    if path.startswith("asset://"):
        name = path[len("asset://"):]
        bundled_wallpaper(name)
        return str(WALLPAPER_DIR / name)
    return path


def _crop(image, size, focus):
    """Crop to the target ratio, keeping the requested focal point in view."""
    sw, sh = image.size
    tw, th = size
    ratio = tw / th
    if sw / sh > ratio:
        cw, ch = sh * ratio, sh
    else:
        cw, ch = sw, sw / ratio
    cx, cy = focus[0] * sw, focus[1] * sh
    left = max(0, min(sw - cw, cx - cw / 2))
    top = max(0, min(sh - ch, cy - ch / 2))
    return image.resize(size, Image.Resampling.LANCZOS,
                        box=(left, top, min(sw, left + cw), min(sh, top + ch)))


def fit_media(image, size, mode="auto", focus=(0.5, 0.5)):
    """Fit without distortion unless stretch is explicitly selected.

    Auto crops modest aspect differences. For very different displays it keeps
    the entire artwork visible over a blurred, darkened fill of the same image.
    """
    w, h = size
    if w < 1 or h < 1:
        raise ValueError("Invalid target size")
    image = image.convert("RGBA")
    focus = tuple(max(0., min(1., float(v))) for v in focus)
    if mode == "stretch":
        return image.resize(size, Image.Resampling.LANCZOS)
    if mode == "cover":
        return _crop(image, size, focus)
    if mode == "contain":
        fitted = ImageOps.contain(image, size, Image.Resampling.LANCZOS)
        out = Image.new("RGBA", size)
        out.alpha_composite(fitted, ((w - fitted.width)//2, (h - fitted.height)//2))
        return out
    if mode != "auto":
        raise ValueError("Invalid media fit")
    ratio_change = max((w/h)/(image.width/image.height), (image.width/image.height)/(w/h))
    if ratio_change <= 1.30:
        return _crop(image, size, focus)
    # Blur at a small resolution to keep live rendering inexpensive.
    scale = min(1., 320 / max(w, h))
    small = (max(1, round(w*scale)), max(1, round(h*scale)))
    bg = _crop(image, small, focus).filter(ImageFilter.GaussianBlur(12))
    bg = ImageEnhance.Brightness(bg).enhance(.48).resize(size, Image.Resampling.BILINEAR)
    fitted = ImageOps.contain(image, size, Image.Resampling.LANCZOS)
    bg.alpha_composite(fitted, ((w-fitted.width)//2, (h-fitted.height)//2))
    return bg


# Static image frames are reused by LayerMedia. Cache their fitted versions
# across preview frames, while bounding memory for animated media.
_FIT_CACHE = OrderedDict()


def cached_fit_media(image, size, mode, focus):
    key = (id(image), tuple(size), mode, tuple(focus))
    hit = _FIT_CACHE.get(key)
    if hit is not None and hit[0] is image:
        _FIT_CACHE.move_to_end(key)
        return hit[1].copy()
    result = fit_media(image, size, mode, focus)
    _FIT_CACHE[key] = (image, result)
    _FIT_CACHE.move_to_end(key)
    while len(_FIT_CACHE) > 16:
        _FIT_CACHE.popitem(last=False)
    return result.copy()
