import time as _btime
from logger import log
_WP_CACHE = {}
#!/usr/bin/env python3
from io import BytesIO
import math
from pathlib import Path
import threading
import cairo
_CAIRO_SURF_CACHE = {}
import gi

gi.require_version("Gdk", "3.0")
gi.require_version("GdkPixbuf", "2.0")
from gi.repository import Gdk, GdkPixbuf

try:
    from PIL import Image, ImageFilter, ImageOps
except ImportError:
    Image = None

_BG_CACHE: dict[str, GdkPixbuf.Pixbuf] = {}
_BG_LOCK = threading.Lock()
_BG_LOADING: set[str] = set()

def _find_default_wp() -> str:
    for p in (
        "/home/rusl0n/spore/wallpapers/official/13-twilight.jpg",
        "/opt/spore/wallpapers/official/13-twilight.jpg",
    ):
        if Path(p).is_file():
            return p
    return ""

def _prepare_wp_async(target: str):
    if not target or not Path(target).is_file():
        return
    with _BG_LOCK:
        if target in _BG_CACHE or target in _BG_LOADING:
            return
        _BG_LOADING.add(target)

    def _worker():
        _t0 = _btime.perf_counter()
        pb = None
        try:
            if Image is not None:
                im = Image.open(target).convert("RGB")
                # Блюрим в 480x270 (быстро и идеально гладко без пикселей), Cairo плавно растянет на весь экран
                im = ImageOps.fit(im, (320, 180), method=Image.Resampling.BILINEAR)
                im = im.filter(ImageFilter.GaussianBlur(radius=8))
                buf = BytesIO()
                im.save(buf, format="PNG")
                loader = GdkPixbuf.PixbufLoader.new_with_type("png")
                loader.write(buf.getvalue())
                loader.close()
                pb = loader.get_pixbuf()
            else:
                pb = GdkPixbuf.Pixbuf.new_from_file_at_scale(target, 480, 270, False)
        except Exception:
            pb = None
        with _BG_LOCK:
            if pb is not None:
                _BG_CACHE[target] = pb
            _BG_LOADING.discard(target)
            log.info('BACKDROP prepared %s in %.1f ms', target, (_btime.perf_counter() - _t0) * 1000.0)

    threading.Thread(target=_worker, daemon=True).start()

# Прогреваем дефолтные обои сразу при импорте, до нажатия Space
_prepare_wp_async(_find_default_wp())

def draw_midnight_canvas(widget, cr: cairo.Context, lift: float = 0.0, bg_phase: float = 0.0, accent_rgb=(0.525, 0.875, 0.388), wp_path: str = ""):
    alloc = widget.get_allocation()
    w, h = float(alloc.width), float(alloc.height)

    # Чистая чёрная заливка на старте (без тёмно-синего отлива)
    cr.set_source_rgb(0.0, 0.0, 0.0)
    cr.rectangle(0, 0, w, h)
    cr.fill()

    if lift <= 0.005:
        return False

    target = wp_path if (wp_path and Path(wp_path).is_file()) else _find_default_wp()
    _prepare_wp_async(target)
    with _BG_LOCK:
        pb = _BG_CACHE.get(target)

    if pb is not None:
        cr.save()
        sx = w / float(pb.get_width())
        sy = h / float(pb.get_height())
        cr.scale(sx, sy)
        if id(pb) not in _CAIRO_SURF_CACHE:
            _CAIRO_SURF_CACHE[id(pb)] = Gdk.cairo_surface_create_from_pixbuf(pb, 1, None)
        cr.set_source_surface(_CAIRO_SURF_CACHE[id(pb)], 0, 0)
        cr.get_source().set_filter(cairo.FILTER_BILINEAR)
        cr.paint_with_alpha(0.86 * lift)
        cr.restore()

    veil = cairo.LinearGradient(0, 0, 0, h)
    veil.add_color_stop_rgba(0.0, 0.02, 0.03, 0.05, 0.44 * lift)
    veil.add_color_stop_rgba(0.5, 0.02, 0.03, 0.05, 0.34 * lift)
    veil.add_color_stop_rgba(1.0, 0.01, 0.02, 0.04, 0.54 * lift)
    cr.set_source(veil)
    cr.rectangle(0, 0, w, h)
    cr.fill()
    return False

def draw_orb(cr: cairo.Context, x: float, y: float, r: float, a: float, boost: float = 0.0, lime: bool = False):
    if a <= 0.005:
        return
    if boost > 0.005:
        gr = r * (1.45 + 0.0 * boost)
        g = cairo.RadialGradient(x, y, r * 0.7, x, y, gr)
        g.add_color_stop_rgba(0, 1.0, 1.0, 1.0, (0.20 + 0.28 * boost) * a)
        g.add_color_stop_rgba(1, 1, 1, 1, 0)
        cr.set_source(g); cr.arc(x, y, gr, 0, math.tau); cr.fill()
    b = cairo.RadialGradient(x - r * 0.12, y - r * 0.12, r * 0.05, x, y, r)
    if lime:
        b.add_color_stop_rgba(0, 0.78, 1.00, 0.30, a)
        b.add_color_stop_rgba(0.68, 0.639, 1.00, 0.071, a)
        b.add_color_stop_rgba(1, 0.48, 0.80, 0.04, a)
    else:
        b.add_color_stop_rgba(0, 0.82, 0.85, 0.92, a)
        b.add_color_stop_rgba(0.68, 0.94, 0.96, 0.99, a)
        b.add_color_stop_rgba(1, 1, 1, 1, a)
    cr.set_source(b); cr.arc(x, y, r, 0, math.tau); cr.fill()
