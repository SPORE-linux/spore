import math, time, subprocess
import cairo, gi
gi.require_version("Gtk", "3.0"); gi.require_version("Pango", "1.0"); gi.require_version("PangoCairo", "1.0")
from gi.repository import Gtk, GLib, PangoCairo
ORBS = [
    (-28.0,   6.0, 56.0,  2.2,  3.6,  0.82, 0.28,  2.4, -0.6,  0.35),
    ( 44.0, -76.0, 34.0, -0.2, -1.35, 0.88, 0.66, -2.0,  1.8,  1.15),
    ( 66.0,  58.0, 22.0,  1.3,  0.25, 0.14, 0.74,  0.8, -2.4, -1.95),
]
LANG_HDR = {
    "en": ("Choose your primary language", "Select the language for your desktop environment and system menus."),
    "ru": ("Выберите основной язык", "Укажите язык рабочего стола, системных меню и приложений."),
    "de": ("Wählen Sie Ihre Hauptsprache", "Legen Sie die Sprache für Desktop-Umgebung und Systemmenüs fest."),
}
BRAND = [("S",(0.60,0.85,0.21)),("P",(0.60,0.85,0.21)),("O",(0.60,0.85,0.21)),("R",(0.60,0.85,0.21)),("E",(0.60,0.85,0.21)),(" ",(1,1,1)),("O",(0.97,0.98,0.99)),("S",(0.97,0.98,0.99))]
SUB_TEXT = "A minimalist, customizable Void Linux-based distribution crafted for effortless control."
GS, GE = SUB_TEXT.index("distribution"), SUB_TEXT.index("distribution") + len("distribution")
SPEEDS = [0.25, 0.5, 0.75, 1.0, 1.25, 1.5, 2.0, 3.0]
def _is_desktop_ready() -> bool:
    try:
        if "window id" not in subprocess.run(["xprop", "-root", "_NET_SUPPORTING_WM_CHECK"], capture_output=True, text=True, timeout=0.3).stdout: return False
        return subprocess.run(["pgrep", "-x", "xfdesktop"], capture_output=True, timeout=0.3).returncode == 0
    except Exception: return True
def _sub_markup(n: int, caret: bool, a: float = 1.0) -> str:
    al = max(1, int(max(0.0, min(1.0, a)) * 65535))
    s, c = SUB_TEXT[:n], (f'<span font="Sans 13" foreground="#9ad936" alpha="{al}">|</span>' if caret else "")
    return f'<span font="Sans 12.5" foreground="#94a3b8" alpha="{al}">{s[:GS]}</span><span font="Sans SemiBold 12.5" foreground="#9ad936" alpha="{al}">{s[GS:GE]}</span><span font="Sans 12.5" foreground="#94a3b8" alpha="{al}">{s[GE:]}</span>{c}'
def _next_markup(a: float) -> str:
    al = max(1, int(max(0.0, min(1.0, a)) * 65535))
    return f'<span font="Sans 12" foreground="#cbd5e1" alpha="{al}">Press </span><span font="Sans Bold 11" letter_spacing="2048" foreground="#9ad936" alpha="{al}">SPACE</span><span font="Sans 12" foreground="#cbd5e1" alpha="{al}"> to set up your workspace</span>'
def _bez(t, x0, y0, cx, cy, x2, y2):
    u = 1.0 - t
    return u*u*x0 + 2*u*t*cx + t*t*x2, u*u*y0 + 2*u*t*cy + t*t*y2
def draw_orb(cr, x: float, y: float, r: float, a: float, boost: float = 0.0):
    if a <= 0.005: return
    gr = r * (1.45 + 0.55 * boost); g = cairo.RadialGradient(x, y, r*0.7, x, y, gr)
    g.add_color_stop_rgba(0, 1.0, 1.0, 1.0, (0.20 + 0.28*boost)*a); g.add_color_stop_rgba(1, 1, 1, 1, 0)
    cr.set_source(g); cr.arc(x, y, gr, 0, math.tau); cr.fill()
    b = cairo.RadialGradient(x-r*0.12, y-r*0.12, r*0.05, x, y, r)
    b.add_color_stop_rgba(0, 0.72, 0.75, 0.80, a); b.add_color_stop_rgba(0.68, 0.88, 0.90, 0.94, a); b.add_color_stop_rgba(1, 1, 1, 1, a)
    cr.set_source(b); cr.arc(x, y, r, 0, math.tau); cr.fill()
