#!/usr/bin/env python3
import os, sys, json, time, threading, subprocess
from pathlib import Path
import gi
gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from gi.repository import Gtk, Gdk, GLib

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))
from spore_i18n import tr, get_lang

USER_CFG = Path.home() / ".config" / "spore" / "update.json"

def _read_theme():
    p = Path.home() / ".config" / "spore" / "theme.json"
    try:
        if p.is_file():
            d = json.loads(p.read_text(encoding="utf-8"))
            return d.get("mode", "dark"), d.get("accent", "#9ad936")
    except Exception:
        pass
    return "dark", "#9ad936"

def _read_notify():
    try:
        if USER_CFG.is_file():
            return bool(json.loads(USER_CFG.read_text(encoding="utf-8")).get("notify_enabled", True))
    except Exception:
        pass
    return True

def _save_notify(enabled):
    try:
        USER_CFG.parent.mkdir(parents=True, exist_ok=True)
        d = json.loads(USER_CFG.read_text(encoding="utf-8")) if USER_CFG.is_file() else {}
        d["notify_enabled"] = bool(enabled)
        USER_CFG.write_text(json.dumps(d, indent=2), encoding="utf-8")
    except Exception:
        pass

def _hex_to_rgb(hx):
    hx = hx.lstrip("#")
    if len(hx) != 6: return (0.604, 0.851, 0.212)
    return tuple(int(hx[i:i+2], 16) / 255.0 for i in (0, 2, 4))

def make_spore_logo(sz=44, accent="#9ad936"):
    da = Gtk.DrawingArea()
    da.set_size_request(sz, sz)
    r, g, b = _hex_to_rgb(accent)
    is_light = (_read_theme()[0] == "light")
    def _draw(_w, cr):
        s = sz / 36.0
        cr.set_source_rgba(r, g, b, 0.14); cr.arc(18*s, 18*s, 17*s, 0, 6.283); cr.fill()
        cr.set_source_rgb(r, g, b); cr.arc(14*s, 19*s, 7.6*s, 0, 6.283); cr.fill()
        cr.set_source_rgb(0.12, 0.13, 0.15) if is_light else cr.set_source_rgb(0.92, 0.94, 0.96)
        cr.arc(24*s, 11*s, 3.8*s, 0, 6.283); cr.fill()
        cr.arc(25.5*s, 25*s, 2.9*s, 0, 6.283); cr.fill()
    da.connect("draw", _draw)
    return da

