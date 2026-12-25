#!/usr/bin/env python3
import json
import shutil
from pathlib import Path
import subprocess
import cairo
import gi

gi.require_version("Gtk", "3.0")
gi.require_version("GdkPixbuf", "2.0")
from gi.repository import Gtk, GdkPixbuf
from i18n import t
from logger import log

DISK_STR = {
    "en": (
        "ALLOCATION MODE", "Install Alongside", "Erase Entire Disk", "Manual (cfdisk)",
        "SPACE FOR SPORE OS", "Existing data", "SPORE OS",
        "Auto-detected GPU", "drivers configured automatically",
        "Safe OOBE Mode", "No disk changes — only system & profile configs applied.",
        "Alongside / Shrink unavailable", "Automatic partition shrinking is disabled to protect existing data. Use Manual (cfdisk) or Erase Disk.",
        "Warning: {} will be wiped", "All partitions and files on this drive will be permanently erased (GPT: 512M EFI + Root).",
        "Manual partitioning on {}", "Open cfdisk to prepare partitions, then pick Root & EFI below.",
    ),
    "ru": (
        "РЕЖИМ РАЗМЕТКИ", "Рядом (сжать раздел)", "Весь диск (очистить)", "Вручную (cfdisk)",
        "МЕСТО ПОД SPORE OS", "Текущие данные", "SPORE OS",
        "Видеокарта определена", "драйверы настроены",
        "Безопасный режим OOBE", "Диск не затрагивается — применяются только настройки системы и профиля.",
        "Сжатие разделов отключено", "Автоматическое сжатие отключено для защиты данных. Выберите «Вручную (cfdisk)» или «Весь диск».",
        "Внимание: диск {} будет очищен", "Все разделы на накопителе будут удалены (GPT: 512 МБ EFI + Root ext4).",
        "Ручная разметка {}", "Откройте cfdisk, создайте разделы и выберите Root и EFI ниже.",
    ),
    "de": (
        "SPEICHERZUWEISUNG", "Daneben installieren", "Gesamtes Laufwerk", "Manuell (cfdisk)",
        "PLATZ FÜR SPORE OS", "Vorhandene Daten", "SPORE OS",
        "GPU erkannt", "Treiber konfiguriert",
        "Sicherer OOBE-Modus", "Keine Änderungen am Laufwerk — nur System- & Profileinstellungen.",
        "Verkleinern deaktiviert", "Automatisches Verkleinern ist zum Schutz Ihrer Daten deaktiviert. Nutzen Sie Manuell (cfdisk).",
        "Warnung: {} wird gelöscht", "Alle Partitionen auf diesem Laufwerk werden gelöscht (GPT: 512 MB EFI + Root).",
        "Manuell auf {}", "Starten Sie cfdisk und wählen Sie unten Root- und EFI-Partition aus.",
    ),
}

def detect_gpu() -> tuple[str, bool]:
    try:
        out = subprocess.check_output(["lspci"], text=True, timeout=2)
        for line in out.splitlines():
            low = line.lower()
            if "vga" in low or "3d controller" in low or "display controller" in low:
                desc = line.split(":", 2)[-1].strip()
                short = desc.split("[")[-1].rstrip("]") if "[" in desc else desc[:40]
                return short, ("nvidia" in low)
    except Exception:
        pass
    return "Standard Graphics", False

def _load_drive_icon(size: int = 32):
    for p in ("/opt/spore/icons/disks/drive-harddisk.svg", "/opt/spore/installer/icons/drive-harddisk.svg"):
        if Path(p).is_file():
            try:
                return GdkPixbuf.Pixbuf.new_from_file_at_scale(p, size, size, True)
            except Exception:
                pass
    return None

