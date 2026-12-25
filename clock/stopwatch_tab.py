import math, time, datetime
import gi
gi.require_version("Gtk", "3.0")
from gi.repository import Gtk, Gdk
import cairo
from clock_backend import save_cfg

def _fmt_sw(sec, short=False):
    sec = max(0.0, sec)
    m, s = divmod(sec, 60.0)
    h, m = divmod(int(m), 60)
    cs = int((s - int(s)) * 100)
    if h > 0: return f"{h}:{m:02d}:{int(s):02d}.{cs:02d}"
    if short: return f"{m:02d}:{int(s):02d}.{cs:02d}"
    return f"{m:02d}:{int(s):02d}", f".{cs:02d}"

class StopwatchMonolithCanvas(Gtk.DrawingArea):
    def __init__(self, state):
        super().__init__()
        self.st = state
        self.set_hexpand(True); self.set_vexpand(True)
        self.add_events(
            Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.POINTER_MOTION_MASK |
            Gdk.EventMask.LEAVE_NOTIFY_MASK | Gdk.EventMask.SCROLL_MASK
        )
        self.connect("draw", self._draw)
        self.connect("button-press-event", self._press)
        self.connect("motion-notify-event", self._motion)
        self.connect("scroll-event", self._scroll)
        self.connect("leave-notify-event", lambda _w, _e: setattr(self, "_hover_btn", None) or self.queue_draw())
        self._hover_btn = None; self._btn_hits = {}; self._hist_hits = []
        self._anim_id = None; self._scroll_x = 0.0; self._target_sx = 0.0
        self._dock_h = 0.0; self._lap_anim = {}
        self._stats_a = 0.0; self._hist_mode = False; self._hist_a = 0.0
        self._btn_anim = {"primary": 0.0, "secondary": 0.0, "hist_btn": 0.0, "reset_a": 0.0, "press": None, "press_t": 0.0}
        self._sel_hist_idx = 0; self._detail_a = 0.0; self._detail_scroll = 0.0

    def ensure_anim(self):
        if self._anim_id is None:
            self._anim_id = self.add_tick_callback(self._tick)

    def _tick(self, _w, _fc):
        self.st["sync"]()
        active = False
        laps = self.st["laps"]
        has_run = self.st["running"] or self.st["elapsed"] > 0.001 or bool(laps)

        t_stats = 1.0 if has_run else 0.0
        if abs(t_stats - self._stats_a) > 0.01:
            self._stats_a += (t_stats - self._stats_a) * 0.20; active = True
        else:
            self._stats_a = t_stats

        t_hist = 1.0 if self._hist_mode else 0.0
        if abs(t_hist - self._hist_a) > 0.01:
            self._hist_a += (t_hist - self._hist_a) * 0.22; active = True
        else:
            self._hist_a = t_hist

        is_reset = (not self.st["running"]) and (self.st["elapsed"] > 0.001)
        t_rst = 1.0 if is_reset else 0.0
        if abs(t_rst - self._btn_anim["reset_a"]) > 0.01:
            self._btn_anim["reset_a"] += (t_rst - self._btn_anim["reset_a"]) * 0.22; active = True
        else:
            self._btn_anim["reset_a"] = t_rst
        for bk in ("primary", "secondary", "hist_btn"):
            th = 1.0 if self._hover_btn == bk else 0.0
            if abs(th - self._btn_anim[bk]) > 0.01:
                self._btn_anim[bk] += (th - self._btn_anim[bk]) * 0.25; active = True
            else:
                self._btn_anim[bk] = th
        if self._btn_anim["press_t"] > 0.01:
            self._btn_anim["press_t"] = max(0.0, self._btn_anim["press_t"] - 0.14); active = True
        t_det = 1.0 if (self._hist_mode and self._sel_hist_idx is not None and self.st["history"]) else 0.0
        if abs(t_det - self._detail_a) > 0.01:
            self._detail_a += (t_det - self._detail_a) * 0.22; active = True
        else:
            self._detail_a = t_det

        target_dock = 106.0 if laps else 0.0
        if abs(target_dock - self._dock_h) > 0.3:
            self._dock_h += (target_dock - self._dock_h) * 0.22; active = True
        else:
            self._dock_h = target_dock

        if abs(self._target_sx - self._scroll_x) > 0.4:
            self._scroll_x += (self._target_sx - self._scroll_x) * 0.24; active = True
        else:
            self._scroll_x = self._target_sx

        for anim in self._lap_anim.values():
            if anim["alpha"] < 0.995: anim["alpha"] = min(1.0, anim["alpha"] + 0.085); active = True
            if abs(1.0 - anim["scale"]) > 0.004: anim["scale"] += (1.0 - anim["scale"]) * 0.22; active = True
            else: anim["scale"] = 1.0
            if abs(anim["tx"] - anim["x"]) > 0.4: anim["x"] += (anim["tx"] - anim["x"]) * 0.22; active = True
            else: anim["x"] = anim["tx"]

        if self.st["running"] or active:
            self.queue_draw(); return True
        self._anim_id = None; self.queue_draw(); return False

    def _scroll(self, _w, ev):
        if self._hist_mode:
            step = -48.0 if ev.direction == Gdk.ScrollDirection.UP else 48.0
            self._detail_scroll = max(0.0, self._detail_scroll + step)
            self.queue_draw(); return True
        if not self.st["laps"]: return False
        step = -110.0 if ev.direction == Gdk.ScrollDirection.UP else 110.0
        self._target_sx = max(0.0, self._target_sx + step)
        self.ensure_anim(); return True

    def _motion(self, _w, ev):
        hb = next((k for k, (x, y, w, h) in self._btn_hits.items() if x <= ev.x <= x + w and y <= ev.y <= y + h), None)
        if not hb and self._hist_mode:
            for idx, (x, y, w, h) in enumerate(self._hist_hits):
                if x <= ev.x <= x + w and y <= ev.y <= y + h:
                    hb = f"hist_{idx}"; break
        if hb != self._hover_btn:
            self._hover_btn = hb; self.ensure_anim()
            win = self.get_window()
            if win: win.set_cursor(Gdk.Cursor.new_from_name(self.get_display(), "pointer" if hb else "default"))
            self.queue_draw()
        return False

    def _press(self, _w, ev):
        if ev.button != 1: return False
        for name, (x, y, w, h) in self._btn_hits.items():
            if x <= ev.x <= x + w and y <= ev.y <= y + h:
                if name == "hist_btn":
                    self._hist_mode = not self._hist_mode
                    if self._hist_mode:
                        self._sel_hist_idx = 0 if self.st["history"] else None
                        self._detail_a = 0.0; self._detail_scroll = 0.0
                    self.ensure_anim()
                elif name == "primary" and not self._hist_mode:
                    self.st["toggle"]()
                elif name == "secondary" and not self._hist_mode:
                    self.st["lap_or_reset"]()
                elif name == "clear_hist":
                    self.st["clear_hist"](); self._sel_hist_idx = None; self.ensure_anim()
                elif name == "load_run" and self._sel_hist_idx is not None:
                    self.st["load_hist"](self._sel_hist_idx)
                    self._hist_mode = False; self.ensure_anim()
                return True
        if self._hist_mode:
            for idx, (x, y, w, h) in enumerate(self._hist_hits):
                if x <= ev.x <= x + w and y <= ev.y <= y + h:
                    if self._sel_hist_idx != idx:
                        self._sel_hist_idx = idx; self._detail_a = 0.0; self._detail_scroll = 0.0
                        self.ensure_anim()
                    return True
        return False

    def _draw(self, _w, cr):
        alloc = self.get_allocation(); w, h = alloc.width, alloc.height
        cr.set_source_rgb(0.055, 0.059, 0.071); cr.rectangle(0, 0, w, h); cr.fill()

        tot = self.st["elapsed"]; running = self.st["running"]; laps = self.st["laps"]; history = self.st["history"]
        last_split = laps[-1]["total"] if laps else 0.0
        cur_lap = max(0.0, tot - last_split)
        best = min((x["dur"] for x in laps), default=None)
        worst = max((x["dur"] for x in laps), default=None)
        avg = (sum(x["dur"] for x in laps) / len(laps)) if laps else None

        cr.select_font_face("Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
        pad_x = 28.0; top_y = 18.0
        self._btn_hits = {}; self._hist_hits = []

        # Если открыт большой раздел «История» — рисуем его и выходим
        if self._hist_a > 0.5:
            self._draw_history_view(cr, w, h, pad_x, top_y, history)
            return

        # Верхние карточки телеметрии (появляются плавно после старта)
        if self._stats_a > 0.01:
            sa = self._stats_a; sy = top_y - (1.0 - sa) * 12.0
            stats = [
                ("ЛУЧШИЙ КРУГ", _fmt_sw(best, True) if best else "--:--.--", (0.99, 0.76, 0.30)),
                ("СРЕДНИЙ ТЕМП", _fmt_sw(avg, True) if avg else "--:--.--", (0.24, 0.78, 0.42)),
                ("КРУГОВ", f"{len(laps)}", (0.95, 0.96, 0.99)),
            ]
            sx = pad_x
            for k_txt, v_txt, col in stats:
                self._rrect(cr, sx, sy, 134.0, 46.0, 10.0)
                cr.set_source_rgba(0.074, 0.080, 0.102, sa); cr.fill_preserve()
                cr.set_source_rgba(1, 1, 1, 0.06 * sa); cr.set_line_width(1.0); cr.stroke()
                cr.set_font_size(8.5); cr.set_source_rgba(0.55, 0.59, 0.68, 0.9 * sa); cr.move_to(sx + 12, sy + 17); cr.show_text(k_txt)
                cr.set_font_size(13.0); cr.set_source_rgba(col[0], col[1], col[2], sa); cr.move_to(sx + 12, sy + 36); cr.show_text(v_txt)
                sx += 144.0

        # Кнопка перехода в раздел «История»
        h_lbl = f"История ({len(history)})" if history else "История"
        cr.set_font_size(10.5); hw = cr.text_extents(h_lbl).width + 26.0; hh = 32.0
        hx = w - pad_x - hw; hy = top_y
        self._btn_hits["hist_btn"] = (hx, hy, hw, hh)
        is_hhov = (self._hover_btn == "hist_btn")
        self._rrect(cr, hx, hy, hw, hh, 16.0)
        cr.set_source_rgb(0.11, 0.12, 0.16) if is_hhov else cr.set_source_rgb(0.078, 0.084, 0.108); cr.fill_preserve()
        cr.set_source_rgba(0.18, 0.74, 0.36, 0.45 if is_hhov else 0.14); cr.set_line_width(1.1); cr.stroke()
        cr.set_source_rgb(0.95, 0.96, 0.99); cr.move_to(hx + 13.0, hy + 20.0); cr.show_text(h_lbl)

        # Монолит времени
        cy = 56.0 + (h - 56.0 - self._dock_h) * 0.44; cx = w * 0.5
        res = _fmt_sw(tot)
        if isinstance(res, tuple):
            main_t, cs_t = res
            f_main = max(56.0, min(96.0, w * 0.11)); f_cs = f_main * 0.52
            cr.set_font_size(f_main); me = cr.text_extents(main_t)
            cr.set_font_size(f_cs); ce = cr.text_extents(cs_t)
            tx = cx - (me.width + ce.width) * 0.5; ty = cy + me.height * 0.25
            cr.set_font_size(f_main); cr.set_source_rgb(0.97, 0.98, 1.0); cr.move_to(tx, ty); cr.show_text(main_t)
            cr.set_font_size(f_cs); cr.set_source_rgba(0.18, 0.74, 0.36, 0.95); cr.move_to(tx + me.width + 4.0, ty); cr.show_text(cs_t)
        else:
            f_main = max(44.0, min(74.0, w * 0.088)); cr.set_font_size(f_main); me = cr.text_extents(res)
            ty = cy + me.height * 0.25; cr.set_source_rgb(0.97, 0.98, 1.0); cr.move_to(cx - me.width * 0.5, ty); cr.show_text(res)

        sub_txt = f"КРУГ {len(laps) + 1:02d}  ·  {_fmt_sw(cur_lap, short=True)}"
        if best and cur_lap > 0.05: sub_txt += f"   ({cur_lap - best:+.2f} с)"
        cr.set_font_size(11.5); se = cr.text_extents(sub_txt); cr.set_source_rgba(0.62, 0.66, 0.76, 0.92)
        cr.move_to(cx - se.width * 0.5, ty + 28.0); cr.show_text(sub_txt)

        line_w = min(560.0, w - 96.0); lx0 = cx - line_w * 0.5; ly = ty + 48.0
        cr.set_source_rgba(1, 1, 1, 0.07); cr.set_line_width(2.0); cr.move_to(lx0, ly); cr.line_to(lx0 + line_w, ly); cr.stroke()
        if tot > 0.001:
            prog_w = line_w * ((tot % 60.0) / 60.0)
            cr.set_source_rgba(0.16, 0.68, 0.32, 0.95); cr.set_line_width(2.6); cr.move_to(lx0, ly); cr.line_to(lx0 + prog_w, ly); cr.stroke()
            cr.set_source_rgba(0.18, 0.74, 0.36, 0.35); cr.arc(lx0 + prog_w, ly, 7.0, 0, 6.283); cr.fill()
            cr.set_source_rgb(1, 1, 1); cr.arc(lx0 + prog_w, ly, 2.8, 0, 6.283); cr.fill()

        btn_y = ly + 28.0; bw, bh, gap = 136.0, 42.0, 16.0
        x_sec = cx - bw - gap * 0.5; x_pri = cx + gap * 0.5
        self._btn_hits["secondary"] = (x_sec, btn_y, bw, bh); self._btn_hits["primary"] = (x_pri, btn_y, bw, bh)

        is_reset = (not running) and (tot > 0.001)
        sec_lbl = "Круг" if running else "Сброс"; sec_en = running or is_reset
        ra = self._btn_anim["reset_a"]; sh = self._btn_anim["secondary"]
        sc_s = 1.0 - 0.04 * (self._btn_anim["press_t"] if self._btn_anim["press"] == "secondary" else 0.0)
        cr.save(); cr.translate(x_sec + bw * 0.5, btn_y + bh * 0.5); cr.scale(sc_s, sc_s); cr.translate(-(x_sec + bw * 0.5), -(btn_y + bh * 0.5))
        self._rrect(cr, x_sec, btn_y, bw, bh, 21.0)
        cr.set_source_rgba(0.11 + 0.81 * ra + 0.04 * sh, 0.12 + 0.12 * ra + 0.02 * sh, 0.16 + 0.08 * ra + 0.02 * sh, 0.72 + 0.24 * max(ra, sh if sec_en else 0.0))
        cr.fill_preserve()
        cr.set_source_rgba(1.0, 0.45 + 0.55 * (1 - ra), 0.45 + 0.55 * (1 - ra), 0.16 + 0.40 * ra if sec_en else 0.05)
        cr.set_line_width(1.0); cr.stroke()
        cr.set_font_size(12.5); cr.set_source_rgba(0.96, 0.97, 0.99, 0.96 if sec_en else 0.30)
        sle = cr.text_extents(sec_lbl); cr.move_to(x_sec + (bw - sle.width) * 0.5, btn_y + 25.5); cr.show_text(sec_lbl); cr.restore()

        pri_lbl = "Пауза" if running else ("Продолжить" if tot > 0.001 else "Старт")
        ph = self._btn_anim["primary"]
        sc_p = 1.0 - 0.04 * (self._btn_anim["press_t"] if self._btn_anim["press"] == "primary" else 0.0)
        cr.save(); cr.translate(x_pri + bw * 0.5, btn_y + bh * 0.5); cr.scale(sc_p, sc_p); cr.translate(-(x_pri + bw * 0.5), -(btn_y + bh * 0.5))
        self._rrect(cr, x_pri, btn_y, bw, bh, 21.0)
        if running:
            cr.set_source_rgb(0.15 + 0.05 * ph, 0.64 + 0.10 * ph, 0.30 + 0.06 * ph); cr.fill()
            cr.set_source_rgb(0.04, 0.10, 0.07)
        else:
            cr.set_source_rgb(0.96 - 0.78 * ph, 0.97 - 0.23 * ph, 0.99 - 0.63 * ph); cr.fill()
            cr.set_source_rgb(0.05, 0.09, 0.08)
        ple = cr.text_extents(pri_lbl); cr.move_to(x_pri + (bw - ple.width) * 0.5, btn_y + 25.5); cr.show_text(pri_lbl); cr.restore()
        if self._dock_h > 4.0 and laps:
            dy0 = h - self._dock_h
            cr.set_source_rgba(1, 1, 1, 0.06); cr.set_line_width(1.0); cr.move_to(28, dy0); cr.line_to(w - 28, dy0); cr.stroke()
            cw, ch, cgap = 156.0, 68.0, 12.0
            max_sx = max(0.0, len(laps) * (cw + cgap) - cgap - (w - 56.0))
            self._target_sx = max(0.0, min(max_sx, self._target_sx)); self._scroll_x = max(0.0, min(max_sx, self._scroll_x))
            cr.save(); cr.rectangle(28, dy0 + 6, w - 56, self._dock_h - 6); cr.clip()
            for idx_r, lp in enumerate(reversed(laps)):
                tx = 28.0 + idx_r * (cw + cgap) - self._scroll_x
                anim = self._lap_anim.get(lp["num"])
                if anim is None:
                    anim = {"x": tx - 24.0, "tx": tx, "alpha": 0.0, "scale": 0.86}; self._lap_anim[lp["num"]] = anim; self.ensure_anim()
                elif abs(anim["tx"] - tx) > 0.4: anim["tx"] = tx; self.ensure_anim()
                x_cur = anim["x"]; al_v = anim["alpha"]; sc = anim["scale"]
                if x_cur + cw < 0 or x_cur > w: continue
                is_best = (len(laps) >= 2 and abs(lp["dur"] - best) < 1e-6)
                is_worst = (len(laps) >= 2 and abs(lp["dur"] - worst) < 1e-6 and not is_best)
                cy_c = dy0 + 16.0
                cr.save(); cx_m, cy_m = x_cur + cw * 0.5, cy_c + ch * 0.5
                cr.translate(cx_m, cy_m); cr.scale(sc, sc); cr.translate(-cx_m, -cy_m)
                self._rrect(cr, x_cur, cy_c, cw, ch, 12.0)
                cr.set_source_rgba(0.078, 0.084, 0.108, al_v); cr.fill_preserve()
                cr.set_source_rgba(0.99, 0.76, 0.30, 0.55 * al_v) if is_best else (cr.set_source_rgba(0.94, 0.35, 0.35, 0.45 * al_v) if is_worst else cr.set_source_rgba(1, 1, 1, 0.08 * al_v))
                cr.set_line_width(1.1); cr.stroke()
                cr.set_font_size(9.5); cr.set_source_rgba(0.56, 0.60, 0.70, 0.95 * al_v); cr.move_to(x_cur + 12, cy_c + 18); cr.show_text(f"КРУГ {lp['num']:02d}")
                if lp["num"] > 1:
                    dv = lp["dur"] - laps[lp["num"] - 2]["dur"]; ds = f"{dv:+.2f}с"; cr.set_font_size(9.0)
                    cr.set_source_rgba(0.32, 0.88, 0.62, 0.95 * al_v) if dv <= 0 else cr.set_source_rgba(0.95, 0.45, 0.45, 0.9 * al_v)
                    cr.move_to(x_cur + cw - 12 - cr.text_extents(ds).width, cy_c + 18); cr.show_text(ds)
                cr.set_font_size(14.5)
                cr.set_source_rgb(0.99, 0.80, 0.36) if is_best else (cr.set_source_rgb(0.96, 0.48, 0.48) if is_worst else cr.set_source_rgb(0.96, 0.97, 0.99))
                cr.move_to(x_cur + 12, cy_c + 40); cr.show_text(_fmt_sw(lp["dur"], True))
                cr.set_font_size(9.5); cr.set_source_rgba(0.52, 0.56, 0.66, 0.88 * al_v); cr.move_to(x_cur + 12, cy_c + 56); cr.show_text(f"Всего {_fmt_sw(lp['total'], True)}")
                cr.restore()
            cr.restore()

    def _draw_history_view(self, cr, w, h, pad_x, top_y, history):
        cr.set_font_size(16.0); cr.set_source_rgb(0.96, 0.97, 0.99); cr.move_to(pad_x, top_y + 22.0); cr.show_text("ИСТОРИЯ ЗАБЕГОВ")
        back_lbl = "← К секундомеру"; cr.set_font_size(10.5); bw = cr.text_extents(back_lbl).width + 26.0; bh = 32.0; bx = w - pad_x - bw
        self._btn_hits["hist_btn"] = (bx, top_y, bw, bh); self._rrect(cr, bx, top_y, bw, bh, 16.0)
        cr.set_source_rgb(0.11, 0.12, 0.16) if self._hover_btn == "hist_btn" else cr.set_source_rgb(0.078, 0.084, 0.108); cr.fill_preserve()
        cr.set_source_rgba(0.18, 0.74, 0.36, 0.45); cr.set_line_width(1.1); cr.stroke()
        cr.set_source_rgb(0.95, 0.96, 0.99); cr.move_to(bx + 13.0, top_y + 20.0); cr.show_text(back_lbl)

        if history:
            cl_lbl = "Очистить всё"; cr.set_font_size(10.0); cw = cr.text_extents(cl_lbl).width + 22.0; cx_cl = bx - cw - 10.0
            self._btn_hits["clear_hist"] = (cx_cl, top_y, cw, bh); self._rrect(cr, cx_cl, top_y, cw, bh, 16.0)
            cr.set_source_rgba(0.92, 0.24, 0.24, 0.24 if self._hover_btn == "clear_hist" else 0.14); cr.fill_preserve()
            cr.set_source_rgba(0.95, 0.42, 0.42, 0.45); cr.set_line_width(1.0); cr.stroke()
            cr.set_source_rgb(0.98, 0.55, 0.55); cr.move_to(cx_cl + 11.0, top_y + 20.0); cr.show_text(cl_lbl)

        if not history:
            cr.set_font_size(13.0); cr.set_source_rgba(0.52, 0.56, 0.66, 0.9)
            msg = "Нет сохранённых забегов — нажмите «Сброс» после остановки"
            cr.move_to((w - cr.text_extents(msg).width) * 0.5, h * 0.5); cr.show_text(msg); return

        body_y = top_y + 52.0; list_w = min(340.0, w * 0.40); y_c = body_y
        for idx, run in enumerate(history[:6]):
            is_sel = (self._sel_hist_idx == idx); is_hov = (self._hover_btn == f"hist_{idx}"); rh = 62.0
            self._rrect(cr, pad_x, y_c, list_w, rh, 12.0)
            cr.set_source_rgb(0.095, 0.105, 0.138) if is_sel else (cr.set_source_rgb(0.082, 0.088, 0.112) if is_hov else cr.set_source_rgb(0.070, 0.075, 0.096))
            cr.fill_preserve(); cr.set_source_rgba(0.18, 0.74, 0.36, 0.85 if is_sel else (0.35 if is_hov else 0.06)); cr.set_line_width(1.4 if is_sel else 1.0); cr.stroke()
            cr.set_font_size(16.0); cr.set_source_rgb(0.97, 0.98, 1.0); cr.move_to(pad_x + 14, y_c + 26); cr.show_text(_fmt_sw(run["total"], True))
            r_laps = run.get("laps", []); r_best = min((x["dur"] for x in r_laps), default=None)
            sub = f"Забег в {run.get('at', '')}  ·  {len(r_laps)} кругов" + (f"  ·  Рекорд {_fmt_sw(r_best, True)}" if r_best else "")
            cr.set_font_size(9.8); cr.set_source_rgba(0.58, 0.62, 0.72, 0.92); cr.move_to(pad_x + 14, y_c + 46); cr.show_text(sub)
            self._hist_hits.append((pad_x, y_c, list_w, rh)); y_c += rh + 10.0

        if self._sel_hist_idx is not None and self._sel_hist_idx < len(history):
            da = self._detail_a; run = history[self._sel_hist_idx]; dx0 = pad_x + list_w + 20.0; dw = w - dx0 - pad_x; dh = h - body_y - 22.0; dy0 = body_y + (1.0 - da) * 14.0
            self._rrect(cr, dx0, dy0, dw, dh, 14.0); cr.set_source_rgba(0.070, 0.075, 0.096, da); cr.fill_preserve()
            cr.set_source_rgba(1, 1, 1, 0.07 * da); cr.set_line_width(1.0); cr.stroke()
            r_laps = run.get("laps", []); r_best = min((x["dur"] for x in r_laps), default=None); r_worst = max((x["dur"] for x in r_laps), default=None)
            r_avg = (sum(x["dur"] for x in r_laps) / len(r_laps)) if r_laps else None
            cr.set_font_size(12.5); cr.set_source_rgba(0.95, 0.96, 0.99, da); cr.move_to(dx0 + 18, dy0 + 28); cr.show_text(f"ДЕТАЛИ ЗАБЕГА · {run.get('at', '')}")
            ld_lbl = "Открыть в секундомере"; cr.set_font_size(10.0); ldw = cr.text_extents(ld_lbl).width + 22.0
            self._btn_hits["load_run"] = (dx0 + dw - 18 - ldw, dy0 + 12, ldw, 26); self._rrect(cr, dx0 + dw - 18 - ldw, dy0 + 12, ldw, 26, 13.0)
            cr.set_source_rgba(0.15, 0.64, 0.30, (0.95 if self._hover_btn == "load_run" else 0.78) * da); cr.fill()
            cr.set_source_rgba(1, 1, 1, da); cr.move_to(dx0 + dw - 7 - ldw, dy0 + 28.5); cr.show_text(ld_lbl)

            mw = (dw - 36.0 - 16.0) / 3.0
            for mi, (mk, mv, mc) in enumerate([("ОБЩЕЕ ВРЕМЯ", _fmt_sw(run["total"], True), (0.96, 0.97, 0.99)), ("ЛУЧШИЙ КРУГ", _fmt_sw(r_best, True) if r_best else "--:--.--", (0.99, 0.76, 0.30)), ("СРЕДНИЙ ТЕМП", _fmt_sw(r_avg, True) if r_avg else "--:--.--", (0.24, 0.78, 0.42))]):
                mx = dx0 + 18 + mi * (mw + 8.0); self._rrect(cr, mx, dy0 + 48, mw, 48, 10); cr.set_source_rgba(0.055, 0.059, 0.074, da); cr.fill()
                cr.set_font_size(8.5); cr.set_source_rgba(0.55, 0.59, 0.68, da); cr.move_to(mx + 12, dy0 + 65); cr.show_text(mk)
                cr.set_font_size(13.5); cr.set_source_rgba(mc[0], mc[1], mc[2], da); cr.move_to(mx + 12, dy0 + 85); cr.show_text(mv)

            ly = dy0 + 110.0
            if not r_laps:
                cr.set_font_size(11.0); cr.set_source_rgba(0.52, 0.56, 0.66, da); cr.move_to(dx0 + 18, ly + 24); cr.show_text("Забег без отсечек кругов"); return
            max_ds = max(0.0, len(r_laps) * 40.0 - (dh - 122.0)); self._detail_scroll = max(0.0, min(max_ds, self._detail_scroll))
            cr.save(); cr.rectangle(dx0 + 14, ly, dw - 28, dh - 120.0); cr.clip(); ry = ly - self._detail_scroll
            for lp in r_laps:
                if ry + 34 < ly: ry += 40.0; continue
                if ry > dy0 + dh: break
                is_b = (len(r_laps) >= 2 and abs(lp["dur"] - r_best) < 1e-6); is_w = (len(r_laps) >= 2 and abs(lp["dur"] - r_worst) < 1e-6 and not is_b)
                self._rrect(cr, dx0 + 18, ry, dw - 36, 34, 8); cr.set_source_rgba(0.055, 0.059, 0.074, da); cr.fill()
                cr.set_font_size(10.0); cr.set_source_rgba(0.56, 0.60, 0.70, da); cr.move_to(dx0 + 30, ry + 21); cr.show_text(f"КРУГ {lp['num']:02d}")
                cr.set_font_size(12.5); cr.set_source_rgba(0.99, 0.80, 0.36, da) if is_b else (cr.set_source_rgba(0.96, 0.48, 0.48, da) if is_w else cr.set_source_rgba(0.95, 0.96, 0.99, da))
                cr.move_to(dx0 + 110, ry + 21.5); cr.show_text(_fmt_sw(lp["dur"], True))
                tot_s = f"Итого {_fmt_sw(lp['total'], True)}"; cr.set_font_size(10.0); cr.set_source_rgba(0.54, 0.58, 0.68, da)
                cr.move_to(dx0 + dw - 30 - cr.text_extents(tot_s).width, ry + 21); cr.show_text(tot_s); ry += 40.0
            cr.restore()

    @staticmethod
    def _rrect(cr, x, y, w, h, r):
        cr.new_sub_path()
        cr.arc(x + w - r, y + r, r, -1.5708, 0); cr.arc(x + w - r, y + h - r, r, 0, 1.5708)
        cr.arc(x + r, y + h - r, r, 1.5708, 3.1416); cr.arc(x + r, y + r, r, 3.1416, 4.7124); cr.close_path()

def build_stopwatch_view(app):
    hist = app.cfg.setdefault("sw_history", [])
    sw_saved = app.cfg.get("stopwatch", {})
    init_run = bool(sw_saved.get("running", False))
    init_el = float(sw_saved.get("elapsed", 0.0)) + ((time.time() - float(sw_saved.get("start_ts", time.time()))) if init_run else 0.0)
    st = {"running": init_run, "elapsed": max(0.0, init_el), "start": time.monotonic(), "laps": [], "history": hist}
    def _push_bar():
        app.cfg["stopwatch"] = {"running": bool(st["running"]), "elapsed": round(st["elapsed"], 3), "start_ts": time.time()}
        save_cfg(app.cfg)
    def _sync():
        if st["running"]: now = time.monotonic(); st["elapsed"] += now - st["start"]; st["start"] = now
        app.sw_running = st["running"]; app.sw_elapsed = st["elapsed"]; app.sw_start = st["start"]
    def _toggle():
        _sync(); st["running"] = not st["running"]
        if st["running"]: st["start"] = time.monotonic()
        _sync(); _push_bar(); canvas.ensure_anim()
    def _lap_or_reset():
        _sync()
        if st["running"]:
            prev_tot = st["laps"][-1]["total"] if st["laps"] else 0.0
            st["laps"].append({"num": len(st["laps"]) + 1, "dur": max(0.0, st["elapsed"] - prev_tot), "total": st["elapsed"]})
            canvas._target_sx = 0.0; canvas.ensure_anim()
        else:
            if st["elapsed"] > 0.2:
                hist.insert(0, {"at": datetime.datetime.now().strftime("%H:%M"), "total": round(st["elapsed"], 2), "laps": list(st["laps"])})
                del hist[6:]
            st["elapsed"] = 0.0; st["laps"].clear(); canvas._lap_anim.clear(); canvas._scroll_x = canvas._target_sx = 0.0
            _push_bar(); canvas.ensure_anim()
        _sync(); canvas.queue_draw()
    def _load_hist(idx):
        if st["running"] or idx >= len(hist): return
        run = hist[idx]; st["elapsed"] = float(run.get("total", 0.0)); st["laps"] = [dict(x) for x in run.get("laps", [])]
        canvas._lap_anim.clear(); canvas._scroll_x = canvas._target_sx = 0.0; canvas.ensure_anim()
    def _clear_hist(): hist.clear(); save_cfg(app.cfg)
    st.update({"sync": _sync, "toggle": _toggle, "lap_or_reset": _lap_or_reset, "load_hist": _load_hist, "clear_hist": _clear_hist})
    canvas = StopwatchMonolithCanvas(st)
    if st["running"]: canvas.ensure_anim()
    def _on_key(_w, ev):
        if app.stack.get_visible_child_name() != "stopwatch": return False
        if ev.keyval == Gdk.KEY_space and not canvas._hist_mode: _toggle(); return True
        if ev.keyval in (Gdk.KEY_l, Gdk.KEY_L, Gdk.KEY_Cyrillic_de, Gdk.KEY_Cyrillic_DE) and st["running"]: _lap_or_reset(); return True
        if ev.keyval in (Gdk.KEY_r, Gdk.KEY_R, Gdk.KEY_Cyrillic_ka, Gdk.KEY_Cyrillic_KA) and (not st["running"] and st["elapsed"] > 0): _lap_or_reset(); return True
        if ev.keyval == Gdk.KEY_Escape and canvas._hist_mode: canvas._hist_mode = False; canvas.ensure_anim(); return True
        return False
    app.connect("key-press-event", _on_key)
    app._sw_canvas = canvas
    app._sw_state = st
    return canvas
