# SPDX-License-Identifier: AGPL-3.0-only
# Werkstatt – © 2026 Jools – https://kjojo.de
# GNU AGPL v3 with additional terms under section 7, see LICENSE
"""WordPress HTML/content conversion and record construction."""

from __future__ import annotations


import copy


import html


import re


import posixpath
import xml.etree.ElementTree as ET
from html.parser import HTMLParser
from pathlib import Path
from typing import Any
from urllib.parse import quote, unquote

from .html_reading import BoundedReferenceFeed, attribute_unescape, html_unescape, storable_attributes
from .domain import safe_urlparse

# Tags that start a new block of text.
_BLOCK_TAGS = {'p', 'div', 'section', 'article', 'figure', 'aside', 'figcaption', 'dl', 'dt', 'dd', 'details', 'summary', 'header', 'footer', 'nav', 'main', 'address'}
# Inside these, a line break of the source is white space. Between them the
# text of the classic editor stands bare: WordPress only adds its <p> and <br>
# when it shows a post, and a blank line in the export is a new paragraph.
_TEXT_BLOCK_TAGS = {'p', 'dt', 'dd', 'figcaption', 'summary', 'address', 'h1', 'h2', 'h3', 'h4', 'h5', 'h6'}
_MAX_NESTING = 64
_INLINE_MARKS = {'strong': '**', 'b': '**', 'em': '*', 'i': '*', 'del': '~~', 's': '~~', 'strike': '~~', 'u': '++', 'ins': '++'}
_CODE_TAGS = {'code', 'kbd', 'samp', 'tt'}
_SUPERSCRIPTS = str.maketrans('0123456789+-=()ni', '⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻⁼⁽⁾ⁿⁱ')
_SUBSCRIPTS = str.maketrans('0123456789+-=()', '₀₁₂₃₄₅₆₇₈₉₊₋₌₍₎')
_SCRIPT_MAPS = {'sup': _SUPERSCRIPTS, 'sub': _SUBSCRIPTS}

def escape_markdown_text(text: str, line_start: bool) -> str:
    """Plain text of an HTML page as Markdown that reads as the same text.

    Only what would otherwise change is escaped: "5 * 3", "snake_case" and
    "C++" stay as they are, so the text remains readable in the editor."""
    text = re.sub('\\\\(?=[!-/:-@\\[-`{-~])', lambda _m: '\\\\', text)
    text = text.replace('`', '\\`')
    text = re.sub('(?<!\\s)\\*|\\*(?!\\s)', lambda _m: '\\*', text)
    text = re.sub('(?<![^\\W_])_|_(?![^\\W_])', lambda _m: '\\_', text)
    text = text.replace('~~', '\\~\\~')
    text = re.sub('(?<![\\w+])\\+\\+(?=[^\\s+])', lambda _m: '\\+\\+', text)
    if '](' in text:
        text = re.sub('\\[(?!WordPress[ -])', lambda _m: '\\[', text)
    text = text.replace('<!--', '\\<!--')
    if line_start:
        # The line under a table head: without its first sign it is no table.
        if re.fullmatch('[ \\t]*\\|?[ \\t]*:?-+:?[ \\t]*(?:\\|[ \\t]*:?-+:?[ \\t]*)*\\|?[ \\t]*', text):
            return '\\' + text
        text = re.sub('^(#{1,6})(?=\\s)', lambda m: '\\' + m.group(1), text)
        text = re.sub('^([-+])(?=\\s|$)', lambda m: '\\' + m.group(1), text)
        text = re.sub('^(\\d{1,9})([.)])(?=\\s)', lambda m: m.group(1) + '\\' + m.group(2), text)
        text = re.sub('^>', lambda _m: '\\>', text)
        text = re.sub('^-(?=(?:\\s*-){2,}\\s*$)', lambda _m: '\\-', text)
    return text


def markdown_target(url: str) -> str:
    """A link or image destination as Markdown can carry it. A closing
    parenthesis without its opening partner ended the destination early at
    the first ")" when the page was rendered, so "https://example.test/a)b"
    became "https://example.test/a" (W06). A backslash before each
    parenthesis keeps the address itself: the renderer reads "\\)" as ")",
    and the page carries the original address, which a signed link needs;
    "%29" was a different address to the server that signed it (G3-4).
    Balanced pairs stay as they are, the renderer understands them. A space
    cannot stand in a Markdown destination and becomes "%20", which names
    the same address."""
    text = str(url or '')
    depth = 0
    balanced = True
    for char in text:
        if char == '(':
            depth += 1
        elif char == ')':
            depth -= 1
            if depth < 0:
                balanced = False
                break
    if not (balanced and depth == 0):
        text = text.replace('(', '\\(').replace(')', '\\)')
    return text.replace(' ', '%20')

# The ids the links of an import point to, in its link map: a heading keeps
# its id as "## Title {#id}" only then, and a Ghost post, whose every heading
# has one, does not fill up with them (N8-6).
ANCHOR_IDS_KEY = '//anchor-ids'
_LINK_ADDRESS_RE = re.compile('href\\s*=\\s*["\\\']([^"\\\']*)["\\\']', re.I)

def linked_anchor_ids(texts: Any) -> str:
    """The fragments the links of these texts name. The "#" is looked for in
    the decoded address: "&#038;" (WordPress's "&") has a "#" only as written,
    "&#35;" is one; a "#" sought in the written text made the import fail (PJ-2)."""
    found: set[str] = set()
    for text in texts:
        for match in _LINK_ADDRESS_RE.finditer(str(text or '')):
            address = attribute_unescape(match.group(1))
            if '#' in address:
                found.add(unquote(address.split('#', 1)[1]))
    return '\n'.join(sorted(found - {''}))

def anchor_id_set(link_map: dict[str, str] | None) -> set[str]:
    return set(str((link_map or {}).get(ANCHOR_IDS_KEY) or '').split('\n')) - {''}

