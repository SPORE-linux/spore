import math, gi
gi.require_version("Gtk", "3.0")
from gi.repository import Gtk, Gdk
import cairo

class TapeShowcase(Gtk.DrawingArea):
    def __init__(self):
        super().__init__()
        self.set_size_request(940, 500)
        self.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.BUTTON_RELEASE_MASK |
                        Gdk.EventMask.POINTER_MOTION_MASK | Gdk.EventMask.SCROLL_MASK)
        self.connect("draw", self._draw)
        self.connect("scroll-event", self._scroll)
        self.connect("button-press-event", self._press)
        self.connect("button-release-event", lambda _w, _e: setattr(self, "_drag", None))
        self.connect("motion-notify-event", self._motion)
        self.h, self.m = 8, 30
        self._drag = None
        self._boxes = []

    def _scroll(self, _w, ev):
        d = -1 if ev.direction == Gdk.ScrollDirection.UP else 1
        if ev.state & Gdk.ModifierType.SHIFT_MASK: self.m = (self.m + d * 5) % 60
        else: self.h = (self.h + d) % 24
        self.queue_draw(); return True

    def _press(self, _w, ev):
        for idx, x, y, w, h in self._boxes:
            if x <= ev.x <= x + w and y <= ev.y <= y + h:
                self._drag = (idx, ev.x, ev.y, self.h, self.m, x, y, w, h)
                return True
        return False

    def _motion(self, _w, ev):
        if self._drag:
            idx, x0, y0, h0, m0, x, y, w, h = self._drag
            dx = ev.x - x0
            if idx == 3:
                tot0 = h0 * 60 + m0
                tot = (tot0 - int(round(dx / 12.0)) * 15) % 1440
                self.h, self.m = tot // 60, tot % 60
            else:
                if y0 < y + h * 0.56:
                    self.h = (h0 - int(round(dx / 26.0))) % 24
                else:
                    self.m = (m0 - int(round(dx / 26.0)) * 5) % 60
            self.queue_draw()
        return False

    def _rrect(self, cr, x, y, w, h, r):
        cr.new_sub_path()
        cr.arc(x+w-r, y+r, r, -1.5708, 0); cr.arc(x+w-r, y+h-r, r, 0, 1.5708)
        cr.arc(x+r, y+h-r, r, 1.5708, 3.1416); cr.arc(x+r, y+r, r, 3.1416, 4.7124); cr.close_path()

    def _draw(self, _w, cr):
        W, H = self.get_allocation().width, self.get_allocation().height
        cr.set_source_rgb(0.043, 0.047, 0.055); cr.rectangle(0, 0, W, H); cr.fill()
        cr.select_font_face("Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
        titles = [
            "1. ЛАЗЕРНЫЙ ВИДОИСКАТЕЛЬ",
            "2. ДУГОВАЯ ШКАЛА-РАДИО",
            "3. ЕДИНАЯ ПАНОРАМА 24Ч",
            "4. ПЕРФОРАЦИЯ + НОНИУС",
            "5. 3D-ЦИЛИНДР (COVERFLOW)"
        ]
        self._boxes = []
        cw, ch = (W - 64) / 3.0, (H - 48) / 2.0
        for i in range(5):
            r, c = divmod(i, 3)
            x, y = 16 + c * (cw + 16), 16 + r * (ch + 16)
            self._boxes.append((i + 1, x, y, cw, ch))
            self._rrect(cr, x, y, cw, ch, 14)
            cr.set_source_rgb(0.072, 0.078, 0.098); cr.fill_preserve()
            cr.set_source_rgba(1, 1, 1, 0.08); cr.set_line_width(1); cr.stroke()
            cr.set_font_size(10); cr.set_source_rgb(0.65, 0.52, 1.0); cr.move_to(x + 14, y + 22); cr.show_text(titles[i])
            cx, cy = x + cw * 0.5, y + ch * 0.56

            cr.save(); self._rrect(cr, x+10, y+30, cw-20, ch-40, 10); cr.clip()

            if i == 0:
                for val, mod, step, ry in [(self.h, 24, 1, cy-24), (self.m, 60, 5, cy+30)]:
                    self._rrect(cr, x+16, ry-20, cw-32, 40, 9); cr.set_source_rgba(1,1,1,0.035); cr.fill()
                    for off in (-2, -1, 0, 1, 2):
                        v = (val + off * step) % mod; tx = cx + off * 48
                        cr.set_font_size(20 if off == 0 else 13)
                        cr.set_source_rgb(1, 1, 1) if off == 0 else cr.set_source_rgba(0.55, 0.60, 0.70, 0.45)
                        s = f"{v:02d}"; e = cr.text_extents(s); cr.move_to(tx - e.width/2, ry + 7); cr.show_text(s)
                    self._rrect(cr, cx-22, ry-18, 44, 36, 8)
                    cr.set_source_rgba(0.55, 0.36, 0.96, 0.16); cr.fill_preserve()
                    cr.set_source_rgba(0.65, 0.48, 1.0, 0.65); cr.set_line_width(1.2); cr.stroke()

            elif i == 1:
                for val, mod, step, ry, col in [(self.h, 24, 1, cy-18, (0.65,0.48,1)), (self.m, 60, 5, cy+38, (0.98,0.72,0.28))]:
                    for off in (-3, -2, -1, 0, 1, 2, 3):
                        v = (val + off * step) % mod; tx = cx + off * 38
                        arc_y = ry + (off * off) * 2.6
                        al = max(0.15, 1.0 - abs(off) * 0.26)
                        cr.set_font_size(19 if off == 0 else 12)
                        cr.set_source_rgba(1, 1, 1, al) if off == 0 else cr.set_source_rgba(0.6, 0.65, 0.75, al * 0.7)
                        s = f"{v:02d}"; e = cr.text_extents(s); cr.move_to(tx - e.width/2, arc_y); cr.show_text(s)
                    cr.set_source_rgb(*col); cr.arc(cx, ry - 20, 3.0, 0, 6.283); cr.fill()

            elif i == 2:
                tot = self.h * 60 + self.m
                for off in (-2, -1, 0, 1, 2):
                    tv = (tot + off * 15) % 1440; tx = cx + off * 66
                    self._rrect(cr, tx-28, cy-26, 56, 54, 10)
                    cr.set_source_rgba(0.55, 0.36, 0.96, 0.22 if off == 0 else 0.04); cr.fill_preserve()
                    cr.set_source_rgba(0.65, 0.48, 1.0, 0.8 if off == 0 else 0.08); cr.set_line_width(1.2); cr.stroke()
                    s = f"{tv//60:02d}:{tv%60:02d}"; cr.set_font_size(14 if off == 0 else 11)
                    cr.set_source_rgb(1, 1, 1) if off == 0 else cr.set_source_rgba(0.6, 0.65, 0.75, 0.5)
                    e = cr.text_extents(s); cr.move_to(tx - e.width/2, cy + 5); cr.show_text(s)

            elif i == 3:
                for val, mod, step, ry, is_h in [(self.h, 24, 1, cy-24, True), (self.m, 60, 5, cy+30, False)]:
                    for k in range(-12, 13):
                        kx = cx + k * 11
                        cr.set_source_rgba(1, 1, 1, 0.35 if k % 4 == 0 else 0.12)
                        cr.move_to(kx, ry - 18); cr.line_to(kx, ry - 13); cr.stroke()
                    for off in (-2, -1, 0, 1, 2):
                        v = (val + off * step) % mod; tx = cx + off * 44
                        cr.set_font_size(19 if off == 0 else 12)
                        if off == 0: cr.set_source_rgb(0.98, 0.74, 0.30) if (is_h and 6 <= v <= 10) else cr.set_source_rgb(1, 1, 1)
                        else: cr.set_source_rgba(0.55, 0.60, 0.70, 0.4)
                        s = f"{v:02d}"; e = cr.text_extents(s); cr.move_to(tx - e.width/2, ry + 8); cr.show_text(s)
                    cr.set_source_rgb(0.55, 0.36, 0.96); cr.move_to(cx, ry - 22); cr.line_to(cx, ry + 18); cr.stroke()

            elif i == 4:
                for val, mod, step, ry in [(self.h, 24, 1, cy-24), (self.m, 60, 5, cy+30)]:
                    for off in (-3, -2, -1, 0, 1, 2, 3):
                        v = (val + off * step) % mod
                        tx = cx + math.sin(off * 0.48) * 92
                        sc = math.cos(off * 0.48)
                        if sc < 0.2: continue
                        cr.set_font_size(22 * sc)
                        cr.set_source_rgba(1, 1, 1, sc ** 1.5) if off == 0 else cr.set_source_rgba(0.6, 0.65, 0.75, (sc ** 2) * 0.6)
                        s = f"{v:02d}"; e = cr.text_extents(s); cr.move_to(tx - e.width/2, ry + 7 * sc); cr.show_text(s)

            cr.restore()

win = Gtk.Window(title="SPORE OS — 5 вариаций Киноленты")
win.connect("destroy", Gtk.main_quit)
win.add(TapeShowcase()); win.show_all(); Gtk.main()
