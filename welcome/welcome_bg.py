import sys, subprocess
from pathlib import Path
from PIL import Image, ImageFilter, ImageEnhance
import gi
gi.require_version("GdkPixbuf", "2.0")
from gi.repository import GdkPixbuf, GLib

OFFICIAL = ["13-twilight.jpg", "12-serenity.jpg", "11-horizon.jpg", "09-ocean.jpg", "08-forest.jpg", "07-alpine.jpg"]

def list_wallpapers(limit: int = 6) -> list[str]:
    dirs = [Path(__file__).resolve().parent.parent / "wallpapers", Path("/usr/share/backgrounds")]
    by_name = {}
    for d in dirs:
        if d.exists():
            for p in d.rglob("*"):
                if p.suffix.lower() in (".jpg", ".jpeg", ".png", ".webp"):
                    by_name.setdefault(p.name, str(p))
    ordered = [by_name[n] for n in OFFICIAL if n in by_name]
    for n in sorted(by_name):
        if by_name[n] not in ordered:
            ordered.append(by_name[n])
    return ordered[:limit]

def get_current_wallpaper() -> str:
    walls = list_wallpapers(1)
    if walls:
        return walls[0]
    try:
        out = subprocess.check_output(
            ["xfconf-query", "-c", "xfce4-desktop", "-p", next((l for l in subprocess.check_output(["xfconf-query", "-c", "xfce4-desktop", "-l"], text=True, timeout=1).splitlines() if l.endswith("/last-image")), "/backdrop/screen0/monitor0/workspace0/last-image")],
            stderr=subprocess.DEVNULL, text=True, timeout=1
        ).strip()
        if out and Path(out).is_file():
            return out
    except Exception:
        pass
    return ""

def get_accent_hex(wall_path: str = "") -> str:
    return "#e2e8f0"

def build_blurred_pixbuf(w: int, h: int, custom_path: str = "") -> GdkPixbuf.Pixbuf | None:
    path = custom_path if custom_path and Path(custom_path).is_file() else get_current_wallpaper()
    if not path:
        return None
    try:
        im = Image.open(path).convert("RGB")
        im = im.resize((max(1, w // 2), max(1, h // 2)), Image.Resampling.BICUBIC)
        im = im.filter(ImageFilter.GaussianBlur(radius=32))
        im = ImageEnhance.Color(im).enhance(0.55)
        im = ImageEnhance.Brightness(im).enhance(0.28)
        im = im.resize((w, h), Image.Resampling.BICUBIC)
        return GdkPixbuf.Pixbuf.new_from_bytes(GLib.Bytes.new(im.tobytes()), GdkPixbuf.Colorspace.RGB, False, 8, w, h, w * 3)
    except Exception:
        return None
