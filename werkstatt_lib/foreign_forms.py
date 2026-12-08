# SPDX-License-Identifier: AGPL-3.0-only
# Werkstatt – © 2026 Jools – https://kjojo.de
# GNU AGPL v3 with additional terms under section 7, see LICENSE
"""Text forms that other programs write: dates and the head of a Markdown file."""

from __future__ import annotations

import datetime as _dt
import itertools
import json
import re
from pathlib import Path
from typing import Any


# The list of date forms. Whatever is not on it is unreadable. Python's own
# readers are no check: datetime.fromisoformat() takes any character between
# date and time and "+02:60", and email.utils ignores a zone it does not know.
_TIME = '(?P<hour>[0-9]{1,2}):(?P<minute>[0-9]{2})(?::(?P<second>[0-9]{2})(?:[.,][0-9]+)?)?'
_OFFSET = '[+-][0-9]{2}(?::?[0-9]{2})?'
_ISO_FORM = re.compile(f'(?P<year>[0-9]{{4}})(?P<mark>[-/])(?P<month>[0-9]{{1,2}})(?P=mark)(?P<day>[0-9]{{1,2}})(?:(?:[Tt]| +){_TIME}(?: *(?P<zone>Z|UTC|GMT|{_OFFSET}))?)?', re.I)
_GERMAN_FORM = re.compile(f'(?P<day>[0-9]{{1,2}})\\.(?P<month>[0-9]{{1,2}})\\.(?P<year>[0-9]{{4}})(?:,? +{_TIME}(?: *Uhr)?)?')
_RFC_FORM = re.compile(f'(?:(?P<weekday>[a-z]{{3}}), +)?(?P<day>[0-9]{{1,2}}) +(?P<name>[a-z]{{3}}) +(?P<year>[0-9]{{4}}) +{_TIME}(?: +(?P<zone>UTC?|GMT|Z|[ECMP][DS]T|{_OFFSET}))?', re.I)
_MONTH_NAMES = ('jan', 'feb', 'mar', 'apr', 'may', 'jun', 'jul', 'aug', 'sep', 'oct', 'nov', 'dec')
_WEEKDAY_NAMES = ('mon', 'tue', 'wed', 'thu', 'fri', 'sat', 'sun')
_NAMED_ZONES = {'Z': 0, 'UT': 0, 'UTC': 0, 'GMT': 0, 'EDT': -4, 'EST': -5, 'CDT': -5, 'CST': -6, 'MDT': -6, 'MST': -7, 'PDT': -7, 'PST': -8}
# The offsets in use lie between -12:00 and +14:00.
_MAX_UTC_OFFSET = _dt.timedelta(hours=14)

def _zone_offset(zone: str) -> _dt.timedelta | None:
    """The offset a zone text names, or None when it names none."""
    zone = zone.upper()
    if zone in _NAMED_ZONES:
        return _dt.timedelta(hours=_NAMED_ZONES[zone])
    digits = zone[1:].replace(':', '')
    hours, minutes = (int(digits[:2]), int(digits[2:] or 0))
    if minutes > 59:
        return None
    offset = _dt.timedelta(hours=hours, minutes=minutes)
    return None if offset > _MAX_UTC_OFFSET else (-offset if zone[0] == '-' else offset)

def read_datetime_text(value: Any) -> _dt.datetime | None:
    """The moment a date text names, or None when it cannot be read.

    All of the text has to match one form of the list and name a moment that
    exists. A moment with a zone becomes the wall clock time of this machine,
    as Werkstatt stores time without a zone. Seconds are checked, not kept."""
    from .domain import moment_to_wall_clock
    raw = str(value or '').strip()
    match = _ISO_FORM.fullmatch(raw) or _GERMAN_FORM.fullmatch(raw) or _RFC_FORM.fullmatch(raw)
    if not match:
        return None
    parts = match.groupdict()
    month = parts.get('month')
    if parts.get('name'):
        name = parts['name'].lower()
        if name not in _MONTH_NAMES:
            return None
        month = _MONTH_NAMES.index(name) + 1
    zone = parts.get('zone')
    offset = _zone_offset(zone) if zone else None
    if zone and offset is None:
        return None
    try:
        moment = _dt.datetime(int(parts['year']), int(month), int(parts['day']), int(parts['hour'] or 0), int(parts['minute'] or 0), int(parts['second'] or 0))
        if parts.get('weekday') and parts['weekday'].lower() != _WEEKDAY_NAMES[moment.weekday()]:
            return None
        if zone:
            moment = moment_to_wall_clock(moment.replace(tzinfo=_dt.timezone(offset)))
    except (ValueError, OverflowError, OSError):
        return None
    return moment.replace(second=0)

def dates_unreadable(*values: Any) -> bool:
    """Whether a date was given but none of these can be read."""
    given = [str(value or '').strip() for value in values]
    given = [value for value in given if value]
    return bool(given) and all(read_datetime_text(value) is None for value in given)

def kept_unreadable_date(submitted: Any, written: Any) -> str:
    """The date a save leaves in the file: with no date entered, one nobody can read stays,
    and so does the hold on the post. Only a date the author enters replaces it (EPD3-GP-01)."""
    if str(submitted or '').strip() or not dates_unreadable(written):
        return ''
    return str(written).strip()

def _note_names(names: list[str]) -> str:
    return ', '.join(names[:20]) + (' …' if len(names) > 20 else '')

def unreadable_dates_note(names: list[str]) -> str:
    """The note of an import preview: which entries get the time of the import."""
    from .i18n import _
    return _('Date cannot be read, the time of the import applies instead ({count}): {names}').format(count=len(names), names=_note_names(names))

def address_changes(rows: list[tuple[str, str, Any]]) -> list[dict[str, str]]:
    """Published entries of a foreign export whose web address is not the one they had: (old, new, status)."""
    from .content import is_public_status
    changes: list[dict[str, str]] = []
    for old, new, status in rows:
        if old.strip('/') and old.strip('/') != new.strip('/') and is_public_status(status):
            changes.append({'old': f"/{old.strip('/')}/", 'new': f"/{new.strip('/')}/"})
    return changes

def address_changes_notes(changes: list[dict[str, str]]) -> list[str]:
    from .i18n import _
    return [_('Changed web addresses of published entries ({count}): old links to them stop working. The list is below.').format(count=len(changes))] if changes else []

def restricted_entries_notes(names: list[str]) -> list[str]:
    from .i18n import _
    return [_('Protected by a password or for members only ({count}): {names}. Werkstatt has no such protection. They come over as drafts like every import and are marked private at the source; publishing one makes its text public.').format(count=len(names), names=_note_names(names))] if names else []

