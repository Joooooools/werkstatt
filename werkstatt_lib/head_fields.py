# SPDX-License-Identifier: AGPL-3.0-only
# Werkstatt – © 2026 Jools – https://kjojo.de
# GNU AGPL v3 with additional terms under section 7, see LICENSE
"""Fields Werkstatt changes in the head of an entry on its own, line by line.

Some changes write a field into the head of an entry nobody opened: the trash keeps the menu links of an entry
and whether it was the home page there (trash_menu_references, trash_home_page, trash_public_url,
trash_base_url), and a tag or category renamed, merged or deleted changes the tags and the category of each
post that has it. Written as a new head, the head lost all Werkstatt does not read - a map under extra, a TOML
table, comments, the order of its lines - and a TOML head came back as YAML (AP-74). These changes touch only
the lines of their fields now: a field that stands there gets its new value in its place, a new one a line of
its own, one that goes is taken out with the lines that belong to it. Every other byte stays.

The result is read again before it counts: Werkstatt has to read the fields it meant to write, and a head that
is TOML has to stay TOML with every other value as it was. Where that does not hold - a head Werkstatt cannot
change line by line - the caller writes the head anew, as before.
"""
from __future__ import annotations

import json
import re
from typing import Any

TRASH_FIELDS = ('trash_menu_references', 'trash_home_page', 'trash_public_url', 'trash_base_url')


def _parts(raw: str) -> tuple[int, int, bool, list[str], list[str]] | None:
    """Where the inside of the head of ``raw`` starts and ends, whether it is TOML, its lines and the line ends
    after them; None without a head."""
    from .defaults import FRONTMATTER_RE
    from .foreign_forms import TOML_HEAD_RE
    mark = 1 if raw.startswith('﻿') else 0
    toml = TOML_HEAD_RE.match(raw[mark:])
    match = toml or (FRONTMATTER_RE.match(raw[mark:]) if raw[mark:].startswith('---') else None)
    if not match:
        return None
    start, end = mark + match.start(1), mark + match.end(1)
    end -= 1 if raw[start:end].endswith('\r') else 0   # the CR of the line that closes the head
    parts = re.split('(\r\n|\r|\n)', raw[start:end])
    return start, end, bool(toml), parts[0::2], parts[1::2] + ['']


def _ranges(lines: list[str], toml: bool, name: str) -> list[tuple[int, int, str]]:
    """The lines of field ``name`` at the top of a head, each from its key to the last line of its value, and how
    it stands there. In TOML the tags Werkstatt reads are Zola's when there are any - in [taxonomies], as
    taxonomies.tags or in taxonomies = { … } -, and a tags list at the top beside them is another list (AP-81)."""
    import re
    from .foreign_forms import TOML_ANY_KEY_RE, TOML_KEY_RE, toml_key, toml_tables, yaml_field_end
    from .moved_links import _yaml_key
    found: list[tuple[int, int, str]] = []
    if toml:
        places = toml_tables(lines)
        last_of = lambda index: next((below - 1 for below in range(index + 1, len(lines)) if places[below] is not None), len(lines) - 1)
        zola: list[tuple[int, int, str]] = []
        for index, line in enumerate(lines):
            key = TOML_ANY_KEY_RE.match(line) if places[index] in ('', '[taxonomies]') else None
            parts = re.sub('[\\s"\']', '', line[:key.end()].rstrip().rstrip('=')).split('.') if key else []
            if places[index] == '[taxonomies]' and parts == ['tags']:
                zola.append((index, last_of(index), 'field'))
            elif places[index] == '' and parts == ['taxonomies', 'tags']:
                zola.append((index, last_of(index), 'field'))
            elif places[index] == '' and parts == ['taxonomies'] and line[key.end():].lstrip().startswith('{'):
                zola.append((index, last_of(index), 'inline'))
            elif places[index] == '' and len(parts) == 1 and (match := TOML_KEY_RE.match(line)) and toml_key(match) == name:
                found.append((index, last_of(index), 'field'))
        return zola if name == 'tags' and zola else found
    for index, line in enumerate(lines):
        if line[:1] in ' \t#-' or ':' not in line or _yaml_key(line) != name:
            continue
        found.append((index, yaml_field_end(lines, index), 'field'))  # as parse_frontmatter reads it
    return found


