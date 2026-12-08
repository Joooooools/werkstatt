# SPDX-License-Identifier: AGPL-3.0-only
# Werkstatt – © 2026 Jools – https://kjojo.de
# GNU AGPL v3 with additional terms under section 7, see LICENSE
"""Ghost export parsing, content conversion, and import application."""

from __future__ import annotations


import datetime as _dt

import html

import json


import re


import zipfile


from pathlib import Path
from typing import Any
from urllib.parse import unquote

from .html_reading import html_unescape, without_unstorable_controls
from .domain import safe_urlparse
from .ghost_html import GhostHTMLToMarkdown
from .wordpress_content import ANCHOR_IDS_KEY, linked_anchor_ids

def ghost_archive_payload(path: Path) -> tuple[dict[str, Any], dict[str, Any]]:
    from .archive_io import _safe_zip, _text_import_file_size_ok, _zip_text_member_size_ok
    from .config import strict_json_loads
    from .i18n import _
    from .import_storage import safe_plain_import_infos
    suffix = path.suffix.lower()
    if suffix == '.json':
        _text_import_file_size_ok(path)
        try:
            return (strict_json_loads(path.read_text(encoding='utf-8-sig')), {'source_name': path.name, 'ignored_files': [], 'media_files': []})
        except UnicodeDecodeError as exc:
            raise ValueError(_('This Ghost file is not readable as UTF-8.')) from exc
        except (json.JSONDecodeError, ValueError, RecursionError) as exc:
            raise ValueError(_('This file is not a valid Ghost JSON export.')) from exc
    if suffix != '.zip':
        raise ValueError(_('Please choose a Ghost export JSON file or a ZIP file containing Ghost JSON.'))
    try:
        with _safe_zip(path) as zf:
            infos = safe_plain_import_infos(zf)
            json_names = [info.filename for info in infos if Path(info.filename).suffix.lower() == '.json']
            if not json_names:
                raise ValueError(_('No Ghost JSON file was found in this ZIP file.'))
            json_names.sort(key=lambda name: (0 if 'ghost' in name.lower() or 'export' in name.lower() else 1, len(name), name))
            source_name = json_names[0]
            _zip_text_member_size_ok(zf, source_name)
            try:
                payload = strict_json_loads(zf.read(source_name).decode('utf-8-sig'))
            except (UnicodeDecodeError, json.JSONDecodeError, ValueError, RecursionError) as exc:
                raise ValueError(_('The JSON file found is not a valid Ghost export.')) from exc
            ignored = [info.filename for info in infos if info.filename != source_name and Path(info.filename).suffix.lower() != '.json']
            media_files = [info.filename for info in infos if ghost_media_key_from_name(info.filename)]
            return (payload, {'source_name': source_name, 'ignored_files': ignored, 'media_files': media_files})
    except zipfile.BadZipFile as exc:
        raise ValueError(_('This file is not a valid ZIP archive.')) from exc

