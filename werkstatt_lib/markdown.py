# SPDX-License-Identifier: AGPL-3.0-only
# Werkstatt – © 2026 Jools – https://kjojo.de
# GNU AGPL v3 with additional terms under section 7, see LICENSE
"""Markdown parsing, sanitization, and safe HTML generation."""

from __future__ import annotations


import html


import re

from .html_reading import TAG_END_RE, BoundedReferenceFeed, attribute_unescape, escape_attribute_value, html_unescape, quoted_attributes
from .url_reading import URL_EDGE
from .image_sizes import size_attributes
from .markdown_figures import _CELL_PIPE_RE, _HEADING_IDS, _paragraphs_around_figures, _quote_marks, heading_id_attribute, comment_free_lines, image_placement_given, nest_inline_tags, note_code, outside_code_spans, split_heading_id, target_end_after_title, without_notes


from html.parser import HTMLParser

from typing import Any
from urllib.parse import quote, unquote
from .domain import url_parts

def _safe_relative_url(raw: str) -> bool:
    try:
        decoded = unquote(raw).replace('\\', '/')
    except Exception:
        return False
    if '\x00' in decoded or decoded.startswith('//'):
        return False
    try:
        parsed = url_parts(decoded)
    except ValueError:
        return False
    if parsed.scheme or parsed.netloc:
        return False
    parts = [part for part in parsed.path.split('/') if part not in {'', '.'}]
    return not any((part == '..' for part in parts))

def safe_url(url: str) -> str:
    raw = str(url or '').strip()
    if not raw or len(raw) > 4096:
        return '#'
    # A null character is never part of an address. Inside the Markdown
    # renderer it marks inline code or another placeholder that would only be
    # resolved after this check, so such a target is refused here.
    if '\x00' in raw:
        return '#'
    lowered = raw.lower()
    if lowered.startswith('#'):
        return html.escape(raw, quote=True)
    try:
        parsed = url_parts(raw)
    except Exception:
        return '#'
    if parsed.scheme:
        if parsed.scheme.lower() in {'http', 'https'} and parsed.netloc:
            return html.escape(raw, quote=True)
        if (parsed.scheme.lower() == 'mailto' and '@' in parsed.path or parsed.scheme.lower() in {'tel', 'sms'} and parsed.path) and (not parsed.netloc):  # tel:, sms: W111-02
            return html.escape(raw, quote=True)
        return '#'
    if parsed.netloc or raw.startswith(('//', '\\')):
        return '#'
    if _safe_relative_url(raw):
        return html.escape(raw, quote=True)
    return '#'
SAFE_WIDGET_HTML_TAGS = {'p', 'br', 'hr', 'strong', 'em', 'b', 'i', 'u', 's', 'code', 'pre', 'blockquote', 'ul', 'ol', 'li', 'h3', 'h4', 'a', 'img', 'figure', 'figcaption', 'div', 'span'}
SAFE_WIDGET_HTML_VOID_TAGS = {'br', 'hr', 'img'}
SAFE_WIDGET_HTML_GLOBAL_ATTRS = {'class', 'id', 'title', 'role', 'aria-label', 'aria-hidden'}
SAFE_WIDGET_HTML_MAX_DEPTH = 32

class SafeWidgetHTMLParser(BoundedReferenceFeed, HTMLParser):

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self.open_tags: list[str] = []

    def _clean_token_list(self, value: str) -> str:
        tokens = [token for token in re.split('\\s+', value.strip()) if re.fullmatch('[A-Za-z0-9_-]{1,80}', token)]
        return ' '.join(tokens[:20])

    def _clean_attrs(self, tag: str, attrs: list[tuple[str, str | None]]) -> str:
        from .domain import require_public_asset_url_or_empty, require_public_link_url_or_empty
        from .i18n import _
        out: list[tuple[str, str]] = []
        for raw_name, raw_value in attrs:
            name = str(raw_name or '').lower()
            value = str(raw_value or '').strip(URL_EDGE) if name in {'href', 'src'} else str(raw_value or '')
            if name.startswith('on') or name in {'style', 'srcdoc', 'formaction', 'xlink:href'}:
                raise ValueError(_('HTML widgets must not use active attributes.'))
            if name in SAFE_WIDGET_HTML_GLOBAL_ATTRS:
                if name in {'class', 'role'}:
                    value = self._clean_token_list(value)
                elif name == 'id':
                    value = value.strip() if re.fullmatch('[A-Za-z][A-Za-z0-9_-]{0,79}', value.strip()) else ''
                elif name == 'aria-hidden':
                    value = value.strip().lower() if value.strip().lower() in {'true', 'false'} else ''
                if value:
                    out.append((name, value))
                continue
            if tag == 'a' and name == 'href':
                out.append((name, require_public_link_url_or_empty(value, _('HTML widget link'))))
                continue
            if tag == 'a' and name == 'target':
                if value not in {'_blank', '_self'}:
                    raise ValueError(_('HTML widget link target is invalid.'))
                out.append((name, value))
                continue
            if tag == 'a' and name == 'rel':
                rel = ' '.join((token for token in value.lower().split() if token in {'noopener', 'noreferrer', 'nofollow', 'sponsored', 'ugc'}))
                if rel:
                    out.append((name, rel))
                continue
            if tag == 'img' and name == 'src':
                out.append((name, require_public_asset_url_or_empty(value, _('HTML widget image'))))
                continue
            if tag == 'img' and name == 'alt':
                out.append((name, value))
                continue
            if tag == 'img' and name in {'width', 'height'}:
                if not re.fullmatch('[1-9][0-9]{0,3}', value.strip()):
                    raise ValueError(_('HTML widget image size is invalid.'))
                out.append((name, value.strip()))
                continue
            if tag == 'img' and name == 'loading':
                if value not in {'lazy', 'eager'}:
                    raise ValueError(_('HTML widget loading behavior is invalid.'))
                out.append((name, value))
                continue
        return ''.join((f' {name}="{escape_attribute_value(value)}"' for name, value in out if value or name == 'alt'))  # alt="": a picture for decoration only (WKA-02)

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        from .i18n import _
        tag = tag.lower()
        if tag not in SAFE_WIDGET_HTML_TAGS:
            raise ValueError(_('HTML widget contains the disallowed element <{tag}>.').format(tag=tag))
        if len(self.open_tags) >= SAFE_WIDGET_HTML_MAX_DEPTH:
            raise ValueError(_('HTML widget nests elements too deeply.'))
        attr_text = self._clean_attrs(tag, self.browser_attributes())
        self.parts.append(f'<{tag}{attr_text}>')
        if tag not in SAFE_WIDGET_HTML_VOID_TAGS:
            self.open_tags.append(tag)

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        tag_name = tag.lower()
        self.handle_starttag(tag, attrs)
        if tag_name not in SAFE_WIDGET_HTML_VOID_TAGS:
            self.open_tags.pop()
            self.parts.append(f'</{tag_name}>')

    def handle_endtag(self, tag: str) -> None:
        from .i18n import _
        tag = tag.lower()
        if tag not in SAFE_WIDGET_HTML_TAGS:
            raise ValueError(_('HTML widget contains the disallowed element <{tag}>.').format(tag=tag))
        if tag in SAFE_WIDGET_HTML_VOID_TAGS:
            return
        if tag not in self.open_tags:
            raise ValueError(_('HTML widget closes the element </{tag}> that was never opened.').format(tag=tag))
        while self.open_tags:
            current = self.open_tags.pop()
            self.parts.append(f'</{current}>')
            if current == tag:
                break

    def close(self) -> None:
        super().close()
        while self.open_tags:
            self.parts.append(f'</{self.open_tags.pop()}>')

    def handle_data(self, data: str) -> None:
        self.parts.append(html.escape(data, quote=False))

    def handle_comment(self, data: str) -> None:
        return

    def handle_decl(self, decl: str) -> None:
        from .i18n import _
        raise ValueError(_('HTML widget contains a disallowed declaration.'))

    def handle_pi(self, data: str) -> None:
        from .i18n import _
        raise ValueError(_('HTML widget contains a disallowed processing instruction.'))