class WordPressHTMLToMarkdown(BoundedReferenceFeed, HTMLParser):
    """Foreign HTML as Markdown that the Werkstatt converter reads back the same.

    Lists, quotes, tables, code and links are built from the inside out: each
    one is collected in a frame and written when it ends, because only then is
    known what it holds. A list item with two paragraphs needs its second one
    indented, a table needs to know its widest row, a code block a fence that
    its content does not contain."""

    # WordPress exports bare text; a page rendered by Ghost does not.
    bare_text_paragraphs = True

    def __init__(self, media_map: dict[str, str] | None=None, link_map: dict[str, str] | None=None):
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self.image_refs: list[str] = []
        self.skip_depth = 0
        self._media_without_address = False
        self.pre_depth = 0
        self._frames: list[dict[str, Any]] = []
        self._inline_stack: list[tuple[str, int]] = []
        self._doubled: list[tuple[str, int]] = []
        self._script_stack: list[tuple[str, int]] = []
        self._text_block = ''
        self._nested_code = 0
        self.media_map = media_map or {}
        self.link_map = link_map or {}
        self.anchor_ids = anchor_id_set(link_map)
        self._heading_id = ''
        self.stats = {'external_media': 0, 'missing_media': 0, 'local_media': 0, 'internal_links': 0}

    def text(self) -> str:
        self.close()
        while self._frames:
            self._close_frame()
        raw = ''.join(self.parts)
        # Whitespace outside preformatted blocks is already normalized while
        # parsing. Collapsing every run here destroyed Markdown indentation and
        # code-block spacing, so preserve the assembled line structure.
        return raw.strip()

    def _floor(self) -> int:
        return self._frames[-1]['start'] if self._frames else 0

    def _at_line_start(self) -> bool:
        floor = self._floor()
        for index in range(len(self.parts) - 1, floor - 1, -1):
            if self.parts[index]:
                return self.parts[index].endswith('\n')
        return True

    def block(self) -> None:
        floor = self._floor()
        for index in range(len(self.parts) - 1, floor - 1, -1):
            if self.parts[index].strip(' '):
                if not self.parts[-1].endswith('\n\n'):
                    self.parts.append('\n' if self.parts[-1].endswith('\n') else '\n\n')
                return

    def _open_frame(self, kind: str, **data: Any) -> dict[str, Any]:
        frame = {'kind': kind, 'start': len(self.parts), **data}
        self._frames.append(frame)
        return frame

    def _too_deep(self) -> bool:
        """No page nests this deep; each level would copy all it holds."""
        return len(self._frames) >= _MAX_NESTING

    def _close_frame(self) -> None:
        frame = self._frames.pop()
        start = frame['start']
        inner = ''.join(self.parts[start:])
        del self.parts[start:]
        self._inline_stack = [entry for entry in self._inline_stack if entry[1] < start]
        self._script_stack = [entry for entry in self._script_stack if entry[1] < start]
        getattr(self, '_finish_' + frame['kind'])(frame, inner)

    def _close_to(self, kinds: set[str], stop: set[str]=frozenset()) -> bool:
        """Close up to the nearest frame of a kind, unless a stop kind comes first."""
        for index in range(len(self._frames) - 1, -1, -1):
            kind = self._frames[index]['kind']
            if kind in kinds:
                while len(self._frames) > index:
                    self._close_frame()
                return True
            if kind in stop:
                return False
        return False

    def _nearest(self, kind: str, stop: set[str]=frozenset()) -> dict[str, Any] | None:
        for frame in reversed(self._frames):
            if frame['kind'] == kind:
                return frame
            if frame['kind'] in stop:
                return None
        return None

    def _finish_list(self, _frame: dict[str, Any], inner: str) -> None:
        self.parts.append(inner)
        self.block()

    def _finish_item(self, frame: dict[str, Any], inner: str) -> None:
        inner = inner.strip()
        if not inner:
            return
        marker = frame['marker']
        lines = inner.split('\n')
        written = [marker + lines[0]] + [' ' * len(marker) + line if line.strip() else '' for line in lines[1:]]
        self.parts.append('\n'.join(written) + '\n')

    def _finish_quote(self, _frame: dict[str, Any], inner: str) -> None:
        inner = inner.strip()
        if inner:
            self.parts.append('\n'.join('> ' + line if line.strip() else '>' for line in inner.split('\n')))
        self.block()

    def _finish_cell(self, frame: dict[str, Any], inner: str) -> None:
        cell = re.sub('\\s*\\n\\s*', ' ', inner).strip()
        cell = re.sub('(?<!\\\\)\\|', lambda _m: '\\|', cell)
        row = self._frames[-1] if self._frames and self._frames[-1]['kind'] == 'row' else None
        if row is not None:
            row['cells'].extend([cell] + [''] * frame['span'])

    def _finish_row(self, frame: dict[str, Any], inner: str) -> None:
        if frame['cells'] and self._frames and self._frames[-1]['kind'] == 'table':
            self._frames[-1]['rows'].append(frame['cells'])
        if inner.strip():
            self.parts.append(inner)

    def _finish_table(self, frame: dict[str, Any], inner: str) -> None:
        # A caption and anything else that stood outside the cells.
        beside = re.sub('\\s+', ' ', inner).strip()
        if beside:
            self.parts.append(beside)
            self.block()
        rows = frame['rows']
        if rows:
            width = max(len(row) for row in rows)

            def line(cells: list[str]) -> str:
                return '| ' + ' | '.join(cells + [''] * (width - len(cells))) + ' |'
            self.parts.append('\n'.join([line(rows[0]), '|' + '---|' * width] + [line(row) for row in rows[1:]]))
        self.block()

    def _finish_pre(self, frame: dict[str, Any], inner: str) -> None:
        self.pre_depth = max(0, self.pre_depth - 1)
        code = inner.strip('\n')
        longest = max((len(run) for run in re.findall('`+', code)), default=0)
        fence = '`' * max(3, longest + 1)
        self.parts.append(f"{fence}{frame['language']}\n{code}\n{fence}")
        self.block()

    def _embedded_media_link(self, attrs: dict[str, str], *, name: bool) -> None:
        from .wordpress import markdown_escape_label, wordpress_ref_path
        src = attrs['src'].strip()
        file_name = Path(wordpress_ref_path(src)).name if name else ''
        label = markdown_escape_label(attrs.get('title', '').strip() or file_name or src)
        self.block()
        self.parts.append(f'[{label}]({markdown_target(self.mapped_link_url(src))})')
        self.block()

    def _finish_link(self, frame: dict[str, Any], inner: str) -> None:
        from .markdown import MISSING_MEDIA_MARKER_RE
        mapped = frame['mapped']
        label = re.sub('\\s*\\n\\s*', ' ', inner).strip()
        if not mapped or not label:
            self.parts.append(inner)
            return
        # A link whose only content is an image that was not taken over has
        # nothing left to click; the note for the image stays.
        if not MISSING_MEDIA_MARKER_RE.sub('', label).strip():
            self.parts.append(label)
            return
        image = re.fullmatch('!\\[[^\\]]*\\]\\(([^)]*)\\)', label)
        if image and image.group(1) in (mapped, markdown_target(mapped)):
            self.parts.append(label)
            return
        lead = inner[:len(inner) - len(inner.lstrip())]
        trail = inner[len(inner.rstrip()):]
        # "!" before a link is text, as in the Friendica group "!Name"; next to "[" it means an image.
        if not lead and self.parts and self.parts[-1].endswith('!') and not self.parts[-1].endswith('\\!'):
            self.parts[-1] = self.parts[-1][:-1] + '\\!'
        self.parts.append(f'{lead}[{label}]({markdown_target(mapped)}){trail}')

    def mapped_media_url(self, ref: str) -> str:
        from .wordpress import wordpress_upload_key_from_ref
        raw = html_unescape(str(ref or '').strip())
        if raw in self.media_map:
            return self.media_map[raw]
        key = wordpress_upload_key_from_ref(raw)
        if key:
            for candidate in [key, '/wp-content/uploads/' + key, 'wp-content/uploads/' + key, Path(key).name]:
                if candidate in self.media_map:
                    return self.media_map[candidate]
        return ''

    def mapped_link_url(self, href: str) -> str:
        from .wordpress import map_wordpress_link
        media = self.mapped_media_url(href)
        if media:
            return media
        mapped = map_wordpress_link(href, self.link_map)
        if mapped != href:
            self.stats['internal_links'] += 1
        return mapped

    def _open_mark(self, marker: str) -> int:
        """Where the open mark of this kind stands that still reaches here: none does across a paragraph."""
        return next((index for opened, index in reversed(self._inline_stack) if opened == marker and '\n\n' not in ''.join(self.parts[index:])), -1)

    def open_inline_marker(self, marker: str) -> None:
        # <i><em> is one emphasis, as Ghost writes it in a caption: two marks made it bold (ZF-4).
        outer = self._open_mark(marker) if marker != '`' else -1
        if outer >= 0:
            self._doubled.append((marker, outer))
            return
        self.parts.append(marker)
        self._inline_stack.append((marker, len(self.parts) - 1))

    def _in_inline_code(self) -> bool:
        return any(marker == '`' for marker, _index in self._inline_stack)

    def close_inline_marker(self, marker: str) -> None:
        """Close an inline marker and shift edge whitespace outward.

        HTML like ``...brings.<strong> Conclusion </strong>on`` would naively become
        ``brings.** Conclusion **on`` - the whitespace then sits inside the markers
        and the bold text sticks to the surrounding text. Here the content is
        rebuilt on close to ``brings. **Conclusion** on``. Empty
        markup (``<b> </b>``) loses its markers entirely.
        """
        for entry in [entry for entry in self._doubled if entry[0] == marker]:
            self._doubled.remove(entry)
            if entry[1] == self._open_mark(marker):
                return
        start = None
        for i in range(len(self._inline_stack) - 1, -1, -1):
            if self._inline_stack[i][0] == marker:
                start = self._inline_stack.pop(i)[1]
                break
        if start is None or start >= len(self.parts):
            return
        inner = ''.join(self.parts[start + 1:])
        del self.parts[start + 1:]
        core = inner.strip()
        if not core:
            self.parts[start] = inner
            return
        lead = inner[:len(inner) - len(inner.lstrip())]
        trail = inner[len(inner.rstrip()):]
        opening = closing = marker
        if marker == '`' and '`' in core:
            # Code that holds a backtick needs a longer run around it.
            run = '`' * (max(len(found) for found in re.findall('`+', core)) + 1)
            opening, closing = (run + ' ', ' ' + run)
        self.parts[start] = lead + opening + core
        self.parts.append(closing + trail)

    def _close_script(self, tag: str) -> None:
        """Raised and lowered text. Unicode has the digits and little else;
        other text stays plain, as Markdown has no mark for it."""
        for index in range(len(self._script_stack) - 1, -1, -1):
            if self._script_stack[index][0] == tag:
                start = self._script_stack.pop(index)[1]
                break
        else:
            return
        inner = ''.join(self.parts[start:])
        del self.parts[start:]
        mapped = inner.translate(_SCRIPT_MAPS[tag])
        convertible = all(char != original or char.isspace() for char, original in zip(mapped, inner))
        self.parts.append(mapped if convertible else inner)

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        # The attributes as the browser reads them, not as Python's parser decoded them (PK-1).
        self._start_tag(tag, storable_attributes(self.browser_attributes()))

    def _start_tag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        from .i18n import _
        from .wordpress import is_probably_external_url, markdown_escape_label, wordpress_missing_media_marker_label, wordpress_ref_path, wordpress_upload_key_from_ref
        tag = tag.lower()
        attrs_d = {k.lower(): v or '' for k, v in attrs}
        # The address of embedded media is what is left of it; its inner text is for old browsers.
        if tag == 'source' and self._media_without_address and attrs_d.get('src'):
            self._media_without_address = False
            self._embedded_media_link(attrs_d, name=True)
        if tag in {'script', 'style', 'svg', 'video', 'audio', 'iframe'}:
            if not self.skip_depth and tag in {'video', 'audio', 'iframe'}:
                self._media_without_address = not attrs_d.get('src')
                if attrs_d.get('src'):
                    self._embedded_media_link(attrs_d, name=tag != 'iframe')
            self.skip_depth += 1
            return
        if self.skip_depth:
            return
        if self.pre_depth and tag != 'img':
            frame = self._nearest('pre')
            if tag == 'br':
                self.parts.append('\n')
            elif tag == 'code' and frame is not None and not frame['language']:
                found = re.search('(?:^|\\s)(?:language|lang)-([\\w+#.-]+)', attrs_d.get('class', ''))
                frame['language'] = found.group(1) if found else ''
            return
        if tag in _BLOCK_TAGS or tag in _TEXT_BLOCK_TAGS or tag in {'ul', 'ol', 'li', 'blockquote', 'pre', 'table', 'hr'}:
            self._text_block = tag if tag in _TEXT_BLOCK_TAGS else ''
        if tag in _BLOCK_TAGS:
            self.block()
        elif tag == 'br':
            self.parts.append('\n')
        elif tag == 'hr':
            self.block()
            self.parts.append('---')
            self.block()
        elif re.match('h[1-6]$', tag):
            from .markdown_figures import split_heading_id
            self.block()
            self.parts.append('#' * int(tag[1]) + ' ')
            # Ghost writes the id of a heading with an umlaut percent-encoded; links and the check read it decoded.
            anchor = unquote(attrs_d.get('id', '').strip())
            self._heading_id = anchor if anchor in self.anchor_ids and split_heading_id(f'x {{#{anchor}}}')[1] == anchor else ''
        elif tag in {'ul', 'ol'}:
            self.block()
            start = attrs_d.get('start', '')
            if not self._too_deep():
                self._open_frame('list', ordered=tag == 'ol', number=int(start.lstrip('0') or '0') if start.isdecimal() and len(start.lstrip('0')) < 10 else 1)  # isdigit() let ² through to int() (WK-005)
        elif tag == 'li':
            self._close_to({'item'}, {'list', 'quote', 'table', 'cell'})
            owner = self._nearest('list', {'quote', 'table', 'cell'}) or self._open_frame('list', ordered=False, number=1)
            self.block()
            marker = '- '
            if owner['ordered']:
                marker = f"{owner['number']}. "
                owner['number'] += 1
            self._open_frame('item', marker=marker)
        elif tag == 'blockquote':
            self.block()
            if not self._too_deep():
                self._open_frame('quote')
        elif tag in _INLINE_MARKS:
            self.open_inline_marker(_INLINE_MARKS[tag])
        elif tag in _SCRIPT_MAPS:
            self._script_stack.append((tag, len(self.parts)))
        elif tag == 'pre':
            self.block()
            self._open_frame('pre', language='')
            self.pre_depth += 1
        elif tag in _CODE_TAGS:
            if self._in_inline_code():
                self._nested_code += 1
            else:
                self.open_inline_marker('`')
        elif tag == 'table':
            self.block()
            if not self._too_deep():
                self._open_frame('table', rows=[])
        elif tag == 'tr' and self._nearest('table'):
            self._close_to({'row'}, {'table'})
            self._open_frame('row', cells=[])
        elif tag in {'td', 'th'} and self._nearest('table'):
            self._close_to({'cell'}, {'row', 'table'})
            if not self._nearest('row', {'table'}):
                self._open_frame('row', cells=[])
            span = attrs_d.get('colspan', '')
            self._open_frame('cell', span=min(int(span.lstrip('0') or '0'), 50) - 1 if span.isdecimal() and len(span.lstrip('0')) < 4 and 0 < int(span.lstrip('0') or '0') else 0)  # 4301 digits int() refuses (WK-009), 0002 is 2 (WA-10)
        elif tag == 'a':
            self._close_to({'link'}, {'item', 'quote', 'cell', 'row', 'table', 'list'})
            href = attrs_d.get('href', '').strip()
            self._open_frame('link', mapped=self.mapped_link_url(href) if href else '')
        elif tag == 'img':
            src = attrs_d.get('src', '').strip()
            self.image_refs.append(src)
            alt = markdown_escape_label(attrs_d.get('alt', '') or Path(wordpress_ref_path(src)).name or _('Image'))
            mapped = self.mapped_media_url(src)
            if mapped:
                self.stats['local_media'] += 1
                self.parts.append(f'![{alt}]({markdown_target(mapped)})')
            elif src:
                if wordpress_upload_key_from_ref(src):
                    self.stats['missing_media'] += 1
                    label = wordpress_missing_media_marker_label(src, attrs_d.get('alt', ''))
                    self.parts.append('[' + _('WordPress image not included in the export: {label}').format(label=label) + ']')
                elif is_probably_external_url(src):
                    self.stats['external_media'] += 1
                    label = wordpress_missing_media_marker_label(src, attrs_d.get('alt', ''))
                    self.parts.append('[' + _('External image not imported: {label}').format(label=label) + ']')
                else:
                    self.stats['missing_media'] += 1
                    label = wordpress_missing_media_marker_label(src, attrs_d.get('alt', ''))
                    self.parts.append('[' + _('WordPress image not included in the export: {label}').format(label=label) + ']')
            else:
                self.stats['missing_media'] += 1
                label = wordpress_missing_media_marker_label(src, attrs_d.get('alt', ''))
                self.parts.append('[' + _('WordPress image not included in the export: {label}').format(label=label) + ']')

    def handle_endtag(self, tag: str) -> None:
        tag = tag.lower()
        if tag in {'script', 'style', 'svg', 'video', 'audio', 'iframe'}:
            self.skip_depth = max(0, self.skip_depth - 1)
            return
        if self.skip_depth:
            return
        if self.pre_depth and tag != 'pre':
            return
        if tag == self._text_block:
            self._text_block = ''
        if tag in _BLOCK_TAGS:
            self.block()
        elif re.match('h[1-6]$', tag):
            # An empty heading is no heading: Ghost writes one for a toggle without a title (G4-3).
            if self.parts and self.parts[-1].strip(' ') == '#' * int(tag[1]) and self.parts[-1].endswith(' '):
                self.parts.pop()
            elif self._heading_id:
                self.parts.append(f' {{#{self._heading_id}}}')
            self._heading_id = ''
            self.block()
        elif tag in {'ul', 'ol'}:
            self._close_to({'list'}, {'quote', 'cell'})
        elif tag == 'li':
            self._close_to({'item'}, {'list', 'quote', 'table', 'cell'})
        elif tag == 'blockquote':
            self._close_to({'quote'}, {'cell'})
        elif tag in _INLINE_MARKS:
            self.close_inline_marker(_INLINE_MARKS[tag])
        elif tag in _SCRIPT_MAPS:
            self._close_script(tag)
        elif tag == 'pre':
            self._close_to({'pre'})
        elif tag in _CODE_TAGS:
            if self._nested_code:
                self._nested_code -= 1
            else:
                self.close_inline_marker('`')
        elif tag == 'table':
            self._close_to({'table'})
        elif tag == 'tr':
            self._close_to({'row'}, {'table'})
        elif tag in {'td', 'th'}:
            self._close_to({'cell'}, {'table'})
        elif tag == 'a':
            self._close_to({'link'}, {'item', 'quote', 'cell', 'row', 'table', 'list'})

    def _append_text(self, text: str) -> None:
        line_start = self._at_line_start()
        if line_start:
            text = text.lstrip(' ')
        if text:
            self.parts.append(escape_markdown_text(text, line_start))

    def _append_bare_text(self, text: str) -> None:
        """Text between block tags: a blank line is a paragraph, a line break stays one."""
        for index, chunk in enumerate(re.split('\\n[ \\t]*(?:\\n[ \\t]*)+', text.replace('\r\n', '\n').replace('\r', '\n'))):
            if index:
                self.block()
            for number, line in enumerate(chunk.split('\n')):
                if number and not self._at_line_start():
                    self.parts.append('\n')
                self._append_text(re.sub('[ \\t\\f\\v]+', ' ', line))

    def handle_data(self, data: str) -> None:
        if self.skip_depth:
            return
        text = data or ''
        if self.pre_depth:
            self.parts.append(text)
        elif self._in_inline_code():
            self.parts.append(re.sub('\\s+', ' ', text))
        elif self.bare_text_paragraphs and not self._text_block and (not self._frames or self._frames[-1]['kind'] == 'quote'):
            self._append_bare_text(text)
        else:
            self._append_text(re.sub('\\s+', ' ', text))