def several_categories_notes(count: int) -> list[str]:
    from .i18n import _
    return [_('Posts with several categories ({count}): Werkstatt has one category per post, the first one is taken over.').format(count=count)] if count else []

def markdown_import_date_notes(kind: str, dates: list[str], modified: list[str], unread: list[str] = (), left_out: list[str] = ()) -> list[str]:
    """The notes of a Markdown preview: these files get a new date when they are taken over; in these the import
    takes a field over as written, and leaves the tags out (foreign_head) - the one note for both said the tags
    were taken over (P-02, P-03)."""
    from .i18n import _
    notes: list[str] = []
    if unread:
        notes.append(_('Fields in a YAML form the import does not read are taken over as written ({count}): {names}').format(count=len(unread), names=_note_names(list(unread))))
    if left_out:
        notes.append(_('Tags in a YAML form the import does not read are left out ({count}): {names}').format(count=len(left_out), names=_note_names(list(left_out))))
    if dates:
        notes.append(_('Date cannot be read, the time of the import applies and the post becomes a draft ({count}): {names}').format(count=len(dates), names=_note_names(dates)) if kind == 'posts' else unreadable_dates_note(dates))
    if modified:
        notes.append(_('Modified date cannot be read, the date of the entry applies instead ({count}): {names}').format(count=len(modified), names=_note_names(modified)))
    return notes

def kept_date_notes(posts: list[str], pages: list[str], modified: list[str]) -> list[str]:
    """The notes of a Werkstatt export preview: these files keep what they say."""
    from .i18n import _
    texts = (('Date cannot be read, the post stays off the website until it is corrected ({count}): {names}', posts), ('Date cannot be read, the page shows the current time until it is corrected ({count}): {names}', pages), ('Modified date cannot be read, the entry shows its date until it is saved again ({count}): {names}', modified))
    return [_(text).format(count=len(names), names=_note_names(names)) for text, names in texts if names]

# The head Hugo writes: +++ lines around "key = value".
TOML_HEAD_RE = re.compile('^\\+\\+\\+[ \\t]*(?:\\r\\n|\\r|\\n)(.*?)(?:\\r\\n|\\r|\\n)\\+\\+\\+[ \\t]*(?:(?:\\r\\n|\\r|\\n)(.*))?$', re.S)

# A key of that head: bare, or in quotes as TOML allows ("date" is date, AP-67).
TOML_KEY_RE = re.compile('^\\s*(?:"([^"\\\\]*)"|\'([^\']*)\'|([A-Za-z0-9_-]+))\\s*=\\s*')

# A table of that head: [extra], [[quellen]], [extra.unter] - the keys below it are no fields of the entry (AP-69).
TOML_TABLE_RE = re.compile('^\\s*(\\[\\[?)\\s*([^\\[\\]]*?)\\s*(\\]\\]?)\\s*(?:#.*)?$')

# Any key in front of "=", dotted or quoted too (extra.note = """…): its value is read for what stays open (AP-70).
_TOML_PART = '(?:[A-Za-z0-9_-]+|"(?:[^"\\\\]|\\\\.)*"|\'[^\']*\')'
TOML_ANY_KEY_RE = re.compile('^\\s*' + _TOML_PART + '(?:\\s*\\.\\s*' + _TOML_PART + ')*\\s*=\\s*')

def toml_key(match: 're.Match[str]') -> str:
    return next(group for group in match.groups() if group is not None).lower()

def _toml_scan(text: str, closing: str, depth: int) -> tuple[str, int]:
    """Read ``text`` as TOML from where a value starts, and say what is still open at its end: a string over
    several lines (its closing marks) and how deep in arrays or inline tables. In a basic string a backslash
    masks the next character, so a masked quote does not close it (AP-70); a literal string has no escapes."""
    index = 0
    while index < len(text):
        if closing:
            if closing == '\"\"\"' and text[index] == '\\':
                index += 2
            elif text.startswith(closing, index):
                index += 3
                index += len(text[index:index + 2]) - len(text[index:index + 2].lstrip(closing[0]))
                closing = ''
            else:
                index += 1
            continue
        char = text[index]
        if char == '#':
            break
        if text.startswith(('\"\"\"', "\'\'\'"), index):
            closing, index = text[index:index + 3], index + 3
        elif char in '"\'':
            index += 1
            while index < len(text) and text[index] != char:
                index += 2 if char == '"' and text[index] == '\\' else 1
            index += 1
        else:
            depth = depth + 1 if char in '[{' else max(depth - 1, 0) if char in ']}' else depth
            index += 1
    return closing, depth

def toml_tables(lines: list[str]) -> list[str | None]:
    """For each line of a TOML head the table it stands in: '' at the top, '[taxonomies]' or '[[quellen]]' below
    such a line, None inside a value over several lines - a string, an array, an inline table (AP-69, AP-70)."""
    places: list[str | None] = []
    table, closing, depth = '', '', 0
    for line in lines:
        if closing or depth:
            places.append(None)
            closing, depth = _toml_scan(line, closing, depth)
            continue
        header = TOML_TABLE_RE.match(line)
        if header:
            table = header.group(1) + re.sub('[\\s\'"]', '', header.group(2)).lower() + header.group(3)
        places.append(table)
        key = None if header else TOML_ANY_KEY_RE.match(line)
        closing, depth = _toml_scan(line[key.end():], '', 0) if key else ('', 0)
    return places

def _toml_text(value: Any) -> str | None:
    """A value as tomllib reads it, written the way Werkstatt keeps a field; a table is no field."""
    from .domain import join_tag_values
    if isinstance(value, bool):
        return 'true' if value else 'false'
    if isinstance(value, (_dt.date, _dt.time)):
        return value.isoformat()
    if isinstance(value, list):
        return None if any(isinstance(item, dict) for item in value) else join_tag_values([text for text in map(_toml_text, value) if text is not None])
    return None if isinstance(value, dict) else str(value)

def fields_once(pairs: list[tuple[str, str]]) -> dict[str, str]:
    """The fields of a head from its (key, value) lines. A field named twice with different values - status
    and Status, or status twice - says nothing for sure, so it counts as not given: read as the last one, a
    second "Status = published" published a draft (AP-71). A head that says two things is held back: its status
    counts as not given too - a draft -, so neither a second date nor a second slug puts it on the website."""
    meta: dict[str, str] = {}
    twice: set[str] = set()
    for key, value in pairs:
        if key in meta and meta[key] != value:
            twice.add(key)
        meta[key] = value
    return {key: value for key, value in meta.items() if key not in twice and not (twice and key == 'status')}

