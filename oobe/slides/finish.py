#!/usr/bin/env python3
import json
import math
import re
import shutil
import subprocess
import threading
import time
from pathlib import Path
import cairo
import gi
gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
gi.require_version("GdkPixbuf", "2.0")
from gi.repository import Gtk, Gdk, GLib, GdkPixbuf
from i18n import t
from slides.install_view import RiftInstallView
from logger import log
LANG_LABELS = {"en": ("English", "en_US.UTF-8"), "ru": ("Русский", "ru_RU.UTF-8"), "de": ("Deutsch", "de_DE.UTF-8")}
XKB_LABELS = {"grp:alt_shift_toggle": "Alt + Shift", "grp:win_space_toggle": "Super + Space", "grp:caps_toggle": "Caps Lock"}
def _detect_boot_mode() -> str:
    return "UEFI (64-bit)" if Path("/sys/firmware/efi").is_dir() else "Legacy BIOS"
class FinishSlide(Gtk.Box):
    def __init__(self, state: dict, on_back_cb, on_chrome_vis_cb=None, on_done_cb=None):
        super().__init__(orientation=Gtk.Orientation.VERTICAL)
        self.state = state
        self.on_back_cb = on_back_cb
        self.on_chrome_vis_cb = on_chrome_vis_cb or (lambda _v: None)
        self.on_done_cb = on_done_cb or Gtk.main_quit
        self._installing = False
        self.set_hexpand(True)
        self.set_vexpand(True)
        self.view_stack = Gtk.Stack()
        self.view_stack.set_hexpand(True)
        self.view_stack.set_vexpand(True)
        self.view_stack.set_transition_type(Gtk.StackTransitionType.CROSSFADE)
        self.view_stack.set_transition_duration(280)
        self.pack_start(self.view_stack, True, True, 0)
        self._build_summary_view()
        self._build_confirm_view()
        self._build_install_view()
        self.refresh()
    def _build_summary_view(self):
        main_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=48)
        main_row.set_size_request(1060, 480)
        main_row.set_valign(Gtk.Align.CENTER)
        main_row.set_halign(Gtk.Align.CENTER)
        self.left_fixed = Gtk.Fixed()
        self.left_fixed.set_size_request(380, 360)
        self.left_fixed.set_valign(Gtk.Align.CENTER)
        self.lbl_eye = Gtk.Label(xalign=0, yalign=0)
        self.lbl_eye.set_size_request(380, 24)
        self.lbl_eye.get_style_context().add_class("step-eyebrow")
        self.left_fixed.put(self.lbl_eye, 8, 24)
        self.lbl_title = Gtk.Label(xalign=0, yalign=0)
        self.lbl_title.set_size_request(380, 76)
        self.lbl_title.get_style_context().add_class("step-title")
        self.left_fixed.put(self.lbl_title, 8, 54)
        self.lbl_desc = Gtk.Label(xalign=0, yalign=0)
        self.lbl_desc.set_size_request(380, 96)
        self.lbl_desc.set_line_wrap(True)
        self.lbl_desc.set_max_width_chars(38)
        self.lbl_desc.get_style_context().add_class("step-desc")
        self.left_fixed.put(self.lbl_desc, 8, 130)
        main_row.pack_start(self.left_fixed, False, False, 0)
        shell = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=13)
        shell.set_size_request(630, -1)
        shell.set_valign(Gtk.Align.CENTER)
        shell.get_style_context().add_class("profile-shell")
        hdr = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=14)
        hdr.get_style_context().add_class("profile-header-sep")
        self.av_da = Gtk.DrawingArea()
        self.av_da.set_size_request(56, 56)
        self.av_da.connect("draw", self._draw_avatar)
        hdr.pack_start(self.av_da, False, False, 0)
        u_col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        u_col.set_valign(Gtk.Align.CENTER)
        self.lbl_hdr_name = Gtk.Label(xalign=0)
        self.lbl_hdr_login = Gtk.Label(xalign=0)
        self.lbl_hdr_login.get_style_context().add_class("step-desc")
        u_col.pack_start(self.lbl_hdr_name, False, False, 0)
        u_col.pack_start(self.lbl_hdr_login, False, False, 0)
        hdr.pack_start(u_col, True, True, 0)
        self.lbl_sec_pill = Gtk.Label()
        self.lbl_sec_pill.set_valign(Gtk.Align.CENTER)
        self.lbl_sec_pill.get_style_context().add_class("device-pill")
        hdr.pack_end(self.lbl_sec_pill, False, False, 0)
        shell.pack_start(hdr, False, False, 0)
        disk_tile = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        disk_tile.get_style_context().add_class("summary-tile")
        d_top = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        self.lbl_disk_hdr = Gtk.Label(xalign=0)
        self.lbl_disk_hdr.get_style_context().add_class("step-eyebrow")
        self.lbl_disk_val = Gtk.Label(xalign=1)
        d_top.pack_start(self.lbl_disk_hdr, False, False, 0)
        d_top.pack_end(self.lbl_disk_val, True, True, 0)
        disk_tile.pack_start(d_top, False, False, 0)
        self.disk_da = Gtk.DrawingArea()
        self.disk_da.set_size_request(-1, 14)
        self.disk_da.connect("draw", self._draw_disk_scheme)
        disk_tile.pack_start(self.disk_da, False, False, 2)
        self.lbl_disk_leg = Gtk.Label(xalign=0)
        self.lbl_disk_leg.get_style_context().add_class("step-desc")
        disk_tile.pack_start(self.lbl_disk_leg, False, False, 0)
        shell.pack_start(disk_tile, False, False, 0)
        grid = Gtk.Grid(column_homogeneous=True, column_spacing=12, row_spacing=10)
        self._tile_keys, self._tile_vals = {}, {}
        for idx, key in enumerate(("sum_lang", "sum_kbd", "sum_gpu", "sum_boot")):
            tile = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=3)
            tile.get_style_context().add_class("summary-tile")
            kl = Gtk.Label(xalign=0)
            kl.get_style_context().add_class("step-eyebrow")
            vl = Gtk.Label(xalign=0)
            vl.set_ellipsize(3)
            tile.pack_start(kl, False, False, 0)
            tile.pack_start(vl, False, False, 0)
            grid.attach(tile, idx % 2, idx // 2, 1, 1)
            self._tile_keys[key], self._tile_vals[key] = kl, vl
        shell.pack_start(grid, False, False, 0)
        nav = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        nav.set_margin_top(4)
        self.btn_back = Gtk.Button()
        self.btn_back.set_size_request(136, 44)
        self.btn_back.get_style_context().add_class("btn-subtle")
        self.btn_back.connect("clicked", lambda _b: self.on_back_cb())
        self.btn_proceed = Gtk.Button()
        self.btn_proceed.set_size_request(236, 44)
        self.btn_proceed.get_style_context().add_class("btn-lime")
        self.btn_proceed.connect("clicked", self._open_confirm_screen)
        nav.pack_start(self.btn_back, False, False, 0)
        nav.pack_end(self.btn_proceed, False, False, 0)
        shell.pack_start(nav, False, False, 0)
        main_row.pack_start(shell, False, False, 0)
        self.view_stack.add_named(main_row, "summary")
    def _build_confirm_view(self):
        center = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        center.set_halign(Gtk.Align.CENTER)
        center.set_valign(Gtk.Align.CENTER)
        card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=16)
        card.set_size_request(480, -1)
        card.get_style_context().add_class("confirm-card")
        hdr = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=14)
        warn_da = Gtk.DrawingArea()
        warn_da.set_size_request(38, 38)
        warn_da.connect("draw", self._draw_warn_badge)
        self.lbl_c_title = Gtk.Label(xalign=0)
        hdr.pack_start(warn_da, False, False, 0)
        hdr.pack_start(self.lbl_c_title, True, True, 0)
        card.pack_start(hdr, False, False, 0)
        self.lbl_c_body = Gtk.Label(xalign=0)
        self.lbl_c_body.set_line_wrap(True)
        self.lbl_c_body.set_max_width_chars(48)
        self.lbl_c_body.get_style_context().add_class("step-desc")
        card.pack_start(self.lbl_c_body, False, False, 0)
        btns = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        btns.set_margin_top(8)
        self.btn_c_back = Gtk.Button()
        self.btn_c_back.set_size_request(196, 44)
        self.btn_c_back.get_style_context().add_class("btn-subtle")
        self.btn_c_back.connect("clicked", self._back_to_summary)
        self.btn_c_start = Gtk.Button()
        self.btn_c_start.set_size_request(196, 44)
        self.btn_c_start.get_style_context().add_class("btn-lime")
        self.btn_c_start.connect("clicked", self._start_installation)
        btns.pack_start(self.btn_c_back, False, False, 0)
        btns.pack_end(self.btn_c_start, False, False, 0)
        card.pack_start(btns, False, False, 0)
        center.add(card)
        self.view_stack.add_named(center, "confirm")
    def _build_install_view(self):
        self.rift_view = RiftInstallView(self.state, lambda err: self._back_to_summary() if err else self._on_finish_action())
        self.view_stack.add_named(self.rift_view, "installing")
    def _draw_warn_badge(self, _da, cr: cairo.Context):
        cx, cy = 19.0, 19.0
        cr.set_source_rgba(0.96, 0.65, 0.25, 0.22)
        cr.arc(cx, cy, 18.0, 0, math.tau)
        cr.fill()
        cr.set_source_rgb(0.98, 0.72, 0.30)
        cr.set_line_width(1.7)
        cr.move_to(cx, 8.0)
        cr.line_to(30.0, 28.0)
        cr.line_to(8.0, 28.0)
        cr.close_path()
        cr.stroke()
        cr.move_to(cx, 14.5)
        cr.line_to(cx, 21.0)
        cr.stroke()
        cr.arc(cx, 24.5, 1.2, 0, math.tau)
        cr.fill()
        return False
    def _draw_disk_scheme(self, da, cr: cairo.Context):
        alloc = da.get_allocation()
        w, h, r = float(alloc.width), float(alloc.height), 6.0
        cr.save()
        cr.new_sub_path()
        cr.arc(r, r, r, math.pi, 1.5 * math.pi)
        cr.arc(w - r, r, r, -0.5 * math.pi, 0.0)
        cr.arc(w - r, h - r, r, 0.0, 0.5 * math.pi)
        cr.arc(r, h - r, r, 0.5 * math.pi, math.pi)
        cr.close_path()
        cr.clip()
        if self._is_safe():
            cr.set_source_rgba(0.525, 0.875, 0.388, 0.45)
            cr.rectangle(0, 0, w, h)
            cr.fill()
        else:
            efi_w = max(24.0, w * 0.06)
            cr.set_source_rgb(0.35, 0.78, 0.85)
            cr.rectangle(0, 0, efi_w - 2.0, h)
            cr.fill()
            cr.set_source_rgb(0.525, 0.875, 0.388)
            cr.rectangle(efi_w, 0, w - efi_w, h)
            cr.fill()
        cr.restore()
        return False
    def _draw_avatar(self, _da, cr: cairo.Context):
        cx, cy, r = 28.0, 28.0, 26.0
        cr.save()
        cr.arc(cx, cy, r, 0, math.tau)
        cr.clip()
        src = self.state.get("avatar_path", "")
        drawn = False
        if src and not src.startswith("slot:") and Path(src).is_file():
            try:
                pb = GdkPixbuf.Pixbuf.new_from_file_at_scale(src, 52, 52, False)
                Gdk.cairo_set_source_pixbuf(cr, pb, cx - r, cy - r)
                cr.paint()
                drawn = True
            except Exception:
                pass
        if not drawn:
            cr.set_source_rgba(1.0, 1.0, 1.0, 0.06)
            cr.paint()
            cr.set_source_rgba(1.0, 1.0, 1.0, 0.50)
            cr.set_line_width(1.6)
            cr.arc(cx, cy - r * 0.22, r * 0.28, 0, math.tau)
            cr.stroke()
            cr.arc(cx, cy + r * 0.62, r * 0.52, math.pi * 1.15, math.pi * 1.85)
            cr.stroke()
        cr.restore()
        cr.set_source_rgba(0.525, 0.875, 0.388, 0.85)
        cr.set_line_width(1.5)
        cr.arc(cx, cy, r, 0, math.tau)
        cr.stroke()
        return False
    def _is_safe(self) -> bool:
        d = self.state.get("target_disk") or self.state.get("disk") or "oobe"
        m = self.state.get("part_mode") or self.state.get("disk_mode") or "erase"
        return bool(self.state.get("safe_mode")) or d == "oobe" or m == "safe"
    def _disk_texts(self, lang: str) -> tuple[str, str]:
        if self._is_safe():
            return ("Безопасный режим OOBE" if lang == "ru" else "Safe OOBE Mode"), ""
        disk = self.state.get("target_disk") or self.state.get("disk") or "/dev/sda"
        mode = self.state.get("part_mode") or self.state.get("disk_mode") or "erase"
        rp = self.state.get("manual_root_part") or self.state.get("root_part", "")
        ep = self.state.get("manual_efi_part") or self.state.get("efi_part", "")
        if lang == "ru":
            m_lbl = "Весь диск (GPT)" if mode == "erase" else f"Вручную ({rp})"
            leg = f"● EFI System: 512 МБ   ● SPORE OS Root: {disk}" if mode == "erase" else f"● Root: {rp}   ● EFI: {ep or 'Legacy BIOS'}"
        else:
            m_lbl = "Erase Entire Disk (GPT)" if mode == "erase" else f"Manual ({rp})"
            leg = f"● EFI System: 512 MB   ● SPORE OS Root: full {disk}" if mode == "erase" else f"● Root: {rp}   ● EFI: {ep or 'Legacy BIOS'}"
        return f"{disk} — {m_lbl}", leg
    def refresh(self):
        lang = self.state.get("lang", "ru")
        self.lbl_eye.set_text(t(lang, "fin_eyebrow"))
        self.lbl_title.set_text(t(lang, "fin_title"))
        self.lbl_desc.set_text(t(lang, "fin_desc"))
        self.btn_back.set_label(f"←  {t(lang, 'btn_back')}")
        self.btn_proceed.set_label(t(lang, "fin_proceed_btn"))
        dn = self.state.get("display_name") or self.state.get("full_name", "User")
        un = self.state.get("username", "user")
        self.lbl_hdr_name.set_markup(f"<span size='large' weight='bold'>{GLib.markup_escape_text(dn)}</span>")
        self.lbl_hdr_login.set_text(f"{un}@SPORE-OS")
        self.lbl_sec_pill.set_text(t(lang, "sum_sec_hint" if self.state.get("password_hint") else "sum_sec_ok"))
        self.av_da.queue_draw()
        d_val, d_leg = self._disk_texts(lang)
        self.lbl_disk_hdr.set_text(t(lang, "sum_disk_hdr"))
        self.lbl_disk_val.set_markup(f"<b>{GLib.markup_escape_text(d_val)}</b>")
        self.lbl_disk_leg.set_text(d_leg)
        self.lbl_disk_leg.set_visible(bool(d_leg))
        self.disk_da.queue_draw()
        for tk, kl in self._tile_keys.items():
            kl.set_text(t(lang, tk))
        l_name, l_loc = LANG_LABELS.get(lang, ("English", "en_US.UTF-8"))
        sec = self.state.get("second_lang", "none")
        sec_name = LANG_LABELS[sec][0] if sec in LANG_LABELS else ("Без доп. языка" if lang == "ru" else "None")
        sc_lbl = XKB_LABELS.get(self.state.get("xkb_opt", "grp:alt_shift_toggle"), "Alt + Shift")
        self._tile_vals["sum_lang"].set_markup(f"<b>{l_name} ({l_loc})</b>")
        self._tile_vals["sum_kbd"].set_markup(f"<b>{l_name} + {sec_name} ({sc_lbl})</b>" if sec in LANG_LABELS else f"<b>{l_name}</b>")
        self._tile_vals["sum_gpu"].set_markup(f"<b>{GLib.markup_escape_text(self.state.get('detected_gpu', 'Standard Graphics'))}</b>")
        self._tile_vals["sum_boot"].set_markup(f"<b>{_detect_boot_mode()}</b>")
        self.lbl_c_title.set_markup(f"<span size='large' weight='bold'>{GLib.markup_escape_text(t(lang, 'modal_title'))}</span>")
        self.btn_c_back.set_label(t(lang, "modal_back"))
        self.btn_c_start.set_label(t(lang, "modal_start"))
    def _open_confirm_screen(self, _b=None):
        lang = self.state.get("lang", "ru")
        if self._is_safe():
            self.lbl_c_body.set_text(t(lang, "modal_body_oobe"))
        else:
            disk = self.state.get("target_disk") or self.state.get("disk") or "/dev/sda"
            d_val, _ = self._disk_texts(lang)
            self.lbl_c_body.set_text(t(lang, "modal_body_disk").format(disk, d_val.split("—")[-1].strip()))
        self.on_chrome_vis_cb(False)
        self.view_stack.set_visible_child_name("confirm")
    def _back_to_summary(self, _b=None):
        self._installing = False
        self.on_chrome_vis_cb(True)
        self.view_stack.set_visible_child_name("summary")
    def _xkb_str(self) -> str:
        layouts = []
        for c in (self.state.get("lang"), self.state.get("second_lang")):
            code = "us" if c == "en" else c
            if code and code != "none" and code not in layouts:
                layouts.append(code)
        if not layouts:
            layouts = ["us", "ru"]
        elif len(layouts) == 1:
            layouts.append("ru" if layouts[0] == "us" else "us")
        return ",".join(layouts)
    def _apply_xkb(self):
        layouts = self._xkb_str()
        opt = self.state.get("xkb_opt", "grp:alt_shift_toggle") if "," in layouts else ""
        try:
            cmd = ["setxkbmap", "-layout", layouts]
            if opt:
                cmd.extend(["-option", "", "-option", opt])
            subprocess.run(cmd, check=False, timeout=3)
        except Exception as e:
            log.warning("setxkbmap skipped: %s", e)
    def _save_state_to(self, home_dir: Path):
        cfg_dir = home_dir / ".config" / "spore"
        cfg_dir.mkdir(parents=True, exist_ok=True)
        payload = {k: v for k, v in self.state.items() if k != "password"}
        (cfg_dir / "oobe.json").write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
        (cfg_dir / "profile.json").write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
        lg = self.state.get("lang", "en")
        _, lc = LANG_LABELS.get(lg, ("English", "en_US.UTF-8"))
        (cfg_dir / "lang.json").write_text(json.dumps({"lang": lg}, indent=2), encoding="utf-8")
        (cfg_dir / "locale.env").write_text(f"export LANG={lc}\nexport LC_ALL={lc}\n", encoding="utf-8")
        ap = self.state.get("avatar_path") or ""
        if ap and not ap.startswith("slot:") and Path(ap).is_file() and Path(ap) != home_dir / ".face":
            try:
                shutil.copy2(ap, home_dir / ".face")
            except Exception as e:
                log.warning("Avatar copy failed: %s", e)
        (home_dir / ".config" / "spore-welcome.done").touch()
    def _on_finish_action(self, _b=None):
        if self._is_safe():
            self.on_done_cb()
            return
        subprocess.run(["sh", "-c", "loginctl reboot || reboot -f"], check=False)
    def _run_cmd(self, cmd: list[str], inp: str | None = None, check: bool = True):
        log.info("CMD: %s", " ".join(cmd))
        res = subprocess.run(cmd, input=inp, text=True, capture_output=True)
        if check and res.returncode != 0:
            raise RuntimeError(f"{cmd[0]} failed ({res.returncode}): {(res.stderr or res.stdout).strip()[-240:]}")
        return res
    def _start_installation(self, _b=None):
        if self._installing:
            return
        self._installing = True
        self.view_stack.set_visible_child_name("installing")
        self.on_chrome_vis_cb(False)
        self.on_chrome_vis_cb(False)
        self.on_chrome_vis_cb(False)
        self.on_chrome_vis_cb(False)
        self.rift_view.start(lambda: threading.Thread(target=self._install_worker, daemon=True).start())
    def _install_worker(self):
        lang = self.state.get("lang", "ru")
        ru = (lang == "ru")
        is_safe = self._is_safe()
        try:
            if is_safe:
                mult = 2.0 if self.state.get("director_mode") else 1.0
                for st, pct, msg, delay in (
                    (1, 14, "Подготовка разделов..." if ru else "Preparing partitions (GPT / EFI)...", 2.4),
                    (2, 42, "Копирование файлов SPORE OS..." if ru else "Extracting SPORE OS system image...", 3.6),
                    (3, 68, "Настройка системы и профиля..." if ru else "Configuring user fern773 & locales...", 3.0),
                    (4, 86, "Проверка драйверов и служб..." if ru else "Configuring runit services & graphics...", 2.4),
                    (5, 97, "Обновление загрузчика..." if ru else "Installing GRUB UEFI bootloader...", 2.2),
                ):
                    self.rift_view.set_progress(st, pct, msg)
                    time.sleep(delay * mult)
                self._apply_xkb()
                self._save_state_to(Path.home())
                self.rift_view.set_finished(True)
                return
            disk = self.state.get("target_disk") or "/dev/sda"
            mode = self.state.get("part_mode") or "erase"
            user = self.state.get("username") or "user"
            passwd = self.state.get("password") or "spore"
            is_efi = Path("/sys/firmware/efi").is_dir()
            self.rift_view.set_progress(1, 5, "Разметка накопителя..." if ru else "Partitioning target drive...")
            subprocess.run(["umount", "-R", "/mnt"], check=False, capture_output=True)
            if mode == "erase":
                self._run_cmd(["wipefs", "-af", disk])
                self._run_cmd(["parted", "-s", disk, "mklabel", "gpt"])
                sep = "p" if (disk[-1].isdigit() or "nvme" in disk or "mmcblk" in disk) else ""
                if is_efi:
                    self._run_cmd(["parted", "-s", disk, "mkpart", "ESP", "fat32", "1MiB", "513MiB"])
                    self._run_cmd(["parted", "-s", disk, "set", "1", "esp", "on"])
                    self._run_cmd(["parted", "-s", disk, "mkpart", "primary", "ext4", "513MiB", "100%"])
                    efi_part, root_part = f"{disk}{sep}1", f"{disk}{sep}2"
                    self._run_cmd(["mkfs.fat", "-F32", efi_part])
                else:
                    self._run_cmd(["parted", "-s", disk, "mkpart", "grub", "1MiB", "11MiB"])
                    self._run_cmd(["parted", "-s", disk, "set", "1", "bios_grub", "on"])
                    self._run_cmd(["parted", "-s", disk, "mkpart", "primary", "ext4", "11MiB", "100%"])
                    efi_part, root_part = "", f"{disk}{sep}2"
                subprocess.run(["partprobe", disk], check=False)
                subprocess.run(["udevadm", "settle"], check=False)
                self._run_cmd(["mkfs.ext4", "-F", "-L", "SPORE_ROOT", root_part])
            else:
                root_part = self.state.get("manual_root_part") or ""
                efi_part = self.state.get("manual_efi_part") or ""
                if not root_part:
                    raise RuntimeError("Root partition not selected")
                self._run_cmd(["mkfs.ext4", "-F", "-L", "SPORE_ROOT", root_part])
            Path("/mnt").mkdir(parents=True, exist_ok=True)
            self._run_cmd(["mount", root_part, "/mnt"])
            if efi_part and is_efi:
                Path("/mnt/boot/efi").mkdir(parents=True, exist_ok=True)
                self._run_cmd(["mount", efi_part, "/mnt/boot/efi"])
            self.rift_view.set_progress(2, 16, "Копирование SPORE OS..." if ru else "Copying SPORE OS...")
            excludes = ["--exclude=/proc/*", "--exclude=/sys/*", "--exclude=/dev/*", "--exclude=/run/*", "--exclude=/mnt/*", "--exclude=/tmp/*", "--exclude=/media/*", "--exclude=/home/anon/*", "--exclude=/home/anon", "--exclude=/var/cache/xbps/*"]
            proc = subprocess.Popen(["rsync", "-aHAX", "--info=progress2", *excludes, "/", "/mnt/"], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1)
            if proc.stdout:
                for line in proc.stdout:
                    m = re.search(r"(\d+)%", line)
                    if m:
                        pv = int(m.group(1))
                        self.rift_view.set_progress(2, 16.0 + pv * 0.54, f"{'Копирование системы' if ru else 'Copying system'} ({pv}%)...")
            if proc.wait() != 0:
                raise RuntimeError("rsync failed")
            self.rift_view.set_progress(3, 72, "Настройка системы..." if ru else "Configuring system...")
            ruuid = self._run_cmd(["blkid", "-s", "UUID", "-o", "value", root_part]).stdout.strip()
            fstab = [f"UUID={ruuid} / ext4 defaults,noatime 0 1"]
            if efi_part and is_efi:
                euuid = self._run_cmd(["blkid", "-s", "UUID", "-o", "value", efi_part]).stdout.strip()
                fstab.append(f"UUID={euuid} /boot/efi vfat defaults,umask=0077 0 2")
            Path("/mnt/etc/fstab").write_text("\n".join(fstab) + "\n", encoding="utf-8")
            tz = self.state.get("timezone") or "UTC"
            tz_src = Path(f"/usr/share/zoneinfo/{tz}")
            if tz_src.is_file():
                Path("/mnt/etc/localtime").unlink(missing_ok=True)
                Path("/mnt/etc/localtime").symlink_to(f"/usr/share/zoneinfo/{tz}")
            rc_conf = Path("/mnt/etc/rc.conf")
            if rc_conf.is_file():
                rc_txt = rc_conf.read_text(encoding="utf-8")
                if "TIMEZONE=" in rc_txt:
                    rc_txt = re.sub(r'^#?TIMEZONE=.*$', f'TIMEZONE="{tz}"', rc_txt, flags=re.MULTILINE)
                else:
                    rc_txt += f'\nTIMEZONE="{tz}"\n'
                rc_conf.write_text(rc_txt, encoding="utf-8")
            Path("/mnt/etc/hostname").write_text("SPORE-OS\n", encoding="utf-8")
            if self.state.get("manual_time"):
                subprocess.run(["date", "-s", self.state["manual_time"]], check=False)
                subprocess.run(["hwclock", "--systohc"], check=False)
            subprocess.run(["xset", "s", "off", "-dpms"], check=False)
            for sub in ("dev", "proc", "sys"):
                Path(f"/mnt/{sub}").mkdir(parents=True, exist_ok=True)
                self._run_cmd(["mount", "--bind", f"/{sub}", f"/mnt/{sub}"])
            _, loc_code = LANG_LABELS.get(lang, ("English", "en_US.UTF-8"))
            self._run_cmd(["chroot", "/mnt", "useradd", "-m", "-G", "wheel,audio,video,input,storage,network", "-s", "/bin/bash", user], check=False)
            self._run_cmd(["chroot", "/mnt", "chpasswd"], inp=f"{user}:{passwd}\nroot:{passwd}\n")
            Path("/mnt/etc/sudoers.d").mkdir(parents=True, exist_ok=True)
            Path("/mnt/etc/sudoers.d/wheel").write_text("%wheel ALL=(ALL:ALL) ALL\n", encoding="utf-8")
            Path("/mnt/etc/locale.conf").write_text(f"LANG={loc_code}\n", encoding="utf-8")
            libc = Path("/mnt/etc/default/libc-locales")
            if libc.is_file():
                lt = libc.read_text(encoding="utf-8").replace(f"#{loc_code}", loc_code)
                if f"{loc_code} UTF-8" not in lt: lt += f"\n{loc_code} UTF-8\n"
                libc.write_text(lt, encoding="utf-8")
                self._run_cmd(["chroot", "/mnt", "xbps-reconfigure", "-f", "glibc-locales"], check=False)
            xdir = Path("/mnt/etc/X11/xorg.conf.d")
            xdir.mkdir(parents=True, exist_ok=True)
            (xdir / "00-keyboard.conf").write_text(f'Section "InputClass"\n    Identifier "system-keyboard"\n    MatchIsKeyboard "on"\n    Option "XkbLayout" "{self._xkb_str()}"\n    Option "XkbOptions" "{self.state.get("xkb_opt", "grp:alt_shift_toggle")}"\nEndSection\n', encoding="utf-8")
            self._save_state_to(Path(f"/mnt/home/{user}"))
            self._run_cmd(["chroot", "/mnt", "chown", "-R", f"{user}:{user}", f"/home/{user}"], check=False)
            self.rift_view.set_progress(4, 86, "Драйверы и очистка..." if ru else "Drivers & cleanup...")
            is_vm = subprocess.run(["grep", "-qiE", "qemu|kvm|vmware|virtualbox|hyper-v", "/sys/class/dmi/id/product_name"], check=False).returncode == 0
            self._run_cmd(["chroot", "/mnt", "userdel", "-r", "anon"], check=False)
            for fn in ("/mnt/etc/passwd", "/mnt/etc/shadow", "/mnt/etc/group"):
                fp = Path(fn)
                if fp.is_file():
                    fp.write_text("\n".join(l for l in fp.read_text().splitlines() if not l.startswith("anon:")) + "\n")
            ag = Path("/mnt/etc/sv/agetty-tty1/conf")
            if ag.is_file():
                ag.write_text(re.sub(r"--autologin\s+\S+", "", ag.read_text()))
            for fn in ("/mnt/etc/passwd", "/mnt/etc/shadow", "/mnt/etc/group"):
                fp = Path(fn)
                if fp.is_file():
                    fp.write_text("\n".join(l for l in fp.read_text().splitlines() if not l.startswith("anon:")) + "\n")
            ag = Path("/mnt/etc/sv/agetty-tty1/conf")
            if ag.is_file():
                ag.write_text(re.sub(r"--autologin\s+\S+", "", ag.read_text()))
            self._run_cmd(["chroot", "/mnt", "groupadd", "-f", "autologin"], check=False)
            self._run_cmd(["chroot", "/mnt", "usermod", "-aG", "autologin", user], check=False)
            for rf in ("/mnt/etc/runit/1", "/mnt/etc/runit/functions"):
                rp = Path(rf)
                if rp.is_file():
                    rt = rp.read_text(encoding="utf-8", errors="ignore")
                    rt = rt.replace("Welcome to Void!", "Welcome to SPORE OS!").replace("\033[1;33m", "\033[1;32m").replace("\x1b[1;33m", "\x1b[1;32m")
                    rp.write_text(rt, encoding="utf-8")
            Path("/mnt/etc/runit/runsvdir/default/lightdm").unlink(missing_ok=True)
            ag = Path("/mnt/etc/sv/agetty-tty1/conf")
            if ag.is_file():
                ag.write_text(f"GETTY_ARGS=\"--autologin {user} --noclear\"\nBAUD_RATE=38400\nTERM_NAME=linux\n", encoding="utf-8")
            uhome = Path(f"/mnt/home/{user}")
            (uhome / ".bash_profile").write_text("if [ -z \"$DISPLAY\" ] && [ \"$(tty)\" = \"/dev/tty1\" ]; then\n  trap '' INT\n  startx\n  logout\nfi\n", encoding="utf-8")
            (uhome / ".xinitrc").write_text("#!/bin/sh\n[ -f \"$HOME/.xprofile\" ] && . \"$HOME/.xprofile\"\nxset s off -dpms 2>/dev/null || true\nexec dbus-run-session startxfce4\n", encoding="utf-8")
            (uhome / ".xinitrc").chmod(0o755)
            for svc in ("dbus", "elogind", "udevd", "NetworkManager", "bluetoothd"):
                s_src = Path(f"/mnt/etc/sv/{svc}")
                s_dst = Path(f"/mnt/etc/runit/runsvdir/default/{svc}")
                if s_src.is_dir() and not s_dst.exists():
                    s_dst.symlink_to(f"/etc/sv/{svc}")
            if self.state.get("nvidia_gpu") and not is_vm:
                self._run_cmd(["chroot", "/mnt", "xbps-install", "-Sy", "void-repo-nonfree"], check=False)
                self._run_cmd(["chroot", "/mnt", "xbps-install", "-Sy", "nvidia"], check=False)
            for stale in ("/mnt/etc/xdg/autostart/spore-oobe.desktop", "/mnt/etc/sudoers.d/spore-live"):
                Path(stale).unlink(missing_ok=True)
            self.rift_view.set_progress(5, 95, "Установка GRUB..." if ru else "Installing GRUB...")
            if efi_part and is_efi:
                subprocess.run(["mount", "--bind", "/sys/firmware/efi/efivars", "/mnt/sys/firmware/efi/efivars"], check=False)
                self._run_cmd(["chroot", "/mnt", "grub-install", "--target=x86_64-efi", "--efi-directory=/boot/efi", "--bootloader-id=SPORE", "--removable"])
            else:
                self._run_cmd(["chroot", "/mnt", "grub-install", "--target=i386-pc", disk])
            self._run_cmd(["chroot", "/mnt", "xbps-reconfigure", "-fa"], check=False)
            Path("/mnt/usr/share/dbus-1/services/org.xfce.xfce4-notifyd.Notifications.service").unlink(missing_ok=True)
            g_def = Path("/mnt/etc/default/grub")
            if g_def.is_file():
                gt = g_def.read_text(encoding="utf-8")
                gt = re.sub(r'^GRUB_DISTRIBUTOR=.*', 'GRUB_DISTRIBUTOR="SPORE OS"', gt, flags=re.M)
                if "tsc=reliable" not in gt:
                    gt = re.sub(r'^GRUB_CMDLINE_LINUX_DEFAULT="(.*?)"', r'GRUB_CMDLINE_LINUX_DEFAULT="\1 tsc=reliable clocksource=tsc consoleblank=0"', gt, flags=re.M)
                    g_def.write_text(gt, encoding="utf-8")
            bg_dir = Path("/mnt/usr/share/backgrounds/xfce")
            if bg_dir.is_dir():
                for f in list(bg_dir.iterdir()):
                    f.unlink(missing_ok=True)
                    f.symlink_to("/opt/spore/wallpapers/official/12-serenity.jpg")
            self._run_cmd(["chroot", "/mnt", "grub-mkconfig", "-o", "/boot/grub/grub.cfg"])
            subprocess.run(["umount", "-R", "/mnt"], check=False, capture_output=True)
            self.rift_view.set_finished(False)
        except Exception as e:
            log.exception("Installation failed")
            subprocess.run(["umount", "-R", "/mnt"], check=False, capture_output=True)
            self.rift_view.set_finished(is_safe, str(e))