def normalize_import_markdown(text: str) -> str:
    """Smooth Markdown from foreign imports, without changing content substantively."""
    value = str(text or '').replace('\r\n', '\n').replace('\r', '\n')
    from .markdown import _closes_code_fence, _code_fence
    kept: list[str] = []
    mark = ''
    blank = False
    for line in value.split('\n'):
        fence = _code_fence(line)
        if mark:
            kept.append(line)
            if _closes_code_fence(fence, mark):
                mark = ''
            continue
        if fence:
            mark = fence[1]
        line = line.rstrip(' \t')
        if line or not blank:
            kept.append(line)
        blank = not line
    return '\n'.join(kept).strip()

# Shortcodes of WordPress itself that are written without any attribute.
_BARE_WORDPRESS_SHORTCODES = {'audio', 'video', 'playlist'}

def looks_like_wordpress_shortcode(match: re.Match) -> bool:
    """Whether square brackets in a post hold a shortcode rather than text.

    An export does not say which shortcodes the site knew, so this goes by the
    shape: attributes, a closing tag, or a plugin name with a dash or underscore.
    "[Hinweis]", "[sic]" and "[siehe unten]" are words."""
    whole = match.group(0)
    name = match.group(1)
    return '=' in whole.split(']', 1)[0] or whole.endswith(f'[/{name}]') or '-' in name or '_' in name or name in _BARE_WORDPRESS_SHORTCODES

