import sys as _s; _s.path.insert(0,"/opt/spore") if "/opt/spore" not in _s.path else None
import os
import json
import time
import uuid

CFG_PATH = os.path.expanduser("~/.config/spore/clock.json")
STATE_PATH = "/tmp/spore-clock-state.json"
WIDGETS_PATH = os.path.expanduser("~/.config/spore/widgets.json")

DEFAULT_CITIES = [
    {"name": "Таллин", "country": "Эстония", "code": "ТАЛ", "tz": "Europe/Tallinn", "reg": "Европа", "lat": 59.44, "lon": 24.75},
    {"name": "Амстердам", "country": "Нидерланды", "code": "АМС", "tz": "Europe/Amsterdam", "reg": "Европа", "lat": 52.37, "lon": 4.90},
    {"name": "Москва", "country": "Россия", "code": "МСК", "tz": "Europe/Moscow", "reg": "Европа", "lat": 55.75, "lon": 37.62},
    {"name": "Нью-Йорк", "country": "США", "code": "НЙК", "tz": "America/New_York", "reg": "Америка", "lat": 40.71, "lon": -74.01},
]

CATALOG_CITIES = DEFAULT_CITIES + [
    {"name": "Лондон", "country": "Великобритания", "code": "ЛОН", "tz": "Europe/London", "reg": "Европа", "lat": 51.51, "lon": -0.13},
    {"name": "Берлин", "country": "Германия", "code": "БЕР", "tz": "Europe/Berlin", "reg": "Европа", "lat": 52.52, "lon": 13.40},
    {"name": "Париж", "country": "Франция", "code": "ПАР", "tz": "Europe/Paris", "reg": "Европа", "lat": 48.86, "lon": 2.35},
    {"name": "Токио", "country": "Япония", "code": "ТОК", "tz": "Asia/Tokyo", "reg": "Азия", "lat": 35.68, "lon": 139.69},
    {"name": "Дубай", "country": "ОАЭ", "code": "ДУБ", "tz": "Asia/Dubai", "reg": "Азия", "lat": 25.20, "lon": 55.27},
    {"name": "Алматы", "country": "Казахстан", "code": "АЛМ", "tz": "Asia/Almaty", "reg": "Азия", "lat": 43.24, "lon": 76.95},
    {"name": "Сеул", "country": "Южная Корея", "code": "СЕУ", "tz": "Asia/Seoul", "reg": "Азия", "lat": 37.57, "lon": 126.98},
    {"name": "Лос-Анджелес", "country": "США", "code": "ЛА", "tz": "America/Los_Angeles", "reg": "Америка", "lat": 34.05, "lon": -118.24},
]

DEFAULT_PRESETS = [
    {"label": "1 мин", "seconds": 60},
    {"label": "3 мин", "seconds": 180},
    {"label": "5 мин", "seconds": 300},
    {"label": "10 мин", "seconds": 600},
    {"label": "15 мин", "seconds": 900},
    {"label": "30 мин", "seconds": 1800},
    {"label": "45 мин", "seconds": 2700},
    {"label": "1 час", "seconds": 3600},
]


def _default_cfg():
    return {
        "cities": list(DEFAULT_CITIES),
        "alarms": [
            {
                "id": str(uuid.uuid4())[:8],
                "hour": 8,
                "minute": 0,
                "label": "Подъём",
                "days": list(),
                "enabled": False,
                "sound": "Radar",
                "snooze_until": 0,
            }
        ],
        "presets": list(DEFAULT_PRESETS),
        "timers": [],
        "active_ringing": None,
    }


def load_cfg():
    if not os.path.exists(CFG_PATH):
        cfg = _default_cfg()
        save_cfg(cfg)
        return cfg
    try:
        with open(CFG_PATH, "r", encoding="utf-8") as f:
            data = json.load(f)
        base = _default_cfg()
        for k, v in base.items():
            data.setdefault(k, v)
        return data
    except Exception:
        return _default_cfg()


def save_cfg(cfg):
    os.makedirs(os.path.dirname(CFG_PATH), exist_ok=True)
    tmp = CFG_PATH + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(cfg, f, ensure_ascii=False, indent=2)
    os.replace(tmp, CFG_PATH)
    export_runtime_state(cfg)


