# SPDX-License-Identifier: AGPL-3.0-only
# Werkstatt – © 2026 Jools – https://kjojo.de
# GNU AGPL v3 with additional terms under section 7, see LICENSE
"""Markdown and Werkstatt archive import analysis."""

from __future__ import annotations


import re


from pathlib import Path
from typing import Any
from urllib.parse import unquote

from .html_reading import html_unescape
from .domain import url_parts

def is_markdown_import_file(name: str) -> bool:
    from .defaults import MARKDOWN_IMPORT_EXTENSIONS
    from .import_storage import is_ignored_import_member
    return Path(name).suffix.lower() in MARKDOWN_IMPORT_EXTENSIONS and (not is_ignored_import_member(name))

def _first_heading(lines: list[str]) -> tuple[int, str]:
    """Line number and text of the first main heading; a # in code is none.

    Code is what the website's renderer treats as code: fences of three or
    more backticks or tildes, closed only by a fence of the same mark and at
    least the same length. The
    earlier scanner knew only a toggle on three backticks, so a comment line
    in a tilde fence became the title and vanished from the code (W04). An
    HTML comment is read as the website reads it (mask_comments): a heading
    inside it became title and address of the page (G3-5), and one after it
    on the line it closes is none (G3G-1). Indented lines are no code on the
    website, so an indented heading is a heading here too (B-2)."""
    from .markdown import _closes_code_fence, _code_fence
    from .markdown_figures import comment_free_lines, split_heading_id
    code_mark = ''
    for index, line in enumerate(comment_free_lines('\n'.join(lines))):
        fence = _code_fence(line)
        if code_mark or fence:
            code_mark = '' if code_mark and _closes_code_fence(fence, code_mark) else code_mark or fence[1]
            continue
        # The website knows no indented code: "    # Titel" is a heading there (B-2).
        m = re.match('^[ \\t]*#\\s+(.+?)\\s*$', line.rstrip())
        if m:
            return (index, ' '.join(split_heading_id(m.group(1).strip())[0].replace('\x1a', ' ').split()))
    return (-1, '')

def markdown_title_from(meta: dict[str, str], body: str, name: str) -> str:
    title = str(meta.get('title') or '').strip()
    if title:
        return title
    return _heading_shown(_first_heading((body or '').split('\n'))[1]) or Path(name).stem.replace('-', ' ').replace('_', ' ').title()

def _heading_shown(heading: str) -> str:
    """A heading as the website shows it: a title is text, and "# Ausflug ins
    **Grüne**" put its asterisks into the title, the <h1> and the <title> (WN-02).
    Read from the website's own rendering: code and links give their text, an
    escape its character, a picture alone its alt text."""
    if not heading:
        return ''
    from .markdown import markdown_visible_words
    return ' '.join(markdown_visible_words('# ' + heading))

def markdown_title_id(meta: dict[str, str], body: str) -> str:
    """The id written behind the heading that becomes the title, or ''."""
    from .markdown_figures import split_heading_id
    from .markdown_figures import comment_free_lines
    index = -1 if str(meta.get('title') or '').strip() else _first_heading((body or '').split('\n'))[0]
    return split_heading_id(comment_free_lines(body)[index].strip().lstrip('#').strip())[1] if index >= 0 else ''

def markdown_body_without_title(meta: dict[str, str], body: str) -> str:
    """The text without the heading that became the title: the page shows the
    title itself, and with it there stood two equal main headings (HB-19)."""
    if str(meta.get('title') or '').strip():
        return body
    from .markdown_figures import checked_comments
    lines = (body or '').split('\n')
    index = _first_heading(lines)[0]
    if index < 0:
        return body
    # What of the title's line belongs to a comment stays: taken with the
    # heading, the comment's opening or closing went, and it showed what it
    # held (RN-01, NN-06).
    kept = ''.join(char for char, mark in zip(lines[index], checked_comments(body).split('\n')[index]) if mark == '\x1a')
    return '\n'.join(lines[:index] + ([kept] if kept else []) + lines[index + 1:]).strip('\n')

def markdown_tag_text(meta: dict[str, str]) -> str:
    """The tag field the import takes: tags:, else tag:."""
    return meta.get('tags') or meta.get('tag') or ''