def _toml_head_pairs(head: str) -> tuple[list[tuple[str, str]], list[tuple[str, str]]]:
    """The keys at the top of a TOML head with their values, and Zola's tags in [taxonomies]. A key in a
    table ([extra], [params], …) belongs to that table - read as the entry's own, a status there published a
    draft (AP-69). A head that is TOML is read by tomllib, with its comments, escapes and strings over several
    lines (AP-70); line by line only a head that is not."""
    from .domain import frontmatter_lines, join_tag_values, unquote_frontmatter_value
    try:
        data = toml_loads(head)
    except Exception:
        data = None
    if data is not None:
        taxonomies = data.get('taxonomies')
        zola = [('tags', taxonomies['tags'])] if isinstance(taxonomies, dict) and 'tags' in taxonomies else []
        pairs = [(str(key).lower(), value) for key, value in data.items()]
        return tuple([(key, text) for key, value in found if (text := _toml_text(value)) is not None] for found in (pairs, zola))
    pairs, zola = [], []
    lines = frontmatter_lines(head)
    for line, table in zip(lines, toml_tables(lines)):
        match = TOML_KEY_RE.match(line)
        if not match or table is None:
            continue
        key, value = toml_key(match), line[match.end():].strip()
        if table and (table, key) != ('[taxonomies]', 'tags'):
            continue
        if key == 'tags' and value.startswith('[') and value.endswith(']'):
            items = re.findall('"((?:[^"\\\\]|\\\\.)*)"|\'([^\']*)\'', value)
            value = join_tag_values([double or single for double, single in items])
        else:
            value = unquote_frontmatter_value(value)
        (zola if table else pairs).append((key, value))
    return pairs, zola

def toml_head_fields(head: str) -> dict[str, str]:
    """The fields of a TOML head: its keys at the top, the tags in Zola's [taxonomies] as its tags."""
    pairs, zola = _toml_head_pairs(head)
    return {**fields_once(pairs), **fields_once(zola)}

def toml_fields_named_twice(raw: str) -> bool:
    """Whether a TOML head names a field twice (status and Status): a damaged head, as in YAML (AP-71). A field at
    the top that is a table as well ([date], date.note) is named twice too: no TOML reader reads it (WK-013). Asked
    only of a head tomllib cannot read - ["date.note"] or ["da te"] is another table, read so it stopped the build (WA-11)."""
    import tomllib
    from .domain import frontmatter_lines
    toml = TOML_HEAD_RE.match(raw)
    found = _toml_head_pairs(toml.group(1)) if toml else ()
    if any(len({key for key, _value in pairs}) != len(pairs) for pairs in found):
        return True
    try:
        toml_loads(toml.group(1)) if toml else None
        return False
    except tomllib.TOMLDecodeError:
        pass
    lines = frontmatter_lines(toml.group(1))
    places = toml_tables(lines)
    tables = {place.strip('[]').split('.')[0] for place in places if place}
    tables |= {re.sub('[\\s\'"=]', '', key.group()).split('.')[0].lower() for line, place in zip(lines, places) if place == '' and not TOML_KEY_RE.match(line) and (key := TOML_ANY_KEY_RE.match(line))}
    return bool(tables & {key for key, _value in found[0]})

def toml_loads(text: str) -> dict[str, Any]:
    """tomllib.loads of a head as the file has it: tomllib knows LF and CRLF only, and a head with CR it could not
    read passed each check that asked it, a date written over a table too (WA-09, WK-013)."""
    import tomllib
    return tomllib.loads(text.replace('\r\n', '\n').replace('\r', '\n'))

def yaml_plain_safe(text: str) -> bool:
    """Whether a YAML reader reads ``text``, written bare behind "key: ", as that very text. Not so with a sign at its
    start YAML gives a meaning, ": " or " #" in it, a tab, or ":" at its end: "Nord: West" made the head no YAML,
    of "Nord # West" a YAML reader read Nord, of "#Friendica" nothing (AP-80)."""
    return not text or (text[0] not in '-?:,[]{}#&*!|>\'"%@`' and ': ' not in text and ' #' not in text and '\t' not in text and not text.endswith(':'))

# A value a YAML reader reads as something other than text: a number (007, 1e3, 0x1F, 1:20), a truth value (yes,
# true, on), null (~), a date (2020-01-02), or = and <<.
_YAML_TYPED_RE = re.compile('^(?:[-+]?[0-9][0-9_]*(?:\\.[0-9_]*)?(?:[eE][-+]?[0-9]+)?|[-+]?\\.[0-9_]+(?:[eE][-+]?[0-9]+)?|[-+]?0[xXoObB][0-9a-fA-F_]+'
                            '|[-+]?[0-9][0-9_]*(?::[0-5]?[0-9])+(?:\\.[0-9_]*)?|[-+]?\\.(?:inf|Inf|INF)|\\.(?:nan|NaN|NAN)'
                            '|[yY]|[yY]es|YES|[nN]|[nN]o|NO|[tT]rue|TRUE|[fF]alse|FALSE|[oO]n|ON|[oO]ff|OFF|~|[nN]ull|NULL|=|<<'
                            '|[0-9]{4}-[0-9]{1,2}-[0-9]{1,2}(?:(?:[Tt]|[ \\t]+).*)?)$')

# The fields that hold text for any reader; a date, a status or an order keeps its own form.
TEXT_FIELDS = frozenset(('title', 'summary', 'category', 'tags', 'author', 'seo_title', 'meta_description', 'image_alt', 'featured_image_caption',
                         'menu_label', 'image', 'featured_image', 'canonical'))

def yaml_text_safe(text: str) -> bool:
    """Whether a YAML reader reads ``text``, written bare, as that very text - its signs and its type (AP-80, AP-82)."""
    return yaml_plain_safe(text) and not (text and _YAML_TYPED_RE.match(text))

def yaml_value(key: str, text: str) -> str:
    """``text`` as Werkstatt writes it behind "key: ": in quotes where a YAML reader read it otherwise - its signs
    (AP-80) and, in a text field, a title 007, yes or 2020-01-02 that YAML reads as a number, a truth value or a
    date (AP-82)."""
    from .domain import _FRONTMATTER_ESCAPES, quote_frontmatter_value
    if text and key in TEXT_FIELDS and _YAML_TYPED_RE.match(text):
        return '"' + ''.join(_FRONTMATTER_ESCAPES.get(char, char) for char in text) + '"'
    return quote_frontmatter_value(text)

# The fields Werkstatt reads from a head, each as one value; tags are read as a list too.
READ_FIELDS = frozenset(('author', 'bing_robots', 'canonical', 'category', 'date', 'featured_image', 'featured_image_caption', 'googlebot_news_robots',
                         'googlebot_robots', 'image', 'image_alt', 'import_source', 'menu_label', 'meta_description', 'modified', 'needs_review', 'robots',
                         'seo_title', 'show_in_menu', 'slug', 'sort_order', 'source_status', 'status', 'summary', 'title', 'trash_base_url',
                         'trash_home_page', 'trash_menu_references', 'trash_public_url'))

