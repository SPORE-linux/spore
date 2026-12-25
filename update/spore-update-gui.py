#!/usr/bin/env python3
import os, json, locale, threading, subprocess, importlib.util
import gi
gi.require_version("Gtk", "3.0")
from gi.repository import Gtk, Gdk, GLib

_spec = importlib.util.spec_from_file_location("spore_update", "/opt/spore/update/spore-update.py")
upd = importlib.util.module_from_spec(_spec); _spec.loader.exec_module(upd)

CSS = b"""
window.spore-upd { background-color: #131519; color: #f1f5f9; font-family: "IBM Plex Sans", sans-serif; }
.topbar { padding: 14px 18px 10px 18px; }
.seg-box { background: #1a1d24; border: 1px solid rgba(255,255,255,0.07); border-radius: 12px; padding: 3px; }
button.seg-btn { background: transparent; color: #94a3b8; font-weight: 600; font-size: 13px; border-radius: 9px; padding: 6px 16px; border: none; box-shadow: none; }
button.seg-btn.active { background: #262b35; color: #f8fafc; }
button.win-btn { background: rgba(255,255,255,0.06); color: #94a3b8; border-radius: 10px; min-width: 32px; min-height: 32px; padding: 0; font-size: 13px; border: 1px solid rgba(255,255,255,0.06); box-shadow: none; }
button.win-btn:hover { background: rgba(239,68,68,0.22); color: #f87171; }
.card { background-color: #1a1d24; border: 1px solid rgba(255,255,255,0.07); border-radius: 16px; padding: 20px; }
.ver-badge { background: rgba(163,230,53,0.14); color: #a3e635; border-radius: 8px; padding: 4px 10px; font-weight: 600; font-size: 12px; }
.void-badge { background: rgba(56,189,248,0.14); color: #38bdf8; border-radius: 8px; padding: 4px 10px; font-weight: 600; font-size: 12px; }
.h1 { font-size: 18px; font-weight: 700; color: #f8fafc; }
.sub { font-size: 13px; color: #94a3b8; }
.changelog { font-size: 13px; color: #cbd5e1; }
button.btn-primary { background: #a3e635; color: #0f172a; font-weight: 700; border-radius: 11px; padding: 9px 18px; border: none; box-shadow: none; }
button.btn-primary:hover { background: #bef264; }
button.btn-primary:disabled { background: #252932; color: #64748b; }
button.btn-ghost { background: rgba(255,255,255,0.06); color: #e2e8f0; font-weight: 600; border-radius: 11px; padding: 9px 14px; border: 1px solid rgba(255,255,255,0.08); box-shadow: none; }
button.btn-ghost:hover { background: rgba(255,255,255,0.11); }
progressbar trough { background: #232730; border-radius: 99px; min-height: 6px; }
progressbar progress { background: #a3e635; border-radius: 99px; }
"""

import math, random

class LichenSparks(Gtk.DrawingArea):
    def __init__(self):
        super().__init__()
        self.set_can_focus(False)
        self.pts = [self._new(random.random()) for _ in range(8)]
        self.connect("draw", self._draw)
        GLib.timeout_add(33, self._tick)

    def _new(self, lf=0.0):
        return [random.uniform(0.25, 0.43), random.uniform(0.12, 0.20), random.uniform(0.0012, 0.0026), random.uniform(0, 6.28), random.uniform(1.8, 3.0), lf]

    def _tick(self):
        for pt in self.pts:
            pt[1] -= pt[2]; pt[3] += 0.07; pt[5] += 0.014
            if pt[5] >= 1.0 or pt[1] < 0.03:
                pt[:] = self._new(0.0)
        self.queue_draw()
        return True

    def _draw(self, w, cr):
        W, H = w.get_allocated_width(), w.get_allocated_height()
        for x, y, _, ph, sz, lf in self.pts:
            a = 0.95 * min(1.0, lf / 0.18) * max(0.0, 1.0 - max(0.0, (lf - 0.35) / 0.65))
            if a <= 0.01: continue
            px, py, r = x * W + math.sin(ph) * 2.5, y * H, sz * (1.0 - 0.25 * lf)
            cr.set_source_rgba(0.75, 0.95, 0.39, a)
            cr.move_to(px, py - r * 1.5); cr.curve_to(px, py, px, py, px + r * 1.5, py)
            cr.curve_to(px, py, px, py, px, py + r * 1.5); cr.curve_to(px, py, px, py, px - r * 1.5, py)
            cr.curve_to(px, py, px, py, px, py - r * 1.5); cr.fill()
        return False
