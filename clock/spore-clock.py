#!/usr/bin/env python3
import os, sys, time, datetime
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


sys.path.insert(0, "/opt/spore")
sys.path.insert(0, "/home/rusl0n/spore/clock")

import gi
gi.require_version("Gtk", "3.0")
from gi.repository import Gtk, Gdk, GLib
import cairo

from clock_backend import (
    load_cfg, save_cfg, add_timer, toggle_timer,
    delete_timer, timer_remaining, CATALOG_CITIES, DEFAULT_PRESETS
)
from world_map import WorldMapWidget
from alarm_dial import AlarmDialWidget
from alarm_tab import build_alarm_view
from stopwatch_tab import build_stopwatch_view
from timer_tab import build_timer_view
from director_mode import attach_director
from city_telemetry import calc_sun_times, fetch_city_extra_async

CSS = b"""
window, .main-bg { background-color: #0c0d10; color: #f1f3f5; font-family: "Inter", "Sans", sans-serif; }
.header-bar { background-color: #0c0d10; border-bottom: 1px solid rgba(255,255,255,0.07); padding: 10px 18px; }
.seg-box { background-color: #14161c; border: 1px solid rgba(255,255,255,0.08); border-radius: 999px; padding: 3px; }
.seg-btn { background: transparent; border: none; border-radius: 999px; padding: 5px 14px; color: #8c92a4; font-weight: 600; font-size: 12.5px; box-shadow: none; }
.seg-btn:hover { color: #e2e5ec; }
.seg-btn.active { background-color: #21242e; color: #ffffff; border: 1px solid rgba(255,255,255,0.12); }
.btn-pill-white { background-color: #f3f4f6; color: #0b0c0e; border: none; border-radius: 999px; padding: 8px 26px; font-weight: 700; font-size: 13.5px; box-shadow: none; }
.btn-pill-white:hover { background-color: #ffffff; }
.btn-chip { background-color: #15171e; color: #d5d9e2; border: 1px solid rgba(255,255,255,0.09); border-radius: 8px; padding: 5px 11px; font-size: 12px; font-weight: 600; box-shadow: none; }
.btn-chip:hover { background-color: #1e212b; border-color: rgba(255,255,255,0.2); }
.btn-accent { background-color: #6d28d9; color: #ffffff; border: none; border-radius: 8px; padding: 6px 14px; font-weight: 600; font-size: 12.5px; box-shadow: none; }
.btn-danger { background-color: rgba(220,38,38,0.16); color: #f87171; border: 1px solid rgba(220,38,38,0.3); border-radius: 8px; padding: 5px 10px; font-size: 12px; box-shadow: none; }
.card { background-color: #12141a; border: 1px solid rgba(255,255,255,0.08); border-radius: 12px; padding: 12px 14px; }
.telemetry-card { background-color: rgba(16,18,24,0.95); border: 1px solid rgba(124,58,237,0.55); border-radius: 14px; padding: 14px 16px; }
.search-overlay { background-color: rgba(15,17,23,0.96); border: 1px solid rgba(255,255,255,0.14); border-radius: 12px; padding: 8px; }
entry.omni-search, entry.omni-search:focus, entry.omni-search:backdrop {
    background-color: #101218;
    background-image: none;
    color: #f4f4f6;
    caret-color: #a78bfa;
    border: 1px solid rgba(255,255,255,0.09);
    border-radius: 10px;
    padding: 0 38px 0 10px;
    min-height: 30px;
    font-size: 12px;
    box-shadow: none;
    outline: none;
    transition: border-color 140ms ease, background-color 140ms ease;
}
entry.omni-search:focus {
    background-color: #141720;
    border-color: rgba(139,92,246,0.65);
}
entry.omni-search image.left {
    color: #6b7280;
    margin-right: 6px;
}
entry.omni-search selection {
    background-color: rgba(139,92,246,0.45);
    color: #ffffff;
}
button.city-item, button.city-item:focus {
    background-color: transparent;
    background-image: none;
    border: 1px solid transparent;
    border-radius: 10px;
    padding: 8px 10px;
    margin: 0;
    box-shadow: none;
    transition: all 120ms ease;
}
button.city-item:hover {
    background-color: rgba(255,255,255,0.055);
    border-color: rgba(255,255,255,0.07);
}
button.city-item:active { background-color: rgba(139,92,246,0.16); }

button.btn-cta-pill, button.btn-cta-pill:focus {
    background-color: #f4f4f6;
    background-image: none;
    color: #0b0c0e;
    border: 1px solid transparent;
    border-radius: 999px;
    padding: 9px 20px;
    font-weight: 600;
    font-size: 12.5px;
    letter-spacing: 0.2px;
    box-shadow: none;
    transition: all 150ms ease;
}
button.btn-cta-pill label { color: #0b0c0e; font-weight: 600; transition: color 150ms ease; }
button.btn-cta-pill:hover { background-color: #7c3aed; border-color: rgba(167,139,250,0.45); }
button.btn-cta-pill:hover label { color: #ffffff; }
button.btn-cta-pill:active { background-color: #5b21b6; }

button.btn-danger-pill, button.btn-danger-pill:focus {
    background-color: rgba(239,68,68,0.12);
    background-image: none;
    color: #f87171;
    border: 1px solid rgba(239,68,68,0.32);
    border-radius: 999px;
    padding: 9px 20px;
    font-weight: 600;
    font-size: 12.5px;
    letter-spacing: 0.2px;
    box-shadow: none;
    transition: all 150ms ease;
}
button.btn-danger-pill label { color: #f87171; transition: color 150ms ease; }
button.btn-danger-pill:hover { background-color: rgba(239,68,68,0.26); border-color: rgba(248,113,113,0.65); }
button.btn-danger-pill:hover label { color: #ffffff; }
button.btn-danger-pill:active { background-color: #dc2626; }

button.btn-icon-ghost, button.btn-icon-ghost:focus {
    min-width: 28px;
    min-height: 28px;
    padding: 0;
    margin: 0;
    background-color: rgba(255,255,255,0.05);
    background-image: none;
    color: #8c92a4;
    border: 1px solid rgba(255,255,255,0.09);
    border-radius: 999px;
    box-shadow: none;
    transition: all 140ms ease;
}
button.btn-icon-ghost image { color: #8c92a4; margin: 0; padding: 0; transition: color 140ms ease; }
button.btn-icon-ghost:hover { background-color: rgba(239,68,68,0.18); border-color: rgba(239,68,68,0.45); }
button.btn-icon-ghost:hover image { color: #f87171; }
button.btn-icon-ghost:active { background-color: rgba(239,68,68,0.32); }
.scrub-dock {
    background-color: #111318;
    border: 1px solid rgba(255,255,255,0.08);
    border-radius: 14px;
    padding: 6px 14px;
}
button.reset-pill, button.reset-pill:focus {
    background-color: #191c25;
    background-image: none;
    color: #e4e4e7;
    border: 1px solid rgba(255,255,255,0.12);
    border-radius: 999px;
    padding: 3px 15px;
    min-height: 24px;
    font-size: 11.5px;
    font-weight: 600;
    box-shadow: none;
    transition: all 140ms ease;
}
button.reset-pill label { color: #e4e4e7; font-weight: 600; }
button.reset-pill:hover {
    background-color: #7c3aed;
    border-color: rgba(167,139,250,0.5);
}
button.reset-pill:hover label { color: #ffffff; }
button.reset-pill:active { background-color: #5b21b6; }

scrolledwindow undershoot.top, scrolledwindow undershoot.bottom,
scrolledwindow overshoot.top, scrolledwindow overshoot.bottom {
    background: none;
    background-image: none;
    border: none;
    box-shadow: none;
}
scrolledwindow scrollbar trough {
    background: transparent;
    border: none;
}
scrolledwindow scrollbar slider {
    background-color: rgba(255,255,255,0.14);
    border-radius: 999px;
    min-width: 4px;
}
scrolledwindow scrollbar slider:hover {
    background-color: rgba(255,255,255,0.28);
}

.alarm-selected { border-color: rgba(139,92,246,0.65); background-color: #151822; }
.day-pill-on { background-color: rgba(139,92,246,0.22); color: #c4b5fd; border: 1px solid rgba(139,92,246,0.45); border-radius: 6px; padding: 2px 6px; font-size: 10px; font-weight: 700; }
.day-pill-off { color: #525866; padding: 2px 5px; font-size: 10px; font-weight: 600; }
switch { min-width: 40px; min-height: 22px; background-color: #1e222d; border-radius: 999px; border: 1px solid rgba(255,255,255,0.08); }
switch:checked { background-color: #7c3aed; border-color: rgba(167,139,250,0.5); }
switch slider { background-color: #f4f4f6; background-image: none; border-radius: 999px; }

button.day-chip-on, button.day-chip-on:focus {
    background-color: rgba(139,92,246,0.22); background-image: none; color: #c4b5fd;
    border: 1px solid rgba(139,92,246,0.45); border-radius: 7px; padding: 3px 0; font-size: 10.5px; font-weight: 700; box-shadow: none;
}
button.day-chip-off, button.day-chip-off:focus {
    background-color: rgba(255,255,255,0.03); background-image: none; color: #6b7280;
    border: 1px solid rgba(255,255,255,0.06); border-radius: 7px; padding: 3px 0; font-size: 10.5px; font-weight: 600; box-shadow: none;
}
button.day-chip-off:hover { background-color: rgba(255,255,255,0.08); color: #e4e4e7; }
separator { background-color: rgba(255,255,255,0.09); min-width: 1px; }
.dark-panel { background-color: #0e0f12; }
.dark-pad { background-color: #0e0f12; padding: 14px; }

togglebutton.day-circle, togglebutton.day-circle:focus {
    min-width: 32px; min-height: 32px; padding: 0; border-radius: 999px;
    background-color: #161821; background-image: none; color: #7e8596;
    border: 1px solid rgba(255,255,255,0.07); font-size: 11px; font-weight: 700; box-shadow: none;
}
togglebutton.day-circle:checked {
    background-color: #7c3aed; color: #ffffff; border-color: rgba(167,139,250,0.55);
}
togglebutton.day-circle:checked label { color: #ffffff; }
.muted { color: #7e8596; font-size: 11.5px; }
.big-digits { font-size: 52px; font-weight: 700; color: #f8fafc; }
.kbd { background-color: #1b1e26; border: 1px solid rgba(255,255,255,0.12); border-radius: 5px; padding: 1px 6px; font-size: 10.5px; color: #9aa1b2; }
"""