def _toml_value(name: str, value: Any) -> str:
    from .domain import split_tag_values
    text = lambda item: json.dumps(str(item), ensure_ascii=False).replace('\x7f', '\\u007f')
    if name == 'tags':
        return '[' + ', '.join(text(tag) for tag in split_tag_values(value)) + ']'
    return text(', '.join(map(str, value)) if isinstance(value, list) else str(value).strip())


def _toml_comment(line: str) -> str:
    """The comment at the end of a TOML line with the spaces before it - "" without one; a # in a string is none."""
    quote, index = '', 0
    while index < len(line):
        char = line[index]
        if quote:
            if quote == '"' and char == '\\':
                index += 1
            elif line.startswith(quote, index):
                index += len(quote) - 1
                quote = ''
        elif line.startswith(('"""', "\'\'\'"), index):
            quote = line[index:index + 3]
            index += 2
        elif char in '"\'':
            quote = char
        elif char == '#':
            return line[len(line[:index].rstrip()):]
        index += 1
    return ''


def _toml_items(text: str) -> list[tuple[str | None, str]] | None:
    """The items of a TOML array - ["Alt", 2020, '''Wald''', true] - each [the tag Werkstatt reads or None for an
    empty text, the text it is written as]: a number stays a number, a text a text, both of them (AP-114, AP-120);
    None for an array Werkstatt cannot write anew item by item losing nothing - a comment, an array or a table in
    it."""
    import tomllib
    from .foreign_forms import _toml_text
    try:
        values = tomllib.loads('v = ' + text)['v']
    except (tomllib.TOMLDecodeError, KeyError):
        return None
    if not isinstance(values, list) or any(isinstance(item, (list, dict)) for item in values):
        return None
    inner, pieces, start, index = text.strip()[1:-1], [], 0, 0
    while index < len(inner):
        char, triple = inner[index], inner[index:index + 3]
        if triple in ('"""', "'''"):
            close = inner.find(triple, index + 3)
            while close >= 0 and triple == '"""' and (close - index - 3 - len(inner[index + 3:close].rstrip('\\'))) % 2:
                close = inner.find(triple, close + 1)  # \""" is no end
            if close < 0:
                return None
            index = close + 3
            while inner[index:index + 1] == triple[0]:
                index += 1  # up to two quotes more belong to the text: """a""""
            continue
        if char in '"\'':
            close = index + 1
            while close < len(inner) and inner[close] != char:
                close += 2 if char == '"' and inner[close] == '\\' else 1
            index = close + 1
            continue
        if char == '#':
            return None
        if char == ',':
            pieces.append(inner[start:index])
            start = index + 1
        index += 1
    pieces = [piece.strip() for piece in [*pieces, inner[start:]] if piece.strip()]
    if len(pieces) != len(values):
        return None
    items: list[tuple[str | None, str]] = []
    for piece, value in zip(pieces, values):
        try:
            if not _same(tomllib.loads('v = ' + piece)['v'], value):
                return None
        except tomllib.TOMLDecodeError:
            return None
        tag = str(_toml_text(value)).strip()
        items.append((tag or None, piece))
    return items