def sanitize_widget_html(value: Any, *, strict: bool=True) -> str:
    raw = str(value or '').replace('\r', '').strip()
    if not raw:
        return ''
    parser = SafeWidgetHTMLParser()
    try:
        parser.feed(raw)
        parser.close()
        return ''.join(parser.parts).strip()
    except Exception:
        if strict:
            raise
        return html.escape(raw, quote=False)

def _markdown_character_is_escaped(value: str, index: int) -> bool:
    backslashes = 0
    index -= 1
    while index >= 0 and value[index] == '\\':
        backslashes += 1
        index -= 1
    return bool(backslashes % 2)

def _unescape_markdown_punctuation(value: str) -> str:
    return re.sub('\\\\([\\\\`*{}\\[\\]()#+\\-.!_>~|\\"\'])', '\\1', value)

def _parse_markdown_target(raw: str) -> tuple[str, str]:
    """Split a bounded inline Markdown destination into URL and optional title.

    The surrounding parentheses have already been removed by
    ``_replace_markdown_links_and_images``. Titles in double quotes, single
    quotes or parentheses are supported. A title delimiter only counts when it
    is preceded by whitespace, so a URL ending in ``_(example)`` stays intact.
    """
    value = html_unescape(str(raw or '').strip())
    if not value:
        return ('', '')
    destination = value
    title = ''
    if value[-1:] in {'"', "'"}:
        quote = value[-1]
        opener = len(value) - 2
        while opener >= 0:
            if value[opener] == quote and (not _markdown_character_is_escaped(value, opener)):
                break
            opener -= 1
        if opener > 0 and value[opener - 1].isspace():
            candidate = value[:opener].rstrip()
            if candidate:
                destination = candidate
                title = value[opener + 1:-1]
    elif value.endswith(')'):
        depth = 0
        opener = -1
        for index in range(len(value) - 1, -1, -1):
            if _markdown_character_is_escaped(value, index):
                continue
            char = value[index]
            if char == ')':
                depth += 1
            elif char == '(':
                depth -= 1
                if depth == 0:
                    opener = index
                    break
        if opener > 0 and value[opener - 1].isspace():
            candidate = value[:opener].rstrip()
            if candidate:
                destination = candidate
                title = value[opener + 1:-1]
    if destination.startswith('<') and destination.endswith('>'):
        destination = destination[1:-1]
    return (_unescape_markdown_punctuation(destination), _unescape_markdown_punctuation(title))

def _parse_image_target(raw: str) -> tuple[str, str]:
    return _parse_markdown_target(raw)

def _parenthesis_partners(source: str) -> dict[int, int]:
    """For every unescaped "(" the position of the ")" that closes it, in one
    pass over the text. A target scan per link walked up to 4,000 characters
    for each of 50,000 "[a](" and needed 16 seconds when a ")" lay in reach
    every time; the partner table answers each scan at once (G3-7b)."""
    partners: dict[int, int] = {}
    open_positions: list[int] = []
    cursor = 0
    length = len(source)
    while cursor < length:
        char = source[cursor]
        if char == '\\' and cursor + 1 < length:
            cursor += 2
            continue
        if char == '(':
            open_positions.append(cursor)
        elif char == ')' and open_positions:
            partners[open_positions.pop()] = cursor
        cursor += 1
    return partners

def _markdown_target_end(source: str, target_start: int, partners: dict[int, int] | None=None) -> int:
    """The closing parenthesis of a link or image target, or -1: the partner
    of the "(" before target_start, within 4,000 characters."""
    if partners is None:
        partners = _parenthesis_partners(source)
    end = partners.get(target_start - 1, -1)
    return end if 0 <= end - target_start <= 4000 else -1

def _brackets_balance(source: str, start: int, end: int) -> bool:
    """Whether a link text holds its brackets in pairs. In "[at] … [Seite](url)" the
    "[at]" closes before the link begins, and the link text is only "Seite"."""
    depth = 0
    for char in source[start:end]:
        if char == '[':
            depth += 1
        elif char == ']':
            depth -= 1
            if depth < 0:
                return False
    return depth == 0