class UpdateWindow(Gtk.Window):
    def __init__(self, demo_mode=False):
        super().__init__(type=Gtk.WindowType.TOPLEVEL)
        self.lang = get_lang()
        self.demo = demo_mode
        self.last_data = {}
        mode, accent = _read_theme()
        is_light = (mode == "light")

        self.set_title(tr("Центр обновлений SPORE OS"))
        self.set_default_size(580, 520)
        self.set_resizable(False)
        self.set_position(Gtk.WindowPosition.CENTER)

        bg = "#f4f5f7" if is_light else "#141417"
        card = "#ffffff" if is_light else "#1c1c20"
        card2 = "#eef0f4" if is_light else "#242429"
        fg = "#141518" if is_light else "#f2f3f5"
        muted = "#636874" if is_light else "#8e939e"
        brd = "rgba(0,0,0,0.08)" if is_light else "rgba(255,255,255,0.08)"
        btn_fg = "#0c0e10" if not is_light else "#ffffff"

        css = Gtk.CssProvider()
        css.load_from_data(f"""
        window {{ background: {bg}; color: {fg}; font-family: "Inter", "IBM Plex Sans", sans-serif; }}
        .card {{ background: {card}; border: 1px solid {brd}; border-radius: 16px; padding: 14px 16px; }}
        .ver-box {{ background: {card}; border: 1px solid {brd}; border-radius: 14px; padding: 11px 15px; }}
        .badge {{ background: alpha({accent}, 0.16); color: {accent}; border-radius: 7px; padding: 3px 9px; font-size: 10.5px; font-weight: 800; letter-spacing: 0.6px; }}
        .ver-pill {{ background: {card2}; color: {fg}; border-radius: 9px; padding: 4px 10px; font-family: "JetBrains Mono", "IBM Plex Mono", monospace; font-size: 12px; font-weight: 700; }}
        .muted {{ color: {muted}; font-size: 12.5px; }}
        .chg-text {{ color: {fg}; font-size: 13.5px; }}
        .warn-box {{ background: rgba(245, 158, 11, 0.11); border: 1px solid rgba(245, 158, 11, 0.34); border-radius: 14px; padding: 14px 16px; color: {"#b45309" if is_light else "#fbbf24"}; font-size: 13px; }}
        button {{ background: {card2}; color: {fg}; border: 1px solid {brd}; border-radius: 11px; padding: 8px 16px; font-weight: 600; font-size: 13px; }}
        button:hover {{ background: alpha({fg}, 0.08); }}
        button.ok {{ background: {accent}; color: {btn_fg}; border-color: transparent; font-weight: 700; }}
        button.ok:hover {{ opacity: 0.92; }}
        button.icon-btn {{ padding: 6px 11px; border-radius: 9px; font-size: 12.5px; }}
        progressbar trough {{ min-height: 10px; border-radius: 5px; background: {card2}; }}
        progressbar progress {{ min-height: 10px; border-radius: 5px; background: {accent}; }}
        """.encode("utf-8"))
        Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), css, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)

        self.stack = Gtk.Stack(transition_type=Gtk.StackTransitionType.CROSSFADE, transition_duration=200)
        self.add(self.stack)

        p1 = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        p1.set_margin_top(20); p1.set_margin_bottom(18); p1.set_margin_start(22); p1.set_margin_end(22)

        hdr = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        hdr.pack_start(make_spore_logo(44, accent), False, False, 0)
        vbox_h = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=3)
        b_lbl = Gtk.Label(label=tr("ОБНОВЛЕНИЕ СИСТЕМЫ")); b_lbl.set_halign(Gtk.Align.START); b_lbl.get_style_context().add_class("badge")
        self.hdr_lbl = Gtk.Label(xalign=0); self.hdr_lbl.set_markup(f"<span size='large' weight='bold'>{tr('Проверка обновлений...')}</span>")
        vbox_h.pack_start(b_lbl, False, False, 0); vbox_h.pack_start(self.hdr_lbl, False, False, 0)
        hdr.pack_start(vbox_h, True, True, 0)

        btn_hist = Gtk.Button(label=f"🕒  {tr('История обновлений')}"); btn_hist.get_style_context().add_class("icon-btn")
        btn_hist.connect("clicked", lambda *_: self._open_history())
        self.btn_recheck = Gtk.Button(label="↻"); self.btn_recheck.get_style_context().add_class("icon-btn")
        self.btn_recheck.set_tooltip_text(tr("Проверить снова"))
        self.btn_recheck.connect("clicked", lambda *_: self._trigger_check())
        hdr.pack_end(self.btn_recheck, False, False, 0)
        hdr.pack_end(btn_hist, False, False, 0)
        p1.pack_start(hdr, False, False, 0)

        # Карточка 1: Обновление SPORE OS
        ver_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10); ver_box.get_style_context().add_class("ver-box")
        v_tit = Gtk.Label(label=tr("Версия системы"), xalign=0); v_tit.get_style_context().add_class("muted")
        self.ver_lbl = Gtk.Label(label="v0.0.3-alpha  →  ..."); self.ver_lbl.get_style_context().add_class("ver-pill")
        self.btn_upd_spore = Gtk.Button(label=tr("Обновить SPORE OS")); self.btn_upd_spore.get_style_context().add_class("ok")
        self.btn_upd_spore.connect("clicked", lambda *_: self._start_install(mode="spore"))
        ver_box.pack_start(v_tit, True, True, 0)
        ver_box.pack_start(self.ver_lbl, False, False, 0)
        ver_box.pack_end(self.btn_upd_spore, False, False, 0)
        p1.pack_start(ver_box, False, False, 0)

        sub_lbl = Gtk.Label(label=tr("Что нового в этом выпуске:"), xalign=0); sub_lbl.get_style_context().add_class("muted")
        p1.pack_start(sub_lbl, False, False, 0)

        card_w = Gtk.Box(orientation=Gtk.Orientation.VERTICAL); card_w.get_style_context().add_class("card")
        sw = Gtk.ScrolledWindow(); sw.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC); sw.set_min_content_height(130)
        self.chg_lbl = Gtk.Label(xalign=0, yalign=0); self.chg_lbl.set_line_wrap(True); self.chg_lbl.set_max_width_chars(58)
        self.chg_lbl.get_style_context().add_class("chg-text")
        sw.add(self.chg_lbl); card_w.pack_start(sw, True, True, 0)
        p1.pack_start(card_w, True, True, 0)

        # Карточка 2: Раздельное обновление системных пакетов Void Linux (xbps)
        void_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12); void_box.get_style_context().add_class("ver-box")
        vb_txt = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        vt1 = Gtk.Label(xalign=0); vt1.set_markup(f"<b>{tr('Системные пакеты Void Linux')}</b>")
        vt2 = Gtk.Label(label=tr("Независимое обновление репозиториев xbps"), xalign=0); vt2.get_style_context().add_class("muted")
        vb_txt.pack_start(vt1, False, False, 0); vb_txt.pack_start(vt2, False, False, 0)
        self.btn_upd_void = Gtk.Button(label=tr("Обновить пакеты Void"))
        self.btn_upd_void.connect("clicked", lambda *_: self._start_install(mode="void"))
        void_box.pack_start(vb_txt, True, True, 0); void_box.pack_end(self.btn_upd_void, False, False, 0)
        p1.pack_start(void_box, False, False, 0)

        # Нижняя панель: галочка уведомлений + кнопка закрытия
        row1 = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        self.chk_mute = Gtk.CheckButton(label=tr("Отключить уведомления об обновлениях"))
        self.chk_mute.set_active(not _read_notify())
        self.chk_mute.connect("toggled", lambda w: _save_notify(not w.get_active()))
        btn_later = Gtk.Button(label=tr("Напомнить позже")); btn_later.connect("clicked", lambda *_: self.destroy())
        row1.pack_start(self.chk_mute, True, True, 0)
        row1.pack_end(btn_later, False, False, 0)
        p1.pack_end(row1, False, False, 0)
        self.stack.add_named(p1, "info")

        # Экран 2: Прогресс установки
        p2 = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=16)
        p2.set_valign(Gtk.Align.CENTER); p2.set_margin_start(36); p2.set_margin_end(36)
        p2_logo = make_spore_logo(50, accent); p2_logo.set_halign(Gtk.Align.START)
        inst_h = Gtk.Label(xalign=0); inst_h.set_markup(f"<span size='x-large' weight='bold'>{tr('Установка обновления SPORE OS')}</span>")
        inst_s = Gtk.Label(label=tr("Не выключайте питание компьютера до завершения процесса."), xalign=0); inst_s.get_style_context().add_class("muted")
        self.pb = Gtk.ProgressBar(show_text=True)
        self.step_lbl = Gtk.Label(label="...", xalign=0); self.step_lbl.get_style_context().add_class("muted")
        for w in (p2_logo, inst_h, inst_s, self.pb, self.step_lbl): p2.pack_start(w, False, False, 0)
        self.stack.add_named(p2, "progress")

        # Экран 3: Завершено + предупреждение о перезагрузке
        p3 = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=16)
        p3.set_margin_top(28); p3.set_margin_bottom(22); p3.set_margin_start(28); p3.set_margin_end(28)
        r, g, b = _hex_to_rgb(accent)
        ok_badge = Gtk.DrawingArea(); ok_badge.set_size_request(52, 52); ok_badge.set_halign(Gtk.Align.START)
        def _draw_ok(_w, cr):
            cr.set_source_rgba(r, g, b, 0.16); cr.arc(26, 26, 25, 0, 6.283); cr.fill()
            cr.set_source_rgb(r, g, b); cr.set_line_width(3.4); cr.set_line_cap(1)
            cr.move_to(16, 26); cr.line_to(23, 33); cr.line_to(37, 19); cr.stroke()
        ok_badge.connect("draw", _draw_ok)
        done_h = Gtk.Label(xalign=0); done_h.set_markup(f"<span size='xx-large' weight='bold'>{tr('Обновление установлено')}</span>")
        warn_l = Gtk.Label(label=tr("Для применения всех изменений требуется перезагрузка.\nВы можете перезагрузить компьютер прямо сейчас или остаться в системе и перезагрузиться позже вручную."), xalign=0)
        warn_l.set_line_wrap(True); warn_l.set_max_width_chars(56); warn_l.get_style_context().add_class("warn-box")
        row3 = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        btn_stay = Gtk.Button(label=tr("Перезагрузить позже")); btn_stay.connect("clicked", lambda *_: self.destroy())
        btn_reb = Gtk.Button(label=tr("Перезагрузить сейчас")); btn_reb.get_style_context().add_class("ok")
        btn_reb.connect("clicked", self._do_reboot)
        row3.pack_end(btn_reb, False, False, 0); row3.pack_end(btn_stay, False, False, 0)
        for w in (ok_badge, done_h, warn_l): p3.pack_start(w, False, False, 0)
        p3.pack_end(row3, False, False, 0)
        self.stack.add_named(p3, "done")
        self.connect("destroy", Gtk.main_quit)
        self._trigger_check()

    def _open_history(self):
        dlg = Gtk.Window(type=Gtk.WindowType.TOPLEVEL)
        dlg.set_title(tr("История обновлений"))
        dlg.set_transient_for(self); dlg.set_modal(True)
        dlg.set_default_size(520, 360); dlg.set_resizable(False)
        dlg.set_position(Gtk.WindowPosition.CENTER_ON_PARENT)

        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        root.set_margin_top(18); root.set_margin_bottom(16); root.set_margin_start(20); root.set_margin_end(20)
        dlg.add(root)

        h1 = Gtk.Label(xalign=0); h1.set_markup(f"<span size='large' weight='bold'>{tr('История обновлений')}</span>")
        h2 = Gtk.Label(label=tr("Предыдущие выпуски SPORE OS (только просмотр)"), xalign=0); h2.get_style_context().add_class("muted")
        root.pack_start(h1, False, False, 0); root.pack_start(h2, False, False, 0)

        m = self.last_data.get("manifest", {})
        hist = m.get("history") or [
            {"version": "0.0.3", "date": "2026-12-11", "changelog_ru": "• Обновлён интерфейс Центра обновлений и Настроек\n• Полная локализация на 3 языка (RU / EN / DE)\n• Оптимизирована верхняя панель SPORE Canopy", "changelog_en": "• Redesigned Update Center & Settings UI\n• Full trilingual localization (RU / EN / DE)\n• Optimized SPORE Canopy top bar", "changelog_de": "• Neues Design für Update-Center & Einstellungen\n• Vollständige Lokalisierung in 3 Sprachen (RU / EN / DE)\n• Optimierte SPORE Canopy-Leiste"},
            {"version": "0.0.3-alpha", "date": "2026-12-08", "changelog_ru": "• Добавлены встроенные приложения Часы, Календарь и ScreenOS\n• Реализован центр уведомлений и экран блокировки SPORE OS", "changelog_en": "• Added built-in Clock, Calendar and ScreenOS apps\n• Implemented Notification Center and SPORE OS Lock Screen", "changelog_de": "• Integrierte Apps Uhr, Kalender und ScreenOS hinzugefügt\n• Benachrichtigungszentrale und SPORE OS Sperrbildschirm implementiert"},
            {"version": "0.0.1", "date": "2026-12-01", "changelog_ru": "• Первый базовый выпуск SPORE OS на базе Void Linux", "changelog_en": "• Initial base release of SPORE OS powered by Void Linux", "changelog_de": "• Erste Basisversion von SPORE OS auf Basis von Void Linux"},
        ]

        split = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        lb = Gtk.ListBox(); lb.set_selection_mode(Gtk.SelectionMode.SINGLE); lb.set_size_request(155, -1)
        det_card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8); det_card.get_style_context().add_class("card")
        det_ver = Gtk.Label(xalign=0); det_ver.get_style_context().add_class("ver-pill"); det_ver.set_halign(Gtk.Align.START)
        sw = Gtk.ScrolledWindow(); sw.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        det_txt = Gtk.Label(xalign=0, yalign=0); det_txt.set_line_wrap(True); det_txt.set_max_width_chars(38); det_txt.get_style_context().add_class("chg-text")
        sw.add(det_txt); det_card.pack_start(det_ver, False, False, 0); det_card.pack_start(sw, True, True, 0)

        for item in hist:
            row = Gtk.ListBoxRow()
            rb = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
            rb.set_margin_top(6); rb.set_margin_bottom(6); rb.set_margin_start(8); rb.set_margin_end(8)
            vl = Gtk.Label(xalign=0); vl.set_markup(f"<b>v{item.get('version', '?')}</b>")
            dl = Gtk.Label(label=item.get("date", ""), xalign=0); dl.get_style_context().add_class("muted")
            rb.pack_start(vl, False, False, 0); rb.pack_start(dl, False, False, 0)
            row.add(rb); row._item = item; lb.add(row)

        def _on_sel(_lb, row):
            if not row: return
            it = row._item
            det_ver.set_text(f"v{it.get('version', '?')}  ·  {it.get('date', '')}")
            det_txt.set_text(it.get(f"changelog_{self.lang}") or it.get("changelog_en") or it.get("changelog_ru") or "—")

        lb.connect("row-selected", _on_sel)
        split.pack_start(lb, False, False, 0); split.pack_start(det_card, True, True, 0)
        root.pack_start(split, True, True, 0)

        btn_c = Gtk.Button(label=tr("Закрыть")); btn_c.set_halign(Gtk.Align.END)
        btn_c.connect("clicked", lambda *_: dlg.destroy())
        root.pack_end(btn_c, False, False, 0)
        dlg.show_all()
        if lb.get_row_at_index(0): lb.select_row(lb.get_row_at_index(0))

    def _trigger_check(self):
        self.btn_recheck.set_sensitive(False)
        self.hdr_lbl.set_markup(f"<span size='large' weight='bold'>{tr('Проверка обновлений...')}</span>")
        threading.Thread(target=self._load_info, daemon=True).start()

    def _load_info(self):
        try:
            if self.demo:
                data = {"current": "0.0.3-alpha", "remote": "0.0.3", "update_available": True, "manifest": {"changelog_ru": "• Обновлён интерфейс Центра обновлений и Настроек\n• Добавлена полная поддержка 3 языков (RU / EN / DE)\n• Оптимизирована верхняя панель SPORE Canopy", "changelog_en": "• Redesigned Update Center & Settings UI\n• Full trilingual support (RU / EN / DE)\n• Optimized SPORE Canopy top bar", "changelog_de": "• Neues Design für Update-Center & Einstellungen\n• Vollständige Unterstützung für 3 Sprachen (RU / EN / DE)\n• Optimierte SPORE Canopy-Leiste"}}
            else:
                out = subprocess.check_output(["python3", str(ROOT_DIR / "update" / "spore-update.py"), "--check"], text=True)
                data = json.loads(out)
        except Exception as e:
            data = {"current": "0.0.3-alpha", "remote": "0.0.3-alpha", "update_available": False, "manifest": {"changelog_ru": str(e)}}
        self.last_data = data
        def _ui():
            self.btn_recheck.set_sensitive(True)
            m = data.get("manifest", {})
            chg = m.get(f"changelog_{self.lang}") or m.get("changelog_en") or m.get("changelog_ru") or "—"
            cn = m.get("codename", ""); suffix = f" ({cn})" if cn else ""
            self.ver_lbl.set_text(f"v{data.get('current', '0.0.3-alpha')}  →  v{data.get('remote', '0.0.3-alpha')}{suffix}")
            self.chg_lbl.set_text(chg)
            avail = bool(data.get("update_available") or self.demo)
            self.hdr_lbl.set_markup(f"<span size='large' weight='bold'>{tr('Доступна новая версия SPORE OS') if avail else tr('Установлена актуальная версия')}</span>")
            self.btn_upd_spore.set_sensitive(avail)
        GLib.idle_add(_ui)

    def _set_prog(self, frac, msg):
        GLib.idle_add(lambda: (self.pb.set_fraction(frac), self.pb.set_text(f"{int(frac*100)}%"), self.step_lbl.set_text(msg)))

    def _start_install(self, mode="spore"):
        self.stack.set_visible_child_name("progress")
        threading.Thread(target=self._worker, args=(mode,), daemon=True).start()

    def _worker(self, mode="spore"):
        try:
            if mode == "void":
                self._set_prog(0.3, tr("Обновление пакетов Void Linux..."))
                if self.demo:
                    time.sleep(0.9)
                else:
                    subprocess.run(["pkexec", "xbps-install", "-Suy"], check=True)
                self._set_prog(1.0, tr("Готово"))
            else:
                self._set_prog(0.25, tr("Подключение к репозиторию SPORE OS..."))
                if self.demo:
                    time.sleep(0.7); self._set_prog(0.65, tr("Установка компонентов..."))
                    time.sleep(0.7); self._set_prog(1.0, tr("Готово"))
                else:
                    self._set_prog(0.55, tr("Скачивание и обновление системных файлов..."))
                    subprocess.run(["pkexec", "python3", str(ROOT_DIR / "update" / "spore-update.py"), "--force"], check=True)
                    self._set_prog(1.0, tr("Готово"))
            time.sleep(0.3)
            GLib.idle_add(lambda: self.stack.set_visible_child_name("done"))
        except Exception as e:
            GLib.idle_add(lambda: self.step_lbl.set_markup(f"<span foreground='#ff6b6b'>{e}</span>"))

    def _do_reboot(self, _btn):
        if not self.demo: subprocess.Popen(["loginctl", "reboot"])
        self.destroy()

