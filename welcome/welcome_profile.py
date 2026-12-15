import math, time, re
from pathlib import Path
import cairo, gi
gi.require_version("Gtk", "3.0"); gi.require_version("Pango", "1.0"); gi.require_version("PangoCairo", "1.0"); gi.require_version("GdkPixbuf", "2.0")
from gi.repository import Gtk, Gdk, GLib, PangoCairo, GdkPixbuf
from welcome_intro import draw_orb, _bez
AV_DIR = Path(__file__).resolve().parent / "avatars"
PROF_ORBS = [(56.0, -0.15, 0.24, 0.16, 0.28, -0.7, 3.65, 3.55), (34.0, 1.16, 0.74, 0.84, 0.72, 2.0, 0.55, 0.45), (22.0, 1.14, 0.18, 0.84, 0.26, -1.8, -0.45, -0.35)]
AV_STUBS = [
    ("#9ad936", "#1a2e12", "01"), ("#60a5fa", "#13233a", "02"), ("#a78bfa", "#21183b", "03"), ("#f472b6", "#381629", "04"), ("#fbbf24", "#362711", "05"),
    ("#34d399", "#112e24", "06"), ("#38bdf8", "#112938", "07"), ("#fb7185", "#38151d", "08"), ("#c084fc", "#28173b", "09"), ("#e2e8f0", "#1e242d", "10"),
]
PROF_TXT = {
    "ru": (("Теперь вложите ", "частичку себя!"), "Создание профиля", "Нажмите на аватар для выбора, придумайте никнейм и пароль.",
           "Придумайте никнейм", "Придумайте пароль", "Используйте только латинские буквы и цифры", "Выберите системный аватар",
           "Система: SPORE-OS", "Готово", "Неплохое имя!", "Продолжить"),
    "en": (("Now put a ", "piece of yourself in!"), "Create your profile", "Click the avatar to pick one, then set your nickname and password.",
           "Choose a nickname", "Create a password", "Use Latin letters and digits only", "Choose a system avatar",
           "System: SPORE-OS", "Done", "Nice name!", "Continue"),
    "de": (("Bringen Sie jetzt ein ", "Stück von sich ein!"), "Profil erstellen", "Klicken Sie auf den Avatar und legen Sie Name und Passwort fest.",
           "Spitzname eingeben", "Passwort erstellen", "Nur lateinische Buchstaben und Ziffern", "System-Avatar wählen",
           "System: SPORE-OS", "Fertig", "Guter Name!", "Weiter"),
}
def _draw_av_circle(cr, cx: float, cy: float, r: float, idx: int, a: float, ring: bool = True, lo=None):
    if a <= 0.005: return
    fg, bg, num = AV_STUBS[idx % 10]
    cr.save(); cr.new_path(); cr.arc(cx, cy, r - 1.5, 0, math.tau); cr.clip()
    p = AV_DIR / f"{idx + 1}.png"
    if p.is_file():
        try:
            pb = GdkPixbuf.Pixbuf.new_from_file_at_scale(str(p), max(2, int(r*2)), max(2, int(r*2)), False)
            Gdk.cairo_set_source_pixbuf(cr, pb, cx - r, cy - r); cr.paint_with_alpha(a)
        except Exception: pass
    else:
        c1, c2 = Gdk.RGBA(), Gdk.RGBA(); c1.parse(bg); c2.parse(fg)
        g = cairo.LinearGradient(cx - r, cy - r, cx + r, cy + r)
        g.add_color_stop_rgba(0, c1.red, c1.green, c1.blue, a); g.add_color_stop_rgba(1, c2.red*0.48, c2.green*0.48, c2.blue*0.48, a)
        cr.set_source(g); cr.rectangle(cx - r, cy - r, r*2, r*2); cr.fill()
        if lo is not None:
            lo.set_markup(f'<span font="Sans Bold {max(10, int(r*0.52))}" foreground="{fg}" alpha="{max(1, int(a*65535))}">{num}</span>')
            tw, th = lo.get_pixel_size(); cr.move_to(cx - tw/2, cy - th/2); PangoCairo.show_layout(cr, lo)
    cr.restore(); cr.new_path(); cr.set_line_width(2.2 if ring else 1.2)
    cr.set_source_rgba(*(0.60, 0.85, 0.21, 0.92*a) if ring else (1, 1, 1, 0.18*a)); cr.arc(cx, cy, r - 1.0, 0, math.tau); cr.stroke()