def _link_label_end(source: str, label_start: int, partners: dict[int, int]) -> int:
    """Where the text of a link ends: the "](" of an image inside belongs to
    that image, so a logo with words or two images stay in one link (B-1)."""
    at, limit = (label_start, min(len(source), label_start + 1002))
    while at < limit:
        close = source.find('](', at, limit)
        image = source.rfind('![', at, close) if close >= 0 else -1
        if image < 0 or not _brackets_balance(source, image + 2, close):
            return close
        end = target_end_after_title(source, close + 2, _markdown_target_end(source, close + 2, partners), partners)
        if end < 0:
            return close
        after = end + 1
        if source.startswith('{', after):
            attrs_close = source.find('}', after + 1, min(len(source), after + 1002))
            after = attrs_close + 1 if attrs_close >= 0 else after
        limit = min(len(source), limit + after - close)
        at = after
    return -1

def _replace_markdown_links_and_images(text: str, *, image_renderer, link_renderer) -> str:
    """Replace bounded inline links/images with balanced-parenthesis parsing.

    Labels are limited to 1,000 characters, destinations to 4,000 and optional
    attribute blocks to 1,000. The scanner is deterministic and never uses an
    unbounded backtracking expression on imported content.
    """
    source = str(text or '')
    out: list[str] = []
    index = 0
    length = len(source)
    partners = _parenthesis_partners(source)
    while index < length:
        is_image = source.startswith('![', index)
        is_link = source[index] == '[' and (index == 0 or source[index - 1] != '!')
        if not is_image and (not is_link):
            out.append(source[index])
            index += 1
            continue
        label_start = index + (2 if is_image else 1)
        label_search_end = min(length, label_start + 1002)
        label_end = _link_label_end(source, label_start, partners) if is_link else source.find('](', label_start, label_search_end)
        if label_end < 0 or (not is_image and label_end == label_start) or not _brackets_balance(source, label_start, label_end):
            out.append(source[index])
            index += 1
            continue
        target_start = label_end + 2
        target_end = target_end_after_title(source, target_start, _markdown_target_end(source, target_start, partners), partners)
        if target_end < 0 or target_end == target_start:
            out.append(source[index])
            index += 1
            continue
        attrs = ''
        end = target_end + 1
        if end < length and source[end] == '{':
            attrs_end = source.find('}', end + 1, min(length, end + 1002))
            if attrs_end >= 0:
                attrs = source[end + 1:attrs_end]
                end = attrs_end + 1
        label = source[label_start:label_end]
        target = source[target_start:target_end]
        renderer = image_renderer if is_image else link_renderer
        out.append(renderer(label, target, attrs))
        index = end
    return ''.join(out)

# An <a>…</a> typed as HTML; the import of Markdown files finds its links with the same pattern (TP-18).
LEGACY_ANCHOR_RE = re.compile('<a\\s+([^>]{1,1000}+)>(.{0,2000}?)</a>', re.I | re.S)

def _legacy_anchor_to_markdown(m: re.Match[str]) -> str:
    # The tag ends at the ">" behind its attributes, not at one inside a quoted value (TP-14).
    tag = TAG_END_RE.match(f"{m.group(1) or ''}>{m.group(2) or ''}")
    if not tag:
        return m.group(0)
    # Whole names: data-href is no href, data-target no target (TP-7).
    attrs = quoted_attributes(tag.group(1))
    label = html_unescape(tag.string[tag.end():]).strip()
    href = attribute_unescape(attrs.get('href', '')).strip(URL_EDGE)
    if not href:
        return m.group(0)
    # Written as Markdown reads them back: a parenthesis in the address and a lone bracket in the text ended the link early (TP-16).
    href = re.sub('([()\\\\"\'])', '\\\\\\1', href)
    label = label if _brackets_balance(label, 0, len(label)) else re.sub('([\\[\\]])', '\\\\\\1', label)
    attr_parts: list[str] = []
    if attrs.get('target', '').strip() == '_blank':
        attr_parts.append('target=_blank')
    rel_tokens = ' '.join(attrs.get('rel', '').split())
    if rel_tokens:
        attr_parts.append(f'rel="{rel_tokens}"')
    attr_block = '{' + ' '.join(attr_parts) + '}' if attr_parts else ''
    return f'[{label}]({href}){attr_block}'

def _parse_link_attributes(raw_attrs: str) -> tuple[str, str]:
    attrs = html_unescape(raw_attrs or '')
    target = ''
    rel_tokens: list[str] = []
    target_match = re.search('target\\s*=\\s*(?:\\"([^\\"]+)\\"|\'([^\']+)\'|([^\\s}]+))', attrs, flags=re.I)
    if target_match:
        value = next((group for group in target_match.groups() if group), '').strip()
        if value == '_blank':
            target = '_blank'
    rel_match = re.search('rel\\s*=\\s*(?:\\"([^\\"]+)\\"|\'([^\']+)\'|([^\\s}]+))', attrs, flags=re.I)
    if rel_match:
        raw_rel = next((group for group in rel_match.groups() if group), '')
        rel_tokens.extend(re.split('\\s+', raw_rel.strip()))
    allowed = {'nofollow', 'noopener', 'noreferrer', 'sponsored', 'ugc'}
    for token in re.findall('\\b(nofollow|noopener|noreferrer|sponsored|ugc)\\b', attrs, flags=re.I):
        rel_tokens.append(token.lower())
    # rel carries what the author chose, nothing of its own (round M: offers, no defaults).
    unique: list[str] = []
    for token in rel_tokens:
        token = token.lower().strip()
        if token in allowed and token not in unique:
            unique.append(token)
    return (target, ' '.join(unique))

_LINE_BREAK_MARK = '\x00BR\x00'

def _as_space(value: str) -> str:
    """A typed line break is only visible in running text. In code, link and
    image targets, titles, captions, attributes and image descriptions it is
    plain white space."""
    return value.replace(_LINE_BREAK_MARK, ' ')

