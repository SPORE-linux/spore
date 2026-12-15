#!/usr/bin/env python3
import os, platform, getpass, subprocess, gi
gi.require_version("Gtk", "3.0")
from gi.repository import Gtk, GLib
from page_bar import make_row, make_group
import sys as _sys
if "/opt/spore" not in _sys.path:
    _sys.path.insert(0, "/opt/spore")
from spore_i18n import tr, apply_system_locale
apply_system_locale()

def _sh(cmd):
    try: return subprocess.check_output(cmd, shell=True, stderr=subprocess.DEVNULL).decode().strip()
    except Exception: return ""

def build_sys_page():
    box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=16)
    box.set_margin_top(24); box.set_margin_bottom(28); box.set_margin_start(32); box.set_margin_end(32)
    hdr = Gtk.Label(label=tr("Система")); hdr.set_xalign(0.0); hdr.get_style_context().add_class("page-title")
    box.pack_start(hdr, False, False, 0)

    cpu = _sh("awk -F: '/model name/{print $2; exit}' /proc/cpuinfo").strip() or platform.processor()
    ram = _sh("free -h | awk '/Mem:/{print $2}'") or "—"
    os_name = _sh("awk -F= '/PRETTY_NAME/{gsub(/\"/,\"\",$2); print $2}' /etc/os-release") or "Void Linux (SPORE OS)"

    upd_b = Gtk.Button(label=tr("Открыть  ↗")); upd_b.get_style_context().add_class("seg-btn")
    upd_b.connect("clicked", lambda *_: subprocess.Popen(["python3", "/opt/spore/update/spore-update-gui.py"], start_new_session=True, close_fds=True))

    disp_b = Gtk.Button(label=tr("Открыть  ↗")); disp_b.get_style_context().add_class("seg-btn")
    disp_b.connect("clicked", lambda *_: subprocess.Popen(["python3", "/opt/spore/settings/spore-display.py"], start_new_session=True, close_fds=True))

    box.pack_start(make_group([
        make_row(tr("Центр обновлений"), tr("Проверка и установка обновлений SPORE OS с GitHub"), upd_b),
        make_row(tr("Дисплей и разрешение"), tr("Настройка разрешения экрана с таймером отката"), disp_b),
    ]), False, False, 0)

    box.pack_start(make_group([
        make_row(tr("Операционная система"), None, Gtk.Label(label=os_name)),
        make_row(tr("Ядро Linux"), None, Gtk.Label(label=platform.release())),
        make_row(tr("Процессор"), None, Gtk.Label(label=cpu[:42])),
        make_row(tr("Оперативная память"), None, Gtk.Label(label=ram)),
        make_row(tr("Пользователь и хост"), None, Gtk.Label(label=f"{getpass.getuser()}@{platform.node()}")),
    ]), False, False, 0)

    util_rows = []
    for t, d, cmd in [
        (tr("Мышь и тачпад"), tr("Скорость указателя и прокрутка"), "xfce4-mouse-settings"),
        (tr("Сеансы и запуск"), tr("Автозапуск программ при входе в систему"), "xfce4-session-settings"),
    ]:
        b = Gtk.Button(label=tr("Открыть  ↗")); b.get_style_context().add_class("seg-btn")
        b.connect("clicked", lambda w, c=cmd: subprocess.Popen([c], start_new_session=True, close_fds=True))
        util_rows.append(make_row(t, d, b))
    box.pack_start(make_group(util_rows), False, False, 0)
    return box