def markdown_tags_from_meta(meta: dict[str, str]) -> list[str]:
    """The tags as the entry keeps them (join_tag_values makes a line break a space): taken as read, the
    registry got "A\\nB" beside the post's "A B" - two tags, two addresses (P-01)."""
    from .content import parse_tags
    from .domain import join_tag_values
    return parse_tags(join_tag_values(markdown_tag_text(meta)))
# An <img> or an <a> typed as HTML begins here.
_HTML_REFERENCE_START_RE = re.compile('<(img|a)(?=[\\s/])', re.IGNORECASE)

def _html_references(text: str) -> list[tuple[int, int, bool, str, int]]:
    """Every <img> and every <a>…</a> typed as HTML, in the order of the
    text: where it starts and ends, whether it is an <img>, the text of its
    attributes and where its tag ends.

    The text is read from its start, tag by tag. A tag is read as a browser
    reads it: a ">" inside a quoted value does not end it - taken for the
    end, it cut title="a > b" in two and left the rest of the tag on the
    page (TP-14) - and what stands inside a tag begins no tag of its own: a
    search from an address back to the last beginnings of an element took
    the "<img" in alt="… <img src=x; <img src=y; <img src=z;" for them, and
    the picture stayed unmarked (TP-18). An <a>…</a> is the one the renderer
    makes a link of, found with its pattern. Every step is bounded: patterns
    that searched from each "<a" to the end of the text took minutes for a
    large imported file under the held build lock (TP-10)."""
    from .html_reading import TAG_END_RE
    from .markdown import LEGACY_ANCHOR_RE
    elements: list[tuple[int, int, bool, str, int]] = []
    at = links_from = 0
    while True:
        found = _HTML_REFERENCE_START_RE.search(text, at)
        if not found:
            return elements
        at = found.end()
        if found.group(1).lower() == 'img':
            tag = TAG_END_RE.match(text, at, at + 8200) if text.find('>', at, at + 8200) >= 0 else None
            if tag:
                elements.append((found.start(), tag.end(), True, tag.group(1), tag.end()))
                at = tag.end()
        elif found.start() >= links_from:
            link = LEGACY_ANCHOR_RE.match(text, found.start())
            tag = TAG_END_RE.match(f'{link.group(1)}>{link.group(2)}') if link else None
            if link and tag:
                at, links_from = (link.start(1) + tag.end(), link.end())
                elements.append((link.start(), link.end(), False, tag.group(1), at))

def _html_reference(text: str, elements: list[tuple[int, int, bool, str, int]], starts: list[int], start: int, end: int) -> tuple[int, int, bool, str, int] | None:
    """The element of _html_references in whose tag the address from
    ``start`` to ``end`` stands as its src or href. Names are read whole,
    the first of a name counts: data-src is no src (TP-8)."""
    from bisect import bisect_right
    from .html_reading import html_attributes
    index = bisect_right(starts, start) - 1
    if index < 0 or end >= elements[index][4]:
        return None
    first = next((value for name, value in html_attributes(elements[index][3]) if name == ('src' if elements[index][2] else 'href')), None)
    return elements[index] if first == text[start:end] else None

def _relative_markdown_media_target(target: Any, *, image: bool=False) -> tuple[bool, str]:
    from .archives import SAFE_PUBLIC_DOWNLOAD_EXTENSIONS, SAFE_PUBLIC_IMAGE_EXTENSIONS
    from .defaults import MARKDOWN_MEDIA_DIRS
    raw = html_unescape(str(target or '').strip()).strip('<>')
    if not raw or raw.startswith(('/', '#', '?', '//')) or re.match('^[a-z][a-z0-9+.-]*:', raw, re.IGNORECASE):
        return (False, '')
    parsed = url_parts(raw)
    path_text = unquote(parsed.path or '').replace('\\', '/')
    if not path_text:
        return (False, '')
    suffix = Path(path_text).suffix.lower()
    parts = {part.lower() for part in Path(path_text).parts}
    looks_media = image or suffix in SAFE_PUBLIC_IMAGE_EXTENSIONS | SAFE_PUBLIC_DOWNLOAD_EXTENSIONS or bool(parts & MARKDOWN_MEDIA_DIRS)
    return (looks_media, Path(path_text).name or path_text)