def flow_comment(value: str) -> str:
    """The comment behind a YAML flow list of tags - ["a", "b"] # note -, with the spaces before it; "" without
    one. Read as part of the list, it made the list two odd tags; any YAML reader leaves it out (AP-91). Read as
    YAML reads a flow list: a quote opens a text only where an item starts, so C# and O'Brien are plain (AP-94)."""
    text, index, depth, start = value.rstrip(), 0, 0, True
    if not text.lstrip().startswith('['):
        return ''  # a single tag, Bereich [West] # Notiz: the comment is part of it, as for every field (AP-96)
    while index < len(text):
        char = text[index]
        if start and char in '"\'':
            close = index + 1
            while close < len(text) and text[close] != char or text[close:close + 2] == "''" and char == "'":
                close += 2 if (char == '"' and text[close] == '\\') or text[close:close + 2] == "''" else 1
            index, start = close + 1, False
            continue
        if char in '[{':
            depth, start = depth + 1, True
        elif char in ']}':
            depth, start = depth - 1, False
        elif char == ',':
            start = True
        elif not char.isspace():
            start = False
        if depth == 0 and char in ']}':
            rest = text[index + 1:]
            return rest if rest.strip().startswith('#') and rest[:1] in ' \t' else ''
        index += 1
    return ''


_YAML_ESCAPES = {'0': '\0', 'a': '\a', 'b': '\b', 't': '\t', '\t': '\t', 'n': '\n', 'v': '\v', 'f': '\f', 'r': '\r', 'e': '\x1b', ' ': ' ',
                 '"': '"', '/': '/', '\\': '\\', 'N': '\x85', '_': '\xa0', 'L': '\u2028', 'P': '\u2029'}


def _yaml_quoted(text: str, start: int) -> tuple[str, int] | None:
    """The quoted YAML text that opens at ``start`` - escapes in double quotes, '' in single ones - and the index
    behind it; None where it does not close or an escape is unknown."""
    quote, index, out = text[start], start + 1, []
    while index < len(text):
        char = text[index]
        if quote == "'" and char == "'":
            if text[index + 1:index + 2] != "'":
                return ''.join(out), index + 1
            out.append("'")
            index += 2
        elif quote == '"' and char == '"':
            return ''.join(out), index + 1
        elif quote == '"' and char == '\\':
            code = text[index + 1:index + 2]
            size = {'x': 2, 'u': 4, 'U': 8}.get(code, 0)
            digits = text[index + 2:index + 2 + size]
            if size and len(digits) == size and all(c in '0123456789abcdefABCDEF' for c in digits):
                if int(digits, 16) >= 0x110000:
                    return None  # no character: left out, the text changed unseen (P-04)
                out.append(chr(int(digits, 16)))
            elif code in _YAML_ESCAPES:
                out.append(_YAML_ESCAPES[code])
            else:
                return None
            index += 2 + size
        else:
            out.append(char)
            index += 1
    return None


_YAML_NULLS = frozenset(('', '~', 'null', 'Null', 'NULL'))


def _yaml_plain(text: str, anchors: dict[str, str] | None, flow: bool) -> tuple[str | None, bool] | None:
    """One plain YAML text of a tag list, its comment already cut off: the text (None for a null), and whether it
    is written as it reads - an anchor &a or an alias *a is not, and needs the texts the head names (AP-101).
    None where YAML reads no text: a list or map in the list, a tag !x, a block text."""
    text = text.strip()
    if text[:1] == '&':
        name, _space, rest = text[1:].partition(' ')
        quoted = _yaml_quoted(rest.strip(), 0) if rest.strip()[:1] and rest.strip()[:1] in '"\'' else None
        tail = rest.strip()[quoted[1]:] if quoted else ''  # "Nord: West" # Beleg: the comment is no part of it (AP-109)
        found = (quoted[0], True) if quoted and (not tail.strip() or re.match('[ \\t]+#', tail)) else _yaml_plain(rest, anchors, flow) if name and rest.strip() and not quoted else None
        if found is None or found[0] is None or (anchors is not None and name in anchors and anchors[name] is None):
            return None  # a name given twice: which text counts would be a guess, as YAML says (AP-109)
        if anchors is not None:
            anchors[name] = found[0]
        return found[0], False
    if text[:1] == '*':
        return (anchors[text[1:]], False) if anchors is not None and anchors.get(text[1:]) is not None else None
    if text in _YAML_NULLS:
        return None, True
    if text[:1] in ',[]{}#!|>\'"%@`' or (text[:1] in '-?:' and text[1:2] in ('', ' ', '\t')) or ': ' in text or ':\t' in text or text.endswith(':'):
        return None
    if flow and any(c in text for c in '[]{},'):
        return None
    return text, True


def _yaml_cut(text: str) -> tuple[str, bool]:
    """``text`` without the comment behind it (# after a space), and whether there was one."""
    found = re.search('[ \t]#', text)
    return (text[:found.start()], True) if found else (text, text.lstrip().startswith('#'))


def _yaml_flow(text: str, anchors: dict[str, str] | None) -> tuple[list[tuple[str | None, str]], bool] | None:
    """The items of a YAML flow list of texts - [a, "b", 'c'] - as any YAML reader reads them, each with the text
    it is written as, and whether they all are written as they read: a ; inside an item is part of it,
    \\u00f6 in double quotes is ö, a backslash in single quotes or plain stays (AP-97). None for anything else."""
    text = text.strip()
    if not (text.startswith('[') and text.endswith(']')):
        return None
    inner, index, items, exact = text[1:-1], 0, [], True
    while True:
        while index < len(inner) and inner[index] in ' \t':
            index += 1
        if index >= len(inner):
            return items, exact
        start = index
        if inner[index] in '"\'':
            found = _yaml_quoted(inner, index)
            if found is None:
                return None
            value, index = found
            while index < len(inner) and inner[index] in ' \t':
                index += 1
            if index < len(inner) and inner[index] != ',':
                return None
        else:
            end = inner.find(',', index)
            end = len(inner) if end < 0 else end
            plain = inner[index:end].strip()
            read = _yaml_plain(plain, anchors, True) if plain and ' #' not in plain and '\t#' not in plain else None
            if read is None:
                return None
            (value, written), index = read, end
            exact = exact and written
        items.append((value, inner[start:index].strip()))
        index += 1


def yaml_flow_items(text: str) -> list[str] | None:
    """The texts of a YAML flow list - [a, "b", 'c'] -, None for any other form (AP-97)."""
    found = _yaml_flow(text, None)
    return None if found is None else [value for value, _written in found[0] if value is not None]


