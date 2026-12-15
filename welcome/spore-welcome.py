from welcome_finale import build_clean_finale_page
from welcome_apply import apply_all_welcome, SPORE_ROOT
from welcome_bg import build_blurred_pixbuf
import os, sys, json, subprocess, cairo
from pathlib import Path
import gi
gi.require_version("Gtk", "3.0"); gi.require_version("GdkPixbuf", "2.0")
from gi.repository import Gtk, Gdk, GLib, GdkPixbuf
from welcome_css import build_css
from welcome_intro import SporeIntroCanvas
from welcome_second import SporeSecondCanvas, SECOND_TXT
from welcome_keys import build_clean_keys_page
from welcome_theme import build_clean_theme_page
from welcome_custom_hint import build_clean_custom_hint_page
from welcome_timezone import build_clean_tz_page
from welcome_wifi import build_clean_wifi_page
from welcome_profile import build_clean_profile_page

LOCALES = {
    "en": {"name": "English", "pick": "Select language", "go": "Continue"},
    "ru": {"name": "Русский", "pick": "Выберите язык", "go": "Продолжить"},
    "de": {"name": "Deutsch", "pick": "Sprache wählen", "go": "Weiter"},
}
DONE_FLAG = Path.home() / ".config" / "spore-welcome.done"
class SporeWelcomeApp(Gtk.Window):
    def __init__(self):
        super().__init__(title="SPORE OS Welcome")
        self.fullscreen(); self.set_decorated(False); self.set_skip_taskbar_hint(True); self.set_skip_pager_hint(True)
        self.state = {"lang": "en", "has_second": False, "theme": "dark"}
        self.prov = Gtk.CssProvider(); self.prov.load_from_data(build_css("#9ad936"))
        Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), self.prov, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
        self.root_stack = Gtk.Stack(transition_type=Gtk.StackTransitionType.CROSSFADE, transition_duration=780)
        bg_ov = Gtk.Overlay(); bg_da = Gtk.DrawingArea(); bg_da.set_hexpand(True); bg_da.set_vexpand(True)
        bg_da.connect("draw", self._draw_bg); bg_ov.add(bg_da); bg_ov.add_overlay(self.root_stack); self.add(bg_ov)
        self._build_intro()
        self.connect("key-press-event", self._on_key); self.connect("destroy", Gtk.main_quit)

    def _draw_bg(self, da, cr):
        alloc = da.get_allocation()
        w, h = int(alloc.width), int(alloc.height)
        if w < 10 or h < 10: return
        if getattr(self, "_bg_cache", None) is None or self._bg_cache[0] != (w, h):
            pb = build_blurred_pixbuf(w, h)
            surf = Gdk.cairo_surface_create_from_pixbuf(pb, 1, None) if pb else None
            self._bg_cache = ((w, h), surf)
        surf = self._bg_cache[1]
        if surf:
            cr.set_source_surface(surf, 0, 0); cr.paint()
        else:
            g = cairo.RadialGradient(w*0.5, h*0.35, 40, w*0.5, h*0.5, max(w, h)*0.85)
            g.add_color_stop_rgb(0.0, 0.14, 0.16, 0.21); g.add_color_stop_rgb(0.55, 0.08, 0.09, 0.12); g.add_color_stop_rgb(1.0, 0.04, 0.05, 0.07)
            cr.set_source(g); cr.rectangle(0, 0, w, h); cr.fill()

    def _build_intro(self):
        ov = Gtk.Overlay(); self.lang_stack = Gtk.Stack(transition_type=Gtk.StackTransitionType.CROSSFADE, transition_duration=350)
        self.lang_stack.set_valign(Gtk.Align.START); self.lang_stack.set_halign(Gtk.Align.CENTER)
        self.lang_stack.set_margin_top(int(Gdk.Screen.get_default().get_height() * 0.44)); self.lang_stack.add_named(Gtk.Box(), "empty")
        self.hello_canvas = SporeIntroCanvas(lambda: self.lang_stack.set_visible_child_name("picker"), lambda: self.lang_stack.set_visible_child_name("empty"), self._confirm_lang)
        ov.add(self.hello_canvas); pbox = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12, halign=Gtk.Align.CENTER)
        dd_ev = Gtk.EventBox(); dd_ev.set_visible_window(True); dd_ev.get_style_context().add_class("dd-box")
        dd_w = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0); dd_ev.add(dd_w)
        self.dd_lbl = Gtk.Label(label="Select language   ▾"); db = Gtk.Button(can_focus=False); db.add(self.dd_lbl); db.get_style_context().add_class("dd-head")
        dr = Gtk.Revealer(transition_type=Gtk.RevealerTransitionType.SLIDE_DOWN, transition_duration=220)
        pb = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0); sep = Gtk.Box(); sep.get_style_context().add_class("dd-sep"); pb.pack_start(sep, False, False, 2)
        g_st = Gtk.Stack(transition_type=Gtk.StackTransitionType.CROSSFADE, transition_duration=260); g_st.set_size_request(288, 44); g_st.add_named(Gtk.Box(), "none")
        self.go_btn = Gtk.Button(label="Continue", can_focus=False); self.go_btn.get_style_context().add_class("cont-btn")
        self.go_btn.connect("clicked", lambda *_: (self.lang_stack.set_visible_child_name("empty"), self.hello_canvas.trigger_exit(self._confirm_lang))); g_st.add_named(self.go_btn, "show")
        for c, inf in LOCALES.items():
            ib = Gtk.Button(label=inf["name"], can_focus=False); ib.get_style_context().add_class("lang-item"); ib.get_child().set_xalign(0)
            ib.connect("clicked", lambda _, cd=c, nm=inf["name"], gt=inf["go"]: (self.state.update({"lang": cd}), self.dd_lbl.set_text(f"{nm}   ▾"), self.go_btn.set_label(gt), self.hello_canvas.set_lang(cd), dr.set_reveal_child(False), g_st.set_visible_child_name("show"))); pb.pack_start(ib, False, False, 0)
        dr.add(pb); db.connect("clicked", lambda *_: (op := not dr.get_reveal_child(), dr.set_reveal_child(op), g_st.set_visible_child_name("none") if op else None))
        dd_w.pack_start(db, False, False, 0); dd_w.pack_start(dr, False, False, 0); pbox.pack_start(dd_ev, False, False, 0); pbox.pack_start(g_st, False, False, 0)
        self.lang_stack.add_named(pbox, "picker"); ov.add_overlay(self.lang_stack); self.root_stack.add_named(ov, "hello")
        if "--wifi" in sys.argv: GLib.idle_add(self._open_wifi)
        elif "--profile" in sys.argv: GLib.idle_add(self._open_profile)
        elif "--finale" in sys.argv: GLib.idle_add(self._open_finale)
    def _on_key(self, _, e):
        k = e.keyval
        if k == Gdk.KEY_Escape and os.environ.get("USER") != "spore-setup": Gtk.main_quit()
        elif k in (Gdk.KEY_space, Gdk.KEY_Return): self.hello_canvas.on_space_down()
        elif k in (Gdk.KEY_plus, Gdk.KEY_equal, Gdk.KEY_KP_Add): self.hello_canvas.change_speed(1)
        elif k in (Gdk.KEY_minus, Gdk.KEY_underscore, Gdk.KEY_KP_Subtract): self.hello_canvas.change_speed(-1)
        elif k == Gdk.KEY_Left: self.hello_canvas.jump_scene(-1)
        elif k == Gdk.KEY_Right: self.hello_canvas.jump_scene(1)

    def _show_step(self, name: str, widget: Gtk.Widget):
        old = self.root_stack.get_child_by_name(name)
        if old: self.root_stack.remove(old)
        self.root_stack.add_named(widget, name); self.root_stack.set_visible_child_name(name)

    def _confirm_lang(self):
        lang = self.state["lang"]; ov2 = Gtk.Overlay(); st2 = Gtk.Stack(transition_type=Gtk.StackTransitionType.CROSSFADE, transition_duration=520)
        st2.set_valign(Gtk.Align.START); st2.set_halign(Gtk.Align.CENTER); st2.set_margin_top(int(Gdk.Screen.get_default().get_height() * 0.44)); st2.add_named(Gtk.Box(), "empty")
        cv2 = SporeSecondCanvas(lang, lambda: st2.set_visible_child_name("ask"), lambda: st2.set_visible_child_name("pick")); ov2.add(cv2)
        _, _, _, hint_t, yes_t, no_t, sel_t, cont_t = SECOND_TXT.get(lang, SECOND_TXT["en"])
        ask_b = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=18, halign=Gtk.Align.CENTER)
        brow = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=18, halign=Gtk.Align.CENTER)
        by = Gtk.Button(label=yes_t, can_focus=False); by.get_style_context().add_class("choice-card"); by.set_size_request(226, 52)
        bn = Gtk.Button(label=no_t, can_focus=False); bn.get_style_context().add_class("choice-card"); bn.set_size_request(226, 52)
        brow.pack_start(by, False, False, 0); brow.pack_start(bn, False, False, 0); ask_b.pack_start(brow, False, False, 0)
        no_rev = Gtk.Revealer(transition_type=Gtk.RevealerTransitionType.CROSSFADE, transition_duration=300)
        nb = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=16, halign=Gtk.Align.CENTER)
        hl = Gtk.Label(label=hint_t); hl.get_style_context().add_class("sub"); hl.set_line_wrap(True); hl.set_max_width_chars(46); hl.set_justify(Gtk.Justification.CENTER)
        bnc = Gtk.Button(label=cont_t, can_focus=False); bnc.get_style_context().add_class("cont-btn")
        bnc.connect("clicked", lambda *_: (st2.set_visible_child_name("empty"), cv2.trigger_exit(self._open_theme))); nb.pack_start(hl, False, False, 0); nb.pack_start(bnc, False, False, 0)
        no_rev.add(nb); ask_b.pack_start(no_rev, False, False, 0); st2.add_named(ask_b, "ask")
        pk_b = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12, halign=Gtk.Align.CENTER)
        dd_ev = Gtk.EventBox(); dd_ev.set_visible_window(True); dd_ev.get_style_context().add_class("dd-box")
        dd_w = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0); dd_ev.add(dd_w)
        dl = Gtk.Label(label=f"{sel_t}   ▾"); db = Gtk.Button(can_focus=False); db.add(dl); db.get_style_context().add_class("dd-head")
        dr = Gtk.Revealer(transition_type=Gtk.RevealerTransitionType.SLIDE_DOWN, transition_duration=220)
        pb = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0); sep = Gtk.Box(); sep.get_style_context().add_class("dd-sep"); pb.pack_start(sep, False, False, 2)
        g2 = Gtk.Stack(transition_type=Gtk.StackTransitionType.CROSSFADE, transition_duration=280); g2.set_size_request(288, 44); g2.add_named(Gtk.Box(), "none")
        byc = Gtk.Button(label=cont_t, can_focus=False); byc.get_style_context().add_class("cont-btn"); byc.connect("clicked", lambda *_: (st2.set_visible_child_name("empty"), cv2.trigger_exit(self._open_keys))); g2.add_named(byc, "show")
        for c, inf in LOCALES.items():
            if c == lang: continue
            ib = Gtk.Button(label=inf["name"], can_focus=False); ib.get_style_context().add_class("lang-item"); ib.get_child().set_xalign(0)
            ib.connect("clicked", lambda _, cd=c, nm=inf["name"]: (self.state.update({"second_lang": cd, "has_second": True}), dl.set_text(f"{nm}   ▾"), dr.set_reveal_child(False), g2.set_visible_child_name("show"))); pb.pack_start(ib, False, False, 0)
        dr.add(pb); db.connect("clicked", lambda *_: (dr.set_reveal_child(not dr.get_reveal_child()), g2.set_visible_child_name("none") if dr.get_reveal_child() else None))
        dd_w.pack_start(db, False, False, 0); dd_w.pack_start(dr, False, False, 0); pk_b.pack_start(dd_ev, False, False, 0); pk_b.pack_start(g2, False, False, 0); st2.add_named(pk_b, "pick")
        by.connect("clicked", lambda *_: (by.get_style_context().add_class("active"), st2.set_visible_child_name("empty"), cv2.trigger_yes()))
        bn.connect("clicked", lambda *_: (self.state.update({"has_second": False}), bn.get_style_context().add_class("active"), no_rev.set_reveal_child(True)))
        ov2.add_overlay(st2); ov2.show_all(); self._show_step("second", ov2)

    def _open_keys(self): p = build_clean_keys_page(self.state, self._open_theme); p.show_all(); self._show_step("keys", p)
    def _open_theme(self): p = build_clean_theme_page(self.state, self._open_custom); p.show_all(); self._show_step("theme", p)
    def _open_custom(self): p = build_clean_custom_hint_page(self.state, self._open_tz); p.show_all(); self._show_step("custom", p)
    def _open_tz(self): p = build_clean_tz_page(self.state, self._open_wifi); p.show_all(); self._show_step("tz", p)
    def _open_wifi(self): p = build_clean_wifi_page(self.state, self._open_profile); p.show_all(); self._show_step("wifi", p)
    def _open_profile(self): p = build_clean_profile_page(self.state, self._open_finale); self._show_step("profile", p)
    def _open_finale(self): p = build_clean_finale_page(self.state, self._finish); self._show_step("finale", p)
    def _finish(self):
        safe_state = {k: v for k, v in self.state.items() if k != "password"}
        DONE_FLAG.parent.mkdir(parents=True, exist_ok=True)
        DONE_FLAG.write_text(json.dumps(safe_state, ensure_ascii=False, indent=2))
        if safe_state.get("open_updater"):
            upd_py = SPORE_ROOT / "update" / "spore-update-gui.py"
            if upd_py.is_file():
                subprocess.Popen(["python3", str(upd_py)], start_new_session=True, close_fds=True)
        Gtk.main_quit()

if __name__ == "__main__":
    if "--force" not in sys.argv and DONE_FLAG.is_file(): sys.exit(0)
    app = SporeWelcomeApp(); app.show_all(); app.present(); GLib.idle_add(lambda: (Path("/tmp/spore-welcome.ready").write_text("1"), False)[1]); Gtk.main()