class SporeProfIntroCanvas(Gtk.DrawingArea):
    def __init__(self, parts: tuple, on_show_btn):
        super().__init__(); self.set_hexpand(True); self.set_vexpand(True)
        self._parts, self.on_show_btn, self.t0, self.t_exit, self._shown, self._last_a = parts, on_show_btn, time.monotonic(), None, False, -1
        self._lo = self.create_pango_layout(""); self.connect("draw", self._on_draw); GLib.timeout_add(16, self._tick)
    def trigger_exit(self, on_done):
        if self.t_exit is None: self.t_exit = time.monotonic(); GLib.timeout_add(550, lambda: (on_done(), False)[1])
    def _tick(self):
        now = time.monotonic()
        if not self._shown and (now - self.t0) >= 0.85: self._shown = True; self.on_show_btn()
        if self.get_mapped(): self.queue_draw()
        return self.t_exit is None or (now - self.t_exit) < 0.75
    def _on_draw(self, _, cr):
        alloc = self.get_allocation(); w, h, now = float(alloc.width), float(alloc.height), time.monotonic()
        in_e = 1.0 - (1.0 - min(1.0, max(0.0, (now - self.t0 - 0.15) / 0.65))) ** 3
        a = in_e * (1.0 - min(1.0, (now - self.t_exit) / 0.50) if self.t_exit is not None else 1.0)
        if a > 0.005:
            al = max(1, int(a * 65535)); p1, p2 = self._parts
            if al != self._last_a:
                self._last_a = al; self._lo.set_markup(f'<span font="Sans Bold 36" letter_spacing="768" foreground="#f8fafc" alpha="{al}">{p1}</span><span font="Sans Bold 36" letter_spacing="768" foreground="#9ad936" alpha="{al}">{p2}</span>')
            tw, th = self._lo.get_pixel_size(); cr.move_to(w/2 - tw/2, h/2 - th/2 - 24 + (1-in_e)*14); PangoCairo.show_layout(cr, self._lo)
