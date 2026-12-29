# Правки 29.12.2026 — «Якість освіти»: анкети ОНП «Філософія» 2026

Документ «Правки 28.12-01.01.2027», пункт «Навчально-методичний відділ забезпечення якості освіти»
(`/education/quality?tab=quality`). Лист Центру забезпечення якості освіти «Fwd: На сайт» від 29.12.
Куди: `app/content/pages/quality-centre-quality.uk.json`, «Третій (освітньо-науковий) рівень вищої освіти»,
ОНП «Філософія», після анкет 2025 року.

| Файл (вкладення) | Назва посилання | uuid |
| --- | --- | --- |
| `anketa-1-onp-filosofiia-osvitnii-protses-2026.pdf` (`2026_1_ONP_Philosophiya_otsiniuvannia_osvitnoho_protsesu_zdobuvachamy.pdf`) | Результати анкети № 1 «Оцінювання якості освітнього процесу здобувачами третього (освітньо-наукового) рівня вищої освіти» 2026 рік | `88e16f87-b5b5-5299-879b-869b0036c071` |
| `anketa-2-onp-filosofiia-robotodavtsi-2026.pdf` (`2026_2_ONP_Philosophiya_Ocіnyuvannya_spіvpracі_z_robotodavcyami.pdf`) | Результати анкети № 2 «Оцінювання співпраці з роботодавцями» 2026 рік | `33876a08-a56f-5d0d-b14d-7d99f5ba1f96` |

```bash
cd /root/knpu-university-be && git pull
cd migration
set -a; . /root/knpu-university-be/.env; set +a
DRUN() { docker run --rm --network webnet \
  -e DIRECTUS_URL=http://knpu-university-directus:8055 \
  -e DIRECTUS_EMAIL="$ADMIN_EMAIL" -e DIRECTUS_PASSWORD="$ADMIN_PASSWORD" \
  -e DIRECTUS_TOKEN= \
  -v /root/knpu-university-be/migration:/m -w /m python:3.12-slim python3 "$@"; }
DRUN fixes-2026-12-29-quality/push_assets.py --dry-run && DRUN fixes-2026-12-29-quality/push_assets.py
cd /root/knpu-university-fe && git pull
docker compose -f docker-compose.prod.yml up -d --build
docker ps --filter name=knpu-university-fe --format "{{.Status}}"   # Up N seconds
```

uuid файла — uuid5 від імені, тож `/assets/<uuid>` у тексті збігається на локалі й на проді.