def scan_storage() -> list[dict]:
    items = []
    try:
        raw = subprocess.check_output(["lsblk", "-b", "-J", "-o", "NAME,SIZE,MODEL,TRAN,TYPE,FSTYPE,LABEL"], text=True, timeout=2)
        data = json.loads(raw)
        for dev in data.get("blockdevices", []):
            name = dev.get("name", "")
            if dev.get("type") != "disk" or name.startswith(("zram", "loop", "ram", "sr", "fd")):
                continue
            total_gb = max(16.0, round(int(dev.get("size", 0)) / (1024 ** 3), 1))
            bus = (dev.get("tran") or "DISK").upper()
            model = (dev.get("model") or "Storage Drive").strip()
            children = dev.get("children") or []
            parts = []
            for c in children:
                cname = c.get("name", "")
                if not cname:
                    continue
                c_gb = round(int(c.get("size", 0)) / (1024 ** 3), 1)
                c_fs = (c.get("fstype") or "raw").upper()
                c_lbl = c.get("label") or ""
                parts.append({
                    "dev": f"/dev/{cname}",
                    "fstype": (c.get("fstype") or "").lower(),
                    "label": f"/dev/{cname} ({c_gb} GB • {c_fs}{' • ' + c_lbl if c_lbl else ''})",
                })
            items.append({
                "dev": f"/dev/{name}", "title": f"/dev/{name}",
                "sub": f"{bus} • {model}", "badge": f"{total_gb} GB",
                "total_gb": total_gb, "has_parts": len(parts) > 0, "partitions": parts,
            })
    except Exception as e:
        log.warning("lsblk JSON scan failed: %s", e)
    return items