class SporeProfCanvas(Gtk.DrawingArea):
    def __init__(self, h_t: str, h_s: str, praise_t: str, on_show_ui, on_show_praise):
        super().__init__(); self.set_hexpand(True); self.set_vexpand(True)
        self._ht, self._hs, self._praise, self.on_show_ui, self.on_show_praise = h_t, h_s, praise_t, on_show_ui, on_show_praise
        self.t0, self.t_done, self.t_leave, self.nick, self.av_idx, self._shown, self._praise_shown, self._last_n = time.monotonic(), None, None, "", 0, False, False, -1
        self._hdr_lo, self._hsub_lo, self._pr_lo, self._nk_lo, self._av_lo = [self.create_pango_layout("") for _ in range(5)]
        self.connect("map", lambda *_: setattr(self, "t0", time.monotonic()))
        self.connect("draw", self._on_draw); GLib.timeout_add(16, self._tick)
    def start_praise(self, nick: str, av_idx: int = 0):
        if self.t_done is None: self.t_done, self.nick, self.av_idx = time.monotonic(), nick, av_idx
    def trigger_leave(self, on_next):
        if self.t_leave is None: self.t_leave = time.monotonic(); GLib.timeout_add(650, lambda: (on_next(), False)[1])
    def _tick(self):
        now = time.monotonic()
        if self.get_mapped() and not self._shown and (now - self.t0) >= 0.85: self._shown = True; self.on_show_ui()
        if self.t_done and not self._praise_shown and (now - self.t_done) >= 4.55: self._praise_shown = True; self.on_show_praise()
        if self.get_mapped(): self.queue_draw()
        return self.t_leave is None or (now - self.t_leave) < 0.9
    def _on_draw(self, _, cr):
        alloc = self.get_allocation(); w, h, now = float(alloc.width), float(alloc.height), time.monotonic()
        cx, av_y, dist, dt = w / 2.0, h * 0.44 + 51.0, math.hypot(w, h) * 0.9, now - self.t0
        he = 1.0 - (1.0 - min(1.0, max(0.0, (dt - 0.15) / 0.55))) ** 3
        ome = 1.0 - (1.0 - min(1.0, max(0.0, (dt - 0.65) / 1.65))) ** 5
        hd_f = 1.0 - min(1.0, (now - self.t_done) / 0.50) if self.t_done is not None else 1.0
        lv_f = 1.0 - min(1.0, (now - self.t_leave) / 0.55) if self.t_leave is not None else 1.0
        if ome > 0.005:
            fg_hex = AV_STUBS[self.av_idx % 10][0]
            nc = Gdk.RGBA(); nc.parse(fg_hex)
            for idx, (r, srx, sry, trx, try_, ica, oca, oea) in enumerate(PROF_ORBS):
                sx, sy, tx, ty = w*srx, h*sry, w*trx + math.cos(now*0.8+idx)*12, h*try_ + math.sin(now*0.65+idx)*10
                ox, oy = _bez(ome, sx, sy, (sx+tx)*0.5+math.cos(ica)*340, (sy+ty)*0.5+math.sin(ica)*340, tx, ty)
                av_a, neon_a, white_boost = 0.0, 0.0, 0.0
                if self.t_done is not None:
                    et = max(0.0, (now - self.t_done) - 0.55)
                    av_a = math.sin(min(1.0, et / 1.45) * math.pi)
                    neon_a = av_a
                    if 1.35 <= et <= 2.25:
                        white_boost = math.sin(((et - 1.35) / 0.90) * math.pi) * 0.65
                    fly = min(1.0, max(0.0, (et - 1.95) / 0.85)) ** 2.4
                    ox, oy = _bez(fly, ox, oy, ox + math.cos(oca)*dist*0.45, oy + math.sin(oca)*dist*0.45, ox + math.cos(oea)*dist, oy + math.sin(oea)*dist)
                if neon_a > 0.01:
                    g = cairo.RadialGradient(ox, oy, r * 0.4, ox, oy, r * 2.3)
                    g.add_color_stop_rgba(0.0, nc.red, nc.green, nc.blue, 0.55 * neon_a)
                    g.add_color_stop_rgba(1.0, nc.red, nc.green, nc.blue, 0.0)
                    cr.set_source(g); cr.arc(ox, oy, r * 2.3, 0, math.tau); cr.fill()
                draw_orb(cr, ox, oy, r, (0.30 + 0.35 * white_boost) * ome, white_boost)
                if av_a > 0.01:
                    _draw_av_circle(cr, ox, oy, r, self.av_idx, av_a, False, self._av_lo)
        if self.t_done is not None:
            nk_t = max(0.0, (now - self.t_done) - 3.85)
            if nk_t > 0.0:
                ne = 1.0 - (1.0 - min(1.0, nk_t / 0.60)) ** 3
                na = ne * lv_f
                if na > 0.005:
                    nal = max(1, int(na * 65535))
                    self._nk_lo.set_markup(f'<span font="Sans Bold 24" letter_spacing="1024" foreground="#9ad936" alpha="{nal}">{self.nick}</span>')
                    nw, _ = self._nk_lo.get_pixel_size(); cr.move_to(cx - nw / 2.0, av_y + 76.0 + (1.0 - ne) * 10.0); PangoCairo.show_layout(cr, self._nk_lo)
            pr_t = max(0.0, (now - self.t_done) - 4.55)
            if pr_t > 0.0:
                pe = 1.0 - (1.0 - min(1.0, pr_t / 0.60)) ** 3
                pa = pe * lv_f
                if pa > 0.005:
                    pal = max(1, int(pa * 65535))
                    self._pr_lo.set_markup(f'<span font="Sans Bold 28" letter_spacing="640" foreground="#f8fafc" alpha="{pal}">{self._praise}</span>')
                    pw, _ = self._pr_lo.get_pixel_size(); cr.move_to(cx - pw / 2.0, 52.0 + (1.0 - pe) * 10.0); PangoCairo.show_layout(cr, self._pr_lo)
        if he > 0.01 and hd_f > 0.005:
            n2 = min(len(self._hs), max(0, int(((dt - 0.55) / 0.65) * len(self._hs)))); al = max(1, int(he * hd_f * 65535))
            if (al, n2) != self._last_n:
                self._last_n = (al, n2); self._hdr_lo.set_markup(f'<span font="Sans SemiBold 22" letter_spacing="512" foreground="#f8fafc" alpha="{al}">{self._ht}</span>'); self._hsub_lo.set_markup(f'<span font="Sans 11.5" foreground="#94a3b8" alpha="{al}">{self._hs[:n2]}</span>')
            cr.move_to(-36.0 + 92.0 * he, 46.0); PangoCairo.show_layout(cr, self._hdr_lo); cr.move_to(56.0, 84.0); PangoCairo.show_layout(cr, self._hsub_lo)