# Inline code: a run of backticks up to the next run of the same length.
MARKDOWN_CODE_SPAN_RE = re.compile('(?<![`\\\\])(`+)(?!`)(.+?)(?<!`)\\1(?!`)', re.S)
# A backslash in front of a punctuation mark, read after HTML escaping.
_MARKDOWN_ESCAPE_RE = re.compile('\\\\(&lt;|&gt;|&amp;|[!-/:-@\\[-`{-~])')

def _without_comments(text: str, opening: str, closing: str) -> str:
    kept: list[str] = []
    done = 0
    while True:
        start = text.find(opening, done)
        end = text.find(closing, start + len(opening)) if start >= 0 else -1
        if end < 0:
            kept.append(text[done:])
            return ''.join(kept)
        kept.append(text[done:start])
        done = end + len(closing)

def inline_markdown(text: str, config: dict[str, Any] | None=None, *, images: bool=True) -> str:
    """One line of Markdown as HTML. Without images a picture is its alt text: a caption holds no picture (FB-1)."""
    config = config or {}
    # An HTML link typed across lines carries the line-break marker where its
    # tag had white space; inside the tag it is white space again. An HTML
    # link shown in inline code stays as written (PB-6).
    text = outside_code_spans(text, MARKDOWN_CODE_SPAN_RE, lambda value: LEGACY_ANCHOR_RE.sub(_legacy_anchor_to_markdown, re.sub('<a\\b[^>]{0,1000}>', lambda m: _as_space(m.group(0)), value, flags=re.I)))
    # The marks of a hidden comment are no text; a NUL of the text is U+FFFD, no mark of this reader (NG-02).
    text = html.escape(re.sub('\x00BR\x00|\x00', lambda found: found.group(0) if len(found.group(0)) > 1 else '\ufffd', text.replace('\x1a', '')), quote=False)
    code_spans: list[str] = []
    code_texts: list[str] = []

    def stash_code(m: re.Match[str]) -> str:
        code = _as_space(m.group(2))
        if len(code) > 2 and code[0] == ' ' and code[-1] == ' ' and code.strip():
            code = code[1:-1]
        note_code(code)
        code_spans.append(f'<code>{code}</code>')
        code_texts.append(html_unescape(code))
        return f'\x00CODE{len(code_spans) - 1}\x00'

    def code_as_attribute_text(value: str) -> str:
        # Inline code is only put back as <code> in running text. Inside a
        # generated tag it is plain text, escaped like the rest of the value,
        # so its quotes cannot end an attribute and add new ones.
        return re.sub('\x00CODE([0-9]+)\x00', lambda m: html.escape(code_texts[int(m.group(1))], quote=True) if int(m.group(1)) < len(code_texts) else '', value)
    text = MARKDOWN_CODE_SPAN_RE.sub(stash_code, text)
    escapes: list[str] = []

    def stash_escape(m: re.Match[str]) -> str:
        escapes.append(m.group(1))
        return f'\x00ESC{len(escapes) - 1}\x00'

    def escapes_as_source(value: str) -> str:
        # Link targets have their own reading of a backslash.
        return re.sub('\x00ESC([0-9]+)\x00', lambda m: '\\' + escapes[int(m.group(1))], value)

    def escapes_as_text(value: str) -> str:
        return re.sub('\x00ESC([0-9]+)\x00', lambda m: escapes[int(m.group(1))], value)
    text = _MARKDOWN_ESCAPE_RE.sub(stash_escape, text)
    text = _without_comments(text, '&lt;!--', '--&gt;')
    html_tags: list[str] = []

    def _shield(fragment: str) -> str:
        # The emphasis regexes below must not reach into generated attributes:
        # "**" inside a link target became <strong> markup inside the href
        # value. Only the tags are shielded - labels and captions stay outside,
        # so emphasis inside and around them keeps working. Inline code inside
        # a tag becomes escaped text here, for every attribute of every tag.
        html_tags.append(code_as_attribute_text(fragment))
        return f'\x00TAG{len(html_tags) - 1}\x00'

    def img_repl(label: str, raw_target: str, attrs: str, link_open: str='') -> str:
        from .i18n import pt
        label, raw_target, attrs = (escapes_as_text(_as_space(label)), escapes_as_source(_as_space(raw_target)), escapes_as_source(_as_space(attrs)))
        alt = html.escape(html_unescape(label), quote=True)
        if not images:
            return _shield(link_open) + alt + _shield('</a>') if link_open else alt
        src, caption = _parse_image_target(raw_target)
        raw_attrs = html_unescape(attrs or '')
        parsed_attrs: dict[str, str] = {}
        for key, value in re.findall('([a-zA-Z_-]+)\\s*=\\s*([a-zA-Z0-9_-]+)', raw_attrs):
            parsed_attrs[key.lower()] = value.lower()
        size = parsed_attrs.get('size', '')
        if not size:
            for item in re.findall('\\b([a-zA-Z_-]+)\\b', raw_attrs):
                item = item.lower()
                if item in {'original', 'small', 'medium', 'large', 'full'}:
                    size = item
                    break
        if size not in {'original', 'small', 'medium', 'large', 'full'}:
            size = 'original'
        align = parsed_attrs.get('align', '')
        if align not in {'left', 'center', 'right'}:
            align = ''
        zoom = parsed_attrs.get('lightbox', parsed_attrs.get('zoom', 'auto'))
        if zoom not in {'yes', 'no', 'auto'}:
            zoom = 'auto'
        src = safe_url(src)
        cap = html.escape(caption, quote=False) if caption else ''
        figcaption = _shield('<figcaption>') + cap + _shield('</figcaption>') if cap else ''
        zoom_attrs = f' data-lightbox="{zoom}" data-caption="{html.escape(caption, quote=True)}"'
        # The picture's own numbers: the website keeps its place before loading,
        # the feed holds them to the size class (FD-2b, FD-2).
        img_tag = _shield(f'<img src="{src}" alt="{alt}"{size_attributes(src)}>')
        if link_open:
            # A linked image with a size or alignment: its own link instead of enlarging (JP-9).
            img = _shield(link_open) + img_tag + _shield('</a>')
        elif zoom == 'no':
            # "No enlargement" is no link at all. The wrapper keeps the place
            # and size the picture has with a link, in every theme (HB-10).
            img = _shield('<span class="image-zoom-link image-no-zoom" data-lightbox="no">') + img_tag + _shield('</span>')
        else:
            img = _shield(f'''<a class="image-zoom-link" href="{src}" title="{html.escape(pt(config, 'Enlarge image'), quote=True)}"{zoom_attrs}>''') + img_tag + _shield('</a>')
        classes = ['image-block', f'image--{size}']
        if align:
            classes.append(f'image-align-{align}')
        return _shield(f'''<figure class="{' '.join(classes)}">''') + img + figcaption + _shield('</figure>')

    def link_repl(label: str, raw_target: str, attrs: str) -> str:
        raw_target, attrs = (escapes_as_source(_as_space(raw_target)), escapes_as_source(_as_space(attrs)))
        destination, title = _parse_markdown_target(raw_target)
        href = safe_url(destination)
        target, rel = _parse_link_attributes(attrs or '')
        title_attr = f' title="{html.escape(title, quote=True)}"' if title else ''
        target_attr = ' target="_blank"' if target == '_blank' else ''
        rel_attr = f' rel="{html.escape(rel, quote=True)}"' if rel else ''
        link_open = f'<a href="{href}"{title_attr}{target_attr}{rel_attr}>'
        if '![' in label:
            # An image inside a link is part of that link's content: no
            # enlarging, which would be a link inside the link. The one image
            # of a link with a size or alignment is an image block (JP-9).
            images: list[tuple[str, str, str]] = []
            rest = _replace_markdown_links_and_images(label, image_renderer=lambda *found: images.append(found) or '\x00IMG\x00', link_renderer=lambda text, _target, _attrs: text)
            # A caption makes it an image block too: written by hand it was lost (W110-03).
            if rest.strip() == '\x00IMG\x00' and (image_placement_given(html_unescape(escapes_as_source(_as_space(images[0][2])))) or _parse_image_target(escapes_as_source(_as_space(images[0][1])))[1]):
                return img_repl(*images[0], link_open=link_open)
            label = _replace_markdown_links_and_images(label, image_renderer=linked_image, link_renderer=lambda text, _target, _attrs: text)
        return _shield(link_open) + label + _shield('</a>')

    def linked_image(label: str, raw_target: str, _attrs: str) -> str:
        src, _caption = _parse_image_target(escapes_as_source(_as_space(raw_target)))
        alt = html.escape(html_unescape(escapes_as_text(_as_space(label))), quote=True)
        if not images:
            return alt
        return _shield(f'<img src="{safe_url(src)}" alt="{alt}"{size_attributes(safe_url(src))}>')
    text = _replace_markdown_links_and_images(text, image_renderer=img_repl, link_renderer=link_repl)
    # An opening mark needs text behind it and a closing mark text in front of
    # it: "5 * 3 * 2" is a calculation. "++" and "_" also have to stand at the
    # edge of a word: "C++ und G++" and "snake_case" are plain text.
    text = re.sub('\\*\\*\\*(?=\\S)((?:[^*]|\\*(?!\\*))+?)(?<=\\S)\\*\\*\\*', '<em><strong>\\1</strong></em>', text)
    text = re.sub('\\*\\*(?=\\S)((?:[^*]|\\*(?!\\*))+?)(?<=\\S)\\*\\*', '<strong>\\1</strong>', text)
    text = re.sub('(?<![\\w_])___(?=\\S)((?:[^_]|_(?!_))+?)(?<=\\S)___(?![\\w_])', '<em><strong>\\1</strong></em>', text)
    text = re.sub('(?<![\\w_])__(?=\\S)((?:[^_]|_(?!_))*?)(?<![\\w_])_(?=[^\\s_])([^_]+?)(?<=[^\\s_])___(?![\\w_])', '<strong>\\1<em>\\2</em></strong>', text)
    text = re.sub('(?<![\\w_])__(?=\\S)((?:[^_]|_(?!_))+?)(?<=\\S)__(?![\\w_])', '<strong>\\1</strong>', text)
    text = re.sub('~~(?=\\S)((?:[^~]|~(?!~))+?)(?<=\\S)~~', '<s>\\1</s>', text)
    text = re.sub('(?<![\\w+])\\+\\+(?=[^\\s+])((?:[^+]|\\+(?!\\+))+?)(?<=[^\\s+])\\+\\+(?![\\w+])', '<u>\\1</u>', text)
    text = re.sub('(?<!\\*)\\*(?=[^\\s*])([^*]+?)(?<=[^\\s*])\\*(?!\\*)', '<em>\\1</em>', text)
    text = re.sub('(?<![\\w_])_(?=[^\\s_])([^_]+?)(?<=[^\\s_])_(?![\\w_])', '<em>\\1</em>', text)
    if '<' in text:
        text = nest_inline_tags(text, html_tags)
    if escapes:
        text = escapes_as_text(text)
    if html_tags:
        text = re.sub('\x00TAG([0-9]+)\x00', lambda m: html_tags[int(m.group(1))] if int(m.group(1)) < len(html_tags) else m.group(0), text)
    if code_spans:
        text = re.sub('\x00CODE([0-9]+)\x00', lambda m: code_spans[int(m.group(1))] if int(m.group(1)) < len(code_spans) else m.group(0), text)
    return text