DAYS_RU = ["Понедельник", "Вторник", "Среда", "Четверг", "Пятница", "Суббота", "Воскресенье"]
MONTHS_RU = ["января", "февраля", "марта", "апреля", "мая", "июня", "июля", "августа", "сентября", "октября", "ноября", "декабря"]

def _bind_cursor(widget, name="pointer"):
    widget.add_events(Gdk.EventMask.ENTER_NOTIFY_MASK | Gdk.EventMask.LEAVE_NOTIFY_MASK)
    def _set(w, n):
        win = w.get_window()
        if win:
            win.set_cursor(Gdk.Cursor.new_from_name(w.get_display(), n))
    widget.connect("enter-notify-event", lambda w, _e: (_set(w, name), False)[1])
    widget.connect("leave-notify-event", lambda w, _e: (_set(w, "default"), False)[1])

class OverlapMatrixWidget(Gtk.DrawingArea):
    def __init__(self, on_select_city=None, on_remove_city=None, on_hover_city=None):
        super().__init__()
        self.set_size_request(315, -1)
        self.add_events(
            Gdk.EventMask.POINTER_MOTION_MASK |
            Gdk.EventMask.BUTTON_PRESS_MASK |
            Gdk.EventMask.LEAVE_NOTIFY_MASK |
            Gdk.EventMask.SCROLL_MASK
        )
        self.connect("draw", self._on_draw)
        self.connect("motion-notify-event", self._on_motion)
        self.connect("button-press-event", self._on_press)
        self.connect("leave-notify-event", self._on_leave)
        self.connect("scroll-event", self._on_scroll)
        self.cities = []
        self.offset_hours = 0.0
        self.on_select_city = on_select_city
        self.on_remove_city = on_remove_city
        self.on_hover_city = on_hover_city
        self._hover_idx = -1
        self._hover_del = False
        self._hover_alphas = {}; self._removing_name = None; self._rem_prog = 0.0
        self._row_boxes = []
        self._scroll_y = 0.0
        self._target_scroll = 0.0
        self._anim_id = None

    def _ensure_anim(self):
        if self._anim_id is None:
            self._anim_id = GLib.timeout_add(8, self._tick_anim)

    def _set_cur(self, name):
        win = self.get_window()
        if win and getattr(self, "_cur", None) != name:
            self._cur = name
            win.set_cursor(Gdk.Cursor.new_from_name(self.get_display(), name))

    def _on_scroll(self, _w, ev):
        alloc = self.get_allocation()
        total_h = len(self.cities) * 64
        max_scroll = max(0.0, total_h - (alloc.height - 54))
        step = -72.0 if ev.direction == Gdk.ScrollDirection.UP else 72.0
        self._target_scroll = max(0.0, min(max_scroll, self._target_scroll + step))
        self._ensure_anim()
        return True

    def _tick_anim(self):
        active = False
        diff = self._target_scroll - self._scroll_y
        if abs(diff) > 0.35:
            self._scroll_y += diff * 0.22
            active = True
        else:
            self._scroll_y = self._target_scroll

        if self._removing_name is not None:
            self._rem_prog = min(1.0, self._rem_prog + 0.055)
            if self._rem_prog >= 0.99:
                rem_target = next((x for x in self.cities if x["name"] == self._removing_name), None)
                self._removing_name = None
                self._rem_prog = 0.0
                self._hover_idx = -1
                if rem_target and self.on_remove_city:
                    self.on_remove_city(rem_target)
            active = True

        for i in range(len(self.cities)):
            target = 1.0 if i == self._hover_idx else 0.0
            cur = self._hover_alphas.get(i, 0.0)
            if abs(target - cur) > 0.015:
                self._hover_alphas[i] = cur + (target - cur) * 0.24
                active = True
            else:
                self._hover_alphas[i] = target

        self.queue_draw()
        if not active:
            self._anim_id = None
            return False
        return True

    def _on_leave(self, _w, _e):
        if self._hover_idx != -1 or self._hover_del:
            self._hover_idx = -1; self._hover_del = False
            self._set_cur("default")
            if self.on_hover_city: self.on_hover_city(None)
            self._ensure_anim()
        return False

    def _on_motion(self, _w, ev):
        hi, hd, hov_city = -1, False, None
        for idx, c, y0, y1, del_rect in self._row_boxes:
            if y0 <= ev.y <= y1:
                hi = idx; hov_city = c
                dx, dy, dw, dh = del_rect
                if dx <= ev.x <= dx + dw and dy <= ev.y <= dy + dh:
                    hd = True
                break
        if hi != self._hover_idx or hd != self._hover_del:
            prev_idx = self._hover_idx
            self._hover_idx, self._hover_del = hi, hd
            self._set_cur("pointer" if hi != -1 else "default")
            if prev_idx != hi and self.on_hover_city:
                self.on_hover_city(hov_city)
            self._ensure_anim()
        return False

    def _on_press(self, _w, ev):
        if ev.button != 1: return False
        for idx, c, y0, y1, del_rect in self._row_boxes:
            if y0 <= ev.y <= y1:
                dx, dy, dw, dh = del_rect
                if dx <= ev.x <= dx + dw and dy <= ev.y <= dy + dh:
                    if self.on_remove_city and len(self.cities) > 1 and self._removing_name is None:
                        self._removing_name = c["name"]
                        self._rem_prog = 0.01
                        if self.on_hover_city: self.on_hover_city(None)
                        self._ensure_anim()
                elif self.on_select_city:
                    if self.on_hover_city: self.on_hover_city(None)
                    self.on_select_city(c)
                return True
        return False

    def _on_draw(self, _w, cr):
        alloc = self.get_allocation()
        w, h = alloc.width, alloc.height
        cr.set_source_rgb(0.055, 0.059, 0.072)
        cr.rectangle(0, 0, w, h); cr.fill()
        cr.set_source_rgba(1, 1, 1, 0.06); cr.set_line_width(1.0)
        cr.move_to(0, 0); cr.line_to(0, h); cr.stroke()

        utc_now = datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(hours=self.offset_hours)
        local_now = datetime.datetime.now(_get_local_tz())
        cr.select_font_face("Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
        cr.set_font_size(10.5); cr.set_source_rgb(0.55, 0.58, 0.66)
        cr.move_to(16, 26); cr.show_text(f"ИЗБРАННЫЕ ГОРОДА  ·  {len(self.cities)}")
        self._row_boxes = []
        if not self.cities: return

        total_h = len(self.cities) * 64
        max_scroll = max(0.0, total_h - (h - 54))
        self._scroll_y = max(0.0, min(max_scroll, self._scroll_y))
        self._target_scroll = max(0.0, min(max_scroll, self._target_scroll))
        cr.save(); cr.rectangle(0, 40, w, h - 46); cr.clip()
        pad_x = 20; bar_w = w - pad_x * 2; y = 44 - self._scroll_y

        for idx, c in enumerate(self.cities):
            is_rem = (self._removing_name == c["name"])
            rp = self._rem_prog if is_rem else 0.0
            slide_p = min(1.0, rp / 0.48)
            slide_ease = 1.0 - (1.0 - slide_p) ** 3
            coll_raw = max(0.0, min(1.0, (rp - 0.28) / 0.72))
            coll_ease = coll_raw * coll_raw * (3.0 - 2.0 * coll_raw)
            step_h = 64.0 * (1.0 - coll_ease)
            row_h = 56
            if y + row_h < 38: y += step_h; continue
            if y > h: break
            ha = self._hover_alphas.get(idx, 0.0)
            cr.save()
            if is_rem:
                cr.translate(w * 1.05 * slide_ease, 0.0)
            cdt = utc_now.astimezone(ZoneInfo(c["tz"]))
            t_str = cdt.strftime("%H:%M")
            dh = round((cdt.utcoffset().total_seconds() - local_now.utcoffset().total_seconds()) / 3600.0, 1)
            diff_s = f"{dh:+.0f} ч" if dh.is_integer() else f"{dh:+.1f} ч"
            cur_h = cdt.hour + cdt.minute / 60.0

            self._rrect(cr, 12, y, w - 24, row_h, 11)
            cr.set_source_rgb(0.072 + 0.023 * ha, 0.078 + 0.027 * ha, 0.098 + 0.037 * ha); cr.fill_preserve()
            cr.set_source_rgba(0.55, 0.36, 0.96, 0.055 + 0.50 * ha); cr.set_line_width(1.0 + 0.15 * ha); cr.stroke()

            cr.set_source_rgb(0.91 + 0.07 * ha, 0.93 + 0.06 * ha, 0.96 + 0.04 * ha)
            cr.set_font_size(12.2); cr.move_to(pad_x, y + 21); cr.show_text(c["name"])
            name_w = cr.text_extents(c["name"]).width

            cr.set_font_size(9.0); b_ext = cr.text_extents(diff_s)
            bx = pad_x + name_w + 8; by = y + 10; bw = b_ext.width + 10
            self._rrect(cr, bx, by, bw, 15, 7.5); cr.set_source_rgba(1, 1, 1, 0.06 + 0.03 * ha); cr.fill()
            cr.set_source_rgb(0.60, 0.64, 0.74); cr.move_to(bx + 5, by + 10.5); cr.show_text(diff_s)

            del_rect = (w - 38, y + 9, 18, 18)
            right_off = 24.0 * ha if len(self.cities) > 1 else 0.0
            if ha > 0.02 and len(self.cities) > 1:
                dx, dy, dw, dh_r = del_rect
                is_del_h = (idx == self._hover_idx and self._hover_del)
                cr.arc(dx + dw * 0.5, dy + dh_r * 0.5, 9.0, 0, 6.283)
                cr.set_source_rgba(0.94, 0.27, 0.27, (0.30 if is_del_h else 0.15) * ha); cr.fill()
                cr.set_source_rgba(0.98, 0.48, 0.48, ha) if is_del_h else cr.set_source_rgba(0.75, 0.78, 0.85, ha)
                cr.set_line_width(1.3)
                cr.move_to(dx + 6, dy + 6); cr.line_to(dx + 12, dy + 12)
                cr.move_to(dx + 12, dy + 6); cr.line_to(dx + 6, dy + 12); cr.stroke()

            cr.set_font_size(13.0); ext = cr.text_extents(t_str)
            cr.set_source_rgb(0.94 - 0.18 * ha, 0.95 - 0.31 * ha, 0.98 + 0.02 * ha)
            cr.move_to(w - pad_x - ext.width - right_off, y + 21.5); cr.show_text(t_str)

            by_bar = y + 36; bh_bar = 5.0
            self._rrect(cr, pad_x, by_bar, bar_w, bh_bar, 2.5)
            grad = cairo.LinearGradient(pad_x, 0, pad_x + bar_w, 0)
            grad.add_color_stop_rgba(0.00, 0.14, 0.17, 0.26, 0.85)
            grad.add_color_stop_rgba(0.22, 0.24, 0.22, 0.38, 0.85)
            grad.add_color_stop_rgba(0.29, 0.82, 0.48, 0.24, 0.78)
            grad.add_color_stop_rgba(0.48, 0.96, 0.68, 0.26, 0.88)
            grad.add_color_stop_rgba(0.68, 0.90, 0.45, 0.26, 0.80)
            grad.add_color_stop_rgba(0.76, 0.52, 0.27, 0.48, 0.78)
            grad.add_color_stop_rgba(0.84, 0.20, 0.22, 0.34, 0.85)
            grad.add_color_stop_rgba(1.00, 0.14, 0.17, 0.26, 0.85)
            cr.set_source(grad); cr.fill()

            cx = pad_x + (cur_h / 24.0) * bar_w
            cr.set_source_rgba(1.0, 1.0, 1.0, 0.25 + 0.15 * ha); cr.arc(cx, by_bar + bh_bar * 0.5, 6.0, 0, 6.283); cr.fill()
            cr.set_source_rgb(1.0, 1.0, 1.0); cr.arc(cx, by_bar + bh_bar * 0.5, 3.3, 0, 6.283); cr.fill()
            cr.restore()
            if not is_rem:
                self._row_boxes.append((idx, c, max(40, y), min(h - 6, y + row_h), del_rect))
            y += step_h

        cr.restore()
        fade = cairo.LinearGradient(0, h - 24, 0, h)
        fade.add_color_stop_rgba(0.0, 0.055, 0.059, 0.072, 0.0)
        fade.add_color_stop_rgba(1.0, 0.055, 0.059, 0.072, 0.95)
        cr.set_source(fade); cr.rectangle(1, h - 24, w - 1, 24); cr.fill()
        if max_scroll > 0:
            sb_h = max(28.0, ((h - 54) / total_h) * (h - 54))
            sb_y = 44 + (self._scroll_y / max_scroll) * ((h - 54) - sb_h)
            self._rrect(cr, w - 5, sb_y, 2.5, sb_h, 1.2); cr.set_source_rgba(1, 1, 1, 0.18); cr.fill()

    @staticmethod
    def _rrect(cr, x, y, w, h, r):
        cr.new_sub_path()
        cr.arc(x + w - r, y + r, r, -1.5708, 0); cr.arc(x + w - r, y + h - r, r, 0, 1.5708)
        cr.arc(x + r, y + h - r, r, 1.5708, 3.1416); cr.arc(x + r, y + r, r, 3.1416, 4.7124); cr.close_path()

class TacticalScrubScale(Gtk.DrawingArea):
    def __init__(self, on_change):
        super().__init__()
        self.set_size_request(-1, 26)
        self.set_hexpand(True)
        self.val = 0.0
        self.target_val = 0.0
        self._anim_id = None
        self.on_change = on_change
        self._drag = False
        self.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.BUTTON_RELEASE_MASK |
                        Gdk.EventMask.POINTER_MOTION_MASK | Gdk.EventMask.SCROLL_MASK)
        self.connect("draw", self._draw)
        self.connect("button-press-event", self._press)
        self.connect("button-release-event", lambda _w, _e: setattr(self, "_drag", False))
        self.connect("motion-notify-event", self._motion)
        self.connect("scroll-event", self._scroll)
        _bind_cursor(self, "ew-resize")

    def set_value(self, v, smooth=False):
        clamped = max(-12.0, min(12.0, round(float(v) * 2.0) / 2.0))
        self.target_val = clamped
        if not smooth:
            self.val = clamped
            self.queue_draw()
            self.on_change(self.val)
        elif self._anim_id is None:
            self._anim_id = GLib.timeout_add(8, self._tick_anim)

    def _tick_anim(self):
        diff = self.target_val - self.val
        if abs(diff) > 0.02:
            self.val += diff * 0.22
            self.queue_draw()
            self.on_change(self.val)
            return True
        self.val = self.target_val
        self.queue_draw()
        self.on_change(self.val)
        self._anim_id = None
        return False

    def _x_to_val(self, x):
        w = max(1, self.get_allocation().width - 20)
        ratio = max(0.0, min(1.0, (x - 10.0) / w))
        return round((-12.0 + ratio * 24.0) * 2.0) / 2.0

    def _press(self, _w, ev):
        if ev.button == 1:
            if ev.type == Gdk.EventType._2BUTTON_PRESS:
                self.set_value(0.0, smooth=True)
                return True
            self._drag = True
            self.set_value(self._x_to_val(ev.x), smooth=False)
        return True

    def _motion(self, _w, ev):
        if self._drag:
            self.set_value(self._x_to_val(ev.x), smooth=False)
        return False

    def _scroll(self, _w, ev):
        step = 0.5 if ev.direction == Gdk.ScrollDirection.UP else -0.5
        self.set_value(self.target_val + step, smooth=True)
        return True

    def _draw(self, _w, cr):
        alloc = self.get_allocation()
        w, h = alloc.width, alloc.height
        pad = 10.0
        usable = max(1.0, w - pad * 2)
        cx0 = pad + usable * 0.5
        cur_x = pad + ((self.val + 12.0) / 24.0) * usable

        if abs(self.val) > 0.03:
            cr.set_source_rgba(0.49, 0.23, 0.93, 0.24)
            cr.rectangle(min(cx0, cur_x), 4, abs(cur_x - cx0), h - 8)
            cr.fill()

        for i in range(49):
            x = pad + (i / 48.0) * usable
            is_zero = (i == 24)
            is_major = (i % 6 == 0)
            is_hour = (i % 2 == 0)
            th = 14 if is_zero else (10 if is_major else (7 if is_hour else 4))
            y0 = (h - th) * 0.5
            if is_zero:
                cr.set_source_rgba(1, 1, 1, 0.65); cr.set_line_width(1.6)
            elif is_major:
                cr.set_source_rgba(1, 1, 1, 0.28); cr.set_line_width(1.1)
            else:
                cr.set_source_rgba(1, 1, 1, 0.11); cr.set_line_width(1.0)
            cr.move_to(x, y0); cr.line_to(x, y0 + th); cr.stroke()

        cr.set_source_rgb(0.65, 0.45, 1.0)
        cr.set_line_width(2.2)
        cr.move_to(cur_x, 2); cr.line_to(cur_x, h - 2); cr.stroke()
        cr.arc(cur_x, 3, 2.5, 0, 6.283); cr.fill()

