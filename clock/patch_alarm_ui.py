
    def _on_alarm_dial_drag(self, aid, h, m):
        for a in self.cfg.get("alarms", []):
            if a["id"] == aid:
                a["hour"], a["minute"] = h, m
                break
        save_cfg(self.cfg)
        self._refresh_alarms_ui(keep_dial=True)

    def _refresh_alarms_ui(self, keep_dial=False):
        alarms = self.cfg.get("alarms", [])
        if not keep_dial:
            self.alarm_dial.alarms = alarms
            if not self.alarm_dial.selected_alarm and alarms:
                self.alarm_dial.selected_alarm = alarms[0]
            self.alarm_dial.queue_draw()

        for ch in self.alarms_box.get_children():
            self.alarms_box.remove(ch)

        days_ru = ["Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Вс"]
        for a in alarms:
            card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
            card.get_style_context().add_class("card")

            row1 = Gtk.Box(spacing=8)
            t_btn = Gtk.Button()
            t_btn.get_style_context().add_class("city-item")
            t_lbl = Gtk.Label(xalign=0)
            t_lbl.set_markup(f"<span size='18000' weight='bold'>{a['hour']:02d}:{a['minute']:02d}</span>  <span foreground='#8b8f9c'>{a.get('label', '')}</span>")
            t_btn.add(t_lbl)
            t_btn.connect("clicked", lambda _w, al=a: (setattr(self.alarm_dial, "selected_alarm", al), self.alarm_dial.queue_draw(), self._open_alarm_editor(al)))
            _bind_cursor(t_btn, "pointer")
            row1.pack_start(t_btn, True, True, 0)

            sw = Gtk.Switch(); sw.set_active(bool(a.get("enabled")))
            sw.set_valign(Gtk.Align.CENTER)
            sw.connect("notify::active", self._on_alarm_toggle, a["id"])
            row1.pack_end(sw, False, False, 0)
            card.pack_start(row1, False, False, 0)

            # Чипы дней недели
            d_row = Gtk.Box(spacing=4)
            active_days = set(a.get("days", []))
            for idx_d, d_name in enumerate(days_ru):
                dl = Gtk.Label(label=d_name)
                dl.get_style_context().add_class("kbd" if idx_d in active_days else "muted")
                d_row.pack_start(dl, False, False, 0)
            card.pack_start(d_row, False, False, 0)
            self.alarms_box.pack_start(card, False, False, 0)

        self.alarms_box.show_all()

    def _open_alarm_editor(self, alarm):
        for ch in self.alarm_edit_box.get_children():
            self.alarm_edit_box.remove(ch)

        is_new = alarm is None
        cur = dict(alarm) if alarm else {"id": f"al_{int(time.time()*1000)}", "hour": 8, "minute": 0, "label": "Будильник", "days":, "enabled": True}
        self.alarm_dial.selected_alarm = cur
        self.alarm_dial.queue_draw()

        hdr = Gtk.Box(spacing=8)
        hl = Gtk.Label(xalign=0); hl.set_markup(f"<b>{'НОВЫЙ БУДИЛЬНИК' if is_new else 'НАСТРОЙКА'}</b>")
        cls = Gtk.Button.new_from_icon_name("window-close-symbolic", Gtk.IconSize.MENU)
        cls.get_style_context().add_class("btn-icon-ghost"); cls.set_size_request(28, 28)
        cls.connect("clicked", lambda _w: (self.alarm_stack.set_transition_type(Gtk.StackTransitionType.SLIDE_RIGHT), self.alarm_stack.set_visible_child_name("list")))
        _bind_cursor(cls, "pointer")
        hdr.pack_start(hl, True, True, 0); hdr.pack_end(cls, False, False, 0)
        self.alarm_edit_box.pack_start(hdr, False, False, 0)

        name_e = Gtk.Entry(); name_e.set_text(cur.get("label", ""))
        name_e.get_style_context().add_class("omni-search")
        self.alarm_edit_box.pack_start(name_e, False, False, 0)

        # Кнопки быстрого сдвига времени (-15м / +15м)
        t_row = Gtk.Box(spacing=8)
        for delta, txt_b in [(-60, "-1ч"), (-15, "-15м"), (15, "+15м"), (60, "+1ч")]:
            b = Gtk.Button(label=txt_b); b.get_style_context().add_class("reset-pill")
            def _step(_w, d=delta):
                tot = (cur["hour"] * 60 + cur["minute"] + d) % 1440
                cur["hour"], cur["minute"] = tot // 60, tot % 60
                self.alarm_dial.queue_draw()
            b.connect("clicked", _step); _bind_cursor(b, "pointer")
            t_row.pack_start(b, True, True, 0)
        self.alarm_edit_box.pack_start(t_row, False, False, 0)

        # Выбор дней недели
        days_set = set(cur.get("days", []))
        d_box = Gtk.Box(spacing=4)
        for idx_d, d_name in enumerate(["Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Вс"]):
            tb = Gtk.ToggleButton(label=d_name); tb.set_active(idx_d in days_set)
            tb.get_style_context().add_class("reset-pill")
            tb.connect("toggled", lambda w, i=idx_d: days_set.add(i) if w.get_active() else days_set.discard(i))
            _bind_cursor(tb, "pointer")
            d_box.pack_start(tb, True, True, 0)
        self.alarm_edit_box.pack_start(d_box, False, False, 0)

        save_b = Gtk.Button(label="Сохранить будильник")
        save_b.get_style_context().add_class("btn-cta-pill")
        def _save(_w):
            cur["label"] = name_e.get_text().strip() or "Будильник"
            cur["days"] = sorted(days_set)
            if is_new:
                self.cfg.setdefault("alarms", []).append(cur)
            else:
                self.cfg["alarms"] = [cur if x["id"] == cur["id"] else x for x in self.cfg.get("alarms", [])]
            save_cfg(self.cfg)
            self.alarm_dial.selected_alarm = cur
            self._refresh_alarms_ui()
            self.alarm_stack.set_transition_type(Gtk.StackTransitionType.SLIDE_RIGHT)
            self.alarm_stack.set_visible_child_name("list")
        save_b.connect("clicked", _save); _bind_cursor(save_b, "pointer")
        self.alarm_edit_box.pack_end(save_b, False, False, 0)

        if not is_new:
            del_b = Gtk.Button(label="Удалить")
            del_b.get_style_context().add_class("btn-danger-pill")
            def _del(_w):
                self.cfg["alarms"] = [x for x in self.cfg.get("alarms", []) if x["id"] != cur["id"]]
                save_cfg(self.cfg)
                self.alarm_dial.selected_alarm = None
                self._refresh_alarms_ui()
                self.alarm_stack.set_transition_type(Gtk.StackTransitionType.SLIDE_RIGHT)
                self.alarm_stack.set_visible_child_name("list")
            del_b.connect("clicked", _del); _bind_cursor(del_b, "pointer")
            self.alarm_edit_box.pack_end(del_b, False, False, 0)

        self.alarm_edit_box.show_all()
        self.alarm_stack.set_transition_type(Gtk.StackTransitionType.SLIDE_LEFT)
        self.alarm_stack.set_visible_child_name("edit")

    def _on_alarm_toggle(self, sw, _p, aid):
        for a in self.cfg.get("alarms", []):
            if a["id"] == aid:
                a["enabled"] = sw.get_active()
        save_cfg(self.cfg)
        self.alarm_dial.queue_draw()

"""

if s_al != -1 and e_al != -1:
    txt = txt[:s_al] + new_alarm_code + txt[e_al:]

open(p, "w").write(txt)
