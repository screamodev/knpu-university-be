# Правки 15.12 — Структурні підрозділи: Підготовче відділення для іноземних громадян та осіб без громадянства

Документ «Правки 14-18.12.2026», вкладка «Правки 15.12.26», пункт «Структурні підрозділи»
(`/university/structure`): «Внести зміни згідно з описом у листі на пошті». Лист «положення, розклад»
(Центр міжнародної освіти → sitehnpu, 15.12.2026 13:39): розмістити на сторінці Центру, у блоці
«Підготовче відділення для іноземних громадян та осіб без громадянства», розклад і 2 положення, додати
керівника — Мазуркова Наталія Анатоліївна, icandiec@hnpu.edu.ua.

## Що зроблено

FE: підготовче відділення — **окрема сторінка** `/university/structure/preparatory-foreign`
(`app/pages/university/structure/preparatory-foreign.vue`, текст — `app/content/pages/preparatory-foreign.{uk,en}.json`):
опис, керівник, розділ «Положення» з трьома посиланнями (два PDF і розклад docx). У структурі університету
рядок відділення (дочірній до Центру) веде на неї; на сторінці Центру під описом відділення — посилання на
цю сторінку. EN — ті самі файли з українськими назвами, без перекладу (клієнт переклад не надсилав).

BE (цей бандл): три файли з листа, лише `files/` + `push_assets.py` (рядків колекцій немає):

| Файл у листі | У бандлі | uuid |
|---|---|---|
| Положення про підготовче відділення.pdf | `polozhennia-pro-pidhotovche-viddilennia.pdf` | `1139651a-3a34-5268-bcd9-793f716ad99d` |
| Положення про вступ на ПВ .pdf | `polozhennia-pro-vstup-na-pv.pdf` | `2b4cc938-75ae-57f2-8580-34c865a99244` |
| Розклад.docx | `rozklad-ukrainska-dlia-inozemtsiv.docx` | `d91be9d7-483b-5099-a754-6a87ba6fd039` |

uuid детерміновані (uuid5 від імені, namespace
`uuid5(NAMESPACE_URL, 'https://hnpu.edu.ua/migration/fixes-2026-12-15-preparatory')`).

## Чого тут немає і чому

- **Таблиці розкладу на сторінці немає** — за рішенням розробника розклад лише файлом docx. (В шапці
  таблиці був би публічний PIN-код для дзвінка на зустріч — він лишається тільки всередині docx.) У самому
  docx розклад триває до жовтня 2027, прев'ю в Gmail обрізане на червні 2027.
- Схема й рядки Directus не міняються: сторінки живуть у JSON фронта (рядків `static_pages` з
  `international-education` і `preparatory-foreign` на проді немає).

## Як накотити

```bash
cd /root/knpu-university-be && git pull
cd migration
set -a; . /root/knpu-university-be/.env; set +a
DRUN() { docker run --rm --network webnet \
  -e DIRECTUS_URL=http://knpu-university-directus:8055 \
  -e DIRECTUS_EMAIL="$ADMIN_EMAIL" -e DIRECTUS_PASSWORD="$ADMIN_PASSWORD" \
  -e DIRECTUS_TOKEN= \
  -v /root/knpu-university-be/migration:/m -w /m python:3.12-slim python3 "$@"; }
DRUN fixes-2026-12-15-preparatory/push_assets.py --dry-run && DRUN fixes-2026-12-15-preparatory/push_assets.py
cd /root/knpu-university-fe && git pull
docker compose -f docker-compose.prod.yml up -d --build
docker ps --filter name=knpu-university-fe --format "{{.Status}}"   # Up N seconds
```

Перевірка після викатки:

```bash
for i in 1139651a-3a34-5268-bcd9-793f716ad99d 2b4cc938-75ae-57f2-8580-34c865a99244 d91be9d7-483b-5099-a754-6a87ba6fd039; do
  curl -sI https://admin.hnpu.edu.ua/assets/$i | head -3; done      # 200
curl -s -o /dev/null -w '%{http_code}\n' https://hnpu.edu.ua/university/structure/preparatory-foreign
```