_BLOCKS_THAT_MAY_BE_EMPTY = {'paragraph', 'heading', 'list', 'list-item', 'quote', 'html', 'group', 'columns', 'column', 'buttons', 'button', 'image', 'gallery', 'table', 'code', 'preformatted', 'verse', 'pullquote', 'separator', 'spacer', 'freeform', 'shortcode', 'embed', 'audio', 'video', 'file', 'cover', 'media-text', 'details', 'more', 'nextpage', 'footnotes'}

def clean_wordpress_shortcodes(raw: str) -> tuple[str, dict[str, int]]:
    from .i18n import _
    from .wordpress import WORDPRESS_SHORTCODE_RE, strip_html_text
    text = str(raw or '')
    shortcode_count = 0
    gallery_values: list[str] = []

    def block_without_text(match: re.Match) -> str:
        # WordPress fills such a block when it shows the page: nothing of it is in the export.
        from .config import strict_json_loads
        from .i18n import _
        nonlocal shortcode_count
        name = match.group(1).lower().removeprefix('core/')
        if name in _BLOCKS_THAT_MAY_BE_EMPTY:
            return ''
        if name == 'social-link':
            try:
                attrs = strict_json_loads(match.group(2) or '{}')
            except Exception:
                attrs = {}
            url = str(attrs.get('url') or '') if isinstance(attrs, dict) else ''
            if url:
                return f'<li><a href="{html.escape(url, quote=True)}">{html.escape(str(attrs.get("service") or url))}</a></li>'
        shortcode_count += 1
        return '\n\n[' + _('WordPress block not imported: {value}').format(value=name) + ']\n\n'
    # The settings stay inside their own comment: running on over the "-->" of
    # an earlier block with settings, they swallowed every heading, image and
    # paragraph up to the next self-closing block, without a note (HB-41).
    text = re.sub('<!--\\s*wp:([a-z0-9/_-]{1,100})(?:\\s+(\\{(?:(?!-->).){0,4000}?\\}))?\\s*/-->', block_without_text, text, flags=re.I | re.S)
    text = re.sub('<!--\\s*/?wp:[^>]*-->', '', text, flags=re.I)
    # The picture of a [caption] and the words after it are a figure and its caption (ZF-7).
    text = re.sub('\\[caption[^\\]]{0,2000}\\]\\s*((?:<a\\b[^>]{0,2000}>\\s*)?<img\\b[^>]{0,4000}>(?:\\s*</a>)?)([\\s\\S]{0,2000}?)\\[/caption\\]', '<figure>\\1<figcaption>\\2</figcaption></figure>', text, flags=re.I)
    text = re.sub('\\[caption[^\\]]{0,2000}\\]([\\s\\S]{0,2000}?)\\[/caption\\]', '\\1', text, flags=re.I)

    def gallery_placeholder(match: re.Match) -> str:
        from .wordpress import strip_html_text
        gallery_values.append(strip_html_text(match.group(1)))
        return f'\n\nWERKSTATTGALLERYPLACEHOLDER{len(gallery_values) - 1}END\n\n'
    text = re.sub('\\[gallery[^\\]]{0,2000}ids=[\'\\"]?([^\'\\"\\]]{1,4000})[\'\\"]?[^\\]]{0,2000}\\]', gallery_placeholder, text, flags=re.I)
    text = re.sub('\\[embed[^\\]]{0,2000}\\]([\\s\\S]{0,2000}?)\\[/embed\\]', lambda m: '\n\n' + strip_html_text(m.group(1)) + '\n\n', text, flags=re.I)

    text = re.sub('\\[(audio|video)\\b[^\\]]{0,2000}?\\bsrc=[\'\\"]([^\'\\"\\]]{1,2000})[\'\\"][^\\]]{0,2000}\\](?:\\s*\\[/\\1\\])?', lambda m: f'<p><a href="{m.group(2)}">{Path(m.group(2)).name or m.group(2)}</a></p>', text, flags=re.I)

    def repl(match: re.Match) -> str:
        from .i18n import _
        nonlocal shortcode_count
        if not looks_like_wordpress_shortcode(match):
            return match.group(0)
        shortcode_count += 1
        return '\n\n[' + _('WordPress shortcode not imported: {value}').format(value=match.group(1)) + ']\n\n'
    text = WORDPRESS_SHORTCODE_RE.sub(repl, text)
    if gallery_values:

        def gallery_marker(match: re.Match) -> str:
            # One pass over the text instead of one full-text replace per
            # gallery, which was quadratic for exports with many galleries.
            index = int(match.group(1))
            if index >= len(gallery_values):
                return match.group(0)
            return '[' + _('WordPress gallery not imported automatically: {value}').format(value=gallery_values[index]) + ']'
        text = re.sub('WERKSTATTGALLERYPLACEHOLDER([0-9]+)END', gallery_marker, text)
    # A gallery is a shortcode and stands for images that are missing (HB-16).
    return (text, {'shortcodes': shortcode_count + len(gallery_values), 'galleries': len(gallery_values)})

