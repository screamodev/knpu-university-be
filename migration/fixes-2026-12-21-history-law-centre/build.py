#!/usr/bin/env python3
"""
Правки 21.12 — «Факультет історії і права»: перенести «Навчально-методичний центр факультету історії
і права» зі старого сайту на новий (підрозділ `/university/structure/history-law-centre`).

Живий old.hnpu.edu.ua сторінку не віддає (таймаут), тож текст береться зі збереженої копії
web.archive.org від 15.08.2026 (`source/centre-wayback-20260815.html`). Фото старий сайт віддає
(із простроченим сертифікатом), якщо ні — з архіву.

Що робить:
  1. розрізає тіло сторінки: блок «Оголошення» (анонси й звіти, розділені `<hr>`) і текст «Про центр»;
  2. чистить розмітку (без span/style/class), фото → стиснуті JPEG ≤1600 px у `files/` з
     детермінованим uuid5, у тексті `/assets/<uuid>`;
  3. пише в FE `app/content/structure/history-law-centre/{home,announcements}.uk.json`.

    python3 build.py [--cache DIR] [--fe PATH]
"""

from __future__ import annotations

import argparse
import html
import json
import re
import ssl
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request
import uuid
from html.parser import HTMLParser
from pathlib import Path

HERE = Path(__file__).parent
FILES = HERE / 'files'
FILES_MAP = HERE / 'files.map.json'
SOURCE = HERE / 'source' / 'centre-wayback-20260815.html'
NAMESPACE = uuid.uuid5(uuid.NAMESPACE_URL, 'https://hnpu.edu.ua/migration/fixes-2026-12-21-history-law-centre')
MAX_SIDE = 1600
OLD = 'https://old.hnpu.edu.ua/sites/default/files/'
WAYBACK = 'http://web.archive.org/web/2id_/https://hnpu.edu.ua/sites/default/files/'
UA = {'User-Agent': 'Mozilla/5.0 (X11; Linux x86_64) knpu-migration'}
CTX = ssl.create_default_context()
CTX.check_hostname = False
CTX.verify_mode = ssl.CERT_NONE

SHARP = r'''
const sharp = require("/directus/node_modules/.pnpm/sharp@0.34.5/node_modules/sharp");
const chunks = [];
process.stdin.on("data", c => chunks.push(c));
process.stdin.on("end", async () => {
  const out = await sharp(Buffer.concat(chunks), { limitInputPixels: false })
    .rotate()
    .resize({ width: %d, height: %d, fit: "inside", withoutEnlargement: true })
    .flatten({ background: "#ffffff" })
    .jpeg({ quality: 82, progressive: true, mozjpeg: true })
    .toBuffer();
  process.stdout.write(out);
});
''' % (MAX_SIDE, MAX_SIDE)


def file_id(name: str) -> str:
    return str(uuid.uuid5(NAMESPACE, name))


def slugify(text: str) -> str:
    return re.sub(r'[^a-z0-9]+', '-', text.lower()).strip('-')


# ---------------------------------------------------------------------------------------------
# Фото
# ---------------------------------------------------------------------------------------------

def normalise_path(raw: str) -> str | None:
    """`//hnpu.edu.ua/sites/default/files/resize/images/X/a-308x111.jpg` → `images/X/a.jpg`."""
    value = html.unescape(raw)
    match = re.search(r'sites/default/files/(.+)$', value)
    if not match:
        return None
    path = urllib.parse.unquote(match.group(1))
    path = re.sub(r'^resize/', '', path)
    return re.sub(r'-\d+x\d+(\.\w+)$', r'\1', path)


def download(path: str, cache: Path) -> bytes | None:
    target = cache / re.sub(r'[^\w.-]+', '_', path)
    if target.exists() and target.stat().st_size > 0:
        return target.read_bytes()
    quoted = urllib.parse.quote(path)
    for base in (OLD, WAYBACK):
        try:
            request = urllib.request.Request(base + quoted, headers=UA)
            with urllib.request.urlopen(request, timeout=60, context=CTX) as response:
                body = response.read()
        except (urllib.error.URLError, OSError, TimeoutError):
            continue
        if body[:15].lstrip().lower().startswith((b'<!doctype', b'<html')) or len(body) < 500:
            continue
        target.write_bytes(body)
        return body
    return None


def compress(data: bytes) -> bytes:
    return subprocess.run(
        ['docker', 'exec', '-i', 'knpu-university-be-directus-1', 'node', '-e', SHARP],
        input=data, check=True, capture_output=True,
    ).stdout


