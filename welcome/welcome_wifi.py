import math, time, subprocess, threading
import gi
gi.require_version("Gtk", "3.0"); gi.require_version("Pango", "1.0"); gi.require_version("PangoCairo", "1.0")
from gi.repository import Gtk, Gdk, GLib, PangoCairo
from welcome_intro import draw_orb, _bez
WIFI_ORBS = [(56.0, 1.16, 0.22, 0.84, 0.28, 2.1, -0.45, -0.35), (34.0, -0.15, 0.30, 0.16, 0.28, -0.9, 3.59, 3.49), (22.0, 1.15, 0.86, 0.84, 0.78, -1.7, 0.55, 0.45)]
WIFI_TXT = {
    "ru": ("Подключение к сети", "Выберите сеть Wi-Fi для обновлений и синхронизации или пропустите шаг.", "Подключено", "Пароль сети", "Подключить", "Ошибка подключения", "Продолжить", "Пропустить"),
    "en": ("Connect to Wi-Fi", "Select a wireless network for updates and sync, or skip for now.", "Connected", "Network password", "Connect", "Connection failed", "Continue", "Skip"),
    "de": ("Mit WLAN verbinden", "Wählen Sie ein WLAN-Netzwerk für Updates oder überspringen Sie diesen Schritt.", "Verbunden", "Netzwerkpasswort", "Verbinden", "Verbindung fehlgeschlagen", "Weiter", "Überspringen"),
}
def _scan_wifi() -> list:
    try:
        subprocess.Popen(["nmcli", "dev", "wifi", "rescan"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        out = subprocess.check_output(["nmcli", "-t", "-f", "IN-USE,SSID,SIGNAL,SECURITY", "dev", "wifi", "list", "--rescan", "auto"], text=True, timeout=4)
        seen, res = set(), []
        for line in out.splitlines():
            p = line.split(":")
            if len(p) >= 4 and p[1] and p[1] not in seen:
                seen.add(p[1]); res.append((p[0] == "*", p[1], int(p[2] or 0), bool(p[3] and p[3] != "--")))
        return sorted(res, key=lambda x: (not x[0], -x[2]))[:6]
    except Exception: return []
def _ico(name: str, sz: int = 16) -> Gtk.Image:
    im = Gtk.Image.new_from_icon_name(name, Gtk.IconSize.MENU); im.set_pixel_size(sz); return im
class SporeWifiCanvas(Gtk.DrawingArea):
    def __init__(self, h_t: str, h_s: str, on_show_ui):
        super().__init__(); self.set_hexpand(True); self.set_vexpand(True)
        self._ht, self._hs, self.on_show_ui = h_t, h_s, on_show_ui
        self.t0, self.t_exit, self.with_waves, self._shown, self._last_n = time.monotonic(), None, False, False, -1
        self._hdr_lo, self._hsub_lo = self.create_pango_layout(""), self.create_pango_layout("")
        self.connect("map", lambda *_: setattr(self, "t0", time.monotonic())); self.connect("draw", self._on_draw); GLib.timeout_add(16, self._tick)
    def trigger_exit(self, on_done, connected: bool = False):
        if self.t_exit is None:
            self.t_exit, self.with_waves = time.monotonic(), connected
            GLib.timeout_add(2100 if connected else 1750, lambda: (on_done(), False)[1])
    def _tick(self):
        now = time.monotonic()
        if self.get_mapped() and not self._shown and (now - self.t0) >= 0.85: self._shown = True; self.on_show_ui()
        if self.get_mapped(): self.queue_draw()
        return self.t_exit is None or (now - self.t_exit) < 2.3
    def _on_draw(self, _, cr):
        alloc = self.get_allocation(); w, h = float(alloc.width), float(alloc.height)
        now, dist, dt = time.monotonic(), math.hypot(w, h) * 0.9, time.monotonic() - self.t0
        he = 1.0 - (1.0 - min(1.0, max(0.0, (dt - 0.15) / 0.55))) ** 3
        ome = 1.0 - (1.0 - min(1.0, max(0.0, (dt - 0.65) / 1.65))) ** 5
        ex_f = 1.0 - min(1.0, (now - self.t_exit) / 0.55) if self.t_exit is not None else 1.0
        if ome > 0.005:
            for idx, (r, srx, sry, trx, try_, ica, oca, oea) in enumerate(WIFI_ORBS):
                sx, sy, tx, ty = w * srx, h * sry, w * trx + math.cos(now * 0.8 + idx) * 12.0, h * try_ + math.sin(now * 0.65 + idx) * 10.0
                ox, oy = _bez(ome, sx, sy, (sx+tx)*0.5+math.cos(ica)*340.0, (sy+ty)*0.5+math.sin(ica)*340.0, tx, ty)
                boost, fade_out = 0.0, 1.0
                if self.t_exit is not None:
                    et = now - self.t_exit; boost = math.sin(min(1.0, et / 1.1) * math.pi) * 0.55
                    if self.with_waves:
                        for wv in range(3):
                            wp = (et - wv * 0.24) / 1.15
                            if 0.0 < wp < 1.0:
                                cr.set_source_rgba(1.0, 1.0, 1.0, (1.0 - wp) ** 2 * 0.34); cr.set_line_width(1.6); cr.arc(ox, oy, r + wp * r * 2.8, 0, math.tau); cr.stroke()
                        ft = min(1.0, max(0.0, (et - 1.05) / 0.95)) ** 2.4
                        ox, oy = _bez(ft, ox, oy, ox + math.cos(oca)*dist*0.45, oy + math.sin(oca)*dist*0.45, ox + math.cos(oea)*dist, oy + math.sin(oea)*dist)
                    else:
                        ft = min(1.0, max(0.0, (et - 0.9) / 0.65)) ** 2.4
                        ox, oy = _bez(ft, ox, oy, ox + math.cos(oca)*dist*0.45, oy + math.sin(oca)*dist*0.45, ox + math.cos(oea)*dist, oy + math.sin(oea)*dist)
                draw_orb(cr, ox, oy, r, (0.30 + 0.35 * boost) * ome * fade_out, boost)
        if he > 0.01:
            n2 = min(len(self._hs), max(0, int(((dt - 0.55) / 0.65) * len(self._hs))))
            al = max(1, int(he * ex_f * 65535))
            if (al, n2) != self._last_n:
                self._last_n = (al, n2); self._hdr_lo.set_markup(f'<span font="Sans SemiBold 22" letter_spacing="512" foreground="#f8fafc" alpha="{al}">{self._ht}</span>'); self._hsub_lo.set_markup(f'<span font="Sans 11.5" foreground="#94a3b8" alpha="{al}">{self._hs[:n2]}</span>')
            cr.move_to(-36.0 + 92.0 * he, 46.0); PangoCairo.show_layout(cr, self._hdr_lo); cr.move_to(56.0, 84.0); PangoCairo.show_layout(cr, self._hsub_lo)
def build_clean_wifi_page(state: dict, on_next) -> Gtk.Overlay:
    lang = state.get("lang", "en")
    h_t, h_s, conn_ed, pwd_ph, conn_t, err_t, cont_t, skip_t = WIFI_TXT.get(lang, WIFI_TXT["en"])
    ov = Gtk.Overlay(); st = Gtk.Stack(transition_type=Gtk.StackTransitionType.CROSSFADE, transition_duration=450)
    st.set_halign(Gtk.Align.CENTER); st.set_valign(Gtk.Align.CENTER)
    st.add_named(Gtk.Box(), "empty"); cv = SporeWifiCanvas(h_t, h_s, lambda: st.set_visible_child_name("ui")); ov.add(cv)
    wrap = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12, halign=Gtk.Align.CENTER); wrap.set_size_request(410, -1)
    list_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8); st_lbl = Gtk.Label(); typing = [False]; open_rev = [None]
    act_st = Gtk.Stack(transition_type=Gtk.StackTransitionType.CROSSFADE, transition_duration=280, halign=Gtk.Align.CENTER)
    b_skip = Gtk.Button(label=skip_t, can_focus=False); b_skip.get_style_context().add_class("ghost"); b_skip.set_size_request(288, 44)
    b_skip.connect("clicked", lambda *_: (st.set_visible_child_name("empty"), cv.trigger_exit(on_next, False)))
    b_go = Gtk.Button(label=cont_t, can_focus=False); b_go.get_style_context().add_class("cont-btn")
    b_go.connect("clicked", lambda *_: (st.set_visible_child_name("empty"), cv.trigger_exit(on_next, True)))
    act_st.add_named(b_skip, "skip"); act_st.add_named(b_go, "cont")
    def refresh(force=False, pre_nets=None):
        if typing[0] and not force: return st.get_parent() is not None
        for c in list_box.get_children(): list_box.remove(c)
        open_rev[0] = None; nets = pre_nets if pre_nets is not None else _scan_wifi(); has_conn = any(n[0] for n in nets)
        if not nets:
            el = Gtk.Label(label="No networks found" if lang != "ru" else "Сети не найдены"); el.get_style_context().add_class("sub"); list_box.pack_start(el, False, False, 6)
        for active, ssid, sig, sec in nets:
            item_vb = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
            btn = Gtk.Button(can_focus=False); btn.get_style_context().add_class("choice-card"); btn.set_size_request(410, 48)
            if active: btn.get_style_context().add_class("active")
            r = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
            l1 = Gtk.Label(label=ssid, xalign=0); l1.get_style_context().add_class("card-h")
            r.pack_start(_ico("network-wireless-signal-excellent-symbolic" if active else "network-wireless-signal-good-symbolic", 16), False, False, 0)
            r.pack_start(l1, True, True, 0)
            if active:
                sl = Gtk.Label(); sl.set_markup(f'<span font="Sans SemiBold 10.5" foreground="#9ad936">{conn_ed}</span>'); r.pack_end(sl, False, False, 4)
            if sec and not active: r.pack_end(_ico("channel-secure-symbolic", 14), False, False, 0)
            btn.add(r); item_vb.pack_start(btn, False, False, 0)
            if not active:
                rev = Gtk.Revealer(transition_type=Gtk.RevealerTransitionType.SLIDE_DOWN, transition_duration=200)
                prow = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
                ent = Gtk.Entry(visibility=False, placeholder_text=pwd_ph); ent.set_size_request(255, 42)
                ent.set_icon_from_icon_name(Gtk.EntryIconPosition.SECONDARY, "view-conceal-symbolic")
                ent.connect("icon-press", lambda e, *_: (v := not e.get_visibility(), e.set_visibility(v), e.set_icon_from_icon_name(Gtk.EntryIconPosition.SECONDARY, "view-reveal-symbolic" if v else "view-conceal-symbolic")))
                bc = Gtk.Button(label=conn_t, can_focus=False); bc.get_style_context().add_class("ghost")
                def do_conn(_, s=ssid, e=ent):
                    typing[0] = False; st_lbl.set_markup('<span font="Sans 11" foreground="#94a3b8">...</span>')
                    def wk():
                        try:
                            subprocess.run(["nmcli", "con", "delete", s], capture_output=True, timeout=3)
                            cmd = ["nmcli", "dev", "wifi", "connect", s] + (["password", e.get_text()] if e.get_text() else [])
                            ok = subprocess.run(cmd, capture_output=True, timeout=10).returncode == 0
                        except Exception:
                            ok = False
                        GLib.idle_add(lambda: (st_lbl.set_markup("" if ok else f'<span font="Sans 11" foreground="#f87171">{err_t}</span>'), refresh(True), False)[2])
                    threading.Thread(target=wk, daemon=True).start()
                bc.connect("clicked", do_conn); ent.connect("activate", do_conn)
                prow.pack_start(ent, True, True, 0); prow.pack_end(bc, False, False, 0); rev.add(prow); item_vb.pack_start(rev, False, False, 0)
                def toggle_net(_, rv=rev, e=ent, s=ssid, sc=sec):
                    if not sc: do_conn(None, s, e); return
                    op = not rv.get_reveal_child()
                    if open_rev[0] and open_rev[0] is not rv: open_rev[0].set_reveal_child(False)
                    open_rev[0] = rv if op else None; typing[0] = op; rv.set_reveal_child(op)
                    if op: e.grab_focus()
                btn.connect("clicked", toggle_net)
            list_box.pack_start(item_vb, False, False, 0)
        list_box.show_all()
        for iv in list_box.get_children():
            if isinstance(iv, Gtk.Box) and len(iv.get_children()) > 1: iv.get_children()[1].set_reveal_child(False)
        act_st.set_visible_child_name("cont" if has_conn else "skip"); return st.get_parent() is not None
    def _bg_poll():
        if not st.get_parent(): return False
        if not typing[0]:
            threading.Thread(target=lambda: (nets := _scan_wifi(), GLib.idle_add(lambda: (refresh(True, nets), False)[1])), daemon=True).start()
        return True
    refresh(True); GLib.timeout_add(6000, _bg_poll)
    wrap.pack_start(list_box, False, False, 0); wrap.pack_start(st_lbl, False, False, 0); wrap.pack_start(act_st, False, False, 6)
    st.add_named(wrap, "ui"); ov.add_overlay(st); return ov
