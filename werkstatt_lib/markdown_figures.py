# SPDX-License-Identifier: AGPL-3.0-only
# Werkstatt – © 2026 Jools – https://kjojo.de
# GNU AGPL v3 with additional terms under section 7, see LICENSE
"""Paragraphs around the image figures of rendered Markdown, the ids of headings, and the comments the website hides."""
from __future__ import annotations

import contextvars
import html
import itertools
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



_BACKTICKS_RE = re.compile('`+')
_ESCAPE_RE = re.compile('\\\\[!-/:-@\\[-`{-~]')
# A pipe that parts table cells: one behind an even number of backslashes, \\| too (WD-02).
_CELL_PIPE_RE = re.compile('(?<!\\\\)(?:\\\\\\\\)*\\|')
_OPENER_RE = re.compile('<!--')
# While checked_comments renders to check: the tags it set, and those the renderer read as code (note_code).
_CODE_PROBE: contextvars.ContextVar[tuple[frozenset[str], set[str]] | None] = contextvars.ContextVar('code_probe', default=None)


def note_code(text: str) -> None:
    """The renderer reads text as code - a code span, also in an image's alt
    text or a link's title, or a fenced block with its info text."""
    probe = _CODE_PROBE.get()
    if probe:
        probe[1].update(probe[0].intersection(text))


def _quote_marks(line: str, most: int = -1) -> tuple[int, int]:
    """How many quote marks a line starts with (at most most) and where the
    text after them begins, as the renderer takes them off ("> " or ">")."""
    depth = at = 0
    while depth != most:
        rest = line[at:].lstrip()
        if not rest.startswith('>'):
            break
        at = len(line) - len(rest) + 1
        at += line[at:at + 1] == ' '
        depth += 1
    return depth, at


def mask_comments(markdown: str, forced: frozenset[int] = frozenset(), kept: list[int] | None = None) -> str:
    """The text with each HTML comment the website hides made of "\x1a", its
    line breaks and every other character where they were; for the website,
    the import and the editor (markdownCommentMask) alike. Read from the
    start, what opens first wins: a comment runs to the next "-->" over
    lines, tables and quotes; code is read in the blocks the renderer makes,
    so "<!--" in it is text - a fence after the marks of a quote and ending
    with it, a code span inside its paragraph, list item, heading or table
    cell. Guessing those blocks let code run over a heading and a comment
    show, and missed a fence in a quote (WK-01, RN-01..03, NN-01, NN-05,
    NN-06, NN-09, T-02, T-05, D-01, D-02). forced: where a comment starts
    though this reading takes it for code; kept learns each "<!--" read as
    code (comment_free_lines lets the renderer check them)."""
    from .markdown import _HEADING_RE, _HR_RE, _LIST_ITEM_RE, _closes_code_fence, _code_fence, _looks_like_table_body_row, _table_starts_at
    text = str(markdown or '').replace('\r\n', '\n')
    if '<!--' not in text:
        return text
    out, lines, last_close = list(text), text.split('\n'), text.rfind('-->')
    starts = [0]
    for line in lines[:-1]:
        starts.append(starts[-1] + len(line) + 1)
    marks = [_quote_marks(line) for line in lines]
    content = [line[at:] for line, (_depth, at) in zip(lines, marks)]
    table_at = lambda k: k + 1 < len(lines) and marks[k + 1][0] == marks[k][0] and _table_starts_at(content[k:k + 2], 0)

    def begins_block(k: int) -> bool:
        stripped = content[k].strip()
        return not stripped or bool(_code_fence(content[k]) or _HR_RE.match(stripped) or _HEADING_RE.match(stripped) or _LIST_ITEM_RE.match(content[k].expandtabs(4)) or table_at(k))

    unit_ends: dict[int, int] = {}

    def unit_end(k: int) -> int:
        """Where the paragraph, list item or heading line k is in ends."""
        if k not in unit_ends:
            item = _LIST_ITEM_RE.match(content[k].expandtabs(4))
            last = k
            while (not _HEADING_RE.match(content[k].strip()) and last + 1 < len(lines) and marks[last + 1][0] == marks[k][0] and not begins_block(last + 1)
                   and (not item or len(content[last + 1].expandtabs(4)) - len(content[last + 1].expandtabs(4).lstrip(' ')) >= len(item.group(1)) + 2)):
                last += 1
            for line_index in range(k, last + 1):
                unit_ends.setdefault(line_index, starts[last] + len(lines[last]))
        return unit_ends[k]

    def keep(first: int, last: int) -> None:
        if kept is not None:
            kept.extend(found.start() for found in _OPENER_RE.finditer(text, first, last) if found.start() + 4 <= last_close)

    fence: tuple[str, int] | None = None
    table, row, index, pos = -1, False, 0, 0
    while index < len(lines):
        start, end = starts[index], starts[index] + len(lines[index])
        if pos <= start:
            depth, opens_here = marks[index][0], any(start <= place < end for place in forced)
            if fence and depth >= fence[1] and not opens_here:
                keep(start, end)
                if _closes_code_fence(_code_fence(lines[index][_quote_marks(lines[index], fence[1])[1]:]), fence[0]):
                    fence = None
                index, pos = index + 1, end + 1
                continue
            fence, found = None, None if opens_here else _code_fence(content[index])
            if found:
                keep(start, end)
                fence, table = (found[1], depth), -1
                index, pos = index + 1, end + 1
                continue
            row = depth == table and _looks_like_table_body_row(content[index])
            if not row and table_at(index):
                table, row = depth, True
            elif not row:
                table = -1
            pos = start + marks[index][1]
        while pos < end:
            escaped = _ESCAPE_RE.match(text, pos, end)
            run = _BACKTICKS_RE.match(text, pos, end)
            if escaped:
                pos = escaped.end()
            elif run:
                cell = _CELL_PIPE_RE.search(text, run.end(), end) if row else None
                bound = cell.end() - 1 if cell else end if row else unit_end(index)
                pos = next((other.end() for other in _BACKTICKS_RE.finditer(text, run.end(), bound) if len(other.group(0)) == len(run.group(0))), run.end())
                if any(run.end() <= place < pos for place in forced):
                    pos = run.end()
                keep(run.end(), pos)
            elif text.startswith('<!--', pos) and pos + 4 <= last_close:
                close = text.find('-->', pos + 4) + 3
                out[pos:close] = ['\n' if char == '\n' else '\x1a' for char in text[pos:close]]
                pos, row = close, False
            else:
                pos += 1
        index = next((later for later in range(index + 1, len(lines)) if starts[later] + len(lines[later]) >= pos), len(lines)) if pos > end else index + 1
    return ''.join(out)


