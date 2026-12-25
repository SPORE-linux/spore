import os, json, math, time, datetime, threading, urllib.request, urllib.parse
from zoneinfo import ZoneInfo

CACHE_PATH = os.path.expanduser("~/.cache/spore/city_wiki_v3.json")

def _load_cache():
    try:
        with open(CACHE_PATH, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}

def _save_cache(data):
    try:
        os.makedirs(os.path.dirname(CACHE_PATH), exist_ok=True)
        with open(CACHE_PATH, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
    except Exception:
        pass

def calc_sun_times(lat, lon, tz_name, dt_utc=None):
    if dt_utc is None:
        dt_utc = datetime.datetime.now(datetime.timezone.utc)
    tz = ZoneInfo(tz_name)
    local_dt = dt_utc.astimezone(tz)
    doy = local_dt.timetuple().tm_yday
    lat_r = math.radians(lat)
    decl = math.radians(23.44 * math.sin(math.radians((360.0 / 365.0) * (doy - 81))))
    cos_ha = (math.cos(math.radians(90.833)) - math.sin(lat_r) * math.sin(decl)) / (math.cos(lat_r) * math.cos(decl) + 1e-9)
    if cos_ha > 1.0:
        return "Полярная ночь", "--:--", "0 ч 00 м"
    if cos_ha < -1.0:
        return "Полярный день", "--:--", "24 ч 00 м"
    ha_deg = math.degrees(math.acos(cos_ha))
    eq_time = 9.87 * math.sin(2 * math.radians((360.0 / 365.0) * (doy - 81))) - 7.53 * math.cos(math.radians((360.0 / 365.0) * (doy - 81))) - 1.5 * math.sin(math.radians((360.0 / 365.0) * (doy - 81)))
    solar_noon_utc = 12.0 - (lon / 15.0) - (eq_time / 60.0)
    sr_loc = (solar_noon_utc - (ha_deg / 15.0) + local_dt.utcoffset().total_seconds() / 3600.0) % 24.0
    ss_loc = (solar_noon_utc + (ha_deg / 15.0) + local_dt.utcoffset().total_seconds() / 3600.0) % 24.0
    day_len_m = int(round((ha_deg * 2.0 / 15.0) * 60))
    f_hm = lambda h: f"{int(h):02d}:{int((h % 1) * 60):02d}"
    return f_hm(sr_loc), f_hm(ss_loc), f"{day_len_m // 60} ч {day_len_m % 60:02d} м"

def _extract_claim_num(claims, prop):
    arr = claims.get(prop, [])
    if not arr:
        return None
    best = next((x for x in arr if x.get("rank") == "preferred"), arr[0])
    val = best.get("mainsnak", {}).get("datavalue", {}).get("value", {})
    if isinstance(val, dict) and "amount" in val:
        return float(val["amount"].lstrip("+"))
    if isinstance(val, dict) and "time" in val:
        return val["time"].lstrip("+")[:4]
    return None

def fetch_city_extra_async(city, on_ready):
    key = f"{city['name']}_{city['tz']}"
    cache = _load_cache()
    cached = cache.get(key)
    if cached:
        on_ready(cached)
        if time.time() - cached.get("ts", 0) < 2592000:
            return

    def _worker():
        res = dict(cached) if cached else {}
        res["ts"] = time.time()
        ua = {"User-Agent": "SporeOS-Clock/1.0 (https://sporeos.org)"}
        qid = None
        ru_cands = [f"{city['name']}_(город)", f"{city['name']},_{city.get('country', '')}", city["name"]]
        en_cands = [f"{city['name']},_{city.get('country', '')}", city["name"]]

        for lang, cands in (("ru", ru_cands), ("en", en_cands)):
            for cand in cands:
                try:
                    q = urllib.parse.quote(cand)
                    url = f"https://{lang}." + f"wikipedia.org/api/rest_v1/page/summary/{q}"
                    wk = json.loads(urllib.request.urlopen(urllib.request.Request(url, headers=ua), timeout=4).read().decode("utf-8"))
                    if wk.get("type") == "disambiguation":
                        continue
                    ext = wk.get("extract", "").strip()
                    if any(w in ext.lower()[:60] for w in ("мужское имя", "женское имя", "фамилия", "given name")):
                        continue
                    qid = wk.get("wikibase_item")
                    if ext:
                        if ":" in ext[:30] and ext.split(":")[0].strip() == city["name"]:
                            ext = ext.split(":", 1)[1].strip()
                        sents = [s.strip() for s in ext.split(". ") if s.strip()]
                        res["summary"] = ". ".join(sents[:2]) + ("." if not sents[:2][-1].endswith(".") else "")
                    if qid:
                        break
                except Exception:
                    continue
            if qid:
                break

        if qid:
            try:
                wurl = "https://www." + f"wikidata.org/wiki/Special:EntityData/{qid}.json"
                ent = json.loads(urllib.request.urlopen(urllib.request.Request(wurl, headers=ua), timeout=4).read().decode("utf-8"))["entities"][qid]
                claims = ent.get("claims", {})
                pop = _extract_claim_num(claims, "P1082")
                area = _extract_claim_num(claims, "P2046")
                elev = _extract_claim_num(claims, "P2044")
                inc = _extract_claim_num(claims, "P571")
                res["population"] = f"{int(pop):,}".replace(",", " ") + " чел." if pop else "—"
                res["area"] = (f"{area:,.1f}".replace(",", " ") + " км²") if area else "—"
                if elev is not None:
                    res["extra_lbl"], res["extra_val"] = "Высота н.у.м.", f"{int(round(elev))} м"
                elif inc:
                    res["extra_lbl"], res["extra_val"] = "Основан", f"{inc} г."
                else:
                    res["extra_lbl"], res["extra_val"] = "Координаты", f"{city['lat']:.2f}°, {city['lon']:.2f}°"
            except Exception:
                pass

        res["done"] = True
        if len(res) > 2:
            c2 = _load_cache()
            c2[key] = res
            _save_cache(c2)
            on_ready(res)
        else:
            on_ready(res)

    threading.Thread(target=_worker, daemon=True).start()