def _outside_markdown_code(text: str, change: Any, depth: int=0) -> str:
    """Apply change to the text only where Werkstatt renders text, not code.

    Read like markdown_to_html reads it: a line starting with three backticks
    opens or closes a code block, and inline code is a pair of backticks within
    one block. An image shown as an example in code is not a file that the
    import left out; marking it emptied the code block in public (U-06).
    A paragraph and a quote hold their lines together; a heading, a line, a
    list item and each table cell stand alone. Read as one paragraph, a
    backtick in one item and one in the next hid a missing image (GP-U2).
    """
    from .markdown import MARKDOWN_CODE_SPAN_RE, _closes_code_fence, _code_fence, _looks_like_table_body_row, _table_starts_at
    lines = text.split('\n')
    out: list[str] = []
    block: list[str] = []
    block_kind = ''
    code_mark = ''

    def inline(part: str) -> str:
        pieces: list[str] = []
        done = 0
        for span in MARKDOWN_CODE_SPAN_RE.finditer(part):
            pieces.extend((change(part[done:span.start()]), span.group(0)))
            done = span.end()
        pieces.append(change(part[done:]))
        return ''.join(pieces)

    def flush() -> None:
        if block:
            out.append(inline('\n'.join(block)))
            block.clear()
    i = 0
    while i < len(lines):
        line = lines[i]
        stripped = line.strip()
        kind = ''
        fence = _code_fence(line)
        if code_mark:
            out.append(line)
            if _closes_code_fence(fence, code_mark):
                code_mark = ''
        elif fence:
            flush()
            code_mark = fence[1]
            out.append(line)
        elif not stripped:
            flush()
            out.append(line)
        elif _table_starts_at(lines, i):
            flush()
            out.extend(('|'.join(map(inline, re.split('(?<!\\\\)\\|', line))), lines[i + 1]))
            i += 2
            while i < len(lines) and _looks_like_table_body_row(lines[i]):
                out.append('|'.join(map(inline, re.split('(?<!\\\\)\\|', lines[i]))))
                i += 1
            continue
        elif re.match('^([-*_])(?:[ \\t]*\\1){2,}$', stripped) or re.match('^(#{1,6})\\s+(.+)$', stripped) or re.match('^[-*+]\\s+(.+)$', stripped) or re.match('^\\d+[.)]\\s+(.+)$', stripped):
            flush()
            out.append(inline(line))
        else:
            if stripped.startswith('>'):
                # A quote is read like a text of its own: it can hold code.
                end = i
                contents: list[str] = []
                heads: list[str] = []
                while end < len(lines) and lines[end].strip().startswith('>'):
                    content = lines[end].strip()[1:]
                    skip = 1 if content.startswith(' ') else 0
                    contents.append(content[skip:])
                    heads.append(lines[end][:len(lines[end]) - len(lines[end].lstrip()) + 1 + skip])
                    end += 1
                flush()
                block_kind = ''
                if any(content.strip() for content in contents):
                    inner = _outside_markdown_code('\n'.join(contents), change, depth + 1) if depth < 16 else inline('\n'.join(contents))
                    # A note that ran across lines takes a line with it.
                    out.extend(heads[min(index, len(heads) - 1)] + content for index, content in enumerate(inner.split('\n')))
                else:
                    out.extend(lines[i:end])
                i = end
                continue
            kind = 'paragraph'
            if kind != block_kind:
                flush()
            block.append(line)
        block_kind = kind
        i += 1
    flush()
    return '\n'.join(out)

def markdown_code_at(text: Any, body: Any=None) -> Any:
    """A test for a position of ``text``: does Werkstatt show it as code?

    An import that gave a page or a file a new address wrote that address
    into code blocks and inline code as well. Code is text, an example of a
    link is no link (TP-1). Read with _outside_markdown_code, as the page is
    built. With ``body`` the text is a written file that ends with this body:
    only the body is Markdown, the lines above it are fields."""
    source = str(text or '')
    start = 0
    if body is not None:
        tail = str(body).strip('\n')
        start = len(source) - len(tail) - 1 if tail and source.endswith(tail + '\n') else len(source)
    part = source[start:]
    mark = next((char for char in '\x01\x02\x03\x04' if char not in part), '')
    shown = _outside_markdown_code(part, lambda piece: re.sub('[^\n]', mark, piece)) if mark and part else part
    if not mark or len(shown) != len(part):
        return lambda position: False
    return lambda position: position >= start and shown[position - start] not in (mark, '\n')