def _old_items(old: list[str], toml: bool, how: str) -> list[tuple[str | None, str]] | None:
    """The items of a tags list as they stand - YAML [..] or - x below tags:, TOML [..] at tags =, also in
    taxonomies = { … } -, each [the tag Werkstatt reads, None for an item that is none (null, ~, "", " "), the
    text it is written as]; None for any other form and for a list that cannot be written anew losing nothing."""
    import re
    from .foreign_forms import TOML_ANY_KEY_RE, yaml_tag_list
    if not old:
        return None
    if not toml:
        listed = yaml_tag_list(old, nulls=True)
        return [(None if tag is None or not tag.strip() else tag.strip(), text) for tag, text in listed[0]] if listed and listed[1] else None
    if how == 'inline':
        found = re.search('\\btags\\s*=\\s*(\\[[^\\[\\]]*\\])', old[0]) if len(old) == 1 else None
        return _toml_items(found.group(1)) if found else None
    key = TOML_ANY_KEY_RE.match(old[0])
    if not key or any(_toml_comment(line) for line in old[:-1]):
        return None
    text = '\n'.join([old[0][key.end():], *old[1:]])
    text = text[:len(text) - len(_toml_comment(old[-1]))].strip()
    return _toml_items(text) if text.startswith('[') else None


def _list_texts(old: list[tuple[str | None, str]], new: list[str], write, places: Any = None) -> list[str]:
    """The items of a tag list written anew: each item that stays as it was written - 2020 stays 2020 and "2020"
    stays "2020", both of them (AP-105) -, in its place; a renamed or merged one in the place of the first it
    replaces, the others of them gone (AP-108); a new one before the next item that stays, or at the end. Items
    are told apart by their place, not by the text Werkstatt shows for them. An item that is no tag (-, null, ~,
    "", " ") stays where and as it was (AP-115). ``places``: {'once': tag} - the tag tags were merged into stands
    once, in the place of the first of them and of it (AP-116)."""
    from .domain import split_tag_values
    items = list(old)
    once = places.get('once') if isinstance(places, dict) else None
    shown = list(dict.fromkeys(tag for tag, _text in items if tag is not None))
    kept = [tag for tag in shown if tag in new and tag != once]
    # A tag that comes before others it stood behind - Neu merged into the place of Alt - is moved: gone from its
    # place, written where it is asked for; the others keep their places (AP-108).
    order, placed, moved = {tag: index for index, tag in enumerate(kept)}, set(), set()
    for tag in [tag for tag in new if tag in order]:
        (moved if any(other not in placed and other not in moved for other in kept[:order[tag]]) else placed).add(tag)
    kept = [tag for tag in kept if tag not in moved]
    gone: list[list[str]] = [[] for _tag in range(len(kept) + 1)]
    added: list[list[str]] = [[] for _tag in range(len(kept) + 1)]
    for names, into in ((shown, gone), ([tag for tag in new if split_tag_values(tag)], added)):
        step = 0
        for tag in names:
            if step < len(kept) and tag == kept[step]:
                step += 1
            elif tag not in kept:
                into[step].append(tag)
    renamed = {tag: target for left, right in zip(gone, added) for tag, target in zip(left, right)}
    texts, done, step, at = [], set(), 0, {tag: index for index, tag in enumerate(kept)}
    for tag, text in items:
        if tag is None:
            texts.append(text)
        elif tag in at:
            while step <= at[tag]:
                texts += [write(target) for target in added[step][len(gone[step]):]]
                step += 1
            texts.append(text or write(tag))
        elif tag in renamed and tag not in done:
            done.add(tag)
            texts.append(write(renamed[tag]))
    for index in range(step, len(added)):
        texts += [write(target) for target in added[index][len(gone[index]):]]
    return texts


