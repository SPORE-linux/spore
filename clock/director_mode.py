import subprocess, shutil
import gi
gi.require_version("Gtk", "3.0")
from gi.repository import Gtk, Gdk, GLib
from clock_backend import CATALOG_CITIES, save_cfg
import alarm_tab

def attach_director(app):
    state = {"running": False, "timers": list(), "audio": None}

    def _stop_audio():
        if state["audio"]:
            try: state["audio"].terminate()
            except Exception: pass
            state["audio"] = None

    def _play_track():
        _stop_audio()
        trk = "/home/rusl0n/Загрузки/1232.m4a"
        if shutil.which("ffplay"):
            state["audio"] = subprocess.Popen(["ffplay", "-nodisp", "-autoexit", "-ss", "10.00", "-t", "38.0", "-volume", "7", trk], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        elif shutil.which("mpv"):
            state["audio"] = subprocess.Popen(["mpv", "--no-video", "--start=10.00", "--length=38.0", "--volume=8", trk], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    def _clear_timers():
        for tid in state["timers"]:
            try: GLib.source_remove(tid)
            except Exception: pass
        state["timers"].clear()

    def _sched(delay_ms, fn):
        def _wrap():
            fn()
            return False
        state["timers"].append(GLib.timeout_add(int(delay_ms), _wrap))

    def _pulse_btn(cv, btn_key, is_sw=False):
        if not cv: return
        cv._hover = btn_key
        if is_sw:
            cv._press_btn = btn_key; cv._press_t = 1.0
        elif hasattr(cv, "_btn_anim"):
            cv._btn_anim["press"] = btn_key; cv._btn_anim["press_t"] = 1.0
        cv.ensure_anim()
        def _rel():
            if getattr(cv, "_hover", None) == btn_key:
                cv._hover = None; cv.ensure_anim()
            return False
        GLib.timeout_add(220, _rel)

    def _find_artem():
        for c in CATALOG_CITIES:
            nm = c.get("name", "").lower()
            if "артем" in nm or "артём" in nm or "artem" in nm:
                return dict(c)
        return {"name": "Артём", "country": "Россия", "tz": "Asia/Vladivostok", "lat": 43.35, "lon": 132.18}

    def start_director(*_args):
        print("[DIRECTOR] Зажата '=' -> Старт через 4.2 сек...", flush=True)
        _clear_timers(); _stop_audio(); state["running"] = True
        artem = _find_artem()

        app.switch_tab("world")
        app.scrubber.set_value(0.0, smooth=False)
        app.cfg["cities"] = list(x for x in app.cfg.get("cities", list()) if x.get("name") != artem["name"])
        app.cfg["alarms"] = list(x for x in app.cfg.get("alarms", list()) if x.get("id") != "al_dir_demo")
        app.cfg["timers"] = list()
        save_cfg(app.cfg)
        app.world_map.cities = app.cfg["cities"]
        app.overlap_widget.cities = app.cfg["cities"]
        app.selected_city = None; app.search_entry.set_text("")
        app.right_stack.set_visible_child_name("overlap")
        app.world_map.reset_view()

        t0 = 4200
        _sched(t0, _play_track)

        _sched(t0 + 0, lambda: app.world_map.focus_on(48.0, 46.0, zoom=2.55))
        _sched(t0 + 750, lambda: app.world_map.focus_on(118.0, 38.0, zoom=2.55))
        _sched(t0 + 1500, lambda: app.world_map.focus_on(18.0, 46.0, zoom=2.35))
        _sched(t0 + 2150, lambda: app._select_city_card(app.cfg["cities"][0] if app.cfg.get("cities") else {"name": "Токио", "country": "Япония", "tz": "Asia/Tokyo", "lat": 35.68, "lon": 139.69}))
        _sched(t0 + 3000, lambda: (setattr(app, "selected_city", None), app.right_stack.set_visible_child_name("overlap"), app.world_map.reset_view()))
        _sched(t0 + 3650, lambda: app.scrubber.set_value(9.5, smooth=True))
        _sched(t0 + 4450, lambda: app.scrubber.set_value(-8.0, smooth=True))
        _sched(t0 + 5250, lambda: app.scrubber.set_value(0.0, smooth=True))
        _sched(t0 + 5900, lambda: (app.search_entry.grab_focus(), app._open_search_panel()))
        for idx, ch in enumerate(("А", "Ар", "Арт", "Артё", "Артём")):
            _sched(t0 + 6200 + idx * 230, lambda s=ch: app.search_entry.set_text(s))
        _sched(t0 + 7550, lambda: app._select_city_card(artem))
        _sched(t0 + 8950, lambda: (app.search_entry.set_text(""), app._add_fav_city(artem)))

        def _alarm_open():
            app.switch_tab("alarm")
            app.alarm_right_stack.set_transition_duration(150)
            demo_al = {"id": "al_dir_demo", "hour": 16, "minute": 0, "label": "День", "days": list(), "enabled": True}
            app.cfg.setdefault("alarms", list()).append(demo_al)
            save_cfg(app.cfg)
            app.alarm_horizon.alarms = app.cfg["alarms"]
            app.alarm_horizon.notify_changed()
            app.alarm_list_canvas.queue_draw()
            alarm_tab._open_alarm_drawer(app, lambda *_: None, demo_al, is_new=False)

        def _alarm_weekdays():
            for a in app.cfg.get("alarms", list()):
                if a.get("id") == "al_dir_demo":
                    a["days"] = list((0, 1, 2, 3, 4)); break
            save_cfg(app.cfg); app.alarm_horizon.notify_changed()
            if getattr(app, "_drawer_sync_fn", None): app._drawer_sync_fn()

        def _alarm_to_list():
            app.alarm_horizon.selected_id = None; app._drawer_sync_fn = None
            app.alarm_horizon.notify_changed(); app.alarm_list_canvas._ensure_anim()
            app.alarm_right_stack.set_transition_type(Gtk.StackTransitionType.SLIDE_RIGHT)
            app.alarm_right_stack.set_visible_child_name("summary")

        def _alarm_toggle(en_val):
            for a in app.cfg.get("alarms", list()):
                if a.get("id") == "al_dir_demo":
                    a["enabled"] = en_val; break
            save_cfg(app.cfg); app.alarm_horizon.queue_draw(); app.alarm_list_canvas._ensure_anim()

        def _alarm_delete():
            target = next((a for a in app.cfg.get("alarms", list()) if a.get("id") == "al_dir_demo"), None)
            if target:
                app.alarm_horizon.spawn_delete_particles(target)
                app.cfg["alarms"] = list(x for x in app.cfg.get("alarms", list()) if x.get("id") != "al_dir_demo")
                save_cfg(app.cfg)
            app.alarm_horizon.alarms = app.cfg["alarms"]
            app.alarm_horizon.notify_changed(); app.alarm_list_canvas._ensure_anim()

        _sched(t0 + 10780, _alarm_open)
        for step_i, (hh, mm) in enumerate(((19, 0), (22, 30), (2, 0), (6, 0), (9, 30), (13, 0))):
            _sched(t0 + 11300 + step_i * 420, lambda h=hh, m=mm: alarm_tab._move_alarm(app, lambda *_: None, "al_dir_demo", h, m))
        _sched(t0 + 13900, _alarm_weekdays)
        _sched(t0 + 14350, _alarm_to_list)
        _sched(t0 + 14750, lambda: _alarm_toggle(False))
        _sched(t0 + 15250, lambda: _alarm_toggle(True))
        _sched(t0 + 15700, _alarm_delete)

        def _sw_start():
            app.switch_tab("stopwatch")
            cv = getattr(app, "_sw_canvas", None); st = getattr(app, "_sw_state", None)
            if cv and st:
                cv._hist_mode = False
                if st.get("running"): st["toggle"]()
                st["elapsed"] = 0.0; st["laps"].clear(); cv._lap_anim.clear()
                _pulse_btn(cv, "pri", is_sw=True); st["toggle"]()

        def _sw_lap():
            cv = getattr(app, "_sw_canvas", None); st = getattr(app, "_sw_state", None)
            if st and st.get("running"):
                _pulse_btn(cv, "sec", is_sw=True); st["lap_or_reset"]()

        def _sw_pause():
            cv = getattr(app, "_sw_canvas", None); st = getattr(app, "_sw_state", None)
            if st and st.get("running"):
                _pulse_btn(cv, "pri", is_sw=True); st["toggle"]()

        def _sw_reset_and_hist():
            cv = getattr(app, "_sw_canvas", None); st = getattr(app, "_sw_state", None)
            if cv and st:
                if st.get("running"): st["toggle"]()
                _pulse_btn(cv, "sec", is_sw=True)
                if st.get("elapsed", 0.0) > 0.1: st["lap_or_reset"]()
                cv._hist_mode = True; cv._sel_hist_idx = 0; cv.ensure_anim()

        _sched(t0 + 16300, _sw_start)
        _sched(t0 + 16900, _sw_lap)
        _sched(t0 + 17500, _sw_lap)
        _sched(t0 + 18100, _sw_lap)
        _sched(t0 + 18750, _sw_pause)
        _sched(t0 + 19450, _sw_reset_and_hist)

        def _tm_open():
            app.switch_tab("timer")
            cv = getattr(app, "_timer_canvas", None)
            if cv:
                if cv._active_timer() is not None: cv._on_btn("sec")
                cv._set_from_sec(300); cv.ensure_anim()

        def _tm_btn(bkey):
            cv = getattr(app, "_timer_canvas", None)
            if cv: _pulse_btn(cv, bkey, is_sw=False); cv._on_btn(bkey)

        def _finish_all():
            state["running"] = False
            print("[DIRECTOR] Весь дубль завершён!", flush=True)

        _sched(t0 + 21950, _tm_open)
        _sched(t0 + 23050, lambda: _tm_btn("add_300"))
        _sched(t0 + 23950, lambda: _tm_btn("add_600"))
        _sched(t0 + 25170, lambda: _tm_btn("pri"))
        _sched(t0 + 27150, lambda: _tm_btn("pri"))
        _sched(t0 + 27750, lambda: _tm_btn("sec"))
        _sched(t0 + 28600, _finish_all)
        return True

    ag = Gtk.AccelGroup()
    app.add_accel_group(ag)
    for kv in (Gdk.KEY_equal, Gdk.KEY_plus, Gdk.KEY_KP_Add):
        ag.connect(kv, 0, Gtk.AccelFlags.VISIBLE, start_director)
    ag.connect(Gdk.KEY_Escape, 0, Gtk.AccelFlags.VISIBLE, lambda *_: (_clear_timers(), _stop_audio(), state.update(running=False), True)[-1])

    app.add_events(Gdk.EventMask.KEY_PRESS_MASK)
    def _on_key(_w, ev):
        if ev.keyval in (Gdk.KEY_equal, Gdk.KEY_plus, Gdk.KEY_KP_Add) or getattr(ev, "string", "") == "=" or getattr(ev, "hardware_keycode", 0) == 21:
            return start_director()
        return False
    app.connect("key-press-event", _on_key)