def wordpress_shown_image_refs(raw: str) -> list[str]:
    """The images the conversion takes over from this HTML: no links, comments or plain text."""
    cleaned, _shortcodes = clean_wordpress_shortcodes(raw)
    parser = WordPressHTMLToMarkdown()
    parser.feed(cleaned)
    parser.close()
    return parser.image_refs

def wordpress_featured_image_note(record: dict[str, Any], stats: dict[str, int], body_html: str) -> str:
    """The note for a featured image, which was lost without a trace before (HB-17).

    It reads like the note of an image in the text, so the filter for missing
    media, the check and the report find it. An image the text shows already
    has its note there; body_html is the HTML the text was made from.
    """
    from .i18n import _
    from .wordpress import is_probably_external_url, wordpress_missing_media_marker_label, wordpress_upload_key_from_ref
    thumbnail_id = str(record.get('thumbnail_id') or '')
    if not thumbnail_id:
        return ''
    src = str(record.get('thumbnail_url') or '')
    key = wordpress_upload_key_from_ref(src).lower() if src else ''
    in_text = wordpress_shown_image_refs(body_html)
    if src and (src in in_text or (key and key in {wordpress_upload_key_from_ref(ref).lower() for ref in in_text})):
        return ''
    if src and not key and is_probably_external_url(src):
        stats['external_media'] = int(stats.get('external_media') or 0) + 1
        return '[' + _('External image not imported: {label}').format(label=wordpress_missing_media_marker_label(src, _('Featured image'))) + ']'
    stats['missing_media'] = int(stats.get('missing_media') or 0) + 1
    label = wordpress_missing_media_marker_label(src, _('Featured image')) if src else _('Featured image') + f' | ID {thumbnail_id}'
    return '[' + _('WordPress image not included in the export: {label}').format(label=label) + ']'

