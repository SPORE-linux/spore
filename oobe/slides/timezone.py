#!/usr/bin/env python3
from datetime import datetime, timedelta
import gi
gi.require_version("Gtk", "3.0")
from gi.repository import Gtk, GLib
from logger import log

TEXTS = {
    "ru": ("ШАГ 03  •  ВРЕМЯ", "Формат и время", "Выберите отображение часов или задайте время вручную.", "24-часовой", "12-часовой", "Назад", "Продолжить"),
    "en": ("STEP 03  •  TIME", "Time & Format", "Choose your clock format or set the current time manually.", "24-hour", "12-hour", "Back", "Continue"),
    "de": ("SCHRITT 03  •  ZEIT", "Zeit & Format", "Wählen Sie das Uhrzeitformat oder stellen Sie die Uhrzeit manuell ein.", "24-Stunden", "12-Stunden", "Zurück", "Weiter"),
}

class TimezoneSlide(Gtk.Box):
    def __init__(self, state: dict, on_back_cb, on_next_cb):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=18)
        self.state = state
        self.on_back_cb = on_back_cb
        self.on_next_cb = on_next_cb
        self.state.setdefault("time_24h", True)
        self._time_offset = timedelta(0)

        self.set_valign(Gtk.Align.CENTER)
        self.set_halign(Gtk.Align.CENTER)
        self.set_margin_bottom(56)

        hdr = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        hdr.set_halign(Gtk.Align.CENTER)
        self.lbl_eye = Gtk.Label()
        self.lbl_eye.get_style_context().add_class("step-eyebrow")
        self.lbl_title = Gtk.Label()
        self.lbl_title.get_style_context().add_class("step-title")
        self.lbl_desc = Gtk.Label()
        self.lbl_desc.get_style_context().add_class("step-desc")
        hdr.pack_start(self.lbl_eye, False, False, 0)
        hdr.pack_start(self.lbl_title, False, False, 0)
        hdr.pack_start(self.lbl_desc, False, False, 0)
        self.pack_start(hdr, False, False, 0)

        card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=18)
        card.set_size_request(500, -1)
        card.set_halign(Gtk.Align.CENTER)
        card.get_style_context().add_class("profile-shell")

        clock_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        clock_box.set_halign(Gtk.Align.CENTER)
        self.lbl_clock = Gtk.Label()
        self.lbl_date = Gtk.Label()
        self.lbl_date.get_style_context().add_class("step-desc")
        clock_box.pack_start(self.lbl_clock, False, False, 0)
        clock_box.pack_start(self.lbl_date, False, False, 0)
        card.pack_start(clock_box, False, False, 2)

        fmt_grid = Gtk.Grid(column_homogeneous=True, column_spacing=12)
        self.btn_24h = Gtk.Button()
        self.btn_24h.set_size_request(-1, 46)
        self.btn_24h.connect("clicked", lambda _b: self._set_24h(True))
        self.btn_12h = Gtk.Button()
        self.btn_12h.set_size_request(-1, 46)
        self.btn_12h.connect("clicked", lambda _b: self._set_24h(False))
        fmt_grid.attach(self.btn_24h, 0, 0, 1, 1)
        fmt_grid.attach(self.btn_12h, 1, 0, 1, 1)
        card.pack_start(fmt_grid, False, False, 0)

        blocks_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        blocks_row.set_halign(Gtk.Align.CENTER)
        self.ent_hh = Gtk.Entry()
        self.ent_hh.set_max_length(2)
        self.ent_hh.set_width_chars(2)
        self.ent_hh.set_alignment(0.5)
        self.ent_hh.set_size_request(92, 54)
        self.ent_hh.set_placeholder_text("ЧЧ")
        self.ent_hh.get_style_context().add_class("spore-input")
        self.ent_hh.connect("changed", self._on_hh_changed)

        lbl_colon = Gtk.Label()
        lbl_colon.set_markup("<span font='24' weight='bold' foreground='#ffffff'>:</span>")

        self.ent_mm = Gtk.Entry()
        self.ent_mm.set_max_length(2)
        self.ent_mm.set_width_chars(2)
        self.ent_mm.set_alignment(0.5)
        self.ent_mm.set_size_request(92, 54)
        self.ent_mm.set_placeholder_text("ММ")
        self.ent_mm.get_style_context().add_class("spore-input")
        self.ent_mm.connect("changed", self._on_mm_changed)

        blocks_row.pack_start(self.ent_hh, False, False, 0)
        blocks_row.pack_start(lbl_colon, False, False, 0)
        blocks_row.pack_start(self.ent_mm, False, False, 0)
        card.pack_start(blocks_row, False, False, 2)

        nav = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        nav.set_margin_top(6)
        self.btn_back = Gtk.Button()
        self.btn_back.set_size_request(132, 44)
        self.btn_back.get_style_context().add_class("btn-subtle")
        self.btn_back.connect("clicked", lambda _b: self.on_back_cb())
        self.btn_next = Gtk.Button()
        self.btn_next.set_size_request(176, 44)
        self.btn_next.get_style_context().add_class("btn-lime")
        self.btn_next.connect("clicked", self._on_next)
        nav.pack_start(self.btn_back, False, False, 0)
        nav.pack_end(self.btn_next, False, False, 0)
        card.pack_start(nav, False, False, 0)

        self.pack_start(card, False, False, 0)
        self.refresh()
        GLib.timeout_add(1000, self._tick_clock)

    def _sanitize_digits(self, entry: Gtk.Entry, handler) -> str:
        digits = "".join(c for c in entry.get_text() if c.isdigit())[:2]
        if digits != entry.get_text():
            entry.handler_block_by_func(handler)
            entry.set_text(digits)
            entry.set_position(-1)
            entry.handler_unblock_by_func(handler)
        return digits

    def _on_hh_changed(self, entry: Gtk.Entry):
        d = self._sanitize_digits(entry, self._on_hh_changed)
        if len(d) == 2:
            if int(d) > 23:
                entry.handler_block_by_func(self._on_hh_changed)
                entry.set_text("23")
                entry.handler_unblock_by_func(self._on_hh_changed)
            self.ent_mm.grab_focus()
        self._sync_manual_time()

    def _on_mm_changed(self, entry: Gtk.Entry):
        d = self._sanitize_digits(entry, self._on_mm_changed)
        if len(d) == 2 and int(d) > 59:
            entry.handler_block_by_func(self._on_mm_changed)
            entry.set_text("59")
            entry.handler_unblock_by_func(self._on_mm_changed)
        self._sync_manual_time()

    def _sync_manual_time(self):
        hs = self.ent_hh.get_text().strip()
        ms = self.ent_mm.get_text().strip()
        if len(hs) == 2 and len(ms) == 2:
            hh, mm = int(hs), int(ms)
            base = datetime.now()
            target = base.replace(hour=hh, minute=mm, second=0, microsecond=0)
            self._time_offset = target - base
            self.state["manual_time"] = f"{hh:02d}:{mm:02d}:00"
            self._tick_clock()

    def _set_24h(self, val: bool):
        self.state["time_24h"] = val
        self._sync_styles()
        self._tick_clock()

    def _on_next(self, _b):
        log.info("TimezoneSlide: 24h=%s, manual=%s", self.state.get("time_24h"), self.state.get("manual_time"))
        self.on_next_cb()

    def _sync_styles(self):
        is_24 = bool(self.state.get("time_24h", True))
        for btn, active in ((self.btn_24h, is_24), (self.btn_12h, not is_24)):
            ctx = btn.get_style_context()
            ctx.remove_class("chip-btn-active")
            ctx.remove_class("chip-btn")
            ctx.add_class("chip-btn-active" if active else "chip-btn")

    def _tick_clock(self):
        now = datetime.now() + self._time_offset
        fmt = "%H:%M:%S" if self.state.get("time_24h", True) else "%I:%M:%S %p"
        self.lbl_clock.set_markup(f"<span font='44' weight='bold' foreground='#ffffff'>{now.strftime(fmt)}</span>")
        self.lbl_date.set_text(now.strftime("%A, %d %B %Y"))
        return True

    def refresh(self):
        lang = self.state.get("lang", "ru")
        eye, title, desc, b24, b12, back_l, next_l = TEXTS.get(lang, TEXTS["en"])
        self.lbl_eye.set_text(eye)
        self.lbl_title.set_text(title)
        self.lbl_desc.set_text(desc)
        self.btn_24h.set_label(b24)
        self.btn_12h.set_label(b12)
        self.ent_hh.set_placeholder_text("ЧЧ" if lang == "ru" else ("SS" if lang == "de" else "HH"))
        self.ent_mm.set_placeholder_text("ММ" if lang == "ru" else "MM")
        self.btn_back.set_label(f"←  {back_l}")
        self.btn_next.set_label(f"{next_l}  →")
        self._sync_styles()
        self._tick_clock()