class UpdateWindow(Gtk.Window):
    def __init__(self):
        super().__init__(title="System Update")
        self.ru = "ru" in (os.environ.get("LANG", "") or locale.getdefaultlocale()[0] or "").lower()
        self.set_default_size(490, 360)
        self.set_resizable(False)
        self.set_position(Gtk.WindowPosition.CENTER)
        self.set_decorated(False)
        self.get_style_context().add_class("spore-upd")

        prov = Gtk.CssProvider(); prov.load_from_data(CSS)
        Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), prov, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)

        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        self.add(root)

        tb = Gtk.EventBox()
        tb.connect("button-press-event", lambda _w, e: self.begin_move_drag(e.button, int(e.x_root), int(e.y_root), e.time) if e.button == 1 else None)
        tbox = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        tbox.get_style_context().add_class("topbar")

        seg = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=4)
        seg.get_style_context().add_class("seg-box")
        self.tab_sp = Gtk.Button(label="SPORE OS"); self.tab_sp.get_style_context().add_class("seg-btn"); self.tab_sp.get_style_context().add_class("active")
        self.tab_vd = Gtk.Button(label="Void Linux"); self.tab_vd.get_style_context().add_class("seg-btn")
        self.tab_sp.connect("clicked", lambda *_: self._switch_tab("spore"))
        self.tab_vd.connect("clicked", lambda *_: self._switch_tab("void"))
        seg.pack_start(self.tab_sp, False, False, 0); seg.pack_start(self.tab_vd, False, False, 0)
        tbox.pack_start(seg, False, False, 0)

        btn_x = Gtk.Button(label="✕"); btn_x.set_valign(Gtk.Align.CENTER); btn_x.set_size_request(32, 32); btn_x.get_style_context().add_class("win-btn")
        btn_x.connect("clicked", lambda *_: Gtk.main_quit())
        tbox.pack_end(btn_x, False, False, 0)
        tb.add(tbox); root.pack_start(tb, False, False, 0)
        body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        body.set_margin_top(4); body.set_margin_bottom(20); body.set_margin_start(18); body.set_margin_end(18)
        root.pack_start(body, True, True, 0)

        self.stack = Gtk.Stack(); self.stack.set_transition_type(Gtk.StackTransitionType.CROSSFADE); self.stack.set_transition_duration(180)
        body.pack_start(self.stack, True, True, 0)

        # --- Вкладка 1: SPORE OS ---
        c1 = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10); c1.get_style_context().add_class("card")
        r1 = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        self.lbl_sp_title = Gtk.Label(xalign=0); self.lbl_sp_title.get_style_context().add_class("h1")
        self.lbl_sp_badge = Gtk.Label(); self.lbl_sp_badge.get_style_context().add_class("ver-badge")
        r1.pack_start(self.lbl_sp_title, True, True, 0); r1.pack_end(self.lbl_sp_badge, False, False, 0); c1.pack_start(r1, False, False, 0)
        self.lbl_sp_st = Gtk.Label(xalign=0); self.lbl_sp_st.get_style_context().add_class("sub"); c1.pack_start(self.lbl_sp_st, False, False, 0)
        self.lbl_log = Gtk.Label(xalign=0, yalign=0); self.lbl_log.set_line_wrap(True); self.lbl_log.set_max_width_chars(50)
        self.lbl_log.get_style_context().add_class("changelog"); c1.pack_start(self.lbl_log, True, True, 0)
        b1 = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        self.btn_chk1 = Gtk.Button(label="Проверить" if self.ru else "Check")
        self.btn_chk1.get_style_context().add_class("btn-ghost"); self.btn_chk1.connect("clicked", lambda *_: self.check_all())
        self.btn_sp_upd = Gtk.Button(label="Обновить SPORE OS" if self.ru else "Update SPORE OS")
        self.btn_sp_upd.get_style_context().add_class("btn-primary"); self.btn_sp_upd.set_sensitive(False)
        self.btn_sp_upd.connect("clicked", lambda *_: self.install_spore())
        b1.pack_start(self.btn_chk1, False, False, 0); b1.pack_end(self.btn_sp_upd, False, False, 0); c1.pack_end(b1, False, False, 0)
        ov1 = Gtk.Overlay(); ov1.add(c1); spk = LichenSparks(); ov1.add_overlay(spk); ov1.set_overlay_pass_through(spk, True); self.stack.add_named(ov1, "spore")

        # --- Вкладка 2: Void Linux ---
        c2 = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10); c2.get_style_context().add_class("card")
        r2 = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        lbl_v = Gtk.Label(label="Void Linux • База и пакеты" if self.ru else "Void Linux • Core & Packages", xalign=0); lbl_v.get_style_context().add_class("h1")
        self.lbl_v_badge = Gtk.Label(label="xbps"); self.lbl_v_badge.get_style_context().add_class("void-badge")
        r2.pack_start(lbl_v, True, True, 0); r2.pack_end(self.lbl_v_badge, False, False, 0); c2.pack_start(r2, False, False, 0)
        self.lbl_v_st = Gtk.Label(xalign=0); self.lbl_v_st.get_style_context().add_class("sub"); c2.pack_start(self.lbl_v_st, False, False, 0)
        self.lbl_v_desc = Gtk.Label(xalign=0, yalign=0); self.lbl_v_desc.set_line_wrap(True); self.lbl_v_desc.set_max_width_chars(50)
        self.lbl_v_desc.set_text("Системные библиотеки, ядро Linux и пакеты репозитория Void (xbps)." if self.ru else "System libraries, Linux kernel, and Void repository packages (xbps).")
        self.lbl_v_desc.get_style_context().add_class("changelog"); c2.pack_start(self.lbl_v_desc, True, True, 0)
        b2 = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        self.btn_chk2 = Gtk.Button(label="Проверить" if self.ru else "Check")
        self.btn_chk2.get_style_context().add_class("btn-ghost"); self.btn_chk2.connect("clicked", lambda *_: self.check_all())
        self.btn_v_upd = Gtk.Button(label="Обновить пакеты" if self.ru else "Update Packages")
        self.btn_v_upd.get_style_context().add_class("btn-primary"); self.btn_v_upd.set_sensitive(False)
        self.btn_v_upd.connect("clicked", lambda *_: self.install_void())
        b2.pack_start(self.btn_chk2, False, False, 0); b2.pack_end(self.btn_v_upd, False, False, 0); c2.pack_end(b2, False, False, 0)
        self.stack.add_named(c2, "void")

        self.pbar = Gtk.ProgressBar(); self.pbar.set_no_show_all(True); body.pack_end(self.pbar, False, False, 0)
        self._load_local(); self.show_all(); self.check_all()

    def _switch_tab(self, name):
        self.stack.set_visible_child_name(name)
        self.tab_sp.get_style_context().remove_class("active"); self.tab_vd.get_style_context().remove_class("active")
        (self.tab_sp if name == "spore" else self.tab_vd).get_style_context().add_class("active")

    def _load_local(self):
        data = {}
        try:
            with open("/opt/spore/version.json", "r", encoding="utf-8") as f: data = json.load(f)
        except Exception: pass
        ver, code = data.get("version", "0.0.3-alpha"), data.get("codename", "Lichen")
        self.lbl_sp_title.set_markup(f'SPORE OS • <span foreground="#a3e635">{GLib.markup_escape_text(str(code))}</span>'); self.lbl_sp_badge.set_text(f"v{ver}")
        self.lbl_log.set_text(data.get("changelog_ru" if self.ru else "changelog_en", ""))

    def check_all(self):
        for b in (self.btn_chk1, self.btn_chk2, self.btn_sp_upd, self.btn_v_upd): b.set_sensitive(False)
        self.lbl_sp_st.set_text("Проверка GitHub..." if self.ru else "Checking GitHub...")
        self.lbl_v_st.set_text("Проверка репозиториев Void..." if self.ru else "Checking Void repositories...")
        def _w():
            sp_info, sp_err = None, None
            try: sp_info = upd.check_remote()
            except Exception as e: sp_err = str(e)
            v_cnt = 0
            try:
                out = subprocess.check_output(["xbps-install", "-Mun"], text=True, stderr=subprocess.DEVNULL, timeout=15)
                v_cnt = len([l for l in out.splitlines() if l.strip()])
            except Exception: pass
            GLib.idle_add(self._on_checked, sp_info, sp_err, v_cnt)
        threading.Thread(target=_w, daemon=True).start()

    def _on_checked(self, info, err, v_cnt):
        self.btn_chk1.set_sensitive(True); self.btn_chk2.set_sensitive(True)
        if err: self.lbl_sp_st.set_text(("Нет связи с GitHub: " if self.ru else "GitHub unreachable: ") + err[:40])
        else:
            m = info.get("manifest", {}); key = "changelog_ru" if self.ru else "changelog_en"
            if m.get(key): self.lbl_log.set_text(m[key])
            if info.get("update_available"):
                self.lbl_sp_st.set_text(f"Доступно обновление v{info['remote']}" if self.ru else f"Update v{info['remote']} available")
                self.btn_sp_upd.set_sensitive(True)
            else: self.lbl_sp_st.set_text("Установлена актуальная версия SPORE OS." if self.ru else "SPORE OS is up to date.")
        if v_cnt > 0:
            self.lbl_v_st.set_text(f"Доступно обновлений пакетов: {v_cnt}" if self.ru else f"{v_cnt} package updates available")
            self.lbl_v_badge.set_text(f"{v_cnt} pkg"); self.btn_v_upd.set_sensitive(True)
        else:
            self.lbl_v_st.set_text("Все системные пакеты Void актуальны." if self.ru else "All Void packages are up to date.")
            self.lbl_v_badge.set_text("OK")

    def _run_task(self, cmd, lbl, status_txt, done_msg):
        for b in (self.btn_chk1, self.btn_chk2, self.btn_sp_upd, self.btn_v_upd): b.set_sensitive(False)
        self.pbar.show(); lbl.set_text(status_txt)
        tid = GLib.timeout_add(120, lambda: (self.pbar.pulse(), True)[1])
        def _w():
            res = subprocess.run(cmd, capture_output=True, text=True)
            GLib.idle_add(self._on_done, tid, lbl, res.returncode, done_msg, res.stderr or res.stdout)
        threading.Thread(target=_w, daemon=True).start()

    def _on_done(self, tid, lbl, rc, ok_msg, out):
        GLib.source_remove(tid); self.pbar.hide(); self.btn_chk1.set_sensitive(True); self.btn_chk2.set_sensitive(True)
        if rc == 0: self._load_local(); lbl.set_text(ok_msg); self.check_all()
        else: lbl.set_text(("Ошибка: " if self.ru else "Error: ") + (out.strip().splitlines()[-1] if out.strip() else "failed"))

    def install_spore(self):
        self._run_task(["pkexec", "python3", "/opt/spore/update/spore-update.py", "--force"], self.lbl_sp_st,
                       "Обновление SPORE OS..." if self.ru else "Updating SPORE OS...", "SPORE OS успешно обновлена!" if self.ru else "SPORE OS updated!")

    def install_void(self):
        self._run_task(["pkexec", "xbps-install", "-Syu"], self.lbl_v_st,
                       "Обновление пакетов Void Linux..." if self.ru else "Updating Void Linux packages...", "Пакеты Void обновлены!" if self.ru else "Void packages updated!")

if __name__ == "__main__":
    UpdateWindow(); Gtk.main()
