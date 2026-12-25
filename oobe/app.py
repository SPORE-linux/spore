#!/usr/bin/env python3
import math
import subprocess
import sys
import cairo
import time
from pathlib import Path
import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from gi.repository import Gtk, Gdk, GLib

OOBE_DIR = Path(__file__).resolve().parent
if str(OOBE_DIR) not in sys.path:
    sys.path.insert(0, str(OOBE_DIR))

from logger import log, profile_draw
import time as _ptime
from theme import (
    apply_theme, apply_profile_theme, apply_icon_win_theme,
    apply_scale_theme, set_accent_hex, apply_nav_island_theme,
    apply_summary_theme, apply_install_view_theme,
)
from backdrop import draw_midnight_canvas, draw_orb
from i18n import t
from slides.language import LanguageSlide
from slides.second_lang import SecondLanguageSlide
from slides.timezone import TimezoneSlide
from slides.install_disk import InstallDiskSlide
from slides.profile import ProfileSlide
from slides.finish import FinishSlide

ORBS = [
    (-28.0,   6.0, 56.0,  2.2,  3.6),
    ( 44.0, -76.0, 34.0, -0.2, -1.35),
    ( 66.0,  58.0, 22.0,  1.3,  0.25),
]

def _bez(t_val, x0, y0, cx, cy, x2, y2):
    u = 1.0 - t_val
    return u * u * x0 + 2 * u * t_val * cx + t_val * t_val * x2, u * u * y0 + 2 * u * t_val * cy + t_val * t_val * y2

class MiniLogoBadge(Gtk.DrawingArea):
    def __init__(self):
        super().__init__()
        self.set_size_request(44, 44)
        self.connect("draw", self._draw)

    def _draw(self, _w, cr):
        s = 0.17
        for dx, dy, r, *_ in ORBS:
            draw_orb(cr, 19.0 + dx * s, 24.0 + dy * s, r * s, 1.0, 0.0, lime=False)
        return False

class NavIsland(Gtk.Frame):
    def __init__(self):
        super().__init__()
        self.set_shadow_type(Gtk.ShadowType.NONE)
        self.get_style_context().add_class("nav-island")
        self._labels: list[Gtk.Label] = []
        self._active_idx = 0
        self._cur_x = self._cur_w = self._start_x = self._start_w = self._target_x = self._target_w = 0.0
        self._anim_t = 1.0
        self._init_done = False

        ov = Gtk.Overlay()
        self.row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=2)
        ov.add(self.row)

        self.da = Gtk.DrawingArea()
        self.da.connect("draw", self._on_draw)
        ov.add_overlay(self.da)
        ov.set_overlay_pass_through(self.da, True)
        self.add(ov)
        GLib.timeout_add(16, self._tick)

    def set_items(self, names: list[str], active_idx: int):
        self._active_idx = active_idx
        if len(self._labels) != len(names):
            for ch in self.row.get_children():
                self.row.remove(ch)
            self._labels = []
            for name in names:
                lbl = Gtk.Label(label=name)
                lbl.get_style_context().add_class("island-tab")
                self.row.pack_start(lbl, False, False, 0)
                self._labels.append(lbl)
            self.row.show_all()
            self._init_done = False

        for i, (lbl, name) in enumerate(zip(self._labels, names)):
            lbl.set_text(name)
            ctx = lbl.get_style_context()
            act = (i == active_idx)
            ctx.remove_class("island-tab-active" if not act else "island-tab")
            ctx.add_class("island-tab-active" if act else "island-tab")

        GLib.idle_add(self._sync_target, True)

    def _sync_target(self, animate: bool = True):
        if not (0 <= self._active_idx < len(self._labels)):
            return False
        lbl = self._labels[self._active_idx]
        alloc = lbl.get_allocation()
        if alloc.width <= 1:
            return False
        coords = lbl.translate_coordinates(self.row, 0, 0)
        if not coords:
            return False
        tx, tw = float(coords[0]), float(alloc.width)
        if not self._init_done or not animate:
            self._cur_x = self._start_x = self._target_x = tx
            self._cur_w = self._start_w = self._target_w = tw
            self._anim_t = 1.0
            self._init_done = True
            self.da.queue_draw()
        elif abs(tx - self._target_x) > 0.5 or abs(tw - self._target_w) > 0.5:
            self._start_x = self._cur_x
            self._start_w = self._cur_w
            self._target_x = tx
            self._target_w = tw
            self._anim_t = 0.0
        return False

    def _tick(self):
        _t0 = time.perf_counter()
        if self._anim_t < 1.0:
            self._anim_t = min(1.0, self._anim_t + 16.0 / 250.0)
            e = 1.0 - (1.0 - self._anim_t) ** 3
            self._cur_x = self._start_x + (self._target_x - self._start_x) * e
            self._cur_w = self._start_w + (self._target_w - self._start_w) * e
            self.da.queue_draw()
        elif self._init_done:
            self._sync_target(animate=False)
        return True

    def _on_draw(self, da, cr: cairo.Context):
        if self._cur_w <= 2.0:
            return False
        h = float(da.get_allocation().height)
        x, y, w, r = self._cur_x, 0.0, self._cur_w, h / 2.0
        cr.new_sub_path()
        cr.arc(x + r, y + r, r, math.pi * 0.5, math.pi * 1.5)
        cr.arc(x + w - r, y + r, r, -math.pi * 0.5, math.pi * 0.5)
        cr.close_path()
        cr.set_source_rgba(1.0, 1.0, 1.0, 0.14)
        cr.fill_preserve()
        cr.set_source_rgba(1.0, 1.0, 1.0, 0.22)
        cr.set_line_width(1.0)
        cr.stroke()
        return False


