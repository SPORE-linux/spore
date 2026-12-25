# SPORE OS — Технический отчёт по исправлению смены обоев, тем, иконок, выделения и планировщика

**Дата:** 09.12.2026  
**Статус:** Исправлено и проверено в живой сессии (Void Linux + XFCE 4.20)

---

## 1. Сводка решённых проблем

| Проблема | Было | Стало |
| :--- | :--- | :--- |
| **Скорость смены обоев и темы** | **21.91 сек** (и до 35+ сек при двойном прогоне) | **~4–6 сек** (а автосмена по времени — **0.11–0.14 сек** без блокировки ввода) |
| **Заморозка мыши и клавиатуры** | `ThemeApplyGuard` блокировал ввод на всё время пересборки темы; при гонках клавиатура могла залипнуть | Ввод при смене обоев **не блокируется (`0.00s` фриза)**; в `ThemeApplyGuard` добавлен страхующий watchdog на `2.5s` |
| **Чёрный экран при рестарте стола** | При перезапуске `xfdesktop` экран темнел на 1–2 секунды | Подложка root-окна через `feh --bg-fill` перед перезапуском `xfdesktop` — переход бесшовный |
| **Слёт авторских иконок** | `render_icons` затирал `scalable/places/`, а `settings.ini` перезаписывался без `gtk-icon-theme-name=spore` | `sync_icons.py` кэширует PNG по `mtime`, `render_places_pngs()` рендерит в 6 потоков, `settings.ini` сохраняет имя темы иконок |
| **Цвет выделения на столе и в Thunar** | `gtk-theme-name=spore-a` в `settings.ini` и отсутствие `gtk-dark.css` ломали живое переключение A/B-тем | Атомарная запись CSS, синхронизация `spore-a` и `spore-b` (`gtk.css` + `gtk-dark.css`), удаление жёсткого переопределения из `settings.ini` |
| **Сброс ярлыков рабочего стола в ряд** | При рестарте `xfdesktop` сбрасывал координаты в левый столбец (`col: 0`) и хранил 669 строк мусора `/spore-build/` в `icons.screen0.yaml` | Двухэтапное обновление: сначала рестарт `xfdesktop` (обновление выделения), через `1.2s` восстановление очищенного `icons.screen0.yaml` + `xfdesktop --reload` |
| **Автосмена День/Ночь по расписанию** | `wall_scheduler.py` запускался через `shell=True`, умирал при закрытии Настроек и не видел `DBUS_SESSION_BUS_ADDRESS` | Независимый демон (`start_new_session=True`), сам читает `DISPLAY` и `DBUS_SESSION_BUS_ADDRESS` из `xfce4-session`, запускается при старте панели |

---

## 2. Подробный разбор причин и решений

### 2.1. Ускорение смены обоев с 21.91s до ~5s
1. **Убрана повторная перерисовка PNG в `sync_icons.py`:** ранее при каждом вызове заново запускалось ~190 процессов `rsvg-convert` (~4 сек). Добавлена проверка `mtime`: `rsvg-convert` вызывается только если PNG отсутствует или старше исходного SVG.
2. **Параллельный рендер иконок папок (`ensure_icons.py`):** в `render_places_pngs()` последовательный цикл заменён на `ThreadPoolExecutor(max_workers=6)`.
3. **Устранение двойных прогонов `apply_profile`:** при одновременном срабатывании `set_wallpaper_now()` и `watch_wallpaper()` из `spore-bar.py` повторный прогон по `/tmp/spore_apply_pending` пропускается, если конфигурация не изменилась.
4. **Фоновая компиляция курсоров:** в режимах `preset`/`custom` пересборка курсоров вынесена в фоновый поток, чтобы не задерживать интерфейс.

### 2.2. Бесшовная автосмена День/Ночь и защита ввода (`silent=True`)
* В `set_wallpaper_now(..., silent=True)` и `apply_profile(..., silent=True)` отключён захват ввода (`ThemeApplyGuard`).
* Открытые окна `Thunar` при тихой смене не закрываются (`_has_open_thunar_windows()`), перезапускается только фоновый `thunar --daemon`.
* В `theme_apply_guard.py` добавлен аварийный `threading.Timer(2.5, self.unlock)`, гарантирующий невозможность вечной блокировки клавиатуры.