class SporeIntroCanvas(Gtk.DrawingArea):
    def __init__(self, on_show_picker, on_hide_picker=None, on_confirm=None):
        super().__init__()
        self.set_hexpand(True); self.set_vexpand(True)
        self.on_show_picker, self.on_hide_picker, self.on_confirm = on_show_picker, on_hide_picker, on_confirm
        self.sim, self._last_real, self.speed, self.t_hud = 0.0, time.monotonic(), 1.0, -9.0
        self.t_ready, self.t_launch, self.t_morph, self.t_exit, self._checks, self.scene = None, None, None, None, 0, 0
        self.cur_lang, self.next_lang, self.t_lang = "en", "en", None
        self._b_layouts = [(lo, col, *lo.get_pixel_size()) for ch, col in BRAND for lo in [self.create_pango_layout("")] if not lo.set_markup(f'<span font="Sans Bold 46" letter_spacing="5120">{ch}</span>')]
        self._total_bw, self._bh = sum(i[2] for i in self._b_layouts), self._b_layouts[0][3]
        self._hdr_lo, self._hsub_lo, self._hud_lo = self.create_pango_layout(""), self.create_pango_layout(""), self.create_pango_layout("")
        self._hint_lo = self.create_pango_layout(""); self._hint_lo.set_markup('<span font="Sans Medium 11" letter_spacing="4096">PRESS SPACE</span>')
        self._next_lo = self.create_pango_layout(""); self._next_lo.set_markup(_next_markup(1.0)); self._next_w = self._next_lo.get_pixel_size()[0]
        self._sub_lo = self.create_pango_layout(""); self._sub_lo.set_markup(_sub_markup(len(SUB_TEXT), False, 1.0))
        self._full_sw, self._last_key, self._last_hdr, self._last_na = self._sub_lo.get_pixel_size()[0], None, None, None
        self.connect("draw", self._on_draw); GLib.timeout_add(16, self._tick)
    def set_lang(self, code: str):
        if code != self.next_lang: self.next_lang, self.t_lang = code, self.sim
    def change_speed(self, delta: int):
        idx = max(0, min(len(SPEEDS) - 1, SPEEDS.index(self.speed) + delta))
        self.speed, self.t_hud = SPEEDS[idx], time.monotonic()
        self._hud_lo.set_markup(f'<span font="Sans Bold 10" letter_spacing="2048" foreground="#9ad936">SPEED {self.speed:.2f}x</span>')
    def jump_scene(self, delta: int):
        self.scene = max(0, min(3, self.scene + delta))
        if self.t_ready is None: self.t_ready = self.sim - 3.1
        if self.scene == 0:
            self.t_ready, self.t_launch, self.t_morph, self.t_exit = self.sim - 1.0, None, None, None
            if self.on_hide_picker: self.on_hide_picker()
        elif self.scene == 1:
            self.t_launch, self.t_morph, self.t_exit = self.sim, None, None
            if self.on_hide_picker: self.on_hide_picker()
        elif self.scene == 2:
            self.t_launch, self.t_morph, self.t_exit = self.sim - 4.0, self.sim, None
            GLib.timeout_add(int(2450 / self.speed), lambda: (self.on_show_picker(), False)[1])
        elif self.scene == 3:
            self.t_launch, self.t_morph, self.t_exit = self.sim - 5.0, self.sim - 3.6, self.sim
            if self.on_confirm: GLib.timeout_add(int(1550 / self.speed), lambda: (self.on_confirm(), False)[1])
    def trigger_exit(self, on_done):
        self.on_confirm = on_done
        if self.t_exit is None:
            self.scene, self.t_exit = 3, self.sim; GLib.timeout_add(int(2150 / self.speed), lambda: (on_done(), False)[1])
    def on_space_down(self):
        if self.t_ready and self.t_launch is None and (self.sim - self.t_ready) >= 3.0: self.scene, self.t_launch = 1, self.sim; return
        if self.t_launch and (self.sim - self.t_launch) >= 3.75 and self.t_morph is None:
            self.scene, self.t_morph = 2, self.sim; GLib.timeout_add(int(2450 / self.speed), lambda: (self.on_show_picker(), False)[1])
    def on_space_up(self): pass
    def _tick(self):
        now = time.monotonic(); self.sim += (now - self._last_real) * self.speed; self._last_real = now
        if self.t_ready is None and self.get_mapped():
            self._checks += 1
            if _is_desktop_ready() or self._checks > 180: self.t_ready = self.sim
        self.queue_draw(); return True
    def _on_draw(self, _, cr):
        alloc = self.get_allocation(); w, h = float(alloc.width), float(alloc.height)
        cx, cy, now, dist = w / 2.0, h / 2.0 - 28.0, self.sim, math.hypot(w, h) * 0.9
        dt = (now - self.t_launch) if self.t_launch is not None else -1.0
        mt = (now - self.t_morph) if self.t_morph is not None else -1.0
        ep = min(1.0, (now - self.t_exit) / 1.55) if self.t_exit is not None else 0.0
        bg_a = 1.0 - min(1.0, max(0.0, (dt - 1.75) / 0.65)) * 0.72 if dt > 1.75 else 1.0
        cr.set_source_rgba(0, 0, 0, bg_a); cr.rectangle(0, 0, w, h); cr.fill()
        if self.t_ready is not None:
            dr = now - self.t_ready
            if mt >= 2.35:
                ome = 1.0 - (1.0 - min(1.0, (mt - 2.35) / 1.65)) ** 5
                for idx, (dx, dy, r, _, ea, rx, ry, ica, oca, oea) in enumerate(ORBS):
                    sx, sy = cx + dx + math.cos(ea) * dist, cy + dy + math.sin(ea) * dist
                    tx, ty = w * rx + math.cos(now * 0.8 + idx) * 12.0, h * ry + math.sin(now * 0.65 + idx) * 10.0
                    ox, oy = _bez(ome, sx, sy, (sx+tx)*0.5+math.cos(ica)*360.0, (sy+ty)*0.5+math.sin(ica)*360.0, tx, ty)
                    boost = math.sin(min(1.0, (now - self.t_exit) / 0.90) * math.pi) * 0.55 if self.t_exit is not None else 0.0
                    if ep > 0.0:
                        ft = min(1.0, max(0.0, (now - self.t_exit - 1.0) / 0.65)) ** 2.4
                        ox, oy = _bez(ft, ox, oy, ox + math.cos(oca)*dist*0.45, oy + math.sin(oca)*dist*0.45, ox + math.cos(oea)*dist, oy + math.sin(oea)*dist)
                    draw_orb(cr, ox, oy, r, (0.30 + 0.35 * boost) * ome, boost)
            if dt < 0.0 and dr >= 1.0:
                fade = min(1.0, (dr - 1.0) / 0.90); ease = 1.0 - (1.0 - fade) ** 3; br = 1.0 + 0.015 * math.sin((dr - 1.0) * 2.2)
                for dx, dy, r, *_ in ORBS: draw_orb(cr, cx + dx * br, cy + dy * br, r * (0.9 + 0.1 * ease), ease)
            elif 0.0 <= dt <= 0.80:
                t = (dt / 0.80) ** 2.4
                for dx, dy, r, ca, ea, *_ in ORBS:
                    x0, y0 = cx + dx, cy + dy; draw_orb(cr, *_bez(t, x0, y0, x0 + math.cos(ca)*dist*0.48, y0 + math.sin(ca)*dist*0.48, x0 + math.cos(ea)*dist, y0 + math.sin(ea)*dist), r, 1.0)
            if dr >= 3.0 and dt < 0.35:
                ha = min(1.0, (dr - 3.0)/0.75) * (1.0 if dt < 0 else max(0.0, 1.0 - dt/0.35)) * (0.62 + 0.33*(0.5 + 0.5*math.sin((dr - 3.0)*2.6)))
                cr.set_source_rgba(0.80, 0.84, 0.88, ha); cr.move_to(cx - self._hint_lo.get_pixel_size()[0]/2.0, h - 84.0); PangoCairo.show_layout(cr, self._hint_lo)
            intro_fade = 1.0 if mt < 0.0 else max(0.0, 1.0 - mt / 0.65)
            if dt >= 1.15 and intro_fade > 0.005:
                x = cx - self._total_bw / 2.0
                for i, (lo, (r, g, b), cw, ch) in enumerate(self._b_layouts):
                    cp = min(1.0, max(0.0, (dt - 1.15 - i * 0.055) / 0.32))
                    if cp > 0.01:
                        ce = 1.0 - (1.0 - cp) ** 4; cr.set_source_rgba(r, g, b, ce * intro_fade); cr.move_to(x, cy - ch - 8.0 + (1.0 - ce) * 14.0); PangoCairo.show_layout(cr, lo)
                    x += cw
            if dt >= 2.25 and intro_fade > 0.005:
                td, dur = dt - 2.25, 1.45; chars = min(len(SUB_TEXT), int((td / dur) * len(SUB_TEXT))); done = td - dur
                caret = (done < 0.0) or (done <= 2.0 and int(done * 3.2) % 2 == 0)
                k = (chars, caret, round(intro_fade, 2))
                if k != self._last_key: self._last_key = k; self._sub_lo.set_markup(_sub_markup(chars, caret, intro_fade))
                cr.move_to(cx - self._full_sw / 2.0, cy + 16.0); PangoCairo.show_layout(cr, self._sub_lo)
            if dt >= 3.75 and intro_fade > 0.005:
                na = round(min(1.0, (dt - 3.75) / 0.65) * (0.65 + 0.35 * (0.5 + 0.5 * math.sin((dt - 3.75) * 2.5))) * intro_fade, 2)
                if na != self._last_na: self._last_na = na; self._next_lo.set_markup(_next_markup(na))
                cr.move_to(cx - self._next_w / 2.0, h - 88.0); PangoCairo.show_layout(cr, self._next_lo)
            if mt >= 1.15:
                la = 1.0
                if self.t_lang is not None:
                    lt = now - self.t_lang
                    if lt < 0.20: la = 1.0 - lt / 0.20
                    elif lt < 0.40: self.cur_lang = self.next_lang; la = (lt - 0.20) / 0.20
                    else: self.t_lang = None
                ht, hs = LANG_HDR.get(self.cur_lang, LANG_HDR["en"])
                hp = min(1.0, (mt - 1.15) / 0.50); he = 1.0 - (1.0 - hp) ** 3
                n2 = min(len(hs), max(0, int(((mt - 1.65) / 0.70) * len(hs))))
                if (self.cur_lang, n2) != self._last_hdr:
                    self._last_hdr = (self.cur_lang, n2)
                    self._hdr_lo.set_markup(f'<span font="Sans SemiBold 22" letter_spacing="512">{ht}</span>')
                    self._hsub_lo.set_markup(f'<span font="Sans 11.5">{hs[:n2]}</span>')
                fa = la * (1.0 - ep)
                cr.set_source_rgba(0.97, 0.98, 0.99, he * fa); cr.move_to(-40.0 + 96.0 * he, 46.0); PangoCairo.show_layout(cr, self._hdr_lo)
                cr.set_source_rgba(0.58, 0.64, 0.72, fa); cr.move_to(56.0, 84.0); PangoCairo.show_layout(cr, self._hsub_lo)
        hud_a = max(0.0, 1.0 - (time.monotonic() - self.t_hud) / 1.8)
        if hud_a > 0.01:
            hw, hh = self._hud_lo.get_pixel_size(); cr.set_source_rgba(1, 1, 1, hud_a); cr.move_to(w - hw - 32.0, h - hh - 24.0); PangoCairo.show_layout(cr, self._hud_lo)
