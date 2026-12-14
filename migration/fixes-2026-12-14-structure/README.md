# Правки 14.12 — структурні підрозділи

Пункт «Структурні підрозділи» в Google Doc клієнта (Правки 14.12.26) + лист «НОРМАТИВНА ДОКУМЕНТАЦІЯ» від 14.12
(відділ моніторингу), вкладення «Struktura 11.12.2026 .pdf» (1 309 634 байт). Підстава — протокол Вченої ради
від 10.12.2026 № 14, наказ ректора від 10.12.2026 № 231-од: Центр міжнародної освіти перейменовано на
«Центр по роботі з іноземними здобувачами освіти», у його підпорядкуванні новий підрозділ — «Підготовче відділення
для іноземних громадян та осіб без громадянства».

## Що зроблено

BE (цей бандл): у рядку `documents` `0d1c82cb-7456-4373-9b79-1d6b10d02a91` (розділ `university-structure`)
підмінено файл на новий PDF і назву → «Організаційно-структурна схема (станом на 11.12.2026 року)».

FE (`knpu-university-fe`): назва центру змінена скрізь (структура, меню «Наука», заголовок і текст сторінки
`/university/structure/international-education`, кнопка на `/admissions/foreign`, uk і en); у структурі під
центром — нове підготовче відділення; підпис під схемою — «станом на 11.12.2026». URL сторінки центру не змінився.

## Що куди

| Файл | Де | uuid |
|---|---|---|
| `files/struktura-2026-12-14.pdf` | документ схеми на `/university/structure` | `ad971c89-7546-5292-a4ef-601a27c0cf3b` |

uuid детерміновані (uuid5 від імені файла, namespace
`uuid5(NAMESPACE_URL, 'https://hnpu.edu.ua/migration/fixes-2026-12-14-structure')`).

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
DRUN fixes-2026-12-14-structure/push_assets.py --dry-run && DRUN fixes-2026-12-14-structure/push_assets.py
DRUN fixes-2026-12-14-structure/patch_chart.py --dry-run && DRUN fixes-2026-12-14-structure/patch_chart.py
```

Фронт треба перезібрати (змінені назви та підпис «станом на»). Схема БД не змінювалась. Скрипти ідемпотентні.

Перевірка після викатки:

```bash
curl -s -G 'https://admin.hnpu.edu.ua/items/documents' \
  --data-urlencode 'filter[section][_eq]=university-structure' --data-urlencode 'fields=title,file'
curl -sI https://admin.hnpu.edu.ua/assets/ad971c89-7546-5292-a4ef-601a27c0cf3b | head -3   # 200, application/pdf
```

## Що уточнити в клієнта

- Чи є на схемі «Відділ практик» (див. правки 11.11/27.11) — 1-шу сторінку нового PDF порівняти з текстовою структурою.
- Факультет дошкільної освіти: лист А. Ковтун 14.12 містить лише .docx без вказівок, що саме замінити
  (sitehnpu запитав о 11:56) — на сайті нічого не змінено.