def _looks_like_table_row(line: str) -> bool:
    """A table header: at least one column named."""
    stripped = line.strip()
    if '|' not in stripped or stripped.startswith('!'):
        return False
    return any(_table_cells(stripped))

def _looks_like_table_body_row(line: str) -> bool:
    """A row inside a table: any cell may be empty, and a short row is filled up. A heading, a quote or a list item begins
    a block of its own, | in it or not: "## Obst | Gemüse" was a row (NE-02). A line that would open a fence, after
    quote marks too, stays a row: as a fence its comment showed (VA-01)."""
    stripped = line.strip()
    if '|' not in stripped or stripped.startswith('!') or _code_fence(line[_quote_marks(line)[1]:]):
        return '|' in stripped and not stripped.startswith('!')
    return not (stripped.startswith('>') or _HEADING_RE.match(stripped) or _LIST_ITEM_RE.match(line.expandtabs(4)))  # a tab as the editor reads it (NE-07)

def _looks_like_table_separator(line: str) -> bool:
    stripped = line.strip()
    if '|' not in stripped:
        return False
    cells = _table_cells(stripped)
    return bool(cells) and all((re.match('^:?-+:?$', cell or '') for cell in cells))

def _table_cells(line: str) -> list[str]:
    """The cells of a table line; a pipe with a backslash is a pipe in a cell, one with two parts them (WD-02)."""
    stripped, cells, start = line.strip(), [], 0
    for pipe in _CELL_PIPE_RE.finditer(stripped):
        cells.append(stripped[start:pipe.end() - 1])
        start = pipe.end()
    cells.append(stripped[start:])
    if len(cells) > 1 and not cells[0].strip():
        cells = cells[1:]
    if len(cells) > 1 and not cells[-1].strip():
        cells = cells[:-1]
    return [cell.strip().replace('\\|', '|') for cell in cells]

