#!/usr/bin/env python3
"""
Залити два PDF положень і розклад (docx) Підготовчого відділення для іноземних громадян та осіб без
громадянства (Центр по роботі з іноземними здобувачами освіти, лист «положення, розклад» від 15.12.2026).

Файли лежать у `files/`; `files.map.json` — карта uuid → ім'я.

uuid файла детермінований (uuid5 від імені), тож `/assets/<uuid>` у тексті сторінки збігається
на локалі й на проді.

    export DIRECTUS_URL=http://localhost:8055
    export DIRECTUS_EMAIL=… DIRECTUS_PASSWORD=…   (або DIRECTUS_TOKEN)
    python3 push_assets.py --dry-run
    python3 push_assets.py

Ідемпотентний: те, що вже є на цілі, пропускається.
"""

from __future__ import annotations

import argparse
import json
import mimetypes
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'pass2'))

from common import Directus, login, present_file_ids  # noqa: E402
from mirror_page_files import DEFAULT_FOLDER, upload_with_retry  # noqa: E402

HERE = Path(__file__).parent
FILES = HERE / 'files'
FILES_MAP = HERE / 'files.map.json'
UA = 'Mozilla/5.0'

# У python:3.12-slim немає таблиці mime-типів, і `mimetypes` не знає .docx — загрузчик тоді підставляє
# application/pdf (так розклад на проді отримав тип PDF). Тому типи задані явно.
MIME = {
    '.pdf': 'application/pdf',
    '.docx': 'application/vnd.openxmlformats-officedocument.wordprocessingml.document',
}


def mime_for(name: str) -> str:
    return MIME.get(Path(name).suffix.lower()) or mimetypes.guess_type(name)[0] or 'application/octet-stream'


def fix_types(directus: Directus, mapping: dict, present: set[str], dry_run: bool) -> None:
    """Файли, що вже на цілі, але з хибним типом, — виправити (ідемпотентно)."""
    for file_id, meta in mapping.items():
        if file_id not in present:
            continue
        want = mime_for(meta['name'])
        have = (directus.get(f'/files/{file_id}?fields=type') or {}).get('type')
        if have == want:
            continue
        print(f'  ~ {meta["name"]}: тип {have} → {want}', file=sys.stderr)
        if not dry_run:
            directus.request('PATCH', f'/files/{file_id}', payload={'type': want})


def fetch_from_drive(drive_id: str) -> bytes:
    url = f'https://drive.usercontent.google.com/download?id={drive_id}&export=download'
    request = urllib.request.Request(url, headers={'User-Agent': UA})
    with urllib.request.urlopen(request, timeout=600) as response:
        body = response.read()
    if body[:15].lstrip().lower().startswith((b'<!doctype', b'<html')):
        raise OSError('Drive віддав HTML-сторінку замість файла — імовірно, доступ закрили')
    return body


def fetch_from_url(url: str) -> bytes:
    request = urllib.request.Request(url, headers={'User-Agent': UA})
    with urllib.request.urlopen(request, timeout=600) as response:
        body = response.read()
    if body[:15].lstrip().lower().startswith((b'<!doctype', b'<html')):
        raise OSError('старий сайт віддав HTML-сторінку замість файла')
    return body


def local_copy(name: str, drive_id: str | None, url: str | None = None) -> bytes:
    path = FILES / name
    if path.exists() and path.stat().st_size > 1024:
        return path.read_bytes()
    if drive_id:
        content = fetch_from_drive(drive_id)
    elif url:
        content = fetch_from_url(url)
    else:
        raise OSError(f'{name}: файл має лежати в files/, а його там немає')
    FILES.mkdir(exist_ok=True)
    path.write_bytes(content)
    return content


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--folder', default=DEFAULT_FOLDER)
    parser.add_argument('--directus-url',
                        default=os.environ.get('DIRECTUS_URL') or 'http://localhost:8055')
    parser.add_argument('--token', default=(os.environ.get('DIRECTUS_TOKEN') or '').strip() or None)
    parser.add_argument('--email', default=os.environ.get('DIRECTUS_EMAIL') or 'admin@example.com')
    parser.add_argument('--password', default=os.environ.get('DIRECTUS_PASSWORD') or 'admin')
    parser.add_argument('--dry-run', action='store_true')
    args = parser.parse_args()

    mapping: dict[str, dict] = json.loads(FILES_MAP.read_text(encoding='utf-8'))

    token = args.token or login(args.directus_url, args.email, args.password)
    directus = Directus(args.directus_url, token)

    present = present_file_ids(directus, mapping.keys())
    todo = [(file_id, meta) for file_id, meta in mapping.items() if file_id not in present]
    print(f'{len(mapping)} у карті · {len(present)} уже на цілі · {len(todo)} залити',
          file=sys.stderr)
    fix_types(directus, mapping, present, args.dry_run)
    if args.dry_run or not todo:
        for file_id, meta in todo:
            print(f'  {file_id}  {meta["name"]}')
        return 0

    uploaded = failed = 0
    for file_id, meta in todo:
        name = meta['name']
        try:
            content = local_copy(name, meta.get('drive_id'), meta.get('url'))
        except (urllib.error.HTTPError, OSError) as exc:
            print(f'  ! {name}: {exc}', file=sys.stderr)
            failed += 1
            continue
        content_type = mime_for(name)
        try:
            upload_with_retry(directus, content, name, content_type, args.folder, file_id=file_id)
        except (urllib.error.HTTPError, OSError) as exc:
            print(f'  ! {name}: {exc}', file=sys.stderr)
            failed += 1
            continue
        uploaded += 1
        print(f'  · {uploaded}/{len(todo)} {name}', file=sys.stderr)

    print(f'uploaded={uploaded} failed={failed}', file=sys.stderr)
    return 1 if failed else 0


if __name__ == '__main__':
    raise SystemExit(main())
