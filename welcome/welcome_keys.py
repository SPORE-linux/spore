import math, time, subprocess
import gi
gi.require_version("Gtk", "3.0"); gi.require_version("Pango", "1.0"); gi.require_version("PangoCairo", "1.0")
from gi.repository import Gtk, GLib, PangoCairo
from welcome_intro import draw_orb, _bez
from welcome_apply import apply_keyboard_live
KEYS_ORBS = [
    (56.0, 1.16, 0.14, 0.82, 0.28,  2.3, -0.5,  0.40),
    (34.0, 1.18, 0.86, 0.87, 0.68, -1.9,  1.7,  1.25),
    (22.0, -0.16, 0.84, 0.14, 0.72, 0.9, -2.3, -1.85),
]
KEYS_TXT = {
    "ru": ("Переключение раскладки", "Выберите удобное сочетание клавиш для смены языка ввода.", "Продолжить", [
        ("Alt + Shift", "grp:alt_shift_toggle", "Классическое сочетание"),
        ("Super + Space", "grp:win_space_toggle", "Современный стандарт"),
        ("Caps Lock", "grp:caps_toggle", "Одной клавишей"),
        ("Ctrl + Shift", "grp:ctrl_shift_toggle", "Альтернативное"),
    ]),
    "en": ("Layout switching shortcut", "Choose a comfortable key combination to switch input languages.", "Continue", [
        ("Alt + Shift", "grp:alt_shift_toggle", "Classic shortcut"),
        ("Super + Space", "grp:win_space_toggle", "Modern standard"),
        ("Caps Lock", "grp:caps_toggle", "Single-key toggle"),
        ("Ctrl + Shift", "grp:ctrl_shift_toggle", "Alternative"),
    ]),
    "de": ("Tastenkürzel für Sprache", "Wählen Sie eine Tastenkombination zum Wechseln der Eingabesprache.", "Weiter", [
        ("Alt + Shift", "grp:alt_shift_toggle", "Klassisches Kürzel"),
        ("Super + Space", "grp:win_space_toggle", "Moderner Standard"),
        ("Caps Lock", "grp:caps_toggle", "Mit einer Taste"),
        ("Ctrl + Shift", "grp:ctrl_shift_toggle", "Alternatives Kürzel"),
    ]),
}
class SporeKeysCanvas(Gtk.DrawingArea):
    def __init__(self, h_t: str, h_s: str, on_show_ui):
        super().__init__()
        self.set_hexpand(True); self.set_vexpand(True)
        self._ht, self._hs, self.on_show_ui = h_t, h_s, on_show_ui
        self.t0, self.t_exit, self._shown, self._last_n = time.monotonic(), None, False, -1
        self._hdr_lo, self._hsub_lo = self.create_pango_layout(""), self.create_pango_layout("")
        self.connect("draw", self._on_draw); GLib.timeout_add(16, self._tick)
    def trigger_exit(self, on_done):
        if self.t_exit is None:
            self.t_exit = time.monotonic(); GLib.timeout_add(1850, lambda: (on_done(), False)[1])
    def _tick(self):
        now = time.monotonic()
        if not self._shown and (now - self.t0) >= 1.15: self._shown = True; self.on_show_ui()
        self.queue_draw(); return self.t_exit is None or (now - self.t_exit) < 2.0
    def _on_draw(self, _, cr):
        alloc = self.get_allocation(); w, h = float(alloc.width), float(alloc.height)
        now, dist = time.monotonic(), math.hypot(w, h) * 0.9
        dt = now - self.t0
        he = 1.0 - (1.0 - min(1.0, max(0.0, (dt - 0.15) / 0.55))) ** 3
        ome = 1.0 - (1.0 - min(1.0, max(0.0, (dt - 0.95) / 1.65))) ** 5
        ex_f = 1.0 - min(1.0, (now - self.t_exit) / 0.55) if self.t_exit is not None else 1.0
        if ome > 0.005:
            for idx, (r, srx, sry, trx, try_, ica, oca, oea) in enumerate(KEYS_ORBS):
                sx, sy = w * srx, h * sry
                tx, ty = w * trx + math.cos(now * 0.8 + idx) * 12.0, h * try_ + math.sin(now * 0.65 + idx) * 10.0
                ox, oy = _bez(ome, sx, sy, (sx+tx)*0.5+math.cos(ica)*340.0, (sy+ty)*0.5+math.sin(ica)*340.0, tx, ty)
                boost = math.sin(min(1.0, (now - self.t_exit) / 0.90) * math.pi) * 0.55 if self.t_exit is not None else 0.0
                if self.t_exit is not None:
                    ft = min(1.0, max(0.0, (now - self.t_exit - 1.0) / 0.65)) ** 2.4
                    ox, oy = _bez(ft, ox, oy, ox + math.cos(oca)*dist*0.45, oy + math.sin(oca)*dist*0.45, ox + math.cos(oea)*dist, oy + math.sin(oea)*dist)
                draw_orb(cr, ox, oy, r, (0.30 + 0.35 * boost) * ome, boost)
        if he > 0.01:
            n2 = min(len(self._hs), max(0, int(((dt - 0.55) / 0.65) * len(self._hs))))
            al = max(1, int(he * ex_f * 65535))
            if (al, n2) != self._last_n:
                self._last_n = (al, n2)
                self._hdr_lo.set_markup(f'<span font="Sans SemiBold 22" letter_spacing="512" foreground="#f8fafc" alpha="{al}">{self._ht}</span>')
                self._hsub_lo.set_markup(f'<span font="Sans 11.5" foreground="#94a3b8" alpha="{al}">{self._hs[:n2]}</span>')
            cr.move_to(-36.0 + 92.0 * he, 46.0); PangoCairo.show_layout(cr, self._hdr_lo)
            cr.move_to(56.0, 84.0); PangoCairo.show_layout(cr, self._hsub_lo)