def checked_comments(markdown: str) -> str:
    """mask_comments with the renderer's last word on code: a "<!--" read as
    code that the renderer does not read as code (note_code) begins a comment
    after all, and the text is read again from there. The reading guesses the
    renderer's blocks, and where it guessed wrong a comment was published
    (VA-01, VB-01); looked for in the page's text alone, one that went into an
    image's alt text or a link was missed (FK-01). The editor's reading may
    hide less there, never the website."""
    from .markdown import _markdown_blocks
    forced: set[int] = set()
    while True:
        kept: list[int] = []
        masked = mask_comments(markdown, frozenset(forced), kept)
        if not kept:
            return masked
        used = set(masked)
        tags = list(itertools.islice((tag for tag in map(chr, range(0xF0000, 0x10FFFE)) if tag not in used), len(kept)))
        tagged = list(masked)
        for place, tag in zip(kept, tags):
            tagged[place + 3] += tag
        seen: set[str] = set()
        probe, ids = _CODE_PROBE.set((frozenset(tags), seen)), _HEADING_IDS.set(set())  # the check claims no heading id of the text
        try:
            _markdown_blocks('', {}, 0, _as_read(''.join(tagged), markdown))
        finally:
            _CODE_PROBE.reset(probe)
            _HEADING_IDS.reset(ids)
        wrong = [place for place, tag in zip(kept, tags) if tag not in seen]
        if not wrong:
            return masked
        forced.add(wrong[0])


def comment_free_lines(markdown: str) -> list[str]:
    """The lines of a text as its blocks are read (checked_comments)."""
    return _as_read(checked_comments(markdown), markdown)


def _as_read(masked: str, markdown: str) -> list[str]:
    """A line of a comment keeps only its quote marks, so a quote goes on
    around it, and a line a comment ends before text keeps the marks in
    front, so that text is no heading or list (G3G-1). A line without a
    comment stays as written: in a code block its spaces are code (IM-01)."""
    original = str(markdown or '').replace('\r\n', '\n').split('\n')
    return [line if '\x1a' not in line else line.rstrip('\x1a') if line.replace('\x1a', '').strip(' \t>') else re.match('[ \t>]*', source).group(0).rstrip() for line, source in zip(masked.split('\n'), original)]
