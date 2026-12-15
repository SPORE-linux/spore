import subprocess
import gi
gi.require_version("Gtk", "3.0")
from gi.repository import Gtk, GdkPixbuf

LANG_MAP = [("en", "English", "us"), ("ru", "Русский", "ru"), ("de", "Deutsch", "de")]
BASE_XKB = {"en": "us", "ru": "ru", "de": "de"}

def make_header(title: str, sub: str) -> Gtk.Box:
    box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
    t = Gtk.Label(label=title); t.set_xalign(0); t.get_style_context().add_class("title")
    s = Gtk.Label(label=sub); s.set_xalign(0); s.get_style_context().add_class("sub")
    box.pack_start(t, False, False, 0); box.pack_start(s, False, False, 4)
    return box

KBD_Q = {
    "ru": ('Используете ли вы <span foreground="#9ad936">второй</span> язык?', "Да, использую", "Нет", "Если же вы захотите добавить второй язык позже — просто зайдите в Настройки.", "Выберите второй язык", "Продолжить"),
    "en": ('Do you use a <span foreground="#9ad936">second</span> language?', "Yes, I do", "No", "If you want to add a second language later, just open Settings.", "Select second language", "Continue"),
    "de": ('Nutzen Sie eine <span foreground="#9ad936">zweite</span> Sprache?', "Ja, nutze ich", "Nein", "Falls Sie später eine zweite Sprache hinzufügen möchten, öffnen Sie die Einstellungen.", "Zweitsprache wählen", "Weiter"),
}
def build_kbd_choice_page(state: dict, tr: dict, on_next=None) -> Gtk.Box:
    lang = state.get("lang", "en")
    q_mk, yes_txt, no_txt, hint_txt, sec_lbl, cont_txt = KBD_Q.get(lang, KBD_Q["en"])
    box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=18, valign=Gtk.Align.CENTER, halign=Gtk.Align.CENTER)
    primary_xkb = BASE_XKB.get(lang, "us")
    state.update({"has_second": False, "xkb_layouts": primary_xkb, "xkb_opt": ""})
    t = Gtk.Label(); t.set_markup(q_mk); t.get_style_context().add_class("title")
    box.pack_start(t, False, False, 4)
    row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12, halign=Gtk.Align.CENTER)
    b_yes = Gtk.Button(label=yes_txt, can_focus=False); b_yes.get_style_context().add_class("choice-card"); b_yes.set_size_request(186, 44)
    b_no = Gtk.Button(label=no_txt, can_focus=False); b_no.get_style_context().add_class("choice-card"); b_no.set_size_request(186, 44)
    row.pack_start(b_yes, False, False, 0); row.pack_start(b_no, False, False, 0); box.pack_start(row, False, False, 0)
    ans_stack = Gtk.Stack(transition_type=Gtk.StackTransitionType.CROSSFADE, transition_duration=280, halign=Gtk.Align.CENTER)
    ans_stack.set_size_request(340, 175); ans_stack.add_named(Gtk.Box(), "empty")
    yes_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12, halign=Gtk.Align.CENTER, valign=Gtk.Align.START)
    dd_ev = Gtk.EventBox(); dd_ev.set_visible_window(True); dd_ev.get_style_context().add_class("dd-box")
    dd_wrap = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0); dd_ev.add(dd_wrap)
    dd_lbl = Gtk.Label(label=f"{sec_lbl}   ▾")
    dd_btn = Gtk.Button(can_focus=False); dd_btn.add(dd_lbl); dd_btn.get_style_context().add_class("dd-head")
    dd_list = Gtk.Revealer(transition_type=Gtk.RevealerTransitionType.SLIDE_DOWN, transition_duration=200)
    pbox = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
    sep = Gtk.Box(); sep.get_style_context().add_class("dd-sep"); pbox.pack_start(sep, False, False, 2)
    go_yes = Gtk.Stack(transition_type=Gtk.StackTransitionType.CROSSFADE, transition_duration=240); go_yes.set_size_request(280, 42); go_yes.add_named(Gtk.Box(), "none")
    by_cont = Gtk.Button(label=cont_txt, can_focus=False); by_cont.get_style_context().add_class("cont-btn")
    by_cont.connect("clicked", lambda *_: on_next() if on_next else None); go_yes.add_named(by_cont, "show")
    for code, name, xkb in LANG_MAP:
        if xkb == primary_xkb: continue
        ib = Gtk.Button(label=name, can_focus=False); ib.get_style_context().add_class("lang-item"); ib.get_child().set_xalign(0)
        ib.connect("clicked", lambda _, n=name, x=xkb: (_set_second(state, primary_xkb, x, dd_lbl, n, dd_list), go_yes.set_visible_child_name("show")))
        pbox.pack_start(ib, False, False, 0)
    dd_list.add(pbox); dd_btn.connect("clicked", lambda *_: (dd_list.set_reveal_child(not dd_list.get_reveal_child()), go_yes.set_visible_child_name("none") if dd_list.get_reveal_child() else None))
    dd_wrap.pack_start(dd_btn, False, False, 0); dd_wrap.pack_start(dd_list, False, False, 0)
    yes_box.pack_start(dd_ev, False, False, 0); yes_box.pack_start(go_yes, False, False, 0); ans_stack.add_named(yes_box, "yes")
    no_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=16, halign=Gtk.Align.CENTER, valign=Gtk.Align.START)
    hl = Gtk.Label(label=hint_txt); hl.get_style_context().add_class("sub"); hl.set_line_wrap(True); hl.set_max_width_chars(46); hl.set_justify(Gtk.Justification.CENTER)
    bn_cont = Gtk.Button(label=cont_txt, can_focus=False); bn_cont.get_style_context().add_class("cont-btn")
    bn_cont.connect("clicked", lambda *_: on_next() if on_next else None)
    no_box.pack_start(hl, False, False, 0); no_box.pack_start(bn_cont, False, False, 0); ans_stack.add_named(no_box, "no")
    box.pack_start(ans_stack, False, False, 0)
    def choose(yes: bool):
        state["has_second"] = yes
        b_yes.get_style_context().add_class("active") if yes else b_yes.get_style_context().remove_class("active")
        b_no.get_style_context().add_class("active") if not yes else b_no.get_style_context().remove_class("active")
        ans_stack.set_visible_child_name("yes" if yes else "no")
        if not yes: dd_list.set_reveal_child(False); _apply_xkb(state, lay=primary_xkb, opt="")
    b_yes.connect("clicked", lambda *_: choose(True)); b_no.connect("clicked", lambda *_: choose(False))
    _apply_xkb(state); return box

