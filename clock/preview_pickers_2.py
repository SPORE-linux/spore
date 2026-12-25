import math, gi
gi.require_version("Gtk", "3.0")
from gi.repository import Gtk, Gdk
import cairo

class PickerShowcase2(Gtk.DrawingArea):
    def __init__(self):
        super().__init__()
        self.set_size_request(920, 480)
        self.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.BUTTON_RELEASE_MASK |
                        Gdk.EventMask.POINTER_MOTION_MASK | Gdk.EventMask.SCROLL_MASK)
        self.connect("draw", self._draw)
        self.connect("scroll-event", self._scroll)
        self.connect("button-press-event", self._press)
        self.connect("button-release-event", lambda _w, _e: setattr(self, "_drag", None))
        self.connect("motion-notify-event", self._motion)
        self.h, self.m = 8, 30
        self._drag = None
        self._rad_step = "h"
        self._boxes = []

    def _scroll(self, _w, ev):
        d = -1 if ev.direction == Gdk.ScrollDirection.UP else 1
        if ev.state & Gdk.ModifierType.SHIFT_MASK: self.m = (self.m + d * 5) % 60
        else: self.h = (self.h + d) % 24
        self.queue_draw(); return True

    def _press(self, _w, ev):
        for idx, x, y, w, h in self._boxes:
            if x <= ev.x <= x + w and y <= ev.y <= y + h:
                self._drag = (idx, x, y, w, h)
                self._apply(idx, ev.x, ev.y, x, y, w, h, True)
                return True
        return False

    def _motion(self, _w, ev):
        if self._drag:
            idx, x, y, w, h = self._drag
            self._apply(idx, ev.x, ev.y, x, y, w, h, False)
        return False

    def _apply(self, idx, mx, my, x, y, w, h, is_click):
        cx, cy = x + w * 0.5, y + h * 0.56
        if idx == 6:
            rx = max(0.0, min(1.0, (mx - (x + 22)) / (w - 44)))
            ry = max(0.0, min(1.0, (my - (y + 62)) / (h - 80)))
            self.h = int(round(rx * 23))
            self.m = int(round((ry * 55) / 5.0) * 5) % 60
        elif idx == 7:
            rx = max(0.0, min(1.0, (mx - (x + 18)) / (w - 36)))
            if my < cy + 6: self.h = int(round(rx * 23))
            else: self.m = int(round((rx * 55) / 5.0) * 5) % 60
        elif idx == 8:
            dist = math.hypot(mx - cx, my - (cy + 4))
            ang = (math.atan2(my - (cy + 4), mx - cx) + math.pi * 0.5) % (2 * math.pi)
            if dist > 44: self.h = int(round((ang / (2 * math.pi)) * 24)) % 24
            else: self.m = int(round((ang / (2 * math.pi)) * 12) * 5) % 60
        elif idx == 9:
            ang = (math.atan2(my - (cy + 6), mx - cx) + math.pi * 0.5) % (2 * math.pi)
            if self._rad_step == "h":
                dist = math.hypot(mx - cx, my - (cy + 6))
                v = int(round((ang / (2 * math.pi)) * 12)) % 12
                self.h = v if dist > 40 else (v + 12) % 24
                if is_click: self._rad_step = "m"
            else:
                self.m = int(round((ang / (2 * math.pi)) * 12) * 5) % 60
                if is_click: self._rad_step = "h"
        elif idx == 10:
            ry = 1.0 - max(0.0, min(1.0, (my - (y + 66)) / (h - 84)))
            if mx < cx: self.h = int(round(ry * 23))
            else: self.m = int(round((ry * 55) / 5.0) * 5) % 60
        self.queue_draw()

    def _rrect(self, cr, x, y, w, h, r):
        cr.new_sub_path()
        cr.arc(x+w-r, y+r, r, -1.5708, 0); cr.arc(x+w-r, y+h-r, r, 0, 1.5708)
        cr.arc(x+r, y+h-r, r, 1.5708, 3.1416); cr.arc(x+r, y+r, r, 3.1416, 4.7124); cr.close_path()

    def _draw(self, _w, cr):
        W, H = self.get_allocation().width, self.get_allocation().height
        cr.set_source_rgb(0.043, 0.047, 0.055); cr.rectangle(0, 0, W, H); cr.fill()
        cr.select_font_face("Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
        titles = ["6. XY-ТРЕКПАД (KAOSS)", "7. КИНОЛЕНТА-РУЛЕТКА", "8. ДВОЙНАЯ ОРБИТА", "9. РАДИАЛЬНЫЙ (2 ШАГА)", "10. СТУДИЙНЫЕ ФЕЙДЕРЫ"]
        self._boxes = []
        cw, ch = (W - 64) / 3.0, (H - 48) / 2.0
        for i in range(5):
            r, c = divmod(i, 3)
            x, y = 16 + c * (cw + 16), 16 + r * (ch + 16)
            self._boxes.append((i + 6, x, y, cw, ch))
            self._rrect(cr, x, y, cw, ch, 14)
            cr.set_source_rgb(0.072, 0.078, 0.098); cr.fill_preserve()
            cr.set_source_rgba(1, 1, 1, 0.08); cr.set_line_width(1); cr.stroke()
            cr.set_font_size(10); cr.set_source_rgb(0.65, 0.52, 1.0); cr.move_to(x + 14, y + 22); cr.show_text(titles[i])
            cx, cy = x + cw * 0.5, y + ch * 0.56
            ts = f"{self.h:02d}:{self.m:02d}"

            if i == 0:
                cr.set_font_size(20); cr.set_source_rgb(1,1,1); cr.move_to(x+14, y+48); cr.show_text(ts)
                px0, py0, pw, ph = x+22, y+62, cw-44, ch-80
                self._rrect(cr, px0, py0, pw, ph, 10); cr.set_source_rgba(1,1,1,0.04); cr.fill()
                kx = px0 + (self.h/23.0)*pw; ky = py0 + (min(55,self.m)/55.0)*ph
                cr.set_source_rgba(0.55,0.36,0.96,0.35); cr.set_line_width(1)
                cr.move_to(kx, py0); cr.line_to(kx, py0+ph); cr.move_to(px0, ky); cr.line_to(px0+pw, ky); cr.stroke()
                cr.set_source_rgb(0.98,0.72,0.28); cr.arc(kx, ky, 6, 0, 6.283); cr.fill()
            elif i == 1:
                for row_i, (val, mod, step, ry) in enumerate([(self.h, 24, 1, cy-24), (self.m, 60, 5, cy+26)]):
                    self._rrect(cr, x+18, ry-18, cw-36, 36, 8); cr.set_source_rgba(1,1,1,0.04); cr.fill()
                    for off in (-2, -1, 0, 1, 2):
                        v = (val + off * step) % mod
                        tx = cx + off * 46
                        cr.set_font_size(18 if off==0 else 12)
                        cr.set_source_rgb(1,1,1) if off==0 else cr.set_source_rgba(0.5,0.55,0.65,0.5)
                        cr.move_to(tx-10, ry+6); cr.show_text(f"{v:02d}")
                    cr.set_source_rgba(0.55,0.36,0.96,0.5); cr.set_line_width(1.5); cr.move_to(cx, ry-18); cr.line_to(cx, ry+18); cr.stroke()
            elif i == 2:
                for rad, frac, col in [(58, self.h/24.0, (0.58,0.38,0.98)), (38, self.m/60.0, (0.98,0.72,0.28))]:
                    cr.set_source_rgba(1,1,1,0.08); cr.set_line_width(5); cr.arc(cx, cy+4, rad, 0, 6.283); cr.stroke()
                    cr.set_source_rgb(*col); cr.arc(cx, cy+4, rad, -math.pi/2, -math.pi/2 + frac*6.283); cr.stroke()
                cr.set_font_size(16); e = cr.text_extents(ts); cr.set_source_rgb(1,1,1); cr.move_to(cx-e.width/2, cy+10); cr.show_text(ts)
            elif i == 3:
                cr.set_font_size(16); cr.set_source_rgb(1,1,1); cr.move_to(x+14, y+46); cr.show_text(f"{ts} ({'ЧАСЫ' if self._rad_step=='h' else 'МИН'})")
                rad = 54
                cr.set_source_rgba(1,1,1,0.06); cr.arc(cx, cy+8, rad, 0, 6.283); cr.fill()
                ang = -math.pi/2 + ((self.h%12)/12.0 if self._rad_step=='h' else self.m/60.0)*6.283
                r_arm = rad - 12 if (self._rad_step=='m' or self.h<12) else rad - 28
                cr.set_source_rgb(0.55,0.36,0.96); cr.set_line_width(2); cr.move_to(cx, cy+8); cr.line_to(cx+math.cos(ang)*r_arm, cy+8+math.sin(ang)*r_arm); cr.stroke()
                cr.arc(cx+math.cos(ang)*r_arm, cy+8+math.sin(ang)*r_arm, 7, 0, 6.283); cr.fill()
            elif i == 4:
                cr.set_font_size(20); cr.set_source_rgb(1,1,1); cr.move_to(x+14, y+48); cr.show_text(ts)
                fh = ch - 84
                for dx, ratio, col in [(-36, self.h/23.0, (0.58,0.38,0.98)), (20, min(55,self.m)/55.0, (0.98,0.72,0.28))]:
                    fx, fy = cx + dx, y + 66
                    self._rrect(cr, fx, fy, 16, fh, 8); cr.set_source_rgba(1,1,1,0.06); cr.fill()
                    fill_h = max(16, ratio * fh)
                    self._rrect(cr, fx, fy + fh - fill_h, 16, fill_h, 8); cr.set_source_rgb(*col); cr.fill()

win = Gtk.Window(title="SPORE OS — Витрина концептов №6–10")
win.connect("destroy", Gtk.main_quit)
win.add(PickerShowcase2()); win.show_all(); Gtk.main()
