#!/usr/bin/env python3
import gi

gi.require_version("Gtk", "3.0")
from gi.repository import Gtk, GLib
from i18n import t

LANGS = [
    ("en", "English", "United States / International"),
    ("ru", "Русский", "Россия / СНГ"),
    ("de", "Deutsch", "Deutschland / Österreich"),
]

TOGGLES = [
    ("grp:alt_shift_toggle", "Alt + Shift"),
    ("grp:win_space_toggle", "Super + Space"),
    ("grp:caps_toggle", "Caps Lock"),
]

class LanguageSlide(Gtk.Box):
    def __init__(self, state: dict, on_lang_changed_cb, on_next_cb):
        super().__init__(orientation=Gtk.Orientation.HORIZONTAL, spacing=64)
        self.state = state
        self.on_lang_changed_cb = on_lang_changed_cb
        self._lang_cards = {}
        self._key_btns = {}

        self.set_size_request(980, 440)
        self.set_valign(Gtk.Align.CENTER)
        self.set_halign(Gtk.Align.CENTER)

        # Используем Gtk.Fixed для левой колонки — координаты букв привязаны к пикселям и НЕ МОГУТ прыгать ни на 1px
        self.left_fixed = Gtk.Fixed()
        self.left_fixed.set_size_request(450, 340)
        self.left_fixed.set_valign(Gtk.Align.START)

        self.lbl_eye = Gtk.Label(xalign=0, yalign=0)
        self.lbl_eye.set_size_request(450, 24)
        self.lbl_eye.get_style_context().add_class("step-eyebrow")
        self.left_fixed.put(self.lbl_eye, 24, 90)

        self.lbl_title = Gtk.Label(xalign=0, yalign=0)
        self.lbl_title.set_size_request(450, 76)
        self.lbl_title.get_style_context().add_class("step-title")
        self.left_fixed.put(self.lbl_title, 24, 120)

        self.lbl_desc = Gtk.Label(xalign=0, yalign=0)
        self.lbl_desc.set_size_request(450, 96)
        self.lbl_desc.set_line_wrap(True)
        self.lbl_desc.set_max_width_chars(44)
        self.lbl_desc.get_style_context().add_class("step-desc")
        self.left_fixed.put(self.lbl_desc, 24, 196)

        self.pack_start(self.left_fixed, False, False, 0)

        # Правая колонка
        right = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        right.set_size_request(460, 400)
        right.set_valign(Gtk.Align.START)
        right.set_margin_top(26)

        for code, name, sub in LANGS:
            eb = Gtk.EventBox()
            card = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
            card.set_size_request(460, 56)
            card.get_style_context().add_class("opt-card")
            l_name = Gtk.Label(xalign=0, yalign=0.5)
            l_name.set_markup(f"<span size='large' weight='bold'>{name}</span>")
            l_sub = Gtk.Label(label=sub, xalign=1, yalign=0.5)
            l_sub.get_style_context().add_class("step-desc")
            card.pack_start(l_name, True, True, 0)
            card.pack_end(l_sub, False, False, 0)
            eb.add(card)
            eb.connect("button-press-event", self._on_lang, code)
            right.pack_start(eb, False, False, 0)
            self._lang_cards[code] = card

        self.lbl_shortcut = Gtk.Label(xalign=0, yalign=0.5)
        self.lbl_shortcut.set_size_request(460, 22)
        self.lbl_shortcut.set_margin_top(12)
        self.lbl_shortcut.get_style_context().add_class("step-eyebrow")
        right.pack_start(self.lbl_shortcut, False, False, 0)

        k_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        k_row.set_size_request(460, 42)
        for opt, text in TOGGLES:
            btn = Gtk.Button(label=text)
            btn.get_style_context().add_class("chip-btn")
            btn.connect("clicked", self._on_key, opt)
            k_row.pack_start(btn, True, True, 0)
            self._key_btns[opt] = btn
        right.pack_start(k_row, False, False, 0)

        nav = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL)
        nav.set_size_request(460, 46)
        nav.set_margin_top(22)
        self.btn_next = Gtk.Button()
        self.btn_next.set_size_request(176, 44)
        self.btn_next.get_style_context().add_class("btn-lime")
        self.btn_next.connect("clicked", lambda _b: on_next_cb())
        nav.pack_end(self.btn_next, False, False, 0)
        right.pack_start(nav, False, False, 0)

        self.pack_start(right, False, False, 0)
        self._apply_texts()
        self._sync_cards()

    def _apply_texts(self):
        lang = self.state["lang"]
        self.lbl_eye.set_text(t(lang, "lang_eyebrow"))
        self.lbl_title.set_text(t(lang, "lang_title"))
        self.lbl_desc.set_text(t(lang, "lang_desc"))
        self.lbl_shortcut.set_text(t(lang, "lang_shortcut"))
        self.btn_next.set_label(t(lang, "btn_continue"))

    def _on_lang(self, _w, _e, code: str):
        if code == self.state["lang"]:
            return
        self.state["lang"] = code
        self.state["second_lang"] = "ru" if code == "en" else "en"
        self._sync_cards()

        targets = [self.left_fixed, self.lbl_shortcut, self.btn_next]
        step = {"i": 0}
        def _fade():
            step["i"] += 1
            if step["i"] <= 7:
                a = 1.0 - step["i"] / 7.0
                for w in targets:
                    w.set_opacity(a)
                return True
            if step["i"] == 8:
                self._apply_texts()
                self.on_lang_changed_cb()
            if step["i"] <= 16:
                a = (step["i"] - 8) / 8.0
                for w in targets:
                    w.set_opacity(a)
                return True
            return False
        GLib.timeout_add(16, _fade)

    def _on_key(self, _btn, opt: str):
        self.state["xkb_opt"] = opt
        self._sync_cards()

    def _sync_cards(self):
        for code, card in self._lang_cards.items():
            ctx = card.get_style_context()
            act = code == self.state["lang"]
            ctx.remove_class("opt-card-active" if not act else "opt-card")
            ctx.add_class("opt-card-active" if act else "opt-card")
        for opt, btn in self._key_btns.items():
            ctx = btn.get_style_context()
            act = opt == self.state["xkb_opt"]
            ctx.remove_class("chip-btn-active" if not act else "chip-btn")
            ctx.add_class("chip-btn-active" if act else "chip-btn")