if __name__ == "__main__":
    w = UpdateWindow(demo_mode=("--demo" in sys.argv)); w.show_all(); Gtk.main()

    def _open_history(self):
        dlg = Gtk.Window(type=Gtk.WindowType.TOPLEVEL)
        dlg.set_title(tr("История обновлений"))
        dlg.set_transient_for(self); dlg.set_modal(True)
        dlg.set_default_size(520, 360); dlg.set_resizable(False)
        dlg.set_position(Gtk.WindowPosition.CENTER_ON_PARENT)

        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        root.set_margin_top(18); root.set_margin_bottom(16); root.set_margin_start(20); root.set_margin_end(20)
        dlg.add(root)

        h1 = Gtk.Label(xalign=0); h1.set_markup(f"<span size='large' weight='bold'>{tr('История обновлений')}</span>")
        h2 = Gtk.Label(label=tr("Предыдущие выпуски SPORE OS (только просмотр)"), xalign=0); h2.get_style_context().add_class("muted")
        root.pack_start(h1, False, False, 0); root.pack_start(h2, False, False, 0)

        m = self.last_data.get("manifest", {})
        hist = m.get("history") or [
            {"version": "0.0.3", "date": "2026-12-11", "changelog_ru": "• Обновлён интерфейс Центра обновлений и Настроек\n• Полная локализация на 3 языка (RU / EN / DE)\n• Оптимизирована верхняя панель SPORE Canopy", "changelog_en": "• Redesigned Update Center & Settings UI\n• Full trilingual localization (RU / EN / DE)\n• Optimized SPORE Canopy top bar", "changelog_de": "• Neues Design für Update-Center & Einstellungen\n• Vollständige Lokalisierung in 3 Sprachen (RU / EN / DE)\n• Optimierte SPORE Canopy-Leiste"},
            {"version": "0.0.3-alpha", "date": "2026-12-08", "changelog_ru": "• Добавлены встроенные приложения Часы, Календарь и ScreenOS\n• Реализован центр уведомлений и экран блокировки SPORE OS", "changelog_en": "• Added built-in Clock, Calendar and ScreenOS apps\n• Implemented Notification Center and SPORE OS Lock Screen", "changelog_de": "• Integrierte Apps Uhr, Kalender und ScreenOS hinzugefügt\n• Benachrichtigungszentrale und SPORE OS Sperrbildschirm implementiert"},
            {"version": "0.0.1", "date": "2026-12-01", "changelog_ru": "• Первый базовый выпуск SPORE OS на базе Void Linux", "changelog_en": "• Initial base release of SPORE OS powered by Void Linux", "changelog_de": "• Erste Basisversion von SPORE OS auf Basis von Void Linux"},
        ]

        split = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        lb = Gtk.ListBox(); lb.set_selection_mode(Gtk.SelectionMode.SINGLE); lb.set_size_request(155, -1)
        det_card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8); det_card.get_style_context().add_class("card")
        det_ver = Gtk.Label(xalign=0); det_ver.get_style_context().add_class("ver-pill"); det_ver.set_halign(Gtk.Align.START)
        sw = Gtk.ScrolledWindow(); sw.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        det_txt = Gtk.Label(xalign=0, yalign=0); det_txt.set_line_wrap(True); det_txt.set_max_width_chars(38); det_txt.get_style_context().add_class("chg-text")
        sw.add(det_txt); det_card.pack_start(det_ver, False, False, 0); det_card.pack_start(sw, True, True, 0)

        for item in hist:
            row = Gtk.ListBoxRow()
            rb = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
            rb.set_margin_top(6); rb.set_margin_bottom(6); rb.set_margin_start(8); rb.set_margin_end(8)
            vl = Gtk.Label(xalign=0); vl.set_markup(f"<b>v{item.get('version', '?')}</b>")
            dl = Gtk.Label(label=item.get("date", ""), xalign=0); dl.get_style_context().add_class("muted")
            rb.pack_start(vl, False, False, 0); rb.pack_start(dl, False, False, 0)
            row.add(rb); row._item = item; lb.add(row)

        def _on_sel(_lb, row):
            if not row: return
            it = row._item
            det_ver.set_text(f"v{it.get('version', '?')}  ·  {it.get('date', '')}")
            det_txt.set_text(it.get(f"changelog_{self.lang}") or it.get("changelog_en") or it.get("changelog_ru") or "—")

        lb.connect("row-selected", _on_sel)
        split.pack_start(lb, False, False, 0); split.pack_start(det_card, True, True, 0)
        root.pack_start(split, True, True, 0)

        btn_c = Gtk.Button(label=tr("Закрыть")); btn_c.set_halign(Gtk.Align.END)
        btn_c.connect("clicked", lambda *_: dlg.destroy())
        root.pack_end(btn_c, False, False, 0)
        dlg.show_all()
        if lb.get_row_at_index(0): lb.select_row(lb.get_row_at_index(0))

    def _trigger_check(self):
        self.btn_recheck.set_sensitive(False)
        self.hdr_lbl.set_markup(f"<span size='large' weight='bold'>{tr('Проверка обновлений...')}</span>")
        threading.Thread(target=self._load_info, daemon=True).start()

    def _load_info(self):
        try:
            if self.demo:
                data = {"current": "0.0.3-alpha", "remote": "0.0.3", "update_available": True, "manifest": {"changelog_ru": "• Обновлён интерфейс Центра обновлений и Настроек\n• Добавлена полная поддержка 3 языков (RU / EN / DE)\n• Оптимизирована верхняя панель SPORE Canopy", "changelog_en": "• Redesigned Update Center & Settings UI\n• Full trilingual support (RU / EN / DE)\n• Optimized SPORE Canopy top bar", "changelog_de": "• Neues Design für Update-Center & Einstellungen\n• Vollständige Unterstützung für 3 Sprachen (RU / EN / DE)\n• Optimierte SPORE Canopy-Leiste"}}
            else:
                out = subprocess.check_output(["python3", str(ROOT_DIR / "update" / "spore-update.py"), "--check"], text=True)
                data = json.loads(out)
        except Exception as e:
            data = {"current": "0.0.3-alpha", "remote": "0.0.3-alpha", "update_available": False, "manifest": {"changelog_ru": str(e)}}
        self.last_data = data
        def _ui():
            self.btn_recheck.set_sensitive(True)
            m = data.get("manifest", {})
            chg = m.get(f"changelog_{self.lang}") or m.get("changelog_en") or m.get("changelog_ru") or "—"
            cn = m.get("codename", ""); suffix = f" ({cn})" if cn else ""
            self.ver_lbl.set_text(f"v{data.get('current', '0.0.3-alpha')}  →  v{data.get('remote', '0.0.3-alpha')}{suffix}")
            self.chg_lbl.set_text(chg)
            avail = bool(data.get("update_available") or self.demo)
            self.hdr_lbl.set_markup(f"<span size='large' weight='bold'>{tr('Доступна новая версия SPORE OS') if avail else tr('Установлена актуальная версия')}</span>")
            self.btn_upd_spore.set_sensitive(avail)
        GLib.idle_add(_ui)

    def _set_prog(self, frac, msg):
        GLib.idle_add(lambda: (self.pb.set_fraction(frac), self.pb.set_text(f"{int(frac*100)}%"), self.step_lbl.set_text(msg)))

    def _start_install(self, mode="spore"):
        self.stack.set_visible_child_name("progress")
        threading.Thread(target=self._worker, args=(mode,), daemon=True).start()

    def _worker(self, mode="spore"):
        try:
            if mode == "void":
                self._set_prog(0.3, tr("Обновление пакетов Void Linux..."))
                if self.demo:
                    time.sleep(0.9)
                else:
                    subprocess.run(["pkexec", "xbps-install", "-Suy"], check=True)
                self._set_prog(1.0, tr("Готово"))
            else:
                self._set_prog(0.25, tr("Подключение к репозиторию SPORE OS..."))
                if self.demo:
                    time.sleep(0.7); self._set_prog(0.65, tr("Установка компонентов..."))
                    time.sleep(0.7); self._set_prog(1.0, tr("Готово"))
                else:
                    self._set_prog(0.55, tr("Скачивание и обновление системных файлов..."))
                    subprocess.run(["pkexec", "python3", str(ROOT_DIR / "update" / "spore-update.py"), "--force"], check=True)
                    self._set_prog(1.0, tr("Готово"))
            time.sleep(0.3)
            GLib.idle_add(lambda: self.stack.set_visible_child_name("done"))
        except Exception as e:
            GLib.idle_add(lambda: self.step_lbl.set_markup(f"<span foreground='#ff6b6b'>{e}</span>"))

    def _do_reboot(self, _btn):
        if not self.demo: subprocess.Popen(["loginctl", "reboot"])
        self.destroy()

if __name__ == "__main__":
    w = UpdateWindow(demo_mode=("--demo" in sys.argv)); w.show_all(); Gtk.main()
