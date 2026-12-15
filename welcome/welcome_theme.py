import math, time
import cairo, gi
gi.require_version("Gtk", "3.0"); gi.require_version("Pango", "1.0"); gi.require_version("PangoCairo", "1.0")
from gi.repository import Gtk, Gdk, GLib, PangoCairo
THEME_TXT = {
    "ru": ("Выберите тему оформления", "Нажмите на левую или правую половину экрана, чтобы выбрать стиль.", "Тёмная тема", "Светлая тема", "Продолжить"),
    "en": ("Choose your system theme", "Click the left or right side of the screen to select your style.", "Dark theme", "Light theme", "Continue"),
    "de": ("Systemdesign wählen", "Klicken Sie auf die linke oder rechte Bildschirmhälfte.", "Dunkles Design", "Helles Design", "Weiter"),
}
def _rrect(cr, x, y, w, h, r):
    cr.new_sub_path(); cr.arc(x+w-r, y+r, r, -math.pi/2, 0); cr.arc(x+w-r, y+h-r, r, 0, math.pi/2)
    cr.arc(x+r, y+h-r, r, math.pi/2, math.pi); cr.arc(x+r, y+r, r, math.pi, 3*math.pi/2); cr.close_path()
def _draw_scene(cr, side: str, w: float, h: float, a: float, lo):
    d = (side == "dark")
    g = cairo.LinearGradient(0, 0, 0, h)
    if d:
        g.add_color_stop_rgba(0.0, 0.14, 0.16, 0.22, a); g.add_color_stop_rgba(0.45, 0.28, 0.22, 0.24, a); g.add_color_stop_rgba(1.0, 0.06, 0.09, 0.08, a)
    else:
        g.add_color_stop_rgba(0.0, 0.62, 0.78, 0.94, a); g.add_color_stop_rgba(0.48, 0.85, 0.91, 0.97, a); g.add_color_stop_rgba(1.0, 0.10, 0.16, 0.11, a)
    cr.set_source(g); cr.rectangle(0, 0, w, h); cr.fill()
    cr.set_source_rgba(*(0.11, 0.12, 0.16, 0.9*a) if d else (0.36, 0.46, 0.56, 0.75*a))
    cr.move_to(0, h); cr.line_to(0, h*0.58); cr.line_to(w*0.24, h*0.44); cr.line_to(w*0.52, h*0.55); cr.line_to(w*0.76, h*0.30); cr.line_to(w, h*0.48); cr.line_to(w, h); cr.close_path(); cr.fill()
    cr.set_source_rgba(*(0.05, 0.08, 0.07, 0.96*a) if d else (0.08, 0.14, 0.10, 0.94*a))
    cr.move_to(0, h); cr.line_to(0, h*0.72); cr.line_to(w*0.35, h*0.65); cr.line_to(w*0.68, h*0.74); cr.line_to(w, h*0.66); cr.line_to(w, h); cr.close_path(); cr.fill()
    bar_bg = (0.09, 0.10, 0.13, 0.92*a) if d else (0.95, 0.96, 0.98, 0.92*a)
    pill_bg = (0.17, 0.19, 0.25, a) if d else (0.85, 0.88, 0.93, a)
    _rrect(cr, 14, 10, w - 28, 28, 9); cr.set_source_rgba(*bar_bg); cr.fill()
    for i in range(4):
        _rrect(cr, 24 + i*24, 15, 18, 18, 5); cr.set_source_rgba(*(0.55, 0.61, 0.96, a) if (d and i==0) else ((0.24, 0.51, 0.96, a) if (not d and i==0) else pill_bg)); cr.fill()
    _rrect(cr, w*0.5 - 64, 14, 128, 20, 7); cr.set_source_rgba(*pill_bg); cr.fill()
    lo.set_markup(f'<span font="Sans SemiBold 8.5" foreground="{"#e2e8f0" if d else "#1e293b"}" alpha="{max(1,int(a*65535))}">Fri, 11 Dec · 17:21</span>')
    cr.move_to(w*0.5 - lo.get_pixel_size()[0]/2, 18); PangoCairo.show_layout(cr, lo)
    # Одно единое окно приложения ровно по центру экрана
    fw, fh = w * 0.42, h * 0.46; fx, fy = w * 0.5 - fw * 0.5, h * 0.5 - fh * 0.5 - 12.0
    win_bg = (0.11, 0.12, 0.15, 0.97*a) if d else (0.97, 0.98, 0.99, 0.98*a)
    sub_bg = (0.15, 0.17, 0.21, a) if d else (0.90, 0.92, 0.95, a)
    acc = (0.55, 0.61, 0.96, a) if d else (0.24, 0.51, 0.96, a)
    _rrect(cr, fx, fy, fw, fh, 14); cr.set_source_rgba(*win_bg); cr.fill_preserve()
    cr.set_source_rgba(*(1,1,1,0.12*a) if d else (0,0,0,0.10*a)); cr.set_line_width(1.2); cr.stroke()
    _rrect(cr, fx, fy, fw, 32, 14); cr.set_source_rgba(*sub_bg); cr.fill()
    for i, col in enumerate(((0.93,0.35,0.35), (0.95,0.72,0.22), (0.35,0.78,0.45))):
        cr.set_source_rgba(*col, a); cr.arc(fx+fw-20-i*15, fy+16, 4.5, 0, math.tau); cr.fill()
    for i in range(6):
        _rrect(cr, fx+14, fy+46+i*26, 86, 15, 5); cr.set_source_rgba(*sub_bg); cr.fill()
    for r in range(3):
        for c in range(4):
            px, py = fx + 124 + c*(fw-148)/4, fy + 50 + r*66
            _rrect(cr, px, py, 40, 28, 6); cr.set_source_rgba(*acc); cr.fill()
            _rrect(cr, px+4, py+34, 32, 6, 3); cr.set_source_rgba(*sub_bg); cr.fill()