def _yaml_code(line: str, quote: str, depth: int = 0) -> tuple[str, str, int]:
    """``line`` with its quoted texts blanked out and without its comment, the quote still open at its end and how
    deep it ends in [ ] or { } (``quote``, ``depth``: as it starts). &ort in a comment or a quoted text is no anchor
    (AP-109). A quote starts a quoted text only where a value starts - behind key:, -, an anchor, or in [ ] behind
    [, { or , -, also with an anchor between: [&n "siehe, &ort"] (AP-118); in the middle of a plain text it is a
    character: 12 " lang (AP-112). A quoted key is text too: "notiz, &ort": … (AP-118)."""
    out, index, plain, value = [], 0, False, -1
    if not quote and not depth:
        start = re.match('[ \\t]*(?:-[ \\t]+)*(?:(?:"[^"]*"|\'[^\']*\'|[^\\s#"\'\\[\\]{},][^#]*?):(?:[ \\t]+|$))?(?:[&!]\\S*[ \\t]+)*', line)
        index = value = start.end()
        out.append(re.sub('"[^"]*"|\'[^\']*\'', lambda found: ' ' * len(found.group()), line[:index]))
        plain = line[index:index + 1] not in ('"', "'", '[', '{')
    while index < len(line):
        char = line[index]
        if quote:
            step = 2 if (quote == '"' and char == '\\') or (quote == "'" and line[index:index + 2] == "''") else 1
            if step == 1 and char == quote:
                quote, plain = '', not depth  # behind a quoted value nothing starts again
            out.append(' ' * step)
            index += step
            continue
        if char == '#' and (index == 0 or line[index - 1] in ' \t'):
            break
        before = re.sub('(?:[ \\t]*[&!][^\\s\\[\\]{},]*)+$', '', ''.join(out).rstrip()) if depth else ''.join(out).rstrip()
        if not plain and char in '"\'' and (index == value or not before.strip() or before[-1] in '[{,:'):
            quote = char
        elif not plain and char in '[{':
            depth += 1
        elif not plain and char in ']}' and depth:
            depth -= 1
            plain = not depth
        out.append(' ' if quote else char)
        index += 1
    return ''.join(out), quote, depth


def yaml_anchors(lines: list[str]) -> dict[str, str | None]:
    """The texts a YAML head names with &name in front of a value of its own line - ort: &ort Köln, - &ort
    "Nord: West" # Beleg -, so that *ort in a tag list reads as Köln, as any YAML reader reads it (AP-101). Lines
    of a block text (notiz: | …), quoted texts and comments are text, not anchors; a name given twice, also in a
    list, maps to None: YAML reads no such head, a list using it is not read (AP-106, AP-109)."""
    found: dict[str, str] = {}
    seen: dict[str, int] = {}
    block, quote, depth = None, '', 0  # the indent of the line a block text starts at; the quote and [ ] a line starts in
    for line in lines:
        indent = len(line) - len(line.lstrip())
        if block is not None and (not line.strip() or indent > block):
            continue
        block, inside = None, bool(quote)
        code, quote, depth = _yaml_code(line, quote, depth)
        if not inside and re.match('^[ \\t]*(?:-[ \\t]+|[^\\s#:\\-][^:]*:[ \\t]+)(?:&\\S+[ \\t]+)?[|>][-+0-9]*[ \\t]*(?:#.*)?$', line):
            block = indent
        for name in re.findall('(?:^[ \\t]*(?:-[ \\t]+)*(?:[^\\s#:\\-][^:]*:[ \\t]+)?|[\\[,{][ \\t]*)&([^\\s\\[\\]{},]+)', code):
            seen[name] = seen.get(name, 0) + 1
        match = None if inside else re.match('^[ \\t]*(?:-[ \\t]+|[^\\s#:\\-][^:]*:[ \\t]+)(&\\S+[ \\t]+.*)$', line)
        if match:
            text = match.group(1)
            rest = text.partition(' ')[2].strip()
            _yaml_plain(text if rest[:1] and rest[:1] in '"\'' else _yaml_cut(text)[0], found, False)
    return {name: None if count > 1 else found[name] for name, count in seen.items() if count > 1 or name in found}


def _flow_joined(parts: list[str]) -> tuple[str, bool] | None:
    """A YAML flow list written over the lines ``parts`` as one line, its comments taken out, and whether there
    were any: # after a space and outside quotes starts a comment to the end of its line (AP-103). A backslash
    that ends a line in double quotes joins it to the next without a space, as in YAML; in single quotes it is
    a backslash; a blank line in quotes is a line break (M-02, F-01). None for a quote that does not close."""
    joined, glue, commented, quote, start = '', '', False, '', True
    for part in parts:
        line, index, kept = part, 0, []
        while index < len(line):
            char = line[index]
            if quote:
                kept.append(char)
                if quote == '"' and char == '\\':
                    kept.append(line[index + 1:index + 2])
                    index += 1
                elif char == quote and not (quote == "'" and line[index + 1:index + 2] == "'"):
                    quote = ''
                elif char == quote:
                    kept.append(char)
                    index += 1
            elif char == '#' and (index == 0 or line[index - 1] in ' \t'):
                commented = True
                break
            else:
                if start and char in '"\'':
                    quote = char
                start = char in '[,' or (start and char in ' \t')
                kept.append(char)
            index += 1
        text = ''.join(kept).strip()
        if quote == '"' and _escaped_space_ends(''.join(kept)):
            return None
        if quote and not text:
            joined, glue = joined + '\n', ''
            continue
        escaped = quote == '"' and (len(text) - len(text.rstrip('\\'))) % 2 == 1
        if text:
            joined += glue + (text[:-1] if escaped else text)
            glue = '' if escaped else ' '
    return (None if quote else (joined, commented))


