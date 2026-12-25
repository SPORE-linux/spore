#!/usr/bin/env python3
import math
from pathlib import Path
import cairo
import gi
gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
gi.require_version("GdkPixbuf", "2.0")
from gi.repository import Gtk, Gdk, GLib, GdkPixbuf
from logger import log, profile_draw
STAGE_NAMES = {
    "ru": ["Разметка", "Система", "Настройка", "Драйверы", "Загрузчик", "Готово"],
    "en": ["Partition", "System", "Configure", "Drivers", "Bootloader", "Done"],
    "de": ["Partition", "System", "Konfig.", "Treiber", "Bootloader", "Fertig"],
}
PROMO_CARDS = {
    "ru": [
        ("SPORE OS • Альфа-версия", "0.0.3 Alpha • В активной разработке", "Это ранняя альфа-версия. Разработчик rusl0n активно работает над новыми функциями и улучшением системы."),
        ("Молниеносный Void Linux", "Чистая скорость на базе runit", "Система загружается за считанные секунды и потребляет минимум оперативной памяти."),
        ("Собственная панель и приложения", "Календарь, Часы и системные виджеты", "Фирменная верхняя панель SPORE с быстрыми виджетами и нативными приложениями в едином стиле."),
    ],
    "en": [
        ("SPORE OS • Alpha Release", "0.0.3 Alpha • Actively developed", "This is an early alpha release. Developer rusl0n is actively working on new features and system improvements."),
        ("Lightning-Fast Void Linux", "Pure speed powered by runit", "Boots in seconds and runs effortlessly with minimal memory footprint."),
        ("Custom Panel & Native Apps", "Calendar, Clock & system widgets", "Signature SPORE top bar with quick widgets and built-in native apps in a unified dark style."),
    ],
    "de": [
        ("SPORE OS • Alpha-Version", "0.0.3 Alpha • Aktive Entwicklung", "Dies ist eine frühe Alpha-Version. Entwickler rusl0n arbeitet aktiv an neuen Funktionen und Verbesserungen."),
        ("Blitzschnelles Void Linux", "Reine Geschwindigkeit mit runit", "Startet in wenigen Sekunden und läuft flüssig mit minimalem Speicherverbrauch."),
        ("Eigene Leiste & native Apps", "Kalender, Uhr & System-Widgets", "Die SPORE-Leiste mit Schnell-Widgets und nativen Anwendungen in einem einheitlichen dunklen Design."),
    ],
}
def _load_slide_images() -> list:
    pixbufs = []
    for d in (Path("/opt/spore/oobe/assets/slides"), Path("/home/rusl0n/spore/slides")):
        if d.is_dir():
            for f in sorted(d.iterdir()):
                if f.suffix.lower() in (".png", ".jpg", ".jpeg", ".webp"):
                    try:
                        raw = GdkPixbuf.Pixbuf.new_from_file(str(f))
                        ow, oh = raw.get_width(), raw.get_height()
                        scale = min(520.0 / ow, 320.0 / oh)
                        nw, nh = max(1, int(ow * scale)), max(1, int(oh * scale))
                        scaled = raw.scale_simple(nw, nh, GdkPixbuf.InterpType.BILINEAR)
                        canvas = GdkPixbuf.Pixbuf.new(GdkPixbuf.Colorspace.RGB, True, 8, 520, 320)
                        canvas.fill(0x10141bff)
                        scaled.copy_area(0, 0, nw, nh, canvas, (520 - nw) // 2, (320 - nh) // 2)
                        pixbufs.append(Gdk.cairo_surface_create_from_pixbuf(canvas, 1, None))
                    except Exception:
                        pass
    return pixbufs[:3]
class RiftInstallView(Gtk.Box):
    def __init__(self, state: dict, on_action_cb):
        super().__init__(orientation=Gtk.Orientation.VERTICAL)
        self.set_hexpand(True)
        self.set_vexpand(True)
        self.state = state
        self.on_action_cb = on_action_cb
        self._pixbufs = _load_slide_images()
        self._prev_idx = 0
        self._slide_idx = 0
        self._fade = 1.0
        self._stage_idx = 0
        self._pct = 0.0
        self._target_pct = 0.0
        self._status_txt = ""
        self._active = False
        self._done = False
        self._has_error = False
        top_bar = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=14)
        logo_da = Gtk.DrawingArea()
        logo_da.set_size_request(36, 36)
        logo_da.connect("draw", self._draw_mini_logo)
        lbl_brand = Gtk.Label()
        lbl_brand.set_markup("<span weight='bold' foreground='#f1f5f9'>SPORE OS</span>")
        top_bar.pack_start(logo_da, False, False, 0)
        top_bar.pack_start(lbl_brand, False, False, 0)
        self.stages_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        self.stages_box.set_halign(Gtk.Align.END)
        self.stages_box.set_valign(Gtk.Align.CENTER)
        top_bar.pack_end(self.stages_box, True, True, 0)
        self.pack_start(top_bar, False, False, 0)
        center = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=48)
        center.set_halign(Gtk.Align.CENTER)
        center.set_valign(Gtk.Align.CENTER)
        eb = Gtk.EventBox()
        eb.connect("button-press-event", lambda _w, _e: self._next_slide())
        card = Gtk.Box()
        card.set_size_request(520, 320)
        card.get_style_context().add_class("install-card-flat")
        self.card_da = Gtk.DrawingArea()
        self.card_da.set_size_request(520, 320)
        self.card_da.connect("draw", self._draw_slide_card)
        card.add(self.card_da)
        eb.add(card)
        center.pack_start(eb, False, False, 0)
        self.right_box = Gtk.Box()
        self.right_box.set_size_request(360, 230)
        self.right_box.set_valign(Gtk.Align.CENTER)
        right = Gtk.Fixed()
        right.set_size_request(360, 230)
        self.right_box.pack_start(right, False, False, 0)
        hdr_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        hdr_row.set_size_request(360, 24)
        self.spinner = Gtk.Spinner()
        self.spinner.set_size_request(20, 20)
        self.spinner.set_valign(Gtk.Align.CENTER)
        self.lbl_status_hdr = Gtk.Label(xalign=0)
        self.lbl_status_hdr.get_style_context().add_class("step-eyebrow")
        hdr_row.pack_start(self.spinner, False, False, 0)
        hdr_row.pack_start(self.lbl_status_hdr, True, True, 0)
        right.put(hdr_row, 0, 0)
        self.lbl_feat_title = Gtk.Label(xalign=0, yalign=0)
        self.lbl_feat_title.set_size_request(360, 62)
        self.lbl_feat_title.set_line_wrap(True)
        self.lbl_feat_title.set_max_width_chars(24)
        self.lbl_feat_title.get_style_context().add_class("inst-heading")
        right.put(self.lbl_feat_title, 0, 34)
        self.lbl_feat_desc = Gtk.Label(xalign=0, yalign=0)
        self.lbl_feat_desc.set_size_request(360, 74)
        self.lbl_feat_desc.set_line_wrap(True)
        self.lbl_feat_desc.set_max_width_chars(40)
        self.lbl_feat_desc.get_style_context().add_class("step-desc")
        right.put(self.lbl_feat_desc, 0, 102)
        self.btn_done = Gtk.Button()
        self.btn_done.set_size_request(230, 44)
        self.btn_done.get_style_context().add_class("btn-lime")
        self.btn_done.set_no_show_all(True)
        self.btn_done.connect("clicked", lambda _b: self.on_action_cb(self._has_error))
        right.put(self.btn_done, 0, 182)
        center.pack_start(self.right_box, False, False, 0)
        self.pack_start(center, True, True, 0)
        bot_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        self.lbl_bot_status = Gtk.Label(xalign=0)
        self.lbl_bot_status.get_style_context().add_class("step-desc")
        self.bot_bar_da = Gtk.DrawingArea()
        self.bot_bar_da.set_size_request(-1, 6)
        self.bot_bar_da.connect("draw", self._draw_bottom_bar)
        bot_box.pack_start(self.lbl_bot_status, False, False, 0)
        bot_box.pack_start(self.bot_bar_da, False, False, 0)
        self.pack_end(bot_box, False, False, 0)
        GLib.timeout_add(33, self._tick)
    def _draw_mini_logo(self, _da, cr: cairo.Context):
        for x, y, r in ((12.0, 18.0, 7.5), (23.0, 8.5, 4.4), (26.0, 25.0, 3.0)):
            g = cairo.RadialGradient(x - r * 0.2, y - r * 0.2, r * 0.1, x, y, r)
            g.add_color_stop_rgb(0.0, 1.0, 1.0, 1.0)
            g.add_color_stop_rgb(1.0, 0.80, 0.86, 0.96)
            cr.set_source(g)
            cr.arc(x, y, r, 0, math.tau)
            cr.fill()
        return False
    def _render_single_slide(self, cr: cairo.Context, w: float, h: float, idx: int, alpha: float):
        if alpha <= 0.005:
            return
        cr.save()
        lang = self.state.get("lang", "ru")
        cards = PROMO_CARDS.get(lang, PROMO_CARDS["en"])
        _title, slogan, _desc = cards[idx % len(cards)]
        if self._pixbufs:
            pb = self._pixbufs[idx % len(self._pixbufs)]
            cr.set_source_surface(pb, 0, 0)
            cr.paint_with_alpha(alpha)
            
        else:
            palettes = [
                ((0.08, 0.11, 0.16), (0.43, 0.79, 0.29)),
                ((0.10, 0.09, 0.18), (0.54, 0.46, 0.92)),
                ((0.07, 0.13, 0.17), (0.30, 0.68, 0.84)),
            ]
            c1, c2 = palettes[idx % len(palettes)]
            bg = cairo.LinearGradient(0, 0, w, h)
            bg.add_color_stop_rgba(0.0, *c1, alpha)
            bg.add_color_stop_rgba(1.0, c1[0] * 1.3, c1[1] * 1.3, c1[2] * 1.4, alpha)
            cr.set_source(bg)
            cr.paint()
            glow = cairo.RadialGradient(w * 0.5, h * 0.42, 10.0, w * 0.5, h * 0.42, w * 0.55)
            glow.add_color_stop_rgba(0.0, *c2, 0.26 * alpha)
            glow.add_color_stop_rgba(1.0, *c1, 0.0)
            cr.set_source(glow)
            cr.paint()
            cx, cy = w * 0.5, h * 0.42
            for dx, dy, rad in ((-14.0, 4.0, 22.0), (18.0, -22.0, 13.0), (26.0, 22.0, 9.0)):
                g = cairo.RadialGradient(cx + dx - rad * 0.2, cy + dy - rad * 0.2, rad * 0.1, cx + dx, cy + dy, rad)
                g.add_color_stop_rgba(0.0, 1.0, 1.0, 1.0, 0.88 * alpha)
                g.add_color_stop_rgba(1.0, 0.78, 0.86, 0.98, 0.68 * alpha)
                cr.set_source(g)
                cr.arc(cx + dx, cy + dy, rad, 0, math.tau)
                cr.fill()
        cr.select_font_face("Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
        cr.set_font_size(13.5)
        cr.set_source_rgba(0.95, 0.97, 1.0, 0.94 * alpha)
        cr.move_to(24.0, h - 22.0)
        cr.show_text(slogan)
        cr.restore()
    @profile_draw('install.card_da')
    def _draw_slide_card(self, da, cr: cairo.Context):
        alloc = da.get_allocation()
        w, h, r = float(alloc.width), float(alloc.height), 20.0
        cr.save()
        cr.new_sub_path()
        cr.arc(r, r, r, math.pi, 1.5 * math.pi)
        cr.arc(w - r, r, r, -0.5 * math.pi, 0.0)
        cr.arc(w - r, h - r, r, 0.0, 0.5 * math.pi)
        cr.arc(r, h - r, r, 0.5 * math.pi, math.pi)
        cr.close_path()
        cr.clip()
        if self._fade < 1.0:
            self._render_single_slide(cr, w, h, self._prev_idx, 1.0)
            ease = 1.0 - (1.0 - self._fade) ** 3
            self._render_single_slide(cr, w, h, self._slide_idx, ease)
        else:
            self._render_single_slide(cr, w, h, self._slide_idx, 1.0)
        for i in range(3):
            active = (i == (self._slide_idx % 3))
            pw = 18.0 if active else 6.0
            px = 24.0 + i * 12.0 + (6.0 if i > (self._slide_idx % 3) else 0.0)
            cr.set_source_rgba(0.525, 0.875, 0.388, 0.95) if active else cr.set_source_rgba(1.0, 1.0, 1.0, 0.28)
            cr.rectangle(px, h - 46.0, pw, 3.0)
            cr.fill()
        cr.restore()
        return False
    @profile_draw('install.bot_bar')
    def _draw_bottom_bar(self, da, cr: cairo.Context):
        alloc = da.get_allocation()
        w, h, r = float(alloc.width), float(alloc.height), 3.0
        cr.new_sub_path()
        cr.arc(r, r, r, math.pi * 0.5, math.pi * 1.5)
        cr.arc(w - r, r, r, -math.pi * 0.5, math.pi * 0.5)
        cr.close_path()
        cr.set_source_rgba(1.0, 1.0, 1.0, 0.14)
        cr.fill()
        fw = max(h, w * max(0.0, min(1.0, self._pct / 100.0)))
        if self._pct > 0.1:
            cr.new_sub_path()
            cr.arc(r, r, r, math.pi * 0.5, math.pi * 1.5)
            cr.arc(fw - r, r, r, -math.pi * 0.5, math.pi * 0.5)
            cr.close_path()
            grad = cairo.LinearGradient(0, 0, fw, 0)
            grad.add_color_stop_rgb(0.0, 0.431, 0.788, 0.294)
            grad.add_color_stop_rgb(1.0, 0.525, 0.875, 0.388)
            cr.set_source(grad)
            cr.fill()
        return False
    def _draw_stage_line(self, _da, cr: cairo.Context, passed: bool):
        cr.set_source_rgba(0.525, 0.875, 0.388, 0.85) if passed else cr.set_source_rgba(1.0, 1.0, 1.0, 0.42)
        cr.set_line_width(1.6)
        cr.move_to(0.0, 9.0)
        cr.line_to(22.0, 9.0)
        cr.stroke()
        return False
    def _rebuild_stages(self):
        for ch in self.stages_box.get_children():
            self.stages_box.remove(ch)
        lang = self.state.get("lang", "ru")
        names = STAGE_NAMES.get(lang, STAGE_NAMES["en"])
        for i, name in enumerate(names):
            lbl = Gtk.Label()
            if i == self._stage_idx:
                lbl.set_markup(f"<span weight='bold' foreground='#ffffff'>{name}</span>")
            elif i < self._stage_idx:
                lbl.set_markup(f"<span weight='600' foreground='#f1f5f9'>{name}</span>")
            else:
                lbl.set_markup(f"<span foreground='#e2e8f0'>{name}</span>")
            self.stages_box.pack_start(lbl, False, False, 0)
            if i < len(names) - 1:
                line = Gtk.DrawingArea()
                line.set_size_request(22, 18)
                line.connect("draw", self._draw_stage_line, i < self._stage_idx)
                self.stages_box.pack_start(line, False, False, 0)
        self.stages_box.show_all()
    def _sync_promo(self):
        lang = self.state.get("lang", "ru")
        cards = PROMO_CARDS.get(lang, PROMO_CARDS["en"])
        title, _slogan, desc = cards[self._slide_idx % len(cards)]
        self.lbl_feat_title.set_markup(f"<b>{GLib.markup_escape_text(title)}</b>")
        self.lbl_feat_desc.set_text(desc)
        self.card_da.queue_draw()
    def _next_slide(self):
        self._prev_idx = self._slide_idx
        self._slide_idx = (self._slide_idx + 1) % 3
        self._fade = 0.0
        self._sync_promo()
        return True
    def _tick(self):
        if self._active:
            if self._fade < 1.0:
                self._fade = min(1.0, self._fade + 0.08)
                e = 1.0 - (1.0 - self._fade) ** 3
                self.lbl_feat_title.set_opacity(0.2 + 0.8 * e)
                self.lbl_feat_desc.set_opacity(0.2 + 0.8 * e)
                self.card_da.queue_draw()
            if abs(self._target_pct - self._pct) > 0.1:
                self._pct += (self._target_pct - self._pct) * 0.16
                self.lbl_bot_status.set_text(f"{self._status_txt}  •  {int(round(self._pct))}%")
                self.bot_bar_da.queue_draw()
        return True
    def start(self, on_ready_cb):
        lang = self.state.get("lang", "ru")
        self._active = True
        self._done = False
        self._has_error = False
        self._pct = self._target_pct = 0.0
        self._stage_idx = 0
        self._status_txt = "Подготовка к установке..." if lang == "ru" else "Preparing installation..."
        self.lbl_status_hdr.set_text("Установка SPORE OS..." if lang == "ru" else "Installing SPORE OS...")
        self.lbl_bot_status.set_text(f"{self._status_txt}  •  0%")
        self.btn_done.hide()
        self._rebuild_stages()
        self._sync_promo()
        self.spinner.start()
        def _auto_slide():
            if self._done:
                return False
            self._next_slide()
            return True
        GLib.timeout_add(5500, _auto_slide)
        on_ready_cb()
    def set_progress(self, step: int, pct: float, msg: str):
        def _u():
            self._stage_idx = max(0, min(4, step - 1))
            self._target_pct = float(pct)
            self._status_txt = msg
            self._rebuild_stages()
            self.lbl_bot_status.set_text(f"{msg}  •  {int(round(self._pct))}%")
            return False
        GLib.idle_add(_u)
    def set_finished(self, is_safe: bool, err_msg: str = ""):
        def _f():
            lang = self.state.get("lang", "ru")
            self._done = True
            self._has_error = bool(err_msg)
            self.spinner.stop()
            self.spinner.hide()
            if err_msg:
                self.lbl_status_hdr.set_markup("<span foreground='#ff8a84'>Ошибка установки</span>" if lang == "ru" else "<span foreground='#ff8a84'>Installation Error</span>")
                self.lbl_feat_title.set_text("Не удалось завершить" if lang == "ru" else "Installation Failed")
                self.lbl_feat_desc.set_text(err_msg)
                self.btn_done.set_label("←  Назад к сводке" if lang == "ru" else "←  Back to Summary")
            else:
                self._stage_idx = 5
                self._pct = self._target_pct = 100.0
                self._rebuild_stages()
                self.bot_bar_da.queue_draw()
                self._status_txt = "Установка завершена" if lang == "ru" else "Installation complete"
                self.lbl_bot_status.set_text(f"{self._status_txt}  •  100%")
                self.lbl_status_hdr.set_markup("<span foreground='#86DF63'>✓  Установка завершена</span>" if lang == "ru" else "<span foreground='#86DF63'>✓  Installation Complete</span>")
                self.lbl_feat_title.set_markup("<b>Система установлена</b>" if lang == "ru" else ("<b>System installiert</b>" if lang == "de" else "<b>System Installed</b>"))
                self.lbl_feat_desc.set_text("SPORE OS успешно установлена. Перезагрузите компьютер, чтобы начать работу." if lang == "ru" else ("SPORE OS wurde erfolgreich installiert. Starten Sie den Computer neu, um zu beginnen." if lang == "de" else "SPORE OS has been successfully installed. Restart your computer to begin."))
                self.btn_done.set_label("Перезагрузить  →" if lang == "ru" else ("Neu starten  →" if lang == "de" else "Restart  →"))
            self.btn_done.set_opacity(0.0)
            self.btn_done.show()
            def _fade_btn(step=[0]):
                step[0] += 1
                op = min(1.0, step[0] / 12.0)
                self.btn_done.set_opacity(op)
                return op < 1.0
            GLib.timeout_add(25, _fade_btn)
            return False
        GLib.idle_add(_f)
