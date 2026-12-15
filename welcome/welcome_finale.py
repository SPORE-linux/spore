import math, time, subprocess, traceback
from pathlib import Path
import cairo, gi
gi.require_version("Gtk", "3.0"); gi.require_version("Pango", "1.0"); gi.require_version("PangoCairo", "1.0")
from gi.repository import Gtk, Gdk, GLib, PangoCairo
from welcome_intro import draw_orb, _bez

FIN_TXT = {
    "ru": (("Спасибо за установку версии ", "0.0.3 alpha!"),
           "Проект только начинает своё существование и развитие — впереди много новых функций, доработок и смелых идей.\nВы так же можете обновить эту версию до последней актуальной, хотите?",
           "Пропустить", "Продолжить", ("Добро пожаловать в ", "SPORE OS")),
    "en": (("Thank you for installing ", "0.0.3 alpha!"),
           "The project is just beginning its journey and evolution — many new features and improvements are ahead.\nYou can also update this build to the latest release right now, would you like to?",
           "Skip", "Continue", ("Welcome to ", "SPORE OS")),
    "de": (("Vielen Dank für die Installation von ", "0.0.3 alpha!"),
           "Das Projekt steht noch ganz am Anfang seiner Entwicklung — viele neue Funktionen liegen vor uns.\nSie können diese Version jetzt auf die neueste aktualisieren, möchten Sie?",
           "Überspringen", "Weiter", ("Willkommen bei ", "SPORE OS")),
}

LOGO_ORBS = [
    (20.0,  1.12,  0.88,  52.0,  34.0, 0.15),
    (32.0,  1.12,  0.12,  34.0, -56.0, 0.48),
    (52.0, -0.12,  0.22, -42.0,   6.0, 0.80),
]

