#!/usr/bin/env python3
import os, json, math, shutil, getpass, subprocess, gi, cairo
gi.require_version("Gtk", "3.0")
gi.require_version("GdkPixbuf", "2.0")
from gi.repository import Gtk, Gdk, GdkPixbuf, GLib
from page_bar import make_group, make_row
from settings_core import get_bar_cfg, save_bar_cfg
import sys as _sys
if "/opt/spore" not in _sys.path:
    _sys.path.insert(0, "/opt/spore")
from spore_i18n import tr, get_lang, set_lang, apply_system_locale
apply_system_locale()

PROFILE_PATH = os.path.expanduser("~/.config/spore/profile.json")
AVATAR_PATH = os.path.expanduser("~/.config/spore/avatar.png")
FACE_PATH = os.path.expanduser("~/.face")
LOCK_CFG_PATH = os.path.expanduser("~/.config/spore/lock.json")

ZONES = [
    ("Europe/Kaliningrad", "Калининград (UTC+2)"),
    ("Europe/Moscow", "Москва (UTC+3)"),
    ("Europe/Samara", "Самара (UTC+4)"),
    ("Asia/Yekaterinburg", "Екатеринбург (UTC+5)"),
    ("Asia/Novosibirsk", "Новосибирск (UTC+7)"),
    ("Asia/Vladivostok", "Владивосток (UTC+10)"),
    ("Europe/Amsterdam", "Амстердам / Берлин (UTC+1)"),
    ("Europe/London", "Лондон (UTC+0)"),
    ("America/New_York", "Нью-Йорк (UTC-5)"),
    ("Asia/Tokyo", "Токио (UTC+9)"),
]

def get_profile_cfg():
    cfg = {"display_name": getpass.getuser()}
    if os.path.exists(PROFILE_PATH):
        try: cfg.update(json.load(open(PROFILE_PATH, encoding="utf-8")))
        except Exception: pass
    return cfg

def save_profile_cfg(cfg):
    os.makedirs(os.path.dirname(PROFILE_PATH), exist_ok=True)
    json.dump(cfg, open(PROFILE_PATH, "w", encoding="utf-8"), indent=2, ensure_ascii=False)