class Photos:
    def __init__(self, cache: Path) -> None:
        self.cache = cache
        self.mapping: dict[str, dict] = {}
        self.by_path: dict[str, str | None] = {}
        self.names: dict[str, str] = {}
        self.missing: list[str] = []
        FILES.mkdir(exist_ok=True)

    def asset(self, raw_src: str, full_href: str | None) -> str | None:
        path = normalise_path(full_href or raw_src)
        if not path:
            return None
        if path in self.by_path:
            return self.by_path[path]
        stem = Path(path).stem
        name = f'history-law-centre-{slugify(stem)}.jpg'
        if name in self.names and self.names[name] != path:
            name = f'history-law-centre-{slugify(Path(path).parent.name + "-" + stem)}.jpg'
        self.names[name] = path
        target = FILES / name
        if not target.exists():
            data = download(path, self.cache)
            if data is None and full_href:  # повний розмір не знайшовся — пробуємо мініатюру з тіла
                fallback = normalise_path(raw_src)
                data = download(fallback, self.cache) if fallback else None
            if data is None:
                self.missing.append(path)
                self.by_path[path] = None
                return None
            target.write_bytes(compress(data))
        uid = file_id(name)
        self.mapping[uid] = {'name': name, 'source': path}
        self.by_path[path] = f'/assets/{uid}'
        return self.by_path[path]


# ---------------------------------------------------------------------------------------------
# Розмітка
# ---------------------------------------------------------------------------------------------

def fix_href(href: str) -> str | None:
    value = html.unescape(href).strip()
    if value.startswith('//https://') or value.startswith('//http://'):
        value = value[2:]  # у старому тексті «//https://drive…» — зламаний протокол
    elif value.startswith('//'):
        value = 'https:' + value
    # Обгортка Facebook: справжнє посилання лежить у параметрі `u`.
    if 'l.facebook.com/l.php' in value:
        inner = urllib.parse.parse_qs(urllib.parse.urlparse(value).query).get('u', [''])[0]
        inner = re.sub(r'[?&]fbclid=[^&]*', '', inner)
        value = inner or value
    if value.startswith('/'):
        value = 'https://old.hnpu.edu.ua' + value
    return value if value.startswith(('http://', 'https://', 'mailto:')) else None


BLOCK = {'p', 'div', 'ul', 'ol', 'li', 'h2', 'h3', 'h4', 'form', 'fieldset', 'legend', 'blockquote'}
VOID = {'img', 'br', 'hr', 'input'}
INLINE_KEEP = {'strong', 'em', 'b', 'i'}


class Node:
    def __init__(self, tag: str, attrs: dict | None = None) -> None:
        self.tag = tag
        self.attrs = attrs or {}
        self.children: list = []  # Node | str