def ghost_export_data(payload: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
    from .i18n import _
    if not isinstance(payload, dict):
        raise ValueError(_('This file is not a valid Ghost JSON export.'))
    meta: dict[str, Any] = {}
    data: dict[str, Any] | None = None
    db = payload.get('db')
    if isinstance(db, list) and db:
        first = db[0]
        if isinstance(first, dict):
            meta = first.get('meta') if isinstance(first.get('meta'), dict) else {}
            maybe = first.get('data')
            if isinstance(maybe, dict):
                data = maybe
    elif isinstance(payload.get('data'), dict):
        data = payload.get('data')
        meta = payload.get('meta') if isinstance(payload.get('meta'), dict) else {}
    if not isinstance(data, dict) or not isinstance(data.get('posts'), list):
        raise ValueError(_('This JSON file does not look like a Ghost export.'))
    return (data, meta)

def ghost_status(value: Any, published_at: Any=None) -> str:
    raw = str(value or '').strip().lower()
    if raw == 'published':
        return 'veröffentlicht'
    return 'entwurf'

def _ghost_time_stamp(raw: str) -> str:
    """A Ghost time stamp in seconds or milliseconds, ten digits and up. A shorter
    number is no moment of our time: 20230405 is not 23 August 1970."""
    from .domain import moment_to_wall_clock
    if not re.fullmatch('[0-9]{10,13}', raw):
        return ''
    number = int(raw)
    if number > 10000000000:
        number = number / 1000
    try:
        return moment_to_wall_clock(_dt.datetime.fromtimestamp(number, tz=_dt.timezone.utc)).isoformat(timespec='minutes')
    except (ValueError, OverflowError, OSError):
        return ''

def parse_ghost_date(*values: Any) -> str:
    """A Ghost timestamp as the local wall clock time Werkstatt stores.

    Ghost keeps everything in UTC. This used to be passed straight through with
    its Z still attached, and every reader then cut the Z off and read the UTC
    hour as a local one - a post published at 12:30 in Berlin arrived as 10:30,
    and one published shortly before midnight moved to the previous day, which
    a date based permalink puts into the URL. The offset belongs here, at the
    boundary, the way parse_wordpress_date() already applies it."""
    from .domain import now_timestamp
    from .foreign_forms import read_datetime_text
    for value in values:
        raw = str(value or '').strip()
        if not raw:
            continue
        stamp = _ghost_time_stamp(raw)
        if stamp:
            return stamp
        readable = read_datetime_text(raw)
        if readable is not None:
            return readable.isoformat(timespec='minutes')
    return now_timestamp()

def ghost_date_unreadable(*values: Any) -> bool:
    from .foreign_forms import dates_unreadable
    return dates_unreadable(*[value for value in values if not _ghost_time_stamp(str(value or '').strip())]) and all(not _ghost_time_stamp(str(value or '').strip()) for value in values)

def ghost_public_url(config: dict[str, Any], record: dict[str, Any], slug: str) -> str:
    from .domain import now_timestamp
    from .routing import post_url
    if record.get('item_kind') == 'pages':
        return '/' + slug.strip('/') + '/'
    return post_url(config, {'slug': slug, 'date': record.get('date') or now_timestamp()})

def ghost_url_keys(ref: str) -> list[str]:
    raw = str(ref or '').strip()
    if not raw:
        return []
    parsed = safe_urlparse(raw)
    path = unquote(parsed.path or raw).strip()
    if not path:
        return []
    path = '/' + path.strip('/') + '/'
    keys = [path]
    if path.startswith('/p/'):
        keys.append('/' + path.split('/p/', 1)[1].strip('/') + '/')
    if path.startswith('/page/'):
        keys.append('/' + path.split('/page/', 1)[1].strip('/') + '/')
    return list(dict.fromkeys(keys))

def ghost_own_address(ref: str) -> str:
    """Ghost exports its own addresses as __GHOST_URL__/path; here they are paths of this site."""
    if ref.startswith('__GHOST_URL__'):
        return ref[len('__GHOST_URL__'):] or '/'
    return ref

def build_ghost_link_map(records: list[dict[str, Any]], final_slugs: dict[str, str] | None=None, config: dict[str, Any] | None=None) -> dict[str, str]:
    from .wordpress import OWN_HOSTS_KEY, own_host_name
    final_slugs = final_slugs or {}
    config = config or {}
    link_map: dict[str, str] = {OWN_HOSTS_KEY: ','.join(sorted({own_host_name(safe_urlparse(str(record.get(key) or ''))) for record in records for key in ('url', 'canonical_url')} - {''}))}
    link_map[ANCHOR_IDS_KEY] = linked_anchor_ids(ghost_body_html(record)[0] for record in records)
    for record in records:
        file_key = str(record.get('file') or '')
        slug = final_slugs.get(file_key) or str(record.get('slug') or '')
        if not slug:
            continue
        target = ghost_public_url(config, record, slug)
        candidates = [record.get('url'), record.get('canonical_url'), '/' + str(record.get('slug') or '').strip('/') + '/']
        if record.get('item_kind') == 'posts':
            candidates.append('/' + str(record.get('slug') or '').strip('/') + '/')
        for candidate in candidates:
            for key in ghost_url_keys(str(candidate or '')):
                link_map[key] = target
    return link_map

def map_ghost_link(href: str, link_map: dict[str, str]) -> str:
    from .wordpress import is_probably_external_url, own_host
    if not href:
        return href
    parsed = safe_urlparse(href)
    fragment = f'#{parsed.fragment}' if parsed.fragment else ''
    if is_probably_external_url(href):
        # A path means something only on its own server, and the export names that only sometimes.
        if not own_host(parsed, link_map):
            return href
        for key in ghost_url_keys(parsed.path or href):
            if key in link_map:
                return link_map[key] + fragment
        return href
    for key in ghost_url_keys(href):
        if key in link_map:
            return link_map[key] + fragment
    return href

def ghost_media_key_from_name(name: str) -> str:
    from .import_storage import archive_member_path
    try:
        rel = archive_member_path(name)
    except Exception:
        return ''
    parts = list(rel.parts)
    lower = [p.lower() for p in parts]
    for marker in ['images', 'files', 'media', 'content/images', 'content/files']:
        marker_parts = marker.split('/')
        for i in range(0, len(lower) - len(marker_parts) + 1):
            if lower[i:i + len(marker_parts)] == marker_parts and i + len(marker_parts) < len(parts):
                return '/'.join(parts[i + len(marker_parts):])
    return ''

def ghost_media_key_from_ref(ref: str) -> str:
    raw = str(ref or '').strip()
    if not raw:
        return ''
    parsed = safe_urlparse(raw)
    path = unquote(parsed.path or raw).strip().lstrip('/')
    parts = [p for p in path.split('/') if p]
    lower = [p.lower() for p in parts]
    for marker in ['content/images', 'content/files', 'images', 'files', 'media']:
        marker_parts = marker.split('/')
        for i in range(0, len(lower) - len(marker_parts) + 1):
            if lower[i:i + len(marker_parts)] == marker_parts and i + len(marker_parts) < len(parts):
                return '/'.join(parts[i + len(marker_parts):])
    return ''

def ghost_media_refs_from_html(raw: str) -> list[str]:
    from .wordpress import wordpress_media_refs_from_html
    refs = wordpress_media_refs_from_html(raw)
    seen: set[str] = set()
    out: list[str] = []
    for ref in refs:
        if ref not in seen:
            seen.add(ref)
            out.append(ref)
    return out

_MOBILEDOC_BLOCK_TAGS = {'p', 'h1', 'h2', 'h3', 'h4', 'h5', 'h6', 'blockquote', 'aside', 'pull-quote'}

def _card_html(name: str, payload: Any) -> str:
    """The HTML of a Ghost card (Mobiledoc card or Lexical card node)."""
    from .markdown import markdown_to_html
    if not isinstance(payload, dict):
        return ''
    for key in ('html', 'markdown', 'code', 'text'):
        value = payload.get(key)
        if isinstance(value, str) and value.strip():
            if key == 'html':
                return value
            if key == 'markdown':
                return markdown_to_html(value)
            if key == 'code':
                language = str(payload.get('language') or '').strip()
                attr = f' class="language-{html.escape(language, quote=True)}"' if language else ''
                return f'<pre><code{attr}>{html.escape(value)}</code></pre>'
            return f'<p>{html.escape(value)}</p>'
    # Cards whose fields are HTML of their own (Ghost writes them so) take the
    # road of the export's HTML; shown escaped they carried their tags (G3G-4).
    fields = {'toggle': ('heading', 'content'), 'callout': ('', 'calloutText'), 'header': ('header', 'subheader'), 'product': ('productTitle', 'productDescription'), 'signup': ('header', 'subheader', 'disclaimer')}.get(name)
    if fields:
        def text(key: str) -> str:
            value = payload.get(key)
            return value.strip() if isinstance(value, str) else ''
        # The heading is the named heading field alone: a missing one made the
        # next field the heading, an empty one a bare "####" (G4-3). The
        # picture and the button of a product card are part of it (G4-2).
        pieces = [f'<img src="{html.escape(text("productImageSrc"), quote=True)}" alt="">'] if name == 'product' and text('productImageSrc') else []
        if text(fields[0]):
            pieces.append(('<h2>{0}</h2>' if name in {'header', 'signup'} else '<h4>{0}</h4>').format(text(fields[0])))
        for index, key in enumerate(fields[1:]):
            value = text(key)
            if value:
                pieces.append(value if re.search('<(?:p|div|ul|ol|h[1-6])\\b', value) else f'<h3>{value}</h3>' if index == 0 and name in {'header', 'signup'} else f'<p>{value}</p>')
        if name == 'product' and payload.get('productButtonEnabled') and text('productUrl'):
            pieces.append(f'<a href="{html.escape(text("productUrl"), quote=True)}">{text("productButton") or text("productUrl")}</a>')
        return ''.join(pieces)
    # The caption is HTML like the rest of the export and follows the card as
    # <figcaption>. It used to replace the card (G3-3), and a plain-text copy
    # of it glued "BEFORE<br>AFTER" into one word (G3G-3).
    caption = payload.get('caption')
    caption_html = f'<figcaption>{caption}</figcaption>' if isinstance(caption, str) and caption.strip() else ''
    src = str(payload.get('src') or payload.get('url') or '').strip()
    if src and name in {'image', 'gallery', 'video', 'audio', 'file', 'embed', 'bookmark'}:
        if name == 'image':
            return f'<figure><img src="{html.escape(src, quote=True)}" alt="{html.escape(str(payload.get("alt") or ""), quote=True)}">{caption_html}</figure>'
        metadata = payload.get('metadata') if isinstance(payload.get('metadata'), dict) else {}

        def field(*values: Any) -> str:
            # A card without a title has none: str(None) made the link read "None" (ZF-5).
            return next((value.strip() for value in values if isinstance(value, str) and value.strip()), '')
        if name == 'bookmark':
            # Written as Ghost writes a link card, so that it is read like one (ZF-1).
            pieces = ''.join(f'<div class="kg-bookmark-{key}">{html.escape(field(metadata.get(key), payload.get(key)))}</div>' for key in ('title', 'description'))
            people = ''.join(f'<span class="kg-bookmark-{key}">{html.escape(field(metadata.get(key)))}</span>' for key in ('author', 'publisher') if field(metadata.get(key)))
            return f'<figure class="kg-card kg-bookmark-card"><a class="kg-bookmark-container" href="{html.escape(src, quote=True)}">{pieces}<div class="kg-bookmark-metadata">{people}</div></a>{caption_html}</figure>'
        label = field(metadata.get('title'), payload.get('fileTitle'), payload.get('title')) or src
        return f'<p><a href="{html.escape(src, quote=True)}">{html.escape(label)}</a></p>' + caption_html
    images = payload.get('images')
    if isinstance(images, list):
        return '<figure>' + ''.join((f'<img src="{html.escape(str(item.get("src") or ""), quote=True)}" alt="{html.escape(str(item.get("alt") or ""), quote=True)}">' for item in images if isinstance(item, dict) and str(item.get('src') or '').strip())) + caption_html + '</figure>'
    return caption_html

def ghost_lexical_to_html(raw: str) -> str:
    """The HTML a Lexical document stands for, so that it takes the same road
    as the HTML of an export: media notes, link mapping and the Markdown of
    the end come from one converter. The Markdown this helper made before was
    escaped as text and converted a second time, which showed its "##" and
    "**" on the page and lost every line break (W05)."""
    from .config import strict_json_loads
    try:
        data = strict_json_loads(raw) if isinstance(raw, str) else raw
    except Exception:
        return ''
    out: list[str] = []

    def inline(node: Any) -> str:
        if isinstance(node, list):
            return ''.join((inline(child) for child in node))
        if not isinstance(node, dict):
            return ''
        node_type = str(node.get('type') or '')
        if node_type == 'linebreak':
            return '<br>'
        children = node.get('children')
        text = str(node.get('text') or '') if isinstance(node.get('text'), str) else ''
        inner = inline(children) if isinstance(children, list) else html.escape(text)
        if node_type == 'link':
            url = str(node.get('url') or node.get('href') or '').strip()
            return f'<a href="{html.escape(url, quote=True)}">{inner or html.escape(url)}</a>' if url else inner
        digits = str(node.get('format') or '0').lstrip('0')  # 0001 is 1 (WA-10)
        fmt = int(digits or '0') if (digits or '0').isdecimal() and len(digits) < 10 else 0  # ² (WK-005); 4301 digits int() refuses (WK-009)
        if inner.strip():
            if fmt & 16:
                inner = f'<code>{inner}</code>'
            if fmt & 8:
                inner = f'<u>{inner}</u>'
            if fmt & 4:
                inner = f'<s>{inner}</s>'
            if fmt & 2:
                inner = f'<em>{inner}</em>'
            if fmt & 1:
                inner = f'<strong>{inner}</strong>'
        return inner

    def walk(node: Any) -> None:
        if isinstance(node, dict) and isinstance(node.get('root'), dict) and (not node.get('type')):
            walk(node.get('root'))
            return
        if isinstance(node, list):
            for child in node:
                walk(child)
            return
        if not isinstance(node, dict):
            return
        node_type = str(node.get('type') or '')
        children = node.get('children') if isinstance(node.get('children'), list) else []
        if node_type == 'root':
            walk(children)
        elif node_type in {'heading', 'extended-heading'}:
            # Ghost's editor writes "extended-heading" and "extended-text" for the same nodes (G3-3).
            m = re.match('h([1-6])', str(node.get('tag') or 'h2').lower())
            level = int(m.group(1)) if m else 2
            text = inline(children)
            if text.strip():
                out.append(f'<h{level}>{text}</h{level}>')
        elif node_type in {'quote', 'aside'}:
            text = inline(children)
            if text.strip():
                out.append(f'<blockquote><p>{text}</p></blockquote>')
        elif node_type == 'list':
            tag = 'ol' if str(node.get('listType') or node.get('tag') or '').lower() in {'number', 'ol'} else 'ul'
            start = node.get('start')
            # A numbered list that begins at 5 keeps its first number (G3-3).
            tag_open = f'ol start="{int(start)}"' if tag == 'ol' and isinstance(start, int) and start > 1 else tag
            items: list[str] = []
            for child in children:
                if isinstance(child, dict) and str(child.get('type') or '') == 'listitem':
                    grand = child.get('children') if isinstance(child.get('children'), list) else []
                    text = inline([part for part in grand if not (isinstance(part, dict) and str(part.get('type') or '') == 'list')])
                    nested: list[str] = []
                    for part in grand:
                        if isinstance(part, dict) and str(part.get('type') or '') == 'list':
                            before = len(out)
                            walk(part)
                            nested.extend(out[before:])
                            del out[before:]
                    items.append(f'<li>{text}{"".join(nested)}</li>')
            if items:
                out.append(f'<{tag_open}>{"".join(items)}</{tag}>')
        elif node_type == 'paragraph':
            text = inline(children)
            if text.strip():
                out.append(f'<p>{text}</p>')
        elif node_type == 'horizontalrule':
            out.append('<hr>')
        elif node_type in {'codeblock', 'code'} and isinstance(node.get('code'), str):
            out.append(_card_html('code', {'code': node.get('code'), 'language': node.get('language')}))
        elif node_type == 'markdown' and isinstance(node.get('markdown'), str):
            out.append(_card_html('markdown', {'markdown': node.get('markdown')}))
        elif node_type == 'html' and isinstance(node.get('html'), str):
            out.append(node.get('html') or '')
        elif node_type in {'image', 'gallery', 'video', 'audio', 'file', 'embed', 'bookmark', 'button', 'callout', 'toggle', 'product', 'header', 'signup'}:
            piece = _card_html(node_type, node)
            if piece:
                out.append(piece)
        elif children:
            text = inline(children)
            if text.strip():
                out.append(f'<p>{text}</p>')
        elif isinstance(node.get('text'), str) and node.get('text').strip():
            out.append(f'<p>{html.escape(node.get("text"))}</p>')
    walk(data)
    return '\n'.join(out)

def ghost_mobiledoc_to_html(raw: str) -> str:
    """The HTML a Mobiledoc document stands for. Its text lives in marker
    lists ([0, open markups, close count, text]) inside sections
    ([1, tag, markers], lists [3, tag, [markers, …]], cards [10, index],
    images [2, src]); the earlier reader took the section's tag name for
    its text, so a post without html imported as "p" (W03)."""
    from .config import strict_json_loads
    try:
        data = strict_json_loads(raw) if isinstance(raw, str) else raw
    except Exception:
        return ''
    if not isinstance(data, dict):
        return ''
    markups = data.get('markups') if isinstance(data.get('markups'), list) else []
    atoms = data.get('atoms') if isinstance(data.get('atoms'), list) else []
    cards = data.get('cards') if isinstance(data.get('cards'), list) else []
    used_cards: set[int] = set()

    def markup_open(index: Any) -> tuple[str, str]:
        if not isinstance(index, int) or not 0 <= index < len(markups) or not isinstance(markups[index], list) or not markups[index]:
            return ('', '')
        tag = re.sub('[^a-z0-9]', '', str(markups[index][0]).lower()) or 'span'
        attrs = markups[index][1] if len(markups[index]) > 1 and isinstance(markups[index][1], list) else []
        pairs = ''.join((f' {html.escape(str(attrs[i]), quote=True)}="{html.escape(str(attrs[i + 1]), quote=True)}"' for i in range(0, len(attrs) - 1, 2) if re.fullmatch('[a-zA-Z-]+', str(attrs[i]))))
        return (f'<{tag}{pairs}>', f'</{tag}>')

    def render_markers(markers: Any) -> str:
        out: list[str] = []
        stack: list[str] = []
        if not isinstance(markers, list):
            return ''
        for marker in markers:
            if isinstance(marker, str):
                out.append(html.escape(marker))
                continue
            if not isinstance(marker, list) or len(marker) < 4:
                continue
            kind, opens, closes, value = marker[0], marker[1], marker[2], marker[3]
            for index in (opens if isinstance(opens, list) else []):
                open_tag, close_tag = markup_open(index)
                if open_tag:
                    out.append(open_tag)
                    stack.append(close_tag)
            if kind == 0 and isinstance(value, str):
                out.append(html.escape(value))
            elif kind == 1 and isinstance(value, int) and 0 <= value < len(atoms) and isinstance(atoms[value], list) and len(atoms[value]) > 1:
                # A soft return is a line break, not the empty text it carries (G3-1).
                out.append('<br>' if str(atoms[value][0]).lower() == 'soft-return' else html.escape(str(atoms[value][1] or '')))
            # A marker closes at most what is open: a broken file asked for
            # billions of closings and kept the import preview busy (G3-2).
            for _ in range(min(int(closes), len(stack)) if isinstance(closes, int) else 0):
                out.append(stack.pop())
        while stack:
            out.append(stack.pop())
        return ''.join(out)

    blocks: list[str] = []
    sections = data.get('sections') if isinstance(data.get('sections'), list) else []
    for section in sections:
        if not isinstance(section, list) or not section:
            continue
        kind = section[0]
        if kind == 1 and len(section) >= 3:
            tag = str(section[1]).lower()
            tag = 'blockquote' if tag == 'pull-quote' else tag if tag in _MOBILEDOC_BLOCK_TAGS else 'p'
            text = render_markers(section[2])
            if text.strip():
                blocks.append(f'<{tag}>{text}</{tag}>')
        elif kind == 2 and len(section) >= 2 and isinstance(section[1], str) and section[1].strip():
            blocks.append(f'<img src="{html.escape(section[1].strip(), quote=True)}" alt="">')
        elif kind == 3 and len(section) >= 3 and isinstance(section[2], list):
            tag = 'ol' if str(section[1]).lower() == 'ol' else 'ul'
            items = [render_markers(item) for item in section[2]]
            items = [item for item in items if item.strip()]
            if items:
                blocks.append(f'<{tag}>' + ''.join((f'<li>{item}</li>' for item in items)) + f'</{tag}>')
        elif kind == 10 and len(section) >= 2 and isinstance(section[1], int) and 0 <= section[1] < len(cards):
            used_cards.add(section[1])
            card = cards[section[1]]
            if isinstance(card, list) and len(card) >= 2:
                piece = _card_html(str(card[0]), card[1])
                if piece.strip():
                    blocks.append(piece)
        else:
            # An unknown shape: keep every string it holds rather than nothing.
            bits = [part for part in section if isinstance(part, str)] + [sub for part in section if isinstance(part, list) for sub in part if isinstance(sub, str)]
            text = ' '.join((bit for bit in bits if bit.strip())).strip()
            if text:
                blocks.append(f'<p>{html.escape(text)}</p>')
    for index, card in enumerate(cards):
        if index not in used_cards and isinstance(card, list) and len(card) >= 2:
            piece = _card_html(str(card[0]), card[1])
            if piece.strip():
                blocks.append(piece)
    # Every block in its order: a paragraph that repeats an earlier one is
    # content too, and removing doubles lost it (G3-1).
    return '\n'.join(blocks)

def ghost_body_html(record: dict[str, Any]) -> tuple[str, str]:
    """The HTML the text of a post is made from, and which field of the export it comes from."""
    html_raw = str(record.get('html') or '')
    source = 'html'
    if not html_raw.strip():
        lexical_html = ghost_lexical_to_html(record.get('lexical') or '')
        if lexical_html.strip():
            html_raw = lexical_html
            source = 'lexical'
    if not html_raw.strip():
        mobiledoc_html = ghost_mobiledoc_to_html(record.get('mobiledoc') or '')
        if mobiledoc_html.strip():
            html_raw = mobiledoc_html
            source = 'mobiledoc'
    if not html_raw.strip():
        plain = str(record.get('plaintext') or record.get('excerpt') or '').strip()
        if plain:
            html_raw = html.escape(plain).replace('\n\n', '</p><p>').replace('\n', '<br>')
            source = 'plaintext'
    return (html_raw, source)

def ghost_content_to_markdown(record: dict[str, Any], media_map: dict[str, str] | None=None, link_map: dict[str, str] | None=None) -> tuple[str, dict[str, int]]:
    from .wordpress_content import normalize_import_markdown
    stats = {'external_media': 0, 'missing_media': 0, 'local_media': 0, 'internal_links': 0, 'unsupported_cards': 0}
    html_raw, source = ghost_body_html(record)
    parser = GhostHTMLToMarkdown(media_map=media_map, link_map=link_map)
    parser.feed(html_raw or '')
    body = normalize_import_markdown(parser.text())
    parser_stats = dict(parser.stats)
    stats['external_media'] += int(parser_stats.get('external_media') or 0)
    stats['missing_media'] += int(parser_stats.get('missing_media') or 0)
    stats['local_media'] += int(parser_stats.get('local_media') or 0)
    stats['internal_links'] += int(parser_stats.get('internal_links') or 0)
    if source == 'mobiledoc' and (not body):
        stats['unsupported_cards'] += 1
    return (body, stats)

def ghost_text_shows_cover_image(record: dict[str, Any], src: str) -> bool:
    """Whether the conversion takes this image over: a link or the address as text is no image.

    The same path counts only on the same server. Which server the placeholder
    of the export stands for is not in the export: a note too many costs a look,
    a note too few loses a picture.
    """
    parser = GhostHTMLToMarkdown()
    parser.feed(ghost_body_html(record)[0])
    parser.close()
    wanted = html_unescape(src)
    key = ghost_media_key_from_ref(wanted)
    host = safe_urlparse(wanted).netloc
    for ref in parser.image_refs:
        ref_host = safe_urlparse(ref).netloc
        if ref == wanted or (key and ghost_media_key_from_ref(ref) == key and ref_host == host):
            return True
    return False

def ghost_cover_caption(record: dict[str, Any], link_map: dict[str, str] | None=None) -> str:
    """The caption of the cover image as one line of Markdown, converted like
    the text, its links included (FB-1). The cover image itself is not in a
    Ghost export; the caption waits for it in the post."""
    caption = str(record.get('feature_image_caption') or '').strip()
    if not caption:
        return ''
    parser = GhostHTMLToMarkdown(link_map=link_map)
    parser.feed(caption)
    parser.close()
    return ' '.join(without_unstorable_controls(parser.text()).split())

def ghost_featured_image_note(record: dict[str, Any], stats: dict[str, int]) -> str:
    """The note for a cover image, which was lost without a trace before (HB-17).

    It reads like the note of an image in the text, so the filter for missing
    media, the check and the report find it. An image the text shows already
    has its note there.
    """
    from .i18n import _
    from .wordpress import markdown_escape_label, wordpress_ref_path
    src = str(record.get('feature_image') or '').strip()
    if not src or ghost_text_shows_cover_image(record, src):
        return ''
    stats['external_media'] = int(stats.get('external_media') or 0) + 1
    name = markdown_escape_label(str(record.get('feature_image_alt') or '').strip() or Path(wordpress_ref_path(src)).name)
    return '[' + _('Ghost image not imported: {label}').format(label=f"{_('Cover image')}: {name}") + ']'

def ghost_records_from_archive(archive_path: Path, progress: Any=None) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    from .archive_io import import_progress, unique_import_key
    from .domain import import_slug
    from .i18n import _
    import_progress(progress, 'read', _('Reading Ghost file …'))
    payload, payload_meta = ghost_archive_payload(archive_path)
    import_progress(progress, 'parse', _('Analyzing Ghost JSON …'))
    data, export_meta = ghost_export_data(payload)
    posts = data.get('posts') if isinstance(data.get('posts'), list) else []
    tags = data.get('tags') if isinstance(data.get('tags'), list) else []
    posts_tags = data.get('posts_tags') if isinstance(data.get('posts_tags'), list) else []
    tags_by_id = {str(tag.get('id') or ''): tag for tag in tags if isinstance(tag, dict)}
    tags_for_post: dict[str, list[dict[str, Any]]] = {}
    for rel in posts_tags:
        if not isinstance(rel, dict):
            continue
        post_id = str(rel.get('post_id') or '')
        tag_id = str(rel.get('tag_id') or '')
        tag = tags_by_id.get(tag_id)
        if post_id and isinstance(tag, dict):
            tags_for_post.setdefault(post_id, []).append(tag)
    # Ghost 5 and 6 keep the alt text and the caption of the cover image in
    # posts_meta; the import only looked at the post (FB-1b).
    cover_meta = {str(row.get('post_id') or ''): row for row in (data.get('posts_meta') if isinstance(data.get('posts_meta'), list) else []) if isinstance(row, dict)}
    records: list[dict[str, Any]] = []
    ignored_types: dict[str, int] = {}
    used_file_keys: dict[str, int] = {}
    import_progress(progress, 'items', _('Counting Ghost entries …'), 0, len(posts))
    ghost_step = max(1, len(posts) // 120) if posts else 1
    for post_index, post in enumerate(posts, 1):
        if post_index == 1 or post_index == len(posts) or post_index % ghost_step == 0:
            import_progress(progress, 'items', _('Analyzing Ghost posts and pages …'), post_index, len(posts), str(post.get('title') or ''))
        if not isinstance(post, dict):
            continue
        post_type = str(post.get('type') or 'post').strip().lower()
        if post_type not in {'post', 'page'}:
            ignored_types[post_type or 'unbekannt'] = ignored_types.get(post_type or 'unbekannt', 0) + 1
            continue
        post_id = str(post.get('id') or post.get('uuid') or '')
        title = str(post.get('title') or '').strip() or _('Untitled Ghost content')
        slug = import_slug(post.get('slug') or title or f"ghost-{post_id or 'inhalt'}") or f'ghost-{len(records) + 1}'
        item_kind = 'pages' if post_type == 'page' else 'posts'
        tag_list: list[str] = []
        for tag in tags_for_post.get(post_id, []):
            name = str(tag.get('name') or '').strip()
            if name and (not str(tag.get('visibility') or 'public').startswith('internal')) and (not name.startswith('#')):
                tag_list.append(name)
        html_raw = str(post.get('html') or '')
        media_refs = ghost_media_refs_from_html(html_raw)
        if post.get('feature_image'):
            media_refs.append(str(post.get('feature_image')))
        file_key = f'ghost/{item_kind}/{post_id or slug}.json'
        # Preview and apply address a record through this key. Two posts
        # without ids sharing a slug - or a broken export with duplicate ids -
        # collapsed into one record and silently dropped the other, so the key
        # is deduplicated the same way WordPress dedupes its file keys.
        file_key = unique_import_key(file_key, used_file_keys)
        records.append({'source_slug': str(post.get('slug') or ''), 'file': file_key, 'item_kind': item_kind, 'item_label': 'Page' if item_kind == 'pages' else 'Post', 'ghost_id': post_id, 'title': title, 'slug': slug, 'date_unreadable': ghost_date_unreadable(post.get('published_at'), post.get('created_at'), post.get('updated_at')), 'date': parse_ghost_date(post.get('published_at'), post.get('created_at'), post.get('updated_at')), 'modified': parse_ghost_date(post.get('updated_at'), post.get('published_at'), post.get('created_at')), 'restricted': str(post.get('visibility') or 'public') != 'public' and ghost_status(post.get('status')) == 'veröffentlicht', 'status': 'privat' if str(post.get('visibility') or 'public') != 'public' and ghost_status(post.get('status')) == 'veröffentlicht' else ghost_status(post.get('status'), post.get('published_at')), 'status_raw': str(post.get('status') or ''), 'summary': str(post.get('custom_excerpt') or post.get('excerpt') or '').strip(), 'tags': tag_list, 'html': html_raw, 'plaintext': str(post.get('plaintext') or ''), 'mobiledoc': post.get('mobiledoc') or '', 'lexical': post.get('lexical') or '', 'feature_image': str(post.get('feature_image') or ''), 'feature_image_alt': str(post.get('feature_image_alt') or cover_meta.get(post_id, {}).get('feature_image_alt') or ''), 'feature_image_caption': str(post.get('feature_image_caption') or cover_meta.get(post_id, {}).get('feature_image_caption') or ''), 'media_refs': list(dict.fromkeys([r for r in media_refs if r])), 'url': str(post.get('url') or ''), 'canonical_url': str(post.get('canonical_url') or ''), 'meta_title': ' '.join(str(post.get('meta_title') or cover_meta.get(post_id, {}).get('meta_title') or '').split()), 'meta_description': ' '.join(str(post.get('meta_description') or cover_meta.get(post_id, {}).get('meta_description') or '').split())})
    if not records:
        raise ValueError(_('No posts or pages were found in this Ghost file.'))
    meta = {'source_name': payload_meta.get('source_name') or archive_path.name, 'ignored_files': list(payload_meta.get('ignored_files') or []), 'ignored_types': ignored_types, 'media_files': list(payload_meta.get('media_files') or []), 'ghost_version': export_meta.get('version') or ''}
    return (records, meta)

def analyze_ghost_import_archive(project: Path | str, archive_path: Path, request: dict[str, str], progress: Any=None) -> dict[str, Any]:
    from .application import unique_slug_for_import
    from .archive_io import import_progress
    from .config import project_path, read_site_config
    from .content import content_slug_set, load_pages, load_posts
    from .domain import slugify
    from .i18n import _
    from .import_storage import count_import_tags
    project = project_path(project)
    records, meta = ghost_records_from_archive(archive_path, progress=progress)
    media_rows: list[dict[str, Any]] = []
    media_map: dict[str, str] = {}
    missing_local_media = 0
    link_map = build_ghost_link_map(records, config=read_site_config(project))
    existing_by_kind = {'posts': {str(p.get('slug') or '') for p in load_posts(project)}, 'pages': {str(p.get('slug') or '') for p in load_pages(project)}}
    existing_all = content_slug_set(project)
    seen_by_kind = {'posts': set(), 'pages': set()}
    seen_all: set[str] = set()
    rows: list[dict[str, Any]] = []
    conflicts: list[dict[str, Any]] = []
    tag_names: dict[str, str] = {}
    external_media = 0
    missing_media = missing_local_media
    media_affected_items = 0
    local_media_refs = 0
    internal_links = 0
    unsupported_cards = 0
    import_progress(progress, 'preview', _('Building Ghost preview …'), 0, len(records))
    preview_step = max(1, len(records) // 120) if records else 1
    for record_index, record in enumerate(records, 1):
        if record_index == 1 or record_index == len(records) or record_index % preview_step == 0:
            import_progress(progress, 'preview', _('Checking Ghost posts and pages for the preview …'), record_index, len(records), str(record.get('title') or ''))
        item_kind = record['item_kind']
        slug = record['slug']
        reasons: list[str] = []
        if slug in existing_all:
            reasons.append(_('Slug already exists'))
        if slug in seen_all:
            reasons.append(_('Slug appears multiple times in the import'))
        seen_by_kind[item_kind].add(slug)
        seen_all.add(slug)
        conflict = bool(reasons)
        reserved = set(existing_all) | set(seen_all)
        body, stats = ghost_content_to_markdown(record, media_map=media_map, link_map=link_map)
        ghost_featured_image_note(record, stats)
        media_affected_items += 1 if int(stats.get('external_media') or 0) + int(stats.get('missing_media') or 0) else 0
        row = {'file': record['file'], 'item_kind': item_kind, 'item_label': record['item_label'], 'title': record['title'], 'slug': slug, 'status': record['status'], 'conflict': conflict, 'reason': '; '.join(reasons), 'suggested_slug': unique_slug_for_import(reserved, slug) if conflict else '', 'source_format': 'ghost', 'ghost_id': record.get('ghost_id', ''), 'ghost_status': record.get('status_raw', '')}
        rows.append(row)
        if conflict:
            conflicts.append(row)
        for tag in record.get('tags') or []:
            tag_slug = slugify(tag)
            if tag_slug:
                tag_names[tag_slug] = tag
        external_media += int(stats.get('external_media') or 0)
        missing_media += int(stats.get('missing_media') or 0)
        local_media_refs += int(stats.get('local_media') or 0)
        internal_links += int(stats.get('internal_links') or 0)
        unsupported_cards += int(stats.get('unsupported_cards') or 0)
    tags_new, tags_reuse = count_import_tags(project, ((name, slug) for slug, name in tag_names.items()))
    ignored_types = meta.get('ignored_types') or {}
    ignored_count = len(meta.get('ignored_files') or []) + sum((int(v) for v in ignored_types.values()))
    post_rows = [r for r in rows if r.get('item_kind') == 'posts']
    page_rows = [r for r in rows if r.get('item_kind') == 'pages']
    from .foreign_forms import address_changes, address_changes_notes, restricted_entries_notes, unreadable_dates_note
    unreadable = [str(record.get('title') or record.get('slug') or '') for record in records if record.get('date_unreadable')]
    imported_notes = [_('Imported are posts, pages, titles, slugs, dates, statuses, tags and the readable content.'), _('Ghost tags are imported into the Werkstatt tag management or reused.'), _('Internal Ghost links are rewritten to Werkstatt URLs where they can be identified unambiguously.')]
    site_config = read_site_config(project)
    changed_addresses = address_changes([(f"/{record.get('source_slug')}/" if record.get('source_slug') else '', ghost_public_url(site_config, record, record['slug']), record.get('status')) for record in records])
    attention_notes = ([unreadable_dates_note(unreadable)] if unreadable else []) + address_changes_notes(changed_addresses) + restricted_entries_notes([str(record.get('title') or record.get('slug') or '') for record in records if record.get('restricted')])
    return {'kind': 'ghost', 'requested_kind': request.get('requested', 'ghost'), 'source': 'ghost', 'kind_label': request.get('label', 'Import Ghost JSON'), 'manifest_type': 'ghost-json', 'archive_file': archive_path.name, 'ghost_source_file': meta.get('source_name', archive_path.name), 'ghost_version': meta.get('ghost_version', ''), 'items': rows, 'conflicts': conflicts, 'media': media_rows, 'ignored_files': list(meta.get('ignored_files') or [])[:200], 'ignored_types': ignored_types, 'address_changes': changed_addresses, 'migration_notes_imported': imported_notes, 'migration_notes_attention': attention_notes, 'migration_notes': attention_notes + [imported_notes[0], imported_notes[1], _('Ghost media are not imported automatically from JSON or ZIP files.'), _('External Ghost media are not downloaded; missing images are marked as a note in the content.'), imported_notes[2], _('Ghost themes, members, newsletter features, comments, integrations and Ghost-specific settings are not imported.')], 'summary': {'items': len(rows), 'posts': len(post_rows), 'pages': len(page_rows), 'new': len(rows) - len(conflicts), 'conflicts': len(conflicts), 'media': len(media_rows), 'media_new': len([m for m in media_rows if m['state'] == 'new']), 'media_reuse': len([m for m in media_rows if m['state'] == 'reuse']), 'media_conflicts': len([m for m in media_rows if m['state'] == 'rename']), 'local_media': local_media_refs, 'tags_new': tags_new, 'tags_reuse': tags_reuse, 'ignored': ignored_count, 'external_media': external_media, 'missing_media': missing_media, 'media_affected_items': media_affected_items, 'internal_links': internal_links, 'unsupported_cards': unsupported_cards, 'unsupported_types': sum((int(v) for v in ignored_types.values()))}}

def apply_ghost_import(project: Path | str, token: str, preview: dict[str, Any], archive_path: Path, conflict_strategy: str, conflict_map: dict[str, Any] | None, progress: Any=None, backup: dict[str, Any] | None=None) -> dict[str, Any]:
    from .application import merge_import_tags, refuse_import_route_conflicts, unique_slug_for_import
    from .archive_io import atomic_write_text, import_progress
    from .archives import create_backup
    from .config import project_path, read_site_config
    from .content import content_slug_set, load_pages, load_posts
    from .diagnostics import security_now
    from .domain import now_timestamp, serialize_frontmatter, slugify
    from .i18n import _
    from .import_project import validate_project_import_conflict_plan
    from .import_storage import finish_import
    project = project_path(project)
    import_progress(progress, 'validate', _('Checking conflict resolution …'))
    manual_slugs = validate_project_import_conflict_plan(project, preview, conflict_strategy, conflict_map)
    import_progress(progress, 'backup', _('Creating safety backup …'))
    backup = backup or create_backup(project, 'before_ghost_import')
    records, meta = ghost_records_from_archive(archive_path, progress=progress)
    records_by_file = {str(record.get('file') or ''): record for record in records}
    rows_by_file = {str(row.get('file') or ''): row for row in preview.get('items') or [] if isinstance(row, dict)}
    existing_by_kind = {'posts': {str(p.get('slug') or '') for p in load_posts(project)}, 'pages': {str(p.get('slug') or '') for p in load_pages(project)}}
    existing_all = content_slug_set(project)
    target_folder_by_kind = {'posts': project / 'content', 'pages': project / 'pages'}
    for folder_path in target_folder_by_kind.values():
        folder_path.mkdir(parents=True, exist_ok=True)
    imported = posts_imported = pages_imported = skipped = renamed = auto_renamed = manual_renamed = 0
    external_media = missing_media = local_media_refs = internal_links = unsupported_cards = media_affected_items = 0
    media_new = media_reused = media_renamed = 0
    final_slugs: dict[str, str] = {}
    tag_names: dict[str, str] = {}
    rows_to_import: list[tuple[str, dict[str, Any], dict[str, Any], str]] = []
    skipped_conflicts: list[dict[str, Any]] = []
    renamed_slugs: list[dict[str, Any]] = []
    import_progress(progress, 'plan', _('Preparing import plan …'), 0, len(rows_by_file))
    plan_step = max(1, len(rows_by_file) // 80) if rows_by_file else 1
    for plan_index, (file_key, row) in enumerate(rows_by_file.items(), 1):
        if plan_index == 1 or plan_index == len(rows_by_file) or plan_index % plan_step == 0:
            import_progress(progress, 'plan', _('Preparing conflicts and target slugs …'), plan_index, len(rows_by_file))
        record = records_by_file.get(file_key)
        if not record:
            continue
        item_kind = str(record.get('item_kind') or 'posts')
        slug = str(record.get('slug') or '')
        conflict = bool(row.get('conflict')) or slug in existing_all
        if conflict:
            if conflict_strategy == 'skip':
                skipped += 1
                skipped_conflicts.append({'title': record.get('title') or slug, 'slug': slug, 'file': file_key, 'item_kind': item_kind, 'item_label': row.get('item_label') or record.get('item_label') or 'Content', 'reason': row.get('reason') or _('Slug conflict')})
                final_slugs[file_key] = slug
                continue
            if conflict_strategy == 'manual':
                new_slug = manual_slugs.get(file_key)
                if not new_slug:
                    raise ValueError(_('Manual conflict resolution incomplete.'))
                if new_slug in existing_all:
                    raise ValueError(_('The manual slug “{slug}” is already taken.').format(slug=new_slug))
                old_slug = slug
                slug = new_slug
                renamed += 1
                manual_renamed += 1
                renamed_slugs.append({'title': record.get('title') or old_slug, 'old_slug': old_slug, 'new_slug': slug, 'file': file_key, 'item_kind': item_kind, 'method': 'manual'})
            else:
                old_slug = slug
                slug = unique_slug_for_import(existing_all, slug)
                renamed += 1
                auto_renamed += 1
                renamed_slugs.append({'title': record.get('title') or old_slug, 'old_slug': old_slug, 'new_slug': slug, 'file': file_key, 'item_kind': item_kind, 'method': 'auto'})
        existing_all.add(slug)
        final_slugs[file_key] = slug
        rows_to_import.append((file_key, row, record, slug))
    media_map: dict[str, str] = {}
    link_map = build_ghost_link_map(records, final_slugs=final_slugs, config=read_site_config(project))
    import_progress(progress, 'write', _('Writing posts and pages …'), 0, len(rows_to_import))
    write_step = max(1, len(rows_to_import) // 80) if rows_to_import else 1
    for write_index, (file_key, row, record, slug) in enumerate(rows_to_import, 1):
        if write_index == 1 or write_index == len(rows_to_import) or write_index % write_step == 0:
            import_progress(progress, 'write', _('Writing posts and pages …'), write_index, len(rows_to_import), str(record.get('title') or slug))
        item_kind = str(record.get('item_kind') or 'posts')
        body, stats = ghost_content_to_markdown(record, media_map=media_map, link_map=link_map)
        meta_out: dict[str, Any] = {'title': record.get('title') or slug.replace('-', ' ').title(), 'date': record.get('date') or now_timestamp(), 'modified': record.get('modified') or record.get('date') or now_timestamp(), 'status': 'entwurf', 'source_status': record.get('status') or 'entwurf', 'import_source': 'ghost', 'needs_review': 'yes', 'slug': slug}
        if item_kind == 'posts' and record.get('tags'):
            meta_out['tags'] = record.get('tags')
            for tag in record.get('tags') or []:
                tag_slug = slugify(tag)
                if tag_slug:
                    tag_names[tag_slug] = str(tag)
        if record.get('summary'):
            meta_out['summary'] = record.get('summary')
        # Ghost keeps the title and description for search engines beside the post (posts_meta); they stayed behind (FT-21).
        meta_out.update({key: without_unstorable_controls(str(record[source])) for key, source in (('seo_title', 'meta_title'), ('meta_description', 'meta_description')) if record.get(source)})
        caption = ghost_cover_caption(record, link_map)
        if caption:
            meta_out['featured_image_caption'] = caption
        body = str(body or '').strip() or '_' + _('Content imported from Ghost without readable text.') + '_'
        featured_note = ghost_featured_image_note(record, stats)
        body = f'{featured_note}\n\n{body}' if featured_note else body
        body = without_unstorable_controls(body)
        media_affected_items += 1 if int(stats.get('external_media') or 0) + int(stats.get('missing_media') or 0) else 0
        target = target_folder_by_kind[item_kind] / f'{slug}.md'
        atomic_write_text(target, serialize_frontmatter(meta_out, body))
        imported += 1
        if item_kind == 'posts':
            posts_imported += 1
        else:
            pages_imported += 1
        external_media += int(stats.get('external_media') or 0)
        missing_media += int(stats.get('missing_media') or 0)
        local_media_refs += int(stats.get('local_media') or 0)
        internal_links += int(stats.get('internal_links') or 0)
        unsupported_cards += int(stats.get('unsupported_cards') or 0)
    tags_added, tags_reused = merge_import_tags(project, [{'name': name, 'slug': slug, 'description': ''} for slug, name in tag_names.items()])
    ignored_types = preview.get('ignored_types') or {}
    ignored_count = len(preview.get('ignored_files') or []) + sum((int(v) for v in ignored_types.values()))
    refuse_import_route_conflicts(project, backup)
    report = {'ok': True, 'kind': 'ghost_import', 'import_kind': 'ghost', 'applied_at': security_now(), 'source': archive_path.name, 'source_file': preview.get('archive_file', ''), 'ghost_source_file': meta.get('source_name', archive_path.name), 'created_at': now_timestamp(), 'conflict_strategy': conflict_strategy, 'safety_backup': backup.get('file', ''), 'backup_before_import': backup.get('file'), 'counts': {'imported': imported, 'posts_imported': posts_imported, 'pages_imported': pages_imported, 'skipped': skipped, 'renamed': renamed, 'auto_renamed': auto_renamed, 'manual_renamed': manual_renamed, 'media_new': media_new, 'media_reused': media_reused, 'media_renamed': media_renamed, 'tags_added': tags_added, 'tags_reused': tags_reused, 'preview_conflicts': len(preview.get('conflicts') or []), 'ignored': ignored_count, 'external_media': external_media, 'missing_media': missing_media + int(preview.get('summary', {}).get('wordpress_missing_uploads') or 0), 'media_affected_items': media_affected_items, 'local_media': local_media_refs, 'internal_links': internal_links, 'unsupported_cards': unsupported_cards, 'unsupported_types': sum((int(v) for v in ignored_types.values()))}, 'message': _('Ghost import finished. A safety backup was created automatically beforehand. Themes, members, newsletter features and Ghost settings were not imported.'), 'source_format': 'ghost', 'skipped_conflicts': skipped_conflicts[:500], 'renamed_slugs': renamed_slugs[:500], 'migration_notes': preview.get('migration_notes') or []}
    return finish_import(project, token, report, 'werkstatt-ghost-import')
