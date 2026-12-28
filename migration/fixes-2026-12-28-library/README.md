# Правки 28.12.2026 — Наукова бібліотека: договір надання послуг

Документ «Правки 28.12-01.01.2027», вкладка «Правки 28.12.26», пункт «Наукова бібліотека» (`/science/library`).
Файл — вкладення листа «Наукова бібілотека / Перевірка на плагіат» від 28.12, розміщено без змін.

| Файл | Куди (`app/content/pages/science-library.uk.json`) | uuid |
| --- | --- | --- |
| `dohovir-nadannia-posluh-68-26-2026-11-23.pdf` (`Договір надання послуг 68.26 від 23.11.2026.pdf`) | «Нормативні документи», після Положення про Наукову бібліотеку | `57c0ed12-c3b3-50d3-b565-1c3d23cab35a` |

```bash
cd /root/knpu-university-be && git pull
cd migration
set -a; . /root/knpu-university-be/.env; set +a
DRUN() { docker run --rm --network webnet \
  -e DIRECTUS_URL=http://knpu-university-directus:8055 \
  -e DIRECTUS_EMAIL="$ADMIN_EMAIL" -e DIRECTUS_PASSWORD="$ADMIN_PASSWORD" \
  -e DIRECTUS_TOKEN= \
  -v /root/knpu-university-be/migration:/m -w /m python:3.12-slim python3 "$@"; }
DRUN fixes-2026-12-28-library/push_assets.py --dry-run && DRUN fixes-2026-12-28-library/push_assets.py
cd /root/knpu-university-fe && git pull
docker compose -f docker-compose.prod.yml up -d --build
docker ps --filter name=knpu-university-fe --format "{{.Status}}"   # Up N seconds
```

uuid файла — uuid5 від імені, тож `/assets/<uuid>` у тексті збігається на локалі й на проді.