def _strip_button_focus(root):
    if isinstance(root, Gtk.Button):
        root.set_can_focus(False)
    if isinstance(root, Gtk.Button):
        root.set_focus_on_click(False)
    if isinstance(root, Gtk.Container):
        root.foreach(_strip_button_focus)
        root.connect("add", lambda _c, w: _strip_button_focus(w))

def _strip_button_focus(root):
    if isinstance(root, Gtk.Button):
        root.set_can_focus(False)
    if isinstance(root, Gtk.Button):
        root.set_focus_on_click(False)
    if isinstance(root, Gtk.Container):
        root.foreach(_strip_button_focus)
        root.connect("add", lambda _c, w: _strip_button_focus(w))

def _strip_button_focus(root):
    if isinstance(root, Gtk.Button):
        root.set_can_focus(False)
    if isinstance(root, Gtk.Button):
        root.set_focus_on_click(False)
    if isinstance(root, Gtk.Container):
        root.foreach(_strip_button_focus)
        root.connect("add", lambda _c, w: _strip_button_focus(w))

class SporeSetupApp(Gtk.Window):
    TXT_TITLE = "SPORE OS"
    TXT_TAG = "A lightweight Void Linux distribution with a native desktop ecosystem."
    TXT_HEAD = "About the system"
    TXT_BODY = "Built on Void Linux and runit, SPORE OS idles at ~550 MB of RAM and features a native desktop written from scratch in Python, GTK3, and Cairo. Equipped with a real-time adaptive color engine that matches your wallpaper, dedicated apps, and weekly updates."

    def __init__(self):
        super().__init__(type=Gtk.WindowType.TOPLEVEL)
        self.state = {"lang": "en", "second_lang": "ru", "xkb_opt": "grp:alt_shift_toggle"}
        self.current_idx = 0
        self._prog_val = 0.0
        self._start_ts = time.monotonic()
        self._trig_ts = None
        self._phase = 0.0
        self._bg_lift = 0.0
        self._accent_rgb = [0.525, 0.875, 0.388]
        self._target_rgb = [0.525, 0.875, 0.388]

        self.set_title("SPORE OS")
        self.set_decorated(False)
        self.set_resizable(False)
        self.set_keep_above(True)
        self.get_style_context().add_class("spore-root")

        screen = Gdk.Screen.get_default()
        self.set_default_size(screen.get_width(), screen.get_height())
        self.move(0, 0)
        self.fullscreen()

        root_ov = Gtk.Overlay()
        self.bg_da = Gtk.DrawingArea()
        self.bg_da.connect("draw", lambda w, cr: draw_midnight_canvas(w, cr, self._bg_lift, self._phase, tuple(self._accent_rgb), self.state.get("wallpaper_path", "")))
        root_ov.add(self.bg_da)

        shell = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        shell.set_margin_top(26)
        shell.set_margin_bottom(30)
        shell.set_margin_start(44)
        shell.set_margin_end(44)

        self.top_bar = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        self.top_bar.set_opacity(0.0)
        self.top_bar.pack_start(MiniLogoBadge(), False, False, 0)

        self.nav_island = NavIsland()
        self.nav_island.set_halign(Gtk.Align.CENTER)
        self.nav_island.set_valign(Gtk.Align.CENTER)
        self.top_bar.pack_start(self.nav_island, True, True, 0)
        shell.pack_start(self.top_bar, False, False, 0)

        mid = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        self.btn_prev = Gtk.Button(label="‹")
        self.btn_prev.get_style_context().add_class("edge-btn")
        self.btn_prev.set_valign(Gtk.Align.CENTER)
        self.btn_prev.set_opacity(0.0)
        self.btn_prev.connect("clicked", lambda _b: self.go_to(self.current_idx - 1))
        self.btn_prev.set_no_show_all(True); self.btn_prev.hide(); mid.pack_start(self.btn_prev, False, False, 0)

        self.stack = Gtk.Stack()
        self.stack.set_transition_type(Gtk.StackTransitionType.NONE)
        self.stack.add_named(self._build_intro_page(screen), "intro")
        self.lang_slide = LanguageSlide(self.state, on_lang_changed_cb=self._on_lang_updated, on_next_cb=lambda: self.go_to(2))
        self.second_lang_slide = SecondLanguageSlide(self.state, on_next_cb=lambda: self.go_to(3))
        self.timezone_slide = TimezoneSlide(self.state, on_back_cb=lambda: self.go_to(2), on_next_cb=lambda: self.go_to(4))
        self.disk_slide = InstallDiskSlide(self.state, on_back_cb=lambda: self.go_to(3), on_next_cb=lambda: self.go_to(5))
        self.profile_slide = ProfileSlide(self.state, on_back_cb=lambda: self.go_to(4), on_next_cb=lambda: self.go_to(6))
        self.finish_slide = FinishSlide(
            self.state,
            on_back_cb=lambda: self.go_to(5),
            on_chrome_vis_cb=self._set_chrome_visible,
            on_done_cb=self._on_app_destroy,
        )
        for widget, name in (
            (self.lang_slide, "language"), (self.second_lang_slide, "second_lang"),
            (self.timezone_slide, "timezone"), (self.disk_slide, "disk"),
            (self.profile_slide, "profile"), (self.finish_slide, "finish"),
        ):
            self.stack.add_named(widget, name)
        mid.pack_start(self.stack, True, True, 0)

        self.btn_next = Gtk.Button(label="›")
        self.btn_next.get_style_context().add_class("edge-btn")
        self.btn_next.set_valign(Gtk.Align.CENTER)
        self.btn_next.set_opacity(0.0)
        self.btn_next.connect("clicked", lambda _b: self.go_to(self.current_idx + 1))
        self.btn_next.set_no_show_all(True); self.btn_next.hide(); mid.pack_end(self.btn_next, False, False, 0)
        shell.pack_start(mid, True, True, 0)

        self.pbar = Gtk.DrawingArea()
        self.pbar.set_size_request(-1, 5)
        self.pbar.set_opacity(0.0)
        self.pbar.connect("draw", self._draw_progress)
        self.pbar.set_no_show_all(True); self.pbar.hide()

        root_ov.add_overlay(shell)


        def _no_btn_focus(w):
            if isinstance(w, Gtk.Button):
                w.set_can_focus(False)
                w.set_focus_on_click(False)
            if isinstance(w, Gtk.Container):
                w.foreach(_no_btn_focus)
        _no_btn_focus(self)

        self.add(root_ov)
        self.connect("key-press-event", self._on_key)
        self.connect("destroy", self._on_app_destroy)
        self._refresh_chrome()
        GLib.timeout_add(16, self._tick)
    def _build_intro_page(self, screen) -> Gtk.Widget:
        ov = Gtk.Overlay()
        self.spores_da = Gtk.DrawingArea(); self.spores_da.connect("draw", self._draw_hero_spores); ov.add(self.spores_da)
        hw = min(560, max(360, int(screen.get_width() * 0.56)))
        self.hero_text = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10); self.hero_text.set_size_request(hw, -1)
        self.hero_text.set_halign(Gtk.Align.START); self.hero_text.set_valign(Gtk.Align.START)
        self.hero_text.set_margin_start(int(screen.get_width() * 0.05)); self.hero_text.set_margin_top(int(screen.get_height() * 0.22))
        self.lbl_t1 = Gtk.Label(label="", xalign=0); self.lbl_t1.get_style_context().add_class("hero-title")
        self.lbl_t2 = Gtk.Label(label="", xalign=0); self.lbl_t2.set_line_wrap(True); self.lbl_t2.set_max_width_chars(42); self.lbl_t2.get_style_context().add_class("hero-tagline")
        self.lbl_t3 = Gtk.Label(label="", xalign=0); self.lbl_t3.set_margin_top(16); self.lbl_t3.get_style_context().add_class("hero-section")
        self.lbl_t4 = Gtk.Label(label="", xalign=0); self.lbl_t4.set_line_wrap(True); self.lbl_t4.set_max_width_chars(48); self.lbl_t4.get_style_context().add_class("hero-body")
        self.btn_start = Gtk.Button(label="Set up workspace  →"); self.btn_start.get_style_context().add_class("btn-lime")
        self.btn_start.set_halign(Gtk.Align.START); self.btn_start.set_margin_top(22); self.btn_start.set_opacity(0.0); self.btn_start.set_sensitive(False)
        self.btn_start.connect("clicked", lambda _b: self.go_to(1))
        for w in (self.lbl_t1, self.lbl_t2, self.lbl_t3, self.lbl_t4, self.btn_start): self.hero_text.pack_start(w, False, False, 0)
        ov.add_overlay(self.hero_text)
        self.hint_lbl = Gtk.Label(label="Press Space"); self.hint_lbl.get_style_context().add_class("space-hint")
        self.hint_lbl.set_halign(Gtk.Align.CENTER); self.hint_lbl.set_valign(Gtk.Align.END); self.hint_lbl.set_margin_bottom(36); self.hint_lbl.set_opacity(0.0)
        ov.add_overlay(self.hint_lbl)
        return ov
    def _set_chrome_visible(self, visible: bool):
        self.btn_prev.set_sensitive(visible and self.current_idx > 1)
        if not visible:
            self.top_bar.set_no_show_all(True); self.top_bar.hide()
            self.pbar.set_no_show_all(True); self.pbar.hide()
            self.btn_prev.hide()
        else:
            self.top_bar.show()
            self.pbar.show()
            self.btn_prev.hide()
        self.btn_prev.hide(); self.btn_next.hide()
        self._animate_opacity([self.top_bar, self.pbar], 1.0 if visible else 0.0, 220)
    def _on_lang_updated(self):
        self.nav_island._init_done = False
        self._refresh_chrome()
        self.second_lang_slide.refresh()
        GLib.timeout_add(40, lambda: self.nav_island._sync_target(False))
    def _animate_opacity(self, widgets, target: float, duration_ms: int, delay_ms: int = 0, on_done=None):
        def _begin():
            steps = max(1, duration_ms // 16); starts = [w.get_opacity() for w in widgets]; st = {"i": 0}
            def _step():
                st["i"] += 1; k = min(1.0, st["i"] / steps); e = 1.0 - (1.0 - k) ** 3
                for w, s in zip(widgets, starts): w.set_opacity(s + (target - s) * e)
                if k >= 1.0:
                    if on_done: on_done()
                    return False
                return True
            GLib.timeout_add(16, _step); return False
        GLib.timeout_add(delay_ms, _begin) if delay_ms > 0 else _begin()
    def go_to(self, idx: int):
        pages = ["intro", "language", "second_lang", "timezone", "disk", "profile", "finish"]
        if not (1 <= idx < len(pages)) or idx == self.current_idx: return
        prev_idx = self.current_idx; self.current_idx = idx; self._refresh_chrome()
        if prev_idx == 0 and idx == 1:
            self.btn_start.set_sensitive(False)
            def _show_lang():
                self.stack.set_opacity(0.0); self.top_bar.set_opacity(0.0); self.pbar.set_opacity(0.0); self.btn_prev.set_opacity(0.0); self.btn_next.set_opacity(0.0)
                self.stack.set_visible_child_name("language")
                self._animate_opacity([self.stack], 1.0, 850, delay_ms=240); self._animate_opacity([self.top_bar, self.pbar], 1.0, 780, delay_ms=650)
            self._animate_opacity([self.hero_text], 0.0, 320, on_done=_show_lang)
        else:
            slide_map = {"second_lang": self.second_lang_slide, "timezone": self.timezone_slide, "disk": self.disk_slide, "profile": self.profile_slide, "finish": self.finish_slide}
            if pages[idx] in slide_map: slide_map[pages[idx]].refresh()
            self.btn_prev.hide()
            def _swap():
                name = pages[idx]; child = self.stack.get_child_by_name(name)
                if child: child.show_all()
                self.stack.set_visible_child_name(name); log.info("Switched stack page -> %s", name)
                self._animate_opacity([self.stack], 1.0, 320)
            self._animate_opacity([self.stack], 0.0, 220, on_done=_swap)
    def _refresh_chrome(self):
        self.nav_island.set_items(t(self.state["lang"], "nav"), self.current_idx)
        self.btn_prev.set_sensitive(self.current_idx > 1); self.btn_next.set_sensitive(False)
        self.pbar.queue_draw(); self.bg_da.queue_draw()
    def _on_app_destroy(self, *_args):
        try: Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD).store()
        except Exception: pass
        if self.state.get("target_disk", "oobe") == "oobe":
            try: subprocess.run(["setxkbmap", "-layout", "us,ru", "-option", "grp:alt_shift_toggle"], check=False, timeout=2)
            except Exception: pass
        Gtk.main_quit()

    def _start_director_mode(self):
        if getattr(self, "_director_running", False):
            return
        self._director_running = True
        self.state["director_mode"] = True
        log.info("DIRECTOR MODE activated (strict 4.0s per screen)")

        def _click_lime_in(container):
            found = []
            def _walk(w):
                if isinstance(w, Gtk.Button) and w.get_visible() and w.get_sensitive():
                    if w.get_style_context().has_class("btn-lime"):
                        found.append(w)
                if isinstance(w, Gtk.Container):
                    w.foreach(_walk)
            _walk(container)
            if found:
                found[-1].clicked()
                return True
            return False

        def _type_text(entry, text, idx=0, on_done=None):
            if idx <= len(text):
                entry.set_text(text[:idx])
                entry.set_position(-1)
                GLib.timeout_add(100, lambda: (_type_text(entry, text, idx + 1, on_done), False)[1])
            elif on_done:
                GLib.timeout_add(300, lambda: (on_done(), False)[1])

        def _step_intro():
            self._trig_ts = time.monotonic()
            # Ждём допечатывания заголовка (~6 сек) + 2 сек паузы -> переходим на Шаг 1
            GLib.timeout_add(8000, lambda: (self.btn_start.clicked(), GLib.timeout_add(1200, lambda: (_step_lang(), False)[1]), False)[2])
            return False

        def _step_lang():
            if hasattr(self.lang_slide, "_select_lang"):
                self.lang_slide._select_lang("en")
            # 4 секунды на экране выбора основного языка
            GLib.timeout_add(4000, lambda: (self.go_to(2), GLib.timeout_add(900, lambda: (_step_second_lang(), False)[1]), False)[2])
            return False

        def _step_second_lang():
            sl = self.second_lang_slide
            # 3 секунды держим вопрос Yes/No на экране, затем жмём Yes и выбираем Русский
            def _pick_ru():
                if hasattr(sl, "_on_yes"):
                    sl._on_yes(None)
                elif hasattr(sl, "btn_yes"):
                    sl.btn_yes.clicked()
                self.state["second_lang"] = "ru"
                self.state["second_lang_name"] = "Русский"
                self.state["layouts"] = ["us", "ru"]
                if hasattr(sl, "_select_lang"):
                    sl._select_lang("ru")
                GLib.timeout_add(4000, lambda: (self.go_to(3), GLib.timeout_add(900, lambda: (_step_time(), False)[1]), False)[2])
                return False
            GLib.timeout_add(3000, _pick_ru)
            return False

        def _step_time():
            def _after_type():
                # 4 секунды после ввода времени
                GLib.timeout_add(4000, lambda: (self.go_to(4), GLib.timeout_add(900, lambda: (_step_disk(), False)[1]), False)[2])
            _type_text(self.timezone_slide.ent_hh, "21", on_done=lambda:
                _type_text(self.timezone_slide.ent_mm, "30", on_done=_after_type)
            )
            return False

        def _step_disk():
            # 4 секунды на экране выбора диска
            GLib.timeout_add(4000, lambda: (self.go_to(5), GLib.timeout_add(900, lambda: (_step_profile(), False)[1]), False)[2])
            return False

        def _step_profile():
            p = self.profile_slide
            p._login_edited = True
            def _after_profile():
                # 4 секунды любуемся заполненным профилем Fern / fern773
                GLib.timeout_add(4000, lambda: (p.btn_next.clicked(), GLib.timeout_add(900, lambda: (_step_summary(), False)[1]), False)[2])
            _type_text(p.ent_name, "Fern", on_done=lambda:
                _type_text(p.ent_login, "fern773", on_done=lambda:
                    _type_text(p.ent_pass1, "spore2026", on_done=lambda:
                        _type_text(p.ent_pass2, "spore2026", on_done=_after_profile)
                    )
                )
            )
            return False

        def _step_summary():
            def _open_confirm():
                fs = self.finish_slide
                if hasattr(fs, "view_stack"):
                    fs.view_stack.set_visible_child_name("confirm")
                GLib.timeout_add(3500, _do_confirm)
                return False
            def _do_confirm():
                fs = self.finish_slide
                if hasattr(fs, "btn_confirm"):
                    fs.btn_confirm.clicked()
                else:
                    confirm_pg = fs.view_stack.get_child_by_name("confirm") if hasattr(fs, "view_stack") else fs
                    btns = []
                    def _find_b(w):
                        if isinstance(w, Gtk.Button): btns.append(w)
                        if isinstance(w, Gtk.Container): w.foreach(_find_b)
                    _find_b(confirm_pg)
                    if btns:
                        btns[-1].clicked()
                return False
            GLib.timeout_add(4000, _open_confirm)
            return False

        GLib.timeout_add(7000, _step_intro)

    def _on_key(self, _w, e):
        if (e.state & Gdk.ModifierType.CONTROL_MASK) or isinstance(self.get_focus(), Gtk.Entry): return False
        if e.keyval == Gdk.KEY_Escape: self._on_app_destroy(); return True
        if e.keyval in (Gdk.KEY_space, Gdk.KEY_Return) and self.current_idx == 0:
            if (time.monotonic() - self._start_ts) < 3.0: return True
            if self._trig_ts is None: self._trig_ts = time.monotonic()
            elif (time.monotonic() - self._trig_ts) >= 5.3: self.go_to(1)
            return True
        return False
    def _tick(self):
        _t0 = time.perf_counter()
        now = time.monotonic(); dr = now - self._start_ts; self._phase += 0.015
        if self._trig_ts is None:
            if dr >= 1.6:
                pulse = 0.62 + 0.33 * (0.5 + 0.5 * math.sin((dr - 1.6) * 2.6))
                self.hint_lbl.set_opacity(min(1.0, (dr - 1.6) / 0.75) * pulse)
        else:
            dt = now - self._trig_ts; self.hint_lbl.set_opacity(max(0.0, 1.0 - dt * 3.5))
            if dt >= 1.15:
                n_ch = min(len(self.TXT_TITLE), int((dt - 1.15) * 18))
                sub = self.TXT_TITLE[:n_ch]
                if n_ch < len(self.TXT_TITLE):
                    self.lbl_t1.set_markup(f"<span foreground='#ffffff'>{sub}</span>")
                else:
                    # Вспышка зелёным (#8CE668) после допечатывания -> плавный возврат в белый (#ffffff)
                    g_t = min(1.0, max(0.0, (dt - 1.60) / 0.85))
                    pulse = math.sin(g_t * math.pi)
                    r = int(255 - (255 - 140) * pulse)
                    g = int(255 - (255 - 230) * pulse)
                    b = int(255 - (255 - 104) * pulse)
                    self.lbl_t1.set_markup(f"<span foreground='#{r:02x}{g:02x}{b:02x}'>{sub}</span>")
            if dt >= 2.15:
                t2 = dt - 2.15; self._bg_lift = min(1.0, t2 / 0.85)
                self.lbl_t2.set_text(self.TXT_TAG[:min(len(self.TXT_TAG), int(t2 * 70))])
                if t2 > 0.45: self.lbl_t3.set_text(self.TXT_HEAD[:min(len(self.TXT_HEAD), int((t2 - 0.45) * 32))])
                if t2 > 0.65: self.lbl_t4.set_text(self.TXT_BODY[:min(len(self.TXT_BODY), int((t2 - 0.65) * 120))])
                if t2 > 3.55: self.btn_start.set_sensitive(True); self.btn_start.set_opacity(min(1.0, (t2 - 3.55) / 0.65))
        for ch_i in range(3): self._accent_rgb[ch_i] += (self._target_rgb[ch_i] - self._accent_rgb[ch_i]) * 0.08
        if self.current_idx == 0 and ((self._trig_ts is None and dr >= 0.4) or (self._trig_ts is not None and (now - self._trig_ts) <= 0.85)):
            w_s = self.get_allocated_width()
            h_s = self.get_allocated_height()
            if self._trig_ts is None:
                self.spores_da.queue_draw_area(w_s // 2 - 260, h_s // 2 - 260, 520, 520)
            else:
                self.spores_da.queue_draw()
        target_p = 0.0 if self.current_idx == 0 else (1.50 if self.current_idx == 2 else float(self.current_idx))
        if abs(self._prog_val - target_p) > 0.002: self._prog_val += (target_p - self._prog_val) * 0.14; self.pbar.queue_draw()
        if self.current_idx == 0 and self._trig_ts is not None and 2.15 <= (now - self._trig_ts) <= 3.05:
            self.bg_da.queue_draw()
        _dt = (time.perf_counter() - _t0) * 1000.0
        if (time.monotonic() - self._start_ts) < 6.0 and _dt > 4.0:
            log.info("INTRO TICK dt=%.2f ms | idx=%s trig=%s", _dt, self.current_idx, self._trig_ts is not None)
        if self.current_idx > 0:
            GLib.timeout_add(60, self._tick)
            return False
        return True
    def _get_orb_surfaces(self):
        if not hasattr(self, "_orb_surfs"):
            self._orb_surfs = []
            for _dx, _dy, r, *_ in ORBS:
                sz = int(r * 4.4)
                s = cairo.ImageSurface(cairo.FORMAT_ARGB32, sz, sz)
                c = cairo.Context(s)
                draw_orb(c, sz / 2.0, sz / 2.0, r, 1.0)
                self._orb_surfs.append((s, sz / 2.0))
        return self._orb_surfs
    def _draw_hero_spores(self, da, cr):
        alloc = da.get_allocation(); w, h = float(alloc.width), float(alloc.height); cx, cy = w / 2.0, h / 2.0 - 28.0
        dist = math.hypot(w, h) * 0.9; now = time.monotonic(); dr = now - self._start_ts
        dt = (now - self._trig_ts) if self._trig_ts is not None else -1.0
        surfs = self._get_orb_surfaces()
        if dt < 0.0 and dr >= 0.4:
            fade = min(1.0, (dr - 0.4) / 0.75); ease = 1.0 - (1.0 - fade) ** 3; br = 1.0 + 0.014 * math.sin((dr - 0.4) * 2.2)
            for (dx, dy, _r, *_), (s, half) in zip(ORBS, surfs):
                cr.set_source_surface(s, cx + dx * br - half, cy + dy * br - half)
                cr.paint_with_alpha(ease)
        elif 0.0 <= dt <= 0.80:
            t_val = (dt / 0.80) ** 2.4
            for (dx, dy, _r, ca, ea), (s, half) in zip(ORBS, surfs):
                x0, y0 = cx + dx, cy + dy
                bx, by = _bez(t_val, x0, y0, x0 + math.cos(ca) * dist * 0.48, y0 + math.sin(ca) * dist * 0.48, x0 + math.cos(ea) * dist, y0 + math.sin(ea) * dist)
                cr.set_source_surface(s, bx - half, by - half)
                cr.paint()
        return False
    def _draw_progress(self, da, cr):
        alloc = da.get_allocation(); w, h = float(alloc.width), float(alloc.height); count, gap = 6, 14.0
        seg_w = (w - gap * (count - 1)) / count; r = h / 2.0
        def _pill(x0, width):
            cr.new_sub_path(); cr.arc(x0 + r, r, r, 1.57, 4.71); cr.arc(x0 + max(h, width) - r, r, r, -1.57, 1.57); cr.close_path()
        for i in range(count):
            x = i * (seg_w + gap); _pill(x, seg_w); cr.set_source_rgba(1.0, 1.0, 1.0, 0.14); cr.fill()
            fill_ratio = max(0.0, min(1.0, self._prog_val - i))
            if fill_ratio > 0.005: _pill(x, seg_w * fill_ratio); cr.set_source_rgb(*self._accent_rgb); cr.fill()
        return False
s = Gtk.Settings.get_default()
s.set_property('gtk-icon-theme-name', 'Adwaita')
s.set_property('gtk-theme-name', 'Adwaita')
apply_theme()
apply_profile_theme()
apply_icon_win_theme()
apply_scale_theme()
apply_nav_island_theme()
apply_summary_theme()
apply_install_view_theme()
win = SporeSetupApp()
win.show_all()
if "--test-install" in sys.argv:
    win._bg_lift = 0.08
    win.state.update({"lang": "ru", "display_name": "Ruslan", "username": "rusl0n", "target_disk": "oobe"})
    win.current_idx = 5
    win.stack.set_visible_child_name("finish")
    win.finish_slide.refresh()
    win.finish_slide._open_confirm_screen(None)
Gtk.main()
