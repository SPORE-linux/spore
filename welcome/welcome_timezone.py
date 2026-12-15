import math, time
from datetime import datetime
from zoneinfo import ZoneInfo
import gi
gi.require_version("Gtk", "3.0"); gi.require_version("Pango", "1.0"); gi.require_version("PangoCairo", "1.0")
from gi.repository import Gtk, Gdk, GLib, PangoCairo
from welcome_intro import draw_orb, _bez
from welcome_apply import apply_clock_live
TZ_ORBS = [
    (56.0, -0.16, 0.72, 0.15, 0.68,  0.8, -2.2, -1.75),
    (34.0,  1.16, 0.24, 0.85, 0.26,  2.2, -0.6,  0.35),
    (22.0,  1.14, 0.86, 0.82, 0.78, -1.8,  1.8,  1.20),
]
ZONES = [
    ("Europe/Kaliningrad", "Калининград", "Kaliningrad", "UTC+2"),
    ("Europe/Moscow", "Москва", "Moscow", "UTC+3"),
    ("Europe/Samara", "Самара", "Samara", "UTC+4"),
    ("Asia/Yekaterinburg", "Екатеринбург", "Yekaterinburg", "UTC+5"),
    ("Asia/Novosibirsk", "Новосибирск", "Novosibirsk", "UTC+7"),
    ("Asia/Vladivostok", "Владивосток", "Vladivostok", "UTC+10"),
    ("Europe/Amsterdam", "Амстердам / Берлин", "Amsterdam / Berlin", "UTC+1"),
    ("Europe/London", "Лондон", "London", "UTC+0"),
    ("America/New_York", "Нью-Йорк", "New York", "UTC-5"),
    ("Asia/Tokyo", "Токио", "Tokyo", "UTC+9"),
]
TZ_TXT = {
    "ru": ("Часовой пояс и время", "Выберите ваш регион для точной синхронизации системных часов.", "24 часа", "12 часов", "Продолжить"),
    "en": ("Time zone and clock", "Select your nearest region for accurate system clock sync.", "24-hour", "12-hour", "Continue"),
    "de": ("Zeitzone & Uhrzeit", "Wählen Sie Ihre Region für die genaue Synchronisation der Systemuhr.", "24 Stunden", "12 Stunden", "Weiter"),
}
class SporeTzCanvas(Gtk.DrawingArea):
    def __init__(self, h_t: str, h_s: str, on_show_ui):
        super().__init__()
        self.set_hexpand(True); self.set_vexpand(True)
        self._ht, self._hs, self.on_show_ui = h_t, h_s, on_show_ui
        self.t0, self.t_exit, self._shown, self._last_a = time.monotonic(), None, False, -1
        self._hdr_lo, self._hsub_lo = self.create_pango_layout(""), self.create_pango_layout("")
        self.connect("draw", self._on_draw); GLib.timeout_add(16, self._tick)
    def trigger_exit(self, on_done):
        if self.t_exit is None:
            self.t_exit = time.monotonic(); GLib.timeout_add(1850, lambda: (on_done(), False)[1])
    def _tick(self):
        now = time.monotonic()
        if not self._shown and (now - self.t0) >= 0.85: self._shown = True; self.on_show_ui()
        self.queue_draw(); return self.t_exit is None or (now - self.t_exit) < 2.0
    def _on_draw(self, _, cr):
        alloc = self.get_allocation(); w, h = float(alloc.width), float(alloc.height)
        cx, now, dist = w / 2.0, time.monotonic(), math.hypot(w, h) * 0.9
        dt = now - self.t0
        he = 1.0 - (1.0 - min(1.0, max(0.0, (dt - 0.15) / 0.65))) ** 3
        ome = 1.0 - (1.0 - min(1.0, max(0.0, (dt - 0.55) / 1.65))) ** 5
        ex_f = 1.0 - min(1.0, (now - self.t_exit) / 0.55) if self.t_exit is not None else 1.0
        if ome > 0.005:
            for idx, (r, srx, sry, trx, try_, ica, oca, oea) in enumerate(TZ_ORBS):
                sx, sy = w * srx, h * sry
                tx, ty = w * trx + math.cos(now * 0.8 + idx) * 12.0, h * try_ + math.sin(now * 0.65 + idx) * 10.0
                ox, oy = _bez(ome, sx, sy, (sx+tx)*0.5+math.cos(ica)*340.0, (sy+ty)*0.5+math.sin(ica)*340.0, tx, ty)
                boost = math.sin(min(1.0, (now - self.t_exit) / 0.90) * math.pi) * 0.55 if self.t_exit is not None else 0.0
                if self.t_exit is not None:
                    ft = min(1.0, max(0.0, (now - self.t_exit - 1.0) / 0.65)) ** 2.4
                    ox, oy = _bez(ft, ox, oy, ox + math.cos(oca)*dist*0.45, oy + math.sin(oca)*dist*0.45, ox + math.cos(oea)*dist, oy + math.sin(oea)*dist)
                draw_orb(cr, ox, oy, r, (0.30 + 0.35 * boost) * ome, boost)
        if he > 0.01:
            al = max(1, int(he * ex_f * 65535))
            if al != self._last_a:
                self._last_a = al
                self._hdr_lo.set_markup(f'<span font="Sans Bold 28" letter_spacing="640" foreground="#f8fafc" alpha="{al}">{self._ht}</span>')
                self._hsub_lo.set_markup(f'<span font="Sans 12.5" foreground="#cbd5e1" alpha="{al}">{self._hs}</span>')
            hw, _ = self._hdr_lo.get_pixel_size(); sw, _ = self._hsub_lo.get_pixel_size()
            y_off = (1.0 - he) * 14.0
            cr.move_to(cx - hw / 2.0, 48.0 + y_off); PangoCairo.show_layout(cr, self._hdr_lo)
            cr.move_to(cx - sw / 2.0, 88.0 + y_off); PangoCairo.show_layout(cr, self._hsub_lo)
