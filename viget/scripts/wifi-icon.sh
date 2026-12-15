#!/bin/sh
ICONS="/opt/spore/viget/icons"
# Читаем уровень сигнала напрямую из /proc/net/wireless (мгновенно, без сканирования эфира)
QUAL=$(awk 'NR==3 {gsub(/\./,"",$3); print int($3)}' /proc/net/wireless 2>/dev/null)

if [ -z "$QUAL" ]; then
  # Фоллбэк через nmcli без рескана, если /proc/net/wireless пуст
  SIGNAL=$(nmcli --rescan no -t -f IN-USE,SIGNAL dev wifi 2>/dev/null | grep '^\*:' | cut -d: -f2 | head -n 1)
else
  # Переводим качество 0..70 в проценты 0..100
  SIGNAL=$(( QUAL * 100 / 70 ))
  [ "$SIGNAL" -gt 100 ] && SIGNAL=100
fi

if [ -z "$SIGNAL" ]; then
  # Проверяем, есть ли хотя бы проводное подключение
  if nmcli -t -f TYPE,STATE dev 2>/dev/null | grep -q '^ethernet:connected'; then
    echo "$ICONS/wifi-full.svg"
  else
    echo "$ICONS/wifi-off.svg"
  fi
elif [ "$SIGNAL" -le 35 ]; then
  echo "$ICONS/wifi-low.svg"
elif [ "$SIGNAL" -le 70 ]; then
  echo "$ICONS/wifi-mid.svg"
else
  echo "$ICONS/wifi-full.svg"
fi