def save_square_avatar(src_path):
    os.makedirs(os.path.dirname(AVATAR_PATH), exist_ok=True)
    try:
        from PIL import Image
        im = Image.open(src_path).convert("RGBA")
        w, h = im.size; side = min(w, h)
        im = im.crop(((w - side)//2, (h - side)//2, (w + side)//2, (h + side)//2)).resize((256, 256), Image.Resampling.LANCZOS)
        im.save(AVATAR_PATH, "PNG")
    except Exception:
        pb = GdkPixbuf.Pixbuf.new_from_file_at_scale(src_path, 256, 256, False)
        if pb: pb.savev(AVATAR_PATH, "png", [], [])
    try:
        if os.path.lexists(FACE_PATH) and os.path.islink(FACE_PATH): os.unlink(FACE_PATH)
        if not os.path.exists(FACE_PATH): os.symlink(AVATAR_PATH, FACE_PATH)
    except Exception: pass

def clear_avatar():
    for p in (AVATAR_PATH, FACE_PATH):
        try:
            if os.path.lexists(p): os.unlink(p)
        except Exception: pass

def _get_current_tz():
    try:
        if os.path.islink("/etc/localtime"):
            t = os.readlink("/etc/localtime")
            if "zoneinfo/" in t: return t.split("zoneinfo/", 1)[1]
    except Exception: pass
    return "Europe/Moscow"

def build_account_page():
    user = getpass.getuser(); prof = get_profile_cfg()
    box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=16)
    box.set_margin_top(24); box.set_margin_bottom(28); box.set_margin_start(32); box.set_margin_end(32)
    hdr = Gtk.Label(label=tr("Аккаунт")); hdr.set_xalign(0.0); hdr.get_style_context().add_class("page-title")
    box.pack_start(hdr, False, False, 0)

    ava_da = Gtk.DrawingArea(); ava_da.set_size_request(48, 48)
    def _draw_ava(w, cr):
        cr.set_antialias(cairo.ANTIALIAS_BEST); cx, cy, r = 24.0, 24.0, 22.0
        cr.save(); cr.arc(cx, cy, r, 0, 2*math.pi); cr.clip()
        ava_f = next((p for p in (AVATAR_PATH, FACE_PATH) if os.path.isfile(p)), None)
        if ava_f:
            try:
                pb = GdkPixbuf.Pixbuf.new_from_file_at_scale(ava_f, 44, 44, False)
                Gdk.cairo_set_source_pixbuf(cr, pb, 2, 2); cr.paint()
            except Exception: pass
        else:
            cr.set_source_rgba(1, 1, 1, 0.14); cr.paint()
            nm = prof.get("display_name") or user
            ini = (nm[:2] if len(nm) >= 2 else nm[:1]).upper()
            cr.select_font_face("IBM Plex Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD); cr.set_font_size(14)
            ext = cr.text_extents(ini); cr.set_source_rgba(1, 1, 1, 0.92)
            cr.move_to(cx - (ext.width/2 + ext.x_bearing), cy - (ext.height/2 + ext.y_bearing)); cr.show_text(ini)
        cr.restore(); cr.set_source_rgba(1, 1, 1, 0.28); cr.set_line_width(1.2); cr.arc(cx, cy, r, 0, 2*math.pi); cr.stroke()
    ava_da.connect("draw", _draw_ava)

    ava_ctrl = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
    b_pick = Gtk.Button(label=tr("Выбрать фото...")); b_pick.get_style_context().add_class("seg-btn")
    b_rst = Gtk.Button(label=tr("Сбросить")); b_rst.get_style_context().add_class("seg-btn")
    def _on_pick(*_):
        dlg = Gtk.FileChooserDialog(title=tr("Фото профиля"), transient_for=box.get_toplevel(), action=Gtk.FileChooserAction.OPEN)
        dlg.add_buttons(tr("Отмена"), Gtk.ResponseType.CANCEL, tr("Выбрать"), Gtk.ResponseType.OK)
        flt = Gtk.FileFilter(); flt.set_name("Images"); flt.add_mime_type("image/*"); dlg.add_filter(flt)
        if dlg.run() == Gtk.ResponseType.OK and dlg.get_filename():
            save_square_avatar(dlg.get_filename()); ava_da.queue_draw()
        dlg.destroy()
    b_pick.connect("clicked", _on_pick)
    b_rst.connect("clicked", lambda *_: (clear_avatar(), ava_da.queue_draw()))
    ava_ctrl.pack_start(b_pick, False, False, 0); ava_ctrl.pack_start(b_rst, False, False, 0)

    nick_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
    e_nick = Gtk.Entry(); e_nick.set_text(prof.get("display_name", user)); e_nick.set_width_chars(18)
    b_nick = Gtk.Button(label=tr("Сохранить")); b_nick.get_style_context().add_class("seg-btn")
    def _save_nick(*_):
        val = e_nick.get_text().strip() or user
        prof["display_name"] = val; save_profile_cfg(prof); ava_da.queue_draw()
        subprocess.run(["pkexec", "chfn", "-f", val, user], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    b_nick.connect("clicked", _save_nick)
    nick_box.pack_start(e_nick, False, False, 0); nick_box.pack_start(b_nick, False, False, 0)

    pwd_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
    e_p1 = Gtk.Entry(visibility=False, placeholder_text=tr("Новый пароль")); e_p1.set_width_chars(14)
    e_p2 = Gtk.Entry(visibility=False, placeholder_text=tr("Повтор")); e_p2.set_width_chars(14)
    b_pwd = Gtk.Button(label=tr("Изменить")); b_pwd.get_style_context().add_class("seg-btn")
    st_lbl = Gtk.Label(label=""); st_lbl.get_style_context().add_class("row-desc")
    def _save_pwd(*_):
        p1, p2 = e_p1.get_text(), e_p2.get_text()
        if not p1 or p1 != p2:
            st_lbl.set_text(tr("Пароли не совпадают")); return
        r = subprocess.run(["pkexec", "chpasswd"], input=f"{user}:{p1}\n", text=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        e_p1.set_text(""); e_p2.set_text("")
        st_lbl.set_text(tr("Пароль обновлён") if r.returncode == 0 else tr("Ошибка смены пароля"))
    b_pwd.connect("clicked", _save_pwd)
    pwd_box.pack_start(e_p1, False, False, 0); pwd_box.pack_start(e_p2, False, False, 0); pwd_box.pack_start(b_pwd, False, False, 0)

    box.pack_start(make_group([
        make_row(tr("Аватар профиля"), tr("Отображается на экране блокировки и в меню"), ava_ctrl, lead=ava_da),
        make_row(tr("Отображаемое имя"), f"{tr('Системный логин')}: {user}", nick_box),
    ]), False, False, 0)
    box.pack_start(make_group([
        make_row(tr("Пароль учётной записи"), tr("Используется для входа и подтверждения действий"), pwd_box),
        make_row(tr("Статус безопасности"), tr("Пароль хранится только в зашифрованном виде в системе"), st_lbl),
    ]), False, False, 0)
    return box

def build_lang_time_page():
    box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=16)
    box.set_margin_top(24); box.set_margin_bottom(28); box.set_margin_start(32); box.set_margin_end(32)
    hdr = Gtk.Label(label=tr("Язык и время")); hdr.set_xalign(0.0); hdr.get_style_context().add_class("page-title")
    box.pack_start(hdr, False, False, 0)

    lang_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
    for code, lbl in (("ru", "Русский"), ("en", "English"), ("de", "Deutsch")):
        btn = Gtk.Button(label=lbl); btn.get_style_context().add_class("seg-btn")
        if get_lang() == code: btn.get_style_context().add_class("seg-active")
        def _sw(_, c=code):
            set_lang(c)
            subprocess.Popen([_sys.executable, "/opt/spore/restart_ui.py", "--settings"],
                             stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                             start_new_session=True, close_fds=True)
        btn.connect("clicked", _sw); lang_box.pack_start(btn, False, False, 0)

    tz_cb = Gtk.ComboBoxText()
    cur_tz = _get_current_tz()
    for idx, (zid, zname) in enumerate(ZONES):
        tz_cb.append(zid, zname)
        if zid == cur_tz: tz_cb.set_active(idx)
    if tz_cb.get_active() < 0: tz_cb.set_active(1)
    def _on_tz(cb):
        zid = cb.get_active_id()
        if zid and os.path.isfile(f"/usr/share/zoneinfo/{zid}"):
            subprocess.Popen(["pkexec", "sh", "-c", f"ln -sf /usr/share/zoneinfo/{zid} /etc/localtime && sed -i 's|^#*TIMEZONE=.*|TIMEZONE=\"{zid}\"|' /etc/rc.conf"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            subprocess.run(["pkill", "-USR1", "-f", "[s]pore-bar.py"], stderr=subprocess.DEVNULL)
    tz_cb.connect("changed", _on_tz)

    bcfg = get_bar_cfg(); is_24 = bcfg.get("clock_24h", True)
    fmt_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6); fmt_box.get_style_context().add_class("seg-wrap")
    b24 = Gtk.Button(label=tr("24 часа")); b12 = Gtk.Button(label=tr("12 часов (AM/PM)"))
    for b in (b24, b12): b.get_style_context().add_class("seg-btn")
    (b24 if is_24 else b12).get_style_context().add_class("seg-active")
    def _set_fmt(val):
        c = get_bar_cfg(); c["clock_24h"] = val; save_bar_cfg(c)
        try:
            lcfg = json.load(open(LOCK_CFG_PATH, encoding="utf-8")) if os.path.exists(LOCK_CFG_PATH) else {}
            lcfg["clock_24h"] = val
            os.makedirs(os.path.dirname(LOCK_CFG_PATH), exist_ok=True)
            json.dump(lcfg, open(LOCK_CFG_PATH, "w", encoding="utf-8"), indent=2)
        except Exception: pass
        b24.get_style_context().add_class("seg-active") if val else b24.get_style_context().remove_class("seg-active")
        b12.get_style_context().add_class("seg-active") if not val else b12.get_style_context().remove_class("seg-active")
        subprocess.run(["pkill", "-USR1", "-f", "[s]pore-bar.py"], stderr=subprocess.DEVNULL)
    b24.connect("clicked", lambda *_: _set_fmt(True))
    b12.connect("clicked", lambda *_: _set_fmt(False))
    fmt_box.pack_start(b24, False, False, 0); fmt_box.pack_start(b12, False, False, 0)

    box.pack_start(make_group([
        make_row(tr("Язык интерфейса"), tr("Переключает язык панели, настроек и экрана блокировки"), lang_box),
    ]), False, False, 0)
    box.pack_start(make_group([
        make_row(tr("Часовой пояс"), tr("Регион для системных часов и календаря"), tz_cb),
        make_row(tr("Формат времени"), tr("Отображение часов на верхней панели и экране блокировки"), fmt_box),
    ]), False, False, 0)
    return box
