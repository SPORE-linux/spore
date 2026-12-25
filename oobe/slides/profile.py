#!/usr/bin/env python3
import math
import re
import subprocess
from pathlib import Path
import cairo
import gi
gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
gi.require_version("GdkPixbuf", "2.0")
from gi.repository import Gtk, Gdk, GLib, GdkPixbuf
from i18n import t
from logger import log
RU_TO_EN = {
    "а": "a", "б": "b", "в": "v", "г": "g", "д": "d", "е": "e", "ё": "e",
    "ж": "zh", "з": "z", "и": "i", "й": "y", "к": "k", "л": "l", "м": "m",
    "н": "n", "о": "o", "п": "p", "р": "r", "с": "s", "т": "t", "у": "u",
    "ф": "f", "х": "kh", "ц": "ts", "ч": "ch", "ш": "sh", "щ": "shch",
    "ъ": "", "ы": "y", "ь": "", "э": "e", "ю": "yu", "я": "ya",
}
SLOT_PALETTES = [
    ((0.12, 0.22, 0.16), (0.53, 0.87, 0.39)),
    ((0.12, 0.17, 0.28), (0.53, 0.87, 0.39)),
    ((0.20, 0.14, 0.27), (0.74, 0.56, 0.96)),
    ((0.25, 0.17, 0.13), (0.96, 0.67, 0.42)),
    ((0.11, 0.21, 0.23), (0.38, 0.82, 0.86)),
]
def _discover_avatars() -> list[str]:
    found = []
    exts = {".png", ".jpg", ".jpeg", ".webp", ".svg"}
    for folder in (Path("/opt/spore/welcome/avatars"), Path("/home/rusl0n/spore/avatars"), Path("/usr/share/spore/avatars")):
        if folder.is_dir():
            files = [p for p in sorted(folder.rglob("*")) if p.is_file() and p.suffix.lower() in exts]
            if files:
                found = [str(p) for p in files]
                break
    return found[:5]
