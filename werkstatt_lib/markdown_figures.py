"""Paragraphs around the image figures of rendered Markdown, and the ids of headings."""
from __future__ import annotations

import contextvars
import html
import re

# A title in quotes after the address may hold a lone ")" or "(": the target
# ends after the closing quote, not where the pairing of the whole text puts
# the parenthesis (KL-1). Read as the editor's markdownTargetEnd reads it: the
# address has no blank, or stands in <…> (here already written as &lt;…&gt;),
# and may hold parentheses in parentheses at any depth (PB-5). A line break
# before the title is a blank, also as the marker of the block renderer (PB-4).
_ANGLE_ADDRESS_RE = re.compile(r'<[^<>\n]*>|&lt;(?:(?!&gt;)[^<>\n])*&gt;')
_BLANK_RE = re.compile('\\s|\x00BR\x00')

def _blank_at(source: str, at: int) -> int:
    """The length of the blank (or line-break marker) at ``at``, else 0."""
    found = _BLANK_RE.match(source, at)
    return found.end() - at if found else 0

def target_end_after_title(source: str, target_start: int, paired_end: int, partners: dict[int, int] | None=None) -> int:
    """The ")" that ends a link or image target holding a quoted title, or
    paired_end, the end the parenthesis pairing found, without such a title.
    ``partners`` is the pairing of all parentheses of ``source``: a "(" in
    the address is skipped to its partner, so a scan stays short (G3-7b)."""
    if partners is None:
        from .markdown import _parenthesis_partners
        partners = _parenthesis_partners(source)
    limit = min(len(source), target_start + 4000)
    at = target_start
    while at < limit and _blank_at(source, at):
        at += _blank_at(source, at)
    angle = _ANGLE_ADDRESS_RE.match(source, at, limit)
    if angle and angle.end() < limit and not _blank_at(source, angle.end()):
        angle = None  # "<a>b" is an address without a blank, not one in <…>
    stop = angle.end() if angle else limit
    cursor = at
    while cursor < stop:
        char = source[cursor]
        if char == '\\':
            cursor += 1 if _blank_at(source, cursor + 1) else 2  # a blank stays a blank to the editor
        elif char == ')':
            return paired_end
        elif char == '(':
            close = partners.get(cursor, limit)
            if close >= stop or (not angle and _BLANK_RE.search(source, cursor, close)):
                return paired_end
            cursor = close + 1
        elif not angle and _blank_at(source, cursor):
            break
        else:
            cursor += 1
    gap = cursor
    while gap < limit and _blank_at(source, gap):
        gap += _blank_at(source, gap)
    if cursor == at or gap == cursor or gap >= limit or source[gap] not in '"\'':
        return paired_end
    close = gap
    while True:
        close = source.find(source[gap], close + 1, limit)
        if close < 0:
            return paired_end
        backslashes = len(source[:close]) - len(source[:close].rstrip('\\'))
        if not backslashes % 2:
            break
    after = close + 1
    while after < limit and source[after] in ' \t':
        after += 1
    return after if after < limit and source[after] == ')' else paired_end

# Between the parts of a note on a file an import left out.
NOTE_PART_SEPARATOR = ' \u00b7 '

def note_text(value: str) -> str:
    """What a reference said, as text in the note on a file an import left
    out: on one line and whole. It is text, not HTML: read as HTML,
    title="siehe <a href" lost its end, under one Python and not under
    another (TP-19). And the note stays one note: a bracket would end it, a
    backtick would open code in the middle of it and a "|" would split it
    over the cells of a table - visitors then read its pieces (TP-20).
    A backslash stays one: in front of a punctuation mark and at the end it
    is written twice, as Markdown reads a single one back. Cut off at the
    end, "Pfad C:\\" arrived as "Pfad C:" (TP-22)."""
    text = ' '.join(str(value or '').split()).replace('[', '(').replace(']', ')')
    text = re.sub('\\\\(?=[!-/:-@\\[-`{-~]|$)', '\\\\\\\\', text)
    return re.sub('([`|])', '\\\\\\1', text)

def without_notes(part: str, note: re.Pattern[str]) -> str:
    """A text without its import notes, and without a link that held nothing
    but such notes: left behind as "[](address)" it was no link any more and
    stood on the page as it was typed (TP-12). The address stays in the
    Markdown, for the day the picture is put in."""
    marked = note.sub('\x01', part)
    if '\x01](' in marked or re.search('\x01\\s+\\]\\(', marked):
        from .markdown import _markdown_target_end, _parenthesis_partners
        partners = _parenthesis_partners(marked)
        kept: list[str] = []
        done = 0
        for shell in re.finditer('\\[[\x01\\s]*\x01[\x01\\s]*\\]\\(', marked):
            end = target_end_after_title(marked, shell.end(), _markdown_target_end(marked, shell.end(), partners), partners)
            if shell.start() < done or end < 0:
                continue
            attrs = marked.find('}', end + 2, end + 1003) if marked.startswith('{', end + 1) else -1
            kept.append(marked[done:shell.start()])
            done = (attrs if attrs >= 0 else end) + 1
        marked = ''.join(kept) + marked[done:]
    return marked.replace('\x01', '')

