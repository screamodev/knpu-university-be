# Правки 03.12.2026

Документ «Правки 30.11-04.12.2026», пункти «Правки 03.12.26».

| Файл | Куди |
| --- | --- |
| `kaf-ukr-hurtok-2026-11-24.jpg` (`24_11_2026.jpg`) | кафедра українознавства → «Наукова діяльність» → секція «Українсько-польські порівняльні студії» → «Новини гуртка» |
| `kaf-ukr-narada-chernivtsi-2026-12-01.jpg` (`01_12_2026.jpg`) | кафедра українознавства → «Співпраця» |

Приймальна комісія («Для сайту ХНПУ - ПК.docx») — лише фронтенд, файлів і даних тут немає.

```bash
cd /root/knpu-university-be && git pull
cd migration
set -a; . /root/knpu-university-be/.env; set +a
DRUN() { docker run --rm --network webnet \
  -e DIRECTUS_URL=http://knpu-university-directus:8055 \
  -e DIRECTUS_EMAIL="$ADMIN_EMAIL" -e DIRECTUS_PASSWORD="$ADMIN_PASSWORD" \
  -e DIRECTUS_TOKEN= \
  -v /root/knpu-university-be/migration:/m -w /m python:3.12-slim python3 "$@"; }
DRUN fixes-2026-12-03/push_assets.py --dry-run && DRUN fixes-2026-12-03/push_assets.py
cd /root/knpu-university-fe && git pull
docker compose -f docker-compose.prod.yml up -d --build
docker ps --filter name=knpu-university-fe --format "{{.Status}}"   # Up N seconds
```