def add_timer(seconds, label="Таймер", sound="Chime", autostart=True):
    cfg = load_cfg()
    now = time.time()
    t = {
        "id": str(uuid.uuid4())[:8],
        "label": label or "Таймер",
        "total": int(seconds),
        "remaining": float(seconds),
        "end_ts": (now + float(seconds)) if autostart else 0.0,
        "running": bool(autostart),
        "sound": sound,
    }
    cfg["timers"].insert(0, t)
    save_cfg(cfg)
    return t


def toggle_timer(tid):
    cfg = load_cfg()
    now = time.time()
    for t in cfg["timers"]:
        if t["id"] == tid:
            if t["running"]:
                t["remaining"] = max(0.0, t["end_ts"] - now)
                t["running"] = False
                t["end_ts"] = 0.0
            else:
                if t["remaining"] <= 0.2:
                    t["remaining"] = float(t["total"])
                t["end_ts"] = now + float(t["remaining"])
                t["running"] = True
            break
    save_cfg(cfg)


def reset_timer(tid):
    cfg = load_cfg()
    for t in cfg["timers"]:
        if t["id"] == tid:
            t["running"] = False
            t["end_ts"] = 0.0
            t["remaining"] = float(t["total"])
            break
    save_cfg(cfg)


def delete_timer(tid):
    cfg = load_cfg()
    cfg["timers"] = [t for t in cfg["timers"] if t["id"] != tid]
    save_cfg(cfg)


def timer_remaining(t, now=None):
    if now is None:
        now = time.time()
    if t.get("running"):
        return max(0.0, float(t.get("end_ts", 0.0)) - now)
    return max(0.0, float(t.get("remaining", 0.0)))


def export_runtime_state(cfg=None):
    """Пишет /tmp/spore-clock-state.json для spore-bar и spore-widgets."""
    if cfg is None:
        cfg = load_cfg()
    now = time.time()
    active_timers = []
    for t in cfg.get("timers", []):
        rem = timer_remaining(t, now)
        if t.get("running") or rem < t.get("total", 0):
            active_timers.append({
                "id": t["id"],
                "label": t["label"],
                "total": t["total"],
                "remaining": round(rem, 1),
                "running": bool(t.get("running")),
                "end_ts": t.get("end_ts", 0.0),
            })
    active_timers.sort(key=lambda x: (not x["running"], x["remaining"]))
    state = {
        "updated": now,
        "primary_timer": active_timers[0] if active_timers else None,
        "timers_count": len(active_timers),
        "ringing": cfg.get("active_ringing"),
    }
    tmp = STATE_PATH + ".tmp"
    try:
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(state, f, ensure_ascii=False)
        os.replace(tmp, STATE_PATH)
    except Exception:
        pass

import math
import datetime