def build_clean_tz_page(state: dict, on_next) -> Gtk.Overlay:
    lang = state.get("lang", "en"); h_t, h_s, f24_t, f12_t, cont_t = TZ_TXT.get(lang, TZ_TXT["en"])
    state.setdefault("tz", "Europe/Amsterdam" if lang != "ru" else "Europe/Moscow"); state.setdefault("clock_24h", True)
    ov = Gtk.Overlay(); st = Gtk.Stack(transition_type=Gtk.StackTransitionType.CROSSFADE, transition_duration=450)
    st.set_halign(Gtk.Align.CENTER); st.set_valign(Gtk.Align.START); st.set_margin_top(int(Gdk.Screen.get_default().get_height() * 0.34))
    st.add_named(Gtk.Box(), "empty"); cv = SporeTzCanvas(h_t, h_s, lambda: st.set_visible_child_name("ui")); ov.add(cv)
    box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14, halign=Gtk.Align.CENTER)
    clk_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=0, halign=Gtk.Align.CENTER)
    clk_lbl, ampm_lbl, sub_lbl = Gtk.Label(), Gtk.Label(valign=Gtk.Align.END), Gtk.Label()
    ampm_lbl.set_margin_bottom(7); ampm_lbl.set_margin_start(10)
    ampm_rev = Gtk.Revealer(transition_type=Gtk.RevealerTransitionType.SLIDE_RIGHT, transition_duration=280)
    ampm_rev.set_reveal_child(not state["clock_24h"]); ampm_rev.add(ampm_lbl)
    clk_row.pack_start(clk_lbl, False, False, 0); clk_row.pack_start(ampm_rev, False, False, 0)
    def upd_clock():
        try: now = datetime.now(ZoneInfo(state["tz"]))
        except Exception: now = datetime.now()
        t_str = now.strftime("%H:%M" if state["clock_24h"] else "%I:%M")
        mer = "AM" if now.hour < 12 else "PM"
        clk_lbl.set_markup(f'<span font="Sans Bold 46" letter_spacing="2048" foreground="#f8fafc">{t_str}</span>')
        ampm_lbl.set_markup(f'<span font="Sans Bold 17" letter_spacing="1024" foreground="#9ad936">{mer}</span>')
        ampm_rev.set_reveal_child(not state["clock_24h"])
        off = next((u for z, _, _, u in ZONES if z == state["tz"]), "UTC")
        sub_lbl.set_markup(f'<span font="Sans 12" foreground="#9ad936">{off}</span><span font="Sans 12" foreground="#94a3b8">  ·  {now.strftime("%a, %d %b %Y")}</span>')
        return st.get_parent() is not None
    upd_clock(); GLib.timeout_add(1000, upd_clock)
    box.pack_start(clk_row, False, False, 0); box.pack_start(sub_lbl, False, False, 4)
    dd_ev = Gtk.EventBox(halign=Gtk.Align.CENTER); dd_ev.set_visible_window(True); dd_ev.get_style_context().add_class("dd-box")
    dd_w = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0); dd_ev.add(dd_w)
    cur_city = next((r if lang == "ru" else e for z, r, e, _ in ZONES if z == state["tz"]), "Amsterdam / Berlin")
    dl = Gtk.Label(label=f"{cur_city}   ▾"); db = Gtk.Button(can_focus=False); db.add(dl); db.get_style_context().add_class("dd-head")
    dr = Gtk.Revealer(transition_type=Gtk.RevealerTransitionType.SLIDE_DOWN, transition_duration=220)
    sc = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER, vscrollbar_policy=Gtk.PolicyType.AUTOMATIC); sc.set_size_request(320, 220)
    pb = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0); sep = Gtk.Box(); sep.get_style_context().add_class("dd-sep"); pb.pack_start(sep, False, False, 2)
    bot_rev = Gtk.Revealer(transition_type=Gtk.RevealerTransitionType.CROSSFADE, transition_duration=200); bot_rev.set_reveal_child(True)
    for zid, ru_n, en_n, utc in ZONES:
        nm = ru_n if lang == "ru" else en_n
        ib = Gtk.Button(label=f"{nm} ({utc})", can_focus=False); ib.get_style_context().add_class("lang-item"); ib.get_child().set_xalign(0)
        ib.connect("clicked", lambda _, z=zid, n=nm: (state.update({"tz": z}), dl.set_text(f"{n}   ▾"), dr.set_reveal_child(False), bot_rev.set_reveal_child(True), upd_clock()))
        pb.pack_start(ib, False, False, 0)
    sc.add(pb); dr.add(sc)
    db.connect("clicked", lambda *_: (opened := not dr.get_reveal_child(), dr.set_reveal_child(opened), bot_rev.set_reveal_child(not opened)))
    dd_w.pack_start(db, False, False, 0); dd_w.pack_start(dr, False, False, 0); box.pack_start(dd_ev, False, False, 2)
    bot_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14, halign=Gtk.Align.CENTER)
    frow = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12, halign=Gtk.Align.CENTER)
    b24 = Gtk.Button(label=f24_t, can_focus=False); b24.get_style_context().add_class("choice-card"); b24.get_style_context().add_class("active"); b24.set_size_request(154, 42)
    b12 = Gtk.Button(label=f12_t, can_focus=False); b12.get_style_context().add_class("choice-card"); b12.set_size_request(154, 42)
    b24.connect("clicked", lambda *_: (state.update({"clock_24h": True}), apply_clock_live(True), b24.get_style_context().add_class("active"), b12.get_style_context().remove_class("active"), upd_clock()))
    b12.connect("clicked", lambda *_: (state.update({"clock_24h": False}), apply_clock_live(False), b12.get_style_context().add_class("active"), b24.get_style_context().remove_class("active"), upd_clock()))
    frow.pack_start(b24, False, False, 0); frow.pack_start(b12, False, False, 0); bot_box.pack_start(frow, False, False, 0)
    b_go = Gtk.Button(label=cont_t, can_focus=False, halign=Gtk.Align.CENTER); b_go.get_style_context().add_class("cont-btn")
    b_go.connect("clicked", lambda *_: (st.set_visible_child_name("empty"), cv.trigger_exit(on_next)))
    bot_box.pack_start(b_go, False, False, 4); bot_rev.add(bot_box); box.pack_start(bot_rev, False, False, 0)
    st.add_named(box, "ui"); ov.add_overlay(st); return ov