def build_clean_profile_page(state: dict, on_finish) -> Gtk.Stack:
    lang = state.get("lang", "en"); parts, h_t, h_s, name_ph, pwd_ph, warn_t, sheet_t, sys_t, done_t, praise_t, cont_t = PROF_TXT.get(lang, PROF_TXT["en"])
    state.update({"hostname": "SPORE-OS", "avatar": 0}); root = Gtk.Stack(transition_type=Gtk.StackTransitionType.CROSSFADE, transition_duration=480)
    ov1 = Gtk.Overlay(); st1 = Gtk.Stack(transition_type=Gtk.StackTransitionType.CROSSFADE, transition_duration=350)
    st1.set_halign(Gtk.Align.CENTER); st1.set_valign(Gtk.Align.END); st1.set_margin_bottom(84); st1.set_size_request(288, 46); st1.add_named(Gtk.Box(), "none")
    cv1 = SporeProfIntroCanvas(parts, lambda: st1.set_visible_child_name("show"))
    b1 = Gtk.Button(label=cont_t, can_focus=False); b1.get_style_context().add_class("cont-btn")
    b1.connect("clicked", lambda *_: (st1.set_visible_child_name("none"), cv1.trigger_exit(lambda: root.set_visible_child_name("form")))); st1.add_named(b1, "show")
    ov1.add(cv1); ov1.add_overlay(st1); root.add_named(ov1, "intro")
    ov2 = Gtk.Overlay(); ui_rev = Gtk.Revealer(transition_type=Gtk.RevealerTransitionType.CROSSFADE, transition_duration=450)
    ui_rev.set_halign(Gtk.Align.CENTER); ui_rev.set_valign(Gtk.Align.START); ui_rev.set_margin_top(int(Gdk.Screen.get_default().get_height() * 0.44))
    cont_rev = Gtk.Revealer(transition_type=Gtk.RevealerTransitionType.CROSSFADE, transition_duration=400, halign=Gtk.Align.CENTER, valign=Gtk.Align.END); cont_rev.set_margin_bottom(72)
    outer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=18, halign=Gtk.Align.CENTER)
    av_ev = Gtk.EventBox(halign=Gtk.Align.CENTER); av_ev.set_visible_window(True); av_ev.add_events(Gdk.EventMask.BUTTON_PRESS_MASK)
    av_da = Gtk.DrawingArea(); av_da.set_size_request(102, 102); av_lo = av_da.create_pango_layout("")
    av_da.connect("draw", lambda _, cr: _draw_av_circle(cr, 51.0, 51.0, 51.0, state["avatar"], 1.0, True, av_lo))
    av_ev.add(av_da); outer.pack_start(av_ev, False, False, 0)
    sub_rev = Gtk.Revealer(transition_type=Gtk.RevealerTransitionType.CROSSFADE, transition_duration=350); sub_rev.set_reveal_child(True)
    sub_st = Gtk.Stack(transition_type=Gtk.StackTransitionType.CROSSFADE, transition_duration=260, halign=Gtk.Align.CENTER); sub_st.set_size_request(520, 260)
    form_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12, halign=Gtk.Align.CENTER); form_box.set_size_request(360, -1)
    e_name = Gtk.Entry(placeholder_text=name_ph); e_name.set_size_request(360, 44)
    e_pwd = Gtk.Entry(visibility=False, placeholder_text=pwd_ph); e_pwd.set_size_request(360, 44)
    e_pwd.set_icon_from_icon_name(Gtk.EntryIconPosition.SECONDARY, "view-conceal-symbolic")
    e_pwd.connect("icon-press", lambda e, *_: (v := not e.get_visibility(), e.set_visibility(v), e.set_icon_from_icon_name(Gtk.EntryIconPosition.SECONDARY, "view-reveal-symbolic" if v else "view-conceal-symbolic")))
    warn_lbl = Gtk.Label(); warn_lbl.set_markup(f'<span font="Sans 10.5" foreground="#f87171">{warn_t}</span>')
    warn_rev = Gtk.Revealer(transition_type=Gtk.RevealerTransitionType.CROSSFADE, transition_duration=200); warn_rev.add(warn_lbl)
    sys_lbl = Gtk.Label(); sys_lbl.set_markup(f'<span font="Sans 10.5" foreground="#64748b">{sys_t}</span>')
    b_fin = Gtk.Button(label=done_t, can_focus=False, halign=Gtk.Align.CENTER); b_fin.get_style_context().add_class("cont-btn"); b_fin.set_sensitive(False); b_fin.set_opacity(0.38)
    cv2 = SporeProfCanvas(h_t, h_s, praise_t, lambda: (ui_rev.set_reveal_child(True), __import__("subprocess").Popen(["setxkbmap", "us"]), e_name.grab_focus()), lambda: (ui_rev.set_reveal_child(True), cont_rev.set_reveal_child(True))); ov2.add(cv2)
    def _chk_latin(*_):
        nm, pw = e_name.get_text(), e_pwd.get_text()
        bad = bool(re.search(r"[^a-zA-Z0-9_-]", nm)) or bool(re.search(r"[^\x21-\x7E]", pw))
        warn_rev.set_reveal_child(bad); ok = (not bad) and bool(nm) and bool(pw)
        b_fin.set_sensitive(ok); b_fin.set_opacity(1.0 if ok else 0.38)
    e_name.connect("changed", _chk_latin); e_pwd.connect("changed", _chk_latin)
    b_fin.connect("clicked", lambda *_: (state.update({"username": e_name.get_text(), "password": e_pwd.get_text(), "hostname": "SPORE-OS"}), sub_rev.set_reveal_child(False), cv2.start_praise(e_name.get_text(), state["avatar"])))
    for w in (e_name, e_pwd, warn_rev, sys_lbl): form_box.pack_start(w, False, False, 0)
    form_box.pack_start(b_fin, False, False, 6); sub_st.add_named(form_box, "fields")
    sheet = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14, halign=Gtk.Align.CENTER); sheet.get_style_context().add_class("graphite-card")
    st_lbl = Gtk.Label(); st_lbl.set_markup(f'<span font="Sans SemiBold 14" foreground="#f8fafc">{sheet_t}</span>'); sheet.pack_start(st_lbl, False, False, 0)
    grid = Gtk.Grid(row_spacing=12, column_spacing=14, halign=Gtk.Align.CENTER)
    def pick_av(i):
        state["avatar"] = i; av_da.queue_draw(); sub_st.set_visible_child_name("fields"); e_name.grab_focus()
    for i in range(10):
        gb = Gtk.Button(can_focus=False); gb.get_style_context().add_class("ghost")
        gda = Gtk.DrawingArea(); gda.set_size_request(62, 62); glo = gda.create_pango_layout("")
        gda.connect("draw", lambda _, cr, idx=i, l=glo: _draw_av_circle(cr, 31.0, 31.0, 31.0, idx, 1.0, False, l))
        gb.add(gda); gb.connect("clicked", lambda _, idx=i: pick_av(idx)); grid.attach(gb, i % 5, i // 5, 1, 1)
    sheet.pack_start(grid, False, False, 0); sub_st.add_named(sheet, "avatars")
    av_ev.connect("button-press-event", lambda *_: sub_st.set_visible_child_name("fields" if sub_st.get_visible_child_name() == "avatars" else "avatars") if sub_rev.get_reveal_child() else None)
    sub_rev.add(sub_st); outer.pack_start(sub_rev, False, False, 0); ui_rev.add(outer); ov2.add_overlay(ui_rev)
    b_cont = Gtk.Button(label=cont_t, can_focus=False); b_cont.get_style_context().add_class("cont-btn")
    b_cont.connect("clicked", lambda *_: (ui_rev.set_reveal_child(False), cont_rev.set_reveal_child(False), cv2.trigger_leave(on_finish)))
    cont_rev.add(b_cont); ov2.add_overlay(cont_rev); root.add_named(ov2, "form"); root.show_all(); return root
