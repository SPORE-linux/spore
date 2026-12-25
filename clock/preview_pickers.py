import math, gi
gi.require_version("Gtk", "3.0")
from gi.repository import Gtk, Gdk
import cairo

class PickerShowcase(Gtk.DrawingArea):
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
                self._apply(idx, ev.x, ev.y, x, y, w, h)
                return True
        return False

    def _motion(self, _w, ev):
        if self._drag:
            idx, x, y, w, h = self._drag
            self._apply(idx, ev.x, ev.y, x, y, w, h)
        return False

    def _apply(self, idx, mx, my, x, y, w, h):
        cx, cy = x + w * 0.5, y + h * 0.54
        if idx == 1:
            r = max(0.0, min(1.0, (mx - (x + 24)) / (w - 48)))
            if my < y + h * 0.68: self.h = int(round(r * 23))
            else: self.m = int(round((r * 55) / 5.0) * 5) % 60
        elif idx in (2, 3):
            ang = (math.atan2(my - cy, mx - cx) + math.pi * 0.5) % (2 * math.pi)
            tot = int(round((ang / (2 * math.pi)) * 288)) * 5 % 1440
            self.h, self.m = tot // 60, tot % 60
        elif idx == 4:
            self.h = (self.h + (1 if mx < cx else 0)) % 24
            self.m = (self.m + (5 if mx >= cx else 0)) % 60
        elif idx == 5:
            if mx < cx:
                col = int((mx - (x + 16)) / ((w * 0.5 - 22) / 6))
                row = int((my - (y + 68)) / ((h - 84) / 4))
                if 0 <= col < 6 and 0 <= row < 4: self.h = row * 6 + col
            else:
                col = int((mx - (cx + 6)) / ((w * 0.5 - 22) / 3))
                row = int((my - (y + 68)) / ((h - 84) / 4))
                if 0 <= col < 3 and 0 <= row < 4: self.m = (row * 3 + col) * 5
        self.queue_draw()

    def _rrect(self, cr, x, y, w, h, r):
        cr.new_sub_path()
        cr.arc(x+w-r, y+r, r, -1.5708, 0); cr.arc(x+w-r, y+h-r, r, 0, 1.5708)
        cr.arc(x+r, y+h-r, r, 1.5708, 3.1416); cr.arc(x+r, y+r, r, 3.1416, 4.7124); cr.close_path()

    def _draw(self, _w, cr):
        W, H = self.get_allocation().width, self.get_allocation().height
        cr.set_source_rgb(0.043, 0.047, 0.055); cr.rectangle(0, 0, W, H); cr.fill()
        cr.select_font_face("Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
        titles = ["1. ЛИНЕЙКА-НОНИУС", "2. ОРБИТАЛЬНАЯ ДУГА", "3. КОЛЕСО-ДЖОГ", "4. ПЕРЕКИДНОЕ ТАБЛО", "5. МАТРИЦА В 2 ТАПА"]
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
            ts = f"{self.h:02d}:{self.m:02d}"

            if i == 0:
                cr.set_font_size(28); e = cr.text_extents(ts); cr.set_source_rgb(1, 1, 1); cr.move_to(cx - e.width/2, y + 66); cr.show_text(ts)
                for ry, val, mx_v, col in [(y+96, self.h, 23, (0.65,0.45,1)), (y+128, self.m, 55, (0.98,0.72,0.28))]:
                    cr.set_source_rgba(1,1,1,0.12); cr.set_line_width(2); cr.move_to(x+24, ry); cr.line_to(x+cw-24, ry); cr.stroke()
                    kx = x + 24 + (min(mx_v, val)/mx_v)*(cw-48)
                    cr.set_source_rgb(*col); cr.arc(kx, ry, 5.5, 0, 6.283); cr.fill()
            elif i == 1:
                rad = min(cw, ch) * 0.30
                cr.set_source_rgba(1,1,1,0.08); cr.set_line_width(6); cr.arc(cx, cy+16, rad, math.pi, 0); cr.stroke()
                ang = math.pi + ((self.h*60+self.m)/1440.0)*math.pi
                cr.set_source_rgb(0.62,0.42,0.98); cr.arc(cx, cy+16, rad, math.pi, ang); cr.stroke()
                cr.set_source_rgb(1,1,1); cr.arc(cx+math.cos(ang)*rad, cy+16+math.sin(ang)*rad, 6, 0, 6.283); cr.fill()
                cr.set_font_size(24); e = cr.text_extents(ts); cr.move_to(cx-e.width/2, cy+14); cr.show_text(ts)
            elif i == 2:
                rad = min(cw, ch) * 0.31
                for k in range(36):
                    a = (k/36.0)*6.283; cr.set_source_rgba(1,1,1,0.22); cr.set_line_width(1.2)
                    cr.move_to(cx+math.cos(a)*(rad-7), cy+math.sin(a)*(rad-7)); cr.line_to(cx+math.cos(a)*rad, cy+math.sin(a)*rad); cr.stroke()
                ang = -math.pi*0.5 + ((self.h*60+self.m)/1440.0)*6.283
                cr.set_source_rgb(0.65,0.48,1); cr.arc(cx+math.cos(ang)*(rad-16), cy+math.sin(ang)*(rad-16), 5, 0, 6.283); cr.fill()
                cr.set_font_size(22); e = cr.text_extents(ts); cr.set_source_rgb(1,1,1); cr.move_to(cx-e.width/2, cy+7); cr.show_text(ts)
            elif i == 3:
                for dx, v in [(-46, f"{self.h:02d}"), (6, f"{self.m:02d}")]:
                    self._rrect(cr, cx+dx, cy-32, 42, 56, 8); cr.set_source_rgb(0.11,0.12,0.16); cr.fill()
                    cr.set_font_size(24); cr.set_source_rgb(1,1,1); cr.move_to(cx+dx+7, cy+4); cr.show_text(v)
                    cr.set_source_rgba(0,0,0,0.65); cr.set_line_width(1.5); cr.move_to(cx+dx, cy-4); cr.line_to(cx+dx+42, cy-4); cr.stroke()
            elif i == 4:
                cr.set_font_size(18); cr.set_source_rgb(1,1,1); cr.move_to(x+14, y+48); cr.show_text(ts)
                cr.set_font_size(8.5)
                for h_i in range(24):
                    bx = x+16+(h_i%6)*((cw*0.5-22)/6); by = y+68+(h_i//6)*((ch-84)/4)
                    cr.set_source_rgb(0.55,0.36,0.96) if h_i==self.h else cr.set_source_rgba(1,1,1,0.06)
                    self._rrect(cr, bx, by, 18, 16, 4); cr.fill()
                    cr.set_source_rgb(1,1,1); cr.move_to(bx+3, by+11); cr.show_text(f"{h_i:02d}")
                for m_i in range(12):
                    bx = cx+6+(m_i%3)*((cw*0.5-22)/3); by = y+68+(m_i//3)*((ch-84)/4)
                    cr.set_source_rgb(0.95,0.65,0.22) if m_i*5==self.m else cr.set_source_rgba(1,1,1,0.06)
                    self._rrect(cr, bx, by, 22, 16, 4); cr.fill()
                    cr.set_source_rgb(1,1,1); cr.move_to(bx+4, by+11); cr.show_text(f"{m_i*5:02d}")

win = Gtk.Window(title="SPORE OS — Витрина 5 пикеров времени")
win.connect("destroy", Gtk.main_quit)
win.add(PickerShowcase()); win.show_all(); Gtk.main()
