import gi
gi.require_version("Gtk", "3.0")
from gi.repository import Gtk, Gdk, GLib
import cairo
from clock_backend import save_cfg

TONES = ["Импульс SPORE", "Золотой рассвет", "Мягкий пульс", "Без звука"]
DAYS_1 = ["П", "В", "С", "Ч", "П", "С", "В"]

class AlarmEditorCanvas(Gtk.DrawingArea):
    def __init__(self, app, al, is_new, on_close):
        super().__init__()
        self.app = app
        self.al = al
        self.is_new = is_new
        self.on_close = on_close
        self.set_hexpand(True); self.set_vexpand(True)
        self.set_can_focus(True)
        self.add_events(
            Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.POINTER_MOTION_MASK |
            Gdk.EventMask.SCROLL_MASK | Gdk.EventMask.KEY_PRESS_MASK |
            Gdk.EventMask.LEAVE_NOTIFY_MASK | Gdk.EventMask.BUTTON_RELEASE_MASK
        )
        self.connect("draw", self._draw)
        self.connect("scroll-event", self._scroll)
        self.connect("button-press-event", self._press)
        self.connect("button-release-event", lambda _w, _e: setattr(self, "_drag_tape", None))
        self.connect("motion-notify-event", self._motion)
        self.connect("leave-notify-event", self._leave)
        self.connect("key-press-event", self._key)

        self._editing_name = False
        self._hover_id = None
        self._hits = []

        # Состояния 60-FPS анимаций
        self._drag_tape = None
        self._h_pos = float(al['hour'])
        self._m_pos = float(al['minute'])
        ds = set(al.get("days", list()))
        self._day_alphas = [1.0 if i in ds else 0.0 for i in range(7)]
        self._save_alpha = 0.0
        self._close_alpha = 0.0
        self._anim_id = None

    def _ensure_anim(self):
        if self._anim_id is None:
            self._anim_id = GLib.timeout_add(16, self._tick_anim)

    def _tick_anim(self):
        active = False
        dh = self.al["hour"] - self._h_pos
        if dh > 12.0: dh -= 24.0
        elif dh < -12.0: dh += 24.0
        if abs(dh) > 0.008:
            self._h_pos = (self._h_pos + dh * 0.24) % 24.0
            active = True
        else:
            self._h_pos = float(self.al["hour"])

        dm = self.al["minute"] - self._m_pos
        if dm > 30.0: dm -= 60.0
        elif dm < -30.0: dm += 60.0
        if abs(dm) > 0.008:
            self._m_pos = (self._m_pos + dm * 0.24) % 60.0
            active = True
        else:
            self._m_pos = float(self.al["minute"])
        ds = set(self.al.get("days", list()))
        for i in range(7):
            t_a = 1.0 if i in ds else 0.0
            c_a = self._day_alphas[i]
            if abs(t_a - c_a) > 0.015:
                self._day_alphas[i] = c_a + (t_a - c_a) * 0.25; active = True
            else:
                self._day_alphas[i] = t_a

        t_sav = 1.0 if self._hover_id == "save" else 0.0
        if abs(t_sav - self._save_alpha) > 0.015:
            self._save_alpha += (t_sav - self._save_alpha) * 0.25; active = True
        else:
            self._save_alpha = t_sav

        t_cls = 1.0 if self._hover_id == "close" else 0.0
        if abs(t_cls - self._close_alpha) > 0.015:
            self._close_alpha += (t_cls - self._close_alpha) * 0.25; active = True
        else:
            self._close_alpha = t_cls

        self.queue_draw()
        if not active:
            self._anim_id = None; return False
        return True

    def _set_cur(self, name):
        win = self.get_window()
        if win and getattr(self, "_cur", None) != name:
            self._cur = name
            win.set_cursor(Gdk.Cursor.new_from_name(self.get_display(), name))

    def _sync(self):
        save_cfg(self.app.cfg)
        self.app.alarm_horizon.notify_changed()
        self.app.alarm_list_canvas.queue_draw()
        self._ensure_anim()

    def _step_h(self, d):
        self.al["hour"] = (self.al["hour"] + d) % 24
        self._sync()

    def _step_m(self, d):
        self.al["minute"] = (self.al["minute"] + d) % 60
        self._sync()

    def _scroll(self, _w, ev):
        if 48 <= ev.y <= 165:
            step = -1 if ev.direction == Gdk.ScrollDirection.UP else 1
            if ev.y < 106:
                self.al["hour"] = (self.al["hour"] + step) % 24
            else:
                self.al["minute"] = (self.al["minute"] + step) % 60
            self._sync()
            return True
        return False

    def _leave(self, _w, _e):
        self._hover_id = None
        self._set_cur("default")
        self._ensure_anim()
        return False

    def _key(self, _w, ev):
        if self._type_target in ("h", "m"):
            if ev.keyval in (Gdk.KEY_Escape, Gdk.KEY_Return, Gdk.KEY_KP_Enter):
                self._type_target = None; self._type_buf = ""; self.queue_draw(); return True
            uni = Gdk.keyval_to_unicode(ev.keyval)
            ch = chr(uni) if uni else ""
            if ch.isdigit():
                self._type_buf += ch
                val = int(self._type_buf)
                if self._type_target == "h":
                    self.al["hour"] = min(23, val)
                    if len(self._type_buf) >= 2:
                        self._type_target = "m"; self._type_buf = ""
                else:
                    self.al["minute"] = min(59, val)
                    if len(self._type_buf) >= 2:
                        self._type_target = None; self._type_buf = ""
                self._sync(); return True
        if not self._editing_name:
            if ev.keyval == Gdk.KEY_Escape:
                self.on_close(None, False); return True
            return False
        if ev.keyval in (Gdk.KEY_Return, Gdk.KEY_KP_Enter, Gdk.KEY_Escape):
            self._editing_name = False; self._sync(); return True
        if ev.keyval == Gdk.KEY_BackSpace:
            self.al["label"] = self.al.get("label", "")[:-1]
            self._sync(); return True
        ch = chr(Gdk.keyval_to_unicode(ev.keyval)) if Gdk.keyval_to_unicode(ev.keyval) else ""
        if ch and ch.isprintable() and len(self.al.get("label", "")) < 22:
            self.al["label"] = self.al.get("label", "") + ch
            self._sync(); return True
        return False

    def _motion(self, _w, ev):
        if self._drag_tape:
            kind, x0, val0 = self._drag_tape
            dx = ev.x - x0
            if kind == "h":
                nv = (val0 - int(round(dx / 24.0))) % 24
                if nv != self.al["hour"]:
                    self.al["hour"] = nv; self._sync()
            else:
                nv = (val0 - int(round(dx / 16.0))) % 60
                if nv != self.al["minute"]:
                    self.al["minute"] = nv; self._sync()
            return True
        hid = next((k for k, x0, y0, x1, y1 in self._hits if x0 <= ev.x <= x1 and y0 <= ev.y <= y1), None)
        if hid != self._hover_id:
            self._hover_id = hid
            self._set_cur("ew-resize" if hid in ("tape_h", "tape_m") else ("pointer" if hid else "default"))
            self._ensure_anim()
        return False

    def _press(self, _w, ev):
        if ev.button != 1: return False
        self.grab_focus()
        hid = next((k for k, x0, y0, x1, y1 in self._hits if x0 <= ev.x <= x1 and y0 <= ev.y <= y1), None)
        self._editing_name = (hid == "name")
        if hid == "close":
            self.on_close(None, False)
        elif hid == "save":
            if not self.al.get("label", "").strip():
                self.al["label"] = "Будильник"
            if self.is_new and all(x["id"] != self.al["id"] for x in self.app.cfg.get("alarms", list())):
                self.app.cfg.setdefault("alarms", list()).append(self.al)
                self.app.alarm_horizon.alarms = self.app.cfg["alarms"]
            self._sync(); self.on_close(None, True)
        elif hid == "del":
            self.app.alarm_horizon.spawn_delete_particles(self.al)
            self.app.cfg["alarms"] = [x for x in self.app.cfg.get("alarms", list()) if x["id"] != self.al["id"]]
            save_cfg(self.app.cfg); self.app.alarm_horizon.alarms = self.app.cfg["alarms"]
            self.on_close(None, True)
        elif hid == "tape_h":
            self._drag_tape = ("h", ev.x, self.al["hour"])
        elif hid == "tape_m":
            self._drag_tape = ("m", ev.x, self.al["minute"])
        elif hid == "preset":
            ds = set(self.al.get("days", list()))
            presets = [{0,1,2,3,4}, {0,1,2,3,4,5,6}, {5,6}, set()]
            idx = next((i for i, s in enumerate(presets) if s == ds), -1)
            self.al["days"] = sorted(presets[(idx + 1) % len(presets)])
            self._sync()
        elif hid == "tone":
            idx = (TONES.index(self.al.get("tone", TONES[0])) + 1) % len(TONES)
            self.al["tone"] = TONES[idx]; self._sync()
        elif isinstance(hid, tuple) and hid[0] == "day":
            ds = set(self.al.get("days", list()))
            d = hid[1]
            ds.discard(d) if d in ds else ds.add(d)
            self.al["days"] = sorted(ds); self._sync()
        self._ensure_anim()
        return True

    def _draw(self, _w, cr):
        alloc = self.get_allocation()
        w, h = alloc.width, alloc.height
        self._hits = []

        cr.set_source_rgb(0.055, 0.059, 0.072)
        cr.rectangle(0, 0, w, h); cr.fill()
        cr.select_font_face("Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)

        # 1. Шапка
        cr.set_font_size(10.5); cr.set_source_rgb(0.60, 0.64, 0.72)
        cr.move_to(16, 22)
        cr.show_text("НОВЫЙ БУДИЛЬНИК" if self.is_new else "НАСТРОЙКА БУДИЛЬНИКА")

        cx_b, cy_b = w - 26, 18
        ca = self._close_alpha
        cr.new_path(); cr.arc(cx_b, cy_b, 13, 0, 6.283)
        cr.set_source_rgba(0.05 + 0.89 * ca, 0.05 + 0.22 * ca, 0.07 + 0.20 * ca, 0.05 + 0.20 * ca); cr.fill()
        cr.set_source_rgb(0.65 + 0.33 * ca, 0.69 - 0.21 * ca, 0.78 - 0.30 * ca)
        cr.set_line_width(1.4)
        cr.move_to(cx_b - 4, cy_b - 4); cr.line_to(cx_b + 4, cy_b + 4)
        cr.move_to(cx_b + 4, cy_b - 4); cr.line_to(cx_b - 4, cy_b + 4); cr.stroke()
        self._hits.append(("close", cx_b - 14, cy_b - 14, cx_b + 14, cy_b + 14))

        # 2. Безрамочная кинолента во всю ширину со сквозной центральной осью и мягким затуханием по краям
        dy, dh = 36, 116
        cx_mid = w * 0.5

        tracks = [
            ("tape_h", self._h_pos, 24, dy + 32.0, True),
            ("tape_m", self._m_pos, 60, dy + 86.0, False),
        ]

        for tid, pos_v, mod_n, ry, is_h in tracks:
            # Тонкая горизонтальная подложка дорожки во всю ширину
            cr.set_source_rgba(1, 1, 1, 0.025)
            cr.rectangle(0, ry - 22, w, 44); cr.fill()

            cr.save()
            cr.rectangle(0, ry - 22, w, 44); cr.clip()

            base_i = int(round(pos_v))
            frac = pos_v - base_i
            spacing = 52.0

            # Перфорация и риски нониуса сверху и снизу дорожки
            sub_px = frac * spacing
            for k in range(-16, 17):
                kx = cx_mid + k * 13.0 - sub_px
                is_maj = (k % 4 == 0)
                cr.set_source_rgba(1, 1, 1, 0.28 if is_maj else 0.09)
                cr.set_line_width(1.1 if is_maj else 1.0)
                cr.move_to(kx, ry - 21); cr.line_to(kx, ry - (15 if is_maj else 18)); cr.stroke()

            # Цифры с плавным перекатом и затуханием к краям
            for off in (-3, -2, -1, 0, 1, 2, 3):
                rel = off - frac
                x_pos = cx_mid + rel * spacing
                dist = abs(rel)
                if dist > 3.1:
                    continue
                t = max(0.0, 1.0 - dist / 2.8)
                sz = 12.5 + 11.5 * (t ** 2.0)
                alpha = (t ** 1.6)
                val_i = (base_i + off) % mod_n
                val_s = f"{val_i:02d}"

                cr.set_font_size(sz)
                ext = cr.text_extents(val_s)
                if dist < 0.45:
                    if is_h and 5 <= val_i <= 10:
                        cr.set_source_rgba(0.99, 0.74, 0.28, alpha)
                    elif is_h and 17 <= val_i <= 21:
                        cr.set_source_rgba(0.76, 0.58, 1.00, alpha)
                    else:
                        cr.set_source_rgba(0.98, 0.98, 1.00, alpha)
                else:
                    cr.set_source_rgba(0.55, 0.60, 0.70, alpha * 0.62)

                cr.move_to(x_pos - ext.width * 0.5, ry + ext.height * 0.42)
                cr.show_text(val_s)

            cr.restore()
            self._hits.append((tid, 0, ry - 22, w, ry + 22))

        # Мягкое затемнение (fade) левого и правого краёв панели
        for fx0, fx1, a0, a1 in [(0, 42, 0.96, 0.0), (w - 42, w, 0.0, 0.96)]:
            fg = cairo.LinearGradient(fx0, 0, fx1, 0)
            fg.add_color_stop_rgba(0.0, 0.055, 0.059, 0.072, a0)
            fg.add_color_stop_rgba(1.0, 0.055, 0.059, 0.072, a1)
            cr.set_source(fg); cr.rectangle(fx0, dy, 42, dh); cr.fill()

        # Единая сквозная лазерная ось по центру через обе дорожки + треугольные засечки
        cr.new_path()
        axis_grad = cairo.LinearGradient(0, dy, 0, dy + dh)
        axis_grad.add_color_stop_rgba(0.00, 0.65, 0.48, 1.0, 0.15)
        axis_grad.add_color_stop_rgba(0.50, 0.72, 0.56, 1.0, 0.85)
        axis_grad.add_color_stop_rgba(1.00, 0.65, 0.48, 1.0, 0.15)
        cr.set_source(axis_grad)
        cr.set_line_width(1.4)
        cr.move_to(cx_mid, dy + 2); cr.line_to(cx_mid, dy + dh - 2); cr.stroke()

        # Верхний и нижний треугольный указатель видоискателя
        cr.set_source_rgb(0.68, 0.52, 1.0)
        cr.move_to(cx_mid - 4, dy + 2); cr.line_to(cx_mid + 4, dy + 2); cr.line_to(cx_mid, dy + 7); cr.close_path(); cr.fill()
        cr.move_to(cx_mid - 4, dy + dh - 2); cr.line_to(cx_mid + 4, dy + dh - 2); cr.line_to(cx_mid, dy + dh - 7); cr.close_path(); cr.fill()

        # 3. Дни недели (опущены ниже с чистым воздухом)
        py = 184
        cr.set_font_size(9.5); cr.set_source_rgb(0.55, 0.58, 0.66)
        cr.move_to(16, py); cr.show_text("ПОВТОР")

        ds = set(self.al.get("days", list()))
        p_txt = "Каждый день" if ds == {0,1,2,3,4,5,6} else ("Выходные" if ds == {5,6} else ("Сбросить" if ds == {0,1,2,3,4} else "Будни"))
        cr.set_font_size(9.5); pe = cr.text_extents(p_txt)
        pw, ph = pe.width + 16, 20; px_b = w - 16 - pw
        self._rrect(cr, px_b, py - 14, pw, ph, 10)
        cr.set_source_rgba(0.55, 0.36, 0.96, 0.24) if self._hover_id == "preset" else cr.set_source_rgba(1, 1, 1, 0.06)
        cr.fill()
        cr.set_source_rgb(0.85, 0.88, 0.95); cr.move_to(px_b + 8, py - 0.5); cr.show_text(p_txt)
        self._hits.append(("preset", px_b, py - 14, px_b + pw, py + 6))

        cy_d = 218
        gap = (w - 32 - 7 * 32) / 6.0
        for i, d_ch in enumerate(DAYS_1):
            cx_d = 16 + 16 + i * (32 + gap)
            da = self._day_alphas[i]
            cr.new_path(); cr.arc(cx_d, cy_d, 16, 0, 6.283)
            cr.set_source_rgb(0.085 + 0.405 * da, 0.092 + 0.138 * da, 0.115 + 0.815 * da)
            cr.fill_preserve()
            cr.set_source_rgba(0.65, 0.48, 1.0, 0.08 + 0.48 * da)
            cr.set_line_width(1.0); cr.stroke()
            cr.set_source_rgb(0.58 + 0.42 * da, 0.62 + 0.38 * da, 0.72 + 0.28 * da)
            cr.set_font_size(11.0); de = cr.text_extents(d_ch)
            cr.move_to(cx_d - de.width * 0.5, cy_d + 4); cr.show_text(d_ch)
            self._hits.append((("day", i), cx_d - 16, cy_d - 16, cx_d + 16, cy_d + 16))

        # 4. Карточка настроек (Название + Сигнал) с нормальным отступом от кнопок снизу
        oy = 256
        self._rrect(cr, 14, oy, w - 28, 84, 14)
        cr.set_source_rgb(0.072, 0.078, 0.098); cr.fill_preserve()
        cr.set_source_rgba(1, 1, 1, 0.06); cr.set_line_width(1.0); cr.stroke()

        cr.new_path(); cr.set_source_rgba(1, 1, 1, 0.06)
        cr.move_to(26, oy + 42); cr.line_to(w - 26, oy + 42); cr.stroke()

        cr.set_font_size(11.0); cr.set_source_rgb(0.55, 0.58, 0.66)
        cr.move_to(26, oy + 25); cr.show_text("Название")
        lbl_val = self.al.get("label", "Будильник") + ("|" if self._editing_name else "")
        le = cr.text_extents(lbl_val)
        cr.set_source_rgb(0.68, 0.54, 1.0) if self._editing_name else cr.set_source_rgb(0.95, 0.96, 0.99)
        cr.move_to(w - 26 - le.width, oy + 25); cr.show_text(lbl_val)
        self._hits.append(("name", 14, oy, w - 14, oy + 42))

        cr.set_source_rgb(0.55, 0.58, 0.66); cr.move_to(26, oy + 67); cr.show_text("Сигнал")
        t_val = f"{self.al.get('tone', TONES[0])}  ›"
        te = cr.text_extents(t_val)
        cr.set_source_rgb(0.76, 0.64, 1.0) if self._hover_id == "tone" else cr.set_source_rgb(0.88, 0.90, 0.95)
        cr.move_to(w - 26 - te.width, oy + 67); cr.show_text(t_val)
        self._hits.append(("tone", 14, oy + 42, w - 14, oy + 84))

        # 5. Кнопки Сохранить и Удалить снизу с чистым зазором
        has_del = not self.is_new
        by_s = (h - 90) if has_del else (h - 52)
        sa = self._save_alpha
        self._rrect(cr, 16, by_s, w - 32, 36, 18)
        cr.set_source_rgb(0.96 - 0.47 * sa, 0.96 - 0.73 * sa, 0.98 - 0.05 * sa); cr.fill()
        cr.set_source_rgb(0.05 + 0.95 * sa, 0.06 + 0.94 * sa, 0.08 + 0.92 * sa)
        cr.set_font_size(12.0); se = cr.text_extents("Сохранить")
        cr.move_to(w * 0.5 - se.width * 0.5, by_s + 22.5); cr.show_text("Сохранить")
        self._hits.append(("save", 16, by_s, w - 16, by_s + 36))

        if has_del:
            by_d = h - 46
            is_dh = (self._hover_id == "del")
            self._rrect(cr, 16, by_d, w - 32, 34, 17)
            cr.set_source_rgba(0.94, 0.27, 0.27, 0.26 if is_dh else 0.12); cr.fill_preserve()
            cr.set_source_rgba(0.94, 0.27, 0.27, 0.55 if is_dh else 0.28); cr.set_line_width(1.0); cr.stroke()
            cr.set_source_rgb(1.0, 1.0, 1.0) if is_dh else cr.set_source_rgb(0.97, 0.44, 0.44)
            cr.set_font_size(11.5); de_t = cr.text_extents("Удалить будильник")
            cr.move_to(w * 0.5 - de_t.width * 0.5, by_d + 21.0); cr.show_text("Удалить будильник")
            self._hits.append(("del", 16, by_d, w - 16, by_d + 34))

    @staticmethod
    def _rrect(cr, x, y, w, h, r):
        cr.new_sub_path()
        cr.arc(x + w - r, y + r, r, -1.5708, 0); cr.arc(x + w - r, y + h - r, r, 0, 1.5708)
        cr.arc(x + r, y + h - r, r, 1.5708, 3.1416); cr.arc(x + r, y + r, r, 3.1416, 4.7124); cr.close_path()