def outside_code_spans(text: str, code_span: re.Pattern[str], transform) -> str:
    """``transform`` applied to ``text`` with its inline code set aside and
    put back after: an HTML link shown as an example in code is not a link
    to turn into Markdown (PB-6)."""
    spans: list[str] = []
    shielded = code_span.sub(lambda m: spans.append(m.group(0)) or f'\x00RAW{len(spans) - 1}\x00', text)
    return re.sub('\x00RAW([0-9]+)\x00', lambda m: spans[int(m.group(1))] if int(m.group(1)) < len(spans) else m.group(0), transform(shielded))

# Ids the templates give parts of every page; a heading taking one broke the
# skip link or the lightbox, so it keeps its text without the id (N8-6).
RESERVED_PAGE_IDS = frozenset({'inhalt', 'wsHeaderActions', 'wsLightbox', 'wsLightboxCaption', 'wsSearchForm', 'wsSearchInput', 'wsSearchStatus', 'wsSearchResults'})
# "## Title {#id}" as in PHP Markdown Extra and Pandoc: a blank before the
# brace, and only letters, digits and _ . : - in the id.
HEADING_ID_RE = re.compile('^(.*?\\S)[ \\t]+\\{#(\\w[\\w.:-]{0,199})\\}$')
_HEADING_IDS: contextvars.ContextVar[set[str] | None] = contextvars.ContextVar('heading_ids', default=None)

def split_heading_id(text: str) -> tuple[str, str]:
    """The text of a heading and the id written behind it, or '' for none."""
    match = HEADING_ID_RE.match(text)
    return (match.group(1), match.group(2)) if match else (text, '')

def heading_id_attribute(anchor: str) -> str:
    """The id attribute for a heading: none for an id of the page itself or
    one a heading before it in the same text already has."""
    used = _HEADING_IDS.get()
    if not anchor or anchor in RESERVED_PAGE_IDS or (used is not None and anchor in used):
        return ''
    if used is not None:
        used.add(anchor)
    return f' id="{html.escape(anchor, quote=True)}"'

_IMAGE_SIZES = ('original', 'small', 'medium', 'large', 'full')

def image_placement_given(attrs: str) -> bool:
    """Whether the braces behind an image name a size or an alignment, read
    like the image renderer reads them: size=…, a bare size word, align=…."""
    pairs = {key.lower(): value.lower() for key, value in re.findall('([a-zA-Z_-]+)\\s*=\\s*([a-zA-Z0-9_-]+)', attrs or '')}
    size = pairs.get('size', '') or next((word for word in (item.lower() for item in re.findall('\\b([a-zA-Z_-]+)\\b', attrs or '')) if word in _IMAGE_SIZES), '')
    return size in _IMAGE_SIZES or pairs.get('align', '') in ('left', 'center', 'right')

_FIGURE_BLOCK_RE = re.compile('<figure\\b.*?</figure>', re.S)
_INLINE_TAG_RE = re.compile('<(/?)([a-zA-Z][a-zA-Z0-9]*)\\b[^>]*>')
_LEADING_BREAKS_RE = re.compile('^(?:\\s|<br>)+')
_EMPTY_EMPHASIS_RE = re.compile('<(strong|em|s|u)>(\\s*)</\\1>')
_LEADING_EMPHASIS_RE = re.compile('(?:<(?:strong|em|s|u)>)+')
_CLOSING_EMPHASIS = ('</strong>', '</em>', '</s>', '</u>')

def _strip_edge_breaks(text: str) -> str:
    """Text without blank space and <br> at either edge. One pattern for both
    edges tried the end from every blank inside and took seconds for a long
    run of spaces before a picture (N2-11)."""
    text = _LEADING_BREAKS_RE.sub('', text).rstrip()
    while text.endswith('<br>'):
        text = text[:-4].rstrip()
    return text

def _without_blanks_inside_the_edges(text: str) -> str:
    """No blank between the emphasis that begins a paragraph and its first word, nor before the one that ends it.
    Step by step from both edges: a pattern for the end tried it from every blank inside (N2-11)."""
    leading = _LEADING_EMPHASIS_RE.match(text)
    if leading:
        text = leading.group(0) + text[leading.end():].lstrip()
    end = len(text)
    while text.endswith(_CLOSING_EMPHASIS, 0, end):
        end = text.rindex('<', 0, end)
    return text[:end].rstrip() + text[end:] if end < len(text) else text

