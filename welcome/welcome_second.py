import time
import gi
gi.require_version("Gtk", "3.0"); gi.require_version("Pango", "1.0"); gi.require_version("PangoCairo", "1.0")
from gi.repository import Gtk, GLib, PangoCairo
SECOND_TXT = {
    "ru": (("Используете ли вы ", "второй", " язык?"), "Выберите второй язык", "Добавьте дополнительную раскладку клавиатуры для работы.",
           "Если вы захотите добавить второй язык позже — просто зайдите в Настройки.", "Да, использую", "Нет", "Выберите язык", "Продолжить"),
    "en": (("Do you use a ", "second", " language?"), "Choose your second language", "Add an extra keyboard layout for your daily workflow.",
           "If you want to add a second language later, just open Settings.", "Yes, I do", "No", "Select language", "Continue"),
    "de": (("Nutzen Sie eine ", "zweite", " Sprache?"), "Wählen Sie Ihre Zweitsprache", "Fügen Sie ein zusätzliches Tastaturlayout hinzu.",
           "Falls Sie später eine zweite Sprache hinzufügen möchten, öffnen Sie die Einstellungen.", "Ja, nutze ich", "Nein", "Sprache wählen", "Weiter"),
}
def _q_markup(parts: tuple, a: float) -> str:
    al = max(1, int(max(0.0, min(1.0, a)) * 65535)); p1, p2, p3 = parts
    return f'<span font="Sans Bold 36" letter_spacing="768" foreground="#f8fafc" alpha="{al}">{p1}</span><span font="Sans Bold 36" letter_spacing="768" foreground="#9ad936" alpha="{al}">{p2}</span><span font="Sans Bold 36" letter_spacing="768" foreground="#f8fafc" alpha="{al}">{p3}</span>'
class SporeSecondCanvas(Gtk.DrawingArea):
    def __init__(self, lang: str, on_show_ask, on_show_picker):
        super().__init__(); self.set_hexpand(True); self.set_vexpand(True)
        self.on_show_ask, self.on_show_picker = on_show_ask, on_show_picker
        self.t0, self.t_yes, self.t_exit, self._asked, self._picked = time.monotonic(), None, None, False, False
        self._parts, self._ht, self._hs, *_ = SECOND_TXT.get(lang, SECOND_TXT["en"])
        self._q_lo = self.create_pango_layout(""); self._q_lo.set_markup(_q_markup(self._parts, 0.01)); self._qw, self._qh = self._q_lo.get_pixel_size()
        self._hdr_lo, self._hsub_lo = self.create_pango_layout(""), self.create_pango_layout(""); self._last_qa, self._last_hdr = -1, None
        self.connect("draw", self._on_draw); GLib.timeout_add(16, self._tick)
    def trigger_yes(self):
        if self.t_yes is None: self.t_yes = time.monotonic()
    def trigger_exit(self, on_done):
        if self.t_exit is None: self.t_exit = time.monotonic(); GLib.timeout_add(650, lambda: (on_done(), False)[1])
    def _tick(self):
        now = time.monotonic()
        if not self._asked and (now - self.t0) >= 1.15: self._asked = True; self.on_show_ask()
        if self.t_yes and not self._picked and (now - self.t_yes) >= 2.05: self._picked = True; self.on_show_picker()
        self.queue_draw(); return self.get_mapped() and (self.t_exit is None or (now - self.t_exit) < 0.8)
    def _on_draw(self, _, cr):
        alloc = self.get_allocation(); w, h, cx, now = float(alloc.width), float(alloc.height), float(alloc.width) / 2.0, time.monotonic()
        in_e = 1.0 - (1.0 - min(1.0, max(0.0, (now - self.t0 - 0.55) / 1.05))) ** 3
        mt = (now - self.t_yes) if self.t_yes is not None else -1.0
        ex_f = 1.0 - min(1.0, (now - self.t_exit) / 0.60) if self.t_exit is not None else 1.0
        qa = in_e * (1.0 if mt < 0.0 else max(0.0, 1.0 - mt / 0.65)) * ex_f
        if qa > 0.005:
            qi = int(qa * 255)
            if qi != self._last_qa: self._last_qa = qi; self._q_lo.set_markup(_q_markup(self._parts, qa))
            cr.move_to(cx - self._qw / 2.0, h * 0.44 - self._qh - 26.0 + (1.0 - in_e) * 14.0); PangoCairo.show_layout(cr, self._q_lo)
        if mt >= 1.10:
            he = 1.0 - (1.0 - min(1.0, (mt - 1.10) / 0.60)) ** 3; n2 = min(len(self._hs), max(0, int(((mt - 1.55) / 0.65) * len(self._hs))))
            ha = int(he * ex_f * 255)
            if (ha, n2) != self._last_hdr:
                self._last_hdr = (ha, n2); al = max(1, int(he * ex_f * 65535))
                self._hdr_lo.set_markup(f'<span font="Sans SemiBold 22" letter_spacing="512" foreground="#f8fafc" alpha="{al}">{self._ht}</span>')
                self._hsub_lo.set_markup(f'<span font="Sans 11.5" foreground="#94a3b8" alpha="{al}">{self._hs[:n2]}</span>')
            cr.move_to(-36.0 + 92.0 * he, 46.0); PangoCairo.show_layout(cr, self._hdr_lo); cr.move_to(56.0, 84.0); PangoCairo.show_layout(cr, self._hsub_lo)
