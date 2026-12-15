# Правки 15.12 — «Якість освіти» → «Здобувачу»: альтернативні навчальні дисципліни

Документ «Правки 14-18.12.2026», вкладка «Правки 15.12.26», пункт «Навчально-методичний відділ забезпечення
якості освіти» (`/education/quality?tab=students`): «Внести зміни на вкладку Здобувачу згідно з описом у файлі на
пошті». Лист «Прохання додати матеріали на сайт відділу» (Центр забезпечення якості освіти, 15.12.2026 12:02):
`Альтернативні навчальні дисципліни.docx` (опис) і три PDF — програми дисциплін. Файли були посиланнями на
закритий Drive (доступ лише для пошти sitehnpu), тому лежать у `files/` і в git.

## Що зроблено

Опис із docx: перед «Дисципліни вільного вибору» додати розділ «Альтернативні навчальні дисципліни», у ньому
вкладку «Для здобувачів заочної форми навчання закладу вищої освіти» з дисциплінами та PDF.

FE: на вкладці «Здобувачу» — заголовок і плитка перед «Дисципліни вільного вибору»; плитка веде на нову
сторінку `/education/alternative-disciplines/part-time` зі списком документів розділу
`alternative-disciplines-part-time`. Кафедри — підзаголовки групи (`documents.group`), назви дослівно з docx.

BE (цей бандл): три рядки `documents`, розділ `alternative-disciplines-part-time`:

| order | Дисципліна (title) | Кафедра(и) (group) | Файл |
|---|---|---|---|
| 1 | Основи здоров’язбереження та домедична допомога | Кафедра анатомії і фізіології людини імені професора Я.Р. Синельникова ⏎ Кафедра корекційної психопедагогіки та здоров’я людини | `osnovy-zdoroviazberezhennia-ta-domedychna-dopomoha.pdf` (5 МБ) |
| 2 | Філософія свободи, гідності та громадянської мужності | Кафедра філософії імені професора М.Д.Култаєвої | `filosofiia-svobody-hidnosti-ta-hromadianskoi-muzhnosti-2026.pdf` (67 МБ) |
| 3 | Правові основи національної безпеки України | Кафедра державно-правових дисциплін, кримінального права і кримінального процесу | `pravovi-osnovy-natsionalnoi-bezpeky-ukrainy.pdf` (1,4 МБ) |

Схема: `apply_schema.py` додає розділ `alternative-disciplines-part-time` і **розширює `documents.group` та
`groupEn` зі 120 до 255 знаків** — дві кафедри разом не вміщались у 120. Розширення ідемпотентне і нічого не
ламає (VARCHAR лише довшає).

uuid файлів детерміновані (uuid5 від імені, namespace
`uuid5(NAMESPACE_URL, 'https://hnpu.edu.ua/migration/fixes-2026-12-15-quality')`).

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
DRUN schema/apply_schema.py
DRUN fixes-2026-12-15-quality/push_assets.py --dry-run && DRUN fixes-2026-12-15-quality/push_assets.py
DRUN pass2/load.py fixes-2026-12-15-quality/data/alternative-disciplines.json
cd /root/knpu-university-fe && git pull
docker compose -f docker-compose.prod.yml up -d --build
docker ps --filter name=knpu-university-fe --format "{{.Status}}"   # Up N seconds
```

Перевірка після викатки:

```bash
curl -s -G 'https://admin.hnpu.edu.ua/items/documents' \
  --data-urlencode 'filter[section][_eq]=alternative-disciplines-part-time' --data-urlencode 'fields=title,group,file'
curl -sI https://admin.hnpu.edu.ua/assets/d42b3bcf-e247-50bf-8da3-79627dd403b6 | head -3   # 200, application/pdf
curl -s -o /dev/null -w '%{http_code}\n' https://hnpu.edu.ua/education/alternative-disciplines/part-time
```

## Про що варто пам'ятати

* PDF «Філософія свободи…» важить 67 МБ — найбільший файл у git бекенду (GitHub попереджає від 50 МБ, ліміт
  100 МБ). Якщо клієнт погодиться, його варто перетиснути. Заливка на прод із файлу в `files/`.
* PDF «Основи здоров’язбереження…» — два модулі, тому над ним дві кафедри в одному підзаголовку (як у docx).

## Чого тут немає і чому

Нічого з опису не пропущено. Кнопок для інших форм навчання (очної тощо) клієнт не просив — тільки заочну.