def _paragraphs_around_figures(rendered: str) -> str:
    """Paragraph markup in which every image figure stands as its own block.

    A <figure> may not stand inside a <p> (PUB-03). The text around an image
    becomes a paragraph of its own; inline elements open across the image are
    closed before it and opened again after it, as a browser rebuilds the page.
    A paragraph that is one image stays that image alone; an emphasis around
    nothing but the image leaves no empty pair in the text beside it.
    """
    if '<figure' not in rendered:
        return '<p>' + rendered + '</p>'
    blocks: list[str] = []
    open_tags: list[tuple[str, str]] = []
    done = 0
    for figure in [*_FIGURE_BLOCK_RE.finditer(rendered), None]:
        end = figure.start() if figure else len(rendered)
        text = _strip_edge_breaks(rendered[done:end])
        reopen = ''.join(tag for _, tag in open_tags)
        for tag in _INLINE_TAG_RE.finditer(text):
            name = tag.group(2).lower()
            if name in ('br', 'img', 'wbr'):
                continue
            if not tag.group(1):
                open_tags.append((name, tag.group(0)))
            elif open_tags and open_tags[-1][0] == name:
                open_tags.pop()
        # A picture inside a link is content too: beside an image block it was
        # taken for nothing and left out of the page (TP-9).
        if _INLINE_TAG_RE.sub('', text).strip() or '<img' in text:
            text = reopen + text + ''.join(f'</{name}>' for name, _ in reversed(open_tags))
            while _EMPTY_EMPHASIS_RE.search(text):
                # An emphasis that held nothing but the image holds nothing in the text around it (FT-52).
                text = _EMPTY_EMPHASIS_RE.sub('\\2', text)
            blocks.append('<p>' + _without_blanks_inside_the_edges(_strip_edge_breaks(text)) + '</p>')
        if figure:
            blocks.append(figure.group(0))
            done = figure.end()
    return '\n'.join(blocks)

_NESTING_TAG_RE = re.compile('<(/?)(strong|em|s|u)>|\x00TAG([0-9]+)\x00')

def nest_inline_tags(text: str, shielded: list[str]) -> str:
    """The emphasis that began last ends first, and none reaches across the edge of a link (FT-50, FT-51).

    The marks of Markdown are read one kind after the other: "***a** b*" came out as
    <strong><em>a</strong> b</em>. Every letter keeps the emphasis it has. Marks that began together change
    places, the others end and begin again; at the edge of a link or a caption they end and begin again too."""
    out: list[str] = []
    stack: list[list] = []  # [name, place of the opening tag in out]; the element of a link or image has no name

    def begin(name: str) -> None:
        stack.append([name, len(out)])
        out.append(f'<{name}>')

    def end() -> None:
        name, place = stack.pop()
        if place == len(out) - 1:
            out.pop()  # nothing stands in it
        else:
            out.append(f'</{name}>')
    at = 0
    for found in _NESTING_TAG_RE.finditer(text):
        if found.start() > at:
            out.append(text[at:found.start()])
        at = found.end()
        closing, name, number = found.groups()
        if number is not None:
            tag = shielded[int(number)] if int(number) < len(shielded) else ''
            if tag.startswith('</'):
                inside = [entry[0] for entry in stack[max((i for i, entry in enumerate(stack) if not entry[0]), default=-1) + 1:]]
                for _ in inside:
                    end()
                if stack:
                    stack.pop()
                out.append(found.group(0))
                for name in inside:
                    begin(name)
            else:
                if not tag.startswith('<img'):
                    stack.append(['', len(out)])
                out.append(found.group(0))
            continue
        if not closing:
            begin(name)
            continue
        depth = max((i for i, entry in enumerate(stack) if entry[0] == name), default=-1)
        if depth < 0:
            out.append(found.group(0))
            continue
        while any(not entry[0] for entry in stack[depth + 1:]):
            # It began in front of a link and ends inside: it ends in front of the link and begins again in it.
            edge = next(i for i in range(depth + 1, len(stack)) if not stack[i][0])
            moved, place, ends = stack[depth:edge], stack[edge][1], ''
            front = place
            for entry in reversed(moved):
                while front and not out[front - 1]:
                    front -= 1
                if entry[1] == front - 1 and not ends:
                    out[entry[1]], front = '', front - 1  # directly in front of the link: it simply begins inside
                else:
                    ends += f'</{entry[0]}>'
            earlier, mark, tag = out[place].rpartition('\x00TAG')
            out[place] = earlier + ends + mark + tag  # behind what ended here before: that began later
            out[place + 1:place + 1] = [f'<{entry[0]}>' for entry in moved]
            for entry in stack[edge + 1:]:
                entry[1] += len(moved)
            stack[depth:edge + 1] = [stack[edge], *([entry[0], place + 1 + i] for i, entry in enumerate(moved))]
            depth += 1
        above, first = stack[depth + 1:], stack[depth][1]
        if above and all(entry[1] == first + 1 + i for i, entry in enumerate(above)):
            for i, entry in enumerate(above):
                out[first + i], entry[1] = f'<{entry[0]}>', first + i
            out[first + len(above)] = f'<{name}>'
            stack.append([stack.pop(depth)[0], first + len(above)])
            end()
        else:
            for _ in above:
                end()
            end()
            for entry in above:
                begin(entry[0])
    out.append(text[at:])
    return ''.join(out)
