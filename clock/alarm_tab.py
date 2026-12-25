from alarm_editor_canvas import AlarmEditorCanvas
import time, datetime
import gi
gi.require_version("Gtk", "3.0")
from gi.repository import Gtk, Gdk, GLib
import cairo
from clock_backend import save_cfg
from alarm_horizon import AlarmHorizonWidget, _local_now

DAYS_SHORT = ["Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Вс"]

def _countdown_str(al, now):
    if not al.get("enabled"):
        return "Выкл", 0.0
    days = set(al.get("days", list()))
    for off in range(8):
        cand = (now + datetime.timedelta(days=off)).replace(
            hour=al["hour"], minute=al["minute"], second=0, microsecond=0
        )
        if cand <= now:
            continue
        if not days or cand.weekday() in days:
            mins = int((cand - now).total_seconds() // 60)
            prog = max(0.04, min(1.0, 1.0 - mins / 1440.0))
            return f"через {mins // 60} ч {mins % 60:02d} м", prog
    return "", 0.0

class AlarmListCanvas(Gtk.DrawingArea):
    def __init__(self, app, bind_cursor):
        super().__init__()
        self.app = app; self.bind_cursor = bind_cursor
        self.set_hexpand(True); self.set_vexpand(True)
        self.add_events(
            Gdk.EventMask.POINTER_MOTION_MASK | Gdk.EventMask.BUTTON_PRESS_MASK |
            Gdk.EventMask.LEAVE_NOTIFY_MASK | Gdk.EventMask.SCROLL_MASK
        )
        self.connect("draw", self._draw); self.connect("motion-notify-event", self._motion)
        self.connect("button-press-event", self._press); self.connect("leave-notify-event", self._leave)
        self.connect("scroll-event", self._scroll)
        self._hover_idx = -1; self._hover_del = False; self._hover_alphas = dict(); self._sw_alphas = dict()
        self._scroll_y = 0.0; self._target_scroll = 0.0; self._anim_id = None; self._hits = list()

    def _ensure_anim(self):
        if self._anim_id is None:
            self._anim_id = GLib.timeout_add(8, self._tick)

    def _set_cur(self, name):
        win = self.get_window()
        if win and getattr(self, "_cur", None) != name:
            self._cur = name
            win.set_cursor(Gdk.Cursor.new_from_name(self.get_display(), name))

    def _scroll(self, _w, ev):
        als = self.app.cfg.get("alarms", list())
        max_s = max(0.0, len(als) * 66 - (self.get_allocation().height - 16))
        step = -72.0 if ev.direction == Gdk.ScrollDirection.UP else 72.0
        self._target_scroll = max(0.0, min(max_s, self._target_scroll + step))
        self._ensure_anim(); return True

    def _tick(self):
        active = False
        diff = self._target_scroll - self._scroll_y
        if abs(diff) > 0.35: self._scroll_y += diff * 0.22; active = True
        else: self._scroll_y = self._target_scroll
        for i, a in enumerate(self.app.cfg.get("alarms", list())):
            th = 1.0 if i == self._hover_idx else 0.0
            ch = self._hover_alphas.get(i, 0.0)
            if abs(th - ch) > 0.015: self._hover_alphas[i] = ch + (th - ch) * 0.24; active = True
            else: self._hover_alphas[i] = th
            ts = 1.0 if a.get("enabled") else 0.0
            cs = self._sw_alphas.get(a["id"], ts)
            if abs(ts - cs) > 0.015: self._sw_alphas[a["id"]] = cs + (ts - cs) * 0.22; active = True
            else: self._sw_alphas[a["id"]] = ts
        self.queue_draw()
        if not active: self._anim_id = None; return False
        return True

    def _leave(self, _w, _e):
        self._hover_idx = -1; self._hover_del = False; self._set_cur("default"); self._ensure_anim(); return False

    def _motion(self, _w, ev):
        hi, hd = -1, False
        for idx, a, y0, y1, sw_r, del_r in self._hits:
            if y0 <= ev.y <= y1:
                hi = idx; dx, dy, dw, dh = del_r
                hd = (dx <= ev.x <= dx + dw and dy <= ev.y <= dy + dh)
                break
        if hi != self._hover_idx or hd != self._hover_del:
            self._hover_idx, self._hover_del = hi, hd
            self._set_cur("pointer" if hi >= 0 else "default")
            self._ensure_anim()
        return False

    def _press(self, _w, ev):
        if ev.button != 1: return False
        for idx, a, y0, y1, sw_r, del_r in self._hits:
            if y0 <= ev.y <= y1:
                sx, sy, sw, sh = sw_r; dx, dy, dw, dh = del_r
                if sx <= ev.x <= sx + sw and sy <= ev.y <= sy + sh:
                    a["enabled"] = not bool(a.get("enabled"))
                    save_cfg(self.app.cfg); self.app.alarm_horizon.queue_draw(); self._ensure_anim()
                elif dx <= ev.x <= dx + dw and dy <= ev.y <= dy + dh:
                    self.app.alarm_horizon.spawn_delete_particles(a)
                    self.app.cfg["alarms"] = list(x for x in self.app.cfg.get("alarms", list()) if x["id"] != a["id"])
                    save_cfg(self.app.cfg); self.app.alarm_horizon.alarms = self.app.cfg["alarms"]
                    self.app.alarm_horizon.queue_draw(); self._hover_idx = -1; self._ensure_anim()
                else:
                    _open_alarm_drawer(self.app, self.bind_cursor, a)
                return True
        return False

    def _draw(self, _w, cr):
        alloc = self.get_allocation(); w, h = alloc.width, alloc.height
        cr.set_source_rgb(0.055, 0.059, 0.072); cr.rectangle(0, 0, w, h); cr.fill()
        now = _local_now()
        als = sorted(self.app.cfg.get("alarms", list()), key=lambda x: x["hour"] * 60 + x["minute"])
        self.app.alarm_horizon.alarms = als
        max_s = max(0.0, len(als) * 66 - (h - 10))
        self._scroll_y = max(0.0, min(max_s, self._scroll_y))
        self._target_scroll = max(0.0, min(max_s, self._target_scroll))
        self._hits = list()
        cr.select_font_face("Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
        y = 4.0 - self._scroll_y

        for idx, a in enumerate(als):
            rh = 58.0
            if y + rh < 0: y += 66.0; continue
            if y > h: break
            ha = self._hover_alphas.get(idx, 0.0)
            sa = self._sw_alphas.get(a["id"], 1.0 if a.get("enabled") else 0.0)
            self._rrect(cr, 2, y, w - 4, rh, 12.0)
            cr.set_source_rgb(0.082 + 0.02 * ha, 0.088 + 0.02 * ha, 0.112 + 0.02 * ha); cr.fill_preserve()
            cr.set_source_rgba(0.62, 0.44, 1.0, 0.14 + 0.25 * sa); cr.set_line_width(1.0); cr.stroke()

            cr.set_font_size(19.0)
            cr.set_source_rgba(0.96, 0.97, 1.0, 0.45 + 0.55 * sa)
            cr.move_to(14, y + 27); cr.show_text(f"{a['hour']:02d}:{a['minute']:02d}")

            cd_s, _ = _countdown_str(a, now)
            days = a.get("days", list())
            d_txt = "Ежедневно" if len(days) == 7 else (", ".join(DAYS_SHORT[d] for d in sorted(days)) if days else (a.get("label") or "Один раз"))
            cr.set_font_size(9.5); cr.set_source_rgba(0.58, 0.62, 0.72, 0.88)
            cr.move_to(14, y + 45); cr.show_text(f"{d_txt} · {cd_s}" if cd_s else d_txt)

            # Плавный тумблер
            sw_x, sw_y, sw_w, sw_h = w - 72.0, y + 18.0, 38.0, 22.0
            self._rrect(cr, sw_x, sw_y, sw_w, sw_h, 11.0)
            cr.set_source_rgb(0.18 + 0.40 * sa, 0.19 + 0.21 * sa, 0.24 + 0.72 * sa); cr.fill()
            cr.set_source_rgb(0.98, 0.98, 1.0)
            cr.arc(sw_x + 11.0 + sa * 16.0, sw_y + 11.0, 8.0, 0, 6.283); cr.fill()

            # Кнопка удаления
            del_r = (w - 28.0, y + 17.0, 22.0, 24.0)
            cr.set_font_size(11.0); cr.set_source_rgba(0.92, 0.35, 0.35, 0.95 if (idx == self._hover_idx and self._hover_del) else 0.45)
            cr.move_to(w - 21.0, y + 33.0); cr.show_text("✕")

            self._hits.append((idx, a, y, y + rh, (sw_x - 4, sw_y - 4, sw_w + 8, sw_h + 8), del_r))
            y += 66.0

    @staticmethod
    def _rrect(cr, x, y, w, h, r):
        cr.new_sub_path()
        cr.arc(x + w - r, y + r, r, -1.5708, 0); cr.arc(x + w - r, y + h - r, r, 0, 1.5708)
        cr.arc(x + r, y + h - r, r, 1.5708, 3.1416); cr.arc(x + r, y + r, r, 3.1416, 4.7124); cr.close_path()

def build_alarm_view(app, bind_cursor):
    wrap = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL)
    app.alarm_horizon = AlarmHorizonWidget(
        on_select=lambda a: _open_alarm_drawer(app, bind_cursor, a),
        on_create_at=lambda h, m: _create_alarm_at(app, bind_cursor, h, m),
        on_move=lambda aid, h, m: _move_alarm(app, bind_cursor, aid, h, m),
    )
    app.alarm_horizon.alarms = app.cfg.get("alarms", list())
    wrap.pack_start(app.alarm_horizon, True, True, 0)

    app.alarm_right_stack = Gtk.Stack()
    app.alarm_right_stack.set_size_request(315, -1); app.alarm_right_stack.set_hexpand(False)
    app.alarm_right_stack.set_transition_duration(240)

    ov_page = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
    ov_page.get_style_context().add_class("dark-panel")
    top = Gtk.Box(spacing=8); top.set_margin_start(14); top.set_margin_end(14); top.set_margin_top(14)
    lbl = Gtk.Label(xalign=0); lbl.set_markup("<b>БУДИЛЬНИКИ</b>")
    add_b = Gtk.Button(label="+ Новый"); add_b.get_style_context().add_class("reset-pill")
    add_b.connect("clicked", lambda _w: _create_alarm_at(app, bind_cursor, 8, 0))
    bind_cursor(add_b, "pointer"); top.pack_start(lbl, True, True, 0); top.pack_end(add_b, False, False, 0)
    ov_page.pack_start(top, False, False, 0)

    app.alarm_list_canvas = AlarmListCanvas(app, bind_cursor)
    app.alarm_list_canvas.set_margin_start(12); app.alarm_list_canvas.set_margin_end(12); app.alarm_list_canvas.set_margin_bottom(10)
    ov_page.pack_start(app.alarm_list_canvas, True, True, 0)
    app.alarm_right_stack.add_named(ov_page, "summary")

    app.alarm_drawer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
    app.alarm_drawer.get_style_context().add_class("dark-panel"); app.alarm_drawer.get_style_context().add_class("dark-pad")
    app.alarm_right_stack.add_named(app.alarm_drawer, "detail")
    wrap.pack_start(app.alarm_right_stack, False, False, 0)

    def _tick_horizon():
        if app.stack.get_visible_child_name() == "alarm":
            app.alarm_horizon.queue_draw(); app.alarm_list_canvas.queue_draw()
        return True
    GLib.timeout_add(1000, _tick_horizon)
    return wrap

def _move_alarm(app, bind_cursor, aid, h, m):
    al_obj = None
    if app.alarm_horizon.draft_alarm and app.alarm_horizon.draft_alarm["id"] == aid:
        app.alarm_horizon.draft_alarm["hour"], app.alarm_horizon.draft_alarm["minute"] = h, m
        al_obj = app.alarm_horizon.draft_alarm
    else:
        for a in app.cfg.get("alarms", list()):
            if a["id"] == aid: a["hour"], a["minute"] = h, m; al_obj = a; break
        save_cfg(app.cfg)
    if al_obj: app.alarm_horizon.focus_alarm(al_obj)
    app.alarm_horizon.notify_changed(); app.alarm_list_canvas.queue_draw()
    if getattr(app, "_drawer_sync_fn", None): app._drawer_sync_fn()

def _create_alarm_at(app, bind_cursor, h, m):
    new_al = {"id": f"al_{int(time.time()*1000)}", "hour": h, "minute": m, "label": "Будильник", "days": list(), "enabled": True}
    app.alarm_horizon._cap_state.pop(new_al["id"], None)
    app.alarm_horizon.draft_alarm = new_al; app.alarm_horizon.selected_id = new_al["id"]
    app.alarm_horizon.notify_changed(); app.alarm_horizon.focus_alarm(new_al)
    _open_alarm_drawer(app, bind_cursor, new_al, is_new=True)

def _open_alarm_drawer(app, bind_cursor, al, is_new=False):
    app.alarm_horizon.selected_id = al["id"]; app.alarm_horizon.focus_alarm(al)
    for ch in app.alarm_drawer.get_children(): app.alarm_drawer.remove(ch)
    def _close(_w, committed=False):
        if is_new and not committed: app.alarm_horizon.spawn_delete_particles(al)
        app.alarm_horizon.draft_alarm = None; app.alarm_horizon.selected_id = None; app._drawer_sync_fn = None
        app.alarm_horizon.notify_changed(); app.alarm_list_canvas.queue_draw()
        app.alarm_right_stack.set_transition_type(Gtk.StackTransitionType.SLIDE_RIGHT)
        app.alarm_right_stack.set_visible_child_name("summary")
    ed = AlarmEditorCanvas(app, al, is_new, _close)
    app._drawer_sync_fn = ed._ensure_anim
    app.alarm_drawer.pack_start(ed, True, True, 0); app.alarm_drawer.show_all()
    app.alarm_right_stack.set_transition_type(Gtk.StackTransitionType.SLIDE_LEFT)
    app.alarm_right_stack.set_visible_child_name("detail")
