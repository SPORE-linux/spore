import json, math, datetime
from zoneinfo import ZoneInfo
import os as _os
def _get_local_tz():
    try:
        link = _os.path.realpath("/etc/localtime")
        if "zoneinfo/" in link:
            return ZoneInfo(link.split("zoneinfo/", 1)[1])
    except Exception:
        pass
    return datetime.datetime.now().astimezone().tzinfo

import gi
gi.require_version("Gtk", "3.0")
from gi.repository import Gtk, Gdk, GLib
import cairo
from clock_backend import CATALOG_CITIES

TIER1_TZ = {
    "Europe/London", "Europe/Paris", "Europe/Berlin", "Europe/Moscow", "Europe/Istanbul",
    "Asia/Tokyo", "Asia/Shanghai", "Asia/Seoul", "Asia/Singapore", "Asia/Dubai", "Asia/Kolkata",
    "America/New_York", "America/Los_Angeles", "America/Chicago", "America/Sao_Paulo",
    "Australia/Sydney", "Africa/Cairo", "Africa/Johannesburg"
}

TIER2_TZ = TIER1_TZ | {
    "Europe/Tallinn", "Europe/Riga", "Europe/Vilnius", "Europe/Helsinki", "Europe/Stockholm",
    "Europe/Oslo", "Europe/Warsaw", "Europe/Prague", "Europe/Vienna", "Europe/Rome",
    "Europe/Madrid", "Europe/Amsterdam", "Europe/Zurich", "Europe/Kyiv", "Europe/Minsk",
    "Europe/Athens", "Europe/Lisbon", "Europe/Dublin", "Atlantic/Reykjavik",
    "Asia/Almaty", "Asia/Tashkent", "Asia/Baku", "Asia/Tbilisi", "Asia/Yerevan",
    "Asia/Yekaterinburg", "Asia/Novosibirsk", "Asia/Vladivostok", "Asia/Hong_Kong",
    "Asia/Taipei", "Asia/Bangkok", "Asia/Jakarta", "Asia/Manila", "Asia/Riyadh", "Asia/Jerusalem",
    "America/Toronto", "America/Vancouver", "America/Mexico_City", "America/Buenos_Aires",
    "America/Santiago", "America/Lima", "America/Bogota", "America/Anchorage", "Pacific/Honolulu",
    "Australia/Melbourne", "Pacific/Auckland", "Africa/Nairobi", "Africa/Lagos"
}

def _load_continents():
    with open("/home/rusl0n/spore/clock/world_land.json", "r", encoding="utf-8") as f:
        return [feat["geometry"]["coordinates"][0] for feat in json.load(f).get("features", [])]

CONTINENTS = _load_continents()

def _make_dot_pattern():
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, 6, 6)
    pcr = cairo.Context(surf)
    pcr.set_source_rgba(0.82, 0.86, 0.94, 0.36)
    pcr.arc(3.0, 3.0, 1.35, 0, 2 * math.pi); pcr.fill()
    pat = cairo.SurfacePattern(surf); pat.set_extend(cairo.EXTEND_REPEAT)
    return pat

DOT_PATTERN = _make_dot_pattern()

