#!/usr/bin/env python3
import os, sys, json, time, subprocess, gi
gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from gi.repository import Gtk, Gdk, GLib, GdkPixbuf

CFG_DIR = os.path.expanduser("~/.config/spore")
HIDE_FLAG = os.path.join(CFG_DIR, "hide_donate.flag")
LANG_FILE = os.path.join(CFG_DIR, "lang.json")
THEME_FILE = os.path.join(CFG_DIR, "theme.json")
CUSTOM_QR_PATH = "/opt/spore/widgets/donate-qr.png"
DONATE_URL = "https://boosty.to"

TEXTS = {
    "ru": {
        "badge": "SPORE OS · FERN",
        "title": "Поддержать разработку",
        "desc": "SPORE OS развивается как независимый проект. Отсканируйте QR-код с телефона или откройте страницу, чтобы поддержать выход новых версий и облако Fern.",
        "sub": "Boosty · Карты мира / PayPal / СБП",
        "open": "Открыть в браузере",
        "dont_show": "Больше не показывать при включении",
        "close": "Закрыть",
        "thanks": "Всё равно спасибо за установку :)",
        "sign": "— rusl0n • Fern"
    },
    "en": {
        "badge": "SPORE OS · FERN",
        "title": "Support Development",
        "desc": "SPORE OS is an independent project. Scan the QR code with your phone or open the link to support upcoming releases and the Fern ecosystem.",
        "sub": "Boosty · International Cards / PayPal",
        "open": "Open in Browser",
        "dont_show": "Don't show again on startup",
        "close": "Close",
        "thanks": "Thanks for installing anyway :)",
        "sign": "— rusl0n • Fern"
    },
    "de": {
        "badge": "SPORE OS · FERN",
        "title": "Entwicklung unterstützen",
        "desc": "SPORE OS ist ein unabhängiges Projekt. Scannen Sie den QR-Code mit Ihrem Smartphone oder öffnen Sie den Link, um neue Versionen und Fern zu unterstützen.",
        "sub": "Boosty · Weltweite Karten / PayPal",
        "open": "Im Browser öffnen",
        "dont_show": "Beim Start nicht mehr anzeigen",
        "close": "Schließen",
        "thanks": "Trotzdem danke für die Installation :)",
        "sign": "— rusl0n • Fern"
    }
}

def get_lang():
    try:
        if os.path.exists(LANG_FILE):
            l = json.load(open(LANG_FILE, encoding="utf-8")).get("lang", "ru")
            return l if l in ("ru", "en", "de") else "en"
    except Exception:
        pass
    return "ru"

def get_theme_cfg():
    try:
        if os.path.exists(THEME_FILE):
            d = json.load(open(THEME_FILE, encoding="utf-8"))
            return d.get("mode", "dark"), d.get("accent", "#9ad936")
    except Exception:
        pass
    return "dark", "#9ad936"

def is_lock_running():
    try:
        out = subprocess.check_output(["pgrep", "-af", "spore-lock|spore-first-run"], text=True)
        return bool(out.strip())
    except Exception:
        return False