class InstallDiskSlide(Gtk.Box):
    def __init__(self, state: dict, on_back_cb, on_next_cb):
        super().__init__(orientation=Gtk.Orientation.HORIZONTAL, spacing=60)
        self.state = state
        self.on_next_cb = on_next_cb
        self._cards, self._mode_btns = {}, {}
        self.disks = scan_storage()
        gpu_name, is_nv = detect_gpu()
        self.state.setdefault("target_disk", self.disks[0]["dev"])
        self.state.setdefault("part_mode", "erase")
        self.state.setdefault("alloc_gb", 64)
        self.state.setdefault("manual_root_part", "")
        self.state.setdefault("manual_efi_part", "")
        self.state["detected_gpu"] = gpu_name
        self.state["nvidia_gpu"] = is_nv
        pb = _load_drive_icon(32)

        self.set_size_request(1020, 480)
        self.set_valign(Gtk.Align.START)
        self.set_margin_top(175)
        self.set_halign(Gtk.Align.CENTER)

        self.left_fixed = Gtk.Fixed()
        self.left_fixed.set_size_request(440, 420)
        self.left_fixed.set_valign(Gtk.Align.START)

        self.lbl_eye = Gtk.Label(xalign=0, yalign=0); self.lbl_eye.set_size_request(440, 24)
        self.lbl_eye.get_style_context().add_class("step-eyebrow"); self.left_fixed.put(self.lbl_eye, 16, 20)
        self.lbl_title = Gtk.Label(xalign=0, yalign=0); self.lbl_title.set_size_request(440, 76)
        self.lbl_title.get_style_context().add_class("step-title"); self.left_fixed.put(self.lbl_title, 16, 50)
        self.lbl_desc = Gtk.Label(xalign=0, yalign=0); self.lbl_desc.set_size_request(440, 82)
        self.lbl_desc.set_line_wrap(True); self.lbl_desc.set_max_width_chars(44)
        self.lbl_desc.get_style_context().add_class("step-desc"); self.left_fixed.put(self.lbl_desc, 16, 126)

        self.warn_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=5)
        self.warn_box.set_size_request(416, 104)
        self.warn_box.get_style_context().add_class("opt-card")
        self.lbl_warn_title = Gtk.Label(xalign=0, yalign=0)
        self.lbl_warn_sub = Gtk.Label(xalign=0, yalign=0); self.lbl_warn_sub.set_size_request(380, 56)
        self.lbl_warn_sub.set_line_wrap(True); self.lbl_warn_sub.set_max_width_chars(44)
        self.lbl_warn_sub.get_style_context().add_class("step-desc")
        self.warn_box.pack_start(self.lbl_warn_title, False, False, 0)
        self.warn_box.pack_start(self.lbl_warn_sub, False, False, 0)
        self.left_fixed.put(self.warn_box, 16, 224)
        self.pack_start(self.left_fixed, False, False, 0)

        right = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        right.set_size_request(500, 470)
        right.set_valign(Gtk.Align.START)
        right.set_margin_top(16)

        for d in self.disks[:3]:
            eb = Gtk.EventBox()
            card = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=14)
            card.set_size_request(500, 62)
            card.get_style_context().add_class("opt-card")

            win_box = Gtk.Box(); win_box.set_size_request(42, 42); win_box.set_valign(Gtk.Align.CENTER)
            win_box.get_style_context().add_class("icon-window")
            if pb:
                img = Gtk.Image.new_from_pixbuf(pb); img.set_halign(Gtk.Align.CENTER); img.set_valign(Gtk.Align.CENTER)
                win_box.pack_start(img, True, True, 0)
            card.pack_start(win_box, False, False, 0)

            txt_col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2); txt_col.set_valign(Gtk.Align.CENTER)
            lt = Gtk.Label(xalign=0); lt.set_markup(f"<span size='large' weight='bold'>{d['title']}</span>")
            ls = Gtk.Label(label=d["sub"], xalign=0); ls.get_style_context().add_class("step-desc")
            txt_col.pack_start(lt, False, False, 0); txt_col.pack_start(ls, False, False, 0)
            card.pack_start(txt_col, True, True, 0)

            badge = Gtk.Label(label=d["badge"], xalign=1); badge.set_valign(Gtk.Align.CENTER)
            badge.get_style_context().add_class("step-eyebrow")
            card.pack_end(badge, False, False, 4)

            eb.add(card); eb.connect("button-press-event", self._on_pick, d["dev"])
            right.pack_start(eb, False, False, 0)
            self._cards[d["dev"]] = card

        self.lbl_mode = Gtk.Label(xalign=0); self.lbl_mode.set_margin_top(4); self.lbl_mode.get_style_context().add_class("step-eyebrow")
        right.pack_start(self.lbl_mode, False, False, 0)

        self.m_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        for mode in ("shrink", "erase", "manual"):
            b = Gtk.Button(); b.get_style_context().add_class("chip-btn"); b.connect("clicked", self._on_mode, mode)
            self.m_row.pack_start(b, True, True, 0); self._mode_btns[mode] = b
        right.pack_start(self.m_row, False, False, 0)

        # Панель ручной разметки (cfdisk + выбор Root и EFI разделов)
        self.manual_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        self.manual_box.get_style_context().add_class("opt-card")
        self.manual_box.set_no_show_all(True)

        m_top = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        self.btn_cfdisk = Gtk.Button(label="Open cfdisk")
        self.btn_cfdisk.get_style_context().add_class("chip-btn")
        self.btn_cfdisk.connect("clicked", self._launch_cfdisk)
        self.btn_rescan = Gtk.Button(label="↻")
        self.btn_rescan.set_size_request(40, -1)
        self.btn_rescan.get_style_context().add_class("chip-btn")
        self.btn_rescan.connect("clicked", lambda _b: self._reload_partitions())
        m_top.pack_start(self.btn_cfdisk, True, True, 0)
        m_top.pack_end(self.btn_rescan, False, False, 0)
        self.manual_box.pack_start(m_top, False, False, 0)

        p_grid = Gtk.Grid(column_homogeneous=True, column_spacing=8, row_spacing=4)
        self.lbl_root_p = Gtk.Label(xalign=0); self.lbl_root_p.get_style_context().add_class("step-eyebrow")
        self.lbl_efi_p = Gtk.Label(xalign=0); self.lbl_efi_p.get_style_context().add_class("step-eyebrow")
        self.cmb_root = Gtk.ComboBoxText()
        self.cmb_root.connect("changed", self._on_part_combo_changed)
        self.cmb_efi = Gtk.ComboBoxText()
        self.cmb_efi.connect("changed", self._on_part_combo_changed)
        p_grid.attach(self.lbl_root_p, 0, 0, 1, 1); p_grid.attach(self.lbl_efi_p, 1, 0, 1, 1)
        p_grid.attach(self.cmb_root, 0, 1, 1, 1); p_grid.attach(self.cmb_efi, 1, 1, 1, 1)
        self.manual_box.pack_start(p_grid, False, False, 0)
        right.pack_start(self.manual_box, False, False, 0)

        self.alloc_card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        self.alloc_card.set_size_request(500, 82); self.alloc_card.get_style_context().add_class("opt-card")
        hdr_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL)
        self.lbl_alloc_hdr = Gtk.Label(xalign=0); self.lbl_alloc_hdr.get_style_context().add_class("step-eyebrow")
        self.lbl_alloc_val = Gtk.Label(xalign=1)
        hdr_row.pack_start(self.lbl_alloc_hdr, True, True, 0); hdr_row.pack_end(self.lbl_alloc_val, False, False, 0)
        self.alloc_card.pack_start(hdr_row, False, False, 0)

        self.alloc_da = Gtk.DrawingArea(); self.alloc_da.set_size_request(-1, 34)
        self.alloc_da.connect("draw", self._draw_alloc_bar)
        self.alloc_card.pack_start(self.alloc_da, False, False, 4)
        right.pack_start(self.alloc_card, False, False, 0)

        bot_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12); bot_row.set_margin_top(6)
        self.lbl_gpu_auto = Gtk.Label(xalign=0); self.lbl_gpu_auto.get_style_context().add_class("step-desc")
        bot_row.pack_start(self.lbl_gpu_auto, True, True, 0)

        self.btn_next = Gtk.Button(); self.btn_next.set_size_request(176, 44)
        self.btn_next.get_style_context().add_class("btn-lime"); self.btn_next.connect("clicked", self._on_continue_clicked)
        bot_row.pack_end(self.btn_next, False, False, 0)
        right.pack_start(bot_row, False, False, 0)

        self.pack_start(right, False, False, 0)
        self.refresh()

    def _launch_cfdisk(self, _b):
        dev = self.state.get("target_disk")
        if not dev or dev == "oobe":
            return
        for term in ("alacritty", "kitty", "xfce4-terminal", "xterm"):
            if shutil.which(term):
                try:
                    subprocess.Popen([term, "-e", "cfdisk", dev])
                    return
                except Exception as e:
                    log.warning("Failed to launch %s: %s", term, e)

    def _reload_partitions(self):
        cur = self.state.get("target_disk")
        self.disks = scan_storage()
        self.state["target_disk"] = cur
        self._populate_part_combos()
        self._sync()

    def _populate_part_combos(self):
        d = self._cur_disk()
        parts = d.get("partitions") or []
        self.cmb_root.handler_block_by_func(self._on_part_combo_changed)
        self.cmb_efi.handler_block_by_func(self._on_part_combo_changed)
        self.cmb_root.remove_all()
        self.cmb_efi.remove_all()
        self.cmb_efi.append("", "None (Legacy BIOS)")
        for p in parts:
            self.cmb_root.append(p["dev"], p["label"])
            self.cmb_efi.append(p["dev"], p["label"])
        if parts:
            if not self.state.get("manual_root_part"):
                self.state["manual_root_part"] = parts[-1]["dev"]
            self.cmb_root.set_active_id(self.state["manual_root_part"])
            if self.cmb_root.get_active_id() is None:
                self.cmb_root.set_active(0)
                self.state["manual_root_part"] = self.cmb_root.get_active_id() or ""
            efi_guess = next((p["dev"] for p in parts if p["fstype"] in ("vfat", "fat32")), "")
            self.cmb_efi.set_active_id(self.state.get("manual_efi_part") or efi_guess)
            self.state["manual_efi_part"] = self.cmb_efi.get_active_id() or ""
        else:
            self.state["manual_root_part"] = ""
            self.state["manual_efi_part"] = ""
            self.cmb_efi.set_active(0)
        self.cmb_root.handler_unblock_by_func(self._on_part_combo_changed)
        self.cmb_efi.handler_unblock_by_func(self._on_part_combo_changed)

    def _on_part_combo_changed(self, _w):
        self.state["manual_root_part"] = self.cmb_root.get_active_id() or ""
        self.state["manual_efi_part"] = self.cmb_efi.get_active_id() or ""
        self._sync()

    def _on_continue_clicked(self, _b):
        cur = self.state.get("target_disk")
        mode = self.state.get("part_mode")
        if cur != "oobe" and mode == "erase":
            lang = self.state["lang"]
            titles = {"ru": f"Очистить весь диск {cur}?", "en": f"Erase entire drive {cur}?", "de": f"Gesamtes Laufwerk {cur} löschen?"}
            bodies = {
                "ru": "Все разделы, операционные системы и личные файлы на этом накопителе будут безвозвратно удалены перед установкой SPORE OS.",
                "en": "All partitions, operating systems, and personal files on this drive will be permanently deleted before installing SPORE OS.",
                "de": "Alle Partitionen, Betriebssysteme und persönlichen Dateien auf diesem Laufwerk werden unwiderruflich gelöscht.",
            }
            c_btns = {"ru": "Отмена", "en": "Cancel", "de": "Abbrechen"}
            ok_btns = {"ru": "Очистить и продолжить", "en": "Erase & Continue", "de": "Löschen & Weiter"}
            dlg = Gtk.MessageDialog(
                transient_for=self.get_toplevel(), flags=Gtk.DialogFlags.MODAL | Gtk.DialogFlags.DESTROY_WITH_PARENT,
                message_type=Gtk.MessageType.WARNING, buttons=Gtk.ButtonsType.NONE, text=titles.get(lang, titles["en"]),
            )
            dlg.format_secondary_text(bodies.get(lang, bodies["en"]))
            dlg.add_button(c_btns.get(lang, c_btns["en"]), Gtk.ResponseType.CANCEL)
            btn_ok = dlg.add_button(ok_btns.get(lang, ok_btns["en"]), Gtk.ResponseType.ACCEPT)
            btn_ok.get_style_context().add_class("destructive-action")
            resp = dlg.run()
            dlg.destroy()
            if resp != Gtk.ResponseType.ACCEPT:
                return
        self.on_next_cb()

    def _cur_disk(self) -> dict:
        cur = self.state.get("target_disk")
        return next((d for d in self.disks if d["dev"] == cur), self.disks[0])

    def refresh(self):
        lang = self.state["lang"]
        m_lbl, m_sh, m_er, m_man, a_hdr, _ex, _sp, g_pre, *_ = DISK_STR.get(lang, DISK_STR["en"])
        self.lbl_eye.set_text(t(lang, "disk_eyebrow"))
        self.lbl_title.set_text(t(lang, "disk_title"))
        self.lbl_desc.set_text(t(lang, "disk_desc"))
        self.lbl_mode.set_text(m_lbl)
        self._mode_btns["shrink"].set_label(m_sh)
        self._mode_btns["erase"].set_label(m_er)
        self._mode_btns["manual"].set_label(m_man)
        self.lbl_alloc_hdr.set_text(a_hdr)
        self.lbl_root_p.set_text("ROOT (ext4)" if lang != "ru" else "КОРЕНЬ (ext4)")
        self.lbl_efi_p.set_text("EFI (vfat)" if lang != "ru" else "ЗАГРУЗЧИК EFI")
        self.btn_cfdisk.set_label("Открыть cfdisk" if lang == "ru" else "Open cfdisk")
        self.lbl_gpu_auto.set_markup(f"<span foreground='#86DF63'>●</span>  {g_pre}: <b>{self.state['detected_gpu']}</b>")
        self.btn_next.set_label(t(lang, "btn_continue"))
        self._populate_part_combos()
        self._sync()

    def _on_pick(self, _w, _e, dev):
        self.state["target_disk"] = dev
        self._populate_part_combos()
        self._sync()

    def _on_mode(self, _b, mode):
        self.state["part_mode"] = mode
        if mode == "manual":
            self._populate_part_combos()
        self._sync()

    def _sync(self):
        d = self._cur_disk()
        cur, mode = d["dev"], self.state.get("part_mode", "erase")
        lang = self.state["lang"]
        _, _, _, _, _, _, _, _, _, s_t, s_sub, sh_t, sh_sub, er_t, er_sub, mn_t, mn_sub = DISK_STR.get(lang, DISK_STR["en"])

        for dev_id, c in self._cards.items():
            c.get_style_context().remove_class("opt-card-active" if dev_id != cur else "opt-card")
            c.get_style_context().add_class("opt-card-active" if dev_id == cur else "opt-card")
        for m, b in self._mode_btns.items():
            b.get_style_context().remove_class("chip-btn-active" if m != mode else "chip-btn")
            b.get_style_context().add_class("chip-btn-active" if m == mode else "chip-btn")

        tot = d["total_gb"]
        self.lbl_alloc_val.set_markup(f"<b>{int(tot)} GB</b> <span foreground='#94a3b8'>/ {int(tot)} GB</span>")
        is_oobe = (cur == "oobe")
        for w_blk, op in ((self.lbl_mode, 0.40), (self.m_row, 0.40), (self.alloc_card, 0.40)):
            w_blk.set_sensitive(not is_oobe)
            w_blk.set_opacity(op if is_oobe else 1.0)

        if not is_oobe and mode == "manual":
            self.alloc_card.hide()
            self.manual_box.show_all()
        else:
            self.manual_box.hide()
            self.alloc_card.show()

        if is_oobe:
            self.lbl_warn_title.set_markup(f"<span foreground='#86DF63' weight='bold'>{s_t}</span>")
            self.lbl_warn_sub.set_text(s_sub)
            self.btn_next.set_sensitive(True)
        elif mode == "shrink":
            self.lbl_warn_title.set_markup(f"<span foreground='#ffd166' weight='bold'>{sh_t}</span>")
            self.lbl_warn_sub.set_text(sh_sub)
            self.btn_next.set_sensitive(False)
        elif mode == "erase":
            self.lbl_warn_title.set_markup(f"<span foreground='#ff7b72' weight='bold'>{er_t.format(cur)}</span>")
            self.lbl_warn_sub.set_text(er_sub)
            self.btn_next.set_sensitive(True)
        else:
            self.lbl_warn_title.set_markup(f"<span foreground='#86DF63' weight='bold'>{mn_t.format(cur)}</span>")
            self.lbl_warn_sub.set_text(mn_sub)
            self.btn_next.set_sensitive(bool(self.state.get("manual_root_part")))
        self.alloc_da.queue_draw()

    def _draw_alloc_bar(self, da, cr: cairo.Context):
        alloc_area = da.get_allocation()
        w, h, bar_y, bar_h, r = float(alloc_area.width), float(alloc_area.height), 7.0, 20.0, 8.0
        cr.save()
        cr.new_sub_path()
        cr.arc(r, bar_y + r, r, 3.14159, 4.71239)
        cr.arc(w - r, bar_y + r, r, -1.5708, 0.0)
        cr.arc(w - r, bar_y + bar_h - r, r, 0.0, 1.5708)
        cr.arc(r, bar_y + bar_h - r, r, 1.5708, 3.14159)
        cr.close_path()
        cr.clip()
        d = self._cur_disk()
        grad = cairo.LinearGradient(0, bar_y, w, bar_y)
        a_val = 0.90 if d["dev"] != "oobe" else 0.45
        grad.add_color_stop_rgba(0.0, 0.431, 0.788, 0.294, a_val)
        grad.add_color_stop_rgba(1.0, 0.525, 0.875, 0.388, a_val)
        cr.set_source(grad)
        cr.rectangle(0, bar_y, w, bar_h)
        cr.fill()
        cr.restore()
        return False
