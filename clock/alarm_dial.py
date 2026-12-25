import os, math, datetime
from zoneinfo import ZoneInfo
import gi
gi.require_version("Gtk", "3.0")
from gi.repository import Gtk, Gdk
import cairo

def _local_now():
    tz_env = os.environ.get("TZ")
    if tz_env:
        try:
            return datetime.datetime.now(ZoneInfo(tz_env))
        except Exception:
            pass
    try:
        link = os.path.realpath("/etc/localtime")
        if "zoneinfo/" in link:
            zname = link.split("zoneinfo/", 1)[1]
            if zname not in ("UTC", "Etc/UTC"):
                return datetime.datetime.now(ZoneInfo(zname))
    except Exception:
        pass
    return datetime.datetime.now(ZoneInfo("Europe/Tallinn"))

DAYS_RU_SHORT = ["Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Вс"]

def next_alarm_delta(alarm, now):
    h, m = alarm["hour"], alarm["minute"]
    days = set(alarm.get("days", list()))
    for offset in range(8):
        cand = (now + datetime.timedelta(days=offset)).replace(hour=h, minute=m, second=0, microsecond=0)
        if cand <= now:
            continue
        if not days or cand.weekday() in days:
            tot_m = int((cand - now).total_seconds() // 60)
            day_lbl = "Сегодня" if offset == 0 else ("Завтра" if offset == 1 else DAYS_RU_SHORT[cand.weekday()])
            return tot_m, day_lbl
    return 0, ""

class AlarmDialWidget(Gtk.DrawingArea):
    def __init__(self, on_time_drag=None, on_select_alarm=None):
        super().__init__()
        self.set_hexpand(True); self.set_vexpand(True)
        self.add_events(
            Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.BUTTON_RELEASE_MASK |
            Gdk.EventMask.POINTER_MOTION_MASK | Gdk.EventMask.SCROLL_MASK
        )
        self.connect("draw", self._on_draw)
        self.connect("button-press-event", self._on_press)
        self.connect("button-release-event", lambda _w, _e: setattr(self, "_drag", False))
        self.connect("motion-notify-event", self._on_motion)
        self.connect("scroll-event", self._on_scroll)

        self.alarms = []; self.selected_alarm = None
        self.on_time_drag = on_time_drag; self.on_select_alarm = on_select_alarm
        self._drag = False; self._pin_hits = []

    def _angle_to_hm(self, ang):
        norm = (ang - math.pi * 0.5) % (2.0 * math.pi)
        total_min = int(round((norm / (2.0 * math.pi)) * 1440.0 / 5.0) * 5) % 1440
        return total_min // 60, total_min % 60

    def _hm_to_angle(self, h, m):
        return math.pi * 0.5 + (((h * 60 + m) % 1440) / 1440.0) * 2.0 * math.pi

    def _update_from_xy(self, x, y):
        if not self.selected_alarm or not self.on_time_drag: return
        alloc = self.get_allocation()
        ang = math.atan2(y - alloc.height * 0.5, x - alloc.width * 0.5)
        h, m = self._angle_to_hm(ang)
        self.on_time_drag(self.selected_alarm["id"], h, m)

    def _on_press(self, _w, ev):
        if ev.button != 1: return False
        for al, px, py in self._pin_hits:
            if math.hypot(ev.x - px, ev.y - py) <= 16:
                if self.on_select_alarm: self.on_select_alarm(al)
                return True
        if self.selected_alarm:
            self._drag = True; self._update_from_xy(ev.x, ev.y)
        return True

    def _on_motion(self, _w, ev):
        if self._drag: self._update_from_xy(ev.x, ev.y)
        return False

    def _on_scroll(self, _w, ev):
        if not self.selected_alarm or not self.on_time_drag: return False
        step = 5 if ev.direction == Gdk.ScrollDirection.UP else -5
        tot = (self.selected_alarm["hour"] * 60 + self.selected_alarm["minute"] + step) % 1440
        self.on_time_drag(self.selected_alarm["id"], tot // 60, tot % 60)
        return True

    def _on_draw(self, _w, cr):
        alloc = self.get_allocation()
        w, h = alloc.width, alloc.height
        cx, cy = w * 0.5, h * 0.5
        r = max(95.0, min(w, h) * 0.34)

        cr.set_source_rgb(0.055, 0.059, 0.071)
        cr.rectangle(0, 0, w, h); cr.fill()

        # Базовое кольцо трека
        cr.set_source_rgba(1, 1, 1, 0.06); cr.set_line_width(5.0)
        cr.new_sub_path(); cr.arc(cx, cy, r, 0, 6.283); cr.stroke()

        # 96 тактических рисок
        for i in range(96):
            ang = math.pi * 0.5 + (i / 96.0) * 2.0 * math.pi
            is_q = (i % 24 == 0); is_h = (i % 4 == 0)
            r_in = r - (12 if is_q else (8 if is_h else 4))
            cr.set_source_rgba(1, 1, 1, 0.50 if is_q else (0.22 if is_h else 0.08))
            cr.set_line_width(1.6 if is_q else 1.0)
            cr.move_to(cx + math.cos(ang) * r_in, cy + math.sin(ang) * r_in)
            cr.line_to(cx + math.cos(ang) * r, cy + math.sin(ang) * r); cr.stroke()

        cr.select_font_face("Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
        cr.set_font_size(10.5); cr.set_source_rgba(0.58, 0.62, 0.72, 0.85)
        for lbl, hr in [("00", 0), ("06", 6), ("12", 12), ("18", 18)]:
            a = self._hm_to_angle(hr, 0)
            ext = cr.text_extents(lbl)
            cr.move_to(cx + math.cos(a) * (r - 24) - ext.width * 0.5, cy + math.sin(a) * (r - 24) + ext.height * 0.4)
            cr.show_text(lbl)

        now = _local_now()
        a_now = self._hm_to_angle(now.hour, now.minute)
        target = self.selected_alarm
        if not target and self.alarms:
            target = next((a for a in self.alarms if a.get("enabled")), self.alarms[0])

        # Чистая дуга строго по окружности (new_sub_path убирает хорду через центр)
        if target:
            a_t = self._hm_to_angle(target["hour"], target["minute"])
            grad = cairo.LinearGradient(cx - r, cy, cx + r, cy)
            grad.add_color_stop_rgba(0.0, 0.98, 0.72, 0.26, 0.92)
            grad.add_color_stop_rgba(1.0, 0.58, 0.38, 0.98, 0.92)
            cr.set_source(grad); cr.set_line_width(5.0); cr.set_line_cap(cairo.LINE_CAP_ROUND)
            cr.new_sub_path(); cr.arc(cx, cy, r, a_now, a_t); cr.stroke()

        # Маркеры остальных будильников
        self._pin_hits = []
        for a in self.alarms:
            if target and a["id"] == target["id"]: continue
            ang_a = self._hm_to_angle(a["hour"], a["minute"])
            px, py = cx + math.cos(ang_a) * r, cy + math.sin(ang_a) * r
            self._pin_hits.append((a, px, py))
            en = a.get("enabled", False)
            cr.set_source_rgba(0.65, 0.48, 1.0, 0.85 if en else 0.30)
            cr.arc(px, py, 4.8, 0, 6.283); cr.fill()
            cr.set_font_size(9.5); cr.set_source_rgba(0.72, 0.76, 0.85, 0.85 if en else 0.40)
            lt = f"{a['hour']:02d}:{a['minute']:02d}"; ext = cr.text_extents(lt)
            cr.move_to(cx + math.cos(ang_a) * (r + 20) - ext.width * 0.5, cy + math.sin(ang_a) * (r + 20) + 3.5)
            cr.show_text(lt)

        # Точка СЕЙЧАС
        nx, ny = cx + math.cos(a_now) * r, cy + math.sin(a_now) * r
        cr.set_source_rgb(1.0, 1.0, 1.0); cr.arc(nx, ny, 4.2, 0, 6.283); cr.fill()
        cr.set_font_size(8.5); cr.set_source_rgba(0.85, 0.88, 0.95, 0.85)
        nt = f"СЕЙЧАС {now.strftime('%H:%M')}"; next_ext = cr.text_extents(nt)
        cr.move_to(cx + math.cos(a_now) * (r + 20) - next_ext.width * 0.5, cy + math.sin(a_now) * (r + 20) + 3)
        cr.show_text(nt)

        if target:
            a_t = self._hm_to_angle(target["hour"], target["minute"])
            kx, ky = cx + math.cos(a_t) * r, cy + math.sin(a_t) * r
            cr.set_source_rgba(0.55, 0.36, 0.96, 0.30); cr.arc(kx, ky, 15, 0, 6.283); cr.fill()
            cr.set_source_rgb(0.96, 0.97, 0.99); cr.arc(kx, ky, 7.0, 0, 6.283); cr.fill()
            cr.set_source_rgb(0.49, 0.23, 0.93); cr.arc(kx, ky, 3.2, 0, 6.283); cr.fill()

            tot_m, day_lbl = next_alarm_delta(target, now)
            top_sub = f"ЧЕРЕЗ {tot_m // 60} Ч {tot_m % 60:02d} М" if target.get("enabled") else "ВЫКЛЮЧЕН"
            cr.set_font_size(9.5)
            cr.set_source_rgb(0.68, 0.54, 1.0) if target.get("enabled") else cr.set_source_rgb(0.52, 0.56, 0.65)
            e_n = cr.text_extents(top_sub)
            cr.move_to(cx - e_n.width * 0.5, cy - 28); cr.show_text(top_sub)

            t_str = f"{target['hour']:02d}:{target['minute']:02d}"
            cr.set_font_size(38.0); cr.set_source_rgb(0.97, 0.98, 1.0)
            ext = cr.text_extents(t_str)
            cr.move_to(cx - ext.width * 0.5, cy + 8); cr.show_text(t_str)

            bot_sub = f"{target.get('label', 'Будильник')} · {day_lbl}"
            cr.set_font_size(11.0); cr.set_source_rgba(0.62, 0.66, 0.76, 0.9)
            ext2 = cr.text_extents(bot_sub)
            cr.move_to(cx - ext2.width * 0.5, cy + 30); cr.show_text(bot_sub)

    def _on_draw(self, _w, cr):
        alloc = self.get_allocation()
        w, h = alloc.width, alloc.height
        cx, cy = w * 0.5, h * 0.5
        r = max(95.0, min(w, h) * 0.34)

        cr.set_source_rgb(0.055, 0.059, 0.071)
        cr.rectangle(0, 0, w, h); cr.fill()

        # Базовое кольцо трека
        cr.set_source_rgba(1, 1, 1, 0.06); cr.set_line_width(5.0)
        cr.new_sub_path(); cr.arc(cx, cy, r, 0, 6.283); cr.stroke()

        # 96 тактических рисок
        for i in range(96):
            ang = math.pi * 0.5 + (i / 96.0) * 2.0 * math.pi
            is_q = (i % 24 == 0); is_h = (i % 4 == 0)
            r_in = r - (12 if is_q else (8 if is_h else 4))
            cr.set_source_rgba(1, 1, 1, 0.50 if is_q else (0.22 if is_h else 0.08))
            cr.set_line_width(1.6 if is_q else 1.0)
            cr.move_to(cx + math.cos(ang) * r_in, cy + math.sin(ang) * r_in)
            cr.line_to(cx + math.cos(ang) * r, cy + math.sin(ang) * r); cr.stroke()

        cr.select_font_face("Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
        cr.set_font_size(10.5); cr.set_source_rgba(0.58, 0.62, 0.72, 0.85)
        for lbl, hr in [("00", 0), ("06", 6), ("12", 12), ("18", 18)]:
            a = self._hm_to_angle(hr, 0)
            ext = cr.text_extents(lbl)
            cr.move_to(cx + math.cos(a) * (r - 24) - ext.width * 0.5, cy + math.sin(a) * (r - 24) + ext.height * 0.4)
            cr.show_text(lbl)

        now = _local_now()
        a_now = self._hm_to_angle(now.hour, now.minute)
        target = self.selected_alarm
        if not target and self.alarms:
            target = next((a for a in self.alarms if a.get("enabled")), self.alarms[0])

        # Чистая дуга строго по окружности (new_sub_path убирает хорду через центр)
        if target:
            a_t = self._hm_to_angle(target["hour"], target["minute"])
            grad = cairo.LinearGradient(cx - r, cy, cx + r, cy)
            grad.add_color_stop_rgba(0.0, 0.98, 0.72, 0.26, 0.92)
            grad.add_color_stop_rgba(1.0, 0.58, 0.38, 0.98, 0.92)
            cr.set_source(grad); cr.set_line_width(5.0); cr.set_line_cap(cairo.LINE_CAP_ROUND)
            cr.new_sub_path(); cr.arc(cx, cy, r, a_now, a_t); cr.stroke()

        # Маркеры остальных будильников
        self._pin_hits = []
        for a in self.alarms:
            if target and a["id"] == target["id"]: continue
            ang_a = self._hm_to_angle(a["hour"], a["minute"])
            px, py = cx + math.cos(ang_a) * r, cy + math.sin(ang_a) * r
            self._pin_hits.append((a, px, py))
            en = a.get("enabled", False)
            cr.set_source_rgba(0.65, 0.48, 1.0, 0.85 if en else 0.30)
            cr.arc(px, py, 4.8, 0, 6.283); cr.fill()
            cr.set_font_size(9.5); cr.set_source_rgba(0.72, 0.76, 0.85, 0.85 if en else 0.40)
            lt = f"{a['hour']:02d}:{a['minute']:02d}"; ext = cr.text_extents(lt)
            cr.move_to(cx + math.cos(ang_a) * (r + 20) - ext.width * 0.5, cy + math.sin(ang_a) * (r + 20) + 3.5)
            cr.show_text(lt)

        # Точка СЕЙЧАС
        nx, ny = cx + math.cos(a_now) * r, cy + math.sin(a_now) * r
        cr.set_source_rgb(1.0, 1.0, 1.0); cr.arc(nx, ny, 4.2, 0, 6.283); cr.fill()
        cr.set_font_size(8.5); cr.set_source_rgba(0.85, 0.88, 0.95, 0.85)
        nt = f"СЕЙЧАС {now.strftime('%H:%M')}"; next_ext = cr.text_extents(nt)
        cr.move_to(cx + math.cos(a_now) * (r + 20) - next_ext.width * 0.5, cy + math.sin(a_now) * (r + 20) + 3)
        cr.show_text(nt)

        if target:
            a_t = self._hm_to_angle(target["hour"], target["minute"])
            kx, ky = cx + math.cos(a_t) * r, cy + math.sin(a_t) * r
            cr.set_source_rgba(0.55, 0.36, 0.96, 0.30); cr.arc(kx, ky, 15, 0, 6.283); cr.fill()
            cr.set_source_rgb(0.96, 0.97, 0.99); cr.arc(kx, ky, 7.0, 0, 6.283); cr.fill()
            cr.set_source_rgb(0.49, 0.23, 0.93); cr.arc(kx, ky, 3.2, 0, 6.283); cr.fill()

            tot_m, day_lbl = next_alarm_delta(target, now)
            top_sub = f"ЧЕРЕЗ {tot_m // 60} Ч {tot_m % 60:02d} М" if target.get("enabled") else "ВЫКЛЮЧЕН"
            cr.set_font_size(9.5)
            cr.set_source_rgb(0.68, 0.54, 1.0) if target.get("enabled") else cr.set_source_rgb(0.52, 0.56, 0.65)
            e_n = cr.text_extents(top_sub)
            cr.move_to(cx - e_n.width * 0.5, cy - 28); cr.show_text(top_sub)

            t_str = f"{target['hour']:02d}:{target['minute']:02d}"
            cr.set_font_size(38.0); cr.set_source_rgb(0.97, 0.98, 1.0)
            ext = cr.text_extents(t_str)
            cr.move_to(cx - ext.width * 0.5, cy + 8); cr.show_text(t_str)

            bot_sub = f"{target.get('label', 'Будильник')} · {day_lbl}"
            cr.set_font_size(11.0); cr.set_source_rgba(0.62, 0.66, 0.76, 0.9)
            ext2 = cr.text_extents(bot_sub)
            cr.move_to(cx - ext2.width * 0.5, cy + 30); cr.show_text(bot_sub)