class SporeFinaleCanvas(Gtk.DrawingArea):
    def __init__(self, lang: str, on_show_ui):
        super().__init__(); self.set_hexpand(True); self.set_vexpand(True)
        self._parts, self._sub, _, _, self._welc = FIN_TXT.get(lang, FIN_TXT["en"])
        self.on_show_ui, self.t0, self.t_outro, self._shown = on_show_ui, time.monotonic(), None, False
        self.prog_pct, self.prog_msg, self.apply_done, self.t_anim, self._finished_cb = 0, "", False, None, False
        self._t_lo, self._s_lo, self._brand_lo, self._by_lo = [self.create_pango_layout("") for _ in range(4)]
        self.connect("map", lambda *_: setattr(self, "t0", time.monotonic()))
        self.connect("draw", self._on_draw); GLib.timeout_add(16, self._tick)

    def start_outro(self, do_update: bool, state: dict, on_done):
        if self.t_outro is None:
            self.t_outro = time.monotonic(); self._do_update = bool(do_update)
            import threading
            def _worker():
                try:
                    from welcome_apply import apply_lang, apply_keyboard_live, apply_timezone_system, apply_clock_live, apply_profile
                    from settings_core import get_app_cfg, apply_profile as apply_theme_profile
                    self.prog_pct, self.prog_msg = 15, "Настройка языка и раскладки..."
                    apply_lang(state.get("lang", "en"))
                    apply_keyboard_live(state)
                    self.prog_pct, self.prog_msg = 40, "Установка обоев и темы оформления..."
                    chosen_theme = state.get("theme", "dark")
                    from spore_wall import default_wallpaper_for_theme, set_wallpaper_all
                    wall_p = default_wallpaper_for_theme(chosen_theme)
                    if wall_p:
                        set_wallpaper_all(wall_p)
                        import json as _json
                        _wp_cfg = Path.home() / ".config" / "spore" / "wallpaper.json"
                        _wp_cfg.parent.mkdir(parents=True, exist_ok=True)
                        _wp_cfg.write_text(_json.dumps({"current": wall_p}, indent=2), encoding="utf-8")
                    cfg = get_app_cfg()
                    cfg["ui_theme"] = chosen_theme
                    cfg["_no_desktop_restart"] = True
                    apply_theme_profile(cfg, notify_bar=True, silent=True)
                    self.prog_pct, self.prog_msg = 60, "Применение курсора SPORE..."
                    from settings_core import apply_cursor_theme, _load_theme_engine
                    _eng = _load_theme_engine()
                    _cur_dir = Path.home() / ".local" / "share" / "icons" / "spore" / "cursors"
                    if not _cur_dir.is_dir() or not any(_cur_dir.iterdir()):
                        _eng.render_cursors("#ffffff")
                    apply_cursor_theme("spore")
                    self.prog_pct, self.prog_msg = 75, "Настройка времени и профиля..."
                    apply_timezone_system(state.get("tz", "Europe/Moscow"))
                    apply_clock_live(state.get("clock_24h", True))
                    apply_profile(state)
                    subprocess.run(["xfconf-query", "-c", "xfwm4", "-p", "/general/cycle_windows_key", "-n", "-t", "string", "-s", ""], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                    subprocess.run(["xfconf-query", "-c", "xfwm4", "-p", "/general/cycle_reverse_windows_key", "-n", "-t", "string", "-s", ""], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                    subprocess.run(["xfconf-query", "-c", "xfce4-keyboard-shortcuts", "-p", "/commands/custom/<Alt>Tab", "-n", "-t", "string", "-s", "true"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                    subprocess.run(["pkill", "-9", "-f", "spore-bar.py"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                    Path("/tmp/spore-bar.lock").unlink(missing_ok=True)
                    import time as _t; _t.sleep(0.2)
                    subprocess.Popen(["python3", "/opt/spore/viget/spore-bar.py"], start_new_session=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                    self.prog_pct, self.prog_msg = 100, "Настройка устройства завершена"
                except Exception as exc:
                    Path("/tmp/spore-oobe-apply.log").write_text(traceback.format_exc(), encoding="utf-8")
                    self.prog_pct, self.prog_msg = 100, f"Ошибка: {exc}"
                finally:
                    self.apply_done = True
            threading.Thread(target=_worker, daemon=True).start()
            def _check_finish():
                if self.t_anim is not None and (time.monotonic() - self.t_anim) >= 6.4 and not self._finished_cb:
                    self._finished_cb = True
                    on_done(self._do_update)
                    return False
                return True
            GLib.timeout_add(100, _check_finish)

    def _tick(self):
        now = time.monotonic()
        if self.get_mapped() and not self._shown and (now - self.t0) >= 0.85:
            self._shown = True; self.on_show_ui()
        if self.t_outro is not None:
            if self.apply_done and self.t_anim is None:
                self.t_anim = now
            if self.t_anim is not None:
                at = now - self.t_anim
                if at >= 5.75:
                    top = self.get_toplevel()
                    if isinstance(top, Gtk.Window):
                        top.set_opacity(max(0.0, 1.0 - (at - 5.75) / 0.60))
        if self.get_mapped(): self.queue_draw()
        return not self._finished_cb

    def _on_draw(self, _, cr):
        alloc = self.get_allocation(); w, h, now = float(alloc.width), float(alloc.height), time.monotonic()
        cx, cy = w / 2.0, h / 2.0 - 16.0
        dt = now - self.t0
        in_e = 1.0 - (1.0 - min(1.0, max(0.0, (dt - 0.15) / 0.65))) ** 3
        sub_e = 1.0 - (1.0 - min(1.0, max(0.0, (dt - 0.50) / 0.65))) ** 3
        out_f = 1.0 - min(1.0, (now - self.t_outro) / 0.50) if self.t_outro is not None else 1.0

        if out_f > 0.005:
            a1 = in_e * out_f
            al1 = max(1, int(a1 * 65535))
            p1, p2 = self._parts
            self._t_lo.set_markup(f'<span font="Sans Bold 32" letter_spacing="640" foreground="#f8fafc" alpha="{al1}">{p1}</span><span font="Sans Bold 32" letter_spacing="640" foreground="#22c55e" alpha="{al1}">{p2}</span>')
            tw, th = self._t_lo.get_pixel_size()
            cr.move_to(cx - tw / 2.0, cy - th - 26.0 + (1.0 - in_e) * 14.0); PangoCairo.show_layout(cr, self._t_lo)

            a2 = sub_e * out_f
            if a2 > 0.005:
                al2 = max(1, int(a2 * 65535))
                self._s_lo.set_alignment(1)
                self._s_lo.set_markup(f'<span font="Sans 13" line_height="1.45" foreground="#cbd5e1" alpha="{al2}">{self._sub}</span>')
                sw, _ = self._s_lo.get_pixel_size()
                cr.move_to(cx - sw / 2.0, cy + 4.0 + (1.0 - sub_e) * 10.0); PangoCairo.show_layout(cr, self._s_lo)

        if self.t_outro is not None:
            ot = now - self.t_outro
            dark_a = min(1.0, ot / 0.55)
            cr.set_source_rgba(0.0, 0.0, 0.0, dark_a)
            cr.rectangle(0, 0, w, h); cr.fill()

            at = (now - self.t_anim) if self.t_anim is not None else -1.0
            orb_fade = 1.0 - min(1.0, max(0.0, (at - 2.45) / 0.50)) if at >= 0.0 else 0.0
            if at >= 0.0 and orb_fade > 0.005:
                for idx, (r, srx, sry, dx, dy, delay) in enumerate(LOGO_ORBS):
                    t_move = at - 0.35 - delay
                    p = min(1.0, max(0.0, t_move / 0.82))
                    if p > 0.001:
                        pe = 1.0 - (1.0 - p) ** 4
                        sx, sy, tx, ty = w * srx, h * sry, cx + dx, cy + dy
                        ox, oy = _bez(pe, sx, sy, (sx + tx) * 0.5, (sy + ty) * 0.5 - 36.0, tx, ty)

                        flash = 0.0
                        if 0.74 <= t_move <= 1.24:
                            ft = (t_move - 0.74) / 0.50
                            flash = (1.0 - ft) ** 2.2 if ft > 0.12 else (ft / 0.12)

                        if flash > 0.01:
                            g = cairo.RadialGradient(ox, oy, r * 0.5, ox, oy, r * 2.3)
                            g.add_color_stop_rgba(0.0, 0.604, 0.851, 0.212, 0.85 * flash * orb_fade)
                            g.add_color_stop_rgba(1.0, 0.604, 0.851, 0.212, 0.0)
                            cr.set_source(g); cr.arc(ox, oy, r * 2.3, 0, math.tau); cr.fill()

                        draw_orb(cr, ox, oy, r, (0.62 + 0.35 * flash) * pe * orb_fade, 0.35 * (1.0 - flash))

                        if flash > 0.01:
                            cr.set_source_rgba(0.604, 0.851, 0.212, 0.90 * flash * orb_fade)
                            cr.arc(ox, oy, r, 0, math.tau); cr.fill()

            if at >= 3.35:
                bt = min(1.0, (at - 3.35) / 0.45)
                be = 1.0 - (1.0 - bt) ** 3
                text_out = 1.0 - min(1.0, max(0.0, (at - 4.80) / 0.45))
                ba = be * text_out
                if ba > 0.005:
                    bal = max(1, int(ba * 65535))
                    w1, w2 = self._welc
                    self._brand_lo.set_markup(f'<span font="Sans Bold 36" letter_spacing="1024" foreground="#f8fafc" alpha="{bal}">{w1}</span><span font="Sans Bold 36" letter_spacing="1024" foreground="#9ad936" alpha="{bal}">{w2}</span>')
                    bw, bh = self._brand_lo.get_pixel_size()
                    cr.move_to(cx - bw / 2.0, cy - bh / 2.0 - 12.0 + (1.0 - be) * 8.0)
                    PangoCairo.show_layout(cr, self._brand_lo)

                if at >= 3.60:
                    st = min(1.0, (at - 3.60) / 0.40)
                    se = 1.0 - (1.0 - st) ** 3
                    sa = se * text_out
                    if sa > 0.005:
                        sal = max(1, int(sa * 65535))
                        self._by_lo.set_markup(f'<span font="Sans SemiBold 14" letter_spacing="1024" foreground="#22c55e" alpha="{sal}">by rusl0n · Fern</span>')
                        yw, _ = self._by_lo.get_pixel_size()
                        cr.move_to(cx - yw / 2.0, cy + bh / 2.0 + 12.0 + (1.0 - se) * 6.0)
                        PangoCairo.show_layout(cr, self._by_lo)
            if ot >= 0.45 and not self._finished_cb:
                fade_out = (1.0 - min(1.0, at / 0.45)) if at >= 0.0 else 1.0
                pa = min(1.0, (ot - 0.45) / 0.35) * fade_out
                if pa > 0.01:
                    pal = max(1, int(pa * 65535))
                    self._s_lo.set_markup(f'<span font="Sans 11.5" foreground="#94a3b8" alpha="{pal}">Идёт настройка устройства: {self.prog_msg} ({self.prog_pct}%)</span>')
                    pw, _ = self._s_lo.get_pixel_size()
                    cr.move_to(cx - pw / 2.0, h - 76.0)
                    PangoCairo.show_layout(cr, self._s_lo)

def build_clean_finale_page(state: dict, on_done) -> Gtk.Overlay:
    _fin_cb = lambda upd=False: (state.update({"open_updater": upd}), on_done())
    lang = state.get("lang", "en")
    _, _, skip_t, cont_t, _ = FIN_TXT.get(lang, FIN_TXT["en"])
    ov = Gtk.Overlay()
    rev = Gtk.Revealer(transition_type=Gtk.RevealerTransitionType.CROSSFADE, transition_duration=400)
    rev.set_halign(Gtk.Align.CENTER); rev.set_valign(Gtk.Align.END); rev.set_margin_bottom(84)
    cv = SporeFinaleCanvas(lang, lambda: rev.set_reveal_child(True))
    ov.add(cv)

    row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=24, halign=Gtk.Align.CENTER)
    b_skip = Gtk.Button(label=skip_t, can_focus=False)
    b_skip.get_style_context().add_class("ghost"); b_skip.set_size_request(220, 46)
    b_go = Gtk.Button(label=cont_t, can_focus=False)
    b_go.get_style_context().add_class("cont-btn"); b_go.set_size_request(240, 46)

    b_skip.connect("clicked", lambda *_: (rev.set_reveal_child(False), cv.start_outro(False, state, _fin_cb)))
    b_go.connect("clicked", lambda *_: (rev.set_reveal_child(False), cv.start_outro(True, state, _fin_cb)))

    row.pack_start(b_skip, False, False, 0)
    row.pack_start(b_go, False, False, 0)
    rev.add(row); ov.add_overlay(rev); ov.show_all()
    return ov
