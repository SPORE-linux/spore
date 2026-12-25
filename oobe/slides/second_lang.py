#!/usr/bin/env python3
import time
import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Pango", "1.0")
gi.require_version("PangoCairo", "1.0")
from gi.repository import Gtk, GLib, PangoCairo
from logger import log

SECOND_TXT = {
    "ru": (
        ("Используете ли вы ", "второй", " язык?"),
        "ШАГ 02  •  КЛАВИАТУРА",
        "Второй язык",
        "Выберите дополнительную раскладку клавиатуры для повседневной работы.",
        "Если захотите добавить второй язык позже — просто откройте Настройки.",
        "Да, использую",
        "Нет",
        "Продолжить  →",
    ),
    "en": (
        ("Do you use a ", "second", " language?"),
        "STEP 02  •  KEYBOARD",
        "Second Language",
        "Choose an additional keyboard layout for your daily workflow.",
        "If you want to add a second language later, just open Settings.",
        "Yes, I do",
        "No",
        "Continue  →",
    ),
    "de": (
        ("Nutzen Sie eine ", "zweite", " Sprache?"),
        "SCHRITT 02  •  TASTATUR",
        "Zweite Sprache",
        "Wählen Sie ein zusätzliches Tastaturlayout für Ihren Alltag.",
        "Falls Sie später eine zweite Sprache hinzufügen möchten, öffnen Sie die Einstellungen.",
        "Ja, nutze ich",
        "Nein",
        "Weiter  →",
    ),
}

EXTRA_LANGS = [
    ("en", "English", "US / QWERTY"),
    ("ru", "Русский", "ЙЦУКЕН"),
    ("de", "Deutsch", "QWERTZ"),
]

def _q_markup(parts: tuple, a: float) -> str:
    al = max(1, int(max(0.0, min(1.0, a)) * 65535))
    p1, p2, p3 = parts
    return (
        f'<span font="IBM Plex Sans Bold 34" letter_spacing="512" foreground="#f8fafc" alpha="{al}">{p1}</span>'
        f'<span font="IBM Plex Sans Bold 34" letter_spacing="512" foreground="#86DF63" alpha="{al}">{p2}</span>'
        f'<span font="IBM Plex Sans Bold 34" letter_spacing="512" foreground="#f8fafc" alpha="{al}">{p3}</span>'
    )

class QuestionCanvas(Gtk.DrawingArea):
    def __init__(self, lang: str, on_show_ask):
        super().__init__()
        self.set_hexpand(True)
        self.set_vexpand(True)
        self.on_show_ask = on_show_ask
        self.t0 = time.monotonic()
        self.t_hide = None
        self._asked = False
        self._timer_id = None
        self._parts = SECOND_TXT.get(lang, SECOND_TXT["en"])[0]
        self._q_lo = self.create_pango_layout("")
        self._q_lo.set_markup(_q_markup(self._parts, 0.01))
        self._qw, self._qh = self._q_lo.get_pixel_size()
        self._last_qa = -1
        self.connect("draw", self._on_draw)

    def reset(self, lang: str):
        if self._timer_id:
            GLib.source_remove(self._timer_id)
            self._timer_id = None
        self.t0 = time.monotonic()
        self.t_hide = None
        self._asked = False
        self._parts = SECOND_TXT.get(lang, SECOND_TXT["en"])[0]
        self._q_lo.set_markup(_q_markup(self._parts, 0.01))
        self._qw, self._qh = self._q_lo.get_pixel_size()
        self._last_qa = -1
        self._timer_id = GLib.timeout_add(16, self._tick)

    def hide_question(self):
        if self.t_hide is None:
            self.t_hide = time.monotonic()

    def _tick(self):
        now = time.monotonic()
        if not self._asked and (now - self.t0) >= 0.85:
            self._asked = True
            self.on_show_ask()
        self.queue_draw()
        keep = self.t_hide is None or (now - self.t_hide) < 0.65
        if not keep:
            self._timer_id = None
        return keep

    def _on_draw(self, _, cr):
        alloc = self.get_allocation()
        w, h, cx, now = float(alloc.width), float(alloc.height), float(alloc.width) / 2.0, time.monotonic()
        in_e = 1.0 - (1.0 - min(1.0, max(0.0, (now - self.t0 - 0.25) / 0.85))) ** 3
        fade_out = 1.0 if self.t_hide is None else max(0.0, 1.0 - (now - self.t_hide) / 0.45)
        qa = in_e * fade_out
        if qa > 0.005:
            qi = int(qa * 255)
            if qi != self._last_qa:
                self._last_qa = qi
                self._q_lo.set_markup(_q_markup(self._parts, qa))
            cr.move_to(cx - self._qw / 2.0, h * 0.50 - self._qh + (1.0 - in_e) * 14.0)
            PangoCairo.show_layout(cr, self._q_lo)
        return False

