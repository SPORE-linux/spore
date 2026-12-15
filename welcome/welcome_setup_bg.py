import math, time
import cairo, gi
gi.require_version("Gtk", "3.0"); gi.require_version("Pango", "1.0"); gi.require_version("PangoCairo", "1.0")
from gi.repository import Gtk, GLib, PangoCairo
STEP_POS = [
    [(0.84, 0.24, 56.0), (0.14, 0.72, 34.0), (0.88, 0.78, 22.0)],
    [(0.15, 0.28, 56.0), (0.86, 0.68, 34.0), (0.80, 0.22, 22.0)],
    [(0.86, 0.30, 56.0), (0.82, 0.76, 34.0), (0.13, 0.64, 22.0)],
    [(0.14, 0.68, 56.0), (0.85, 0.26, 34.0), (0.18, 0.24, 22.0)],
    [(0.84, 0.72, 56.0), (0.15, 0.30, 34.0), (0.86, 0.26, 22.0)],
    [(0.50, 0.16, 56.0), (0.84, 0.74, 34.0), (0.16, 0.74, 22.0)],
]
STEP_NAMES = {
    "en": ["Keyboard layout", "Shortcut keys", "System style", "Time zone", "Wi-Fi network", "Almost ready"],
    "ru": ["Раскладка клавиатуры", "Сочетания клавиш", "Оформление системы", "Часовой пояс", "Сеть Wi-Fi", "Почти готово"],
    "de": ["Tastaturlayout", "Tastenkürzel", "Systemdesign", "Zeitzone", "WLAN-Netzwerk", "Fast fertig"],
}
def _draw_orb(cr, x: float, y: float, r: float, a: float):
    if a <= 0.005: return
    g = cairo.RadialGradient(x, y, r*0.7, x, y, r*1.48)
    g.add_color_stop_rgba(0, 1, 1, 1, 0.20 * a); g.add_color_stop_rgba(1, 1, 1, 1, 0)
    cr.set_source(g); cr.arc(x, y, r*1.48, 0, math.tau); cr.fill()
    b = cairo.RadialGradient(x-r*0.12, y-r*0.12, r*0.05, x, y, r)
    b.add_color_stop_rgba(0, 0.72, 0.75, 0.80, a); b.add_color_stop_rgba(0.68, 0.88, 0.90, 0.94, a); b.add_color_stop_rgba(1, 1, 1, 1, a)
    cr.set_source(b); cr.arc(x, y, r, 0, math.tau); cr.fill()
class SporeSetupCanvas(Gtk.DrawingArea):
    def __init__(self, lang: str = "en"):
        super().__init__()
        self.set_hexpand(True); self.set_vexpand(True)
        self.lang, self.step, self.t_move = lang, 0, time.monotonic()
        self.src = [(1.35, 0.15), (-0.35, 0.85), (1.35, 0.88)]
        self.dst = [(x, y) for x, y, _ in STEP_POS[0]]
        self._top_lo, self._sub_lo = self.create_pango_layout(""), self.create_pango_layout("")
        self._update_labels()
        self.connect("draw", self._on_draw); GLib.timeout_add(16, self._tick)
    def _update_labels(self):
        names = STEP_NAMES.get(self.lang, STEP_NAMES["en"])
        title = names[min(self.step, len(names) - 1)]
        self._top_lo.set_markup(f'<span font="Sans Bold 10" letter_spacing="3072" foreground="#9ad936">STEP {self.step + 1} OF 6</span>')
        self._sub_lo.set_markup(f'<span font="Sans SemiBold 20" letter_spacing="512" foreground="#f8fafc">{title}</span>')
    def set_step(self, step: int, lang: str = None):
        if lang: self.lang = lang
        now = time.monotonic(); p = min(1.0, (now - self.t_move) / 1.15); e = 1.0 - (1.0 - p) ** 5
        self.src = [(sx + (dx - sx)*e, sy + (dy - sy)*e) for (sx, sy), (dx, dy) in zip(self.src, self.dst)]
        self.step, self.t_move = step, now
        self.dst = [(x, y) for x, y, _ in STEP_POS[min(step, len(STEP_POS) - 1)]]
        self._update_labels()
    def _tick(self):
        if self.get_mapped(): self.queue_draw()
        return True
    def _on_draw(self, _, cr):
        alloc = self.get_allocation(); w, h = float(alloc.width), float(alloc.height)
        now = time.monotonic(); p = min(1.0, (now - self.t_move) / 1.15); e = 1.0 - (1.0 - p) ** 5
        if self.step >= 1:
          for i, ((sx, sy), (dx, dy), (_, _, r)) in enumerate(zip(self.src, self.dst, STEP_POS[0])):
              arc = math.sin(p * math.pi) * (0.06 if i % 2 == 0 else -0.06)
              ox = w * (sx + (dx - sx) * e + arc) + math.cos(now * 0.75 + i) * 10.0
              oy = h * (sy + (dy - sy) * e - arc * 0.7) + math.sin(now * 0.6 + i) * 8.0
              _draw_orb(cr, ox, oy, r, 0.28)
        if self.step >= 1:
            cr.set_source_rgba(1, 1, 1, 0.95); cr.move_to(56.0, 44.0); PangoCairo.show_layout(cr, self._top_lo)
            cr.move_to(56.0, 66.0); PangoCairo.show_layout(cr, self._sub_lo)