class ProfileSlide(Gtk.Box):
    def __init__(self, state: dict, on_back_cb, on_next_cb):
        super().__init__(orientation=Gtk.Orientation.HORIZONTAL, spacing=56)
        self.state = state
        self.on_back_cb = on_back_cb
        self.on_next_cb = on_next_cb
        self._av_das: list[Gtk.DrawingArea] = []
        self._login_edited = False
        self._pass_shown = False
        self.presets = _discover_avatars()
        slots = [self.presets[i] if i < len(self.presets) else f"slot:{i}" for i in range(5)]
        self.state["hostname"] = "SPORE-OS"
        self.state.setdefault("display_name", "")
        self.state.setdefault("username", "")
        self.state.setdefault("password", "")
        self.state.setdefault("password_hint", "")
        self.state.setdefault("avatar_path", slots[0])
        self.set_size_request(1000, 480)
        self.set_valign(Gtk.Align.CENTER)
        self.set_halign(Gtk.Align.CENTER)
        self.left_fixed = Gtk.Fixed()
        self.left_fixed.set_size_request(410, 360)
        self.left_fixed.set_valign(Gtk.Align.CENTER)
        self.lbl_eye = Gtk.Label(xalign=0, yalign=0)
        self.lbl_eye.set_size_request(410, 24)
        self.lbl_eye.get_style_context().add_class("step-eyebrow")
        self.left_fixed.put(self.lbl_eye, 12, 24)
        self.lbl_title = Gtk.Label(xalign=0, yalign=0)
        self.lbl_title.set_size_request(410, 76)
        self.lbl_title.get_style_context().add_class("step-title")
        self.left_fixed.put(self.lbl_title, 12, 54)
        self.lbl_desc = Gtk.Label(xalign=0, yalign=0)
        self.lbl_desc.set_size_request(410, 96)
        self.lbl_desc.set_line_wrap(True)
        self.lbl_desc.set_max_width_chars(40)
        self.lbl_desc.get_style_context().add_class("step-desc")
        self.left_fixed.put(self.lbl_desc, 12, 130)
        self.pack_start(self.left_fixed, False, False, 0)
        shell = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        shell.set_size_request(520, -1)
        shell.set_valign(Gtk.Align.CENTER)
        shell.get_style_context().add_class("profile-shell")
        hdr = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=14)
        hdr.get_style_context().add_class("profile-header-sep")
        self.av_da = Gtk.DrawingArea()
        self.av_da.set_size_request(54, 54)
        self.av_da.connect("draw", self._draw_main_avatar)
        hdr.pack_start(self.av_da, False, False, 0)
        av_info = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        av_info.set_valign(Gtk.Align.CENTER)
        self.lbl_preview_name = Gtk.Label(xalign=0)
        self.lbl_preview_name.set_ellipsize(3)
        self.lbl_preview_host = Gtk.Label(xalign=0)
        self.lbl_preview_host.set_ellipsize(3)
        self.lbl_preview_host.get_style_context().add_class("step-desc")
        av_info.pack_start(self.lbl_preview_name, False, False, 0)
        av_info.pack_start(self.lbl_preview_host, False, False, 0)
        hdr.pack_start(av_info, True, True, 0)
        dev_badge = Gtk.Label(label="SPORE-OS")
        dev_badge.set_valign(Gtk.Align.CENTER)
        dev_badge.get_style_context().add_class("device-pill")
        hdr.pack_end(dev_badge, False, False, 0)
        shell.pack_start(hdr, False, False, 0)
        av_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=16)
        av_row.set_halign(Gtk.Align.CENTER)
        for item in slots:
            eb = Gtk.EventBox()
            da = Gtk.DrawingArea()
            da.set_size_request(44, 44)
            da.connect("draw", self._draw_item_avatar, item)
            eb.add(da)
            eb.connect("button-press-event", self._on_pick_preset, item)
            av_row.pack_start(eb, False, False, 0)
            self._av_das.append(da)
        shell.pack_start(av_row, False, False, 0)
        n_grid = Gtk.Grid(column_homogeneous=True, column_spacing=12, row_spacing=4)
        self.lbl_name_field = Gtk.Label(xalign=0)
        self.lbl_name_field.get_style_context().add_class("step-eyebrow")
        self.lbl_login_field = Gtk.Label(xalign=0)
        self.lbl_login_field.get_style_context().add_class("step-eyebrow")
        self.ent_name = Gtk.Entry()
        self.ent_name.set_max_length(32)
        self.ent_name.set_size_request(-1, 44)
        self.ent_name.set_placeholder_text("Fern")
        self.ent_name.get_style_context().add_class("spore-input")
        self.ent_name.connect("changed", self._on_name_changed)
        self.ent_login = Gtk.Entry()
        self.ent_login.set_max_length(24)
        self.ent_login.set_size_request(-1, 44)
        self.ent_login.set_placeholder_text("fern")
        self.ent_login.get_style_context().add_class("spore-input")
        self.ent_login.connect("changed", self._on_login_changed)
        n_grid.attach(self.lbl_name_field, 0, 0, 1, 1)
        n_grid.attach(self.lbl_login_field, 1, 0, 1, 1)
        n_grid.attach(self.ent_name, 0, 1, 1, 1)
        n_grid.attach(self.ent_login, 1, 1, 1, 1)
        shell.pack_start(n_grid, False, False, 0)
        p_grid = Gtk.Grid(column_homogeneous=True, column_spacing=12, row_spacing=4)
        self.lbl_pass1 = Gtk.Label(xalign=0)
        self.lbl_pass1.get_style_context().add_class("step-eyebrow")
        self.lbl_pass2 = Gtk.Label(xalign=0)
        self.lbl_pass2.get_style_context().add_class("step-eyebrow")
        self.ent_pass1 = Gtk.Entry()
        self.ent_pass1.set_size_request(-1, 44)
        self.ent_pass1.set_visibility(False)
        self.ent_pass1.set_placeholder_text("••••••••")
        self.ent_pass1.set_icon_from_icon_name(Gtk.EntryIconPosition.SECONDARY, "view-reveal-symbolic")
        self.ent_pass1.connect("icon-press", self._toggle_pass_vis)
        self.ent_pass1.get_style_context().add_class("spore-input")
        self.ent_pass1.connect("changed", self._on_changed)
        self.ent_pass2 = Gtk.Entry()
        self.ent_pass2.set_size_request(-1, 44)
        self.ent_pass2.set_visibility(False)
        self.ent_pass2.set_placeholder_text("••••••••")
        self.ent_pass2.get_style_context().add_class("spore-input")
        self.ent_pass2.connect("changed", self._on_changed)
        p_grid.attach(self.lbl_pass1, 0, 0, 1, 1)
        p_grid.attach(self.lbl_pass2, 1, 0, 1, 1)
        p_grid.attach(self.ent_pass1, 0, 1, 1, 1)
        p_grid.attach(self.ent_pass2, 1, 1, 1, 1)
        shell.pack_start(p_grid, False, False, 0)
        self.lbl_err = Gtk.Label(xalign=0)
        self.lbl_err.set_size_request(-1, 18)
        shell.pack_start(self.lbl_err, False, False, 0)
        nav = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        self.btn_back = Gtk.Button()
        self.btn_back.set_size_request(132, 44)
        self.btn_back.get_style_context().add_class("btn-subtle")
        self.btn_back.connect("clicked", lambda _b: self.on_back_cb())
        self.btn_next = Gtk.Button()
        self.btn_next.set_size_request(176, 44)
        self.btn_next.get_style_context().add_class("btn-lime")
        self.btn_next.connect("clicked", self._on_next_clicked)
        nav.pack_start(self.btn_back, False, False, 0)
        nav.pack_end(self.btn_next, False, False, 0)
        shell.pack_start(nav, False, False, 0)
        self.pack_start(shell, False, False, 0)
        for ent in (self.ent_name, self.ent_login, self.ent_pass1, self.ent_pass2):
            ent.connect("key-press-event", self._on_entry_key)
        self.refresh()
    def _toggle_pass_vis(self, _entry, _pos, _event):
        self._pass_shown = not self._pass_shown
        self.ent_pass1.set_visibility(self._pass_shown)
        self.ent_pass2.set_visibility(self._pass_shown)
        ico = "view-conceal-symbolic" if self._pass_shown else "view-reveal-symbolic"
        self.ent_pass1.set_icon_from_icon_name(Gtk.EntryIconPosition.SECONDARY, ico)
    def _on_entry_key(self, entry: Gtk.Entry, event):
        GLib.idle_add(self._on_changed, None)
        if not (event.state & Gdk.ModifierType.CONTROL_MASK):
            return False
        kc = event.hardware_keycode
        if kc == 38:
            entry.select_region(0, -1)
            return True
        if kc == 54:
            entry.emit("copy-clipboard")
            return True
        if kc == 55:
            entry.emit("paste-clipboard")
            return True
        if kc == 53:
            entry.emit("cut-clipboard")
            return True
        return False
    def _on_next_clicked(self, _b):
        log.info("ProfileSlide: CONTINUE clicked -> user=%s@SPORE-OS", self.state.get("username"))
        self.on_next_cb()
    @staticmethod
    def _convert_ru_to_en(text: str) -> str:
        out = []
        for ch in text:
            low = ch.lower()
            if low in RU_TO_EN:
                out.append(RU_TO_EN[low])
            elif ("a" <= low <= "z") or ("0" <= ch <= "9") or ch in (" ", "_", "-"):
                out.append(low)
        return "".join(out)
    @classmethod
    def _make_login(cls, name: str) -> str:
        tr = cls._convert_ru_to_en(name)
        s = re.sub(r"[^a-z0-9_-]+", "-", tr.strip().lower()).strip("-_")
        if s and not ("a" <= s[0] <= "z"):
            s = "u" + s
        return s[:24].rstrip("-_")
    def _on_name_changed(self, _e):
        if not self._login_edited:
            auto = self._make_login(self.ent_name.get_text())
            self.ent_login.handler_block_by_func(self._on_login_changed)
            self.ent_login.set_text(auto)
            self.ent_login.handler_unblock_by_func(self._on_login_changed)
        self._on_changed(None)
    def _on_login_changed(self, _e):
        self._login_edited = bool(self.ent_login.get_text().strip())
        self._on_changed(None)
    def refresh(self):
        lang = self.state["lang"]
        self.lbl_eye.set_text(t(lang, "prof_eyebrow"))
        self.lbl_title.set_text(t(lang, "prof_title"))
        self.lbl_desc.set_text(t(lang, "prof_desc"))
        self.lbl_name_field.set_text("ИМЯ (ОТОБРАЖАЕМОЕ)" if lang == "ru" else "DISPLAY NAME")
        self.lbl_login_field.set_text("ЛОГИН (UNIX)" if lang == "ru" else "USERNAME (LOGIN)")
        self.lbl_pass1.set_text(t(lang, "prof_pass_lbl"))
        self.lbl_pass2.set_text(t(lang, "prof_pass2_lbl"))
        self.btn_back.set_label(f"←  {t(lang, 'btn_back')}")
        self.btn_next.set_label(t(lang, "btn_continue"))
        self._on_changed(None)
    def _set_entry_err(self, entry: Gtk.Entry, has_err: bool):
        ctx = entry.get_style_context()
        ctx.remove_class("spore-input-err")
        ctx.remove_class("spore-input")
        ctx.add_class("spore-input-err" if has_err else "spore-input")
    def _on_changed(self, _e):
        lang = self.state["lang"]
        raw_name = self.ent_name.get_text().strip()
        login = self.ent_login.get_text().strip().lower()
        p1 = self.ent_pass1.get_text()
        p2 = self.ent_pass2.get_text()
        self.state["display_name"] = raw_name or login or "User"
        self.state["username"] = login or "user"
        self.state["hostname"] = "SPORE-OS"
        self.state["password"] = p1
        self.state["password_hint"] = ""
        login_ok = bool(login) and bool(re.match(r"^[a-z][a-z0-9_-]{0,23}$", login))
        len_ok = len(p1) >= 4
        match_ok = (len(p1) > 0) and (p1 == p2)
        caps_on = False
        try:
            keymap = Gdk.Keymap.get_default()
            if keymap:
                caps_on = keymap.get_caps_lock_state()
        except Exception:
            pass
        err_msg = ""
        if login and not login_ok:
            err_msg = ("Логин: только латиница, цифры, _ и -" if lang == "ru" else "Login: Latin letters, digits, _ and - only")
        elif p1 and not len_ok:
            err_msg = t(lang, "err_short")
        elif p2 and not match_ok:
            err_msg = t(lang, "err_mismatch")
        elif caps_on and (self.ent_pass1.has_focus() or self.ent_pass2.has_focus()):
            err_msg = ("Включён Caps Lock" if lang == "ru" else "Caps Lock is on")
        self._set_entry_err(self.ent_login, bool(login) and not login_ok)
        self._set_entry_err(self.ent_pass1, bool(p1) and not len_ok)
        self._set_entry_err(self.ent_pass2, bool(p2) and not match_ok)
        can_go = bool(login_ok and len_ok and match_ok)
        color = "#ffd166" if (not err_msg or "Caps" in err_msg) else "#ff8a84"
        self.lbl_err.set_markup(f"<span foreground='{color}' size='small'>{GLib.markup_escape_text(err_msg)}</span>" if err_msg else "")
        self.btn_next.set_sensitive(can_go)
        ph_user = "Новый пользователь" if lang == "ru" else ("Neuer Benutzer" if lang == "de" else "New User")
        self.lbl_preview_name.set_markup(f"<span size='large' weight='bold'>{GLib.markup_escape_text(raw_name or ph_user)}</span>")
        self.lbl_preview_host.set_text(f"{login or 'user'}@SPORE-OS")
        self.av_da.queue_draw()
    def _on_pick_preset(self, _w, _e, item: str):
        self.state["avatar_path"] = item
        self.av_da.queue_draw()
        for da in self._av_das:
            da.queue_draw()
    def _paint_spore_slot(self, cr: cairo.Context, cx: float, cy: float, r: float, idx: int):
        c_bg, c_orb = SLOT_PALETTES[idx % len(SLOT_PALETTES)]
        cr.set_source_rgb(*c_bg)
        cr.paint()
        for dx, dy, rad in ((-0.26, 0.08, 0.34), (0.24, -0.28, 0.20), (0.30, 0.26, 0.14)):
            ox, oy, orad = cx + r * dx, cy + r * dy, r * rad
            g = cairo.RadialGradient(ox - orad * 0.25, oy - orad * 0.25, orad * 0.1, ox, oy, orad)
            g.add_color_stop_rgb(0.0, 1.0, 1.0, 1.0)
            g.add_color_stop_rgb(1.0, *c_orb)
            cr.set_source(g)
            cr.arc(ox, oy, orad, 0, math.tau)
            cr.fill()
    def _paint_circle_avatar(self, cr: cairo.Context, cx: float, cy: float, r: float, source: str, selected: bool):
        cr.save()
        cr.arc(cx, cy, r, 0, math.tau)
        cr.clip()
        drawn = False
        if source and not source.startswith("slot:") and Path(source).is_file():
            try:
                sz = int(r * 2)
                raw = GdkPixbuf.Pixbuf.new_from_file(source)
                ow, oh = raw.get_width(), raw.get_height()
                side = min(ow, oh)
                cropped = raw.new_subpixbuf((ow - side) // 2, (oh - side) // 2, side, side)
                pb = cropped.scale_simple(sz, sz, GdkPixbuf.InterpType.HYPER)
                Gdk.cairo_set_source_pixbuf(cr, pb, cx - r, cy - r)
                cr.get_source().set_filter(cairo.FILTER_BEST)
                cr.paint()
                drawn = True
            except Exception:
                pass
        if not drawn:
            slot_idx = int(source.split(":")[1]) if source.startswith("slot:") else 0
            self._paint_spore_slot(cr, cx, cy, r, slot_idx)
        cr.restore()
        cr.set_source_rgba(0.525, 0.875, 0.388, 0.95) if selected else cr.set_source_rgba(1.0, 1.0, 1.0, 0.14)
        cr.set_line_width(2.0 if selected else 1.0)
        cr.arc(cx, cy, r, 0, math.tau)
        cr.stroke()
    def _draw_main_avatar(self, _da, cr: cairo.Context):
        self._paint_circle_avatar(cr, 27.0, 27.0, 25.0, self.state.get("avatar_path", "slot:0"), False)
        return False
    def _draw_item_avatar(self, _da, cr: cairo.Context, item: str):
        self._paint_circle_avatar(cr, 22.0, 22.0, 20.5, item, self.state.get("avatar_path") == item)
        return False