class WorldMapWidget(Gtk.DrawingArea):
    def __init__(self, on_city_click=None):
        super().__init__()
        self.set_hexpand(True); self.set_vexpand(True)
        self.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.BUTTON_RELEASE_MASK |
                        Gdk.EventMask.POINTER_MOTION_MASK | Gdk.EventMask.SCROLL_MASK)
        self.connect("draw", self._on_draw)
        self.connect("button-press-event", self._on_press)
        self.connect("button-release-event", self._on_release)
        self.connect("motion-notify-event", self._on_motion)
        self.connect("scroll-event", self._on_scroll)
        self.connect("realize", lambda w: self._update_cursor("grab"))

        self.cities = []; self.preview_city = None; self.hover_city = None; self._pin_alphas = {}; self.offset_hours = 0.0
        self.on_city_click = on_city_click
        self.zoom = self.target_zoom = 0.78
        self.center_lon = self.target_lon = 15.0
        self.center_lat = self.target_lat = 18.0
        self.cursor_lon = 15.0; self.cursor_lat = 18.0
        self.display_offset = 0.0
        self._dragging = False; self._drag_start = (0.0, 0.0, 0.0, 0.0)
        self._pin_boxes = []; self._anim_id = None; self._map_cache = None; self._cache_key = None; self._hover_pin = False

    def set_hover_city(self, city):
        self.hover_city = city
        if city is not None:
            self._pin_alphas.setdefault(city["name"], 0.0)
        self._ensure_anim()

    def set_offset(self, val):
        self.offset_hours = float(val); self._ensure_anim()

    def _ensure_anim(self):
        if self._anim_id is None:
            self._anim_id = GLib.timeout_add(8, self._tick_camera)

    def focus_on(self, lon, lat, zoom=2.8):
        self.target_lon = float(lon); self.target_lat = float(lat)
        self.target_zoom = max(0.45, min(18.0, float(zoom)))
        self._ensure_anim()

    def reset_view(self):
        self.preview_city = None
        self.target_lon = 15.0; self.target_lat = 18.0; self.target_zoom = 0.78
        self._ensure_anim()

    def _clamp_camera(self):
        min_z = 0.45
        self.zoom = max(min_z, min(18.0, self.zoom))
        self.target_zoom = max(min_z, min(18.0, self.target_zoom))
        half_w = 175.0 / self.zoom; half_h = 76.0 / self.zoom
        self.center_lon = max(-175.0 - half_w + 5.0, min(185.0 + half_w - 5.0, self.center_lon))
        self.target_lon = max(-175.0 - half_w + 5.0, min(185.0 + half_w - 5.0, self.target_lon))
        self.center_lat = max(-60.0 - half_h + 5.0, min(85.0 + half_h - 5.0, self.center_lat))
        self.target_lat = max(-60.0 - half_h + 5.0, min(85.0 + half_h - 5.0, self.target_lat))

    def _tick_camera(self):
        dz = self.target_zoom - self.zoom; dx = self.target_lon - self.center_lon
        dy = self.target_lat - self.center_lat; do = self.offset_hours - self.display_offset
        hov_name = self.hover_city["name"] if self.hover_city else None
        pin_active = False
        for k in list(self._pin_alphas.keys()):
            t_a = 1.0 if k == hov_name else 0.0
            c_a = self._pin_alphas[k]
            if abs(t_a - c_a) > 0.015:
                self._pin_alphas[k] = c_a + (t_a - c_a) * 0.20
                pin_active = True
            elif t_a == 0.0:
                del self._pin_alphas[k]
            else:
                self._pin_alphas[k] = 1.0

        if abs(dz) > 0.002 or abs(dx) > 0.01 or abs(dy) > 0.01 or abs(do) > 0.003 or pin_active:
            self.zoom += dz * 0.11; self.center_lon += dx * 0.11
            self.center_lat += dy * 0.11; self.display_offset += do * 0.18
            self.queue_draw(); return True
        self.zoom, self.center_lon, self.center_lat = self.target_zoom, self.target_lon, self.target_lat
        self.display_offset = self.offset_hours; self._anim_id = None
        return False

    def _project(self, lon, lat, w, h):
        sx = (w / 360.0) * self.zoom; sy = (h / 160.0) * self.zoom
        return w * 0.5 + (lon - self.center_lon) * sx, h * 0.52 - (lat - self.center_lat) * sy

    def _unproject(self, x, y, w, h):
        sx = (w / 360.0) * self.zoom; sy = (h / 160.0) * self.zoom
        return self.center_lon + (x - w * 0.5) / sx, self.center_lat - (y - h * 0.52) / sy

    def _update_cursor(self, name):
        win = self.get_window()
        if win and getattr(self, "_cur_name", None) != name:
            self._cur_name = name
            win.set_cursor(Gdk.Cursor.new_from_name(self.get_display(), name))

    def _on_scroll(self, _w, ev):
        alloc = self.get_allocation(); w, h = alloc.width, alloc.height
        lon_b, lat_b = self._unproject(ev.x, ev.y, w, h)
        factor = 1.25 if ev.direction == Gdk.ScrollDirection.UP else 0.80
        new_z = max(0.45, min(18.0, self.target_zoom * factor))
        self.target_zoom = new_z
        sx = (w / 360.0) * new_z; sy = (h / 160.0) * new_z
        self.target_lon = lon_b - (ev.x - w * 0.5) / sx
        self.target_lat = lat_b + (ev.y - h * 0.52) / sy
        self._ensure_anim(); return True

    def _on_press(self, _w, ev):
        if ev.button != 1: return False
        if ev.type == Gdk.EventType._2BUTTON_PRESS:
            self.reset_view(); return True
        for c, bx, by, bw, bh in self._pin_boxes:
            if bx <= ev.x <= bx + bw and by <= ev.y <= by + bh:
                if self.on_city_click: self.on_city_click(c)
                return True
        self._dragging = True
        self._update_cursor("grabbing")
        self._drag_start = (ev.x, ev.y, self.center_lon, self.center_lat)
        return True

    def _on_release(self, _w, _ev):
        self._dragging = False
        self._update_cursor("grab"); return False

    def _on_motion(self, _w, ev):
        alloc = self.get_allocation()
        self.cursor_lon, self.cursor_lat = self._unproject(ev.x, ev.y, alloc.width, alloc.height)
        if self._dragging:
            sx = (alloc.width / 360.0) * self.zoom; sy = (alloc.height / 160.0) * self.zoom
            x0, y0, lon0, lat0 = self._drag_start
            self.center_lon = self.target_lon = lon0 - (ev.x - x0) / sx
            self.center_lat = self.target_lat = lat0 + (ev.y - y0) / sy
        else:
            over_pin = any(bx <= ev.x <= bx + bw and by <= ev.y <= by + bh for _c, bx, by, bw, bh in self._pin_boxes)
            self._update_cursor("pointer" if over_pin else "grab")
        self.queue_draw(); return False

    def _on_draw(self, _w, cr):
        self._clamp_camera()
        alloc = self.get_allocation(); w, h = alloc.width, alloc.height
        utc_now = datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(hours=self.display_offset)
        local_now = datetime.datetime.now(_get_local_tz())

        ckey = (w, h, round(self.zoom, 4), round(self.center_lon, 3), round(self.center_lat, 3))
        if self._map_cache is None or self._cache_key != ckey:
            self._map_cache = cairo.ImageSurface(cairo.FORMAT_ARGB32, max(1, w), max(1, h))
            mcr = cairo.Context(self._map_cache)
            mcr.set_source_rgb(0.055, 0.059, 0.071); mcr.rectangle(0, 0, w, h); mcr.fill()
            for poly in CONTINENTS:
                mcr.new_sub_path()
                for idx, (lon, lat) in enumerate(poly):
                    px, py = self._project(lon, lat, w, h)
                    mcr.move_to(px, py) if idx == 0 else mcr.line_to(px, py)
                mcr.close_path()
            mcr.set_source(DOT_PATTERN); mcr.fill_preserve()
            mcr.set_source_rgba(0.65, 0.70, 0.80, 0.16); mcr.set_line_width(1.0); mcr.stroke()
            self._cache_key = ckey
        cr.set_source_surface(self._map_cache, 0, 0); cr.paint()

        doy = utc_now.timetuple().tm_yday
        decl = math.radians(23.44 * math.sin(math.radians((360.0 / 365.0) * (doy - 81))))
        tan_d = math.tan(decl) if abs(math.tan(decl)) > 0.015 else 0.015
        utc_h = utc_now.hour + utc_now.minute / 60.0 + utc_now.second / 3600.0 + utc_now.microsecond / 3.6e9
        sub_lon = (12.0 - utc_h) * 15.0; night_y = h if decl > 0 else 0

        pts = [self._project(lon, math.degrees(math.atan(-math.cos(math.radians(lon - sub_lon)) / tan_d)), w, h)
               for lon in range(-1080, 1081, 12)]
        cr.move_to(pts[0][0], night_y)
        for px, py in pts: cr.line_to(px, py)
        cr.line_to(pts[-1][0], night_y); cr.close_path()
        cr.set_source_rgba(0.02, 0.025, 0.04, 0.42); cr.fill()
        # Астрономически точный градиент: западный край дуги (sub_lon - 90°) = ЗОЛОТОЙ РАССВЕТ,
        # восточный край (sub_lon + 90°) = ФИОЛЕТОВО-РОЗОВЫЙ ЗАКАТ
        g_x0, _ = self._project(sub_lon - 180.0, 0.0, w, h)
        g_x1, _ = self._project(sub_lon + 180.0, 0.0, w, h)

        for idx, (px, py) in enumerate(pts):
            cr.move_to(px, py) if idx == 0 else cr.line_to(px, py)

        glow_grad = cairo.LinearGradient(g_x0, 0, g_x1, 0)
        glow_grad.set_extend(cairo.EXTEND_REPEAT)
        glow_grad.add_color_stop_rgba(0.00, 0.45, 0.30, 0.85, 0.12)  # Полночь
        glow_grad.add_color_stop_rgba(0.25, 0.99, 0.72, 0.22, 0.22)  # sub_lon - 90° -> РАССВЕТ (Золото)
        glow_grad.add_color_stop_rgba(0.50, 0.96, 0.62, 0.32, 0.14)  # Полдень (sub_lon)
        glow_grad.add_color_stop_rgba(0.75, 0.68, 0.40, 0.98, 0.22)  # sub_lon + 90° -> ЗАКАТ (Фиолетово-розовый)
        glow_grad.add_color_stop_rgba(1.00, 0.45, 0.30, 0.85, 0.12)  # Полночь
        cr.set_source(glow_grad)
        cr.set_line_width(12.0)
        cr.stroke_preserve()

        line_grad = cairo.LinearGradient(g_x0, 0, g_x1, 0)
        line_grad.set_extend(cairo.EXTEND_REPEAT)
        line_grad.add_color_stop_rgba(0.00, 0.52, 0.36, 0.92, 0.72)
        line_grad.add_color_stop_rgba(0.25, 1.00, 0.78, 0.28, 0.96)  # РАССВЕТ (Золото)
        line_grad.add_color_stop_rgba(0.50, 0.98, 0.66, 0.38, 0.80)  # Полдень
        line_grad.add_color_stop_rgba(0.75, 0.74, 0.44, 1.00, 0.96)  # ЗАКАТ (Фиолетовый)
        line_grad.add_color_stop_rgba(1.00, 0.52, 0.36, 0.92, 0.72)
        cr.set_source(line_grad)
        cr.set_line_width(1.7)
        cr.stroke()

        fav_names = {c["name"] for c in self.cities}
        coord_lookup = {(c["name"], c["tz"]): (c["lon"], c["lat"]) for c in CATALOG_CITIES}
        candidates = [(self.preview_city, "prev")] if self.preview_city else []
        for c in self.cities:
            if not self.preview_city or c["name"] != self.preview_city["name"]:
                candidates.append((c, "fav"))
        if self.zoom >= 1.35:
            for c in CATALOG_CITIES:
                if c["name"] in fav_names or (self.preview_city and c["name"] == self.preview_city["name"]):
                    continue
                t = c.get("tier", 2)
                if c["tz"] in TIER1_TZ or (self.zoom >= 2.20 and c["tz"] in TIER2_TZ and t <= 2) or (self.zoom >= 3.40 and t <= 2) or self.zoom >= 5.20:
                    candidates.append((c, "bg"))

        self._pin_boxes = []; placed_rects = []
        render_list = []
        if self.preview_city:
            render_list.append((self.preview_city, "prev"))
        fav_sorted = sorted(self.cities, key=lambda x: self._pin_alphas.get(x["name"], 0.0))
        for c in fav_sorted:
            if not self.preview_city or c["name"] != self.preview_city["name"]:
                render_list.append((c, "fav"))
        if self.zoom >= 1.35:
            for c in CATALOG_CITIES:
                if c["name"] in fav_names or (self.preview_city and c["name"] == self.preview_city["name"]):
                    continue
                t = c.get("tier", 2)
                if c["tz"] in TIER1_TZ or (self.zoom >= 2.20 and c["tz"] in TIER2_TZ and t <= 2) or (self.zoom >= 3.40 and t <= 2) or self.zoom >= 5.20:
                    render_list.append((c, "bg"))

        # Сначала резервируем места самих точек избранных городов, чтобы плашки на них не садились
        pts_cache = {}
        for c, kind in render_list:
            lon0, lat0 = coord_lookup.get((c.get("name"), c.get("tz")), (c.get("lon", 0.0), c.get("lat", 0.0)))
            px, py = self._project(lon0, lat0, w, h)
            pts_cache[(c["name"], kind)] = (px, py)
            if kind in ("fav", "prev") and -60 <= px <= w + 60 and -30 <= py <= h + 30:
                placed_rects.append((px - 7, py - 7, 14, 14))

        cr.select_font_face("Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
        for c, kind in render_list:
            px, py = pts_cache[(c["name"], kind)]
            if px < -60 or px > w + 60 or py < -30 or py > h + 30:
                continue

            is_prev = (kind == "prev")
            is_fav = (kind == "fav")
            ha_pin = self._pin_alphas.get(c.get("name"), 0.0) if not is_prev else 0.0

            if is_fav or is_prev:
                cdt = utc_now.astimezone(ZoneInfo(c["tz"]))
                t_str = cdt.strftime("%H:%M")
                dh = round((cdt.utcoffset().total_seconds() - local_now.utcoffset().total_seconds()) / 3600.0, 1)
                diff_s = f"{dh:+.0f}ч" if dh.is_integer() else f"{dh:+.1f}ч"
                label = f"{c['name']} · {t_str}"
                cr.set_font_size(11.5); ext = cr.text_extents(label)
                bw, bh = ext.width + 14, 21

                bx, by = px + 9, py - bh * 0.5
                for _ in range(4):
                    hit = next(((rx, ry, rw, rh) for rx, ry, rw, rh in placed_rects
                                if not (bx + bw < rx or bx > rx + rw or by + bh + 10 < ry or by > ry + rh)), None)
                    if not hit:
                        break
                    by = hit[1] - bh - 12 if py <= hit[1] + hit[3] * 0.5 else hit[1] + hit[3] + 4
                placed_rects.append((bx - 3, by - 3, bw + 6, bh + 16))

                if is_prev or ha_pin > 0.02:
                    a_m = 1.0 if is_prev else ha_pin
                    cr.set_source_rgba(0.55, 0.36, 0.96, 0.38 * a_m); cr.arc(px, py, 12 + 10 * a_m, 0, 6.283); cr.fill()
                    cr.set_source_rgba(0.75, 0.60, 1.0, 1.0 * a_m); cr.set_line_width(2.0); cr.arc(px, py, 6 + 5 * a_m, 0, 6.283); cr.stroke()

                cr.set_source_rgb(0.96, 0.97, 0.99) if (is_fav and ha_pin < 0.5) else cr.set_source_rgb(0.76, 0.60, 1.0)
                cr.arc(px, py, 3.8, 0, 6.283); cr.fill()

                self._rounded_rect(cr, bx, by, bw, bh, 6)
                cr.set_source_rgba(0.08, 0.09, 0.12, 0.94); cr.fill_preserve()
                if is_prev or ha_pin > 0.05:
                    a_m = 1.0 if is_prev else ha_pin
                    cr.set_source_rgba(0.65, 0.46, 1.0, 0.20 + 0.75 * a_m)
                else:
                    cr.set_source_rgba(1, 1, 1, 0.18)
                cr.set_line_width(1.1); cr.stroke()

                cr.set_source_rgb(0.96, 0.97, 0.99); cr.move_to(bx + 7, by + 14.5); cr.show_text(label)
                cr.set_font_size(9.5); cr.set_source_rgba(0.62, 0.66, 0.75, 0.85)
                cr.move_to(bx + 4, by + bh + 11); cr.show_text(diff_s)
                self._pin_boxes.append((c, bx, by, bw, bh))
            else:
                label = c["name"]; cr.set_font_size(10.0); ext = cr.text_extents(label)
                bw, bh = ext.width + 6, 14; bx, by = px + 6, py - 7
                collides = any(not (bx + bw < rx or bx > rx + rw or by + bh < ry or by > ry + rh) for rx, ry, rw, rh in placed_rects)
                cr.set_source_rgba(0.75, 0.80, 0.90, 0.55); cr.arc(px, py, 2.1, 0, 6.283); cr.fill()
                if not collides:
                    placed_rects.append((bx - 6, by - 4, bw + 12, bh + 8))
                    cr.set_source_rgba(0.78, 0.82, 0.90, 0.82); cr.move_to(bx, by + 10.5); cr.show_text(label)
                    self._pin_boxes.append((c, bx - 4, by - 2, bw + 6, bh + 4))
                else:
                    self._pin_boxes.append((c, px - 5, py - 5, 10, 10))



    @staticmethod
    def _rounded_rect(cr, x, y, w, h, r):
        cr.new_sub_path()
        cr.arc(x + w - r, y + r, r, -math.pi / 2, 0)
        cr.arc(x + w - r, y + h - r, r, 0, math.pi / 2)
        cr.arc(x + r, y + h - r, r, math.pi / 2, math.pi)
        cr.arc(x + r, y + r, r, math.pi, 3 * math.pi / 2)
        cr.close_path()