def link_imported_markdown_documents(body: str, source_name: str, urls: dict[str, str], title_ids: dict[str, str] | None=None) -> tuple[str, int]:
    """Links to Markdown files of the same archive, pointed at the address
    each one got in the import; relative to the folder of ``source_name``,
    with the fragment kept. Without this mark_unimported_markdown_media took
    them for files not imported (N8-7); a file not taken over keeps its mark.
    The heading that became a title is shown by the page without its id: a
    link to that id goes to the page, and inside the page to its top.
    A link is what the page shows as one (rendered_text.shown_places): one
    whose text holds brackets or a picture is found, one behind a backslash
    or in a comment is none (TP-8)."""
    import posixpath
    from .rendered_text import with_addresses
    folder = posixpath.dirname(source_name)

    def address(raw: str) -> str | None:
        if raw.startswith('#') and len(raw) > 1 and unquote(raw[1:]) == (title_ids or {}).get(source_name):
            return '#top'
        if not raw or raw.startswith(('/', '#', '?', '//')) or re.match('^[a-z][a-z0-9+.-]*:', raw, re.IGNORECASE):
            return None
        path, mark, fragment = raw.partition('#')
        name = posixpath.normpath(posixpath.join(folder, unquote(path.split('?', 1)[0]).replace('\\', '/')))
        if name not in urls:
            return None
        return urls[name] + ('' if fragment and unquote(fragment) == (title_ids or {}).get(name) else mark + fragment)
    # A picture named after a Markdown file is no link to it.
    return with_addresses(str(body or ''), address, images=False)

def _markdown_reference(text: str, at: int, partners: dict[int, int]) -> tuple[int, int] | None:
    """Start and end of the Markdown link or image whose address starts at
    ``at``: from the bracket that opens its text, or the "!" of an image, to
    the parenthesis that closes its target, a title included."""
    from .markdown import _markdown_character_is_escaped, _markdown_target_end
    from .markdown_figures import target_end_after_title
    close = text.rfind('](', 0, at)
    depth = 0
    start = -1
    for index in range(close - 1, max(-1, close - 1002), -1):
        if text[index] not in '[]' or _markdown_character_is_escaped(text, index):
            continue
        if text[index] == ']':
            depth += 1
        elif depth:
            depth -= 1
        else:
            start = index
            break
    end = target_end_after_title(text, close + 2, _markdown_target_end(text, close + 2, partners), partners) if close >= 0 else -1
    if start < 0 or end < 0:
        return None
    if start and text[start - 1] == '!' and not _markdown_character_is_escaped(text, start - 1):
        start -= 1
    return (start, end + 1)

def _reference_note(image: bool, label: str, alt: str='', title: str='') -> str:
    """The note for a picture or a file the import left out. What the
    reference said besides its address stays in it: the alt text and the
    caption of a picture, the title of a link. They were gone from the
    project without a trace (TP-13). The parts stand as text, with a dot
    between them (markdown_figures.note_text)."""
    from .i18n import _
    from .markdown_figures import NOTE_PART_SEPARATOR, note_text
    label, alt, title = (note_text(value) for value in (label, alt, title))
    parts = [(_('Image not imported: {label}') if image else _('File not imported: {label}')).format(label=label)]
    if image and alt and alt.casefold() not in {label.casefold(), Path(label).stem.casefold()}:
        parts.append(_('Alt text: {text}').format(text=alt))
    if title:
        parts.append((_('Caption: {caption}') if image else _('Title: {text}')).format(caption=title, text=title))
    return '[' + NOTE_PART_SEPARATOR.join(parts) + ']'