def yaml_tag_list(lines: list[str], anchors: dict[str, str | None] | None = None, nulls: bool = False) -> tuple[list[tuple[str, str]], bool] | None:
    """The tags of a YAML list as any YAML reader reads them - tags: [..], also over several lines, or tags: with
    - x below, with comments, blank lines, texts over several lines, empty items and aliases -, each with the
    text it is written as (a 2020 stays 2020 when written anew), and whether the list can be written anew
    without losing a thing: no comment in it, no anchor or alias (AP-101). None for a single value and for any
    form YAML does not read as a list of texts: there Werkstatt keeps its own reading and changes nothing."""
    value = lines[0].partition(':')[2] if lines else ''
    rest = lines[1:]
    marked = re.match('^[ \\t]*&\\S+[ \\t]+(?=\\[)', value)  # tags: &liste [a, b]: the anchor would be lost (AP-106)
    value = value[marked.end():] if marked else value
    if value.strip().startswith('['):
        joined = _flow_joined([value, *rest])
        found = _yaml_flow(joined[0], anchors) if joined else None
        return None if found is None else ([(v, w) for v, w in found[0] if v is not None or nulls], found[1] and not (joined[1] and rest) and not marked)
    if value.strip()[:1] and value.strip()[:1] in '*&!':
        read = _yaml_plain(_yaml_cut(value)[0], anchors, False) if not rest else None  # tags: *ort, one text
        return None if read is None else ([(read[0], '')] if read[0] is not None else [], False)
    if value.strip() and not value.strip().startswith('#'):
        return None
    items: list[tuple[str | None, str]] = []
    exact, dash, pieces, blank = not value.strip(), None, None, False

    def close() -> bool:
        nonlocal exact
        if pieces is None:
            return True
        if pieces[0][:1] and pieces[0][:1] in '"\'':
            folded = pieces[0].rstrip()
            for piece in pieces[1:]:
                odd = pieces[0][:1] == '"' and (len(folded) - len(folded.rstrip('\\'))) % 2 == 1
                folded = folded[:-1] + piece.strip() if odd else folded + ' ' + piece.strip()
            found = _yaml_quoted(folded, 0)
            after, commented = _yaml_cut(folded[found[1]:]) if found else ('x', False)
            if after.strip():
                return False
            exact = exact and not commented
            items.append((found[0], folded.strip() if len(pieces) == 1 and not commented else ''))
            return True
        texts = []
        for number, piece in enumerate(pieces):
            text, commented = _yaml_cut(piece)
            text = '' if piece.lstrip().startswith('#') else text  # - # note is an empty item, the note no tag (F-02)
            if commented and number < len(pieces) - 1:
                return False
            exact = exact and not commented
            texts.append(text.strip())
        read = _yaml_plain(' '.join(t for t in texts if t), anchors, False)
        if read is None:
            return False
        exact = exact and read[1]
        items.append((read[0], texts[0] if len(pieces) == 1 else ''))
        return True
    for line in rest:
        if not line.strip():
            blank = pieces is not None
            continue
        if line.lstrip().startswith('#'):
            exact = False
            if not close():
                return None
            pieces = None
            continue
        indent = len(line) - len(line.lstrip())
        item = re.match('^[ \\t]*-(?:[ \\t]+(.*))?$', line)
        if item and (dash is None or indent == dash):
            if not close():
                return None
            dash, pieces, blank = indent, [item.group(1) or ''], False
        elif pieces is not None and indent > dash and not blank:
            pieces.append(line)
        else:
            return None
    if not close() or dash is None:
        return None
    return [(v, w) for v, w in items if v is not None or nulls], exact  # nulls: an empty item too, kept where it is (own find)


def yaml_field_end(lines: list[str], index: int) -> int:
    """The last line of the value of the YAML field at ``lines[index]``: indented lines below it, and - x lines
    below a field without a value; blank and comment lines between them count with them."""
    value = lines[index].partition(':')[2].strip()
    empty, last = not value or value.startswith('#'), index  # a comment is no value (AP-79)
    for below in range(index + 1, len(lines)):
        text = lines[below]
        if not text.strip() or text.lstrip().startswith('#'):
            continue
        if text[:1] in ' \t' or (empty and text[:1] == '-'):
            last = below
            continue
        break
    return last


def yaml_tags_field(lines: list[str], index: int) -> tuple[str, int]:
    """The tags of the YAML field at ``lines[index]`` as Werkstatt keeps them, and the index of the line after them:
    a flow list YAML reads as texts as a flow list of JSON texts, which any reader reads alike, a block list as
    "a, b" with quotes where needed (AP-101); else a list
    below the key item by item, or the one line as written - a single value keeps its comment (AP-96)."""
    import json
    from .domain import join_tag_values
    last = yaml_field_end(lines, index)
    listed = yaml_tag_list(lines[index:last + 1], yaml_anchors(lines))
    if listed is not None and lines[index].partition(':')[2].strip().startswith('['):
        return '[' + ', '.join(json.dumps(tag, ensure_ascii=False) for tag, _written in listed[0]) + ']', last + 1
    if listed is not None:
        return join_tag_values([tag for tag, _written in listed[0]]), last + 1
    value = lines[index].partition(':')[2]
    if value.strip():
        return value.rstrip()[:len(value.rstrip()) - len(flow_comment(value))].strip(), index + 1
    items: list[str] = []
    index += 1
    while index < len(lines):
        ahead = next((at for at in range(index, len(lines)) if lines[at].strip() and not lines[at].strip().startswith('#')), len(lines))
        item = re.match('^\\s*-\\s*(.*?)\\s*$', lines[ahead]) if ahead < len(lines) else None  # blank and comment lines between items (AP-91)
        if not item:
            break
        if item.group(1):  # an empty item is no tag; read as one, it stopped the whole project (AP-100)
            items.append(yaml_item(item.group(1)))
        index = ahead + 1
    return join_tag_values(items), index


_UNREAD = object()  # a YAML form the import does not follow (yaml_scalar)
_UNSTORABLE_RE = re.compile('[\\x00-\\x08\\x0b\\x0c\\x0e-\\x1f\\ud800-\\udfff]')


def foreign_head(raw: str, name: str) -> tuple[dict[str, str], str, list[str]]:
    """The head of a Markdown file from another system (Hugo, Jekyll) as a YAML
    reader reads it: "K\\u00f6ln" as Köln, 'O''Brien' as O'Brien, a comment
    behind a value or in place of it left out - also behind tags -, a value
    over several lines or a block text (>- or |) whole. Read as Werkstatt
    reads its own files, a title kept its comment and a summary was ">-"
    (WC-04, WD-01, S-01, N-02, N-03). Werkstatt's own files keep that reading
    (parse_frontmatter, AP-96): Werkstatt writes in quotes what YAML reads
    otherwise (AP-80), and a title written by hand keeps its #. Also returns
    the fields Werkstatt reads that are written in a form the import does not
    follow, taken over as written and named in the preview. A value whose
    escapes make a character no file can hold (\\0, a lone surrogate) is
    refused here, before a preview or a file is written (N-01, N-02, S-02)."""
    from .defaults import FRONTMATTER_RE
    from .domain import frontmatter_lines, parse_frontmatter
    from .i18n import _
    meta, body = parse_frontmatter(raw)
    match = FRONTMATTER_RE.match(raw[1:] if raw.startswith('\ufeff') else raw)
    lines, unread = frontmatter_lines(match.group(1)) if match else [], []
    for index, line in enumerate(lines):
        key, _colon, value = line.partition(':')
        key = key.strip().lower()
        if not line.strip() or line[:1] in ' \t#' or ':' not in line or key not in meta:
            continue
        if key in ('tags', 'tag'):
            meta[key], read = _foreign_tags(lines, index)
            if not read:
                unread.append(key)
            continue
        read = yaml_scalar(lines, index)
        if isinstance(read, str):
            meta[key] = read
        elif read is _UNREAD and key in READ_FIELDS:
            unread.append(key)
    if 'tag' in meta and not meta.get('tags'):
        meta['tags'] = meta.pop('tag')  # taken as the tags, as markdown_tags_from_meta takes it - kept as tag:, the post had none
    from .domain import split_tag_values
    from .import_markdown import markdown_tag_text
    # Checked as they are kept: the tags the import takes, tags: or tag:, after their escapes are read (Y-02, K-01, R-03, L-01, E-01);
    # read as written - parse_tags shows such a character as U+FFFD (NG-03), the import refuses it.
    for key, value in [*meta.items(), *(('tags', tag) for tag in split_tag_values(markdown_tag_text(meta)))]:
        if _UNSTORABLE_RE.search(str(value)):
            raise ValueError(_('The Markdown file “{name}” holds a character in “{field}” that cannot be stored.').format(name=name, field=key))
    return meta, body, unread


