import time
import gi
gi.require_version("Gtk", "3.0"); gi.require_version("Pango", "1.0"); gi.require_version("PangoCairo", "1.0")
from gi.repository import Gtk, GLib, PangoCairo
CUSTOM_TXT = {
    "ru": ("Хотите настроить всё под свой вкус?",
           ("Вы можете зайти в Настройки в раздел ", "Кастомизация", " и настроить тему, обои, курсор, выделение, панель и т.д."),
           "Продолжить"),
    "en": ("Want to tailor every detail to your taste?",
           ("Open Settings → ", "Customization", " to fine-tune your theme, wallpaper, cursor, selection, panel, and more."),
           "Continue"),
    "de": ("Möchten Sie jedes Detail nach Ihrem Geschmack anpassen?",
           ("Öffnen Sie Einstellungen → ", "Anpassung", ", um Design, Hintergrundbild, Cursor, Auswahl, Leiste und mehr anzupassen."),
           "Weiter"),
}
def _sub_mk(parts: tuple, a: float) -> str:
    al = max(1, int(max(0.0, min(1.0, a)) * 65535))
    p1, p2, p3 = parts
    return f'<span font="Sans 13" foreground="#94a3b8" alpha="{al}">{p1}</span><span font="Sans SemiBold 13" foreground="#9ad936" alpha="{al}">{p2}</span><span font="Sans 13" foreground="#94a3b8" alpha="{al}">{p3}</span>'
class SporeCustomHintCanvas(Gtk.DrawingArea):
    def __init__(self, lang: str, on_show_btn):
        super().__init__()
        self.set_hexpand(True); self.set_vexpand(True)
        self._ht, self._parts, _ = CUSTOM_TXT.get(lang, CUSTOM_TXT["en"])
        self.on_show_btn, self.t0, self.t_exit, self._shown, self._last_a = on_show_btn, time.monotonic(), None, False, -1
        self._t_lo, self._s_lo = self.create_pango_layout(""), self.create_pango_layout("")
        self.connect("draw", self._on_draw); GLib.timeout_add(16, self._tick)
    def trigger_exit(self, on_done):
        if self.t_exit is None:
            self.t_exit = time.monotonic(); GLib.timeout_add(550, lambda: (on_done(), False)[1])
    def _tick(self):
        now = time.monotonic()
        if not self._shown and (now - self.t0) >= 1.15: self._shown = True; self.on_show_btn()
        self.queue_draw(); return self.t_exit is None or (now - self.t_exit) < 0.75
    def _on_draw(self, _, cr):
        alloc = self.get_allocation(); w, h = float(alloc.width), float(alloc.height)
        cx, cy, now = w / 2.0, h / 2.0 - 28.0, time.monotonic()
        in_e = 1.0 - (1.0 - min(1.0, max(0.0, (now - self.t0 - 0.15) / 0.65))) ** 3
        sub_e = 1.0 - (1.0 - min(1.0, max(0.0, (now - self.t0 - 0.55) / 0.65))) ** 3
        ex_f = 1.0 - min(1.0, (now - self.t_exit) / 0.50) if self.t_exit is not None else 1.0
        a1, a2 = in_e * ex_f, sub_e * ex_f
        if a1 > 0.005:
            al = max(1, int(a1 * 65535))
            self._t_lo.set_markup(f'<span font="Sans Bold 34" letter_spacing="768" foreground="#f8fafc" alpha="{al}">{self._ht}</span>')
            tw, th = self._t_lo.get_pixel_size()
            cr.move_to(cx - tw / 2.0, cy - th - 10.0 + (1.0 - in_e) * 14.0); PangoCairo.show_layout(cr, self._t_lo)
        if a2 > 0.005:
            self._s_lo.set_markup(_sub_mk(self._parts, a2))
            sw, _ = self._s_lo.get_pixel_size()
            cr.move_to(cx - sw / 2.0, cy + 16.0 + (1.0 - sub_e) * 10.0); PangoCairo.show_layout(cr, self._s_lo)
def build_clean_custom_hint_page(state: dict, on_next) -> Gtk.Overlay:
    lang = state.get("lang", "en"); _, _, cont_t = CUSTOM_TXT.get(lang, CUSTOM_TXT["en"])
    ov = Gtk.Overlay(); st = Gtk.Stack(transition_type=Gtk.StackTransitionType.CROSSFADE, transition_duration=350)
    st.set_halign(Gtk.Align.CENTER); st.set_valign(Gtk.Align.END); st.set_margin_bottom(76)
    st.set_size_request(288, 46); st.add_named(Gtk.Box(), "none")
    cv = SporeCustomHintCanvas(lang, lambda: st.set_visible_child_name("show"))
    b_go = Gtk.Button(label=cont_t, can_focus=False); b_go.get_style_context().add_class("cont-btn")
    b_go.connect("clicked", lambda *_: (st.set_visible_child_name("none"), cv.trigger_exit(on_next))); st.add_named(b_go, "show")
    ov.add(cv); ov.add_overlay(st); return ov