def _table_starts_at(lines: list[str], index: int) -> bool:
    """A header line and a separator line with as many columns."""
    if index + 1 >= len(lines) or not _looks_like_table_row(lines[index]) or not _looks_like_table_separator(lines[index + 1]):
        return False
    return len(_table_cells(lines[index])) == len(_table_cells(lines[index + 1]))

def _code_fence(line: str) -> tuple[int, str, str] | None:
    """Indentation, mark and info text when a line is a code fence."""
    match = _CODE_FENCE_RE.match(line.expandtabs(4))
    if not match or (match.group(2)[0] == '`' and '`' in match.group(3)):
        return None
    return (len(match.group(1)), match.group(2), match.group(3))

def _closes_code_fence(fence: tuple[int, str, str] | None, opening: str) -> bool:
    return bool(fence) and fence[1][0] == opening[0] and len(fence[1]) >= len(opening) and not fence[2]
MISSING_MEDIA_MARKER_RE = re.compile('\\[(?:WordPress-Bild nicht im Export enthalten|WordPress image not included in the export|Externes Bild nicht übernommen|External image not imported|Ghost-Bild nicht übernommen|Ghost image not imported|WordPress-Galerie nicht automatisch übernommen|WordPress gallery not imported automatically|Bild nicht übernommen|Image not imported|Datei nicht übernommen|File not imported):\\s*[^\\]]+\\]')

def strip_public_missing_media_markers(markdown: str) -> str:
    """Remove foreign-import missing-media markers from public rendering.

    The markers stay in Markdown/editor/report context so admins can find and
    fix them, but visitors should not see technical migration placeholders.
    Covers all image/gallery markers (WordPress, Ghost, external, Markdown-ZIP).
    The shortcode marker stays visible on purpose: it replaces content, not
    just an image, and must not disappear silently. A note shown as code is an
    example, not a note (HB-20).
    """
    from .import_markdown import _outside_markdown_code
    text = str(markdown or '')
    if MISSING_MEDIA_MARKER_RE.search(text):
        text = _outside_markdown_code(text, lambda part: without_notes(part, MISSING_MEDIA_MARKER_RE))
    return text.strip()

def missing_media_marker_count(markdown: str) -> int:
    """How many import notes a text holds, read the way the website reads it."""
    from .import_markdown import _outside_markdown_code
    text = str(markdown or '')
    if not MISSING_MEDIA_MARKER_RE.search(text):
        return 0
    found: list[str] = []

    def note(part: str) -> str:
        found.extend(MISSING_MEDIA_MARKER_RE.findall(part))
        return part
    _outside_markdown_code(text, note)
    return len(found)

def _inline_with_line_breaks(lines: list[str], config: dict[str, Any]) -> str:
    """Render the lines of one block, keeping each typed line break.

    The lines are rendered together, so bold text or a link may run across a
    break, and only then is each break turned into ``<br>``. Breaks inside
    code, targets and attributes were already made spaces by ``_as_space``.
    """
    rendered = inline_markdown(_LINE_BREAK_MARK.join(lines), config)
    return rendered.replace(_LINE_BREAK_MARK, '<br>\n')

_CODE_FENCE_RE = re.compile('^( *)(`{3,}|~{3,})[ \\t]*(.*?)[ \\t]*$')
# A list item: indentation, marker (with the number of a numbered item) and text.
_BREAK_AT_FIGURE_RE = re.compile('<br>\\n(?=<figure\\b)|(?<=</figure>)<br>\\n')
_LIST_ITEM_RE = re.compile('^( *)([-*+]|(\\d{1,9})[.)])\\s+(.*\\S)\\s*$')
# A rule and a heading, read from a stripped line; the comment reading uses them too (mask_comments).
_HR_RE = re.compile('^([-*_])(?:[ \\t]*\\1){2,}$')
_HEADING_RE = re.compile('^(#{1,6})\\s+(.+)$')
_FIGURE_RE = re.compile('<figure\\b.*?</figure>', re.S)
_TABLE_FILL_LIMIT = 10_000

def markdown_to_html(markdown: str, config: dict[str, Any] | None=None) -> str:
    config, markdown = config or {}, str(markdown or '').replace('\x00', '\ufffd')  # "\x00ESC999\x00" of a file: a server error (NG-02)
    if str(config.get('show_missing_media_placeholders') or 'no').lower() != 'yes':
        markdown = strip_public_missing_media_markers(markdown)
    used_ids = _HEADING_IDS.set(set())
    try:
        return _markdown_blocks(markdown, config, 0)
    finally:
        _HEADING_IDS.reset(used_ids)