def _escaped_space_ends(line: str) -> bool:
    """Whether a line in double quotes ends in an escaped space or tab (\\ followed by blanks): YAML keeps the
    blank, the folding here takes the backslash for a joined line (P-02, P-03)."""
    found = re.search('(\\\\+)[ \t]+$', line)
    return bool(found) and len(found.group(1)) % 2 == 1

def _open_escaped_blank(lines: list[str]) -> bool:
    """Whether the double-quoted value that opens lines[0] ends a line in an escaped blank while it is still open.
    A comment behind its closing quote is no part of it, a backslash at its end neither (WK-007, WK-008)."""
    for number, line in enumerate(lines):
        if re.match('(?:[^"\\\\]|\\\\.)*"', line[1:] if number == 0 else line):
            return False
        if _escaped_space_ends(line):
            return True
    return False


def _foreign_tags(lines: list[str], index: int) -> tuple[str, bool]:
    """The tags of the field at lines[index] (tags: or tag:) as Werkstatt keeps
    them, and whether the import read them: a list - in [ ] or of - items, on
    the line or the next, with an anchor or an alias - as yaml_tag_list reads
    it, a single value as every field. What it does not read with certainty
    gives no tags and is named: a fall back to the lines as written made a
    comment a public tag (A9-01, M-01, F-02), and a list in a list or a map
    went in as text (M-03, F-03). A comment alone is no value (L-02, E-02)."""
    first = lines[index].partition(':')[2].strip()
    end = yaml_field_end(lines, index) + 1  # with the indented lines behind it: in quotes, '    # B' is text
    field = lines[index + 1:end] + list(itertools.takewhile(lambda line: not line.strip() or line[:1] in ' \t', lines[end:]))
    content = [at for at, line in enumerate(field) if line.strip() and not line.strip().startswith('#')]
    start = first if first and not first.startswith('#') else field[content[0]].strip() if content else ''
    item = start[:1] == '-' and start[1:2] in ('', ' ', '\t')
    if not start:
        return '', True
    if item or start[0] in '[&*!':
        # A list that begins on the next line, read as YAML reads it there: behind the key.
        written = [lines[index], *field] if first == start else ['tags:', *field] if item else ['tags: ' + start, *field[content[0] + 1:]]
        found = yaml_tag_list(written, yaml_anchors(lines))
        return ('[' + ', '.join(json.dumps(tag, ensure_ascii=False) for tag, _written in found[0]) + ']', True) if found else ('', False)
    read = yaml_scalar(lines, index)
    if not isinstance(read, str):
        return '', False
    return ('[' + json.dumps(read, ensure_ascii=False) + ']' if start[0] in '"\'' else read), True


def yaml_scalar(lines: list[str], index: int) -> Any:
    """The text of the YAML field at lines[index] as a YAML reader reads it:
    quoted (folded over the indented lines below, a backslash at a line end
    joins), plain (folded until a comment), or a block text; a comment alone
    is no value. _UNREAD for a form not followed: a list, a map, an anchor,
    an alias, a YAML tag, a quote that does not close."""
    written = lines[index].partition(':')[2]  # the line the value stands in, as written
    text = written.strip()
    below = list(itertools.takewhile(lambda line: not line.strip() or line[:1] in ' \t', lines[index + 1:]))
    if text.startswith('#'):
        text = ''
    if not text:
        while below and (not below[0].strip() or below[0].strip().startswith('#')):
            below.pop(0)
        if not below:
            return ''
        written, text, below = below[0], below[0].strip(), below[1:]
    if text[0] in '[{' or text == '-' or text[:2] in ('- ', '-\t'):
        return _UNREAD  # a list or a map is no text; -foo is (K-03, R-05)
    if text[0] in '&*!%@`':
        return _UNREAD
    if text[0] in '|>':
        block = _yaml_block(_yaml_cut(text)[0].strip(), below)
        return _UNREAD if block is None else block
    if text[0] == '"' and _open_escaped_blank([written.lstrip(), *below]):
        return _UNREAD
    if text[0] in '"\'':
        folded, gap = text.rstrip(' \t'), 0
        for line in below:
            if not line.strip():
                gap += 1
                continue
            escaped = text[0] == '"' and (len(folded) - len(folded.rstrip('\\'))) % 2 == 1
            folded = (folded[:-1] if escaped else folded) + ('\n' * gap if gap else '' if escaped else ' ') + line.strip(' \t')
            gap = 0
        found = _yaml_quoted(folded, 0)
        return found[0] if found and (not folded[found[1]:].strip() or re.match('[ \t]+#', folded[found[1]:])) else _UNREAD
    plain, comment = _yaml_cut(text)
    plain, gap = plain.strip(), 0
    for line in below:
        part, had = ('', True) if line.strip().startswith('#') else _yaml_cut(line.strip())
        if not part.strip():
            gap, comment = gap + (not line.strip()), comment or had
            continue
        if comment:
            return _UNREAD  # text after a comment is no YAML
        plain += ('\n' * gap if gap else ' ') + part.strip()
        gap, comment = 0, had
    return _UNREAD if ': ' in plain or ':\n' in plain or plain.endswith(':') else plain