def mark_unimported_markdown_media(body: str) -> tuple[str, int]:
    """Mark relative image and download references from Markdown-ZIP imports.

    Markdown-ZIP imports do not carry over media files. Relative Markdown and
    HTML references to images/downloads would inevitably break after the import.
    Absolute local paths (/images/...) and external URLs stay unchanged, and so
    do examples in code.
    A reference is what the page shows (rendered_text.shown_places): a link
    or an image, also one whose text holds brackets or a picture, and an
    <img> typed as HTML, which the page shows as text. A link behind a
    backslash and a comment are none and stay as they were written (TP-8).
    Nothing the reference said is lost (TP-13): the alt text and the caption
    of a picture stand in its note, and the text of a link to a file stays
    where it stood, as text in front of the note.
    """
    from .html_reading import attribute_unescape, quoted_attributes
    from .markdown import _parenthesis_partners, _parse_markdown_target
    from .rendered_text import shown_places
    import html
    text = str(body or '')
    places = shown_places(text)
    if not places:
        return (text, 0)
    partners = _parenthesis_partners(text)
    elements = _html_references(text)
    starts = [element[0] for element in elements]
    # Each reference: where it starts and ends, its note, and the part of it that stays as text.
    notes: list[tuple[int, int, str, tuple[int, int]]] = []
    for start, end, address, in_tag, shown in places:
        if in_tag:
            # The <img> is text on the page, the <a> is a link. Of two src of one <img> the first counts.
            element = _html_reference(text, elements, starts, start, end)
            if element is None or element[2] != (shown == 'text') or (notes and notes[-1][:2] == element[:2]):
                continue
            span, image, opened = (element[:2], element[2], element[4])
            attrs = quoted_attributes(element[3])
            alt, title = (attribute_unescape(attrs.get('alt', '')), attribute_unescape(attrs.get('title', '')))
            keep = (opened, opened) if image else (opened, text.rindex('<', opened, span[1]))
        else:
            span = _markdown_reference(text, start, partners) if shown != 'text' else None
            if span is None:
                continue
            image = shown == 'image' and text[span[0]] == '!'
            close = text.rfind('](', 0, start)
            title = _parse_markdown_target(html.escape(text[close + 2:span[1] - 1], quote=False))[1]
            alt = text[span[0] + 2:close] if image else ''
            keep = (close, close) if image else (span[0] + 1, close)
        valid, label = _relative_markdown_media_target(address, image=image)
        if valid:
            notes.append((span[0], span[1], _reference_note(image, label, alt, title), keep))
    notes.sort(key=lambda item: (item[0], -item[1]))

    def written(index: int) -> tuple[str, int]:
        """The reference at ``index`` as it is written - the text it keeps, with the references in it, then its note - and the index behind them."""
        start, end, note, (first, last) = notes[index]
        parts: list[str] = []
        done = first
        index += 1
        while index < len(notes) and notes[index][0] < end:
            inner, at = (notes[index], index)
            piece, index = written(index)
            if first <= inner[0] and inner[1] <= last:
                parts.extend((text[done:inner[0]], piece))
                done = inner[1]
        parts.append(text[done:last])
        kept = ''.join(parts).strip()
        return ((kept + ' ' if kept else '') + note, index)
    out: list[str] = []
    done = index = 0
    while index < len(notes):
        start, end = notes[index][:2]
        piece, index = written(index)
        out.extend((text[done:start], piece))
        done = end
    out.append(text[done:])
    return (''.join(out), len(notes))