def build_clean_keys_page(state: dict, on_next) -> Gtk.Overlay:
    lang = state.get("lang", "en")
    h_t, h_s, cont_t, opts = KEYS_TXT.get(lang, KEYS_TXT["en"])
    ov = Gtk.Overlay(); st = Gtk.Stack(transition_type=Gtk.StackTransitionType.CROSSFADE, transition_duration=450)
    st.set_halign(Gtk.Align.CENTER); st.set_valign(Gtk.Align.CENTER); st.add_named(Gtk.Box(), "empty")
    cv = SporeKeysCanvas(h_t, h_s, lambda: st.set_visible_child_name("ui")); ov.add(cv)
    center = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10, halign=Gtk.Align.CENTER, valign=Gtk.Align.CENTER)
    btns = []
    go_st = Gtk.Stack(transition_type=Gtk.StackTransitionType.CROSSFADE, transition_duration=260, halign=Gtk.Align.CENTER)
    go_st.set_size_request(288, 44); go_st.set_margin_top(10); go_st.add_named(Gtk.Box(), "none")
    b_go = Gtk.Button(label=cont_t, can_focus=False); b_go.get_style_context().add_class("cont-btn")
    b_go.connect("clicked", lambda *_: (st.set_visible_child_name("empty"), cv.trigger_exit(on_next))); go_st.add_named(b_go, "show")
    for title, xkb_opt, desc in opts:
        btn = Gtk.Button(can_focus=False); btn.get_style_context().add_class("choice-card"); btn.set_size_request(356, 48)
        row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        l1 = Gtk.Label(label=title, xalign=0); l1.get_style_context().add_class("card-h")
        l2 = Gtk.Label(label=desc, xalign=1); l2.get_style_context().add_class("card-p")
        row.pack_start(l1, True, True, 0); row.pack_end(l2, False, False, 0); btn.add(row)
        btn.connect("clicked", lambda _, b=btn, opt=xkb_opt: (state.update({"xkb_opt": opt}), apply_keyboard_live(state), [x.get_style_context().remove_class("active") for x in btns], b.get_style_context().add_class("active"), go_st.set_visible_child_name("show")))
        btns.append(btn); center.pack_start(btn, False, False, 0)
    center.pack_start(go_st, False, False, 0); st.add_named(center, "ui"); ov.add_overlay(st); return ov
