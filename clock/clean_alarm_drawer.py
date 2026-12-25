p = "/home/rusl0n/spore/clock/alarm_tab.py"
txt = open(p).read()

s_idx = txt.find("def _open_alarm_drawer(app, bind_cursor, al")

new_drawer = """def _open_alarm_drawer(app, bind_cursor, al, is_new=False):
    app.alarm_horizon.selected_id = al["id"]
    app.alarm_horizon.focus_alarm(al)
    for ch in app.alarm_drawer.get_children():
        app.alarm_drawer.remove(ch)

    # 1. Чистая шапка: заголовок + корзина (если редактируем) + крестик
    hdr = Gtk.Box(spacing=6)
    hl = Gtk.Label(xalign=0)
    hl.set_markup(f"<span size='10500' weight='bold' foreground='#9ca3af'>{'НОВЫЙ БУДИЛЬНИК' if is_new else 'БУДИЛЬНИК'}</span>")
    hdr.pack_start(hl, True, True, 0)

    def _close(_w):
        app.alarm_horizon.selected_id = None
        app._drawer_sync_fn = None
        app.alarm_list_canvas.queue_draw()
        app.alarm_right_stack.set_transition_type(Gtk.StackTransitionType.SLIDE_RIGHT)
        app.alarm_right_stack.set_visible_child_name("summary")

    if not is_new:
        del_ico = Gtk.Button.new_from_icon_name("user-trash-symbolic", Gtk.IconSize.MENU)
        del_ico.get_style_context().add_class("btn-icon-ghost"); del_ico.set_size_request(28, 28)
        def _del(_w):
            app.cfg["alarms"] = [x for x in app.cfg.get("alarms", list()) if x["id"] != al["id"]]
            save_cfg(app.cfg); app.alarm_horizon.alarms = app.cfg["alarms"]
            _close(None)
        del_ico.connect("clicked", _del); bind_cursor(del_ico, "pointer")
        hdr.pack_end(del_ico, False, False, 0)

    cls = Gtk.Button.new_from_icon_name("window-close-symbolic", Gtk.IconSize.MENU)
    cls.get_style_context().add_class("btn-icon-ghost"); cls.set_size_request(28, 28)
    cls.connect("clicked", _close); bind_cursor(cls, "pointer")
    hdr.pack_end(cls, False, False, 0)
    app.alarm_drawer.pack_start(hdr, False, False, 0)

    # 2. Элегантный барабан времени (как в iOS: соседние цифры сверху/снизу + скролл колесом + клик)
    drum_card = Gtk.Box(spacing=6)
    drum_card.get_style_context().add_class("card")
    drum_card.set_margin_top(4)

    h_prev, h_cur, h_next = Gtk.Label(), Gtk.Label(), Gtk.Label()
    m_prev, m_cur, m_next = Gtk.Label(), Gtk.Label(), Gtk.Label()

    def _sync_drum():
        hh, mm = al["hour"], al["minute"]
        h_prev.set_markup(f"<span size='13000' foreground='#3f4451'>{(hh - 1) % 24:02d}</span>")
        h_cur.set_markup(f"<span size='32000' weight='bold' foreground='#ffffff'>{hh:02d}</span>")
        h_next.set_markup(f"<span size='13000' foreground='#3f4451'>{(hh + 1) % 24:02d}</span>")

        m_prev.set_markup(f"<span size='13000' foreground='#3f4451'>{(mm - 1) % 60:02d}</span>")
        m_cur.set_markup(f"<span size='32000' weight='bold' foreground='#ffffff'>{mm:02d}</span>")
        m_next.set_markup(f"<span size='13000' foreground='#3f4451'>{(mm + 1) % 60:02d}</span>")
        app.alarm_horizon.queue_draw(); app.alarm_list_canvas.queue_draw()

    app._drawer_sync_fn = _sync_drum

    def _make_wheel(lp, lc, ln, step_fn):
        col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        b_up = Gtk.Button(); b_up.get_style_context().add_class("city-item"); b_up.add(lp)
        b_dn = Gtk.Button(); b_dn.get_style_context().add_class("city-item"); b_dn.add(ln)
        b_up.connect("clicked", lambda _w: (step_fn(-1), save_cfg(app.cfg), _sync_drum()))
        b_dn.connect("clicked", lambda _w: (step_fn(1), save_cfg(app.cfg), _sync_drum()))
        bind_cursor(b_up, "pointer"); bind_cursor(b_dn, "pointer")
        col.pack_start(b_up, False, False, 0)
        col.pack_start(lc, True, True, 0)
        col.pack_start(b_dn, False, False, 0)

        eb = Gtk.EventBox(); eb.add_events(Gdk.EventMask.SCROLL_MASK)
        eb.connect("scroll-event", lambda _w, ev: (step_fn(-1 if ev.direction == Gdk.ScrollDirection.UP else 1), save_cfg(app.cfg), _sync_drum(), True)[3])
        eb.add(col)
        return eb

    colon = Gtk.Label(); colon.set_markup("<span size='28000' weight='bold' foreground='#8b5cf6'>:</span>")
    drum_card.pack_start(_make_wheel(h_prev, h_cur, h_next, lambda d: al.update(hour=(al["hour"] + d) % 24)), True, True, 0)
    drum_card.pack_start(colon, False, False, 0)
    drum_card.pack_start(_make_wheel(m_prev, m_cur, m_next, lambda d: al.update(minute=(al["minute"] + d) % 60)), True, True, 0)
    _sync_drum()
    app.alarm_drawer.pack_start(drum_card, False, False, 0)

    # 3. Одна аккуратная строка круглых дней недели + пресет в заголовке
    days_set = set(al.get("days", list()))
    day_btns = list()

    d_hdr = Gtk.Box(spacing=6)
    d_lbl = Gtk.Label(xalign=0); d_lbl.set_markup("<span size='9500' weight='bold' foreground='#6b7280'>ПОВТОР</span>")
    preset_btn = Gtk.Button(label="Будни")
    preset_btn.get_style_context().add_class("reset-pill")
    def _cycle_preset(_w):
        presets = [({0,1,2,3,4}, "Будни"), ({0,1,2,3,4,5,6}, "Каждый день"), ({5,6}, "Выходные"), (set(), "Один раз")]
        cur_p = next((i for i, (s, _) in enumerate(presets) if s == days_set), -1)
        nxt_s, nxt_l = presets[(cur_p + 1) % len(presets)]
        preset_btn.set_label(nxt_l)
        for i, b in enumerate(day_btns): b.set_active(i in nxt_s)
    preset_btn.connect("clicked", _cycle_preset); bind_cursor(preset_btn, "pointer")
    d_hdr.pack_start(d_lbl, True, True, 0); d_hdr.pack_end(preset_btn, False, False, 0)
    app.alarm_drawer.pack_start(d_hdr, False, False, 0)

    d_box = Gtk.Box(spacing=4)
    for idx_d, d_name in enumerate(["П", "В", "С", "Ч", "П", "С", "В"]):
        tb = Gtk.ToggleButton(label=d_name); tb.set_active(idx_d in days_set)
        tb.get_style_context().add_class("day-circle")
        def _tog_d(w, i=idx_d):
            days_set.add(i) if w.get_active() else days_set.discard(i)
            al["days"] = sorted(days_set); save_cfg(app.cfg); app.alarm_list_canvas.queue_draw()
        tb.connect("toggled", _tog_d); bind_cursor(tb, "pointer")
        day_btns.append(tb); d_box.pack_start(tb, True, True, 0)
    app.alarm_drawer.pack_start(d_box, False, False, 0)

    # 4. Единая карточка настроек в стиле iOS (Название + Мелодия)
    opts_card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
    opts_card.get_style_context().add_class("card")

    r_name = Gtk.Box(spacing=8)
    nl = Gtk.Label(label="Название", xalign=0); nl.get_style_context().add_class("muted")
    name_e = Gtk.Entry(); name_e.set_text(al.get("label", "")); name_e.set_alignment(1.0)
    name_e.get_style_context().add_class("pro-search")
    name_e.connect("changed", lambda e: (al.update(label=e.get_text().strip() or "Будильник"), save_cfg(app.cfg), app.alarm_horizon.queue_draw(), app.alarm_list_canvas.queue_draw()))
    r_name.pack_start(nl, False, False, 0); r_name.pack_end(name_e, True, True, 0)
    opts_card.pack_start(r_name, False, False, 0)

    opts_card.pack_start(Gtk.Separator(orientation=Gtk.Orientation.HORIZONTAL), False, False, 0)

    tones = ["Импульс SPORE", "Золотой рассвет", "Мягкий пульс", "Без звука"]
    r_tone = Gtk.Box(spacing=8)
    tl = Gtk.Label(label="Сигнал", xalign=0); tl.get_style_context().add_class("muted")
    tone_btn = Gtk.Button(label=f"{al.get('tone', tones[0])}  ›")
    tone_btn.get_style_context().add_class("city-item")
    def _cycle_tone(_w):
        idx_t = (tones.index(al.get("tone", tones[0])) + 1) % len(tones)
        al["tone"] = tones[idx_t]; tone_btn.set_label(f"{al['tone']}  ›"); save_cfg(app.cfg)
    tone_btn.connect("clicked", _cycle_tone); bind_cursor(tone_btn, "pointer")
    r_tone.pack_start(tl, True, True, 0); r_tone.pack_end(tone_btn, False, False, 0)
    opts_card.pack_start(r_tone, False, False, 0)

    app.alarm_drawer.pack_start(opts_card, False, False, 0)

    # 5. Одна чистая белая пилюля снизу
    save_b = Gtk.Button(label="Сохранить")
    save_b.get_style_context().add_class("btn-cta-pill")
    save_b.connect("clicked", _close); bind_cursor(save_b, "pointer")
    app.alarm_drawer.pack_end(save_b, False, False, 0)

    app.alarm_drawer.show_all()
    app.alarm_right_stack.set_transition_type(Gtk.StackTransitionType.SLIDE_LEFT)
    app.alarm_right_stack.set_visible_child_name("detail")