def _line(name: str, value: Any, toml: bool, old: list[str], how: str = 'field', places: Any = None) -> str | None:
    """The line (or lines) of a field, written so that Werkstatt reads ``value`` back. A field that stood there
    keeps its key as it was written (Tags, "tags", taxonomies.tags); tags that stood as a YAML list below their
    key stay such a list, indented as they were; Zola's tags in taxonomies = { … } change in that line."""
    import re
    from .domain import join_tag_values, split_tag_values
    from .foreign_forms import TOML_ANY_KEY_RE, flow_comment, yaml_tag_list, yaml_value
    if toml:
        # A TOML list of texts is written anew item by item, as a YAML list: Garten twice stays twice (AP-114).
        items = _old_items(old, True, how) if name == 'tags' else None
        key = TOML_ANY_KEY_RE.match(old[0]) if old else None
        if name == 'tags' and items is None and old and (re.search('\\btags\\s*=\\s*\\[', old[0]) if how == 'inline' else key and old[0][key.end():].lstrip().startswith('[')):
            return None  # a list it cannot write anew item by item - [1, 2] in it, a comment - is not written from the tags shown: 2020 became "2020" (AP-120)
        toml_write = lambda tag: json.dumps(tag, ensure_ascii=False).replace('\x7f', '\\u007f')
        array = _toml_value(name, value) if items is None else '[' + ', '.join(_list_texts(items, split_tag_values(value), toml_write, places)) + ']'
        if how == 'inline':
            if len(old) != 1:
                return None
            changed, count = re.subn('(\\btags\\s*=\\s*)\\[[^\\[\\]]*\\]', lambda match: match.group(1) + array, old[0])
            return changed if count == 1 else None
        if any(_toml_comment(line) for line in old[:-1]):
            return None  # a comment inside a list over several lines would be lost: nothing is changed (AP-91)
        # A comment behind the value stays behind the new one (ES-18).
        return (old[0][:key.end()] if key else f'{name} = ') + array + (_toml_comment(old[-1]) if old else '')
    if isinstance(value, list) and name != 'tags':
        value = ', '.join(str(item) for item in value)
    if any(line.lstrip().startswith('#') for line in old[1:]):
        return None  # a comment line between the items would be lost (AP-91)
    key = old[0].partition(':')[0] if old and ':' in old[0] else name
    flow = bool(old) and old[0].partition(':')[2].strip().startswith('[')
    listed = yaml_tag_list(old, nulls=True) if name == 'tags' and old else None  # without the texts of aliases: those stay as they are
    if name == 'tags' and (not listed[1] if listed else flow or len(old) > 1):
        return None  # a comment, anchor or alias in the list, or a form read otherwise, would be lost (AP-101)
    texts = _list_texts(_old_items(old, False, how) or [] if listed else [], split_tag_values(value), lambda tag: json.dumps(tag, ensure_ascii=False) if flow else yaml_value('tags', tag), places)
    if name == 'tags' and flow:
        # Tags written as a flow list stay a list for any YAML reader; as "a, b" they became one text (AP-90).
        return f'{key}: [' + ', '.join(texts) + ']' + flow_comment(old[0].partition(':')[2])
    if name == 'tags' and listed and not texts:
        return f'{key}: []'  # a list without its last tag stays a list for a YAML reader, not nothing (own find)
    items = [line for line in old[1:] if re.match('^[ \t]*-(?:[ \t]|$)', line)]
    if name == 'tags' and items and not old[0].partition(':')[2].strip() and listed and texts:
        indent = items[0][:len(items[0]) - len(items[0].lstrip())]
        return key + ':' + ''.join('\n' + indent + ('- ' + text if text else '-') for text in texts)
    return f'{key}: ' + (join_tag_values(value) if name == 'tags' else yaml_value(name, str(value).strip()))


