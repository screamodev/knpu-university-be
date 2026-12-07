# Правки 07.12.2026 — «Якість освіти»: анкети ОП «Політологія» (бакалаври) 2026

Документ «Правки 07-11.12.2026», вкладка «Правки 07.12.26», пункт «Навчально-методичний відділ
забезпечення якості освіти» (`/education/quality?tab=quality`). Файли — з Downloads.

| Файл | Куди (`app/content/pages/quality-centre-quality.uk.json`, «Соціально-гуманітарних наук і соціальних технологій», результати) |
| --- | --- |
| `anketa-1-politolohiia-bak-osvitnii-protses-2026.pdf` (`2026_Анк 1+ Політологія_бакалавр.pdf`) | після «…освітня програма Політологія 2025 рік» |
| `anketa-4-politolohiia-bak-robotodavtsi-2026.pdf` (`2026_Анк_4+_Політологія_бакалавр_співпраця_з_роботодавцями.pdf`) | після «№4 ОП Політологія «Оцінювання співпраці з роботодавцями» 2025 рік» |
| `anketa-5-politolohiia-bak-praktyka-2026.pdf` (`2026_Анкета_5+_Політологія_бакалавр_після_практики.pdf`) | після «№5 ОП Політологія … (після проходження практики)» 2025 рік» |

```bash
cd /root/knpu-university-be && git pull
cd migration
set -a; . /root/knpu-university-be/.env; set +a
DRUN() { docker run --rm --network webnet \
  -e DIRECTUS_URL=http://knpu-university-directus:8055 \
  -e DIRECTUS_EMAIL="$ADMIN_EMAIL" -e DIRECTUS_PASSWORD="$ADMIN_PASSWORD" \
  -e DIRECTUS_TOKEN= \
  -v /root/knpu-university-be/migration:/m -w /m python:3.12-slim python3 "$@"; }
DRUN fixes-2026-12-07-quality/push_assets.py --dry-run && DRUN fixes-2026-12-07-quality/push_assets.py
cd /root/knpu-university-fe && git pull
docker compose -f docker-compose.prod.yml up -d --build
docker ps --filter name=knpu-university-fe --format "{{.Status}}"   # Up N seconds
```

uuid файла — uuid5 від імені, тож `/assets/<uuid>` у тексті збігається на локалі й на проді.
