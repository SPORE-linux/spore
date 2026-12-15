import time
import gi
gi.require_version("Gtk", "3.0")
from gi.repository import Gtk, GLib

class PseudoBarPreview(Gtk.Revealer):
    def __init__(self):
        super().__init__(transition_type=Gtk.RevealerTransitionType.SLIDE_DOWN, transition_duration=380)
        self.set_valign(Gtk.Align.START)
        self.set_halign(Gtk.Align.FILL)

        wrap = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        wrap.set_margin_top(14); wrap.set_margin_start(28); wrap.set_margin_end(28)

        self.bar = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        self.bar.get_style_context().add_class("pseudo-bar")
        self.bar.set_size_request(-1, 38)

        self.start_pill = Gtk.Label(label="●  SPORE")
        self.start_pill.get_style_context().add_class("bar-accent-pill")
        self.win_pill = Gtk.Label(label="Файлы • Рабочий стол")
        self.win_pill.get_style_context().add_class("bar-pill")

        self.clock_lbl = Gtk.Label(label=time.strftime("%H:%M"))
        self.clock_lbl.get_style_context().add_class("bar-pill")
        self.tray_lbl = Gtk.Label(label="RU   Wi-Fi   100%")
        self.tray_lbl.get_style_context().add_class("bar-pill")

        self.bar.pack_start(self.start_pill, False, False, 4)
        self.bar.pack_start(self.win_pill, False, False, 0)
        self.bar.pack_end(self.clock_lbl, False, False, 4)
        self.bar.pack_end(self.tray_lbl, False, False, 0)

        self.hint = Gtk.Label(label="")
        self.hint.set_halign(Gtk.Align.CENTER)
        self.hint.get_style_context().add_class("bar-hint")

        wrap.pack_start(self.bar, False, False, 0)
        wrap.pack_start(self.hint, False, False, 0)
        self.add(wrap)
        GLib.timeout_add(15000, self._tick_clock)

    def _tick_clock(self):
        self.clock_lbl.set_text(time.strftime("%H:%M"))
        return True

    def set_hint_text(self, text: str):
        self.hint.set_text(text)
