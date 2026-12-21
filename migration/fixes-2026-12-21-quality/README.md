# Правки 21.12.2026 — «Якість освіти»: анкети ОП «Географія в закладах освіти» (бакалаври) 2026

Документ «Правки 21-25.12.2026», вкладка «Правки 21.12.26», пункт «Навчально-методичний відділ
забезпечення якості освіти» (`/education/quality?tab=quality`). Лист Центру забезпечення якості
освіти від 21.12 («Прохання розмістити результати анкетування на сайті відділу», «Факультет —
Історії і права»), три PDF-вкладення.

| Файл | Куди (`app/content/pages/quality-centre-quality.uk.json`, «Історії і права», результати) |
| --- | --- |
| `anketa-1-heohrafiia-bak-osvitnii-protses-2026.pdf` (`2026_Анкета 1_Географія в закладах освіти_бакалавр.pdf`) | після «…освітня програма Географія в закладах освіти» 2024 рік |
| `anketa-4-heohrafiia-bak-robotodavtsi-2026.pdf` (`2026_Анкета_4_Географія в закладах освіти бак (співпраця з роботодавцями).pdf`) | після «№ 4 ОП Географія в закладах освіти «Оцінювання співпраці з роботодавцями» 2023 рік» |
| `anketa-5-heohrafiia-bak-praktyka-2026.pdf` (`2026_Анкета 5_ Географія в закладах освіти_бакалавр (після практики).pdf`) | після «№5 ОП Географія в закладах освіти … (після проходження практики)» 2024 рік» |

```bash
cd /root/knpu-university-be && git pull
cd migration
set -a; . /root/knpu-university-be/.env; set +a
DRUN() { docker run --rm --network webnet \
  -e DIRECTUS_URL=http://knpu-university-directus:8055 \
  -e DIRECTUS_EMAIL="$ADMIN_EMAIL" -e DIRECTUS_PASSWORD="$ADMIN_PASSWORD" \
  -e DIRECTUS_TOKEN= \
  -v /root/knpu-university-be/migration:/m -w /m python:3.12-slim python3 "$@"; }
DRUN fixes-2026-12-21-quality/push_assets.py --dry-run && DRUN fixes-2026-12-21-quality/push_assets.py
cd /root/knpu-university-fe && git pull
docker compose -f docker-compose.prod.yml up -d --build
docker ps --filter name=knpu-university-fe --format "{{.Status}}"   # Up N seconds
```

uuid файла — uuid5 від імені, тож `/assets/<uuid>` у тексті збігається на локалі й на проді.