def update_live_clock_icon(touch_desktop=False):
    now = datetime.datetime.now()
    hr_ang = ((now.hour % 12) + now.minute / 60.0) * 30.0
    min_ang = now.minute * 6.0

    ticks = []
    for i in range(12):
        a = math.radians(i * 30.0 - 90.0)
        r1 = 17.5 if i % 3 == 0 else 18.6
        r2 = 20.2
        x1, y1 = 32.0 + math.cos(a) * r1, 32.0 + math.sin(a) * r1
        x2, y2 = 32.0 + math.cos(a) * r2, 32.0 + math.sin(a) * r2
        w = "1.6" if i % 3 == 0 else "1.0"
        ticks.append(f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" stroke="#1c1c1f" stroke-opacity="0.55" stroke-width="{w}" stroke-linecap="round"/>')

    ns = "http://www." + "w3.org/2000/svg"
    svg = f'''<svg xmlns="{ns}" width="64" height="64" viewBox="0 0 64 64">
  <rect x="4" y="4" width="56" height="56" rx="14" fill="#1c1c1f"/>
  <circle cx="32" cy="32" r="22" fill="#f5f6f8"/>
  {"".join(ticks)}
  <g transform="rotate({hr_ang:.1f} 32 32)">
    <line x1="32" y1="32" x2="32" y2="19.5" stroke="#141416" stroke-width="3.2" stroke-linecap="round"/>
  </g>
  <g transform="rotate({min_ang:.1f} 32 32)">
    <line x1="32" y1="32" x2="32" y2="14.5" stroke="#141416" stroke-width="2.4" stroke-linecap="round"/>
  </g>
  <circle cx="32" cy="32" r="2.6" fill="#ff9f0a"/>
</svg>
'''
    out = "/home/rusl0n/spore/clock/icons/app-clock.svg"
    tmp = out + ".tmp"
    try:
        with open(tmp, "w", encoding="utf-8") as f:
            f.write(svg)
        os.replace(tmp, out)
        if touch_desktop:
            for dname in ("Рабочий стол", "Desktop"):
                dp = os.path.expanduser(f"~/{dname}/spore-clock.desktop")
                if os.path.exists(dp):
                    os.utime(dp, None)
    except Exception:
        pass

RU_CITY_NAMES = {
    "Tallinn": ("Таллин", "Эстония"), "Riga": ("Рига", "Латвия"), "Vilnius": ("Вильнюс", "Литва"),
    "Helsinki": ("Хельсинки", "Финляндия"), "Stockholm": ("Стокгольм", "Швеция"), "Oslo": ("Осло", "Норвегия"),
    "Copenhagen": ("Копенгаген", "Дания"), "Warsaw": ("Варшава", "Польша"), "Prague": ("Прага", "Чехия"),
    "Vienna": ("Вена", "Австрия"), "Budapest": ("Будапешт", "Венгрия"), "Bucharest": ("Бухарест", "Румыния"),
    "Sofia": ("София", "Болгария"), "Athens": ("Афины", "Греция"), "Rome": ("Рим", "Италия"),
    "Madrid": ("Мадрид", "Испания"), "Lisbon": ("Лиссабон", "Португалия"), "Dublin": ("Дублин", "Ирландия"),
    "Brussels": ("Брюссель", "Бельгия"), "Zurich": ("Цюрих", "Швейцария"), "Kyiv": ("Киев", "Украина"),
    "Minsk": ("Минск", "Беларусь"), "Istanbul": ("Стамбул", "Турция"), "Tbilisi": ("Тбилиси", "Грузия"),
    "Yerevan": ("Ереван", "Армения"), "Baku": ("Баку", "Азербайджан"), "Tashkent": ("Ташкент", "Узбекистан"),
    "Bishkek": ("Бишкек", "Кыргызстан"), "Astana": ("Астана", "Казахстан"), "Novosibirsk": ("Новосибирск", "Россия"),
    "Yekaterinburg": ("Екатеринбург", "Россия"), "Vladivostok": ("Владивосток", "Россия"),
    "Beijing": ("Пекин", "Китай"), "Shanghai": ("Шанхай", "Китай"), "Hong_Kong": ("Гонконг", "Китай"),
    "Taipei": ("Тайбэй", "Тайвань"), "Singapore": ("Сингапур", "Сингапур"), "Bangkok": ("Бангкок", "Таиланд"),
    "Jakarta": ("Джакарта", "Индонезия"), "Manila": ("Манила", "Филиппины"), "Kolkata": ("Калькутта", "Индия"),
    "Riyadh": ("Эр-Рияд", "Саудовская Аравия"), "Jerusalem": ("Иерусалим", "Израиль"), "Cairo": ("Каир", "Египет"),
    "Johannesburg": ("Йоханнесбург", "ЮАР"), "Nairobi": ("Найроби", "Кения"), "Lagos": ("Лагос", "Нигерия"),
    "Sydney": ("Сидней", "Австралия"), "Melbourne": ("Мельбурн", "Австралия"), "Auckland": ("Окленд", "Новая Зеландия"),
    "Toronto": ("Торонто", "Канада"), "Vancouver": ("Ванкувер", "Канада"), "Chicago": ("Чикаго", "США"),
    "Denver": ("Денвер", "США"), "Phoenix": ("Финикс", "США"), "Anchorage": ("Анкоридж", "США"),
    "Honolulu": ("Гонолулу", "США"), "Mexico_City": ("Мехико", "Мексика"), "Sao_Paulo": ("Сан-Паулу", "Бразилия"),
    "Buenos_Aires": ("Буэнос-Айрес", "Аргентина"), "Santiago": ("Сантьяго", "Чили"), "Lima": ("Лима", "Перу"),
    "Bogota": ("Богота", "Колумбия"), "Reykjavik": ("Рейкьявик", "Исландия"),
}

def _parse_iso_coord(s):
    sign = 1 if s[0] == "+" else -1
    s = s[1:]
    if len(s) in (4, 6):
        deg, mins = int(s[:2]), int(s[2:4])
        sec = int(s[4:6]) if len(s) == 6 else 0
    else:
        deg, mins = int(s[:3]), int(s[3:5])
        sec = int(s[5:7]) if len(s) == 7 else 0
    return round(sign * (deg + mins / 60.0 + sec / 3600.0), 4)

def _extend_catalog():
    seen_tz = {c["tz"] for c in CATALOG_CITIES}
    countries = {}
    if os.path.exists("/usr/share/zoneinfo/iso3166.tab"):
        with open("/usr/share/zoneinfo/iso3166.tab", encoding="utf-8") as f:
            for line in f:
                if line.strip() and not line.startswith("#"):
                    cc, cname = line.strip().split("\t", 1)
                    countries[cc] = cname
    if not os.path.exists("/usr/share/zoneinfo/zone1970.tab"):
        return
    with open("/usr/share/zoneinfo/zone1970.tab", encoding="utf-8") as f:
        for line in f:
            if not line.strip() or line.startswith("#"):
                continue
            parts = line.strip().split("\t")
            cc = parts[0].split(",")[0]
            raw_coord, tz = parts[1], parts[2]
            if tz in seen_tz or "/" not in tz:
                continue
            seen_tz.add(tz)
            split_idx = next(i for i in range(1, len(raw_coord)) if raw_coord[i] in "+-")
            lat = _parse_iso_coord(raw_coord[:split_idx])
            lon = _parse_iso_coord(raw_coord[split_idx:])
            eng_city = tz.split("/")[-1]
            ru_name, ru_country = RU_CITY_NAMES.get(eng_city, (eng_city.replace("_", " "), countries.get(cc, cc)))
            CATALOG_CITIES.append({
                "name": ru_name, "country": ru_country, "code": ru_name[:3].upper(),
                "tz": tz, "reg": tz.split("/")[0], "lat": lat, "lon": lon
            })

_extend_catalog()

EXTRA_WORLD_CITIES = [
    {"name": "Санкт-Петербург", "country": "Россия", "code": "СПБ", "tz": "Europe/Moscow", "reg": "Europe", "lat": 59.9343, "lon": 30.3351},
    {"name": "Казань", "country": "Россия", "code": "КАЗ", "tz": "Europe/Moscow", "reg": "Europe", "lat": 55.7961, "lon": 49.1064},
    {"name": "Нижний Новгород", "country": "Россия", "code": "ННВ", "tz": "Europe/Moscow", "reg": "Europe", "lat": 56.3269, "lon": 44.0059},
    {"name": "Сочи", "country": "Россия", "code": "СОЧ", "tz": "Europe/Moscow", "reg": "Europe", "lat": 43.5855, "lon": 39.7231},
    {"name": "Ростов-на-Дону", "country": "Россия", "code": "РНД", "tz": "Europe/Moscow", "reg": "Europe", "lat": 47.2357, "lon": 39.7015},
    {"name": "Краснодар", "country": "Россия", "code": "КРД", "tz": "Europe/Moscow", "reg": "Europe", "lat": 45.0355, "lon": 38.9753},
    {"name": "Воронеж", "country": "Россия", "code": "ВОР", "tz": "Europe/Moscow", "reg": "Europe", "lat": 51.6608, "lon": 39.2003},
    {"name": "Челябинск", "country": "Россия", "code": "ЧЕЛ", "tz": "Asia/Yekaterinburg", "reg": "Asia", "lat": 55.1644, "lon": 61.4368},
    {"name": "Уфа", "country": "Россия", "code": "УФА", "tz": "Asia/Yekaterinburg", "reg": "Asia", "lat": 54.7388, "lon": 55.9721},
    {"name": "Пермь", "country": "Россия", "code": "ПРМ", "tz": "Asia/Yekaterinburg", "reg": "Asia", "lat": 58.0105, "lon": 56.2294},
    {"name": "Тюмень", "country": "Россия", "code": "ТЮМ", "tz": "Asia/Yekaterinburg", "reg": "Asia", "lat": 57.1522, "lon": 65.5272},
    {"name": "Хабаровск", "country": "Россия", "code": "ХАБ", "tz": "Asia/Vladivostok", "reg": "Asia", "lat": 48.4802, "lon": 135.0719},
    {"name": "Тарту", "country": "Эстония", "code": "ТАР", "tz": "Europe/Tallinn", "reg": "Europe", "lat": 58.3780, "lon": 26.7290},
    {"name": "Нарва", "country": "Эстония", "code": "НАР", "tz": "Europe/Tallinn", "reg": "Europe", "lat": 59.3797, "lon": 28.1791},
    {"name": "Пярну", "country": "Эстония", "code": "ПЯР", "tz": "Europe/Tallinn", "reg": "Europe", "lat": 58.3859, "lon": 24.4971},
    {"name": "Каунас", "country": "Литва", "code": "КАУ", "tz": "Europe/Vilnius", "reg": "Europe", "lat": 54.8985, "lon": 23.9036},
    {"name": "Клайпеда", "country": "Литва", "code": "КЛА", "tz": "Europe/Vilnius", "reg": "Europe", "lat": 55.7033, "lon": 21.1443},
    {"name": "Даугавпилс", "country": "Латвия", "code": "ДАУ", "tz": "Europe/Riga", "reg": "Europe", "lat": 55.8747, "lon": 26.5362},
    {"name": "Тампере", "country": "Финляндия", "code": "ТАМ", "tz": "Europe/Helsinki", "reg": "Europe", "lat": 61.4978, "lon": 23.7610},
    {"name": "Турку", "country": "Финляндия", "code": "ТУР", "tz": "Europe/Helsinki", "reg": "Europe", "lat": 60.4518, "lon": 22.2666},
    {"name": "Гётеборг", "country": "Швеция", "code": "ГЁТ", "tz": "Europe/Stockholm", "reg": "Europe", "lat": 57.7089, "lon": 11.9746},
    {"name": "Краков", "country": "Польша", "code": "КРК", "tz": "Europe/Warsaw", "reg": "Europe", "lat": 50.0647, "lon": 19.9450},
    {"name": "Гданьск", "country": "Польша", "code": "ГДН", "tz": "Europe/Warsaw", "reg": "Europe", "lat": 54.3520, "lon": 18.6466},
    {"name": "Мюнхен", "country": "Германия", "code": "МЮН", "tz": "Europe/Berlin", "reg": "Europe", "lat": 48.1351, "lon": 11.5820},
    {"name": "Гамбург", "country": "Германия", "code": "ГАМ", "tz": "Europe/Berlin", "reg": "Europe", "lat": 53.5511, "lon": 9.9937},
    {"name": "Франкфурт", "country": "Германия", "code": "ФРА", "tz": "Europe/Berlin", "reg": "Europe", "lat": 50.1109, "lon": 8.6821},
    {"name": "Милан", "country": "Италия", "code": "МИЛ", "tz": "Europe/Rome", "reg": "Europe", "lat": 45.4642, "lon": 9.1900},
    {"name": "Барселона", "country": "Испания", "code": "БАР", "tz": "Europe/Madrid", "reg": "Europe", "lat": 41.3874, "lon": 2.1686},
    {"name": "Лион", "country": "Франция", "code": "ЛИО", "tz": "Europe/Paris", "reg": "Europe", "lat": 45.7640, "lon": 4.8357},
    {"name": "Манчестер", "country": "Великобритания", "code": "МАН", "tz": "Europe/London", "reg": "Europe", "lat": 53.4808, "lon": -2.2426},
    {"name": "Эдинбург", "country": "Великобритания", "code": "ЭДИ", "tz": "Europe/London", "reg": "Europe", "lat": 55.9533, "lon": -3.1883},
    {"name": "Осака", "country": "Япония", "code": "ОСА", "tz": "Asia/Tokyo", "reg": "Asia", "lat": 34.6937, "lon": 135.5023},
    {"name": "Пусан", "country": "Южная Корея", "code": "ПУС", "tz": "Asia/Seoul", "reg": "Asia", "lat": 35.1796, "lon": 129.0756},
    {"name": "Шэньчжэнь", "country": "Китай", "code": "ШЭН", "tz": "Asia/Shanghai", "reg": "Asia", "lat": 22.5431, "lon": 114.0579},
    {"name": "Гуанчжоу", "country": "Китай", "code": "ГУА", "tz": "Asia/Shanghai", "reg": "Asia", "lat": 23.1291, "lon": 113.2644},
    {"name": "Мумбаи", "country": "Индия", "code": "МУМ", "tz": "Asia/Kolkata", "reg": "Asia", "lat": 19.0760, "lon": 72.8777},
    {"name": "Бангалор", "country": "Индия", "code": "БАН", "tz": "Asia/Kolkata", "reg": "Asia", "lat": 12.9716, "lon": 77.5946},
    {"name": "Абу-Даби", "country": "ОАЭ", "code": "АБУ", "tz": "Asia/Dubai", "reg": "Asia", "lat": 24.4539, "lon": 54.3773},
    {"name": "Сан-Франциско", "country": "США", "code": "СФР", "tz": "America/Los_Angeles", "reg": "America", "lat": 37.7749, "lon": -122.4194},
    {"name": "Сиэтл", "country": "США", "code": "СИЭ", "tz": "America/Los_Angeles", "reg": "America", "lat": 47.6062, "lon": -122.3321},
    {"name": "Майами", "country": "США", "code": "МАЙ", "tz": "America/New_York", "reg": "America", "lat": 25.7617, "lon": -80.1918},
    {"name": "Бостон", "country": "США", "code": "БОС", "tz": "America/New_York", "reg": "America", "lat": 42.3601, "lon": -71.0589},
    {"name": "Монреаль", "country": "Канада", "code": "МОН", "tz": "America/Toronto", "reg": "America", "lat": 45.5017, "lon": -73.5673},
    {"name": "Рио-де-Жанейро", "country": "Бразилия", "code": "РИО", "tz": "America/Sao_Paulo", "reg": "America", "lat": -22.9068, "lon": -43.1729},
]

_RU_FIX = {
    "Samara": "Самара", "Saratov": "Саратов", "Volgograd": "Волгоград", "Kirov": "Киров",
    "Astrakhan": "Астрахань", "Ulyanovsk": "Ульяновск", "Kaliningrad": "Калининград",
    "Omsk": "Омск", "Tomsk": "Томск", "Krasnoyarsk": "Красноярск", "Irkutsk": "Иркутск",
    "Yakutsk": "Якутск", "Magadan": "Магадан", "Kamchatka": "Петропавловск-Камчатский",
    "Chisinau": "Кишинёв", "Tirane": "Тирана", "Belgrade": "Белград", "Zagreb": "Загреб",
    "Ljubljana": "Любляна", "Bratislava": "Братислава", "Sarajevo": "Сараево", "Skopje": "Скопье",
    "Podgorica": "Подгорица", "Aqtau": "Актау", "Atyrau": "Атырау", "Aqtobe": "Актобе",
    "Qostanay": "Костанай", "Qyzylorda": "Кызылорда", "Oral": "Уральск", "Dushanbe": "Душанбе",
    "Ashgabat": "Ашхабад", "Samarkand": "Самарканд", "Simferopol": "Симферополь"
}

for _item in CATALOG_CITIES:
    if _item["name"] in _RU_FIX:
        _item["name"] = _RU_FIX[_item["name"]]

_existing_names = {c["name"] for c in CATALOG_CITIES}
for _ec in EXTRA_WORLD_CITIES:
    if _ec["name"] not in _existing_names:
        CATALOG_CITIES.append(_ec)

SMALL_CITIES = [
    {"name": "Богучар", "country": "Россия", "code": "БОГ", "tz": "Europe/Moscow", "reg": "Europe", "lat": 49.9367, "lon": 40.5567, "tier": 3},
    {"name": "Россошь", "country": "Россия", "code": "РОС", "tz": "Europe/Moscow", "reg": "Europe", "lat": 50.1981, "lon": 39.5667, "tier": 3},
    {"name": "Лиски", "country": "Россия", "code": "ЛИС", "tz": "Europe/Moscow", "reg": "Europe", "lat": 50.9844, "lon": 39.5153, "tier": 3},
    {"name": "Борисоглебск", "country": "Россия", "code": "БРГ", "tz": "Europe/Moscow", "reg": "Europe", "lat": 51.3672, "lon": 42.0836, "tier": 3},
    {"name": "Елец", "country": "Россия", "code": "ЕЛЦ", "tz": "Europe/Moscow", "reg": "Europe", "lat": 52.6239, "lon": 38.5019, "tier": 3},
    {"name": "Старый Оскол", "country": "Россия", "code": "ОСК", "tz": "Europe/Moscow", "reg": "Europe", "lat": 51.2967, "lon": 37.8417, "tier": 3},
    {"name": "Таганрог", "country": "Россия", "code": "ТАГ", "tz": "Europe/Moscow", "reg": "Europe", "lat": 47.2362, "lon": 38.8969, "tier": 3},
    {"name": "Шахты", "country": "Россия", "code": "ШАХ", "tz": "Europe/Moscow", "reg": "Europe", "lat": 47.7091, "lon": 40.2144, "tier": 3},
    {"name": "Новороссийск", "country": "Россия", "code": "НОВ", "tz": "Europe/Moscow", "reg": "Europe", "lat": 44.7239, "lon": 37.7686, "tier": 3},
    {"name": "Анапа", "country": "Россия", "code": "АНА", "tz": "Europe/Moscow", "reg": "Europe", "lat": 44.8948, "lon": 37.3162, "tier": 3},
    {"name": "Пятигорск", "country": "Россия", "code": "ПЯТ", "tz": "Europe/Moscow", "reg": "Europe", "lat": 44.0486, "lon": 43.0594, "tier": 3},
    {"name": "Выборг", "country": "Россия", "code": "ВЫБ", "tz": "Europe/Moscow", "reg": "Europe", "lat": 60.7105, "lon": 28.7498, "tier": 3},
    {"name": "Великий Новгород", "country": "Россия", "code": "ВНВ", "tz": "Europe/Moscow", "reg": "Europe", "lat": 58.5218, "lon": 31.2755, "tier": 3},
    {"name": "Псков", "country": "Россия", "code": "ПСК", "tz": "Europe/Moscow", "reg": "Europe", "lat": 57.8193, "lon": 28.3318, "tier": 3},
    {"name": "Петрозаводск", "country": "Россия", "code": "ПТЗ", "tz": "Europe/Moscow", "reg": "Europe", "lat": 61.7850, "lon": 34.3469, "tier": 3},
    {"name": "Мурманск", "country": "Россия", "code": "МУР", "tz": "Europe/Moscow", "reg": "Europe", "lat": 68.9585, "lon": 33.0827, "tier": 3},
    {"name": "Архангельск", "country": "Россия", "code": "АРХ", "tz": "Europe/Moscow", "reg": "Europe", "lat": 64.5399, "lon": 40.5158, "tier": 3},
    {"name": "Вологда", "country": "Россия", "code": "ВОЛ", "tz": "Europe/Moscow", "reg": "Europe", "lat": 59.2205, "lon": 39.8915, "tier": 3},
    {"name": "Ярославль", "country": "Россия", "code": "ЯРО", "tz": "Europe/Moscow", "reg": "Europe", "lat": 57.6261, "lon": 39.8845, "tier": 3},
    {"name": "Тверь", "country": "Россия", "code": "ТВЕ", "tz": "Europe/Moscow", "reg": "Europe", "lat": 56.8587, "lon": 35.9176, "tier": 3},
    {"name": "Тула", "country": "Россия", "code": "ТУЛ", "tz": "Europe/Moscow", "reg": "Europe", "lat": 54.1931, "lon": 37.6173, "tier": 3},
    {"name": "Рязань", "country": "Россия", "code": "РЯЗ", "tz": "Europe/Moscow", "reg": "Europe", "lat": 54.6296, "lon": 39.7425, "tier": 3},
    {"name": "Артём", "country": "Россия", "code": "АРТ", "tz": "Asia/Vladivostok", "reg": "Asia", "lat": 43.3594, "lon": 132.1892, "tier": 3},
    {"name": "Уссурийск", "country": "Россия", "code": "УСС", "tz": "Asia/Vladivostok", "reg": "Asia", "lat": 43.7972, "lon": 131.9519, "tier": 3},
    {"name": "Находка", "country": "Россия", "code": "НАХ", "tz": "Asia/Vladivostok", "reg": "Asia", "lat": 42.8240, "lon": 132.8928, "tier": 3},
    {"name": "Благовещенск", "country": "Россия", "code": "БЛА", "tz": "Asia/Yakutsk", "reg": "Asia", "lat": 50.2906, "lon": 127.5272, "tier": 3},
    {"name": "Южно-Сахалинск", "country": "Россия", "code": "ЮЖН", "tz": "Asia/Sakhalin", "reg": "Asia", "lat": 46.9591, "lon": 142.7380, "tier": 3},
    {"name": "Сургут", "country": "Россия", "code": "СУР", "tz": "Asia/Yekaterinburg", "reg": "Asia", "lat": 61.2540, "lon": 73.3962, "tier": 3},
    {"name": "Нижневартовск", "country": "Россия", "code": "НЖВ", "tz": "Asia/Yekaterinburg", "reg": "Asia", "lat": 60.9385, "lon": 76.5589, "tier": 3},
    {"name": "Магнитогорск", "country": "Россия", "code": "МАГ", "tz": "Asia/Yekaterinburg", "reg": "Asia", "lat": 53.4071, "lon": 58.9791, "tier": 3},
    {"name": "Тольятти", "country": "Россия", "code": "ТОЛ", "tz": "Europe/Samara", "reg": "Europe", "lat": 53.5078, "lon": 49.4204, "tier": 3},
    {"name": "Набережные Челны", "country": "Россия", "code": "ЧЕЛ", "tz": "Europe/Moscow", "reg": "Europe", "lat": 55.7436, "lon": 52.3958, "tier": 3},
    {"name": "Кохтла-Ярве", "country": "Эстония", "code": "КОХ", "tz": "Europe/Tallinn", "reg": "Europe", "lat": 59.3986, "lon": 27.2731, "tier": 3},
    {"name": "Йыхви", "country": "Эстония", "code": "ЙЫХ", "tz": "Europe/Tallinn", "reg": "Europe", "lat": 59.3592, "lon": 27.4211, "tier": 3},
    {"name": "Вильянди", "country": "Эстония", "code": "ВИЛ", "tz": "Europe/Tallinn", "reg": "Europe", "lat": 58.3639, "lon": 25.5900, "tier": 3},
    {"name": "Раквере", "country": "Эстония", "code": "РАК", "tz": "Europe/Tallinn", "reg": "Europe", "lat": 59.3464, "lon": 26.3558, "tier": 3},
    {"name": "Выру", "country": "Эстония", "code": "ВЫР", "tz": "Europe/Tallinn", "reg": "Europe", "lat": 57.8339, "lon": 27.0194, "tier": 3},
    {"name": "Хаапсалу", "country": "Эстония", "code": "ХАА", "tz": "Europe/Tallinn", "reg": "Europe", "lat": 58.9431, "lon": 23.5414, "tier": 3},
    {"name": "Курессааре", "country": "Эстония", "code": "КУР", "tz": "Europe/Tallinn", "reg": "Europe", "lat": 58.2528, "lon": 22.4856, "tier": 3},
    {"name": "Лиепая", "country": "Латвия", "code": "ЛИЕ", "tz": "Europe/Riga", "reg": "Europe", "lat": 56.5047, "lon": 21.0108, "tier": 3},
    {"name": "Вентспилс", "country": "Латвия", "code": "ВЕН", "tz": "Europe/Riga", "reg": "Europe", "lat": 57.3894, "lon": 21.5606, "tier": 3},
    {"name": "Шяуляй", "country": "Литва", "code": "ШЯУ", "tz": "Europe/Vilnius", "reg": "Europe", "lat": 55.9349, "lon": 23.3137, "tier": 3},
    {"name": "Брест", "country": "Беларусь", "code": "БРЕ", "tz": "Europe/Minsk", "reg": "Europe", "lat": 52.0976, "lon": 23.7341, "tier": 3},
    {"name": "Гродно", "country": "Беларусь", "code": "ГРО", "tz": "Europe/Minsk", "reg": "Europe", "lat": 53.6694, "lon": 23.8131, "tier": 3},
    {"name": "Гомель", "country": "Беларусь", "code": "ГОМ", "tz": "Europe/Minsk", "reg": "Europe", "lat": 52.4345, "lon": 30.9754, "tier": 3},
    {"name": "Витебск", "country": "Беларусь", "code": "ВИТ", "tz": "Europe/Minsk", "reg": "Europe", "lat": 55.1904, "lon": 30.2049, "tier": 3},
    {"name": "Львов", "country": "Украина", "code": "ЛЬВ", "tz": "Europe/Kyiv", "reg": "Europe", "lat": 49.8397, "lon": 24.0297, "tier": 3},
    {"name": "Одесса", "country": "Украина", "code": "ОДЕ", "tz": "Europe/Kyiv", "reg": "Europe", "lat": 46.4825, "lon": 30.7233, "tier": 3},
    {"name": "Харьков", "country": "Украина", "code": "ХАР", "tz": "Europe/Kyiv", "reg": "Europe", "lat": 49.9935, "lon": 36.2304, "tier": 3},
    {"name": "Шымкент", "country": "Казахстан", "code": "ШЫМ", "tz": "Asia/Almaty", "reg": "Asia", "lat": 42.3417, "lon": 69.5901, "tier": 3},
    {"name": "Караганда", "country": "Казахстан", "code": "КАР", "tz": "Asia/Almaty", "reg": "Asia", "lat": 49.8047, "lon": 73.1094, "tier": 3},
    {"name": "Батуми", "country": "Грузия", "code": "БАТ", "tz": "Asia/Tbilisi", "reg": "Asia", "lat": 41.6168, "lon": 41.6367, "tier": 3},
]

_ex_names = {c["name"] for c in CATALOG_CITIES}
for _sc in SMALL_CITIES:
    if _sc["name"] not in _ex_names:
        CATALOG_CITIES.append(_sc)