def _yaml_block(head: str, below: list[str]) -> str | None:
    """A YAML block text, | as written or > folded, with its chomping (-, +)."""
    match = re.fullmatch('([|>])(?:([1-9])([-+]?)|([-+])([1-9]?))?', head)
    if not match:
        return None
    indent, chomp, lines = int(match.group(2) or match.group(5) or 0), match.group(3) or match.group(4) or '', []
    leading = 0  # blank lines before the first text count for its indentation, as YAML reads it
    for line in below:
        width = len(line) - len(line.lstrip(' '))
        if line.strip():
            indent = indent or max(width, leading)
            if width < indent or not width:
                break
        elif not indent:
            leading = max(leading, len(line))
        lines.append(line[indent:] if line.strip() or (indent and len(line) > indent) else '')
    ends = len(lines) - len(list(itertools.takewhile(lambda line: not line, reversed(lines))))
    content, text, gap, before = lines[:ends], '', 0, None
    for line in content:
        if not line:
            gap += 1
            continue
        more = line[:1] in ' \t'
        if match.group(1) == '|' or before is None:
            text += '\n' * (gap + (before is not None)) + line
        else:
            text += '\n' * (gap + (more or before)) if gap or more or before else ' '
            text += line
        gap, before = 0, more
    if not content:
        return '\n' * len(lines) if chomp == '+' else ''
    return text + ('' if chomp == '-' else '\n' if not chomp else '\n' * (len(lines) - ends + 1))


def yaml_item(text: str) -> str:
    """One item of a YAML block list (- "K\\u00f6ln"): a quoted one as YAML reads it, else as Werkstatt reads a value."""
    from .domain import unquote_frontmatter_value
    text = text.strip()
    found = _yaml_quoted(text, 0) if text[:1] and text[:1] in '"\'' else None
    return found[0] if found is not None and found[1] == len(text) else unquote_frontmatter_value(text)


def head_is_damaged(raw: str) -> bool:
    """Whether the head of ``raw`` is damaged: a YAML head without its end, a line at its margin that is no field,
    a field named twice - in a TOML head too (AP-71). An indented key belongs to a map under the field above it
    (ES-10). A list or a text below a field without a value belongs to it as well, unless Werkstatt reads that
    field as one value - aliases: with - /alt/ below is YAML, also with a comment behind aliases:, and read as
    damaged, it stopped the build of the whole website (ES-15, AP-79); a list under category, or a line that goes on the value of the field above, Werkstatt would
    read as something else, and the build stops at it (NB-7)."""
    from .defaults import FRONTMATTER_RE
    from .domain import frontmatter_field_lines, frontmatter_lines
    if not raw.startswith('---'):
        return toml_fields_named_twice(raw)
    match = FRONTMATTER_RE.match(raw)
    if not match:
        return True
    seen: set[str] = set()
    open_list = False
    for line in frontmatter_field_lines(match.group(1)):
        stripped = line.strip()
        if not stripped or stripped.startswith('#') or (line[:1] in ' \t' and ':' in line) or (open_list and line[:1] in ' \t-'):
            continue
        if ':' not in line or line[:1] in ' \t':
            return True
        key, _colon, value = line.partition(':')
        key = key.strip().lower()
        if not key or key in seen:
            return True
        seen.add(key)
        # A comment is no value (AP-79); tags: with a comment Werkstatt reads as that tag, a list below would be lost.
        open_list = (not value.strip() or (value.strip().startswith('#') and key != 'tags')) and key not in READ_FIELDS
        # A tag list in [ ] goes on over the lines below until it closes, for any YAML reader (AP-101).
        open_list = open_list or (key == 'tags' and value.strip()[:1] in ('[', '&'))
    return tags_list_unreadable(frontmatter_lines(match.group(1)))


def tags_list_unreadable(lines: list[str]) -> bool:
    """Whether the tags of the YAML head ``lines`` are written as a list - in [ ], below tags:, with an anchor or
    alias - that Werkstatt cannot read as YAML reads it: a list that does not close, an alias it cannot tell.
    Read otherwise, a comment became a tag on the website (AP-103, AP-104); such a head stops the build and is
    named, and no tag of it is changed."""
    for index, line in enumerate(lines):
        if line[:1] in ' \t#-' or line.partition(':')[0].strip().lower() != 'tags' or ':' not in line:
            continue
        value, last = line.partition(':')[2].strip(), yaml_field_end(lines, index)
        # Items below tags: that are no texts (- zwei: drei) Werkstatt reads as text and builds (NB-7); a quoted item it
        # cannot read would show half of it.
        quoted = any(re.match('^[ \\t]*-[ \\t]+["\'&*]', below) for below in lines[index + 1:last + 1])  # an anchor or alias too (AP-109)
        if value[:1] in ('[', '&', '*', '!') or (last > index and (not value or value.startswith('#')) and quoted):
            return yaml_tag_list(lines[index:last + 1], yaml_anchors(lines)) is None
        return False
    return False

def head_keys(raw: str) -> list[str] | None:
    """The keys at the top of the head of ``raw``, lowercased and as often as they stand there; [] without a head,
    None for a head that cannot be read (its end missing). A head with a field twice is damaged, yet readable."""
    from .defaults import FRONTMATTER_RE
    from .domain import frontmatter_field_lines
    toml = TOML_HEAD_RE.match(raw)
    if toml:
        return [key for key, _value in _toml_head_pairs(toml.group(1))[0]]
    match = FRONTMATTER_RE.match(raw) if raw.startswith('---') else None
    if not match:
        return None if raw.startswith('---') else []
    return [line.partition(':')[0].strip().lower() for line in frontmatter_field_lines(match.group(1)) if ':' in line and line[:1] not in ' \t#']

def unreadable_date_warnings(project: Path) -> list[tuple[str, str]]:
    """What the project check says about each date that cannot be read, and where."""
    from .media import markdown_files
    from .content import _read_content_text, is_public_status
    from .domain import normalize_loaded_status, parse_frontmatter
    from .i18n import _
    found: list[tuple[str, str]] = []
    for folder in ('content', 'pages'):
        for file in sorted(markdown_files(project / folder)):
            try:
                meta = parse_frontmatter(_read_content_text(file))[0]
            except OSError:
                continue
            value = str(meta.get('date') or '').strip()
            if value and read_datetime_text(value) is None:
                held_back = folder == 'content' and is_public_status(normalize_loaded_status(meta.get('status'), default='entwurf'))
                text = 'This date cannot be read, so the post stays off the website until it is corrected: {value}' if held_back else 'This date cannot be read, so the entry shows the current time: {value}'
                found.append((_(text).format(value=value), f'{folder}/{file.name}'))
            value = str(meta.get('modified') or '').strip()
            if value and read_datetime_text(value) is None:
                found.append((_('This modified date cannot be read, so the entry shows its date: {value}').format(value=value), f'{folder}/{file.name}'))
    return found