### 2.3. Сохранение авторских иконок и защита от `SIGBUS` у `xfdesktop`
* Убран фоновый запуск `gtk-update-icon-cache -t` во время работы `xfdesktop` — перезапись mmap-файла `.icon-theme.cache` на лету вызывала падение `xfdesktop` с `SIGBUS`.
* В `apply_ui_variant()` при перезаписи `~/.config/gtk-3.0/gtk.css` используется атомарная запись через `.tmp` + `os.replace()`, а в `settings.ini` всегда сохраняются `gtk-icon-theme-name=spore` и `gtk-cursor-theme-name`.

### 2.4. Двухэтапное обновление выделения и восстановление позиций ярлыков
* **Причина сброса ярлыков:** при холодном старте `xfdesktop 4.20` на долю секунды пересчитывает `workarea` до учёта верхней панели `spore-bar` и перестраивает сетку иконок в `col: 0`, а в `icons.screen0.yaml` накапливались дублирующиеся блоки `- level: 0` и сотни записей из `/spore-build/`.
* **Решение (`desktop_icons_sync.py` + `settings_core.py`):**
  1. Перед перезапуском `xfdesktop` вызывается `xfdesktop --quit`, затем `desktop_icons_sync.py` удаляет пути `/spore-build/` и оставляет один актуальный блок `- level: 0`, сохраняя копию в `/tmp/spore_icons_saved.yaml`.
  2. Поднимается новый `xfdesktop` (на подложке `feh`) — обновляется **цвет выделения** из нового `gtk.css`.
  3. Через `1.2s`, когда `xfdesktop` уже инициализировал `workarea`, `/tmp/spore_icons_saved.yaml` копируется обратно в `~/.config/xfce4/desktop/icons.screen0.yaml` и выполняется `xfdesktop --reload` — ярлыки возвращаются строго на свои `row` и `col`.

### 2.5. Надёжный демон расписания (`wall_scheduler.py`)
* В `page_wall.py` убраны `shell=True` и самоубийственный `pkill -f` перед запуском планировщика.
* `wall_scheduler.py` стартует с `start_new_session=True, close_fds=True`, каждые 5 секунд считывает живые `DISPLAY`, `DBUS_SESSION_BUS_ADDRESS`, `XAUTHORITY` и `XDG_RUNTIME_DIR` из `/proc/<pid>/environ` процесса `xfce4-session` и автоматически поднимается при старте `spore-bar.py`.

---

## 3. Изменённые и добавленные файлы

1. `/opt/spore/settings/settings_core.py` — тихий режим `silent=True`, атомарная запись `gtk.css`, A/B-темы `spore-a`/`spore-b`, двухэтапный рестарт `xfdesktop` с подложкой `feh` и сохранением ярлыков.
2. `/opt/spore/settings/desktop_icons_sync.py` *(новый)* — очистка `icons.screen0.yaml` от мусора `/spore-build/` и удаление дублирующих конфигов `level: 0`.
3. `/opt/spore/settings/wall_scheduler.py` — независимый демон автосмены обоев и светлой/тёмной темы с автоподхватом переменных графической сессии.
4. `/opt/spore/settings/page_wall.py` — корректный запуск `wall_scheduler.py` без привязки к окну Настроек.
5. `/opt/spore/settings/theme_apply_guard.py` — watchdog-таймер `2.5s` на разблокировку ввода.
6. `/opt/spore/icons/sync_icons.py` — кэширование сгенерированных PNG по `mtime`.
7. `/opt/spore/icons/ensure_icons.py` — многопоточный рендер PNG-иконок папок (`ThreadPoolExecutor`).
8. `/opt/spore/viget/spore-bar.py` — автозапуск `wall_scheduler.py` при старте сессии и тихая реакция на смену обоев.

---

## 4. Чеклист перед сборкой Live-ISO (`void-mklive`)

1. Скопировать обновлённые директории `/opt/spore/settings/`, `/opt/spore/icons/` и `/opt/spore/viget/` в образ/скелет Live-ISO.
2. Убедиться, что в `/etc/skel/.local/share/themes/` (или при первом входе) создаются каталоги `spore-a` и `spore-b` с `index.theme`, `gtk-3.0/gtk.css` и `gtk-3.0/gtk-dark.css`, а в `/etc/skel/.config/gtk-3.0/settings.ini` **отсутствует** жёсткая строка `gtk-theme-name=...`.
3. Удалить временные логи отладки (`/tmp/spore_sched.log`, `/tmp/spore_sel.log`, `/tmp/spore_icons_pos.log`) и бинарные кэши `.icon-theme.cache` перед запаковкой `squashfs`.
