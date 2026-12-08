# SPDX-License-Identifier: AGPL-3.0-only
# Werkstatt – © 2026 Jools – https://kjojo.de
# GNU AGPL v3 with additional terms under section 7, see LICENSE
"""How a browser reads the markup of a page: which tags it sees, which text
is no markup, and which elements belong to SVG or MathML. The project check,
"publish only used media" and the media list read pages through it.

It follows the HTML tokenizer (tags, attributes, comments, raw text, script
data) and those rules of the tree builder that decide whether a tag makes an
element at all: template content (PF-3), PLAINTEXT, foreign content (PE-3),
table parts outside a table and a second head (PF-4)."""
from __future__ import annotations

import functools
import html
import re
import sys
from typing import Any

from .url_reading import URL_EDGE

# The blanks of HTML: tab, line feed, form feed, carriage return, space. A
# no-break space or a vertical tab is a character of a name or an address.
_HTML_SPACE = '\t\n\f\r '
_W = '\\t\\n\\f\\r '
_ASCII_LOWER = str.maketrans('ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'abcdefghijklmnopqrstuvwxyz')

def ascii_lower(text: str) -> str:
    """Lower case as HTML knows it, A to Z alone. str.lower() and re.I also
    make the Kelvin sign a "k" and match a long s as "s": "</" + long s +
    "cript>" ended no script for the browser but did here (PF-3b)."""
    return text.translate(_ASCII_LOWER)

# The attributes of a tag as the tokenizer reads them: a name runs to a
# blank, "/", ">" or "=" (a leading "=" and quotes are part of it); a value
# follows an "=", quoted to its closing quote or unquoted to a blank or ">".
# A quote inside a name opens no value: in <p a"><img> the <img> is a tag
# (PF-3b). An "=" after a name always starts its value; a quoted value that
# never closes leaves the tag open to the end.
_TAG_TEXT = ('(?:[' + _W + '/]++|(?:=[^' + _W + '/>=]*+|[^' + _W + '/>=]++)'
             '(?:[' + _W + ']*+=[' + _W + ']*+(?:"[^"]*+"|\'[^\']*+\'|(?!["\'])[^' + _W + '>]*+)|(?![' + _W + ']*+=)))*+')
_TAG_NAME = '[a-zA-Z][^' + _W + '/>]*+'
_MARKUP_RE = re.compile('<!--|<(/?)(' + _TAG_NAME + ')(' + _TAG_TEXT + ')>|<[!?]')
# The attribute text of a tag up to the ">" that ends it.
TAG_END_RE = re.compile('(' + _TAG_TEXT + ')>')
_ATTRIBUTE_RE = re.compile('[' + _W + '/]*(=?[^' + _W + '/>=]*)(?:[' + _W + ']*=[' + _W + ']*("[^"]*"?|\'[^\']*\'?|[^' + _W + '>]*))?')

def html_attributes(text: str) -> list[tuple[str, str]]:
    """(name, value) of each attribute of a tag's attribute text, in order,
    names in lower case. A name is read whole: in -src, @href, x-style and
    -type no src, href, style or type begins (PC-3); alt=""src=... are two.
    Of two attributes of one name the first counts (PF-2)."""
    found: list[tuple[str, str]] = []
    pos = 0
    length = len(text)
    while pos < length:
        match = _ATTRIBUTE_RE.match(text, pos)
        if match.end() == pos:
            pos += 1
            continue
        pos = match.end()
        name, value = match.group(1), match.group(2) or ''
        if not name:
            continue
        if value[:1] in {'"', "'"}:
            value = value[1:-1] if len(value) > 1 and value[-1] == value[0] else value[1:]
        found.append((ascii_lower(name), value))
    return found

def quoted_attributes(text: str) -> dict[str, str]:
    """The attributes of a tag's attribute text by name, each with the value
    it has in quotes, '' without one. Names are read whole and the first of a
    name counts, as in html_attributes: data-href is no href (TP-7)."""
    found: dict[str, str] = {}
    pos = 0
    while pos < len(text):
        match = _ATTRIBUTE_RE.match(text, pos)
        pos = max(match.end(), pos + 1)
        name, value = ascii_lower(match.group(1)), match.group(2) or ''
        if name and name not in found:
            found[name] = value[1:-1] if len(value) > 1 and value[0] in '"\'' and value[-1] == value[0] else ''
    return found

_CHARACTER_REFERENCE_RE = re.compile('&(?:#[xX][0-9a-fA-F]*;?|#[0-9]*;?|[a-zA-Z][a-zA-Z0-9]*;?)')
# A decimal reference Python reads with int(), which refuses numbers of more
# digits than its limit (4300 by default, at least 640): "&#" + 5000 zeros +
# "47;" is a valid "/" and stopped build, state, media list and import (PJ-1).
_LONG_DECIMAL_REFERENCE_RE = re.compile('&#([0-9]{%d,})' % sys.int_info.str_digits_check_threshold)

def _short_decimal_reference(match: re.Match[str]) -> str:
    # Leading zeros add nothing; with more than seven digits that count the value lies past U+10FFFF like 1114112.
    digits = match.group(1).lstrip('0') or '0'
    return '&#' + (digits if len(digits) <= 7 else '1114112')

def bounded_references(text: str) -> str:
    """The text with each decimal reference too long for int() written short,
    with the same value: what any reader of references makes of it stays the same."""
    return _LONG_DECIMAL_REFERENCE_RE.sub(_short_decimal_reference, text) if '&#' in text else text

def html_unescape(text: str) -> str:
    """html.unescape for a text of any length (PJ-1)."""
    return html.unescape(bounded_references(text))

_START_TAG_NAME_RE = re.compile('<[a-zA-Z][^' + _W + '/>]*')

def start_tag_attributes(tag_text: str) -> list[tuple[str, str | None]]:
    """The attributes of a start tag as written ("<a href=...>"), read as the
    browser reads them: names in lower case, the first of two of one name,
    each value decoded once by the attribute rule; None for a name without
    a value. Python's HTMLParser decoded attribute values with html.unescape
    up to Python 3.12 (href="?a=1&copy=2" became "?a=1\u00a9=2") and drops
    "&#1;" in every version (PK-1)."""
    name_match = _START_TAG_NAME_RE.match(tag_text)
    text = tag_text[name_match.end() if name_match else 0:]
    text = text[:-1] if text.endswith('>') else text
    found: dict[str, str | None] = {}
    pos = 0
    while pos < len(text):
        match = _ATTRIBUTE_RE.match(text, pos)
        if match.end() == pos:
            pos += 1
            continue
        pos = match.end()
        name, value = ascii_lower(match.group(1)), match.group(2)
        if not name or name in found:
            continue
        if value is not None and value[:1] in {'"', "'"}:
            value = value[1:-1] if len(value) > 1 and value[-1] == value[0] else value[1:]
        found[name] = None if value is None else attribute_unescape(value)
    return list(found.items())

# The controls Werkstatt keeps in none of its files (strict_json_loads): all
# below U+0020 but tab, line feed and carriage return.
_UNSTORABLE_CONTROL_RE = re.compile('[\x00-\x08\x0b\x0c\x0e-\x1f]')
# Attributes whose value is an address the browser loads or opens.
_ADDRESS_ATTRIBUTES = frozenset({'href', 'src', 'srcset', 'poster', 'data', 'action', 'formaction', 'cite', 'background', 'xlink:href'})

def storable_attributes(attrs: list[tuple[str, str | None]]) -> list[tuple[str, str | None]]:
    """Attribute values as an import may keep them. A control that a number
    names ("&#1;") is a character of the value for the browser, but none
    Werkstatt can save: in an address it is written as the browser sends it
    (%01), at the ends of one it falls away as for the browser; in any other
    value it falls away, as html.unescape always let it (PK-1)."""
    out: list[tuple[str, str | None]] = []
    for name, value in attrs:
        if value and _UNSTORABLE_CONTROL_RE.search(value):
            if name in _ADDRESS_ATTRIBUTES:
                value = _UNSTORABLE_CONTROL_RE.sub(lambda m: '%{:02X}'.format(ord(m.group(0))), value.strip(URL_EDGE))
            else:
                value = _UNSTORABLE_CONTROL_RE.sub('', value)
        out.append((name, value))
    return out

def without_unstorable_controls(text: str) -> str:
    """An imported text without the controls Werkstatt cannot save. A file
    name decoded from "a%01.png" put one into the note of a missing image,
    and the post could no longer be saved from the editor (PK-2)."""
    return _UNSTORABLE_CONTROL_RE.sub('', text)

def escape_attribute_value(value: str) -> str:
    """html.escape for an attribute value written back as HTML, with each
    control Werkstatt cannot save written as a number: the browser reads the
    same value, the saved text holds no control (PK-1)."""
    return _UNSTORABLE_CONTROL_RE.sub(lambda m: '&#%d;' % ord(m.group(0)), html.escape(value, quote=True))

class BoundedReferenceFeed:
    """For an HTMLParser: reads what it is fed with bounded_references, since
    the parser decodes texts with html.unescape (PJ-1); its attribute values
    are read again from the tag as written by browser_attributes (PK-1)."""

    def feed(self, data: str) -> None:
        super().feed(bounded_references(data))  # type: ignore[misc]

    def browser_attributes(self) -> list[tuple[str, str | None]]:
        """The attributes of the start tag just read, as the browser reads them."""
        return start_tag_attributes(self.get_starttag_text() or '')  # type: ignore[attr-defined]

# Where the browser reads a number in the C1 range as the Windows-1252
# character; 0x81, 0x8D, 0x8F, 0x90 and 0x9D stay what they are.
_C1_UNMAPPED = {0x81, 0x8D, 0x8F, 0x90, 0x9D}

def numeric_reference(text: str) -> str:
    """A numeric reference ("&#47;", "&#x2F", ...) as the browser reads it.
    Zero, surrogates and numbers past U+10FFFF are U+FFFD, 0x80 to 0x9F the
    Windows-1252 characters; everything else is that character, controls and
    noncharacters too: html.unescape dropped "&#1;" and "&#xFFFE;", and
    "/images/p&#1;.png" named a file the browser does not load (PJ-1b).
    Without digits it stays as written."""
    hexadecimal = text[2:3] in {'x', 'X'}
    digits = text[3 if hexadecimal else 2:].rstrip(';')
    if not digits:
        return text
    digits = digits.lstrip('0')
    value = 0x110000 if len(digits) > 8 else int(digits or '0', 16 if hexadecimal else 10)
    if value == 0 or value > 0x10FFFF or 0xD800 <= value <= 0xDFFF:
        return '\ufffd'
    if 0x80 <= value <= 0x9F and value not in _C1_UNMAPPED:
        return bytes([value]).decode('cp1252')
    return chr(value)

def attribute_unescape(value: str) -> str:
    """An attribute value with its character references read as the HTML
    tokenizer reads them in an attribute. A named reference without ";"
    that a letter, a digit or "=" follows stays as written: in
    href="https://b&uumlcher.test/" the host is "b&uumlcher.test", not
    bücher.test; html.unescape made it the website's own (PG-5). With ";",
    or before anything else, it is decoded, and numbers always are, by
    numeric_reference."""
    from html.entities import html5

    def one(match: re.Match[str]) -> str:
        text = match.group(0)
        if text.startswith('&#'):
            return numeric_reference(text)
        name = text[1:]
        if name.endswith(';') and name in html5:
            return html5[name]
        name = name.rstrip(';')
        for size in range(len(name), 0, -1):
            if name[:size] in html5:
                after = name[size:size + 1] or (';' if text.endswith(';') else value[match.end():match.end() + 1])
                if after and (after.isascii() and after.isalnum() or after == '='):
                    return text
                return html5[name[:size]] + text[1 + size:]
        return text
    return _CHARACTER_REFERENCE_RE.sub(one, value)

def first_attribute(attrs: str, wanted: str) -> str | None:
    """The value of the first attribute ``wanted`` of a tag, decoded, or None."""
    return next((attribute_unescape(value) for name, value in html_attributes(attrs) if name == wanted), None)

def is_json_ld_type(attrs_text: str) -> bool:
    """Whether a script's attributes make it JSON-LD: its own type attribute
    alone, not data-type, aria-type or a title naming the type (R4-A)."""
    value = first_attribute(attrs_text or '', 'type')
    return value is not None and ascii_lower(value.split(';', 1)[0].strip(_HTML_SPACE)) == 'application/ld+json'

# What a browser does not read as markup: comments (also "<!-->", "--!>"),
# "<!" and "<?" sections, and the text inside these elements (QA-4).
# noscript stays: visitors without JavaScript load what it holds.
_INERT_TEXT_ELEMENTS = ('script', 'style', 'textarea', 'title', 'template', 'iframe', 'noembed', 'noframes', 'xmp')
# Tags that make no element outside a table, or after the head (PF-4).
_TABLE_PARTS = frozenset('caption col colgroup tbody td tfoot th thead tr'.split())
# Text and ordinary tags (quoted values whole) in one run, at C speed.
# Tag names in any case: <SCRIPT> and <TextArea> are raw text too (GK-1, GK-2).
_SLOW_TAGS = _INERT_TEXT_ELEMENTS + ('svg', 'math', 'plaintext', 'table', 'head', 'body', 'html', 'frame') + tuple(sorted(_TABLE_PARTS))
# A name with ":" goes the slow way: in HTML it is no SVG name (PG-4).
_PLAIN_RUN_RE = re.compile('(?:[^<]++|<(?![!?a-zA-Z/])|</?(?!(?:' + '|'.join(_SLOW_TAGS) + ')(?=[' + _W + '/>]))[a-zA-Z][^' + _W + '/>:]*+(?=[' + _W + '/>])' + _TAG_TEXT + '>)*+', re.I | re.A)
# What may stand before a <head> that is one: blanks, <html>, end tags it ignores.
_BEFORE_HEAD_RE = re.compile('(?:[' + _W + ']++|<html(?=[' + _W + '/>])' + _TAG_TEXT + '>|</(?!(?:head|body|html|br)(?=[' + _W + '/>]))' + _TAG_NAME + _TAG_TEXT + '>)*+', re.I | re.A)
_CLOSE_RE_CACHE: dict[str, re.Pattern[str]] = {}

# SVG and MathML in a page (PE-3). The HTML parser builds their elements in
# another namespace: a <form>, <video src> or <button formaction> there is no
# HTML element and loads or sends nothing, an <img> or <p> leaves them again,
# and <foreignObject>, <desc>, <title>, <mi> … hold HTML once more. Their
# elements reach the readers below renamed ("svg:form"), apart from those
# that load in SVG (a, image, use, feImage, style), so no form or file of
# another namespace counts.
_FOREIGN_BREAKOUT = frozenset('b big blockquote body br center code dd div dl dt em embed h1 h2 h3 h4 h5 h6 head hr i img li listing menu meta nobr ol p pre ruby s small span strong strike sub sup table tt u ul var'.split())
_SVG_KEPT = {'a': 'svg:a', 'image': 'svg:image', 'use': 'svg:use', 'feimage': 'svg:feimage', 'style': 'style', 'svg': 'svg'}
_MATHML_TEXT_POINTS = frozenset('mi mo mn ms mtext'.split())
_HTML_VOID = frozenset('area base basefont bgsound br col embed frame hr image img input keygen link meta param source track wbr'.split())
_HTML_SPECIAL = frozenset(('address applet area article aside base basefont bgsound blockquote body br button caption center col colgroup dd details dir div dl dt embed fieldset figcaption figure footer '
                           'form frame frameset h1 h2 h3 h4 h5 h6 head header hgroup hr html iframe img input keygen li link listing main marquee menu meta nav noembed noframes noscript object ol p '
                           'param plaintext pre script search section select source style summary table tbody td template textarea tfoot th thead title tr track ul wbr xmp').split())
_SCOPE_FENCES = frozenset('applet caption html table td th marquee object template'.split())

Out = tuple[list[str], list[str], list[str]]

def _self_closing(attrs: str) -> bool:
    """Whether a tag ends in "/>" that closes it: in <svg a=b/> the "/" is part of the value."""
    if not attrs.endswith('/'):
        return False
    pos, value_end = 0, -1
    while pos < len(attrs):
        match = _ATTRIBUTE_RE.match(attrs, pos)
        if match.end() == pos:
            pos += 1
            continue
        pos = match.end()
        if match.group(2) and match.group(2)[0] not in '"\'':
            value_end = match.end(2)
    return value_end != len(attrs)

def _skip_markup_section(source: str, pos: int, token: str) -> int:
    """The end of a comment or a "<!"/"<?" section starting at ``pos``."""
    if token == '<!--':
        if source.startswith('<!-->', pos):
            return pos + 5
        if source.startswith('<!--->', pos):
            return pos + 6
        ends = [found + size for found, size in ((source.find('-->', pos + 4), 3), (source.find('--!>', pos + 4), 4)) if found >= 0]
        return min(ends) if ends else len(source)
    close = source.find('>', pos + 2)
    return len(source) if close < 0 else close + 1

def _markup_at(source: str, pos: int) -> tuple[str, Any, int]:
    """What starts at the "<" at ``pos``: ('tag', match, end), ('skip', None,
    end) for a comment or a section, ('text', None, pos + 1) for a "<" that is
    text, or ('rest', None, len) for a tag that never ends, whose rest the
    browser takes as part of it (PF-3): <div title='<img …> to the end."""
    match = _MARKUP_RE.match(source, pos)
    if match is not None:
        token = match.group(0)
        if token in {'<!--', '<!', '<?'}:
            return ('skip', None, _skip_markup_section(source, pos, token))
        return ('tag', match, match.end())
    after = source[pos + 1:pos + 3]
    if after[:1] == '/' and not re.match('[a-zA-Z]', after[1:]):
        # "</>" is nothing, "</ x>" a comment to its ">", "</" at the end text.
        if not after[1:]:
            return ('text', None, pos + 1)
        close = source.find('>', pos + 2)
        return ('skip', None, len(source) if close < 0 else close + 1)
    if re.match('/?[a-zA-Z]', after):
        return ('rest', None, len(source))
    return ('text', None, pos + 1)

_SCRIPT_STEPS = {
    'data': re.compile('<!--|</script(?=[' + _W + '/>])', re.I | re.A),
    'escaped': re.compile('-->|</script(?=[' + _W + '/>])|<script(?=[' + _W + '/>])', re.I | re.A),
    'double': re.compile('-->|</script(?=[' + _W + '/>])', re.I | re.A),
}

def _script_end(source: str, pos: int) -> int:
    """Where the text of a script ends, as the tokenizer's script states
    read it: after "<!--" a "<script" makes the next "</script>" no end, so
    <script><!--<script></script><img …></script> is all script (PF-3)."""
    state = 'data'
    while True:
        found = _SCRIPT_STEPS[state].search(source, pos)
        if found is None:
            return len(source)
        token = found.group(0)
        if token == '<!--':
            state, pos = 'escaped', found.start() + 2
        elif token == '-->':
            state, pos = 'data', found.end()
        elif token[1] != '/':
            state, pos = 'double', found.end()
        elif state == 'double':
            state, pos = 'escaped', found.end()
        else:
            return found.start()

def _raw_text(source: str, pos: int, name: str, attrs: str, out: Out) -> int:
    """The text of a script, style, textarea … element: no markup; its end."""
    plain, styled, json_ld = out
    if name == 'script':
        stop = _script_end(source, pos)
    else:
        closing = _CLOSE_RE_CACHE.get(name)
        if closing is None:
            closing = _CLOSE_RE_CACHE[name] = re.compile('</' + name + '(?=[' + _W + '/>])', re.I | re.A)
        found = closing.search(source, pos)
        stop = found.start() if found else len(source)
    inner = source[pos:stop]
    if name == 'script' and is_json_ld_type(attrs):
        json_ld.append(inner)
    plain.append(' ')
    styled.append(inner if name == 'style' else ' ')
    return stop

def _html_token(match: re.Match[str]) -> str:
    """A tag of HTML as the readers get it. The readers know SVG elements as
    "svg:image" and "svg:a"; an HTML tag written <svg:image href> is no SVG
    element and loads nothing, so its ":" becomes "-" (PG-4)."""
    name = match.group(2)
    return match.group(0) if ':' not in name else '<' + match.group(1) + name.replace(':', '-') + match.group(3) + '>'

def _emit(out: Out, text: str) -> None:
    out[0].append(text)
    out[1].append(text)

def _html_start_tag(source: str, pos: int, name: str, attrs: str, token: str, out: Out, state: dict[str, Any], read: Any) -> tuple[int, bool]:
    """A start tag of HTML whose tag ends at ``pos``, read as the tree builder
    reads it: the text it holds, and whether an element is open now. A table
    part outside a table and a second <head> make no element, <plaintext>
    makes the rest text, a template's content is no part of the page (PF-3,
    PF-4). ``read`` reads a template's content (_read_html)."""
    if name in _TABLE_PARTS and not state['tables'] or name == 'frame' or name == 'head' and not _BEFORE_HEAD_RE.fullmatch(''.join(out[0])):
        _emit(out, ' ')
        return (pos, False)
    if name in {'body', 'html'}:
        # One body and one html: a later tag adds only the attributes they do
        # not have yet. A second background or style changes nothing (PG-4).
        have = state.setdefault(name + ' attributes', set())
        kept = [(key, value) for key, value in html_attributes(attrs) if key not in have and not have.add(key)]
        token = '<' + name + ''.join(' ' + key + '="' + value.replace('"', '&quot;') + '"' for key, value in kept) + '>'
    _emit(out, token)
    tables = state['tables']
    if name == 'table':
        # Each open table, and where in it the reader stands: '' between
        # its rows, 'cell' or 'caption'. A table straight in a table ends
        # that table first; one in a cell or a caption is a table in it (PF-4).
        if tables and not tables[-1]:
            tables.pop()
        tables.append('')
    elif name in {'td', 'th', 'caption'} and tables:
        tables[-1] = 'caption' if name == 'caption' else 'cell'
    elif name in _TABLE_PARTS and tables:
        tables[-1] = ''
    elif name == 'plaintext':
        _emit(out, ' ')
        return (len(source), False)
    elif name == 'template':
        pos = read(source, pos, ([], [], []), {'tables': [], 'template': True})
        _emit(out, ' </template>')
        return (pos, False)
    elif name in _INERT_TEXT_ELEMENTS:
        return (_raw_text(source, pos, name, attrs, out), False)
    return (pos, name not in _HTML_VOID)

def _table_end(name: str, state: dict[str, Any]) -> None:
    """An end tag of a table, a cell or a caption: where the reader stands now."""
    tables = state['tables']
    if name == 'table' and tables:
        tables.pop()
    elif name in {'td', 'th', 'caption'} and tables:
        tables[-1] = ''

def _outer_open_elements(markup: str) -> list[str]:
    """The HTML elements still open at the end of ``markup``, roughly: what an end tag inside SVG may close."""
    stack: list[str] = []
    for match in re.finditer('<(/?)(' + _TAG_NAME + ')(' + _TAG_TEXT + ')>', markup):
        name = ascii_lower(match.group(2))
        if not match.group(1):
            if name not in _HTML_VOID:
                stack.append(name)
        elif name in stack:
            del stack[len(stack) - 1 - stack[::-1].index(name):]
    return stack

def _foreign_content(source: str, pos: int, root: str, out: Out, state: dict[str, Any], read: Any) -> int:
    """Read the <svg> or <math> element whose start tag ends at ``pos`` as the
    HTML parser builds it, to where HTML goes on; returns that position."""
    plain = out[0]
    mark = len(plain)
    # (name, namespace, integration point: 'html', 'text' or '')
    stack: list[tuple[str, str, str]] = [(root, root, '')]
    length = len(source)
    while stack and pos < length:
        lt = source.find('<', pos)
        if lt < 0:
            _emit(out, source[pos:])
            return length
        if lt > pos:
            _emit(out, source[pos:lt])
            pos = lt
        top, space, point = stack[-1]
        if source.startswith('<![CDATA[', pos) and space != 'html':
            close = source.find(']]>', pos + 9)
            _emit(out, ' ')
            pos = length if close < 0 else close + 3
            continue
        kind, match, end = _markup_at(source, pos)
        if kind != 'tag':
            _emit(out, '<' if kind == 'text' else ' ')
            pos = end
            continue
        token = _html_token(match)
        name = ascii_lower(match.group(2))
        attrs = match.group(3) or ''
        if not match.group(1):
            html_rules = space == 'html' or point == 'html' or point == 'text' and name not in {'mglyph', 'malignmark'} or top == 'annotation-xml' and name == 'svg'
            if html_rules:
                pos = end
                if name in {'svg', 'math'}:
                    _emit(out, token)
                    if not _self_closing(attrs):
                        stack.append((name, name, ''))
                    continue
                pos, opened = _html_start_tag(source, pos, name, attrs, token, out, state, read)
                if opened:
                    stack.append((name, 'html', ''))
                continue
            if name in _FOREIGN_BREAKOUT or name == 'font' and any(key in {'color', 'face', 'size'} for key, _value in html_attributes(attrs)):
                while stack and stack[-1][1] != 'html' and not stack[-1][2]:
                    stack.pop()
                continue
            if space == 'svg':
                shown = _SVG_KEPT.get(name, 'svg:' + name)
                kind = 'html' if name in {'foreignobject', 'desc', 'title'} else ''
            else:
                shown = 'math:' + name
                # The first encoding counts, decoded: "text&#47;html" is text/html (PF-2).
                encoding = ascii_lower(first_attribute(attrs, 'encoding') or '')
                kind = 'text' if name in _MATHML_TEXT_POINTS else 'html' if name == 'annotation-xml' and encoding in {'text/html', 'application/xhtml+xml'} else ''
            _emit(out, '<' + shown + attrs + '>')
            pos = end
            if not _self_closing(attrs):
                stack.append((name, space, kind))
            continue
        if space != 'html':
            if name in {'br', 'p'}:
                # </p> and </br> leave SVG and MathML like <p>.
                while stack and stack[-1][1] != 'html' and not stack[-1][2]:
                    stack.pop()
                if not stack:
                    return pos
                _emit(out, ' ')
                pos = end
                continue
            # An end tag closes the nearest foreign element of its name, or goes on as HTML.
            index = len(stack) - 1
            while index >= 0 and stack[index][1] != 'html' and stack[index][0] != name:
                index -= 1
            if index >= 0 and stack[index][1] != 'html':
                _emit(out, token if name in {'svg', 'math', 'style'} else '</' + space + ':' + name + '>')
                del stack[index:]
                pos = end
                continue
        pos = end
        _table_end(name, state)
        if name == 'form':
            # </form> ends the form unless a <foreignObject>, <mi> or <table>
            # stands in between; form_owners reads that from the markup (PG-3).
            index = next((at for at in range(len(stack) - 1, -1, -1) if stack[at][:2] == ('form', 'html')), -1)
            _emit(out, token)
            if index >= 0 and not any(point or space == 'html' and fence in _SCOPE_FENCES for fence, space, point in stack[index + 1:]):
                del stack[index]
            continue
        # HTML's own end tags: the nearest open element of the name, unless a
        # special element (or a <foreignObject>, <mi> …) stands in between.
        index = len(stack) - 1
        while index >= 0 and stack[index][:2] != (name, 'html'):
            if stack[index][2] or stack[index][1] == 'html' and stack[index][0] in _HTML_SPECIAL:
                break
            index -= 1
        if index >= 0 and stack[index][:2] == (name, 'html'):
            _emit(out, token)
            del stack[index:]
        elif index < 0:
            # Past the SVG: an end tag of the element around it closes the SVG
            # too; </template> the template it stands in (PF-3).
            if name == 'template' and state.get('template'):
                state['closed'] = True
                return pos
            outer = _outer_open_elements(''.join(plain[:mark]))
            while outer and outer[-1] != name and outer[-1] not in _HTML_SPECIAL:
                outer.pop()
            if outer and outer[-1] == name:
                _emit(out, token)
                return pos
            _emit(out, ' ')
        else:
            _emit(out, ' ')
    return pos

def _read_html(source: str, pos: int, out: Out, state: dict[str, Any]) -> int:
    """Read HTML from ``pos`` as the browser does, into ``out``. In a
    template's content (state['template']) it stops after the </template>
    that ends it: nested templates, and a </template> in a comment, a value
    or a script are no end (PF-3). Returns where it stopped."""
    length = len(source)
    while pos < length:
        run = _PLAIN_RUN_RE.match(source, pos)
        if run.end() > pos:
            _emit(out, source[pos:run.end()])
            pos = run.end()
            continue
        kind, match, end = _markup_at(source, pos)
        if kind != 'tag':
            # A "<" that opens nothing complete is text; a tag that never ends takes the rest.
            _emit(out, '<' if kind == 'text' else ' ')
            pos = end
            continue
        token = _html_token(match)
        name = ascii_lower(match.group(2))
        attrs = match.group(3) or ''
        pos = end
        if match.group(1):
            if name == 'template' and state.get('template'):
                return pos
            _table_end(name, state)
            _emit(out, token)
            continue
        if name in {'svg', 'math'}:
            _emit(out, token)
            if not _self_closing(attrs):
                pos = _foreign_content(source, pos, name, out, state, _read_html)
                if state.get('closed'):
                    return pos
            continue
        pos, _opened = _html_start_tag(source, pos, name, attrs, token, out, state, _read_html)
    return pos

@functools.lru_cache(maxsize=4)
def _browser_pass(source: str) -> tuple[str, str, tuple[str, ...]]:
    """One reading of a page: its markup without and with the text of
    <style>, and its JSON-LD blocks. The check reads a page twice."""
    plain: list[str] = []
    styled: list[str] = []
    json_ld: list[str] = []
    _read_html(source, 0, (plain, styled, json_ld), {'tables': [], 'template': False})
    return (''.join(plain), ''.join(styled), tuple(json_ld))

def browser_markup(text: str, keep_style: bool=False) -> tuple[str, list[str]]:
    """The markup of a page as a browser reads it, and its JSON-LD blocks.

    Comments ("<!-->" and "--!>" too), "<!"/"<?" sections and the text of
    script, style, textarea, title, iframe, noembed, noframes and xmp become
    a blank, so a tag written there is no tag (QA-4); the tags of these
    elements stay. So does a template's content, everything after
    <plaintext> and after a tag that never ends, and the tags the tree
    builder drops (PF-3, PF-4). noscript stays: visitors without JavaScript
    load what it holds. With ``keep_style`` the text of <style> stays for
    its CSS addresses. A tag is read with its quoted values, so alt="<!--"
    opens no comment, and "< img" with a blank is text."""
    plain, styled, json_ld = _browser_pass(str(text or ''))
    return (styled if keep_style else plain, list(json_ld))