def _set_second(state, p_xkb, s_xkb, lbl, name, rev):
    lbl.set_text(f"{name}   ▾"); rev.set_reveal_child(False)
    order = f"us,{s_xkb}" if p_xkb == "us" else (f"us,{p_xkb}" if s_xkb == "us" else f"{p_xkb},{s_xkb}")
    _apply_xkb(state, lay=order, opt=state.get("xkb_opt") or "grp:alt_shift_toggle")

def _apply_xkb(state: dict, lay: str = None, opt: str = None):
    if lay is not None: state["xkb_layouts"] = lay
    if opt is not None: state["xkb_opt"] = opt
    args = ["setxkbmap", "-layout", state["xkb_layouts"], "-option", ""]
    if state["xkb_opt"]: args += ["-option", state["xkb_opt"]]
    subprocess.run(args, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

def build_keys_page(state: dict, tr: dict) -> Gtk.Box:
    box = make_header(tr["key_title"], tr["key_sub"])
    first = None
    for code, label in [("grp:alt_shift_toggle", "Alt + Shift"), ("grp:win_space_toggle", "Super + Space")]:
        rb = Gtk.RadioButton.new_with_label_from_widget(first, label)
        if first is None: first = rb
        rb.connect("toggled", lambda b, c=code: _apply_xkb(state, opt=c) if b.get_active() else None)
        box.pack_start(rb, False, False, 2)
    entry = Gtk.Entry(); entry.set_placeholder_text(tr["kbd_placeholder"])
    box.pack_start(entry, False, False, 10)
    return box

def build_style_page(state: dict, tr: dict, _=None) -> Gtk.Box:
    box = make_header(tr["style_title"], tr["style_sub"])
    state["ui_theme"] = "dark"
    grid = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=18)
    cards = []
    for key, title, svg in [
        ("dark", tr["theme_dark"], "/opt/spore/welcome/preview_dark.svg"),
        ("light", tr["theme_light"], "/opt/spore/welcome/preview_light.svg"),
    ]:
        btn = Gtk.Button(can_focus=False); btn.get_style_context().add_class("choice-card")
        if key == "dark": btn.get_style_context().add_class("active")
        vb = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        pb = GdkPixbuf.Pixbuf.new_from_file_at_scale(svg, 260, 150, False)
        vb.pack_start(Gtk.Image.new_from_pixbuf(pb), False, False, 0)
        lbl = Gtk.Label(label=title); lbl.get_style_context().add_class("card-h")
        vb.pack_start(lbl, False, False, 0); btn.add(vb)
        cards.append(btn)
        btn.connect("clicked", lambda b, k=key: _pick_theme(state, k, cards, b))
        grid.pack_start(btn, True, True, 0)
    box.pack_start(grid, False, False, 8)
    return box