# Deep enough for any quote written by hand, flat enough for the call stack.
_MAX_QUOTE_DEPTH = 16

def _markdown_blocks(markdown: str, config: dict[str, Any], depth: int, read: list[str] | None = None) -> str:
    # The comments the website hides are read once, for the whole text; a quote's lines come read, as the lines read.
    lines = read if read is not None else comment_free_lines(markdown) if depth == 0 else markdown.replace('\r\n', '\n').split('\n')
    out: list[str] = []
    paragraph: list[str] = []
    in_code = False
    code_lang = ''
    code_mark = ''
    code_indent = 0
    code_lines: list[str] = []
    # Open lists, outermost first: kind, column of the marker, open item and
    # the item's text lines not yet written.
    lists: list[dict[str, Any]] = []

    def flush_paragraph() -> None:
        nonlocal paragraph
        if paragraph:
            out.append(_paragraphs_around_figures(_inline_with_line_breaks([p.replace('\x1a', '').strip() for p in paragraph], config)))
            paragraph = []

    def flush_item_text(level: dict[str, Any]) -> None:
        if level['text']:
            rendered = _BREAK_AT_FIGURE_RE.sub('\n', _inline_with_line_breaks(level['text'], config))
            if level['paragraph']:
                out.append(_paragraphs_around_figures(rendered))  # a picture in it is a block of its own, as in a paragraph (NG-01)
            elif len(out) - 1 == level['item'] and out[-1] == '<li>':
                out[-1] = '<li>' + rendered
            else:
                out.append(rendered)
            level['text'] = []
            level['paragraph'] = False

    def close_item(level: dict[str, Any]) -> None:
        if level['item'] is None:
            return
        flush_item_text(level)
        if len(out) - 1 == level['item']:
            out[-1] += '</li>'
        else:
            out.append('</li>')
        level['item'] = None

    def close_level() -> None:
        level = lists.pop()
        close_item(level)
        out.append(f"</{level['kind']}>")

    def close_list() -> None:
        while lists:
            close_level()

    def add_list_item(indent: int, kind: str, number: str | None, text: str) -> None:
        sibling = False
        if lists and indent < lists[-1]['indent'] + 2:
            while len(lists) > 1 and indent < lists[-1]['indent']:
                close_level()
            if lists[-1]['kind'] == kind:
                close_item(lists[-1])
                sibling = True
            else:
                close_level()
        if not sibling:
            if lists:
                flush_item_text(lists[-1])
            start = int(number) if number is not None else 1
            out.append(f'<ol start="{start}">' if kind == 'ol' and start != 1 else f'<{kind}>')
            lists.append({'kind': kind, 'indent': indent, 'item': None, 'text': [], 'paragraph': False, 'gap': False})
        out.append('<li>')
        lists[-1].update(item=len(out) - 1, text=[text], paragraph=False, gap=False)

    def continues_list(index: int) -> bool:
        """Whether the line at ``index`` belongs to the open lists."""
        while index < len(lines) and not lines[index].strip():
            index += 1
        if index >= len(lines):
            return False
        candidate = lines[index].expandtabs(4)
        indent = len(candidate) - len(candidate.lstrip(' '))
        return bool(_LIST_ITEM_RE.match(candidate)) or indent >= lists[0]['indent'] + 2

    def enter_item_or_close_list(indent: int) -> None:
        """A block indented under an open list item stays in that item."""
        if lists and indent >= lists[0]['indent'] + 2:
            while len(lists) > 1 and indent < lists[-1]['indent'] + 2:
                close_level()
            flush_item_text(lists[-1])
            return
        close_list()

    def render_table(start_index: int) -> int:
        header = _table_cells(lines[start_index])
        rows: list[list[str]] = []
        i = start_index + 2
        while i < len(lines) and _looks_like_table_body_row(lines[i]):
            rows.append(_table_cells(lines[i]))
            i += 1
        col_count = max([len(header)] + [len(row) for row in rows])
        # Short rows are filled up to the widest one - unless that would add more empty cells than a page can
        # carry: 6 KB of uneven rows made 2.9 MB of HTML (WK-002). Then each row keeps its own cells.
        filled = col_count * (len(rows) + 1) - len(header) - sum(len(row) for row in rows) <= _TABLE_FILL_LIMIT

        def pad(cells: list[str]) -> list[str]:
            return cells + [''] * (col_count - len(cells)) if filled else cells
        marks = _table_cells(lines[start_index + 1])

        def cell(name: str, column: int, text: str) -> str:
            # ":---:" centres a column and "---:" sets it to the right, as the separator line says (FT-10).
            mark = marks[column] if column < len(marks) else ''
            align = ('center' if mark.startswith(':') else 'right') if mark.endswith(':') else ''
            return (f'<{name} style="text-align:{align}">' if align else f'<{name}>') + inline_markdown(text, config) + f'</{name}>'
        parts = ['<table><thead><tr>']
        parts.extend(cell('th', column, text) for column, text in enumerate(pad(header)))
        parts.append('</tr></thead>')
        if rows:
            parts.append('<tbody>')
            for row in rows:
                parts.append('<tr>')
                parts.extend(cell('td', column, text) for column, text in enumerate(pad(row)))
                parts.append('</tr>')
            parts.append('</tbody>')
        parts.append('</table>')
        out.append(''.join(parts))
        return i
    i = 0
    while i < len(lines):
        raw = lines[i]
        line = raw.rstrip('\n')
        fence = _code_fence(line)
        if in_code:
            if _closes_code_fence(fence, code_mark):
                note_code(code_lang + '\n'.join(code_lines))
                code = html.escape('\n'.join(code_lines))
                cls = f' class="language-{html.escape(code_lang, quote=True)}"' if code_lang else ''
                out.append(f'<pre><code{cls}>{code}</code></pre>')
                in_code = False
                code_lang = ''
            else:
                expanded = line.expandtabs(4) if code_indent else line
                removable = len(expanded) - len(expanded.lstrip(' '))
                code_lines.append(expanded[min(code_indent, removable):])
            i += 1
            continue
        if fence:
            flush_paragraph()
            enter_item_or_close_list(fence[0])
            in_code = True
            code_indent, code_mark, code_lang = fence
            code_lines = []
            i += 1
            continue
        stripped = line.strip()
        if not stripped:
            flush_paragraph()
            # Only the first of several blank lines decides whether the list goes on.
            if lists and lines[i - 1].strip():
                if continues_list(i + 1):
                    lists[-1]['gap'] = True
                else:
                    close_list()
            i += 1
            continue
        # A heading, a rule or a table indented under a list item stays in it, as a fence or a quote does (WD-03).
        indent = len(line.expandtabs(4)) - len(line.expandtabs(4).lstrip(' '))
        if _table_starts_at(lines, i):
            flush_paragraph()
            enter_item_or_close_list(indent)
            i = render_table(i)
            continue
        if _HR_RE.match(stripped):
            flush_paragraph()
            enter_item_or_close_list(indent)
            out.append('<hr>')
            i += 1
            continue
        m = _HEADING_RE.match(stripped)
        if m:
            flush_paragraph()
            enter_item_or_close_list(indent)
            level = len(m.group(1))
            text, anchor = split_heading_id(m.group(2).strip())
            # A picture is a block of its own, as in a paragraph: inside the heading it made invalid HTML
            # (WK-003). It follows the heading, in its order; a heading of a picture alone keeps its alt text. A
            # picture in a link stays in the heading, and is what it shows: read as empty, it became its alt text (WK-006).
            rendered = inline_markdown(text, config)
            figures = _FIGURE_RE.findall(rendered)
            shown = re.sub('\\s*<figure\\b.*?</figure>\\s*', ' ', rendered, flags=re.S).strip() if figures else rendered
            if figures and not re.sub('<[^>]*>', '', shown).strip() and '<img' not in shown:
                shown = inline_markdown(text, config, images=False)
            out.append(f'<h{level}{heading_id_attribute(anchor)}>' + shown + f'</h{level}>')
            out.extend(figures)
            i += 1
            continue
        if stripped.startswith('>'):
            quote_end = i
            quote_lines = []
            while quote_end < len(lines) and lines[quote_end].strip().startswith('>'):
                content = lines[quote_end].strip()[1:]
                quote_lines.append(content[1:] if content.startswith(' ') else content)
                quote_end += 1
            if any(content.strip() for content in quote_lines):
                flush_paragraph()
                enter_item_or_close_list(len(line.expandtabs(4)) - len(line.expandtabs(4).lstrip(' ')))
                if depth < _MAX_QUOTE_DEPTH:
                    inner = _markdown_blocks('\n'.join(quote_lines), config, depth + 1)
                else:
                    inner = _paragraphs_around_figures(_inline_with_line_breaks([content.strip() for content in quote_lines], config))
                out.append('<blockquote>' + inner + '</blockquote>')
                i = quote_end
                continue
            close_list()
            paragraph.extend(lines[i:quote_end])
            i = quote_end
            continue
        item = _LIST_ITEM_RE.match(line.expandtabs(4))
        if item:
            flush_paragraph()
            add_list_item(len(item.group(1)), 'ol' if item.group(3) is not None else 'ul', item.group(3), item.group(4).strip())
            i += 1
            continue
        if lists:
            expanded = line.expandtabs(4)
            indent = len(expanded) - len(expanded.lstrip(' '))
            if indent >= lists[0]['indent'] + 2 and not paragraph:
                while len(lists) > 1 and indent < lists[-1]['indent'] + 2:
                    close_level()
                level = lists[-1]
                if level['gap']:
                    level['gap'] = False
                    flush_item_text(level)
                    level['paragraph'] = True
                level['text'].append(stripped)
                i += 1
                continue
        close_list()
        paragraph.append(raw)
        i += 1
    if in_code:
        note_code(code_lang + '\n'.join(code_lines))
        code = html.escape('\n'.join(code_lines))
        cls = f' class="language-{html.escape(code_lang, quote=True)}"' if code_lang else ''
        out.append(f'<pre><code{cls}>{code}</code></pre>')
    flush_paragraph()
    close_list()
    return '\n'.join(out)

