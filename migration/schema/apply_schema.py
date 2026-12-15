#!/usr/bin/env python3
"""
Create the collections added by migration pass 2 (Education / Science / Divisions).

The committed schema lives in `snapshots/schema.yaml`, but hand-writing 8 collections in that
format is ~4 000 lines of YAML. This script builds them through the API instead; afterwards
regenerate the snapshot so the repo stays the source of truth:

    docker compose -f docker-compose.dev.yml exec directus \
      npx directus schema snapshot --yes /directus/snapshots/schema.yaml

Idempotent: existing collections and fields are left alone, missing ones are added.

    export DIRECTUS_URL=http://localhost:8055
    export DIRECTUS_EMAIL=admin@example.com DIRECTUS_PASSWORD=admin
    python3 apply_schema.py --dry-run
    python3 apply_schema.py
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import urllib.error
import urllib.request

STATUS_CHOICES = [
    {'text': '$t:published', 'value': 'published', 'color': '#2ECDA7'},
    {'text': '$t:draft', 'value': 'draft', 'color': '#D3DAE4'},
    {'text': '$t:archived', 'value': 'archived', 'color': '#A2B5CD'},
]

# Toolbar and link colours of the news WYSIWYG (`articles.content` in snapshots/schema.yaml),
# repeated here so a body field on another collection looks and behaves the same.
RICH_TEXT_TOOLBAR = [
    'undo', 'redo', 'bold', 'italic', 'underline', 'strikethrough', 'subscript', 'superscript',
    'h2', 'h3', 'h4', 'alignleft', 'aligncenter', 'alignright', 'alignjustify',
    'bullist', 'numlist', 'outdent', 'indent', 'blockquote', 'customPre', 'customInlineCode',
    'customLink', 'unlink', 'customImage', 'customMedia', 'table', 'hr', 'removeformat',
    'code', 'fullscreen',
]
RICH_TEXT_CONTENT_CSS = (
    'data:text/css;charset=utf-8,'
    'a%2Ca%3Alink%2Ca%3Avisited%7Bcolor%3A%231b2e4b%21important%3B'
    'text-decoration%3Aunderline%7Da%3Ahover%7Bcolor%3A%23c9a227%21important%7D'
)

# Тека «Медіа → Структура» з bootstrap-editor-experience.sh: світлини й файли, які редактор
# вантажить із тіла сторінки підрозділу, лягають туди, а не в корінь бібліотеки.
MEDIA_STRUCTURE_FOLDER = '03cbd78e-3aa5-4f2e-8273-f3fecc9a87df'


class Directus:
    def __init__(self, base: str, token: str):
        self.base = base.rstrip('/')
        self.token = token

    def request(self, method: str, path: str, payload=None):
        headers = {'Authorization': f'Bearer {self.token}'}
        data = None
        if payload is not None:
            data = json.dumps(payload).encode()
            headers['Content-Type'] = 'application/json'
        request = urllib.request.Request(f'{self.base}{path}', data=data, headers=headers, method=method)
        with urllib.request.urlopen(request, timeout=120) as response:
            body = response.read()
        return json.loads(body)['data'] if body else None

    def get(self, path: str):
        return self.request('GET', path)


def login(base: str, email: str, password: str) -> str:
    request = urllib.request.Request(
        f'{base.rstrip("/")}/auth/login',
        data=json.dumps({'email': email, 'password': password}).encode(),
        headers={'Content-Type': 'application/json'}, method='POST')
    with urllib.request.urlopen(request, timeout=60) as response:
        return json.loads(response.read())['data']['access_token']


# ── field builders ───────────────────────────────────────────────────────────

def field(name: str, data_type: str, *, interface: str, meta: dict | None = None,
          schema: dict | None = None, note: str | None = None, required: bool = False,
          width: str = 'full', options: dict | None = None, display: str | None = None,
          display_options: dict | None = None, special: list | None = None) -> dict:
    return {
        'field': name,
        'type': data_type,
        'meta': {
            'interface': interface,
            'options': options,
            'display': display,
            'display_options': display_options,
            'note': note,
            'required': required,
            'width': width,
            'special': special,
            **(meta or {}),
        },
        'schema': {
            'is_nullable': not required,
            **(schema or {}),
        },
    }


def id_field() -> dict:
    return {
        'field': 'id',
        'type': 'uuid',
        'meta': {'hidden': True, 'interface': 'input', 'readonly': True, 'special': ['uuid']},
        'schema': {'is_primary_key': True, 'has_auto_increment': False, 'is_nullable': False},
    }


def status_field() -> dict:
    return field('status', 'string', interface='select-dropdown', width='half',
                 options={'choices': STATUS_CHOICES}, display='labels',
                 display_options={'choices': STATUS_CHOICES, 'showAsDot': True},
                 schema={'default_value': 'draft', 'is_nullable': False, 'max_length': 255})


def order_field() -> dict:
    return field('order', 'integer', interface='input', width='half',
                 note='Порядок у списку на сайті.', schema={'default_value': 0})


def text_field(name: str, note: str | None = None, *, required: bool = False,
               width: str = 'full', length: int = 255) -> dict:
    return field(name, 'string', interface='input', note=note, required=required,
                 width=width, schema={'max_length': length})


def multiline(name: str, note: str | None = None, *, required: bool = False) -> dict:
    return field(name, 'text', interface='input-multiline', note=note, required=required)


def rich_text(name: str, note: str | None = None, *, folder: str | None = None) -> dict:
    """
    The same WYSIWYG the news editor uses, so an editor meets one toolbar on the whole site.

    `extended_valid_elements` is the one addition: TinyMCE strips `<details>` from what the
    «код» button pastes unless the element is declared, and drop-downs are how the migrated
    pages carry long lists.
    """
    return field(name, 'text', interface='input-rich-text-html', note=note, options={
        'folder': folder,
        'font': 'sans-serif',
        'toolbar': RICH_TEXT_TOOLBAR,
        'tinymceOverrides': {
            'content_css': RICH_TEXT_CONTENT_CSS,
            'extended_valid_elements': 'details[open],summary',
        },
    })


def select(name: str, choices: list[dict], note: str | None = None, *,
           required: bool = False, width: str = 'half') -> dict:
    return field(name, 'string', interface='select-dropdown', options={'choices': choices},
                 display='labels', display_options={'choices': choices}, note=note,
                 required=required, width=width, schema={'max_length': 64})


def file_field(name: str = 'file', note: str | None = None, *, width: str = 'half') -> dict:
    return field(name, 'uuid', interface='file', special=['file'], note=note, width=width)


def m2o(name: str, note: str | None = None, *, template: str = '{{title}}') -> dict:
    return field(name, 'uuid', interface='select-dropdown-m2o', special=['m2o'],
                 options={'template': template}, note=note, width='half')


def o2m(name: str, note: str | None = None) -> dict:
    return {
        'field': name,
        'type': 'alias',
        'meta': {'interface': 'list-o2m', 'special': ['o2m'], 'note': note,
                 'options': {'enableCreate': True, 'enableSelect': False}},
    }


def collection(name: str, *, icon: str, note: str, template: str, fields: list[dict],
               sort: int, singleton: bool = False, sort_field: str | None = 'order') -> dict:
    return {
        'collection': name,
        'meta': {
            'accountability': 'all',
            'archive_field': 'status',
            'archive_value': 'archived',
            'unarchive_value': 'draft',
            'archive_app_filter': True,
            'collapse': 'open',
            'display_template': template,
            'hidden': False,
            'icon': icon,
            'note': note,
            # A singleton is one editable record — Directus opens it directly, with no list and
            # therefore no manual ordering.
            'singleton': singleton,
            'sort': sort,
            # Manual ordering needs a column to write into; a collection whose rows are addressed
            # by a key rather than listed in order passes `sort_field=None` instead of carrying a
            # `order` field nothing reads.
            'sort_field': None if singleton else sort_field,
            'versioning': False,
        },
        'schema': {'name': name},
        'fields': fields,
    }


LEVEL_CHOICES = [
    {'text': 'Перший (бакалаврський)', 'value': 'bachelor'},
    {'text': 'Другий (магістерський)', 'value': 'master'},
    {'text': 'Третій (освітньо-науковий)', 'value': 'phd'},
]

# Напрями моніторингу — вісім із документа відділу «Напрями для сайта» (серпень 2026) плюс
# «Інші дослідження». Цей перелік замінив дванадцять успадкованих зі старого сайту; анкети
# перерозподілив `migration/monitoring-2026/resort-areas.sql`, і тут має стояти те саме, що
# в ньому. Інакше `ensure_monitoring_areas` допише на прод десяток мертвих варіантів поруч із
# чинними — редактор побачить у списку і старі, і нові.
MONITORING_AREAS = [
    {'text': 'Синергія університету з громадами та місцевою владою', 'value': 'community-synergy'},
    {'text': 'Освітня екосистема', 'value': 'educational-ecosystem'},
    {'text': 'Наука та інновації', 'value': 'research-innovation'},
    {'text': 'Міжнародне партнерство', 'value': 'international-partnership'},
    {'text': 'Молодіжна політика та студентські ініціативи', 'value': 'youth-policy'},
    {'text': 'Людський капітал і управлінська культура', 'value': 'human-capital'},
    {'text': 'Інфраструктура, ресурси і безпека', 'value': 'infrastructure-safety'},
    {'text': 'Цільові опитування', 'value': 'targeted-surveys'},
    {'text': 'Інші дослідження', 'value': 'other'},
]

DOSSIER_KINDS = [
    {'text': 'Відомості про самооцінювання', 'value': 'self-assessment'},
    {'text': 'Програма виїзду експертної групи', 'value': 'visit-program'},
    {'text': 'Звіт експертної групи', 'value': 'expert-report'},
    {'text': 'Експертний висновок галузевої експертної ради', 'value': 'ger-conclusion'},
    {'text': 'Рішення Національного агентства', 'value': 'naqa-decision'},
    {'text': 'Інший документ', 'value': 'other'},
]

FORM_OF_STUDY = [
    {'text': 'Денна форма', 'value': 'full-time'},
    {'text': 'Заочна форма', 'value': 'part-time'},
]

COUNCIL_FILE_KINDS = [
    {'text': 'Дисертація', 'value': 'dissertation'},
    {'text': 'Висновок про наукову новизну', 'value': 'conclusion'},
    {'text': 'Висновок наукового керівника', 'value': 'supervisor'},
    {'text': 'Відгук офіційного опонента', 'value': 'opponent'},
    {'text': 'Рецензія', 'value': 'review'},
    {'text': 'Рішення про присудження ступеня', 'value': 'decision'},
    {'text': 'Аудіо-/відеозапис захисту', 'value': 'video'},
    {'text': 'Інший документ', 'value': 'other'},
]

REDIRECT_KINDS = [
    {'text': 'Сторінка', 'value': 'page'},
    {'text': 'Файл', 'value': 'file'},
]

AGREEMENT_CATEGORIES = [
    {'text': 'З установами НАН, НАПН та НАМН України', 'value': 'napn'},
    {'text': 'Із закладами вищої освіти України', 'value': 'universities'},
    {'text': 'Із закладами середньої, дошкільної освіти та відділами освіти', 'value': 'schools'},
    {'text': 'З управліннями та відділами освіти України', 'value': 'education-departments'},
    {'text': 'З організаціями й установами України', 'value': 'organizations'},
    {'text': 'Міжнародні договори, угоди, меморандуми', 'value': 'international'},
]

# Підрозділи, що мають сторінку на сайті, — ключі `app/content/structure/manifest.json`,
# підписані так, як їх називає `app/utils/structure.ts`. Порядок: інститути, факультети,
# відділ, кафедри — щоб редактор шукав очима, а не гортав алфавіт.
STRUCTURE_UNITS = [
    {'text': 'Навчально-науковий інститут спеціальної освіти та інклюзії', 'value': 'special-education'},
    {'text': 'Навчально-науковий інститут української філології імені Г.Ф. Квітки-Основ’яненка', 'value': 'ukrainian-philology'},
    {'text': 'Факультет дошкільної освіти', 'value': 'preschool'},
    {'text': 'Факультет математики, інформатики і природничої освіти', 'value': 'mathematics-informatics'},
    {'text': 'Факультет мистецтв', 'value': 'arts'},
    {'text': 'Факультет соціально-гуманітарних наук і соціальних технологій', 'value': 'social-humanities'},
    {'text': 'Факультет фізичного виховання і спорту', 'value': 'physical-education'},
    {'text': 'Факультет іноземної філології', 'value': 'foreign-philology'},
    {'text': 'Факультет історії і права', 'value': 'history-law'},
    {'text': 'Відділ аспірантури і докторантури', 'value': 'postgraduate'},
    {'text': 'Кафедра анатомії і фізіології людини та медичної підготовки імені професора Я.Р. Синельникова', 'value': 'kafedra-anatomiyi-i-fiziologiyi-lyudyny'},
    {'text': 'Кафедра англійської філології', 'value': 'kafedra-angliyskoyi-filologiyi'},
    {'text': 'Кафедра біології', 'value': 'kafedra-biologiyi'},
    {'text': 'Кафедра всесвітньої історії', 'value': 'kafedra-vsesvitnoyi-istoriyi'},
    {'text': 'Кафедра дизайну і технологій', 'value': 'kafedra-dyzaynu-i-tehnologiy'},
    {'text': 'Кафедра загального мовознавства і романо-германської філології', 'value': 'kafedra-zagalnogo-movoznavstva'},
    {'text': 'Кафедра корекційної психопедагогіки та здоров’я людини', 'value': 'kafedra-korekciynoyi-psyhopedagogiky'},
    {'text': 'Кафедра менеджменту та економіки', 'value': 'kafedra-menedzhmentu-ta-ekonomiky'},
    {'text': 'Кафедра музичного мистецтва', 'value': 'kafedra-muzychnogo-mystectva'},
    {'text': 'Кафедра образотворчого мистецтва', 'value': 'kafedra-obrazotvorchogo-mystectva'},
    {'text': 'Кафедра олімпійського і професійного спорту, спортивних ігор та туризму', 'value': 'kafedra-olimpiyskogo-i-profesiynogo-sportu'},
    {'text': 'Кафедра політології, соціології і культурології', 'value': 'kafedra-politologiyi-sociologiyi-i-kulturologiyi'},
    {'text': 'Кафедра практики англійського усного і писемного мовлення', 'value': 'kafedra-praktyky-angliyskogo-movlennya'},
    {'text': 'Кафедра психологічної і педагогічної антропології', 'value': 'kafedra-psyhologichnoyi-i-pedagogichnoyi-antropologiyi'},
    {'text': 'Кафедра психології розвитку', 'value': 'kafedra-psyhologiyi-rozvytku'},
    {'text': 'Кафедра соціальної роботи і соціальної педагогіки', 'value': 'kafedra-socialnoyi-roboty'},
    {'text': 'Кафедра спеціальної педагогіки', 'value': 'kafedra-specialnoyi-pedagogiky'},
    {'text': 'Кафедра східних мов', 'value': 'kafedra-shidnyh-mov'},
    {'text': 'Кафедра теорії і методики викладання суспільно-правових дисциплін', 'value': 'kafedra-teoriyi-i-metodyky-vykladannya-suspilno-pravovyh-dyscyplin'},
    {'text': 'Кафедра теорії, методики і практики фізичного виховання', 'value': 'kafedra-teoriyi-metodyky-i-praktyky-fizychnogo-vyhovannya'},
    {'text': 'Кафедра українознавства і лінгводидактики імені професора О.Г. Муромцевої', 'value': 'kafedra-ukrayinoznavstva-i-lingvodydaktyky'},
    {'text': 'Кафедра української літератури та журналістики імені професора Леоніда Ушкалова', 'value': 'kafedra-ukrayinskoyi-literatury-ta-zhurnalistyky'},
    {'text': 'Кафедра української мови імені професора Л. А. Лисиченко', 'value': 'kafedra-ukrayinskoyi-movy'},
    {'text': 'Кафедра філософії імені професора М. Д. Култаєвої', 'value': 'kafedra-filosofiyi'},
    {'text': 'Кафедра хореографії', 'value': 'kafedra-horeografiyi'},
    {'text': 'Кафедра інформатики', 'value': 'kafedra-informatyky'},
    {'text': 'Кафедра історії України', 'value': 'kafedra-istoriyi-ukrayiny'},
    {'text': 'Центр розвитку компетентностей учителя', 'value': 'teacher-competence-centre'},
    {'text': 'Центр ментального здоров’я', 'value': 'mental-health-centre'},
]

# Вкладки, тіло яких — проза. Решта з `STRUCTURE_TAB_IDS` фронту сюди не потрапляє: «Структура»
# малюється з оргсхеми, «Новини» й «Оголошення» — це стрічка категорії, «Нормативні документи» —
# розділ колекції documents. Рядок для них ніде б не показався.
# Окремі сторінки, перенесені зі старого сайту, тексти яких клієнт просив редагувати в
# адмінці. Список поповнюється в міру потреби: поки slug немає тут, сайт показує мігрований
# файл з `app/content/pages/<slug>.uk.json`.
STATIC_PAGE_SLUGS = [
    {'text': 'Спеціалізована вчена рада Д 64.053.01', 'value': 'council-d-64-053-01'},
    {'text': 'Спеціалізована вчена рада К 64.053.05', 'value': 'council-k-64-053-05'},
    {'text': 'Спеціалізована вчена рада Д 64.053.08', 'value': 'council-d-64-053-08'},
    {'text': 'Аспіранти — іноземні громадяни', 'value': 'postgraduate-foreign-students'},
    {'text': 'Аспіранти — громадяни України', 'value': 'postgraduate-ukrainian-students'},
    {'text': 'Наука — Бібліографічні покажчики', 'value': 'science-bibliographic-indexes'},
    {'text': 'Наука — Видатні вчені ХНПУ імені Г. С. Сковороди', 'value': 'science-notable-scientists'},
    {'text': 'Наука — Невичерпний скарб', 'value': 'science-inexhaustible-treasure'},
    {'text': 'Наука — Проєкти наукової бібліотеки', 'value': 'science-library-projects'},
    {'text': 'Наука — Доступ до наукометричних баз', 'value': 'science-scientometric-databases'},
    {'text': 'Наука — Університет у рейтингах', 'value': 'science-rankings'},
    {'text': 'Наука — Грантова і проєктна діяльність', 'value': 'science-grants'},
    {'text': 'Наука — Публікаційна активність', 'value': 'science-publication-activity'},
    {'text': 'Наука — Нормативна документація редакційно-видавничого відділу', 'value': 'science-publishing-regulations'},
    {'text': 'Наука — Про редакційно-видавничий відділ', 'value': 'science-publishing-about'},
    {'text': 'Наука — Порядок рекомендації видань', 'value': 'science-publishing-recommendation'},
    {'text': 'Наука — Супровідна документація щодо затвердження до друку видань', 'value': 'science-publishing-accompanying'},
    {'text': 'Наука — Корисні посилання', 'value': 'science-publishing-useful-links'},
]


STRUCTURE_TABS = [
    {'text': 'Головна', 'value': 'home'},
    {'text': 'Вступнику', 'value': 'admission'},
    {'text': 'Історія', 'value': 'history'},
    {'text': 'Освіта', 'value': 'education'},
    {'text': 'Спортивні споруди', 'value': 'facilities'},
    {'text': 'Наука', 'value': 'science'},
    {'text': 'Студентський гурток', 'value': 'student-circle'},
    {'text': 'Університетські кафедри', 'value': 'university-departments'},
    {'text': 'Студентство', 'value': 'students'},
    {'text': 'Співпраця', 'value': 'cooperation'},
    {'text': 'Докторанту', 'value': 'doctoral'},
    {'text': 'Співробітники', 'value': 'staff'},
    {'text': 'Скринька довіри', 'value': 'trust'},
    {'text': 'Центр', 'value': 'centre'},
    {'text': 'Лабораторія', 'value': 'laboratory'},
]

STUDENT_COUNCIL_GROUPS = [
    {'text': 'Голова', 'value': 'chair'},
    {'text': 'Заступник голови', 'value': 'deputy'},
    {'text': 'Голова студради факультету', 'value': 'faculty-chair'},
    {'text': 'Контрольно-ревізійна комісія', 'value': 'audit'},
]

COLLECTIONS = [
    collection(
        'monitoring_surveys', icon='poll', sort=30, template='{{number}} · {{title}}',
        note='Анкети моніторингових досліджень для сторінки «Моніторинг». Результати за роками — у пов’язаній колекції.',
        fields=[
            id_field(), status_field(),
            text_field('number', 'Номер анкети на кшталт «2» або «11/1».', width='half', length=32),
            select('area', MONITORING_AREAS, 'Напрям діяльності — заголовок групи на сторінці.',
                   required=True),
            text_field('title', required=True),
            text_field('titleEn'),
            multiline('researchGroup', 'Дослідницька група.'),
            file_field('programmeFile', 'PDF програми дослідження.'),
            text_field('formUrl', 'Покликання на Google-форму анкети.', width='half', length=500),
            order_field(),
            o2m('results', 'Результати за роками.'),
        ],
    ),
    collection(
        'monitoring_survey_results', icon='insert_chart', sort=31, template='{{year}}',
        note='Результати анкети моніторингу за конкретний рік.',
        fields=[
            id_field(), status_field(),
            m2o('survey', 'Анкета, до якої належить результат.', template='{{number}} · {{title}}'),
            text_field('year', 'Рік або навчальний рік: «2024», «2026/2027».', width='half', length=32),
            file_field('file'),
            text_field('externalUrl', 'Якщо файл лежить у Google Drive.', width='half', length=500),
            order_field(),
        ],
    ),
    collection(
        'accreditation_certificates', icon='verified', sort=32, template='{{title}}',
        note='Сертифікати про акредитацію освітніх програм і спеціальностей.',
        fields=[
            id_field(), status_field(),
            select('level', LEVEL_CHOICES, 'Рівень вищої освіти.', required=True),
            text_field('branch', 'Галузь знань, напр. «01 Освіта/Педагогіка».', width='half'),
            text_field('specialtyCode', 'Код спеціальності, напр. «014».', width='half', length=32),
            text_field('title', required=True),
            text_field('titleEn'),
            file_field('file'),
            text_field('externalUrl', width='half', length=500),
            order_field(),
        ],
    ),
    collection(
        'accreditation_dossiers', icon='fact_check', sort=33, template='{{programmeTitle}}',
        note='Акредитаційні справи освітніх програм (матеріали НАЗЯВО) — сторінка «Центр забезпечення якості освіти».',
        fields=[
            id_field(), status_field(),
            text_field('academicYear', 'Навчальний рік, напр. «2019-2020».', width='half', length=32),
            select('level', LEVEL_CHOICES, required=False),
            text_field('programmeTitle', required=True),
            order_field(),
            o2m('files', 'Документи акредитаційної справи.'),
        ],
    ),
    collection(
        'accreditation_dossier_files', icon='description', sort=34, template='{{title}}',
        note='Окремий документ акредитаційної справи.',
        fields=[
            id_field(), status_field(),
            m2o('dossier', template='{{programmeTitle}}'),
            select('kind', DOSSIER_KINDS, required=True),
            text_field('title'),
            file_field('file'),
            text_field('externalUrl', width='half', length=500),
            order_field(),
        ],
    ),
    collection(
        'contingent_reports', icon='groups', sort=35, template='{{title}}',
        note='Контингент здобувачів освіти — щомісячні звіти для сторінки «Контингент студентів».',
        fields=[
            id_field(), status_field(),
            text_field('academicYear', 'Навчальний рік, напр. «2025-2026».', width='half', length=32),
            select('formOfStudy', FORM_OF_STUDY, required=True),
            field('reportDate', 'date', interface='datetime', display='datetime', width='half',
                  note='Станом на цю дату.'),
            text_field('title', required=True),
            file_field('file'),
            order_field(),
        ],
    ),
    collection(
        'science_schools', icon='school', sort=36, template='{{name}}',
        note='Наукові школи університету — сторінка «Напрями наукової та мистецької діяльності».',
        fields=[
            id_field(), status_field(),
            text_field('name', required=True),
            text_field('nameEn'),
            text_field('leader', 'Керівник школи.'),
            text_field('founder', 'Фундатор школи.'),
            file_field('file', 'Довідка або положення.'),
            text_field('externalUrl', 'Сайт школи або керівника.', width='half', length=500),
            order_field(),
        ],
    ),
    collection(
        'science_directions', icon='science', sort=37, template='{{department}} · {{topic}}',
        note='Основні напрями наукової і мистецької діяльності кафедр.',
        fields=[
            id_field(), status_field(),
            text_field('department', 'Кафедра.', required=True),
            text_field('departmentEn'),
            multiline('topic', 'Тема напряму.', required=True),
            text_field('supervisor', 'Науковий керівник напряму.'),
            order_field(),
        ],
    ),
    collection(
        'dissertation_councils', icon='workspace_premium', sort=38,
        template='{{councilCode}} · {{candidateName}}',
        note='Разові спеціалізовані вчені ради — захисти дисертацій доктора філософії. '
             'Перенесені зі сторінки /uk/razovi-specializovani-vcheni-rady старого сайту; '
             'посилання на них зареєстровані в державній базі, тому `legacySlug` міняти не можна.',
        fields=[
            id_field(), status_field(),
            text_field('legacySlug', 'Адреса сторінки на старому сайті без /uk/. '
                                     'Вона ж — адреса на новому сайті. Не змінювати.', required=True),
            text_field('councilCode', 'Шифр ради, напр. «ДФ 011.143.25».', width='half', length=64),
            text_field('candidateName', 'Здобувач.', required=True, width='half'),
            text_field('candidateNameEn', width='half'),
            multiline('dissertationTitle', 'Тема дисертації.'),
            multiline('dissertationTitleEn'),
            text_field('specialty', 'Спеціальність, напр. «011 Освітні, педагогічні науки».',
                       width='half'),
            text_field('branch', 'Галузь знань, напр. «01 Освіта/Педагогіка».', width='half'),
            field('defenseDate', 'date', interface='datetime', display='datetime', width='half',
                  note='Дата захисту.'),
            text_field('defenseTime', 'Час захисту, напр. «08:30».', width='half', length=16),
            field('year', 'integer', interface='input', width='half',
                  note='Рік, під яким рада стоїть у переліку на сайті.'),
            field('contentHtml', 'text', interface='input-rich-text-html',
                  note='Текст сторінки: склад ради, документи до захисту, контакти.'),
            text_field('streamUrl', 'Покликання на трансляцію захисту.', width='half', length=500),
            text_field('legacyUrl', 'Повна адреса сторінки на старому сайті (походження).',
                       width='half', length=500),
            order_field(),
            o2m('files', 'Документи до захисту.'),
        ],
    ),
    collection(
        'dissertation_council_files', icon='description', sort=39, template='{{title}}',
        note='Документ до захисту разової спеціалізованої вченої ради.',
        fields=[
            id_field(), status_field(),
            m2o('council', template='{{councilCode}} · {{candidateName}}'),
            select('kind', COUNCIL_FILE_KINDS, required=False),
            multiline('title', 'Підпис посилання на старому сайті.'),
            file_field('file'),
            text_field('externalUrl', 'Якщо документ лежить у Google Drive (КЕП).',
                       width='half', length=500),
            text_field('legacyPath', 'Шлях файлу на старому сайті, напр. '
                                     '«/sites/default/files/files/Rada/Razova_rada/11_25/Dyser.pdf».',
                       length=500),
            order_field(),
        ],
    ),
    collection(
        'legacy_redirects', icon='alt_route', sort=40, template='{{legacyPath}}',
        note='Адреси старого сайту hnpu.edu.ua, які мають далі працювати після переїзду домену. '
             'Nuxt віддає на них 301 — або на `targetPath`, або на /assets/<файл>.',
        fields=[
            id_field(), status_field(),
            text_field('legacyPath', 'Шлях на старому сайті, напр. «/uk/…» або '
                                     '«/sites/default/files/…». Без домену й без параметрів.',
                       required=True, length=500),
            select('kind', REDIRECT_KINDS, required=False),
            text_field('targetPath', 'Куди вести — шлях на новому сайті. Для файлів лишити порожнім.',
                       length=500),
            file_field('file', 'Перенесений файл — 301 веде на /assets/<id>.'),
            text_field('note', 'Звідки взявся запис.'),
            order_field(),
        ],
    ),
    collection(
        'student_council_info', icon='groups_2', sort=41, singleton=True,
        template='Студентське самоврядування',
        note='Тексти й контакти сторінки «Студентське самоврядування». Один запис — редагують '
             'самі студенти; порожні поля сторінка показує як «розділ наповнюється».',
        fields=[
            id_field(), status_field(),
            field('about', 'text', interface='input-rich-text-html',
                  note='Про студентське самоврядування — вступний текст сторінки.'),
            field('mission', 'text', interface='input-rich-text-html', note='Місія.'),
            field('objectives', 'text', interface='input-rich-text-html', note='Завдання.'),
            text_field('address', 'Адреса: корпус, поверх, кімната.'),
            text_field('email', 'Загальна пошта самоврядування.', width='half'),
            text_field('trustBoxUrl', 'Скринька довіри — форма або пошта.', width='half', length=500),
            text_field('facebook', width='half', length=500),
            text_field('instagram', width='half', length=500),
            text_field('telegram', width='half', length=500),
        ],
    ),
    collection(
        'student_council_members', icon='badge', sort=42, template='{{name}}',
        note='Люди студентського самоврядування: голова, заступники, голови студрад факультетів '
             'і контрольно-ревізійна комісія. Блок на сторінці обирається полем «група».',
        fields=[
            id_field(), status_field(),
            select('group', STUDENT_COUNCIL_GROUPS, 'Блок сторінки, у якому з’явиться людина.',
                   required=True),
            text_field('name', 'Прізвище, ім’я та по батькові.', required=True),
            text_field('position', 'Посада, якщо відрізняється від назви блоку.'),
            text_field('faculty', 'Факультет — для голів студрад факультетів.', width='half'),
            text_field('email', width='half'),
            text_field('phone', 'Телефон, як його треба показати на сторінці.', width='half'),
            text_field('instagram', 'Нікнейм з @ або посилання.', width='half'),
            text_field('telegram', 'Нікнейм з @ або посилання.', width='half'),
            file_field('photo'),
            text_field('profileUrl', 'Сторінка або соцмережа людини.', width='half', length=500),
            order_field(),
        ],
    ),
    collection(
        'student_council_sectors', icon='hub', sort=43, template='{{name}}',
        note='Сектори студентського самоврядування: чим займаються і хто очолює.',
        fields=[
            id_field(), status_field(),
            text_field('name', required=True),
            multiline('description', 'Кілька речень про роботу сектору.'),
            text_field('leadName', 'Голова сектору.', width='half'),
            text_field('leadEmail', width='half'),
            text_field('externalUrl', 'Сторінка або спільнота сектору.', width='half', length=500),
            order_field(),
        ],
    ),
    collection(
        'cooperation_agreements', icon='handshake', sort=44, template='{{number}} · {{partner}}',
        note='Договори, угоди та меморандуми про співпрацю. Шість розділів — по одній сторінці на '
             'кожен, як накази з основної діяльності.',
        fields=[
            id_field(), status_field(),
            select('category', AGREEMENT_CATEGORIES, 'Розділ — визначає, на якій сторінці рядок '
                                                    'з’явиться.', required=True),
            text_field('number', 'Номер у переліку розділу.', width='half', length=16),
            # Дати в реєстрі нерегулярні — «2017 р.», «25.12.2012 р.», тож рядок; рік окремим
            # полем, бо саме за ним фільтрує сторінка.
            text_field('agreementDate', 'Дата укладання так, як у реєстрі.', width='half', length=64),
            field('year', 'integer', interface='input', width='half',
                  note='Рік укладання — за ним працює фільтр на сторінці.'),
            text_field('partner', 'Друга сторона договору.', required=True, length=500),
            text_field('partnerEn', length=500),
            multiline('subject', 'Вид документа й предмет співпраці.'),
            multiline('subjectEn'),
            text_field('country', 'Країна — для міжнародних угод.', width='half'),
            text_field('countryEn', width='half'),
            text_field('term', 'Термін дії.', width='half'),
            text_field('termEn', width='half'),
            # У реєстрі назва договору була покликанням на його файл. Свої копії лежать під
            # /assets/<uuid>, решта — на Google Drive підрозділів, тому це рядок, а не файл.
            text_field('url', 'Покликання на файл договору: /assets/<id> або зовнішня адреса.',
                       length=500),
            order_field(),
        ],
    ),
    collection(
        'structure_pages', icon='menu_book', sort=45, template='{{unit_slug}} · {{tab}}',
        sort_field=None,
        note='Тексти вкладок на сторінках підрозділів. Один рядок — одна вкладка одного '
             'підрозділу; поки рядка немає, сайт показує текст, мігрований зі старого сайту.',
        fields=[
            id_field(), status_field(),
            select('unit_slug', STRUCTURE_UNITS, 'Підрозділ, чию сторінку правимо.',
                   required=True, width='full'),
            select('tab', STRUCTURE_TABS, 'Вкладка на сторінці підрозділу.', required=True),
            rich_text('body', 'Текст вкладки українською.', folder=MEDIA_STRUCTURE_FOLDER),
            rich_text('bodyEn', 'Текст англійською. Порожньо — сайт покаже українську версію '
                                'із приміткою про переклад.', folder=MEDIA_STRUCTURE_FOLDER),
            field('date_updated', 'timestamp', interface='datetime', width='half',
                  special=['date-updated'], meta={'readonly': True, 'hidden': True},
                  display='datetime', display_options={'relative': True}),
        ],
    ),
    collection(
        'static_pages', icon='description', sort=46, template='{{slug}}',
        sort_field=None,
        note='Тексти окремих сторінок, перенесених зі старого сайту (спеціалізовані вчені ради '
             'тощо). Один рядок — одна сторінка; поки рядка немає, сайт показує мігрований '
             'текст. Таблиці й гіперпосилання редагуються просто в полі «body».',
        fields=[
            id_field(), status_field(),
            select('slug', STATIC_PAGE_SLUGS, 'Сторінка, яку правимо.',
                   required=True, width='full'),
            rich_text('body', 'Текст сторінки українською.', folder=MEDIA_STRUCTURE_FOLDER),
            rich_text('bodyEn', 'Текст англійською. Порожньо — сайт покаже українську версію '
                                'із приміткою про переклад.', folder=MEDIA_STRUCTURE_FOLDER),
            field('date_updated', 'timestamp', interface='datetime', width='half',
                  special=['date-updated'], meta={'readonly': True, 'hidden': True},
                  display='datetime', display_options={'relative': True}),
        ],
    ),
]

# field → collection it points at; used to create the relations Directus needs.
RELATIONS = [
    ('student_council_info', 'emblem', 'directus_files', None),
    ('student_council_info', 'photo', 'directus_files', None),
    # (collection, field, related_collection, one_field)
    ('monitoring_surveys', 'programmeFile', 'directus_files', None),
    ('monitoring_survey_results', 'survey', 'monitoring_surveys', 'results'),
    ('monitoring_survey_results', 'file', 'directus_files', None),
    ('accreditation_certificates', 'file', 'directus_files', None),
    ('accreditation_dossier_files', 'dossier', 'accreditation_dossiers', 'files'),
    ('accreditation_dossier_files', 'file', 'directus_files', None),
    ('contingent_reports', 'file', 'directus_files', None),
    ('science_schools', 'file', 'directus_files', None),
    ('dissertation_council_files', 'council', 'dissertation_councils', 'files'),
    ('dissertation_council_files', 'file', 'directus_files', None),
    ('legacy_redirects', 'file', 'directus_files', None),
    ('student_council_members', 'photo', 'directus_files', None),
]

# Extra `documents.section` options this pass introduces.
# Підзаголовок групи був 120 знаків; кафедри в альтернативних дисциплінах (правка 15.12) довші:
# дисципліну «Основи здоров’язбереження та домедична допомога» ведуть дві кафедри, обидві назви
# стоять над нею в одному підзаголовку.
GROUP_LENGTH = 255

NEW_DOCUMENT_SECTIONS = [
    {'text': 'Ліцензія університету', 'value': 'licenses'},
    {'text': 'Нагороди та відзнаки', 'value': 'awards'},
    {'text': 'Навчальний відділ', 'value': 'academic-office'},
    {'text': 'Графік освітнього процесу', 'value': 'education-schedule'},
    {'text': 'Служба вченого секретаря', 'value': 'scientific-secretary'},
    {'text': 'Спеціалізовані вчені ради', 'value': 'specialized-councils'},
    {'text': 'Центр забезпечення якості освіти', 'value': 'quality-centre'},
    {'text': 'Центр якості освіти — освітні програми', 'value': 'quality-centre-programmes'},
    {'text': 'Центр цифровізації освіти', 'value': 'digital-center'},
    {'text': 'Приймальна комісія', 'value': 'admissions-committee'},
    {'text': 'Моніторинг — нормативні документи', 'value': 'monitoring'},
    {'text': 'Наукові школи — нормативні документи', 'value': 'science-schools'},
    {'text': 'Контакти — довідники', 'value': 'contacts'},
    {'text': 'Наукова рада', 'value': 'science-council'},
    {'text': 'Наукові заходи', 'value': 'science-events'},
    {'text': 'Вчена рада — ухвали', 'value': 'academic-council-decisions'},
    {'text': 'На допомогу здобувачу', 'value': 'candidate-support'},
    {'text': 'На допомогу здобувачу наукового ступеня доктора наук', 'value': 'doctor-of-science-support'},
    {'text': 'На допомогу здобувачу вченого звання', 'value': 'academic-title-support'},
    {'text': 'Вартість навчання', 'value': 'tuition'},
    {'text': 'Вступ — перелік освітніх програм і ліцензовані обсяги',
     'value': 'admissions-programmes'},
    {'text': 'Вступ — рейтингові списки вступників', 'value': 'admissions-rating-lists'},
    {'text': 'Вступ — рекомендації до зарахування', 'value': 'admissions-recommendations'},
    {'text': 'Вступ — накази про зарахування', 'value': 'admissions-enrolment-orders'},
    {'text': 'Вільний вибір — силабуси (бакалавр)', 'value': 'free-choice-bachelor-syllabi'},
    {'text': 'Вільний вибір — розклад занять (бакалавр)', 'value': 'free-choice-bachelor-schedule'},
    {'text': 'Вільний вибір — силабуси (магістр)', 'value': 'free-choice-master-syllabi'},
    {'text': 'Вільний вибір — розклад занять (магістр)', 'value': 'free-choice-master-schedule'},
    {'text': 'Альтернативні навчальні дисципліни — заочна форма',
     'value': 'alternative-disciplines-part-time'},
    {'text': 'Рейтингове оцінювання науково-педагогічних працівників', 'value': 'staff-rating'},
    {'text': 'Спортивний клуб', 'value': 'sports-club'},
    {'text': 'Звіти Студентського Парламенту', 'value': 'student-council-reports'},
    {'text': 'Центр кар’єрного зростання — одноразова допомога випускникам',
     'value': 'career-graduate-payments'},
    {'text': 'Структура університету — організаційно-структурна схема', 'value': 'university-structure'},
]

# Поля, які треба дописати до колекцій, створених раніше за цей скрипт (у COLLECTIONS їх
# немає, тож `ensure_fields` до них не дійде).
EXTRA_FIELDS = [
    # Підзаголовок усередині списку документів. Графік освітнього процесу клієнт попросив
    # розділити на «Денна форма», «Заочна форма», «Вечірня форма»; порожнє поле = документ
    # іде без підзаголовка, як і раніше.
    ('documents', text_field('group', 'Підзаголовок у списку на сайті — напр. «Денна форма». '
                                      'Порожнє поле: документ показується без підзаголовка.',
                             width='half', length=GROUP_LENGTH)),
    ('documents', text_field('groupEn', 'Той самий підзаголовок англійською.',
                             width='half', length=GROUP_LENGTH)),
    # Студентський парламент попросив емблему й загальне фото на сторінку та абзац про
    # нормативну базу з посиланнями над списком документів (правка 13.09).
    # Посилання на інформаційний лист конференції: відділ просив, щоб картка вела на нього
    # (правка 11.09).
    ('science_conferences', text_field('url', 'Посилання на інформаційний лист — Google Drive '
                                              'або сторінка кафедри.', length=500)),
    ('student_council_info', file_field('emblem', 'Емблема Студентського Парламенту.')),
    ('student_council_info', file_field('photo', 'Загальне фото на початку сторінки.')),
    ('student_council_info', field('legalBasis', 'text', interface='input-rich-text-html',
                                   note='Нормативна база — абзац над списком документів, '
                                        'з посиланнями на закони й положення.')),
]


def ensure_collections(directus: Directus, dry_run: bool) -> None:
    existing = {row['collection'] for row in (directus.get('/collections?limit=-1') or [])}

    for spec in COLLECTIONS:
        name = spec['collection']
        if name in existing:
            ensure_fields(directus, spec, dry_run)
            continue
        print(f'+ collection {name}')
        if not dry_run:
            directus.request('POST', '/collections', payload=spec)


def ensure_fields(directus: Directus, spec: dict, dry_run: bool) -> None:
    name = spec['collection']
    have = {row['field'] for row in (directus.get(f'/fields/{name}') or [])}
    for item in spec['fields']:
        if item['field'] in have:
            continue
        print(f'+ field {name}.{item["field"]}')
        if not dry_run:
            directus.request('POST', f'/fields/{name}', payload=item)


def ensure_extra_fields(directus: Directus, dry_run: bool) -> None:
    """Add single fields to collections that this script does not own."""
    cache: dict[str, set[str]] = {}
    for name, spec in EXTRA_FIELDS:
        if name not in cache:
            cache[name] = {row['field'] for row in (directus.get(f'/fields/{name}') or [])}
        if spec['field'] in cache[name]:
            continue
        print(f'+ field {name}.{spec["field"]}')
        if not dry_run:
            directus.request('POST', f'/fields/{name}', payload=spec)
        cache[name].add(spec['field'])


def ensure_group_length(directus: Directus, dry_run: bool) -> None:
    """Розширити `documents.group`/`groupEn` до GROUP_LENGTH у БД, створених із коротким полем."""
    for name in ('group', 'groupEn'):
        current = directus.get(f'/fields/documents/{name}') or {}
        length = (current.get('schema') or {}).get('max_length')
        if not length or length >= GROUP_LENGTH:
            continue
        print(f'~ field documents.{name}: max_length {length} -> {GROUP_LENGTH}')
        if not dry_run:
            directus.request('PATCH', f'/fields/documents/{name}',
                             payload={'type': 'string', 'schema': {'max_length': GROUP_LENGTH}})


def ensure_relations(directus: Directus, dry_run: bool) -> None:
    existing = {(row['collection'], row['field'])
                for row in (directus.get('/relations') or [])}
    for coll, fld, related, one_field in RELATIONS:
        if (coll, fld) in existing:
            continue
        print(f'+ relation {coll}.{fld} -> {related}')
        if dry_run:
            continue
        payload = {
            'collection': coll,
            'field': fld,
            'related_collection': related,
            'meta': {'sort_field': None, 'one_deselect_action': 'nullify'},
            'schema': {'on_delete': 'SET NULL'},
        }
        if one_field:
            payload['meta']['one_field'] = one_field
        directus.request('POST', '/relations', payload=payload)


def ensure_select_choices(directus: Directus, collection: str, field_name: str,
                          wanted: list[dict], dry_run: bool) -> None:
    """
    Дописати до вже створеного select-поля варіанти, яких там ще немає. `ensure_fields` поле,
    що існує, не чіпає, тож без цього нова сторінка чи вкладка не з'являлася б у випадайці
    адмінки. Наявні варіанти й порядок лишаються.
    """
    current = directus.get(f'/fields/{collection}/{field_name}')
    if not current:
        return
    choices = list(((current.get('meta') or {}).get('options') or {}).get('choices') or [])
    known = {choice['value'] for choice in choices}
    added = [choice for choice in wanted if choice['value'] not in known]
    if not added:
        return
    choices.extend(added)
    print(f'+ {collection}.{field_name}: ' + ', '.join(choice['value'] for choice in added))
    if dry_run:
        return
    meta = {
        'options': {**(current['meta'].get('options') or {}), 'choices': choices},
        'display_options': {**(current['meta'].get('display_options') or {}), 'choices': choices},
    }
    directus.request('PATCH', f'/fields/{collection}/{field_name}', payload={'meta': meta})


def sync_select_choices(directus: Directus, collection: str, field_name: str,
                        wanted: list[dict], dry_run: bool) -> None:
    """
    Як `ensure_select_choices`, але ще оновлює підписи й порядок наявних варіантів за `wanted`.
    Варіанти, яких немає в `wanted`, лишаються в кінці списку.
    """
    current = directus.get(f'/fields/{collection}/{field_name}')
    if not current:
        return
    meta = current.get('meta') or {}
    options = meta.get('options') or {}
    display_options = meta.get('display_options') or {}
    old = list(options.get('choices') or [])
    wanted_values = {choice['value'] for choice in wanted}
    choices = wanted + [choice for choice in old if choice['value'] not in wanted_values]
    if choices == old and display_options.get('choices') == choices:
        return
    print(f'~ {collection}.{field_name}: ' + ', '.join(choice['value'] for choice in choices))
    if dry_run:
        return
    directus.request('PATCH', f'/fields/{collection}/{field_name}', payload={'meta': {
        'options': {**options, 'choices': choices},
        'display_options': {**display_options, 'choices': choices},
    }})


def ensure_document_sections(directus: Directus, dry_run: bool) -> None:
    current = directus.get('/fields/documents/section')
    choices = list(current['meta']['options']['choices'])
    known = {choice['value'] for choice in choices}
    added = [choice for choice in NEW_DOCUMENT_SECTIONS if choice['value'] not in known]
    if not added:
        return
    choices.extend(added)
    print('+ documents.section: ' + ', '.join(choice['value'] for choice in added))
    if dry_run:
        return
    meta = {
        'options': {**(current['meta'].get('options') or {}), 'choices': choices},
        'display_options': {**(current['meta'].get('display_options') or {}), 'choices': choices},
    }
    directus.request('PATCH', '/fields/documents/section', payload={'meta': meta})


def ensure_monitoring_areas(directus: Directus, dry_run: bool) -> None:
    """
    Add напрями that appeared after the collection was created.

    `MONITORING_AREAS` only takes effect when `monitoring_surveys` is created; on an environment
    where it already exists the new напрями have to be appended to the field's choices, the same
    way `ensure_document_sections` does it for documents.
    """
    current = directus.get('/fields/monitoring_surveys/area')
    if not current:
        return
    choices = list((current['meta'].get('options') or {}).get('choices') or [])
    known = {choice['value'] for choice in choices}
    added = [choice for choice in MONITORING_AREAS if choice['value'] not in known]
    if not added:
        return
    choices.extend(added)
    print('+ monitoring_surveys.area: ' + ', '.join(choice['value'] for choice in added))
    if dry_run:
        return
    meta = {
        'options': {**(current['meta'].get('options') or {}), 'choices': choices},
        'display_options': {**(current['meta'].get('display_options') or {}), 'choices': choices},
    }
    directus.request('PATCH', '/fields/monitoring_surveys/area', payload={'meta': meta})


def ensure_category_parent(directus: Directus, dry_run: bool) -> None:
    """
    Give `categories` a parent, so a кафедра's category can sit under its faculty's.

    The site rolls the tree up: a кафедра page shows its own news and, while it has none, the
    faculty's; a faculty page shows its own plus everything its кафедри publish.
    """
    have = {row['field'] for row in (directus.get('/fields/categories') or [])}

    if 'parent' not in have:
        print('+ field categories.parent')
        if not dry_run:
            directus.request('POST', '/fields/categories', payload=m2o(
                'parent', 'Категорія вищого рівня — напр. факультет для кафедри.',
                template='{{name}}'))

    if 'children' not in have:
        print('+ field categories.children')
        if not dry_run:
            directus.request('POST', '/fields/categories', payload=o2m(
                'children', 'Категорії підрозділів, що входять до цієї.'))

    existing = {(row['collection'], row['field']) for row in (directus.get('/relations') or [])}
    if ('categories', 'parent') not in existing:
        print('+ relation categories.parent -> categories')
        if not dry_run:
            directus.request('POST', '/relations', payload={
                'collection': 'categories',
                'field': 'parent',
                'related_collection': 'categories',
                'meta': {'one_field': 'children', 'sort_field': None, 'one_deselect_action': 'nullify'},
                'schema': {'on_delete': 'SET NULL'},
            })


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--directus-url', default=os.environ.get('DIRECTUS_URL') or 'http://localhost:8055')
    parser.add_argument('--token', default=(os.environ.get('DIRECTUS_TOKEN') or '').strip() or None)
    parser.add_argument('--email', default=os.environ.get('DIRECTUS_EMAIL') or 'admin@example.com')
    parser.add_argument('--password', default=os.environ.get('DIRECTUS_PASSWORD') or 'admin')
    parser.add_argument('--dry-run', action='store_true')
    args = parser.parse_args()

    token = args.token or login(args.directus_url, args.email, args.password)
    directus = Directus(args.directus_url, token)

    try:
        ensure_collections(directus, args.dry_run)
        ensure_extra_fields(directus, args.dry_run)
        ensure_relations(directus, args.dry_run)
        ensure_group_length(directus, args.dry_run)
        ensure_document_sections(directus, args.dry_run)
        ensure_select_choices(directus, 'static_pages', 'slug', STATIC_PAGE_SLUGS, args.dry_run)
        ensure_select_choices(directus, 'structure_pages', 'unit_slug', STRUCTURE_UNITS, args.dry_run)
        ensure_select_choices(directus, 'structure_pages', 'tab', STRUCTURE_TABS, args.dry_run)
        sync_select_choices(directus, 'cooperation_agreements', 'category', AGREEMENT_CATEGORIES,
                            args.dry_run)
        ensure_monitoring_areas(directus, args.dry_run)
        ensure_category_parent(directus, args.dry_run)
    except urllib.error.HTTPError as exc:
        print(f'! {exc.code}: {exc.read().decode("utf-8", "replace")[:800]}', file=sys.stderr)
        return 1

    print('done.' if not args.dry_run else 'dry run — nothing written.')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