class SporeSplitThemeCanvas(Gtk.DrawingArea):
    def __init__(self, lang: str, on_pick):
        super().__init__()
        self.set_hexpand(True); self.set_vexpand(True)
        self.add_events(Gdk.EventMask.POINTER_MOTION_MASK | Gdk.EventMask.BUTTON_PRESS_MASK)
        self.on_pick, self._ht, self._hs, self._dl, self._ll, _ = on_pick, *THEME_TXT.get(lang, THEME_TXT["en"])
        self.hover, self.selected, self.split_x, self.t0, self.t_exit = None, None, 0.5, time.monotonic(), None
        self._hdr_lo, self._hsub_lo, self._lbl_lo = self.create_pango_layout(""), self.create_pango_layout(""), self.create_pango_layout("")
        self.connect("draw", self._on_draw); self.connect("motion-notify-event", self._on_move); self.connect("button-press-event", self._on_click)
        GLib.timeout_add(16, self._tick)
    def trigger_exit(self, on_done):
        if self.t_exit is None:
            self.t_exit = time.monotonic(); GLib.timeout_add(550, lambda: (on_done(), False)[1])
    def _on_move(self, _, e):
        w = max(1.0, float(self.get_allocation().width))
        self.hover = "dark" if e.x < w * self.split_x else "light"
    def _on_click(self, _, e):
        w = max(1.0, float(self.get_allocation().width))
        self.selected = "dark" if e.x < w * self.split_x else "light"
        self.on_pick(self.selected)

    def _tick(self):
        tgt = 0.56 if (self.selected == "dark" or (self.selected is None and self.hover == "dark")) else (0.44 if (self.selected == "light" or self.hover == "light") else 0.5)
        self.split_x += (tgt - self.split_x) * 0.14
        self.queue_draw(); return self.t_exit is None or (time.monotonic() - self.t_exit) < 0.75
    def _on_draw(self, _, cr):
        alloc = self.get_allocation(); w, h = float(alloc.width), float(alloc.height)
        if w < 10 or h < 10: return
        now = time.monotonic(); sx = w * self.split_x
        alpha = min(1.0, max(0.0, (now - self.t0 - 0.15) / 0.65)) * (1.0 - min(1.0, (now - self.t_exit) / 0.50) if self.t_exit is not None else 1.0)
        for side, rx, rw, title in (("dark", 0.0, sx, self._dl), ("light", sx, w - sx, self._ll)):
            cr.save(); cr.rectangle(rx, 0, rw, h); cr.clip()
            _draw_scene(cr, side, w, h, alpha, self._lbl_lo)
            dim = 0.34 if (self.selected and self.selected != side) else (0.16 if (not self.selected and self.hover and self.hover != side) else 0.0)
            if dim > 0.01: cr.set_source_rgba(0, 0, 0, dim * alpha); cr.rectangle(rx, 0, rw, h); cr.fill()
            al = max(1, int(alpha * 65535))
            dot = f'<span font="Sans 12" rise="2200" foreground="#9ad936" alpha="{al}">● </span>' if self.selected == side else ""
            self._lbl_lo.set_markup(f'{dot}<span font="Sans SemiBold 16" foreground="#f8fafc" alpha="{al}">{title}</span>')
            lw, _ = self._lbl_lo.get_pixel_size(); cx_s = (sx * 0.5) if side == "dark" else (sx + (w - sx) * 0.5)
            cr.move_to(cx_s - lw / 2.0, h - 124.0); PangoCairo.show_layout(cr, self._lbl_lo)
            cr.restore()
        cr.set_source_rgba(1, 1, 1, 0.28 * alpha); cr.set_line_width(1.5); cr.move_to(sx, 0); cr.line_to(sx, h); cr.stroke()
        al = max(1, int(alpha * 65535))
        self._hdr_lo.set_markup(f'<span font="Sans SemiBold 22" letter_spacing="512" foreground="#f8fafc" alpha="{al}">{self._ht}</span>')
        self._hsub_lo.set_markup(f'<span font="Sans 11.5" foreground="#cbd5e1" alpha="{al}">{self._hs}</span>')
        hw, _ = self._hdr_lo.get_pixel_size(); sw, _ = self._hsub_lo.get_pixel_size()
        bw = max(hw, sw) + 44.0; bx = w - bw - 34.0
        _rrect(cr, bx, 46.0, bw, 80.0, 14); cr.set_source_rgba(0.05, 0.06, 0.08, 0.82 * alpha); cr.fill()
        cr.move_to(w - hw - 56.0, 58.0); PangoCairo.show_layout(cr, self._hdr_lo)
        cr.move_to(w - sw - 56.0, 94.0); PangoCairo.show_layout(cr, self._hsub_lo)
def build_clean_theme_page(state: dict, on_next) -> Gtk.Overlay:
    lang = state.get("lang", "en"); _, _, _, _, cont_t = THEME_TXT.get(lang, THEME_TXT["en"])
    ov = Gtk.Overlay(); go_st = Gtk.Stack(transition_type=Gtk.StackTransitionType.CROSSFADE, transition_duration=280)
    go_st.set_halign(Gtk.Align.CENTER); go_st.set_valign(Gtk.Align.END); go_st.set_margin_bottom(44)
    go_st.set_size_request(288, 46); go_st.add_named(Gtk.Box(), "none")
    cv = SporeSplitThemeCanvas(lang, lambda k: (state.update({"theme": k}), go_st.set_visible_child_name("show")))
    b_go = Gtk.Button(label=cont_t, can_focus=False); b_go.get_style_context().add_class("cont-btn")
    b_go.connect("clicked", lambda *_: (go_st.set_visible_child_name("none"), cv.trigger_exit(on_next))); go_st.add_named(b_go, "show")
    ov.add(cv); ov.add_overlay(go_st); return ov
