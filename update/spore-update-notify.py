#!/usr/bin/env python3
import os, sys, json, time, subprocess
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))
from spore_i18n import tr

USER_CFG = Path.home() / ".config" / "spore" / "update.json"

def notify_enabled():
    try:
        if USER_CFG.is_file():
            return bool(json.loads(USER_CFG.read_text(encoding="utf-8")).get("notify_enabled", True))
    except Exception:
        pass
    return True

def check_and_notify():
    if not notify_enabled():
        return
    try:
        out = subprocess.check_output(["python3", str(ROOT_DIR / "update" / "spore-update.py"), "--check"], text=True, timeout=15)
        data = json.loads(out)
        if not data.get("update_available"):
            return
        ver = data.get("remote", "")
        title = f"{tr('Доступна новая версия SPORE OS')} v{ver}"
        body = tr("Нажмите на уведомление, чтобы посмотреть изменения и обновить систему.")
        subprocess.run([
            "notify-send", "-a", "SPORE Update", "-i", "system-software-update",
            "-h", f"string:x-spore-exec:python3 {ROOT_DIR}/update/spore-update-gui.py",
            title, body
        ], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except Exception:
        pass

if __name__ == "__main__":
    if "--once" in sys.argv:
        check_and_notify(); sys.exit(0)
    time.sleep(25)
    while True:
        check_and_notify(); time.sleep(3600)
