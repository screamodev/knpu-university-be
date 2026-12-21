# Правки 21.12.2026 — «Факультет історії і права»: Навчально-методичний центр

Документ «Правки 21-25.12.2026», вкладка «Правки 21.12.26», пункт «Факультет історії і права»
(`/university/structure/history-law/structure`): знайти на старому сайті центр факультету; якщо в нього
окремий сайт — дати посилання, інакше перенести інформацію. Окремого сайту в центру немає — це одна
сторінка старого сайту
(`old.hnpu.edu.ua/uk/division/navchalno-metodychnyy-centr-fakultetu-istoriyi-i-prava`), тож її
перенесено на новий як підрозділ `/university/structure/history-law-centre` з двома вкладками.

| Що | Куди |
| --- | --- |
| Текст «Про центр» (створення, мета, напрями, функції) | вкладка «Головна» — `app/content/structure/history-law-centre/home.uk.json` |
| Контакти (керівник Місостов Т.Ю., адреса, телефон, e-mail) | `manifest.json` → `history-law-centre.contacts` (з правої колонки старої сторінки) |
| 19 анонсів і звітів про вебінари й конференції 2023–2025 рр. із фото | вкладка «Оголошення» — `announcements.uk.json`, кожен анонс — окремий блок у порядку старої сторінки |
| 85 фото (`files/`, JPEG ≤1600 px) | `/assets/<uuid>`; uuid5 від імені файла |
| Посилання зі структури факультету, меню «Наука» | `app/utils/structure.ts`, `app/utils/scienceUnits.ts` (було — на стару сторінку) |

`build.py` відтворює все з `source/centre-wayback-20260815.html` (розбір тексту, завантаження й
стиснення фото через `sharp` у контейнері Directus, запис JSON у FE і `files.map.json`).

```bash
cd /root/knpu-university-be && git pull
cd migration
set -a; . /root/knpu-university-be/.env; set +a
DRUN() { docker run --rm --network webnet \
  -e DIRECTUS_URL=http://knpu-university-directus:8055 \
  -e DIRECTUS_EMAIL="$ADMIN_EMAIL" -e DIRECTUS_PASSWORD="$ADMIN_PASSWORD" \
  -e DIRECTUS_TOKEN= \
  -v /root/knpu-university-be/migration:/m -w /m python:3.12-slim python3 "$@"; }
DRUN fixes-2026-12-21-history-law-centre/push_assets.py --dry-run   # 85 файлів
DRUN fixes-2026-12-21-history-law-centre/push_assets.py
cd /root/knpu-university-fe && git pull
docker compose -f docker-compose.prod.yml up -d --build
docker ps --filter name=knpu-university-fe --format "{{.Status}}"   # Up N seconds
```

## Чого тут немає і чому

* **Текст взято з копії web.archive.org від 15.08.2026**, а не з живого сайту: `old.hnpu.edu.ua`
  сторінок зараз не віддає (таймаут). Фото старий сайт віддав (з простроченим сертифікатом), усі 85 знайшлися.
* **Банери й бічні модулі старої сторінки** («Extensions Menu», «Who's Online», банери міністерства
  тощо) не переносилися — це оформлення старого сайту, а не контент центру.
* **Технічні правки в посиланнях:** «//https://drive.google.com/…» у старому тексті мало зламаний
  протокол — виправлено на «https://…»; посилання на відеозустріч було обгорнуте Facebook-редиректом
  (`l.facebook.com/l.php?u=…`) — лишено кінцеву адресу `https://meet.google.com/cqi-gwme-mpj`.
  Посилання «https://meet.google.com/ivi-konb-arq?hs=224» у старому тексті було голим текстом, так і лишилось.
* **Фото:** у старому тексті їх було в рядках «мініатюра → повний розмір»; взято повні розміри, ряди
  фото одного анонса сайт показує каруселлю. Афіша «Нові кордони…» (Afisha.jpg), відділена від свого
  анонса лише `<hr>`, поставлена в кінці того ж блоку. Підписів до фото в старому тексті немає.
* **Англійська версія** (`*.en.json`) не створювалась — текст лише українською.
