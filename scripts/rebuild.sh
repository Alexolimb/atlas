#!/usr/bin/env bash
# Полная пересборка «Атласа Приключений» (запускать из Git Bash): bash scripts/rebuild.sh [шаги]
# Шаги по умолчанию: data — карточки, обложки, описания; place — разложить по папкам; scan — проверка Defender;
#                    drive — выгрузка на Google Диск и ссылки; site — собрать карточки и опубликовать сайт.
set -e
cd "$(dirname "$0")/.."
PY=C:/Python313/python.exe
SV="F:/DND/Атлас Приключений/_служебное"
STEPS="${*:-data place scan drive site}"
for s in $STEPS; do
  echo "=== $s ==="
  case $s in
    data)
      $PY -I -X utf8 scripts/catalog.py | tail -1
      $PY -P -X utf8 scripts/pdf_text.py | tail -1          # pymupdf — из пользовательских пакетов, поэтому -P, не -I
      $PY -I -X utf8 scripts/build_cards.py
      $PY -I -X utf8 scripts/enrich.py | tail -2            # бесплатный Groq, дописывает enrich.json
      $PY -I -X utf8 scripts/build_cards.py ;;
    place)
      $PY -I -X utf8 scripts/organize.py --go | tail -3 ;;
    scan)
      "/c/Program Files/Windows Defender/MpCmdRun.exe" -Scan -ScanType 3 -File "F:\\DND\\Атлас Приключений" > "$SV/defender.log" 2>&1 || true
      tail -5 "$SV/defender.log" ;;
    drive)
      $PY -I -X utf8 scripts/drive_sync.py upload
      $PY -I -X utf8 scripts/drive_sync.py links ;;
    site)
      $PY -I -X utf8 scripts/build_cards.py
      git add -A && git commit -qm "Обновление каталога $(date +%d.%m.%Y)" || true
      git push -q origin main
      git push -q -f origin "$(git subtree split --prefix site -q)":refs/heads/gh-pages
      echo "Сайт: https://alexolimb.github.io/atlas/" ;;
  esac
done
