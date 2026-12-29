# Правки 29.12.2026 — факультет дошкільної освіти, «Вступнику»

Документ «Правки 28.12-01.01.2027», вкладка «Правки 29.12.26». Текст сторінки
(`knpu-university-fe/app/content/structure/preschool/admission.uk.json`) замінено текстом із вкладення листа
«Дошфак» від 28.12 (`_А2_Дошкільна освіта_Актуальна інформація щодо вступу_на_05.05.2026.docx`).
QR-коди — картинки з того ж файла, без перетискання.

| Файл | Посилання | uuid |
| --- | --- | --- |
| `preschool-qr-faculty.png` | без посилання (див. нижче) | `ef441768-a0f0-5756-b09a-8256e0e98a8c` |
| `preschool-qr-facebook.png` | https://www.facebook.com/groups/1352145248216025 | `751ae759-c676-54e2-8497-22696b11aa2e` |
| `preschool-qr-instagram.png` | https://www.instagram.com/doshfak_hnpu_/ | `638e4831-4452-51c3-96ac-c7273206baf2` |

## Чого тут немає і чому

- QR факультету веде на `http://hnpu.edu.ua/uk/division/fakultet-doshkilnoyi-osvity` — на новому сайті це 404,
  тому картинку залишено без посилання.
- Посилання на MathCorporation з листа не ставили: це запит на погодження партнерства, а не правка.

## Прод

```bash
cd /root/knpu-university-be && git pull
cd migration
set -a; . /root/knpu-university-be/.env; set +a
DRUN() { docker run --rm --network webnet \
  -e DIRECTUS_URL=http://knpu-university-directus:8055 \
  -e DIRECTUS_EMAIL="$ADMIN_EMAIL" -e DIRECTUS_PASSWORD="$ADMIN_PASSWORD" \
  -e DIRECTUS_TOKEN= \
  -v /root/knpu-university-be/migration:/m -w /m python:3.12-slim python3 "$@"; }
DRUN fixes-2026-12-29-preschool/push_assets.py --dry-run && DRUN fixes-2026-12-29-preschool/push_assets.py
cd /root/knpu-university-fe && git pull
docker compose -f docker-compose.prod.yml up -d --build
docker ps --filter name=knpu-university-fe --format "{{.Status}}"   # Up N seconds
```