def head_with_values(raw: str, values: dict[str, Any], spots: Any = None) -> str | None:
    """``raw`` with each field in ``values`` set to its value, or taken out where the value is None, changed
    line by line; None where that cannot be done keeping all else of the head."""
    import tomllib
    from .domain import parse_frontmatter, split_tag_values
    from .foreign_forms import TOML_KEY_RE, head_is_damaged, toml_loads, toml_tables
    from .moved_links import _yaml_takes_a_line
    found = _parts(raw)
    if found is None:
        return None
    start, end, toml, lines, ends = found
    newline = next((sep for sep in ends if sep), '\n')
    # Each line of the head as [text, line end]; None for a line taken out; new lines go in front of a line or at the end.
    entries: list[list[str] | None] = [[line, sep] for line, sep in zip(lines, ends)]
    front: dict[int, list[str]] = {}
    tail: list[str] = []
    in_zola = False  # whether the tags changed are Zola's: the keys at the top stay then, tags too (AP-81)
    places = toml_tables(lines) if toml else []
    for name, value in values.items():
        spans = _ranges(lines, toml, name)
        in_zola = in_zola or (toml and name == 'tags' and any(places[first] == '[taxonomies]' or not TOML_KEY_RE.match(lines[first]) or how == 'inline' for first, _last, how in spans))
        for first, last, how in spans:
            line = None if value is None else _line(name, value, toml, lines[first:last + 1], how, spots)
            if value is not None and line is None:
                return None
            for index in range(first, last + 1):
                entries[index] = None
            if line is not None:
                entries[first] = [line.replace('\n', newline), ends[last]]
        if value is not None and not spans:
            tail.append(_line(name, value, toml, [name + ':']) or '')
    if tail and not toml and not _yaml_takes_a_line(lines, name=next(iter(values))):
        return None
    if tail:
        # Like the date of a page (moved_links._head_with_date): in TOML above the first table, in YAML at the end,
        # or on top where the head ends in an indented line or its document ends with "...".
        top = next((index for index, place in enumerate(places) if place), len(lines))
        last_line = next((line for line in reversed(lines) if line.strip()), '')
        if toml and top < len(lines):
            front[top], tail = tail, []
        elif not toml and (last_line[:1] in (' ', '\t') or any(line.startswith('...') for line in lines)):
            front[0], tail = tail, []
    rows: list[list[str]] = []
    for index, entry in enumerate(entries):
        rows += [[line, newline] for line in front.get(index, [])]
        if entry is not None:
            rows.append(list(entry))
    rows += [[line, newline] for line in tail]
    if not rows:
        return None
    rows[-1][1] = ''  # the inside of a head ends without a line end of its own
    for row in rows[:-1]:
        row[1] = row[1] or newline
    inner = ''.join(text + sep for text, sep in rows)
    result = raw[:start] + inner + raw[end:]
    # Read back: Werkstatt reads what was meant, the rest of the head as it was.
    before, after = parse_frontmatter(raw)[0], parse_frontmatter(result)[0]
    want = {key: value for key, value in before.items() if key not in values}
    want.update({key: value for key, value in values.items() if value is not None})
    if spots and sorted(split_tag_values(after.get('tags') or '')) == sorted(split_tag_values(want.get('tags') or '')):
        want['tags'] = after.get('tags')  # a tag back in its place: there, not where it was asked for (AP-110)
    norm = lambda meta: {key: split_tag_values(value) if key == 'tags' else str(', '.join(map(str, value)) if isinstance(value, list) else value).strip() for key, value in meta.items()}
    if norm(after) != norm(want) or parse_frontmatter(result)[1] != parse_frontmatter(raw)[1] or head_is_damaged(result) != head_is_damaged(raw):
        return None
    if toml:
        try:
            old = toml_loads(raw[start:end])
        except tomllib.TOMLDecodeError:
            return result
        try:
            new = toml_loads(inner)
        except tomllib.TOMLDecodeError:
            return None
        drop = lambda data: {key: value for key, value in data.items() if (key.lower() not in values or (in_zola and key.lower() == 'tags')) and key != 'taxonomies'}
        rest = lambda data: {key: value for key, value in data['taxonomies'].items() if not (in_zola and key == 'tags')} if isinstance(data.get('taxonomies'), dict) else data.get('taxonomies')
        if not _same(drop(new), drop(old)) or not _same(rest(new), rest(old)):
            return None
    return result


