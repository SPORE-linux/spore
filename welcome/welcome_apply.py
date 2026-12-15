#!/usr/bin/env python3
import os, sys, json, math, shutil, getpass, subprocess
from pathlib import Path
import cairo, gi
gi.require_version("Gdk", "3.0"); gi.require_version("GdkPixbuf", "2.0")
from gi.repository import Gdk, GdkPixbuf

WELCOME_DIR = Path(__file__).resolve().parent
SPORE_ROOT = WELCOME_DIR.parent
AV_DIR = WELCOME_DIR / "avatars"

for sub in ("", "settings", "viget"):
    p = str(SPORE_ROOT / sub) if sub else str(SPORE_ROOT)
    if p not in sys.path:
        sys.path.insert(0, p)

from spore_i18n import set_lang
from settings_core import apply_ui_variant, get_bar_cfg, save_bar_cfg
from kbd_core import set_layout_cfg

AV_STUBS = [
    ("#9ad936", "#1a2e12", "01"), ("#60a5fa", "#13233a", "02"), ("#a78bfa", "#21183b", "03"), ("#f472b6", "#381629", "04"), ("#fbbf24", "#362711", "05"),
    ("#34d399", "#112e24", "06"), ("#38bdf8", "#112938", "07"), ("#fb7185", "#38151d", "08"), ("#c084fc", "#28173b", "09"), ("#e2e8f0", "#1e242d", "10"),
]

def _run(cmd, input_text=None):
    try:
        subprocess.run(cmd, input=input_text, text=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=10)
    except Exception:
        pass

def _set_user_password(user: str, pwd: str):
    if not pwd:
        return
    try:
        h = subprocess.check_output(["openssl", "passwd", "-6", pwd], text=True).strip()
        if h:
            _run(["sudo", "usermod", "-p", h, user])
            return
    except Exception:
        pass
    _run(["sudo", "chpasswd"], input_text=f"{user}:{pwd}\n")

def _set_user_password(user: str, pwd: str):
    if not pwd:
        return
    try:
        h = subprocess.check_output(["openssl", "passwd", "-6", pwd], text=True).strip()
        if h:
            _run(["sudo", "usermod", "-p", h, user])
            return
    except Exception:
        pass
    _run(["sudo", "chpasswd"], input_text=f"{user}:{pwd}\n")

def apply_lang(lang: str):
    code = set_lang(lang)
    loc_map = {"ru": "ru_RU.UTF-8", "de": "de_DE.UTF-8", "en": "en_US.UTF-8"}
    loc = loc_map.get(code, "ru_RU.UTF-8")
    _run(["sudo", "tee", "/etc/locale.conf"], input_text=f"LANG={loc}\nLC_COLLATE=C\n")
    env_p = Path.home() / ".config" / "spore" / "locale.env"
    env_p.parent.mkdir(parents=True, exist_ok=True)
    env_p.write_text(f"export LANG={loc}\nexport LC_ALL={loc}\n", encoding="utf-8")

def build_layouts_list(state: dict) -> list:
    lmap = {"en": "us", "ru": "ru", "de": "de"}
    l1 = lmap.get(state.get("lang", "en"), "us")
    res = ["us"]
    if l1 not in res:
        res.append(l1)
    if state.get("has_second") and state.get("second_lang"):
        l2 = lmap.get(state["second_lang"], "us")
        if l2 not in res:
            res.append(l2)
    state["xkb_layouts"] = ",".join(res)
    return res

def apply_keyboard_live(state: dict):
    layouts = build_layouts_list(state)
    opt = state.get("xkb_opt", "grp:alt_shift_toggle") if len(layouts) > 1 else ""
    set_layout_cfg(layouts, opt)
    _run(["pkill", "-USR1", "-f", "[s]pore-bar.py"])

def apply_clock_live(clock_24h: bool):
    bcfg = get_bar_cfg()
    bcfg["clock_24h"] = bool(clock_24h)
    save_bar_cfg(bcfg)
    lpath = Path.home() / ".config" / "spore" / "lock.json"
    try:
        lcfg = json.loads(lpath.read_text(encoding="utf-8")) if lpath.is_file() else {}
        lcfg["clock_24h"] = bool(clock_24h)
        lpath.parent.mkdir(parents=True, exist_ok=True)
        lpath.write_text(json.dumps(lcfg, indent=2, ensure_ascii=False), encoding="utf-8")
    except Exception:
        pass
    _run(["pkill", "-USR1", "-f", "[s]pore-bar.py"])

def apply_timezone_system(tz: str):
    zf = Path("/usr/share/zoneinfo") / tz
    if zf.is_file():
        _run(["sudo", "ln", "-sf", str(zf), "/etc/localtime"])
        _run(["sudo", "sed", "-i", f's|^#*TIMEZONE=.*|TIMEZONE="{tz}"|', "/etc/rc.conf"])

def apply_avatar(av_idx: int):
    dst = Path.home() / ".config" / "spore" / "avatar.png"
    face = Path.home() / ".face"
    dst.parent.mkdir(parents=True, exist_ok=True)
    src = AV_DIR / f"{av_idx + 1}.png"
    if src.is_file():
        shutil.copy2(src, dst)
    else:
        fg, bg, num = AV_STUBS[av_idx % 10]
        surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, 256, 256)
        cr = cairo.Context(surf)
        c1, c2 = Gdk.RGBA(), Gdk.RGBA(); c1.parse(bg); c2.parse(fg)
        g = cairo.LinearGradient(0, 0, 256, 256)
        g.add_color_stop_rgb(0, c1.red, c1.green, c1.blue)
        g.add_color_stop_rgb(1, c2.red * 0.48, c2.green * 0.48, c2.blue * 0.48)
        cr.set_source(g); cr.rectangle(0, 0, 256, 256); cr.fill()
        cr.select_font_face("Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
        cr.set_font_size(96); ext = cr.text_extents(num)
        cr.set_source_rgb(c2.red, c2.green, c2.blue)
        cr.move_to(128 - (ext.width / 2 + ext.x_bearing), 128 - (ext.height / 2 + ext.y_bearing))
        cr.show_text(num); surf.write_to_png(str(dst))
    try:
        if face.is_symlink() or face.exists(): face.unlink()
        face.symlink_to(dst)
    except Exception:
        pass

def apply_profile(state: dict):
    cur_user = getpass.getuser()
    nick = (state.get("username") or "").strip() or cur_user
    apply_avatar(int(state.get("avatar", 0)))
    prof_path = Path.home() / ".config" / "spore" / "profile.json"
    prof_path.parent.mkdir(parents=True, exist_ok=True)
    prof_path.write_text(json.dumps({"display_name": nick, "name": nick}, indent=2, ensure_ascii=False), encoding="utf-8")

def apply_all_welcome(state: dict):
    apply_lang(state.get("lang", "en"))
    apply_keyboard_live(state)
    apply_ui_variant(state.get("theme", "dark"))
    apply_timezone_system(state.get("tz", "Europe/Moscow"))
    apply_clock_live(state.get("clock_24h", True))
    apply_profile(state)
    hn = (state.get("hostname") or "SPORE-OS").strip()
    _run(["sudo", "hostname", hn])
    _run(["sudo", "sysctl", "-w", f"kernel.hostname={hn}"])
    _run(["sudo", "tee", "/etc/hostname"], input_text=hn + "\n")
