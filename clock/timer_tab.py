import math, time, datetime
import gi
gi.require_version("Gtk", "3.0")
from gi.repository import Gtk, Gdk
import cairo
from clock_backend import (
    load_cfg, save_cfg, add_timer, toggle_timer,
    delete_timer, timer_remaining
)

def _fmt_hms(sec):
    sec = max(0, int(math.ceil(sec)))
    h, rem = divmod(sec, 3600)
    m, s = divmod(rem, 60)
    return f"{h:02d}:{m:02d}:{s:02d}"

class TimerCanvas(Gtk.DrawingArea):
    def __init__(self, app):
        super().__init__()
        self.app = app
        self.set_hexpand(True); self.set_vexpand(True)
        self.add_events(
            Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.BUTTON_RELEASE_MASK |
            Gdk.EventMask.POINTER_MOTION_MASK | Gdk.EventMask.LEAVE_NOTIFY_MASK |
            Gdk.EventMask.SCROLL_MASK
        )
        self.connect("draw", self._draw)
        self.connect("button-press-event", self._press)
        self.connect("button-release-event", lambda _w, _e: setattr(self, "_drag_ruler", False))
        self.connect("motion-notify-event", self._motion)
        self.connect("scroll-event", self._scroll)
        self.connect("leave-notify-event", lambda _w, _e: setattr(self, "_hover", None) or self.queue_draw())

        init_s = max(5, min(86399, getattr(app, "timer_sec", 300) or 300))
        h, rem = divmod(init_s, 3600)
        m, s = divmod(rem, 60)
        self._hms = list((h, m, s))
        self._active_col = 1
        self._col_rects = list()
        self._ruler_rect = (0.0, 0.0, 100.0, 20.0)
        self._drag_ruler = False
        self._selected_id = None
        self._hover = None
        self._hits = dict()
        self._hist_hits = list()
        self._pulse = 0.0
        self._anim_id = None
        self._vis_bar = 0.0
        self._vis_frac = 0.0
        self._last_setup_frac = 0.05
        self._launching = False
        self._mode_a = 0.0
        self._btn_anim = {"pri": 0.0, "sec": 0.0, "press": None, "press_t": 0.0}

    def ensure_anim(self):
        if self._anim_id is None:
            self._anim_id = self.add_tick_callback(self._tick)

    def _setup_sec(self):
        return max(1, self._hms[0] * 3600 + self._hms[1] * 60 + self._hms[2])

    def _set_from_sec(self, sec):
        sec = max(5, min(86399, int(sec)))
        h, rem = divmod(sec, 3600); m, s = divmod(rem, 60)
        self._hms = list((h, m, s))
        self.app.timer_sec = sec

    def _active_timer(self):
        timers = self.app.cfg.get("timers", list())
        if not timers:
            return None
        if self._selected_id:
            for t in timers:
                if t["id"] == self._selected_id:
                    return t
        self._selected_id = timers[0]["id"]
        return timers[0]

    def _tick(self, _w, _fc):
        active = False
        cur = self._active_timer()
        t_mode = 1.0 if cur is not None else 0.0
        if abs(t_mode - self._mode_a) > 0.005:
            self._mode_a += (t_mode - self._mode_a) * 0.18; active = True
        else:
            self._mode_a = t_mode

        if cur is not None:
            dur = max(1.0, float(cur.get("duration", 300)))
            rem = timer_remaining(cur, time.time())
            t_frac = max(0.0, min(1.0, rem / dur))
            if self._launching:
                self._vis_frac += (1.0 - self._vis_frac) * 0.22
                if self._vis_frac >= 0.995:
                    self._vis_frac = 1.0; self._launching = False
                active = True
            elif abs(t_frac - self._vis_frac) > 0.0005:
                self._vis_frac += (t_frac - self._vis_frac) * 0.20; active = True
            else:
                self._vis_frac = t_frac
            if cur.get("running") or rem <= 0.05:
                self._pulse = (self._pulse + 0.05) % 6.2832; active = True

        for bk in ("pri", "sec"):
            th = 1.0 if self._hover == bk else 0.0
            if abs(th - self._btn_anim[bk]) > 0.01:
                self._btn_anim[bk] += (th - self._btn_anim[bk]) * 0.25; active = True
            else:
                self._btn_anim[bk] = th

        if self._btn_anim["press_t"] > 0.01:
            self._btn_anim["press_t"] = max(0.0, self._btn_anim["press_t"] - 0.14); active = True

        self.queue_draw()
        if not active:
            self._anim_id = None; return False
        return True

    def _step_col(self, idx, delta):
        mods = (24, 60, 60)
        self._hms[idx] = (self._hms[idx] + delta) % mods[idx]
        if not any(self._hms):
            self._hms[2] = 5
        self.app.timer_sec = self._setup_sec()
        self.ensure_anim()

    def _scroll(self, _w, ev):
        if self._active_timer() is not None:
            return False
        delta = 1 if ev.direction == Gdk.ScrollDirection.UP else -1
        for idx, (x0, y0, cw, ch) in enumerate(self._col_rects):
            if x0 <= ev.x <= x0 + cw and y0 <= ev.y <= y0 + ch:
                self._active_col = idx; self._step_col(idx, delta); return True
        self._step_col(self._active_col, delta); return True

    def _motion(self, _w, ev):
        if self._drag_ruler and self._active_timer() is None:
            rx, ry, rw, rh = self._ruler_rect
            ratio = max(0.0, min(1.0, (ev.x - rx) / max(1.0, rw)))
            raw_s = 5 + int(round((ratio ** 1.6) * (86400 - 5) / 60.0)) * 60
            self._set_from_sec(max(5, min(86400, raw_s)))
            self.ensure_anim(); return True

        hb = next((k for k, (x, y, w, h) in self._hits.items() if x <= ev.x <= x + w and y <= ev.y <= y + h), None)
        if not hb:
            for idx, (x, y, w, h) in enumerate(self._hist_hits):
                if x <= ev.x <= x + w and y <= ev.y <= y + h:
                    hb = f"hist_{idx}"; break
        if hb != self._hover:
            self._hover = hb
            win = self.get_window()
            if win: win.set_cursor(Gdk.Cursor.new_from_name(self.get_display(), "pointer" if hb else "default"))
            self.ensure_anim()
        return False

    def _press(self, _w, ev):
        if ev.button != 1 or ev.type != Gdk.EventType.BUTTON_PRESS:
            return False
        for name, (x, y, w, h) in self._hits.items():
            if x <= ev.x <= x + w and y <= ev.y <= y + h:
                self._btn_anim["press"] = name; self._btn_anim["press_t"] = 1.0
                self._on_btn(name); self.ensure_anim(); return True

        if self._active_timer() is None:
            for idx, (x, y, w, h) in enumerate(self._hist_hits):
                if x <= ev.x <= x + w and y <= ev.y <= y + h:
                    hist = self.app.cfg.get("timer_history", list())
                    if idx < len(hist):
                        self._set_from_sec(hist[idx].get("seconds", 300)); self.ensure_anim()
                    return True
            for idx, (x0, y0, cw, ch) in enumerate(self._col_rects):
                if x0 <= ev.x <= x0 + cw and y0 <= ev.y <= y0 + ch:
                    self._active_col = idx; self.queue_draw(); return True
            rx, ry, rw, rh = self._ruler_rect
            if rx - 8 <= ev.x <= rx + rw + 8 and ry <= ev.y <= ry + rh:
                self._drag_ruler = True
                ratio = max(0.0, min(1.0, (ev.x - rx) / max(1.0, rw)))
                raw_s = 5 + int(round((ratio ** 1.6) * (86400 - 5) / 60.0)) * 60
                self._set_from_sec(max(5, min(86400, raw_s))); self.ensure_anim(); return True
        return False

    def _on_btn(self, name):
        cur = self._active_timer()
        if name.startswith("inc_"):
            idx = int(name.split("_")[1]); self._active_col = idx; self._step_col(idx, 1)
        elif name.startswith("dec_"):
            idx = int(name.split("_")[1]); self._active_col = idx; self._step_col(idx, -1)
        elif name.startswith("add_"):
            self._set_from_sec(self._setup_sec() + int(name.split("_")[1]))
        elif name == "pri":
            if cur is None:
                sec = self._setup_sec()
                hist = self.app.cfg.setdefault("timer_history", list())
                hist[:] = list(x for x in hist if x.get("seconds") != sec)
                hist.insert(0, {"seconds": sec, "at": datetime.datetime.now().strftime("%H:%M")})
                del hist[5:]; save_cfg(self.app.cfg)
                self._vis_frac = self._last_setup_frac
                self._launching = True
                add_timer(sec, label="Таймер", autostart=True)
                self.app.cfg = load_cfg()
                if self.app.cfg.get("timers"):
                    self._selected_id = self.app.cfg["timers"][-1]["id"]
            else:
                rem = timer_remaining(cur, time.time())
                if rem <= 0.05:
                    dur = cur.get("duration", 300)
                    delete_timer(cur["id"]); self._vis_frac = 0.05; self._launching = True
                    add_timer(dur, label="Таймер", autostart=True); self.app.cfg = load_cfg()
                    if self.app.cfg.get("timers"): self._selected_id = self.app.cfg["timers"][-1]["id"]
                else:
                    toggle_timer(cur["id"]); self.app.cfg = load_cfg()
        elif name == "sec" and cur is not None:
            _, _, rw, _ = self._ruler_rect
            self._vis_bar = max(6.0, rw * self._vis_frac)
            self._launching = False
            delete_timer(cur["id"]); self.app.cfg = load_cfg()
            self._selected_id = None

    def _draw(self, _w, cr):
        alloc = self.get_allocation(); w, h = alloc.width, alloc.height
        cr.set_source_rgb(0.055, 0.059, 0.071); cr.rectangle(0, 0, w, h); cr.fill()

        now_ts = time.time(); cur = self._active_timer()
        self._hits = dict(); self._col_rects = list(); self._hist_hits = list()
        cr.select_font_face("Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)

        cx = w * 0.5; cy = h * 0.42
        ma = self._mode_a
        setup_a = max(0.0, 1.0 - ma)
        act_a = ma

        if setup_a > 0.01:
            hist = self.app.cfg.get("timer_history", list())[:5]
            if hist:
                cr.set_font_size(8.2); cr.set_source_rgba(0.54, 0.50, 0.72, 0.85 * setup_a)
                nlbl = "НЕДАВНИЕ"; cr.move_to(cx - cr.text_extents(nlbl).width * 0.5, 16.0 - (1.0 - setup_a) * 6.0); cr.show_text(nlbl)
                chips = list(_fmt_hms(x.get("seconds", 300)) for x in hist)
                cr.set_font_size(10.0)
                tot_w = sum(cr.text_extents(c).width + 22.0 for c in chips) + (len(chips) - 1) * 8.0
                hx = cx - tot_w * 0.5; hy = 24.0 - (1.0 - setup_a) * 8.0
                for idx_h, c_txt in enumerate(chips):
                    cw_c = cr.text_extents(c_txt).width + 22.0; is_hh = (self._hover == f"hist_{idx_h}")
                    self._rrect(cr, hx, hy, cw_c, 26.0, 13.0)
                    cr.set_source_rgba(0.14, 0.12, 0.22, setup_a) if is_hh else cr.set_source_rgba(0.095, 0.088, 0.145, setup_a); cr.fill_preserve()
                    cr.set_source_rgba(0.65, 0.48, 1.0, (0.65 if is_hh else 0.24) * setup_a); cr.set_line_width(1.0); cr.stroke()
                    cr.set_source_rgba(0.82, 0.76, 0.98, setup_a); cr.move_to(hx + 11.0, hy + 17.0); cr.show_text(c_txt)
                    if cur is None: self._hist_hits.append((hx, hy, cw_c, 26.0))
                    hx += cw_c + 8.0

        is_done = False; cs_val = 0
        if cur is None:
            disp_hms = self._hms
        else:
            rem_s = max(0.0, timer_remaining(cur, now_ts)); is_done = (rem_s <= 0.05)
            sec_i = int(rem_s)
            cs_val = int((rem_s - sec_i) * 100)
            hh, r_m = divmod(sec_i, 3600); mm, ss = divmod(r_m, 60)
            disp_hms = (hh, mm, ss)

        col_w = 112.0; gap = 28.0
        x0 = cx - (col_w * 3.0 + gap * 2.0) * 0.5
        titles = ("ЧАСЫ", "МИНУТЫ", "СЕКУНДЫ")
        for i in range(3):
            xc = x0 + i * (col_w + gap); is_act = (self._active_col == i)
            if cur is None: self._col_rects.append((xc, cy - 64.0, col_w, 128.0))

            if setup_a > 0.01:
                inc_r = (xc + 24.0, cy - 76.0, col_w - 48.0, 22.0)
                if cur is None: self._hits[f"inc_{i}"] = inc_r
                cr.set_font_size(12.0)
                cr.set_source_rgba(0.75, 0.62, 1.0, 0.95 * setup_a) if (is_act or self._hover == f"inc_{i}") else cr.set_source_rgba(0.45, 0.49, 0.58, 0.55 * setup_a)
                ue = cr.text_extents("^"); cr.move_to(xc + (col_w - ue.width) * 0.5, cy - 60.0); cr.show_text("^")

                cr.set_font_size(8.5)
                cr.set_source_rgba(0.78, 0.72, 1.0, 0.95 * setup_a) if is_act else cr.set_source_rgba(0.52, 0.56, 0.65, 0.85 * setup_a)
                le = cr.text_extents(titles[i]); cr.move_to(xc + (col_w - le.width) * 0.5, cy - 42.0); cr.show_text(titles[i])

                dec_r = (xc + 24.0, cy + 32.0, col_w - 48.0, 22.0)
                if cur is None: self._hits[f"dec_{i}"] = dec_r
                cr.set_font_size(12.0)
                cr.set_source_rgba(0.75, 0.62, 1.0, 0.95 * setup_a) if (is_act or self._hover == f"dec_{i}") else cr.set_source_rgba(0.45, 0.49, 0.58, 0.55 * setup_a)
                de = cr.text_extents("v"); cr.move_to(xc + (col_w - de.width) * 0.5, cy + 46.0); cr.show_text("v")

            val_s = f"{disp_hms[i]:02d}"
            cr.set_font_size(58.0); ve = cr.text_extents(val_s)
            if is_done:
                cr.set_source_rgba(0.99, 0.78, 0.30, 0.65 + 0.35 * math.sin(self._pulse))
            elif cur is None and not is_act:
                cr.set_source_rgb(0.86 + 0.12 * act_a, 0.88 + 0.10 * act_a, 0.94 + 0.06 * act_a)
            else:
                cr.set_source_rgb(0.98, 0.98, 1.0)
            cr.move_to(xc + (col_w - ve.width) * 0.5, cy + 16.0); cr.show_text(val_s)

            if i < 2:
                cr.set_font_size(46.0); cr.set_source_rgba(0.70, 0.74, 0.82, 0.85)
                cr.move_to(xc + col_w + gap * 0.5 - 6.0, cy + 12.0); cr.show_text(":")
            elif act_a > 0.01:
                cr.set_font_size(30.0)
                cr.set_source_rgba(0.68, 0.54, 1.0, 0.95 * act_a)
                cr.move_to(xc + col_w - 10.0 + (1.0 - act_a) * 10.0, cy + 15.0)
                cr.show_text(f".{cs_val:02d}")

        rw = min(560.0, w - 96.0); rx0 = cx - rw * 0.5; ry = cy + 72.0
        self._ruler_rect = (rx0, ry - 14.0, rw, 28.0)
        for ti in range(81):
            tx = rx0 + (ti / 80.0) * rw; is_maj = (ti % 10 == 0); th = 14.0 if is_maj else 7.0
            cr.set_source_rgba(1, 1, 1, 0.35 if is_maj else 0.14); cr.set_line_width(1.2 if is_maj else 1.0)
            cr.move_to(tx, ry - th * 0.5); cr.line_to(tx, ry + th * 0.5); cr.stroke()

        sec_tot = self._setup_sec()
        if cur is None:
            fill_frac = max(0.0, min(1.0, ((sec_tot - 5.0) / (86400.0 - 5.0)) ** (1.0 / 1.6)))
            self._last_setup_frac = fill_frac
            t_bar = max(6.0, rw * fill_frac)
            if abs(t_bar - self._vis_bar) > 0.3:
                self._vis_bar += (t_bar - self._vis_bar) * 0.22; self.ensure_anim()
            else:
                self._vis_bar = t_bar
            bar_w = self._vis_bar
        else:
            bar_w = max(0.0, rw * self._vis_frac)

        if bar_w > 1.0:
            self._rrect(cr, rx0, ry - 3.0, bar_w, 6.0, 3.0); cr.set_source_rgb(0.60, 0.42, 1.0); cr.fill()
            cr.set_source_rgba(0.65, 0.48, 1.0, 0.35); cr.arc(rx0 + bar_w, ry, 8.0, 0, 6.283); cr.fill()
            cr.set_source_rgb(0.98, 0.98, 1.0); cr.arc(rx0 + bar_w, ry, 4.0, 0, 6.283); cr.fill()

        if setup_a > 0.01:
            cr.set_font_size(9.0); cr.set_source_rgba(0.54, 0.58, 0.68, 0.88 * setup_a)
            cr.move_to(rx0, ry + 18.0); cr.show_text("мин 00:05")
            max_lbl = "макс 24:00"; cr.move_to(rx0 + rw - cr.text_extents(max_lbl).width, ry + 18.0); cr.show_text(max_lbl)

            chips_add = ((60, "+1 мин"), (300, "+5 мин"), (600, "+10 мин"), (900, "+15 мин"))
            cw_a, ch_a, gap_a = 76.0, 28.0, 10.0
            ax = cx - (len(chips_add) * cw_a + (len(chips_add) - 1) * gap_a) * 0.5
            ay = ry + 34.0 + (1.0 - setup_a) * 8.0
            for add_s, lbl_a in chips_add:
                key = f"add_{add_s}"
                if cur is None: self._hits[key] = (ax, ay, cw_a, ch_a)
                is_h = (self._hover == key)
                self._rrect(cr, ax, ay, cw_a, ch_a, 14.0)
                cr.set_source_rgba(0.11, 0.12, 0.16, setup_a) if is_h else cr.set_source_rgba(0.078, 0.084, 0.108, setup_a); cr.fill_preserve()
                cr.set_source_rgba(0.62, 0.44, 1.0, (0.50 if is_h else 0.12) * setup_a); cr.set_line_width(1.0); cr.stroke()
                cr.set_font_size(10.0); cr.set_source_rgba(0.92, 0.94, 0.98, setup_a)
                ae = cr.text_extents(lbl_a); cr.move_to(ax + (cw_a - ae.width) * 0.5, ay + 17.5); cr.show_text(lbl_a)
                ax += cw_a + gap_a

            fin_dt = datetime.datetime.now() + datetime.timedelta(seconds=sec_tot)
            day_s = " (завтра)" if fin_dt.date() != datetime.datetime.now().date() else ""
            fin_txt = f"Завершится в {fin_dt.strftime('%H:%M:%S')}{day_s}"
            cr.set_font_size(10.5); cr.set_source_rgba(0.58, 0.62, 0.72, 0.92 * setup_a)
            cr.move_to(cx - cr.text_extents(fin_txt).width * 0.5, ay + 48.0); cr.show_text(fin_txt)

            bw, bh = 152.0, 42.0; bx = cx - bw * 0.5; by = ay + 62.0
            if cur is None: self._hits["pri"] = (bx, by, bw, bh)
            pa = self._btn_anim["pri"]
            self._rrect(cr, bx, by, bw, bh, 21.0)
            cr.set_source_rgba(0.55 + 0.08 * pa, 0.36 + 0.09 * pa, 0.96 + 0.04 * pa, setup_a); cr.fill()
            cr.set_font_size(12.5); cr.set_source_rgba(0.98, 0.98, 1.0, setup_a)
            sle = cr.text_extents("Старт"); cr.move_to(bx + (bw - sle.width) * 0.5, by + 25.5); cr.show_text("Старт")

        if act_a > 0.01 and cur is not None:
            rem_s = timer_remaining(cur, now_ts)
            if is_done: sub = "Время вышло!"
            elif cur.get("running"):
                fin_dt = datetime.datetime.now() + datetime.timedelta(seconds=rem_s)
                day_s = " (завтра)" if fin_dt.date() != datetime.datetime.now().date() else ""
                sub = f"Завершится в {fin_dt.strftime('%H:%M:%S')}{day_s}"
            else: sub = "На паузе"
            cr.set_font_size(11.0); cr.set_source_rgba(0.60, 0.64, 0.74, 0.92 * act_a)
            cr.move_to(cx - cr.text_extents(sub).width * 0.5, ry + 34.0); cr.show_text(sub)

            btn_y = ry + 54.0 + (1.0 - act_a) * 10.0; bw, bh, gap_b = 140.0, 42.0, 16.0
            x_sec = cx - bw - gap_b * 0.5; x_pri = cx + gap_b * 0.5
            self._hits["sec"] = (x_sec, btn_y, bw, bh); self._hits["pri"] = (x_pri, btn_y, bw, bh)

            sa = self._btn_anim["sec"]
            self._rrect(cr, x_sec, btn_y, bw, bh, 21.0)
            cr.set_source_rgba(0.92, 0.24, 0.24, (0.86 + 0.12 * sa) * act_a); cr.fill_preserve()
            cr.set_source_rgba(1.0, 0.45, 0.45, 0.55 * act_a); cr.set_line_width(1.0); cr.stroke()
            cr.set_font_size(12.5); cr.set_source_rgba(1.0, 0.96, 0.96, act_a)
            e1 = cr.text_extents("Сброс"); cr.move_to(x_sec + (bw - e1.width) * 0.5, btn_y + 25.5); cr.show_text("Сброс")

            pri_lbl = "Повтор" if is_done else ("Пауза" if cur.get("running") else "Продолжить")
            pa = self._btn_anim["pri"]
            self._rrect(cr, x_pri, btn_y, bw, bh, 21.0)
            if cur.get("running") and not is_done:
                cr.set_source_rgba(0.55 + 0.08 * pa, 0.36 + 0.09 * pa, 0.96 + 0.04 * pa, act_a); cr.fill()
                cr.set_source_rgba(0.98, 0.98, 1.0, act_a)
            else:
                cr.set_source_rgba(0.96 - 0.41 * pa, 0.97 - 0.61 * pa, 0.99 - 0.03 * pa, act_a); cr.fill()
                cr.set_source_rgba(0.06 + 0.92 * pa, 0.07 + 0.91 * pa, 0.10 + 0.90 * pa, act_a)
            e2 = cr.text_extents(pri_lbl); cr.move_to(x_pri + (bw - e2.width) * 0.5, btn_y + 25.5); cr.show_text(pri_lbl)

    @staticmethod
    def _rrect(cr, x, y, w, h, r):
        cr.new_sub_path()
        cr.arc(x + w - r, y + r, r, -1.5708, 0); cr.arc(x + w - r, y + h - r, r, 0, 1.5708)
        cr.arc(x + r, y + h - r, r, 1.5708, 3.1416); cr.arc(x + r, y + r, r, 3.1416, 4.7124); cr.close_path()

def build_timer_view(app):
    cv = TimerCanvas(app)
    app._timer_canvas = cv
    def _on_key(_w, ev):
        if app.stack.get_visible_child_name() != "timer": return False
        if ev.keyval == Gdk.KEY_space:
            cv._on_btn("pri"); cv.ensure_anim(); return True
        if cv._active_timer() is None:
            if ev.keyval == Gdk.KEY_Left: cv._active_col = (cv._active_col - 1) % 3; cv.queue_draw(); return True
            if ev.keyval == Gdk.KEY_Right: cv._active_col = (cv._active_col + 1) % 3; cv.queue_draw(); return True
            if ev.keyval == Gdk.KEY_Up: cv._step_col(cv._active_col, 1); return True
            if ev.keyval == Gdk.KEY_Down: cv._step_col(cv._active_col, -1); return True
        return False
    app.connect("key-press-event", _on_key)
    return cv