def wordpress_content_to_markdown(raw: str, media_map: dict[str, str] | None=None, link_map: dict[str, str] | None=None) -> tuple[str, dict[str, int]]:
    from .import_captions import WordPressFiguresToMarkdown
    cleaned, shortcode_stats = clean_wordpress_shortcodes(raw)
    parser = WordPressFiguresToMarkdown(media_map=media_map, link_map=link_map)
    parser.feed(cleaned)
    parser.close()
    stats = {**shortcode_stats, **parser.stats}
    stats['missing_media'] = int(stats.get('missing_media') or 0) + int(stats.get('galleries') or 0)
    from .import_markdown import _outside_markdown_code
    # An address alone on a line is an embed in WordPress. Here it stays reachable as a link.
    return (_outside_markdown_code(normalize_import_markdown(parser.text()), lambda part: re.sub('(?m)^(https?://[^\\s\\[\\]()<>]+)[ \\t]*$', '[\\1](\\1)', part)), stats)

def wordpress_record_url_candidates(record: dict[str, Any]) -> list[str]:
    from .wordpress import wordpress_url_keys
    values = [record.get('link'), record.get('guid'), f"/{record.get('slug') or ''}/"]
    post_id = str(record.get('wp_post_id') or '').strip()
    if post_id:
        values.extend([f'?p={post_id}', f'?page_id={post_id}'])
    keys: list[str] = []
    for value in values:
        raw = str(value or '').strip()
        if not raw:
            continue
        if raw.startswith('?') and post_id:
            keys.append(f'?id={post_id}')
            continue
        keys.extend(wordpress_url_keys(raw))
    seen: set[str] = set()
    out: list[str] = []
    for key in keys:
        if key and key not in seen:
            seen.add(key)
            out.append(key)
    return out

def wordpress_old_address(record: dict[str, Any]) -> str:
    """The address a published entry had: dated, under its parent page, whatever the site used."""
    parsed = safe_urlparse(str(record.get('link') or ''))
    return unquote(parsed.path) if parsed.path.strip('/') and not parsed.query else str(record.get('wp_post_name_decoded') or '')

def wordpress_public_url(config: dict[str, Any], record: dict[str, Any], slug: str) -> str:
    from .domain import now_timestamp
    from .routing import post_url
    item_kind = str(record.get('item_kind') or 'posts')
    if item_kind == 'posts':
        return post_url(config, {'slug': slug, 'date': record.get('date') or now_timestamp(), 'category': record.get('category') or ''})
    return f"/{quote(str(slug or ''), safe='')}/"

def build_wordpress_link_map(records: list[dict[str, Any]], final_slugs: dict[str, str] | None=None, config: dict[str, Any] | None=None) -> dict[str, str]:
    from .defaults import DEFAULT_SITE
    from .wordpress import OWN_HOSTS_KEY, own_host_name
    config = config or copy.deepcopy(DEFAULT_SITE)
    final_slugs = final_slugs or {}
    link_map: dict[str, str] = {OWN_HOSTS_KEY: ','.join(sorted({own_host_name(safe_urlparse(str(record.get(key) or ''))) for record in records for key in ('link', 'guid')} - {''}))}
    link_map[ANCHOR_IDS_KEY] = linked_anchor_ids(record.get(key) for record in records for key in ('content_html', 'excerpt_html'))
    for record in records:
        file_key = str(record.get('file') or '')
        slug = final_slugs.get(file_key) or str(record.get('slug') or '')
        if not slug:
            continue
        target = wordpress_public_url(config, record, slug)
        for key in wordpress_record_url_candidates(record):
            link_map[key] = target
    return link_map

def wordpress_postmeta_values(item: ET.Element, key_name: str) -> list[str]:
    """Read WordPress postmeta values from a WXR item."""
    from .wordpress import xml_local_name
    values: list[str] = []
    for meta in list(item):
        if xml_local_name(meta.tag) != 'postmeta':
            continue
        found_key = ''
        found_value = ''
        for child in list(meta):
            local = xml_local_name(child.tag)
            if local == 'meta_key':
                found_key = str(child.text or '').strip()
            elif local == 'meta_value':
                found_value = str(child.text or '')
        if found_key == key_name and found_value:
            values.append(found_value)
    return values