def _pick_theme(state: dict, key: str, cards: list, active_btn: Gtk.Button):
    state["ui_theme"] = key
    for c in cards: c.get_style_context().remove_class("active")
    active_btn.get_style_context().add_class("active")

def build_wifi_page(state: dict, tr: dict) -> Gtk.Box:
    box = make_header(tr["wifi_title"], tr["wifi_sub"])
    combo = Gtk.ComboBoxText()
    try:
        out = subprocess.check_output(["nmcli", "-t", "-f", "SSID", "dev", "wifi", "list"], stderr=subprocess.DEVNULL, text=True, timeout=3)
        ssids = list(dict.fromkeys([s.strip() for s in out.splitlines() if s.strip()]))
    except Exception: ssids = []
    for s in (ssids[:10] if ssids else ["—"]): combo.append_text(s)
    combo.set_active(0); box.pack_start(combo, False, False, 4)
    pwd = Gtk.Entry(); pwd.set_visibility(False); pwd.set_placeholder_text(tr["wifi_pwd"]); box.pack_start(pwd, False, False, 4)
    st = Gtk.Label(label=""); st.set_xalign(0); st.get_style_context().add_class("sub")
    btn = Gtk.Button(label=tr["wifi_btn"], halign=Gtk.Align.START); btn.get_style_context().add_class("ghost")
    btn.connect("clicked", lambda *_: _wifi_connect(combo, pwd, st)); box.pack_start(btn, False, False, 4); box.pack_start(st, False, False, 2)
    return box

def _wifi_connect(combo, pwd, st):
    ssid = combo.get_active_text() or ""
    if not ssid or ssid == "—": return
    cmd = ["nmcli", "dev", "wifi", "connect", ssid] + (["password", pwd.get_text()] if pwd.get_text() else [])
    res = subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL); st.set_text("OK" if res.returncode == 0 else "Error")

def build_tz_page(state: dict, tr: dict) -> Gtk.Box:
    box = make_header(tr["tz_title"], tr["tz_sub"])
    zones = [
        ("Europe/Moscow", "Москва (UTC+3)"), ("Europe/Berlin", "Berlin / Amsterdam (UTC+1)"),
        ("Europe/Kyiv", "Київ (UTC+2)"), ("Asia/Almaty", "Алматы / Астана (UTC+5)"),
        ("Europe/London", "London (UTC+0)"), ("America/New_York", "New York (UTC-5)"),
    ]
    state["tz"] = zones[0][0]
    combo = Gtk.ComboBoxText()
    for tz_id, label in zones:
        combo.append(tz_id, label)
    combo.set_active(0)
    combo.connect("changed", lambda c: state.update({"tz": c.get_active_id() or zones[0][0]}))
    box.pack_start(combo, False, False, 10)
    return box

def build_donate_page(state: dict, tr: dict) -> Gtk.Box:
    box = make_header(tr["don_title"], tr["don_sub"])
    pb = GdkPixbuf.Pixbuf.new_from_file_at_scale("/opt/spore/widgets/donate-qr.png", 148, 148, False)
    img = Gtk.Image.new_from_pixbuf(pb)
    img.set_halign(Gtk.Align.CENTER)
    box.pack_start(img, False, False, 6)
    return box
