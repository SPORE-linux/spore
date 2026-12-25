import math, datetime
import gi
gi.require_version("Gtk", "3.0")
from gi.repository import Gtk, Gdk
import cairo

def _local_now():
    return datetime.datetime.now().astimezone()

class AlarmHorizonWidget(Gtk.DrawingArea):
    def __init__(self, on_select=None, on_move=None, on_create_at=None):
        super().__init__()
        self.set_hexpand(True); self.set_vexpand(True)
        self.add_events(
            Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.BUTTON_RELEASE_MASK |
            Gdk.EventMask.POINTER_MOTION_MASK | Gdk.EventMask.SCROLL_MASK
        )
        self.connect("draw", self._on_draw)
        self.connect("button-press-event", self._on_press)
        self.connect("button-release-event", lambda _w, _e: setattr(self, "_drag_alarm", None) or setattr(self, "_pan_start", None))
        self.connect("motion-notify-event", self._on_motion)
        self.connect("scroll-event", self._on_scroll)

        self.alarms = []; self.draft_alarm = None; self.selected_id = None
        self._cap_state = {}; self.on_select = on_select; self.on_move = on_move; self.on_create_at = on_create_at
        self.px_per_hour = 46.0; self.pan_hours = -1.2; self.target_pan = -1.2
        self._pan_anim = None; self._last_frame_us = 0; self._drag_alarm = None; self._pan_start = None
        self._follow_selected = False; self._card_hits = []; self._cycle_hits = []

    def spawn_delete_particles(self, al):
        st = self._cap_state.get(al["id"])
        if st: st["dying"] = True; st["data"] = dict(al)
        self.notify_changed()

    def notify_changed(self):
        self.queue_draw(); self._ensure_pan_anim()

    def _ensure_pan_anim(self):
        if self._pan_anim is None:
            self._last_frame_us = 0
            self._pan_anim = self.add_tick_callback(self._on_frame_tick)

    def _on_frame_tick(self, _widget, frame_clock):
        now_us = frame_clock.get_frame_time()
        dt = 0.016 if self._last_frame_us == 0 else min(0.05, (now_us - self._last_frame_us) / 1_000_000.0)
        self._last_frame_us = now_us
        k = min(1.0, dt * 60.0); active = False

        if self._follow_selected and self.selected_id in self._cap_state and not self._pan_start and not self._drag_alarm:
            st_sel = self._cap_state[self.selected_id]
            if not st_sel.get("dying"):
                vis_h = max(400, self.get_allocation().width) / self.px_per_hour
                self.target_pan = max(-1.8, min(172.0, st_sel["t_dh"] - vis_h * 0.42))

        diff = self.target_pan - self.pan_hours
        if abs(diff) > 0.001: self.pan_hours += diff * (1.0 - (1.0 - 0.18) ** k); active = True
        else: self.pan_hours = self.target_pan

        dead_ids = []
        for aid, st in list(self._cap_state.items()):
            if st.get("dying"):
                st["alpha"] = max(0.0, st["alpha"] - 0.09 * k)
                st["scale"] = max(0.95, st["scale"] - 0.005 * k); active = True
                if st["alpha"] <= 0.01: dead_ids.append(aid)
                continue
            if st["alpha"] < 0.998: st["alpha"] = min(1.0, st["alpha"] + 0.08 * k); active = True
            if abs(1.0 - st["scale"]) > 0.005: st["scale"] += (1.0 - st["scale"]) * (1.0 - (1.0 - 0.18) ** k); active = True
            else: st["scale"] = 1.0
            ddh = st["t_dh"] - st["dh"]
            if abs(ddh) > 0.0005: st["dh"] += ddh * (1.0 - (1.0 - 0.18) ** k); active = True
            else: st["dh"] = st["t_dh"]
            if abs(st["t_y"] - st["y"]) > 0.2: st["y"] += (st["t_y"] - st["y"]) * (1.0 - (1.0 - 0.18) ** k); active = True
            else: st["y"] = st["t_y"]

        for aid in dead_ids: self._cap_state.pop(aid, None)
        self.queue_draw()
        if not active: self._pan_anim = None; return False
        return True

    def _calc_dh(self, al, now):
        days = set(al.get("days", []))
        for off in range(8):
            cand = (now + datetime.timedelta(days=off)).replace(hour=al["hour"], minute=al["minute"], second=0, microsecond=0)
            if cand <= now: continue
            if not days or cand.weekday() in days: return (cand - now).total_seconds() / 3600.0
        return 24.0

    def focus_alarm(self, al, force=True):
        self._follow_selected = True; self.notify_changed()

    def _anchor_dt(self):
        return _local_now().replace(minute=0, second=0, microsecond=0)

    def _x_to_delta_h(self, x, w):
        now = _local_now()
        sec_off = (now - self._anchor_dt()).total_seconds() / 3600.0
        return (x - w * 0.16) / self.px_per_hour + self.pan_hours - sec_off

    def _delta_h_to_x(self, dh, w):
        now = _local_now()
        sec_off = (now - self._anchor_dt()).total_seconds() / 3600.0
        return w * 0.16 + (dh + sec_off - self.pan_hours) * self.px_per_hour

    def _on_scroll(self, _w, ev):
        self._follow_selected = False
        step = -2.5 if ev.direction == Gdk.ScrollDirection.UP else 2.5
        self.target_pan = max(-1.8, min(172.0, self.target_pan + step))
        self.notify_changed(); return True

    def _on_press(self, _w, ev):
        if ev.button != 1: return False
        for al, bx, by, bw, bh in reversed(self._card_hits):
            if bx <= ev.x <= bx + bw and by <= ev.y <= by + bh:
                self.selected_id = al["id"]; self._drag_alarm = al; self._follow_selected = True
                if self.on_select: self.on_select(al)
                self.notify_changed(); return True
        alloc = self.get_allocation()
        if ev.type == Gdk.EventType._2BUTTON_PRESS and self.on_create_at:
            dh = self._x_to_delta_h(ev.x, alloc.width)
            if dh < 0.05: return True
            target_dt = _local_now() + datetime.timedelta(hours=dh)
            m5 = int(round(target_dt.minute / 5.0) * 5) % 60
            self.on_create_at(target_dt.hour, m5); return True
        self._follow_selected = False; self._pan_start = (ev.x, self.pan_hours); return True

    def _on_motion(self, _w, ev):
        alloc = self.get_allocation()
        if self._drag_alarm and self.on_move:
            dh = max(0.08, self._x_to_delta_h(ev.x, alloc.width))
            target_dt = _local_now() + datetime.timedelta(hours=dh)
            tot_m = int(round((target_dt.hour * 60 + target_dt.minute) / 5.0) * 5) % 1440
            self.on_move(self._drag_alarm["id"], tot_m // 60, tot_m % 60)
            self.notify_changed(); return True
        if self._pan_start:
            x0, p0 = self._pan_start
            self.pan_hours = self.target_pan = max(-1.8, min(172.0, p0 - (ev.x - x0) / self.px_per_hour))
            self.queue_draw(); return True
        return False

    def _on_draw(self, _w, cr):
        alloc = self.get_allocation(); w, h = alloc.width, alloc.height
        cr.set_source_rgb(0.055, 0.059, 0.071); cr.rectangle(0, 0, w, h); cr.fill()
        now = _local_now(); base_y = h * 0.74; now_x = self._delta_h_to_x(0.0, w)
        w_short = ["Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Вс"]
        m_short = ["янв", "фев", "мар", "апр", "мая", "июн", "июл", "авг", "сен", "окт", "ноя", "дек"]

        cr.select_font_face("Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
        start_h = math.floor(self.pan_hours - 4); end_h = math.ceil(self.pan_hours + w / self.px_per_hour + 4)
        anc = self._anchor_dt(); sec_off = (now - anc).total_seconds() / 3600.0
        for i in range(start_h * 4, end_h * 4 + 1):
            dh_anc = i * 0.25; x = self._delta_h_to_x(dh_anc - sec_off, w)
            if x < -40 or x > w + 40: continue
            dt = anc + datetime.timedelta(hours=dh_anc); hr_f = dt.hour + dt.minute / 60.0
            is_hour = (i % 4 == 0); is_major = (is_hour and dt.hour % 3 == 0); is_past = (x < now_x)
            fog_a = max(0.0, 1.0 - (now_x - x) / 135.0) if is_past else 1.0
            if fog_a <= 0.01: continue
            if is_hour and dt.hour == 0 and not is_past:
                cr.set_source_rgba(0.65, 0.48, 1.0, 0.35); cr.set_line_width(1.2)
                cr.move_to(x, base_y - 32); cr.line_to(x, base_y + 16); cr.stroke()
                day_lbl = f"{w_short[dt.weekday()]} · {dt.day} {m_short[dt.month - 1]}"
                cr.set_font_size(10.0); de = cr.text_extents(day_lbl)
                self._rrect(cr, x + 6, base_y - 34, de.width + 12, 17, 5)
                cr.set_source_rgba(0.55, 0.36, 0.96, 0.16); cr.fill()
                cr.set_source_rgba(0.78, 0.68, 1.0, 0.95); cr.move_to(x + 12, base_y - 22); cr.show_text(day_lbl)
            if is_past: cr.set_source_rgba(0.55, 0.58, 0.68, (0.32 if is_major else (0.16 if is_hour else 0.06)) * fog_a)
            elif 5.0 <= hr_f <= 8.0: cr.set_source_rgba(0.98, 0.70, 0.26, 0.72 if is_major else (0.48 if is_hour else 0.22))
            elif 17.0 <= hr_f <= 20.0: cr.set_source_rgba(0.65, 0.45, 1.00, 0.72 if is_major else (0.48 if is_hour else 0.22))
            else: cr.set_source_rgba(1, 1, 1, 0.48 if is_major else (0.24 if is_hour else 0.09))
            th = 24 if is_major else (14 if is_hour else 6); cr.set_line_width(1.6 if is_major else (1.2 if is_hour else 1.0))
            cr.move_to(x, base_y - th * 0.5); cr.line_to(x, base_y + th * 0.5); cr.stroke()
            if is_major:
                cr.set_font_size(10.5)
                cr.set_source_rgba(0.52, 0.56, 0.65, 0.65 * fog_a) if is_past else cr.set_source_rgba(0.62, 0.66, 0.76, 0.88)
                lbl = f"{dt.hour:02d}:00"; cr.move_to(x - cr.text_extents(lbl).width * 0.5, base_y + 27); cr.show_text(lbl)

        if now_x > -20:
            fog_w = 150.0; mist = cairo.LinearGradient(now_x - fog_w, 0, now_x, 0)
            mist.add_color_stop_rgba(0.0, 0.055, 0.059, 0.071, 0.96); mist.add_color_stop_rgba(0.65, 0.065, 0.068, 0.088, 0.55); mist.add_color_stop_rgba(1.0, 0.14, 0.12, 0.22, 0.14)
            cr.set_source(mist); cr.rectangle(max(0, now_x - fog_w), 0, min(w, now_x) - max(0, now_x - fog_w), h); cr.fill()
            if now_x - fog_w > 0:
                cr.set_source_rgba(0.055, 0.059, 0.071, 0.96); cr.rectangle(0, 0, min(w, now_x - fog_w), h); cr.fill()

        if -10 <= now_x <= w + 10:
            top_y, bot_y = 26.0, base_y + 18.0; cr.save()
            vmask = cairo.LinearGradient(0, top_y, 0, bot_y)
            vmask.add_color_stop_rgba(0, 1, 1, 1, 0); vmask.add_color_stop_rgba(0.14, 1, 1, 1, 1); vmask.add_color_stop_rgba(0.86, 1, 1, 1, 1); vmask.add_color_stop_rgba(1, 1, 1, 1, 0)
            neon = cairo.LinearGradient(now_x - 32, 0, now_x + 32, 0)
            neon.add_color_stop_rgba(0, 0.545, 0.361, 0.965, 0); neon.add_color_stop_rgba(0.5, 0.655, 0.545, 0.980, 0.24); neon.add_color_stop_rgba(1, 0.545, 0.361, 0.965, 0)
            cr.set_source(neon); cr.rectangle(now_x - 32, top_y, 64, bot_y - top_y); cr.mask(vmask); cr.new_path()
            core = cairo.LinearGradient(0, top_y, 0, bot_y)
            core.add_color_stop_rgba(0, 0.85, 0.80, 1.00, 0); core.add_color_stop_rgba(0.1, 0.95, 0.94, 1.00, 0.92); core.add_color_stop_rgba(0.9, 0.95, 0.94, 1.00, 0.92); core.add_color_stop_rgba(1, 0.85, 0.80, 1.00, 0)
            cr.set_source(core); cr.set_line_width(1.6); cr.move_to(now_x, top_y); cr.line_to(now_x, bot_y); cr.stroke(); cr.restore()
            cr.set_source_rgba(0.545, 0.361, 0.965, 0.35); cr.arc(now_x, base_y, 8.0, 0, 6.283); cr.fill()
            cr.set_source_rgb(0.98, 0.98, 1.0); cr.arc(now_x, base_y, 3.2, 0, 6.283); cr.fill()

        pad_r = 20.0; hm_str = now.strftime("%H:%M"); sec_str = now.strftime(":%S")
        cr.set_font_size(14.5); sec_slot_w = cr.text_extents(":00").width + 2.0
        cr.set_font_size(26.0); hm_ext = cr.text_extents(hm_str)
        sec_x = w - pad_r - sec_slot_w + 2.0; hm_x = sec_x - hm_ext.width - 1.5; time_y = 40.0
        cr.set_source_rgb(0.96, 0.97, 0.99); cr.move_to(hm_x, time_y); cr.show_text(hm_str)
        cr.set_font_size(14.5); cr.set_source_rgba(0.65, 0.52, 0.98, 0.90); cr.move_to(sec_x, time_y); cr.show_text(sec_str)
        w_names = ["Понедельник", "Вторник", "Среда", "Четверг", "Пятница", "Суббота", "Воскресенье"]
        m_names = ["января", "февраля", "марта", "апреля", "мая", "июня", "июля", "августа", "сентября", "октября", "ноября", "декабря"]
        date_str = f"{w_names[now.weekday()]} · {now.day} {m_names[now.month - 1]}"
        cr.select_font_face("Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_NORMAL)
        cr.set_font_size(11.5); cr.set_source_rgba(0.62, 0.66, 0.76, 0.88)
        cr.move_to(w - pad_r - cr.text_extents(date_str).width, time_y + 17.0); cr.show_text(date_str)
        cr.select_font_face("Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)

        self._card_hits = []; self._cycle_hits = []; placed_x = []
        items = list(self.alarms)
        if self.draft_alarm and not any(x["id"] == self.draft_alarm["id"] for x in items): items.append(self.draft_alarm)
        items.sort(key=lambda x: self._calc_dh(x, now))
        active_ids = {x["id"] for x in items}
        for aid, st in list(self._cap_state.items()):
            if aid not in active_ids and not st.get("dying"): st["dying"] = True; self._ensure_pan_anim()

        render_list = []
        for a in items:
            t_dh = self._calc_dh(a, now); aid = a["id"]; st = self._cap_state.get(aid)
            if st is None:
                st = {"dh": t_dh, "t_dh": t_dh, "y": base_y - 96 + 16, "t_y": base_y - 96, "alpha": 0.0, "scale": 0.78, "dying": False, "data": a}
                self._cap_state[aid] = st; self._ensure_pan_anim()
            else:
                st["dying"] = False; st["data"] = a
                if self._drag_alarm and self._drag_alarm["id"] == aid: st["dh"] = st["t_dh"] = t_dh
                elif abs(st["t_dh"] - t_dh) > 0.0005: st["t_dh"] = t_dh; self._ensure_pan_anim()
            render_list.append((aid, a, st, False))
        for aid, st in self._cap_state.items():
            if st.get("dying") and "data" in st: render_list.append((aid, st["data"], st, True))

        for aid, a, st, is_dying in render_list:
            ax = self._delta_h_to_x(st["dh"], w); st["last_x"] = ax
            bw, bh = 136, 54; bx = ax - bw * 0.5
            if not is_dying:
                level = sum(1 for px0, px1 in placed_x if not (bx + bw < px0 or bx > px1))
                placed_x.append((bx - 6, bx + bw + 6))
                new_ty = base_y - 96 - level * 66
                if abs(st["t_y"] - new_ty) > 0.2: st["t_y"] = new_ty; self._ensure_pan_anim()
            if ax < -220 or ax > w + 220: continue
            by = st["y"]; al_v = st["alpha"]; sc = st["scale"]
            is_sel = (aid == self.selected_id) and not is_dying; en = bool(a.get("enabled"))
            target_dt = now + datetime.timedelta(hours=st["t_dh"])
            day_tag = "сегодня" if target_dt.date() == now.date() else ("завтра" if target_dt.date() == (now + datetime.timedelta(days=1)).date() else w_short[target_dt.weekday()])
            cr.save(); cx_mid, cy_mid = ax, by + bh * 0.5
            cr.translate(cx_mid, cy_mid); cr.scale(sc, sc); cr.translate(-cx_mid, -cy_mid)
            cr.set_source_rgba(0.65, 0.48, 1.0, (0.85 if is_sel else (0.45 if en else 0.15)) * al_v)
            cr.set_line_width(2.0 if is_sel else 1.2); cr.move_to(ax, by + bh); cr.line_to(ax, base_y); cr.stroke()
            cr.arc(ax, base_y, 4.5 if is_sel else 3.2, 0, 6.283); cr.fill()
            self._rrect(cr, bx, by, bw, bh, 12)
            cr.set_source_rgba(0.11, 0.12, 0.16, 0.96 * al_v) if is_sel else cr.set_source_rgba(0.08, 0.09, 0.12, 0.94 * al_v); cr.fill_preserve()
            cr.set_source_rgba(0.65, 0.48, 1.0, 0.95 * al_v) if is_sel else cr.set_source_rgba(1, 1, 1, (0.14 if en else 0.05) * al_v)
            cr.set_line_width(1.6 if is_sel else 1.0); cr.stroke()
            cr.set_font_size(16.5); cr.set_source_rgba(1, 1, 1, al_v) if en else cr.set_source_rgba(0.45, 0.48, 0.56, al_v)
            cr.move_to(bx + 12, by + 24); cr.show_text(f"{a['hour']:02d}:{a['minute']:02d}")
            cr.set_font_size(9.2); cr.set_source_rgba(0.62, 0.66, 0.75, al_v)
            cr.move_to(bx + 12, by + 41); cr.show_text(f"{a.get('label', 'Будильник')[:10]} · {day_tag}"); cr.restore()
            if not is_dying: self._card_hits.append((a, bx, by, bw, bh))

    @staticmethod
    def _rrect(cr, x, y, w, h, r):
        cr.new_sub_path()
        cr.arc(x + w - r, y + r, r, -1.5708, 0); cr.arc(x + w - r, y + h - r, r, 0, 1.5708)
        cr.arc(x + r, y + h - r, r, 1.5708, 3.1416); cr.arc(x + r, y + r, r, 3.1416, 4.7124); cr.close_path()
