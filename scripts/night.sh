#!/usr/bin/env bash
# Ночной добив: дозалить на Диск всё, что не долилось (rclone пропускает уже залитое), собрать ссылки, опубликовать сайт.
# Параллельно — дописывать описания ИИ раз в час; когда допишет, ещё раз опубликовать.
cd "$(dirname "$0")/.."
PY=C:/Python313/python.exe
SV="F:/DND/Атлас Приключений/_служебное"
rm -f "$SV/upload.done"
(
  $PY -I -X utf8 scripts/drive_sync.py upload "Инструменты/Карты" "Инструменты/Токены"
  $PY -I -X utf8 scripts/drive_sync.py upload            # проверка всего: доливает недостающее
  $PY -I -X utf8 scripts/drive_sync.py links
  bash scripts/rebuild.sh site 2>&1 | grep -v "LF will be" | tail -3
  touch "$SV/upload.done"; echo "ЗАЛИВКА И ПУБЛИКАЦИЯ ГОТОВЫ $(date)"
) > "$SV/night-upload.log" 2>&1 &
(
  for i in $(seq 1 24); do
    $PY -I -X utf8 scripts/enrich.py > "$SV/enrich3.log" 2>&1
    head -1 "$SV/enrich3.log" | grep -q "^todo 0 " && break
    grep -q "ВСЕ МОДЕЛИ" "$SV/enrich3.log" || break
    sleep 3600
  done
  until [ -f "$SV/upload.done" ]; do sleep 120; done
  bash scripts/rebuild.sh site 2>&1 | grep -v "LF will be" | tail -3
  echo "ОПИСАНИЯ ГОТОВЫ $(date)"; head -1 "$SV/enrich3.log"
) > "$SV/night-enrich.log" 2>&1 &
wait