class TreeBuilder(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.root = Node('root')
        self.stack = [self.root]

    def handle_starttag(self, tag, attrs):
        node = Node(tag, dict(attrs))
        self.stack[-1].children.append(node)
        if tag not in VOID:
            self.stack.append(node)

    def handle_startendtag(self, tag, attrs):
        self.stack[-1].children.append(Node(tag, dict(attrs)))

    def handle_endtag(self, tag):
        for index in range(len(self.stack) - 1, 0, -1):
            if self.stack[index].tag == tag:
                del self.stack[index:]
                return

    def handle_data(self, data):
        self.stack[-1].children.append(data)


def parse(fragment: str) -> Node:
    builder = TreeBuilder()
    builder.feed(fragment)
    builder.close()
    return builder.root


def is_block(child) -> bool:
    return isinstance(child, Node) and child.tag in BLOCK


class Serializer:
    def __init__(self, photos: Photos) -> None:
        self.photos = photos

    # -- inline ---------------------------------------------------------------------------
    def inline(self, nodes: list, images: list[str], photo_href: str | None = None) -> str:
        out: list[str] = []
        for node in nodes:
            if isinstance(node, str):
                out.append(html.escape(node.replace('\xa0', ' '), quote=False))
                continue
            if node.tag == 'img':
                asset = self.photos.asset(node.attrs.get('src') or '', photo_href)
                if asset:
                    images.append(f'<img src="{asset}" alt="" loading="lazy" />')
            elif node.tag == 'br':
                out.append('<br />')
            elif node.tag == 'a':
                if 'colorbox-load' in (node.attrs.get('class') or ''):
                    out.append(self.inline(node.children, images, node.attrs.get('href')))
                    continue
                href = fix_href(node.attrs.get('href') or '')
                inner = self.inline(node.children, images, photo_href)
                if href and inner.strip():
                    out.append(f'<a href="{html.escape(href, quote=True)}" target="_blank" '
                               f'rel="noopener noreferrer">{inner}</a>')
                else:
                    out.append(inner)
            elif node.tag in INLINE_KEEP:
                tag = {'b': 'strong', 'i': 'em'}.get(node.tag, node.tag)
                inner = self.inline(node.children, images, photo_href)
                if inner.strip() and inner.strip() != '<br />':
                    out.append(f'<{tag}>{inner}</{tag}>')
                else:
                    out.append(inner)
            elif node.tag in ('script', 'style'):
                continue
            else:  # span, font, u, … — лише вміст
                out.append(self.inline(node.children, images, photo_href))
        return ''.join(out)

    @staticmethod
    def tidy_inline(text: str) -> str:
        text = re.sub(r'\s+', ' ', text)
        text = re.sub(r'^(?:\s|<br />)+|(?:\s|<br />)+$', '', text)
        text = re.sub(r'(<(strong|em)>)\s+', r' \1', text)
        return re.sub(r'\s{2,}', ' ', text).strip()

    # -- блоки ----------------------------------------------------------------------------
    def run(self, nodes: list) -> list[str]:
        """Рядок інлайн-вузлів → [<p><img…></p>, <p>текст</p>]: фото йдуть перед текстом."""
        images: list[str] = []
        text = self.tidy_inline(self.inline(nodes, images))
        blocks = []
        if images:
            blocks.append('<p>' + ''.join(images) + '</p>')
        if re.sub(r'<[^>]+>|\s', '', text):
            blocks.append(f'<p>{text}</p>')
        return blocks

    def blocks(self, nodes: list) -> list[str]:
        out: list[str] = []
        pending: list = []

        def flush():
            nonlocal pending
            if pending:
                out.extend(self.run(pending))
                pending = []

        for node in nodes:
            if not is_block(node):
                pending.append(node)
                continue
            flush()
            if node.tag in ('ul', 'ol'):
                items = []
                for item in node.children:
                    if isinstance(item, Node) and item.tag == 'li':
                        inner = self.blocks(item.children)
                        text = ' '.join(re.sub(r'^<p>|</p>$', '', b) for b in inner if not b.startswith('<p><img'))
                        pics = [b for b in inner if b.startswith('<p><img')]
                        if text.strip() or pics:
                            items.append(f'<li>{"".join(pics)}{text}</li>')
                if items:
                    out.append(f'<{node.tag}>' + ''.join(items) + f'</{node.tag}>')
            elif node.tag in ('h2', 'h3', 'h4'):
                images: list[str] = []
                text = self.tidy_inline(self.inline(node.children, images))
                if images:
                    out.append('<p>' + ''.join(images) + '</p>')
                if text:
                    out.append(f'<{node.tag}>{text}</{node.tag}>')
            elif node.tag in ('legend',):
                continue
            else:  # p, div, form, fieldset, li-вище-ні — вміст як блоки
                out.extend(self.blocks(node.children))
        flush()
        return out


def merge_image_paragraphs(blocks: list[str]) -> list[str]:
    merged: list[str] = []
    for block in blocks:
        if merged and block.startswith('<p><img') and merged[-1].startswith('<p><img'):
            merged[-1] = merged[-1][:-4] + block[3:]
        else:
            merged.append(block)
    return merged


def clean(fragment: str, photos: Photos) -> str:
    blocks = Serializer(photos).blocks(parse(fragment).children)
    return '\n'.join(merge_image_paragraphs(blocks))


# ---------------------------------------------------------------------------------------------

def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--cache', default='/tmp/history-law-centre-cache')
    parser.add_argument('--fe', default=str(HERE.parents[2] / 'knpu-university-fe'))
    args = parser.parse_args()
    cache = Path(args.cache)
    cache.mkdir(parents=True, exist_ok=True)
    fe_dir = Path(args.fe) / 'app' / 'content' / 'structure' / 'history-law-centre'

    page = SOURCE.read_text(encoding='utf-8', errors='replace')
    start = page.index('<div class="field field-name-body')
    body = page[start:]
    body = body[:body.index('</form>')]

    fieldset_start = body.index('<div class="collapse-text-text">')
    fieldset_end = body.index('</fieldset>')
    announcements_html = body[fieldset_start:fieldset_end]
    about_html = body[fieldset_end + len('</fieldset>'):]

    photos = Photos(cache)
    chunks = re.split(r'<hr\s*/?>', announcements_html)
    sections = []
    for chunk in chunks:
        cleaned = clean(chunk, photos)
        if not cleaned:
            continue
        # Афіша, відділена від свого анонса лише `<hr>` (21.04.2023), лишається в тому ж блоці.
        if sections and re.fullmatch(r'<p>(?:<img [^>]*/>)+</p>', cleaned):
            sections[-1]['html'] += '\n' + cleaned
        else:
            sections.append({'html': cleaned})
    about = clean(about_html, photos)

    fe_dir.mkdir(parents=True, exist_ok=True)
    (fe_dir / 'announcements.uk.json').write_text(
        json.dumps({'sections': sections}, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    (fe_dir / 'home.uk.json').write_text(
        json.dumps({'sections': [{'html': about}]}, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')

    ordered = dict(sorted(photos.mapping.items(), key=lambda item: item[1]['name']))
    FILES_MAP.write_text(json.dumps(ordered, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')

    print(f'announcements: {len(sections)} блоків; фото в карті: {len(ordered)}; '
          f'не знайдено: {len(photos.missing)}')
    for path in photos.missing:
        print('  ! немає фото:', path)
    return 0


if __name__ == '__main__':
    sys.exit(main())