def analyze_werkstatt_import_archive(project: Path | str, archive_path: Path, kind: str, request: dict[str, str] | None=None) -> dict[str, Any]:
    from .archive_io import _safe_zip, archive_entry
    from .import_project import _preview_conflict
    from .config import project_path, read_site_config, strict_json_loads
    from .content import content_slug_set
    from .domain import import_slug, slugify
    from .foreign_forms import dates_unreadable, kept_date_notes
    from .i18n import _
    from .import_storage import IMPORT_KIND_INFO, analyze_werkstatt_archive_media, archive_media_refs, import_item_files, media_rows_for_refs, validate_werkstatt_import_archive
    from .import_storage import count_import_tags
    project = project_path(project)
    info = IMPORT_KIND_INFO.get(kind)
    if not info:
        raise ValueError(_('Unknown import type.'))
    request = request or {'requested': kind, 'source': 'werkstatt', 'label': info['label']}
    existing_slugs, config = content_slug_set(project), read_site_config(project)
    rows: list[dict[str, Any]] = []
    conflicts: list[dict[str, Any]] = []
    media_rows: list[dict[str, Any]] = []
    media_conflicts = 0
    media_reuse = 0
    tags_new = 0
    tags_reuse = 0
    with _safe_zip(archive_path) as zf:
        manifest = validate_werkstatt_import_archive(zf, kind)
        archive_type = str(manifest.get('type') or '')
        unreadable_files: list[str] = []
        unreadable_modified: list[str] = []
        item_names = import_item_files(zf, kind)
        seen_import_slugs: set[str] = set()
        for name in item_names:
            meta, body = archive_entry(zf, name, kind == 'posts')
            if dates_unreadable(meta.get('date')):
                unreadable_files.append(name)
            if dates_unreadable(meta.get('modified')):
                unreadable_modified.append(name)
            title = meta.get('title') or Path(name).stem.replace('-', ' ').title()
            slug = import_slug(meta.get('slug') or Path(name).stem or title)
            reasons: list[str] = []
            if slug in existing_slugs:
                reasons.append(_('Slug already exists'))
            if slug in seen_import_slugs:
                reasons.append(_('Slug appears multiple times in the import'))
            seen_import_slugs.add(slug)
            # A system path its address takes is a conflict, as the import judges it (T-02).
            judged = _preview_conflict(config, reasons, set(existing_slugs) | seen_import_slugs, kind, {**meta, 'status': str(meta.get('status') or 'entwurf').strip().lower()}, slug)
            row = {'file': name, 'item_kind': kind, 'item_label': 'Post' if kind == 'posts' else 'Page', 'title': title, 'slug': slug, 'status': meta.get('status', ''), **judged}
            rows.append(row)
            if judged['conflict']:
                conflicts.append(row)
        media_rows = analyze_werkstatt_archive_media(project, zf)
        if kind in {'posts', 'pages'}:
            # The preview promises the media the import then brings along: those
            # the entries name (U-07), not every file in the archive.
            media_rows = media_rows_for_refs(media_rows, archive_media_refs((zf.read(name).decode('utf-8') for name in item_names), config.get('base_url'), manifest))
        media_conflicts = len([m for m in media_rows if m.get('state') == 'rename'])
        media_reuse = len([m for m in media_rows if m.get('state') == 'reuse'])
        try:
            imported_tags_raw = strict_json_loads(zf.read('tags.json').decode('utf-8'))
        except Exception:
            imported_tags_raw = []
        imported_tags = imported_tags_raw if isinstance(imported_tags_raw, list) else imported_tags_raw.get('tags', []) if isinstance(imported_tags_raw, dict) else []
        if kind == 'posts' and isinstance(imported_tags, list):
            tags_new, tags_reuse = count_import_tags(project, ((tag.get('name'), str(tag.get('slug') or slugify(tag.get('name') or '')).strip()) for tag in imported_tags if isinstance(tag, dict)))
        return {'migration_notes': kept_date_notes(unreadable_files if kind == 'posts' else [], unreadable_files if kind == 'pages' else [], unreadable_modified), 'kind': kind, 'requested_kind': request.get('requested', kind), 'source': request.get('source', 'werkstatt'), 'kind_label': request.get('label', info['label']), 'manifest_type': archive_type, 'archive_file': archive_path.name, 'items': rows, 'conflicts': conflicts, 'media': media_rows, 'summary': {'items': len(rows), 'posts': len(rows) if kind == 'posts' else 0, 'pages': len(rows) if kind == 'pages' else 0, 'new': len(rows) - len(conflicts), 'conflicts': len(conflicts), 'media': len(media_rows), 'media_new': len([m for m in media_rows if m['state'] == 'new']), 'media_reuse': media_reuse, 'media_conflicts': media_conflicts, 'tags_new': tags_new, 'tags_reuse': tags_reuse}}