class SupportPopup(Gtk.Window):
    def __init__(self):
        super().__init__(type=Gtk.WindowType.TOPLEVEL)
        self.t = TEXTS[get_lang()]
        mode, accent = get_theme_cfg()
        is_light = (mode == "light")

        self.set_title("SPORE Support")
        self.set_decorated(False); self.set_resizable(False); self.set_keep_above(True)
        self.set_skip_taskbar_hint(True); self.set_type_hint(Gdk.WindowTypeHint.DIALOG)
        self.set_position(Gtk.WindowPosition.CENTER); self.set_default_size(380, -1)

        bg = "#f5f6f8" if is_light else "#141417"
        card = "#ffffff" if is_light else "#1e1e23"
        fg = "#141518" if is_light else "#f2f3f5"
        muted = "#636874" if is_light else "#8e939e"
        brd = "rgba(0,0,0,0.10)" if is_light else "rgba(255,255,255,0.10)"
        btn_fg = "#ffffff" if is_light else "#0c0e10"

        css = Gtk.CssProvider()
        css.load_from_data(f"""
        window {{ background: {bg}; color: {fg}; border: 1px solid {brd}; border-radius: 18px; font-family: "Inter", "IBM Plex Sans", sans-serif; }}
        .badge {{ background: alpha({accent}, 0.16); color: {accent}; border-radius: 7px; padding: 3px 9px; font-size: 10.5px; font-weight: 800; letter-spacing: 0.5px; }}
        .qr-frame {{ background: #ffffff; border: 1px solid rgba(0,0,0,0.08); border-radius: 16px; padding: 14px; }}
        .stub-lbl {{ color: {muted}; font-size: 11.5px; font-weight: 500; }}
        .sign-lbl {{ color: {accent}; font-family: "JetBrains Mono", "IBM Plex Mono", monospace; font-size: 14px; font-weight: 700; }}
        button {{ background: {card}; color: {fg}; border: 1px solid {brd}; border-radius: 10px; padding: 8px 15px; font-weight: 600; font-size: 12.5px; }}
        button:hover {{ background: alpha({fg}, 0.08); }}
        button.ok {{ background: {accent}; color: {btn_fg}; border-color: transparent; font-weight: 700; }}
        button.ok:hover {{ opacity: 0.92; }}
        checkbutton {{ color: {muted}; font-size: 12px; }}
        """.encode("utf-8"))
        Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), css, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)

        self.stack = Gtk.Stack(transition_type=Gtk.StackTransitionType.CROSSFADE, transition_duration=220)
        self.add(self.stack)

        p1 = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        p1.set_margin_top(20); p1.set_margin_bottom(18); p1.set_margin_start(22); p1.set_margin_end(22)
        badge = Gtk.Label(label=self.t["badge"]); badge.set_halign(Gtk.Align.START); badge.get_style_context().add_class("badge")
        p1.pack_start(badge, False, False, 0)

        title_lbl = Gtk.Label(xalign=0); title_lbl.set_markup(f"<span size='x-large' weight='bold'>{self.t['title']}</span>")
        p1.pack_start(title_lbl, False, False, 0)
        desc_lbl = Gtk.Label(label=self.t["desc"], xalign=0); desc_lbl.set_line_wrap(True); desc_lbl.set_max_width_chars(44)
        p1.pack_start(desc_lbl, False, False, 0)

        qr_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8); qr_box.set_halign(Gtk.Align.CENTER)
        qr_wrap = Gtk.Box(); qr_wrap.get_style_context().add_class("qr-frame"); qr_wrap.set_halign(Gtk.Align.CENTER)
        if os.path.exists(CUSTOM_QR_PATH):
            pb = GdkPixbuf.Pixbuf.new_from_file_at_scale(CUSTOM_QR_PATH, 184, 184, True)
            qr_wrap.add(Gtk.Image.new_from_pixbuf(pb))
        qr_box.pack_start(qr_wrap, False, False, 0)
        sub_lbl = Gtk.Label(label=self.t["sub"]); sub_lbl.get_style_context().add_class("stub-lbl")
        qr_box.pack_start(sub_lbl, False, False, 0)
        p1.pack_start(qr_box, False, False, 4)

        self.chk_hide = Gtk.CheckButton(label=self.t["dont_show"]); p1.pack_start(self.chk_hide, False, False, 0)

        btn_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        btn_open = Gtk.Button(label=self.t["open"]); btn_open.get_style_context().add_class("ok")
        btn_open.connect("clicked", lambda *_: subprocess.Popen(["xdg-open", DONATE_URL], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL))
        btn_close = Gtk.Button(label=self.t["close"]); btn_close.connect("clicked", self._on_decline)
        btn_row.pack_end(btn_close, False, False, 0)
        p1.pack_start(btn_row, False, False, 0)
        self.stack.add_named(p1, "donate")

        p2 = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        p2.set_valign(Gtk.Align.CENTER); p2.set_halign(Gtk.Align.CENTER)
        p2.set_margin_top(36); p2.set_margin_bottom(36); p2.set_margin_start(24); p2.set_margin_end(24)
        thx = Gtk.Label(xalign=0.5); thx.set_justify(Gtk.Justification.CENTER); thx.set_line_wrap(True)
        thx.set_markup(f"<span size='x-large' weight='bold'>{self.t['thanks']}</span>")
        sign = Gtk.Label(label=self.t["sign"]); sign.get_style_context().add_class("sign-lbl")
        p2.pack_start(thx, False, False, 0); p2.pack_start(sign, False, False, 4)
        self.stack.add_named(p2, "thanks")

        self.connect("realize", self._place_center)
        self.connect("destroy", Gtk.main_quit)

    def _place_center(self, _w):
        mon = Gdk.Display.get_default().get_primary_monitor() or Gdk.Display.get_default().get_monitor(0)
        if mon:
            geo = mon.get_workarea(); _, nat = self.get_preferred_size()
            self.move(geo.x + (geo.width - max(380, nat.width)) // 2, geo.y + (geo.height - max(400, nat.height)) // 2)

    def _on_decline(self, _btn):
        if self.chk_hide.get_active():
            os.makedirs(CFG_DIR, exist_ok=True); open(HIDE_FLAG, "w").write("1\n")
        self.destroy()

if __name__ == "__main__":
    if "--force" not in sys.argv:
        if os.path.exists(HIDE_FLAG): sys.exit(0)
        time.sleep(3.5)
        while is_lock_running(): time.sleep(1.5)
    w = SupportPopup(); w.show_all(); Gtk.main()