_NO_EXCERPT_TAGS = {'pre', 'figure'}
_INLINE_TEXT_TAGS = {'a', 'strong', 'em', 's', 'u', 'code', 'img'}

class _VisibleTextParser(BoundedReferenceFeed, HTMLParser):
    """The running text of rendered Markdown, as a reader sees it."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self.hidden = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in _NO_EXCERPT_TAGS:
            self.hidden += 1
        elif tag not in _INLINE_TEXT_TAGS:
            self.parts.append(' ')

    def handle_endtag(self, tag: str) -> None:
        if tag in _NO_EXCERPT_TAGS:
            self.hidden = max(0, self.hidden - 1)
        elif tag not in _INLINE_TEXT_TAGS:
            self.parts.append(' ')

    def handle_data(self, data: str) -> None:
        if not self.hidden:
            self.parts.append(data)

def markdown_visible_words(markdown: str) -> list[str]:
    """The words of rendered Markdown with their punctuation, without code blocks and images."""
    from .rendered_text import rendered_reading
    return list(rendered_reading(markdown)[0])

def first_words(text: str, n: int=28) -> str:
    """The first words as a reader sees them, punctuation included. Read from
    the whole text: its start alone turned a long comment the website hides
    into an open one, and its words became the automatic excerpt (PN-2). The
    reading time renders the whole text anyway, and the rendering is shared."""
    words = markdown_visible_words(str(text or ''))
    return ' '.join(words[:n]) + (' …' if len(words) > n else '')

def plain_words(markdown: str) -> list[str]:
    """The words of the search index and the reading time: the text the website
    shows, without code blocks and images. A pattern of its own took the words
    of a comment the website hides, <!-- a <b> c -->, and left out a visible
    <special> (C1)."""
    from .rendered_text import bare_words
    return bare_words(' '.join(markdown_visible_words(markdown)))