class SporeClockApp(Gtk.Window):
    def __init__(self, initial_tab="world"):
        super().__init__(title="Часы")
        self.set_default_size(940, 560)
        self.set_position(Gtk.WindowPosition.CENTER)

        prov = Gtk.CssProvider()
        prov.load_from_data(CSS)
        Gtk.StyleContext.add_provider_for_screen(
            Gdk.Screen.get_default(), prov, Gtk.STYLE_PROVIDER_PRIORITY_USER
        )

        self.cfg = load_cfg()
        self.selected_city = None
        self.sw_running = False
        self.sw_start = 0.0
        self.sw_elapsed = 0.0
        self.timer_sec = 300

        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        root.get_style_context().add_class("main-bg")
        self.add(root)

        hdr = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        hdr.get_style_context().add_class("header-bar")
        root.pack_start(hdr, False, False, 0)

        seg = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=4)
        seg.get_style_context().add_class("seg-box")
        seg.set_halign(Gtk.Align.CENTER)
        hdr.pack_start(seg, True, True, 0)

        self.stack = Gtk.Stack()
        self.stack.set_transition_type(Gtk.StackTransitionType.CROSSFADE)
        self.stack.set_transition_duration(220)
        root.pack_start(self.stack, True, True, 0)

        self.tab_btns = {}
        tabs = [("world", "Мировые"), ("alarm", "Будильник"), ("stopwatch", "Секундомер"), ("timer", "Таймер")]
        for key, label in tabs:
            b = Gtk.Button(label=label)
            b.get_style_context().add_class("seg-btn")
            _bind_cursor(b, "pointer")
            b.connect("clicked", lambda _w, k=key: self.switch_tab(k))
            seg.pack_start(b, False, False, 0)
            self.tab_btns[key] = b

        self.header_search_wrap = Gtk.Overlay()
        self.header_search_wrap.set_valign(Gtk.Align.CENTER)

        self.search_entry = Gtk.Entry()
        self.search_entry.set_placeholder_text("Поиск города...")
        self.search_entry.set_width_chars(20)
        self.search_entry.set_icon_from_icon_name(Gtk.EntryIconPosition.PRIMARY, "edit-find-symbolic")
        self.search_entry.get_style_context().add_class("omni-search")

        self.search_kbd = Gtk.Label(label="Ctrl+K")
        self.search_kbd.get_style_context().add_class("kbd")
        self.search_kbd.set_halign(Gtk.Align.END)
        self.search_kbd.set_valign(Gtk.Align.CENTER)
        self.search_kbd.set_margin_end(7)

        self.search_clear_btn = Gtk.Button.new_from_icon_name("window-close-symbolic", Gtk.IconSize.MENU)
        self.search_clear_btn.get_style_context().add_class("btn-icon-ghost")
        self.search_clear_btn.set_size_request(22, 22)
        self.search_clear_btn.set_halign(Gtk.Align.END)
        self.search_clear_btn.set_valign(Gtk.Align.CENTER)
        self.search_clear_btn.set_margin_end(5)
        self.search_clear_btn.set_no_show_all(True)
        self.search_clear_btn.connect("clicked", lambda _w: self.toggle_search(False))
        _bind_cursor(self.search_clear_btn, "pointer")

        self.search_entry.connect("focus-in-event", self._on_search_focus_in)
        self.search_entry.connect("focus-out-event", self._on_search_focus_out)
        self.search_entry.connect("changed", self._on_search_changed)
        self.search_entry.connect("activate", lambda _w: self._select_city_card(self._last_matches[0]) if getattr(self, "_last_matches", []) else None)

        self.header_search_wrap.add(self.search_entry)
        self.header_search_wrap.add_overlay(self.search_kbd)
        self.header_search_wrap.add_overlay(self.search_clear_btn)
        self.header_search_wrap.set_overlay_pass_through(self.search_kbd, True)
        hdr.pack_end(self.header_search_wrap, False, False, 0)

        self.stack.add_named(self._build_world_tab(), "world")
        self.stack.add_named(self._build_alarm_tab(), "alarm")
        self.stack.add_named(self._build_stopwatch_tab(), "stopwatch")
        self.stack.add_named(self._build_timer_tab(), "timer")

        self.connect("key-press-event", self._on_key)
        self.switch_tab(initial_tab if initial_tab in self.tab_btns else "world")
        GLib.timeout_add(150, self._tick)

    def switch_tab(self, key):
        order = ["world", "alarm", "stopwatch", "timer"]
        cur = self.stack.get_visible_child_name()
        if cur in order and key in order and cur != key:
            t_type = Gtk.StackTransitionType.SLIDE_LEFT if order.index(key) > order.index(cur) else Gtk.StackTransitionType.SLIDE_RIGHT
            self.stack.set_transition_type(t_type)
        self.stack.set_visible_child_name(key)
        for k, b in self.tab_btns.items():
            ctx = b.get_style_context()
            ctx.add_class("active") if k == key else ctx.remove_class("active")
        self.header_search_wrap.set_visible(key == "world")

    def _build_world_tab(self):
        wrap = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL)
        left = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        wrap.pack_start(left, True, True, 0)

        overlay = Gtk.Overlay()
        left.pack_start(overlay, True, True, 0)

        self.world_map = WorldMapWidget(on_city_click=self._select_city_card)
        self.world_map.cities = self.cfg.get("cities", [])
        overlay.add(self.world_map)

        scrub_bar = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        scrub_bar.get_style_context().add_class("scrub-dock")
        scrub_bar.set_margin_start(14); scrub_bar.set_margin_end(14)
        scrub_bar.set_margin_top(6); scrub_bar.set_margin_bottom(12)
        left.pack_start(scrub_bar, False, False, 0)

        self.scrub_lbl = Gtk.Label(xalign=0)
        self.scrub_lbl.set_size_request(112, -1)
        self.scrub_lbl.set_markup("<span foreground='#8b8f9c' size='10500'>Сдвиг:</span> <b>Сейчас</b>")
        scrub_bar.pack_start(self.scrub_lbl, False, False, 0)

        self.scrubber = TacticalScrubScale(self._on_scrub)
        scrub_bar.pack_start(self.scrubber, True, True, 0)

        reset_s = Gtk.Button(label="Сейчас")
        reset_s.get_style_context().add_class("reset-pill")
        reset_s.connect("clicked", lambda _w: self.scrubber.set_value(0.0, smooth=True))
        _bind_cursor(reset_s, "pointer")
        scrub_bar.pack_end(reset_s, False, False, 0)

        self.right_stack = Gtk.Stack()
        self.right_stack.set_size_request(315, -1)
        self.right_stack.set_transition_duration(140)
        self.right_stack.set_interpolate_size(True)

        self.overlap_widget = OverlapMatrixWidget(on_select_city=self._select_city_card, on_remove_city=self._remove_fav_direct, on_hover_city=self._on_hover_fav_city)
        self.overlap_widget.cities = self.cfg.get("cities", [])
        self.right_stack.add_named(self.overlap_widget, "overlap")

        self.search_panel = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        self.search_panel.set_margin_start(14); self.search_panel.set_margin_end(4)
        self.search_panel.set_margin_top(14); self.search_panel.set_margin_bottom(14)

        sh_top = Gtk.Box(spacing=8)
        sh_lbl = Gtk.Label(xalign=0); sh_lbl.set_markup("<b>ПОИСК ГОРОДА</b>")
        sh_cls = Gtk.Button.new_from_icon_name("window-close-symbolic", Gtk.IconSize.MENU); sh_cls.get_style_context().add_class("btn-icon-ghost")
        sh_cls.connect("clicked", lambda _w: self.toggle_search(False))
        _bind_cursor(sh_cls, "pointer")
        sh_top.pack_start(sh_lbl, True, True, 0); sh_cls.set_size_request(28, 28); sh_cls.set_margin_end(10); sh_cls.set_valign(Gtk.Align.CENTER); sh_cls.set_halign(Gtk.Align.CENTER); sh_top.pack_end(sh_cls, False, False, 0)
        self.search_panel.pack_start(sh_top, False, False, 0)



        self.search_hint = Gtk.Label(label="ПОПУЛЯРНЫЕ ГОРОДА", xalign=0)
        self.search_hint.get_style_context().add_class("muted")
        self.search_panel.pack_start(self.search_hint, False, False, 0)

        sc_sr = Gtk.ScrolledWindow()
        sc_sr.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        self.sc_sr = sc_sr
        self._sr_target_y = 0.0
        self._sr_anim_id = None
        sc_sr.add_events(Gdk.EventMask.SCROLL_MASK | Gdk.EventMask.SMOOTH_SCROLL_MASK)
        sc_sr.connect("scroll-event", self._on_sr_scroll)
        self.search_results = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        self.search_results.set_margin_end(12)
        sc_sr.add(self.search_results)
        self.search_panel.pack_start(sc_sr, True, True, 0)
        self.right_stack.add_named(self.search_panel, "search")

        self.telemetry_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        self.telemetry_box.set_margin_start(14); self.telemetry_box.set_margin_end(14)
        self.telemetry_box.set_margin_top(14); self.telemetry_box.set_margin_bottom(14)
        self.right_stack.add_named(self.telemetry_box, "city")
        self.right_stack.add_named(Gtk.Box(), "blank")

        wrap.pack_end(self.right_stack, False, False, 0)
        return wrap

    def _sync_search_suffix(self):
        has_txt = bool(self.search_entry.get_text().strip())
        if has_txt:
            self.search_kbd.hide()
            self.search_clear_btn.show()
        elif self.search_entry.has_focus():
            self.search_kbd.hide()
            self.search_clear_btn.hide()
        else:
            self.search_clear_btn.hide()
            self.search_kbd.show()

    def _on_search_focus_in(self, _w, _e):
        self._sync_search_suffix()
        self._open_search_panel()
        return False

    def _on_search_focus_out(self, _w, _e):
        GLib.idle_add(self._sync_search_suffix)
        return False

    def _open_search_panel(self):
        if self.right_stack.get_visible_child_name() != "search":
            self.right_stack.set_transition_type(Gtk.StackTransitionType.SLIDE_LEFT)
            self.right_stack.set_visible_child_name("search")
            self._on_search_changed(self.search_entry)

    def toggle_search(self, show):
        if show:
            self._open_search_panel()
            GLib.idle_add(self.search_entry.grab_focus)
        else:
            self.search_entry.set_text("")
            self._close_city_panel()

    def _close_city_panel(self):
        self._sync_search_suffix()
        self.selected_city = None
        self.city_extra = {}
        self.world_map.grab_focus()
        self.right_stack.set_transition_type(Gtk.StackTransitionType.SLIDE_RIGHT)
        self.right_stack.set_visible_child_name("overlap")
        self.world_map.reset_view()

    def _on_sr_scroll(self, _w, ev):
        adj = self.sc_sr.get_vadjustment()
        if not getattr(self, "_sr_anim_id", None):
            self._sr_target_y = adj.get_value()
        dy = 0.0
        if ev.direction == Gdk.ScrollDirection.UP: dy = -95.0
        elif ev.direction == Gdk.ScrollDirection.DOWN: dy = 95.0
        elif ev.direction == Gdk.ScrollDirection.SMOOTH:
            ok, _dx, sdy = ev.get_scroll_deltas()
            if ok: dy = sdy * 45.0
        if dy == 0.0:
            return False
        max_y = max(0.0, adj.get_upper() - adj.get_page_size())
        self._sr_target_y = max(0.0, min(max_y, self._sr_target_y + dy))
        if self._sr_anim_id is None:
            def _tick_sr():
                cur = adj.get_value()
                diff = self._sr_target_y - cur
                if abs(diff) > 0.4:
                    adj.set_value(cur + diff * 0.22)
                    return True
                adj.set_value(self._sr_target_y)
                self._sr_anim_id = None
                return False
            self._sr_anim_id = GLib.timeout_add(8, _tick_sr)
        return True

    def _on_search_changed(self, entry):
        self._sync_search_suffix()
        q = entry.get_text().strip().lower().replace("ё", "е")
        for ch in self.search_results.get_children():
            self.search_results.remove(ch)

        if not q:
            self.search_hint.set_text("ПОПУЛЯРНЫЕ ГОРОДА")
            pop_names = [
                "Таллин", "Лондон", "Нью-Йорк", "Токио", "Дубай", "Берлин",
                "Сеул", "Сингапур", "Париж", "Сидней", "Амстердам", "Стамбул",
                "Сан-Франциско", "Торонто", "Цюрих", "Гонконг", "Бангкок",
                "Алматы", "Минск", "Рига", "Хельсинки", "Стокгольм"
            ]
            by_name = {c["name"]: c for c in CATALOG_CITIES}
            matches = [by_name[n] for n in pop_names if n in by_name]
        else:
            self.search_hint.set_text("РЕЗУЛЬТАТЫ ПОИСКА")
            matches = [
                c for c in CATALOG_CITIES
                if q in c["name"].lower().replace("ё", "е") or q in c.get("country", "").lower().replace("ё", "е") or q in c["tz"].lower()
            ][:30]

        self._last_matches = matches
        self._sr_target_y = 0.0
        utc_now = datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(hours=self.world_map.offset_hours)
        local_now = datetime.datetime.now(_get_local_tz())

        for c in matches:
            try:
                cdt = utc_now.astimezone(ZoneInfo(c["tz"]))
                t_str = cdt.strftime("%H:%M")
                dh = round((cdt.utcoffset().total_seconds() - local_now.utcoffset().total_seconds()) / 3600.0, 1)
                diff_s = f"{dh:+.0f} ч" if dh.is_integer() else f"{dh:+.1f} ч"
            except Exception:
                t_str, diff_s = "--:--", ""

            row = Gtk.Button()
            row.get_style_context().add_class("city-item")
            box = Gtk.Box(spacing=10)

            left_v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
            nl = Gtk.Label(xalign=0)
            nl.set_markup(f"<span size='10500' weight='bold' foreground='#f4f4f6'>{c['name']}</span>")
            cl = Gtk.Label(label=c.get("country", ""), xalign=0)
            cl.get_style_context().add_class("muted")
            left_v.pack_start(nl, False, False, 0)
            left_v.pack_start(cl, False, False, 0)

            right_v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=1)
            tl = Gtk.Label(xalign=1)
            tl.set_markup(f"<span size='11500' weight='bold' foreground='#ffffff'>{t_str}</span>")
            dl = Gtk.Label(xalign=1)
            dl.set_markup(f"<span size='8500' foreground='#8b8f9c'>{diff_s}</span>")
            right_v.pack_start(tl, False, False, 0)
            right_v.pack_start(dl, False, False, 0)

            box.pack_start(left_v, True, True, 0)
            box.pack_end(right_v, False, False, 0)
            row.add(box)
            row.add_events(Gdk.EventMask.SCROLL_MASK | Gdk.EventMask.SMOOTH_SCROLL_MASK)
            row.connect("scroll-event", self._on_sr_scroll)
            row.connect("clicked", lambda _w, city=c: self._select_city_card(city))
            _bind_cursor(row, "pointer")
            self.search_results.pack_start(row, False, False, 0)

        self.search_results.show_all()

    def _tick_telemetry_clock(self):
        c = self.selected_city
        if not c or not getattr(self, "_hud_time_lbl", None):
            return
        utc_now = datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(hours=self.world_map.offset_hours)
        local_now = datetime.datetime.now(_get_local_tz())
        cdt = utc_now.astimezone(ZoneInfo(c["tz"]))
        t_str = cdt.strftime("%H:%M:%S")
        diff_h = round((cdt.utcoffset().total_seconds() - local_now.utcoffset().total_seconds()) / 3600.0, 1)
        diff_str = f"{diff_h:+.0f} ч" if diff_h.is_integer() else f"{diff_h:+.1f} ч"
        self._hud_time_lbl.set_markup(f"<span size='22000' weight='bold'>{t_str}</span>  <span foreground='#a78bfa' weight='bold'>{diff_str}</span>")

    def _select_city_card(self, city):
        if "lat" not in city or "lon" not in city:
            match = next((x for x in CATALOG_CITIES if x["name"] == city["name"] or x["tz"] == city["tz"]), None)
            if match:
                city = {**match, **city}
        self.selected_city = city
        self.city_extra = {}
        was_city = (self.right_stack.get_visible_child_name() == "city")
        self.world_map.preview_city = city
        self.world_map.focus_on(city["lon"], city["lat"], zoom=6.2)
        if was_city:
            self.right_stack.set_transition_duration(140)
            self.right_stack.set_transition_type(Gtk.StackTransitionType.SLIDE_LEFT)
            self.right_stack.set_visible_child_name("blank")
            def _slide_next_city():
                self._refresh_telemetry_card()
                self.right_stack.set_transition_duration(130)
                self.right_stack.set_transition_type(Gtk.StackTransitionType.SLIDE_LEFT)
                self.right_stack.set_visible_child_name("city")
                return False
            GLib.timeout_add(130, _slide_next_city)
        else:
            self._refresh_telemetry_card()
            self.right_stack.set_transition_duration(140)
            self.right_stack.set_transition_type(Gtk.StackTransitionType.SLIDE_LEFT)
            self.right_stack.set_visible_child_name("city")
        fetch_city_extra_async(city, lambda data, target=city: GLib.idle_add(self._apply_city_extra, target, data))

    def _apply_city_extra(self, target, data):
        if self.selected_city and self.selected_city["name"] == target["name"]:
            self.city_extra = data
            self._refresh_telemetry_card()
        return False

    def _refresh_telemetry_card(self):
        c = self.selected_city
        if not c:
            return
        for ch in self.telemetry_box.get_children():
            self.telemetry_box.remove(ch)

        utc_now = datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(hours=self.world_map.offset_hours)
        local_now = datetime.datetime.now(_get_local_tz())
        cdt = utc_now.astimezone(ZoneInfo(c["tz"]))
        t_str = cdt.strftime("%H:%M:%S")
        d_str = f"{DAYS_RU[cdt.weekday()]}, {cdt.day} {MONTHS_RU[cdt.month - 1]}"
        diff_h = round((cdt.utcoffset().total_seconds() - local_now.utcoffset().total_seconds()) / 3600.0, 1)
        diff_str = f"{diff_h:+.0f} ч" if diff_h.is_integer() else f"{diff_h:+.1f} ч"
        sr, ss, day_len = calc_sun_times(c["lat"], c["lon"], c["tz"], utc_now)

        hdr = Gtk.Box(spacing=8)
        title = Gtk.Label(xalign=0)
        title.set_markup(f"<span size='14500' weight='bold'>{c['name']}</span>")
        hdr.pack_start(title, True, True, 0)
        close_b = Gtk.Button.new_from_icon_name("window-close-symbolic", Gtk.IconSize.MENU)
        close_b.get_style_context().add_class("btn-icon-ghost")
        close_b.connect("clicked", lambda _w: self._close_city_panel())
        close_b.set_size_request(28, 28); close_b.set_valign(Gtk.Align.CENTER); close_b.set_halign(Gtk.Align.CENTER); hdr.pack_end(close_b, False, False, 0)
        self.telemetry_box.pack_start(hdr, False, False, 0)

        sub = Gtk.Label(label=f"{c.get('country', '')} · {c['tz']}", xalign=0)
        sub.get_style_context().add_class("muted")
        self.telemetry_box.pack_start(sub, False, False, 0)

        # Время и дата
        time_card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=3)
        time_card.get_style_context().add_class("card")
        tl = Gtk.Label(xalign=0)
        self._hud_time_lbl = tl
        tl.set_markup(f"<span size='22000' weight='bold'>{t_str}</span>  <span foreground='#a78bfa' weight='bold'>{diff_str}</span>")
        dl = Gtk.Label(label=f"{d_str} · Восход {sr} / Закат {ss}", xalign=0)
        dl.get_style_context().add_class("muted")
        time_card.pack_start(tl, False, False, 0)
        time_card.pack_start(dl, False, False, 0)
        self.telemetry_box.pack_start(time_card, False, False, 0)

        # 3 метрики из Wikidata (Население, Площадь, Высота / Основание)
        stats_card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        stats_card.get_style_context().add_class("card")
        ex_lbl = self.city_extra.get("extra_lbl", "Световой день")
        ex_val = self.city_extra.get("extra_val", day_len)
        rows = [
            ("Население", self.city_extra.get("population", "—" if self.city_extra.get("done") else "Загрузка...")),
            ("Площадь", self.city_extra.get("area", "—" if self.city_extra.get("done") else "Загрузка...")),
            (ex_lbl, ex_val),
        ]
        for k, v in rows:
            r = Gtk.Box(spacing=8)
            kl = Gtk.Label(label=k, xalign=0); kl.get_style_context().add_class("muted")
            vl = Gtk.Label(label=v, xalign=1); vl.set_markup(f"<b>{v}</b>")
            r.pack_start(kl, True, True, 0); r.pack_end(vl, False, False, 0)
            stats_card.pack_start(r, False, False, 0)
        self.telemetry_box.pack_start(stats_card, False, False, 0)

        # Мини-описание города
        summary = self.city_extra.get("summary")
        if summary:
            sc = Gtk.ScrolledWindow()
            sc.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
            info_lbl = Gtk.Label(label=summary, xalign=0, yalign=0)
            info_lbl.set_line_wrap(True)
            info_lbl.set_max_width_chars(32)
            info_lbl.get_style_context().add_class("muted")
            sc.add(info_lbl)
            self.telemetry_box.pack_start(sc, True, True, 0)

        is_fav = any(x["name"] == c["name"] for x in self.cfg.get("cities", []))
        if not is_fav:
            add_b = Gtk.Button(label="+ Добавить в избранное")
            add_b.get_style_context().add_class("btn-cta-pill")
            add_b.connect("clicked", lambda _w, city=c: self._add_fav_city(city))
            self.telemetry_box.pack_end(add_b, False, False, 0)
        else:
            rem_b = Gtk.Button(label="Убрать из избранного")
            rem_b.get_style_context().add_class("btn-danger-pill")
            rem_b.connect("clicked", lambda _w, city=c: self._remove_fav_city(city))
            self.telemetry_box.pack_end(rem_b, False, False, 0)

        for w in self.telemetry_box.get_children():
            if isinstance(w, Gtk.Button): _bind_cursor(w, "pointer")
            elif isinstance(w, Gtk.Box):
                for c2 in w.get_children():
                    if isinstance(c2, Gtk.Button): _bind_cursor(c2, "pointer")
        self.telemetry_box.show_all()

    def _add_fav_city(self, city):
        if not any(x["name"] == city["name"] for x in self.cfg["cities"]):
            self.cfg["cities"].append(dict(city))
            save_cfg(self.cfg)
        self.world_map.cities = self.cfg["cities"]
        self.overlap_widget.cities = self.cfg["cities"]
        self.selected_city = None
        self.city_extra = {}
        self.world_map.reset_view()
        self.right_stack.set_transition_duration(130)
        self.right_stack.set_transition_type(Gtk.StackTransitionType.SLIDE_RIGHT)
        self.right_stack.set_visible_child_name("blank")
        def _slide_in_favs():
            self.right_stack.set_transition_type(Gtk.StackTransitionType.SLIDE_RIGHT)
            self.right_stack.set_visible_child_name("overlap")
            self.overlap_widget.queue_draw()
            return False
        GLib.timeout_add(130, _slide_in_favs)

    def _on_hover_fav_city(self, city):
        self.world_map.set_hover_city(city)

    def _remove_fav_direct(self, city):
        self.cfg["cities"] = [x for x in self.cfg["cities"] if x["name"] != city["name"]]
        save_cfg(self.cfg)
        self.world_map.cities = self.cfg["cities"]
        self.overlap_widget.cities = self.cfg["cities"]
        self.world_map.queue_draw()
        self.overlap_widget.queue_draw()

    def _remove_fav_city(self, city):
        self.cfg["cities"] = [x for x in self.cfg["cities"] if x["name"] != city["name"]]
        save_cfg(self.cfg)
        self.world_map.cities = self.cfg["cities"]
        self.overlap_widget.cities = self.cfg["cities"]
        self._close_city_panel()

    def _on_scrub(self, val):
        self.world_map.set_offset(val)
        self.overlap_widget.offset_hours = val
        if abs(val) < 0.1:
            self.scrub_lbl.set_markup("<span foreground='#8b8f9c' size='10500'>Сдвиг:</span> <b>Сейчас</b>")
        else:
            self.scrub_lbl.set_markup(f"<span foreground='#8b8f9c' size='10500'>Сдвиг:</span> <span foreground='#a78bfa' weight='bold'>{val:+.1f} ч</span>")
        self.world_map.queue_draw()
        self.overlap_widget.queue_draw()

    def _build_timer_tab(self):
        return build_timer_view(self)

    def _build_stopwatch_tab(self):
        return build_stopwatch_view(self)

    def _toggle_sw(self, _w=None):
        if self.sw_running:
            self.sw_elapsed += time.monotonic() - self.sw_start; self.sw_running = False; self.sw_btn.set_label("Старт")
        else:
            self.sw_start = time.monotonic(); self.sw_running = True; self.sw_btn.set_label("Пауза")

    def _reset_sw(self, _w=None):
        self.sw_running = False; self.sw_elapsed = 0.0; self.sw_btn.set_label("Старт"); self.sw_lbl.set_text("00:00.00")

    def _build_alarm_tab(self):
        return build_alarm_view(self, _bind_cursor)

    def _on_key(self, _w, ev):
        if (ev.state & Gdk.ModifierType.CONTROL_MASK) and ev.keyval in (Gdk.KEY_k, Gdk.KEY_K, Gdk.KEY_Cyrillic_el, Gdk.KEY_Cyrillic_EL):
            self.switch_tab("world"); self.toggle_search(True); return True
        if ev.keyval == Gdk.KEY_Escape:
            if self.right_stack.get_visible_child_name() != 'overlap':
                self.toggle_search(False); return True
            self.close(); return True
        return False

    def _tick(self):
        now = time.time()
        cur_tab = self.stack.get_visible_child_name()
        if cur_tab == "stopwatch" and self.sw_running:
            el = self.sw_elapsed + (time.monotonic() - self.sw_start)
            mm, rem = divmod(el, 60.0)
            self.sw_lbl.set_text(f"{int(mm):02d}:{rem:05.2f}")
        elif cur_tab == "timer":
            if getattr(self, "_timer_canvas", None): self._timer_canvas.ensure_anim()
        elif cur_tab == "world":
            if self.selected_city and self.right_stack.get_visible_child_name() == "city":
                self._tick_telemetry_clock()
            cur_min = int(now // 60)
            if getattr(self, "_last_drawn_min", None) != cur_min:
                self._last_drawn_min = cur_min
                self.world_map.queue_draw()
                self.overlap_widget.queue_draw()
        return True

def main():
    tab = sys.argv[1] if len(sys.argv) > 1 else "world"
    app = SporeClockApp(initial_tab=tab)
    app.connect("destroy", Gtk.main_quit)
    attach_director(app)
    app.show_all()
    app.world_map.set_can_focus(True)
    app.world_map.grab_focus()
    Gtk.main()

if __name__ == "__main__":
    main()