def wordpress_attachment_refs_from_item(item: ET.Element) -> list[dict[str, Any]]:
    """Extract expected upload files from an attachment WXR entry.

    WordPress also stores the generated image sizes in _wp_attachment_metadata. For that,
    only filenames/paths are searched deliberately; a full PHP deserializer
    would be unnecessary for Werkstatt and would make the import more fragile.
    """
    from .wordpress import child_text_local, wordpress_expected_upload_path, wordpress_upload_key_from_ref
    post_type = child_text_local(item, 'post_type', 'post').strip().lower()
    if post_type != 'attachment':
        return []
    title = html_unescape(child_text_local(item, 'title', '').strip())
    post_id = child_text_local(item, 'post_id', '').strip()
    values: list[tuple[str, str]] = []
    for source_name, value in [('attachment_url', child_text_local(item, 'attachment_url', '')), ('guid', child_text_local(item, 'guid', '')), ('link', child_text_local(item, 'link', ''))]:
        if value:
            values.append((source_name, value))
    for value in wordpress_postmeta_values(item, '_wp_attached_file'):
        values.append(('_wp_attached_file', value))
    attached_keys: list[str] = []
    for _, value in values:
        key = wordpress_upload_key_from_ref(value)
        if key:
            attached_keys.append(key)
    base_dir = ''
    for key in attached_keys:
        parent = posixpath.dirname(key)
        if parent:
            base_dir = parent
            break
    for metadata in wordpress_postmeta_values(item, '_wp_attachment_metadata'):
        for match in re.findall('s:\\d+:"([^"<>]+\\.(?:jpe?g|png|gif|webp|svg|avif|pdf|zip|mp4|mp3|ogg|webm|txt))"', metadata, flags=re.I):
            candidate = html_unescape(match).replace('\\', '/').strip()
            if not candidate:
                continue
            if '/' not in candidate and base_dir:
                candidate = f'{base_dir}/{candidate}'
            values.append(('_wp_attachment_metadata', candidate))
    rows: list[dict[str, Any]] = []
    seen: set[str] = set()
    for source_name, value in values:
        key = wordpress_upload_key_from_ref(value)
        if not key:
            continue
        low = key.lower()
        if low in seen:
            continue
        seen.add(low)
        rows.append({'title': title or Path(key).stem, 'wp_post_id': post_id, 'upload_key': key, 'expected_zip_path': wordpress_expected_upload_path(key), 'basename': Path(key).name, 'source': source_name})
    return rows

def wordpress_with_footnotes(content: str, item: ET.Element) -> str:
    """WordPress keeps the text of footnotes beside the post, and only their numbers in it."""
    from .config import strict_json_loads
    notes: list[str] = []
    for raw in wordpress_postmeta_values(item, 'footnotes'):
        try:
            data = strict_json_loads(raw)
        except Exception:
            continue
        notes += [str(note.get('content') or '') for note in data if isinstance(note, dict) and note.get('content')] if isinstance(data, list) else []
    if not notes:
        return content
    content = re.sub('<sup\\b[^>]{0,300}data-fn=[^>]{0,300}>\\s*<a\\b[^>]{0,300}>(.{0,40}?)</a>\\s*</sup>', '<sup>\\1</sup>', content, flags=re.S)
    return content + '<hr><ol>' + ''.join(f'<li>{note}</li>' for note in notes) + '</ol>'

def wordpress_item_record(item: ET.Element) -> dict[str, Any] | None:
    # WordPress writes 0000-00-00 for a draft without a date: none, not a bad one.
    from .foreign_forms import dates_unreadable
    from .domain import import_slug, slugify
    from .i18n import _
    from .import_project import WORDPRESS_SUPPORTED_TYPES
    from .wordpress import child_text_local, child_text_ns, decode_wordpress_slug, parse_wordpress_date, strip_html_text, wordpress_item_terms, wordpress_media_refs_from_html, wordpress_status
    post_type = child_text_local(item, 'post_type', 'post').strip().lower()
    item_kind = WORDPRESS_SUPPORTED_TYPES.get(post_type)
    if not item_kind:
        return None
    from .wordpress import title_text
    title_raw = title_text(child_text_local(item, 'title', '').strip())
    post_id = child_text_local(item, 'post_id', '').strip()
    title_missing = not bool(title_raw)
    title = title_raw or (_('Untitled (WordPress ID {id})').format(id=post_id) if post_id else _('Untitled'))
    post_name_raw = child_text_local(item, 'post_name', '').strip()
    post_name_decoded = decode_wordpress_slug(post_name_raw)
    raw_slug = slugify(post_name_decoded) if post_name_decoded else ''
    if raw_slug:
        slug = raw_slug
    elif title_missing and post_id:
        slug = slugify(f'wordpress-{post_id}')
    else:
        slug = slugify(title or f"wordpress-{post_id or 'inhalt'}")
    slug = import_slug(slug or f"wordpress-{post_id or 'inhalt'}")
    slug_generated = not bool(raw_slug)
    title_long = len(title) > 180
    status_raw = child_text_local(item, 'status', 'draft').strip()
    # Without its password the text would be public the moment it is published.
    protected = bool(child_text_local(item, 'post_password', '').strip()) and wordpress_status(status_raw) == 'veröffentlicht'
    post_date = child_text_local(item, 'post_date', '').strip()
    post_modified = child_text_local(item, 'post_modified', '').strip()
    pub_date = child_text_local(item, 'pubDate', '').strip()
    content_html = child_text_ns(item, 'content', 'encoded', '')
    excerpt_html = child_text_ns(item, 'excerpt', 'encoded', '')
    link = child_text_local(item, 'link', '').strip()
    guid = child_text_local(item, 'guid', '').strip()
    categories, tags = wordpress_item_terms(item)
    summary = strip_html_text(excerpt_html)[:280]
    file_key = f'wordpress/{item_kind}/{post_id or slug}.xml'
    media_refs = wordpress_media_refs_from_html(content_html + '\n' + excerpt_html)
    thumbnail_id = next((value.strip() for value in wordpress_postmeta_values(item, '_thumbnail_id') if value.strip()), '')
    return {'thumbnail_id': thumbnail_id, 'file': file_key, 'item_kind': item_kind, 'item_label': 'Post' if item_kind == 'posts' else 'Page', 'wp_post_type': post_type, 'wp_post_id': post_id, 'title': title, 'slug': slug, 'wp_post_name': post_name_raw, 'wp_post_name_decoded': post_name_decoded, 'slug_generated': slug_generated, 'title_missing': title_missing, 'title_long': title_long, 'restricted': protected, 'status': 'privat' if protected else wordpress_status(status_raw), 'status_raw': status_raw, 'date_unreadable': dates_unreadable(*[value for value in (post_date, pub_date) if not value.startswith('0000-00-00')]), 'date': parse_wordpress_date(post_date, pub_date), 'modified': parse_wordpress_date(post_modified, post_date, pub_date), 'category': categories[0] if categories and item_kind == 'posts' else '', 'categories': categories, 'tags': tags if item_kind == 'posts' else [], 'summary': summary, 'content_html': wordpress_with_footnotes(content_html, item), 'excerpt_html': excerpt_html, 'media_refs': media_refs, 'link': link, 'guid': guid}