class SecondLanguageSlide(Gtk.Overlay):
    def __init__(self, state: dict, on_next_cb):
        super().__init__()
        self.state = state
        self.on_next_cb = on_next_cb
        self._cards = {}

        self.canvas = QuestionCanvas(self.state["lang"], self._show_ask)
        self.add(self.canvas)

        # 1. Центральный вопрос «Да, использую» / «Нет»
        self.ask_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=18)
        self.ask_box.set_halign(Gtk.Align.CENTER)
        self.ask_box.set_valign(Gtk.Align.CENTER)
        self.ask_box.set_margin_top(148)

        btn_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=16)
        btn_row.set_halign(Gtk.Align.CENTER)
        self.btn_yes = Gtk.Button()
        self.btn_yes.set_size_request(190, 46)
        self.btn_yes.get_style_context().add_class("btn-lime")
        self.btn_yes.connect("clicked", self._on_yes)

        self.btn_no = Gtk.Button()
        self.btn_no.set_size_request(150, 46)
        self.btn_no.get_style_context().add_class("btn-subtle")
        self.btn_no.connect("clicked", self._on_no)

        btn_row.pack_start(self.btn_yes, False, False, 0)
        btn_row.pack_start(self.btn_no, False, False, 0)
        self.ask_box.pack_start(btn_row, False, False, 0)

        self.lbl_note = Gtk.Label()
        self.lbl_note.get_style_context().add_class("step-desc")
        self.ask_box.pack_start(self.lbl_note, False, False, 4)
        self.inner_stack = Gtk.Stack()
        self.inner_stack.set_transition_type(Gtk.StackTransitionType.NONE)
        self.inner_stack.add_named(self.ask_box, 'ask')

        # 2. Двухколоночный экран выбора второго языка (ровно как на экране основного языка)
        self.picker_grid = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=64)
        self.picker_grid.set_size_request(980, 380)
        self.picker_grid.set_valign(Gtk.Align.START)
        self.picker_grid.set_margin_top(345)
        self.picker_grid.set_halign(Gtk.Align.CENTER)

        left_fixed = Gtk.Fixed()
        left_fixed.set_size_request(450, 420)
        left_fixed.set_valign(Gtk.Align.START)

        self.lbl_eye = Gtk.Label(xalign=0, yalign=0)
        self.lbl_eye.set_size_request(450, 24)
        self.lbl_eye.get_style_context().add_class("step-eyebrow")
        left_fixed.put(self.lbl_eye, 24, 24)

        self.lbl_title = Gtk.Label(xalign=0, yalign=0)
        self.lbl_title.set_size_request(450, 76)
        self.lbl_title.get_style_context().add_class("step-title")
        left_fixed.put(self.lbl_title, 24, 54)

        self.lbl_desc = Gtk.Label(xalign=0, yalign=0)
        self.lbl_desc.set_size_request(450, 96)
        self.lbl_desc.set_line_wrap(True)
        self.lbl_desc.set_max_width_chars(44)
        self.lbl_desc.get_style_context().add_class("step-desc")
        left_fixed.put(self.lbl_desc, 24, 130)
        self.picker_grid.pack_start(left_fixed, False, False, 0)

        right = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        right.set_size_request(460, 340)
        right.set_valign(Gtk.Align.START)
        right.set_margin_top(24)

        for code, name, sub in EXTRA_LANGS:
            eb = Gtk.EventBox()
            card = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
            card.set_size_request(460, 56)
            card.get_style_context().add_class("opt-card")
            ln = Gtk.Label(xalign=0, yalign=0.5)
            ln.set_markup(f"<span size='large' weight='bold'>{name}</span>")
            ls = Gtk.Label(label=sub, xalign=1, yalign=0.5)
            ls.get_style_context().add_class("step-desc")
            card.pack_start(ln, True, True, 0)
            card.pack_end(ls, False, False, 0)
            eb.add(card)
            eb.connect("button-press-event", self._on_pick_lang, code)
            right.pack_start(eb, False, False, 0)
            self._cards[code] = card

        nav = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL)
        nav.set_margin_top(22)
        self.btn_cont = Gtk.Button()
        self.btn_cont.set_size_request(184, 46)
        self.btn_cont.get_style_context().add_class("btn-lime")
        self.btn_cont.connect("clicked", self._on_continue)
        nav.pack_end(self.btn_cont, False, False, 0)
        right.pack_start(nav, False, False, 0)

        self.picker_grid.pack_start(right, False, False, 0)
        self.inner_stack.add_named(self.picker_grid, 'picker')
        self.add_overlay(self.inner_stack)
        self.refresh()

    def show_all(self):
        super().show_all()

    def refresh(self):
        lang = self.state["lang"]
        if self.state.get("second_lang") in (None, "none", lang):
            self.state["second_lang"] = "ru" if lang == "en" else "en"
        self.canvas.reset(lang)
        self.inner_stack.set_visible_child_name('ask')
        self.ask_box.set_opacity(0.0)
        self.ask_box.set_sensitive(False)
        self.picker_grid.set_opacity(0.0)
        self.picker_grid.set_sensitive(False)

        _p, eye, title, desc, note, yes_t, no_t, cont_t = SECOND_TXT.get(lang, SECOND_TXT["en"])
        self.lbl_eye.set_text(eye)
        self.lbl_title.set_text(title)
        self.lbl_desc.set_text(desc)
        self.btn_yes.set_label(yes_t)
        self.btn_no.set_label(no_t)
        self.lbl_note.set_text(note)
        self.btn_cont.set_label(cont_t)
        self._sync_cards()

    def _fade(self, w, target: float, steps: int = 18, on_done=None):
        start = w.get_opacity()
        st = {"i": 0}
        def _t():
            st["i"] += 1
            k = min(1.0, st["i"] / steps)
            w.set_opacity(start + (target - start) * (1.0 - (1.0 - k) ** 3))
            if k >= 1.0:
                if on_done:
                    on_done()
                return False
            return True
        GLib.timeout_add(16, _t)

    def _show_ask(self):
        log.info("SecondLanguageSlide: showing Yes/No")
        self.ask_box.show_all()
        self.ask_box.set_sensitive(True)
        self._fade(self.ask_box, 1.0, 20)

    def _on_yes(self, _b):
        log.info("SecondLanguageSlide: clicked YES -> opening 2-col picker")
        self.ask_box.set_sensitive(False)
        self.canvas.hide_question()
        def _open_grid():
            def _delayed():
                self.inner_stack.set_visible_child_name('picker')
                self.picker_grid.show_all()
                self._sync_cards()
                self.picker_grid.set_sensitive(True)
                self._fade(self.picker_grid, 1.0, 32)
                return False
            GLib.timeout_add(520, _delayed)
        self._fade(self.ask_box, 0.0, 18, on_done=_open_grid)

    def _on_continue(self, _b):
        log.info("SecondLanguageSlide: clicked CONTINUE -> calling on_next_cb()")
        self.on_next_cb()

    def _on_no(self, _b):
        log.info("SecondLanguageSlide: clicked NO -> next slide")
        self.state["second_lang"] = "none"
        self.ask_box.set_sensitive(False)
        self.canvas.hide_question()
        self._fade(self.ask_box, 0.0, 16, on_done=self.on_next_cb)

    def _on_pick_lang(self, _w, _e, code: str):
        log.info("SecondLanguageSlide: picked second_lang=%s", code)
        self.state["second_lang"] = code
        self._sync_cards()

    def _sync_cards(self):
        primary = self.state["lang"]
        cur = self.state.get("second_lang", "ru")
        for code, card in self._cards.items():
            eb = card.get_parent()
            if code == primary:
                eb.hide()
            else:
                eb.show_all()
            ctx = card.get_style_context()
            act = code == cur
            ctx.remove_class("opt-card-active" if not act else "opt-card")
            ctx.add_class("opt-card-active" if act else "opt-card")