def _whole(raw: str) -> bool:
    """Whether writing the head of ``raw`` anew keeps all of it: no head, or a YAML head whose lines are the very
    lines Werkstatt writes for its fields, in any order. Never a TOML head - written anew it became YAML, its keys
    lowercased, its comments gone, 007 a number (AP-86)."""
    from .domain import parse_frontmatter, serialize_frontmatter
    found = _parts(raw)
    if found is None:
        return True
    if found[2]:
        return False
    meta, _body = parse_frontmatter(raw)
    written = serialize_frontmatter(meta, '').split('\n---\n')[0].split('\n')[1:]
    return sorted(line for line in found[3] if line.strip()) == sorted(line for line in written if line.strip())


def _same(one: Any, other: Any) -> bool:
    """Whether two heads as tomllib reads them hold the same: nan is nan here (AP-86)."""
    return json.dumps(one, sort_keys=True, default=repr) == json.dumps(other, sort_keys=True, default=repr)


def _refused(name: str) -> ValueError:
    from .i18n import _
    return ValueError(_('Nothing was changed: Werkstatt cannot change the head of {file} line by line, and written anew it would lose details Werkstatt does not read. Please change it there yourself.').format(file=name))


def head_without_fields(raw: str, names: tuple[str, ...] = TRASH_FIELDS) -> str:
    """``raw`` without the fields ``names`` in its head - the ones the trash added. A head with nothing else in it
    goes too, as it did when the head was written anew: an entry without a head comes back without one (ES-9).
    Where the lines cannot be taken out, a head Werkstatt would lose details of keeps them (AP-82)."""
    from .domain import parse_frontmatter, serialize_frontmatter
    meta, body = parse_frontmatter(raw)
    if not any(name in meta for name in names):
        return raw
    result = head_with_values(raw, {name: None for name in names if name in meta})
    if result is None:
        return serialize_frontmatter({key: value for key, value in meta.items() if key not in names}, body) if _whole(raw) else raw
    found = _parts(result)
    if found is not None and not any(line.strip() for line in found[3]):
        return serialize_frontmatter({}, body)
    return result


def head_with_fields(raw: str, fields: dict[str, Any], name: str = '') -> str:
    """``raw`` with ``fields`` in its head, line by line where it can be done; else the head written anew, but only
    where nothing of it is lost - otherwise nothing is changed and the error names the file (AP-82)."""
    from .domain import parse_frontmatter, serialize_frontmatter
    result = head_with_values(raw, fields)
    if result is not None:
        return result
    if not _whole(raw):
        raise _refused(name)
    meta, body = parse_frontmatter(raw)
    return serialize_frontmatter({**meta, **fields}, body)


def head_rewritten(raw: str, meta: dict[str, Any], updated: dict[str, Any], body: str, name: str = '', places: Any = None) -> str:
    """``raw`` with the fields that differ between ``meta`` (as read) and ``updated`` changed line by line - a tag
    or category renamed, merged or deleted in each post that has it; else the head written anew, but only where
    nothing of it is lost: a TOML head with Zola's tags as taxonomies = { … } over several lines lost the rest of
    the head, also a tags list beside them (AP-82). Then nothing is changed, and the error names the file."""
    from .domain import serialize_frontmatter
    from .domain import split_tag_values
    same = lambda key: split_tag_values(updated.get(key) or '') == split_tag_values(meta.get(key) or '') if key == 'tags' else updated.get(key) == meta.get(key)
    changes = {key: updated.get(key) for key in {*meta, *updated} if not same(key)}  # tags the same as read are no change (AP-90)
    result = head_with_values(raw, changes, places) if changes else raw
    result = head_with_values(raw, changes) if result is None and places else result  # its places gone: as asked (AP-110)
    if result is None and not _whole(raw):
        raise _refused(name)
    return result if result is not None else serialize_frontmatter(updated, body)