def wordpress_records_from_archive(archive_path: Path, progress: Any=None) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    from .archive_io import import_progress, unique_import_key
    from .i18n import _
    from .wordpress import child_text_local, ensure_wordpress_record_slugs_unique, is_wordpress_wxr, wordpress_archive_payload, wordpress_expected_upload_paths, wordpress_items, wordpress_root_from_bytes, xml_local_name
    import_progress(progress, 'read', _('Reading WordPress file …'))
    data, payload_meta = wordpress_archive_payload(archive_path)
    import_progress(progress, 'parse', _('Analyzing WordPress XML …'))
    root = wordpress_root_from_bytes(data)
    if not is_wordpress_wxr(root):
        raise ValueError(_('This XML file does not look like a WordPress WXR export.'))
    all_items = wordpress_items(root)
    import_progress(progress, 'items', _('Counting WordPress WXR entries …'), 0, len(all_items))
    records: list[dict[str, Any]] = []
    ignored_types: dict[str, int] = {}
    wordpress_comments = 0
    wordpress_custom_fields = 0
    wordpress_duplicate_ids = 0
    wordpress_generated_slugs = 0
    wordpress_empty_slugs = 0
    wordpress_long_titles = 0
    wordpress_empty_titles = 0
    wordpress_slug_adjustments = 0
    wordpress_unusual_statuses: dict[str, int] = {}
    wordpress_attachment_items = 0
    wordpress_attachment_media_refs: list[dict[str, Any]] = []
    wordpress_attachment_seen: set[str] = set()
    attachment_urls: dict[str, str] = {}
    seen_wp_ids: set[tuple[str, str]] = set()
    used_file_keys: dict[str, int] = {}
    step = max(1, len(all_items) // 80) if all_items else 1
    for index, item in enumerate(all_items, 1):
        if index == 1 or index == len(all_items) or index % step == 0:
            import_progress(progress, 'items', _('Analyzing WordPress WXR entries …'), index, len(all_items))
        post_type = child_text_local(item, 'post_type', 'post').strip().lower()
        if post_type == 'attachment':
            wordpress_attachment_items += 1
            attachment_urls[child_text_local(item, 'post_id', '').strip()] = child_text_local(item, 'attachment_url', '').strip()
            for attachment_ref in wordpress_attachment_refs_from_item(item):
                attachment_key = str(attachment_ref.get('upload_key') or '').lower()
                if attachment_key and attachment_key not in wordpress_attachment_seen:
                    wordpress_attachment_seen.add(attachment_key)
                    wordpress_attachment_media_refs.append(attachment_ref)
        wordpress_comments += len([child for child in list(item) if xml_local_name(child.tag) == 'comment'])
        wordpress_custom_fields += len([child for child in list(item) if xml_local_name(child.tag) == 'postmeta'])
        record = wordpress_item_record(item)
        if record is None:
            ignored_types[post_type or 'unbekannt'] = ignored_types.get(post_type or 'unbekannt', 0) + 1
            continue
        # What was deleted in WordPress does not come back as a draft.
        if str(record.get('status_raw') or '').lower() == 'trash':
            ignored_types['trash'] = ignored_types.get('trash', 0) + 1
            continue
        item_kind = str(record.get('item_kind') or 'posts')
        post_id = str(record.get('wp_post_id') or '').strip()
        if post_id:
            id_key = (item_kind, post_id)
            if id_key in seen_wp_ids:
                wordpress_duplicate_ids += 1
            seen_wp_ids.add(id_key)
        if record.get('slug_generated'):
            wordpress_generated_slugs += 1
            if not str(record.get('wp_post_name') or '').strip():
                wordpress_empty_slugs += 1
        if record.get('title_long'):
            wordpress_long_titles += 1
        if record.get('title_missing'):
            wordpress_empty_titles += 1
        status_raw = str(record.get('status_raw') or '').strip().lower() or 'unbekannt'
        if status_raw not in {'publish', 'published', 'draft', 'private', 'future', 'pending'}:
            wordpress_unusual_statuses[status_raw] = wordpress_unusual_statuses.get(status_raw, 0) + 1
        base_file = str(record.get('file') or f'wordpress/{item_kind}/{index}.xml')
        record['file'] = unique_import_key(base_file, used_file_keys)
        records.append(record)
    for record in records:
        record['thumbnail_url'] = attachment_urls.get(str(record.get('thumbnail_id') or ''), '')
    if records:
        wordpress_slug_adjustments = ensure_wordpress_record_slugs_unique(records)
    else:
        wordpress_slug_adjustments = 0
    ignored_total = sum((int(v) for v in ignored_types.values()))
    meta = {'source_name': payload_meta.get('source_name') or archive_path.name, 'ignored_files': list(payload_meta.get('ignored_files') or []), 'ignored_types': ignored_types, 'media_files': list(payload_meta.get('media_files') or []), 'wordpress_total_items': len(all_items), 'wordpress_supported_items': len(records), 'wordpress_ignored_items': ignored_total, 'wordpress_comments': wordpress_comments, 'wordpress_custom_fields': wordpress_custom_fields, 'wordpress_duplicate_ids': wordpress_duplicate_ids, 'wordpress_generated_slugs': wordpress_generated_slugs, 'wordpress_empty_slugs': wordpress_empty_slugs, 'wordpress_long_titles': wordpress_long_titles, 'wordpress_empty_titles': wordpress_empty_titles, 'wordpress_slug_adjustments': wordpress_slug_adjustments, 'wordpress_unusual_statuses': wordpress_unusual_statuses, 'wordpress_unusual_statuses_total': sum((int(v) for v in wordpress_unusual_statuses.values())), 'wordpress_attachment_items': wordpress_attachment_items, 'wordpress_attachment_media_refs': wordpress_attachment_media_refs, 'wordpress_attachment_expected_media_paths': wordpress_expected_upload_paths(wordpress_attachment_media_refs), 'wordpress_media_only_export': bool(wordpress_attachment_items and (not records))}
    return (records, meta)