def analyze_markdown_import_archive(project: Path | str, archive_path: Path, kind: str, request: dict[str, str]) -> dict[str, Any]:
    from .application import unique_slug_for_import
    from .archive_io import _safe_zip, _zip_text_member_size_ok
    from .config import project_path, strict_json_loads
    from .content import content_slug_set
    from .domain import import_slug, parse_frontmatter, slugify
    from .foreign_forms import dates_unreadable, foreign_head, markdown_import_date_notes
    from .i18n import _
    from .import_storage import IMPORT_KIND_INFO, safe_plain_import_infos
    from .import_storage import count_import_tags
    project = project_path(project)
    info = IMPORT_KIND_INFO.get(kind)
    if not info:
        raise ValueError(_('Unknown import type.'))
    existing_slugs = content_slug_set(project)
    rows: list[dict[str, Any]] = []
    conflicts: list[dict[str, Any]] = []
    media_rows: list[dict[str, Any]] = []
    ignored_files: list[str] = []
    tags_new = 0
    tags_reuse = 0
    with _safe_zip(archive_path) as zf:
        infos = safe_plain_import_infos(zf)
        names = [info.filename for info in infos]
        if 'manifest.json' in names:
            try:
                _zip_text_member_size_ok(zf, 'manifest.json')
                manifest = strict_json_loads(zf.read('manifest.json').decode('utf-8'))
            except Exception:
                manifest = {}
            if not isinstance(manifest, dict):
                manifest = {}
            if manifest.get('format') == 'werkstatt-archive-v1':
                raise ValueError(_('This is a Werkstatt export. Please use the regular posts or pages import for it.'))
        available = set(names)
        markdown_names = sorted([name for name in names if is_markdown_import_file(name)])
        if not markdown_names:
            raise ValueError(_('No Markdown files were found in this ZIP file.'))
        source_media: set[str] = set()
        item_media_refs: dict[str, dict[str, str]] = {}
        seen_import_slugs: set[str] = set()
        markdown_tag_slugs: dict[str, str] = {}
        unreadable_dates: list[str] = []
        unreadable_modified: list[str] = []
        unread_fields: list[str] = []
        left_out_tags: list[str] = []
        for name in markdown_names:
            _zip_text_member_size_ok(zf, name)
            try:
                raw = zf.read(name).decode('utf-8-sig')
            except UnicodeDecodeError as exc:
                raise ValueError(_('The Markdown file “{name}” is not UTF-8 encoded.').format(name=name)) from exc
            # The build refuses Markdown with a null character, so taking such a
            # file over would stop every later build. Refuse the whole archive
            # instead of removing the character silently.
            if '\x00' in raw:
                raise ValueError(_('Text file in the import contains an invalid null byte: {name}').format(name=name))
            meta, body, unread = foreign_head(raw, name)
            unread_fields.extend(f'{name} ({field})' for field in unread if field not in ('tags', 'tag'))
            left_out_tags.extend(f'{name} ({field})' for field in unread if field in ('tags', 'tag'))
            if dates_unreadable(meta.get('date')):
                unreadable_dates.append(name)
            if dates_unreadable(meta.get('modified')):
                unreadable_modified.append(name)
            title = markdown_title_from(meta, body, name)
            slug = import_slug(meta.get('slug') or title or Path(name).stem)
            ref_map: dict[str, str] = {}
            item_media_refs[name] = ref_map
            for tag_name in markdown_tags_from_meta(meta):
                tag_slug = slugify(tag_name)
                if tag_slug:
                    markdown_tag_slugs[tag_slug] = tag_name
            reasons: list[str] = []
            if slug in existing_slugs:
                reasons.append(_('Slug already exists'))
            if slug in seen_import_slugs:
                reasons.append(_('Slug appears multiple times in the import'))
            seen_import_slugs.add(slug)
            conflict = bool(reasons)
            row = {'file': name, 'item_kind': kind, 'item_label': 'Post' if kind == 'posts' else 'Page', 'title': title, 'slug': slug, 'status': 'entwurf' if kind == 'posts' and dates_unreadable(meta.get('date')) else meta.get('status', 'entwurf'), 'conflict': conflict, 'reason': '; '.join(reasons), 'suggested_slug': unique_slug_for_import(set(existing_slugs) | seen_import_slugs, slug) if conflict else '', 'media_refs': ref_map, 'source_format': 'markdown'}
            rows.append(row)
            if conflict:
                conflicts.append(row)
        for row in rows:
            row['media_map'] = {}
        markdown_set = set(markdown_names)
        media_set = set(source_media)
        for name in names:
            if name in markdown_set or name in media_set:
                continue
            if name == 'manifest.json':
                continue
            ignored_files.append(name)
        if kind == 'posts' and markdown_tag_slugs:
            tags_new, tags_reuse = count_import_tags(project, ((name, slug) for slug, name in markdown_tag_slugs.items()))
    notes = markdown_import_date_notes(kind, unreadable_dates, unreadable_modified, unread_fields, left_out_tags)
    return {'kind': kind, 'requested_kind': request.get('requested', kind), 'source': 'markdown', 'migration_notes': notes, 'kind_label': request.get('label', info['label']), 'manifest_type': 'markdown-folder', 'archive_file': archive_path.name, 'items': rows, 'conflicts': conflicts, 'media': media_rows, 'ignored_files': ignored_files[:200], 'summary': {'items': len(rows), 'posts': len(rows) if kind == 'posts' else 0, 'pages': len(rows) if kind == 'pages' else 0, 'new': len(rows) - len(conflicts), 'conflicts': len(conflicts), 'media': len(media_rows), 'media_new': len([m for m in media_rows if m['state'] == 'new']), 'media_reuse': len([m for m in media_rows if m['state'] == 'reuse']), 'media_conflicts': len([m for m in media_rows if m['state'] == 'rename']), 'tags_new': tags_new, 'tags_reuse': tags_reuse, 'ignored': len(ignored_files)}}
