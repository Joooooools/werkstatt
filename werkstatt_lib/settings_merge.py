# SPDX-License-Identifier: AGPL-3.0-only
# Werkstatt – © 2026 Jools – https://kjojo.de
# GNU AGPL v3 with additional terms under section 7, see LICENSE
"""Settings saved from two windows: the entries of a list or a mapping, each for itself."""

from __future__ import annotations

import hashlib
import json
import re

from typing import Any

from .locking import _synchronized

# The lists of the settings whose rows have an id of their own.
ROW_LISTS = ('menu', 'footer_menu', 'widget_menu', 'widgets')
# The key a row carries its id under on its way: to the interface and back, into the trash and back. Never
# in site.json. It was 'id', and a project whose rows had a field of that name lost it at the next save (AP-22).
ROW_ID = 'werkstatt_row'
# What Werkstatt itself says in a row; any other field is the project's own.
ROW_FIELDS = {'menu': ('label', 'url', 'enabled', 'new_window', 'rel'), 'widgets': ('type', 'title', 'enabled', 'count', 'text', 'menu_key')}
# The fields of these that hold several values, each ticked for itself in the interface.
ROW_VALUE_SETS = ('rel',)
_ROW_ID_RE = re.compile('[A-Za-z0-9_-]{1,40}')


def _text(item: Any) -> str:
    """A row as it is compared: all it says, without what Werkstatt itself puts on a row (its id, the mark of a sample row)."""
    if isinstance(item, dict):
        item = {key: value for key, value in item.items() if not str(key).startswith('werkstatt_')}
    return json.dumps(item, sort_keys=True, ensure_ascii=False)


def _id(item: Any) -> str:
    """The id a row carries, '' for none or one no id can be."""
    value = item.get(ROW_ID) if isinstance(item, dict) else None
    return value if isinstance(value, str) and _ROW_ID_RE.fullmatch(value) else ''


def _pairs(before: list[int], after: list[int], old: list[str], new: list[str]) -> list[tuple[int, int]]:
    """Which of the rows that made way became which of the rows that stand there now: one for one, in
    their order; of more rows than came, those that are most like the new ones."""
    from difflib import SequenceMatcher
    if len(before) == len(after) or len(before) * len(after) > 2500:
        return list(zip(before, after))
    like = [[SequenceMatcher(None, old[index], new[position], autojunk=False).ratio() for position in after] for index in before]
    best = [[0.0] * (len(after) + 1) for _row in range(len(before) + 1)]
    for i in range(len(before) - 1, -1, -1):
        for j in range(len(after) - 1, -1, -1):
            best[i][j] = max(best[i + 1][j], best[i][j + 1], like[i][j] + best[i + 1][j + 1])
    pairs: list[tuple[int, int]] = []
    i = j = 0
    while i < len(before) and j < len(after):
        if best[i][j] == like[i][j] + best[i + 1][j + 1]:
            pairs.append((before[i], after[j]))
            i, j = (i + 1, j + 1)
        elif best[i + 1][j] >= best[i][j + 1]:
            i += 1
        else:
            j += 1
    return pairs


def _rows_by_content(old: list[str], new: list[str], alike: bool=True) -> list[int | None]:
    """For each row of a list without ids the row of the older list it most likely is, or None: a row
    with the same content, where it stood or elsewhere; else the row that stood where it stands. A guess,
    for rows nobody gave an id: the rows a program other than the interface sends, and the rows of a list
    after Werkstatt itself changed it (a link moved with its page). Without ``alike`` the texts are
    digests: rows are the same or not, none is more like another."""
    from difflib import SequenceMatcher
    owner: list[int | None] = [None] * len(new)
    taken: set[int] = set()
    for block in SequenceMatcher(None, old, new, autojunk=False).get_matching_blocks():
        for offset in range(block.size):
            owner[block.b + offset] = block.a + offset
            taken.add(block.a + offset)
    free: dict[str, list[int]] = {}
    for index, text in enumerate(old):
        if index not in taken:
            free.setdefault(text, []).append(index)
    moved: set[int] = set()
    for position, text in enumerate(new):
        if owner[position] is None and free.get(text):
            owner[position] = free[text].pop(0)
            taken.add(owner[position])
            moved.add(position)
    elsewhere = {owner[position] for position in moved}
    there = [index for index in range(len(old)) if index not in elsewhere]
    here = [position for position in range(len(new)) if position not in moved]
    for kind, first, last, new_first, new_last in SequenceMatcher(None, [old[index] for index in there], [new[position] for position in here], autojunk=False).get_opcodes():
        if kind == 'replace' and (alike or last - first == new_last - new_first):
            for index, position in _pairs(there[first:last], here[new_first:new_last], old, new):
                if owner[position] is None and index not in taken:
                    owner[position] = index
                    taken.add(index)
    gone = [index for index in range(len(old)) if index not in taken]
    come = [position for position in range(len(new)) if owner[position] is None]
    if len(gone) == 1 and len(come) == 1:
        owner[come[0]] = gone[0]
    return owner


def _rows_of(base: list[Any], rows: list[Any]) -> list[int | None]:
    """For each row of a list the row of ``base`` it is, or None for a new one.

    A row is the row with its id. Told by what it says and where it stands,
    a row was taken for another one again and again: told by its fields that
    stayed, a list of one row renamed in two windows held both names
    (AP-11); told by its place, two rows renamed and swapped in one window
    were each the other, and a new name from the second window went to the
    wrong link (AP-14); and two rows that say the same cannot be told apart
    at all (AP-16). The interface gets every row with its id and sends it
    back with the row. A row with an id the base does not know is a new
    row, whatever it says: taken for the row of the base that says the
    same, an entry removed and made anew in one window was renamed from
    the older view of another (AP-18). Only a row without an id is the
    row of the base that says exactly the same, if one is left; and where
    no ids were sent at all - by a program that never read them - the
    rows are told by content and place, as well as that goes."""
    known: dict[str, int] = {}
    for index, item in enumerate(base):
        if _id(item):
            known.setdefault(_id(item), index)
    if not known or not any(_id(row) for row in rows):
        return _rows_by_content([_text(item) for item in base], [_text(item) for item in rows])
    owner: list[int | None] = [None] * len(rows)
    taken: set[int] = set()
    for position, row in enumerate(rows):
        index = known.get(_id(row))
        if index is not None and index not in taken:
            owner[position] = index
            taken.add(index)
    for position, row in enumerate(rows):
        if owner[position] is None and not _id(row):
            index = next((index for index, item in enumerate(base) if index not in taken and _text(item) == _text(row)), None)
            if index is not None:
                owner[position] = index
                taken.add(index)
    return owner


def _values_of_both(base: Any, saved: Any, form: Any) -> str:
    """A field of several values (rel) both windows changed, value by value:
    what the form ticked comes in, what it unticked goes, the rest is as
    saved. The values travel as one text, and the later window's text
    counted whole: nofollow ticked in one window was gone when another
    ticked sponsored from its older view, and ugc unticked in the one was
    back (AP-27)."""
    was, kept, now = (str(value or '').split() for value in (base, saved, form))
    return ' '.join([value for value in kept if value in now or value not in was] + [value for value in now if value not in was and value not in kept])


def _row_of_both(base: Any, saved: Any, form: Any, fields: tuple[str, ...]=()) -> Any:
    """A row both windows changed, field by field: what the form changed
    against the row it was drawn from, laid over the row as it is saved by
    now; of a field both changed, the later change - of a field of several
    values each value for itself (_values_of_both). Taken whole from the
    form, the row lost what the other window had changed in another field:
    the link that had moved with its page pointed to the old address again
    after the menu item was renamed from an older view, and the options or
    the text set meanwhile were gone (AP-24)."""
    if not (isinstance(base, dict) and isinstance(saved, dict) and isinstance(form, dict)):
        return form
    gone = object()
    row = {key: value for key, value in saved.items() if not str(key).startswith('werkstatt_')}
    for key in [key for key in list(base) + list(form) if not str(key).startswith('werkstatt_')]:
        if form.get(key, gone) != base.get(key, gone):
            value = _values_of_both(base.get(key), saved.get(key), form.get(key)) if key in fields and key in ROW_VALUE_SETS else form.get(key, gone)
            if value is gone or (key in fields and key in ROW_VALUE_SETS and not value):
                row.pop(key, None)
            else:
                row[key] = value
    return row


def _merged_rows(base: list[Any], current: list[Any], form: list[Any], fields: tuple[str, ...]=()) -> list[Any]:
    from .i18n import _
    theirs, ours = (_rows_of(base, current), _rows_of(base, form))
    there = {index: position for position, index in enumerate(theirs) if index is not None}
    here = {index: position for position, index in enumerate(ours) if index is not None}
    changed_there = {index for index, position in there.items() if _text(current[position]) != _text(base[index])}
    changed_here = {index for index, position in here.items() if _text(form[position]) != _text(base[index])}
    # One window changed a row the other one removed: neither may be lost without a word.
    if any(index not in there for index in changed_here) or any(index not in here for index in changed_there):
        raise ValueError(_('This list was changed in another window meanwhile: an entry changed in one window was removed in the other. Nothing was saved. Reload the page and make your change again.'))
    kept = set(there) & set(here)
    # The order of the window that sorted the rows anew; of both, the later one.
    order_here = [index for index in ours if index in kept]
    order = order_here if order_here != sorted(order_here) else [index for index in theirs if index in kept]

    def added(rows: list[Any], owners: list[int | None]) -> dict[int | None, list[Any]]:
        """The new rows of a list, each behind the kept row it follows there (None: at the start)."""
        found: dict[int | None, list[Any]] = {}
        behind: int | None = None
        for row, index in zip(rows, owners):
            if index is None:
                found.setdefault(behind, []).append(row)
            elif index in kept:
                behind = index
        return found
    added_there, added_here = (added(current, theirs), added(form, ours))
    # A new row of the form that is saved already (its answer never arrived): the form has the later text.
    saved = {_id(row) for row, index in zip(current, theirs) if index is None and _id(row)}
    again = {_id(row): row for row, index in zip(form, ours) if index is None and _id(row) in saved}
    merged: list[Any] = []
    for index in [None] + order:
        if index is not None:
            saved_row = current[there[index]]
            row = saved_row if index not in changed_here else _row_of_both(base[index], saved_row, form[here[index]], fields) if index in changed_there else form[here[index]]
            # A row keeps the id it is saved with.
            merged.append({**row, ROW_ID: _id(saved_row)} if isinstance(row, dict) and _id(saved_row) else row)
        first = [again.get(_id(row), row) for row in added_there.get(index, [])]
        merged.extend(first)
        # The same new row from both windows is one row.
        merged.extend(row for row in added_here.get(index, []) if _id(row) not in again and _text(row) not in {_text(other) for other in first})
    return merged


def _with_own_fields(base: list[Any], form: list[Any], fields: tuple[str, ...]) -> list[Any]:
    """The rows of a form, each with the fields of the row it was drawn from that are the project's own
    and that the form does not name: the interface sends what its fields say, and a row with a field of
    the project's own counted as changed in every form - the next save took the field out of the row,
    whatever was changed (AP-23)."""
    rows: list[Any] = []
    for row, index in zip(form, _rows_of(base, form)):
        if index is not None and isinstance(row, dict) and isinstance(base[index], dict):
            own = {key: value for key, value in base[index].items() if key not in fields and key not in row and not str(key).startswith('werkstatt_')}
            row = {**row, **own} if own else row
        rows.append(row)
    return rows


def _rows_returning(base: list[Any], current: list[Any], form: list[Any], fields: tuple[str, ...], trashed: Any) -> tuple[list[Any], list[Any]]:
    """A menu item the form gave a new link while the saved menu no longer
    has it, because it went into the trash with the page, post, tag or
    category it led to (``trashed``: those rows by their ids, read when
    asked): it no longer leads there, so it is back - the row from the
    trash with what the form changed, as a row the form adds. Base and
    form come back without and with it. Told as a row changed here and
    removed there, a reader alone in one window was refused the save (ES-1);
    saved as a new row beside the one in the trash, the menu held the link
    twice once its old target came back, and what the project itself keeps
    in the row stayed with the old one (AP-37)."""
    saved = {_id(row) for row in current}
    back: dict[int, Any] = {}
    found: Any = None
    for position, index in enumerate(_rows_of(base, form)):
        row = form[position]
        if index is None or not (isinstance(row, dict) and isinstance(base[index], dict)):
            continue
        row_id = _id(base[index])
        if not row_id or row_id != _id(row) or row_id in saved or str(row.get('url') or '') == str(base[index].get('url') or ''):
            continue
        found = trashed() if found is None else found
        if isinstance(found.get(row_id), dict):
            back[index] = (position, {**_row_of_both(base[index], found[row_id], row, fields), ROW_ID: row_id})
    if not back:
        return (base, form)
    rows = {position: row for position, row in back.values()}
    return ([row for index, row in enumerate(base) if index not in back], [rows.get(position, row) for position, row in enumerate(form)])


def _back_in_place(rows: list[Any], back: set[str], order: Any) -> list[Any]:
    """The rows of a list, those that came back with this save (``back``, by id) at the places the list
    remembers for them (row_place) - where that knows them. A row the list never had, one the form adds,
    stays behind the row it follows in the form and goes with it: put "before the row it stood before",
    a row that came back passed the new row its form had set behind it (AP-44). The rows that came back
    are placed one after the other, in the order remembered, each among the rows placed by then: each
    measured at the other where the form had them, two of them stayed where the older form showed them,
    and the order another window had saved meanwhile was gone (AP-45)."""
    order = order if isinstance(order, list) else []
    groups: list[list[Any]] = [[]]
    for row in rows:
        if _id(row) and _id(row) in order:
            groups.append([row])
        else:
            groups[-1].append(row)
    placed = [group for group in groups[1:] if _id(group[0]) not in back]
    for group in sorted((group for group in groups[1:] if _id(group[0]) in back), key=lambda group: order.index(_id(group[0]))):
        placed.insert(row_place([other[0] for other in placed], group[0], order) or 0, group)
    return groups[0] + [row for group in placed for row in group]


def merged_collection(base: Any, current: Any, form: Any, fields: tuple[str, ...]=(), trashed: Any=None, order: Any=None) -> Any:
    """A list or a mapping of the settings that a form changed against
    ``base``, with the changes of that form laid over what is saved by now
    (``current``). A menu and the widgets are one field each: two windows
    opened on the same menu each added an entry and saved, both were told
    "saved", and the entry of the first was gone - the second wrote its whole
    list back (AP-1). Now each entry counts for itself, as each field does
    (F01): what the form added, changed or removed is added, changed or
    removed; what someone else added or changed meanwhile stays; of an entry
    both changed each field keeps its change, a field both changed the later
    one (_row_of_both). Anything else is the form's value.

    A row is followed where it goes (_rows_of): moved in one window and
    renamed in the other it stands once, in its new place and with its new
    name (AP-7). The rows stand in the order of the window that sorted them.
    A row changed in one window and removed in the other cannot be both:
    that save is refused and says so. Rows are compared in all they say: an
    option set on a row in one window - a new window, nofollow - is a change
    like any other (AP-12). ``fields`` names what Werkstatt itself says in
    a row of this list: any other field of a row stays with it. ``trashed``
    gives the rows of this list that went into the trash with what they led
    to (_rows_returning). Such a row is back as a row the form adds, and
    stood where the form has it: another window had moved it and saved
    before its target went, and the save of a window that only gave it a
    new link put it back where it had been (AP-42). Unless the form itself
    sorted its rows, it goes where the list remembers it (``order``: that
    order, read when asked - rows_order)."""
    if isinstance(base, dict) and isinstance(current, dict) and isinstance(form, dict):
        merged = {key: value for key, value in current.items() if key not in base or key in form}
        merged.update({key: value for key, value in form.items() if key not in base or value != base[key]})
        return merged
    if not (isinstance(base, list) and isinstance(current, list) and isinstance(form, list)):
        return form
    if fields:
        form = _with_own_fields(base, form, fields)
    back: set[str] = set()
    if trashed is not None:
        drawn = [index for index in _rows_of(base, form) if index is not None]
        before, (base, form) = (base, _rows_returning(base, current, form, fields, trashed))
        back = {_id(row) for row in before} - {_id(row) for row in base} if order is not None and drawn == sorted(drawn) else set()
    if [_text(item) for item in current] == [_text(item) for item in base] and (not any(_id(item) for item in base) or [_id(item) for item in current] == [_id(item) for item in base]):
        # Nothing was saved meanwhile: the form's rows, each row that was there with the id it is saved with -
        # also where the form was drawn from rows without their ids and named them anew.
        merged = [{**row, ROW_ID: _id(current[index])} if index is not None and isinstance(row, dict) and _id(current[index]) else row for row, index in zip(form, _rows_of(base, form))]
    else:
        merged = _merged_rows(base, current, form, fields)
    return _back_in_place(merged, back, order()) if back else merged


def _digest(row: Any) -> str:
    return hashlib.sha256(_text(row).encode('utf-8', 'surrogatepass')).hexdigest()[:16]


def _remembered(value: Any) -> list[tuple[str, str]]:
    """The ids of a list as site.json holds them: (id, digest of what the row said) for each row, in their order."""
    return [(pair[0], pair[1]) for pair in value if isinstance(pair, list) and len(pair) == 2 and all(isinstance(part, str) for part in pair) and _ROW_ID_RE.fullmatch(pair[0])] if isinstance(value, list) else []


def _new_id(digest: str, nth: int, used: set[str]) -> str:
    """An id for a row without one, from what it says and which of the rows saying the same it is."""
    attempt = 0
    while True:
        made = 'r' + hashlib.sha256(f'{digest} {nth} {attempt}'.encode('ascii')).hexdigest()[:12]
        if made not in used:
            return made
        attempt += 1


def row_ids(rows: Any, remembered: Any) -> list[str]:
    """The id of each row of a list as it is read. site.json holds them
    beside the rows, each with a digest of what its row said
    (``remembered``), in the order of the rows: Werkstatt writes both
    together. Where they no longer agree - the file was changed by hand or
    by an older Werkstatt - a row keeps its id while it says the same,
    where it stands or elsewhere, and a row changed where it stood keeps it
    too (_rows_by_content). A row without one gets it from what it says and
    which of the rows saying the same it is: the same id each time it is
    read, before anything is saved."""
    rows = rows if isinstance(rows, list) else []
    old = _remembered(remembered)
    digests = [_digest(row) for row in rows]
    owners = _rows_by_content([digest for _old_id, digest in old], digests, alike=False)
    ids: list[str] = [''] * len(rows)
    used: set[str] = set()
    for position, owner in enumerate(owners):
        if owner is not None and old[owner][0] not in used:
            ids[position] = old[owner][0]
            used.add(ids[position])
    seen: dict[str, int] = {}
    for position, digest in enumerate(digests):
        seen[digest] = seen.get(digest, 0) + 1
        if not ids[position]:
            ids[position] = _new_id(digest, seen[digest], used)
            used.add(ids[position])
    return ids


def rows_with_ids(rows: Any, remembered: Any) -> Any:
    """The rows of a list, each with its id (row_ids) - as the interface gets them."""
    if not isinstance(rows, list):
        return rows
    return [{**row, ROW_ID: row_id} if isinstance(row, dict) else row for row, row_id in zip(rows, row_ids(rows, remembered))]


def rows_known(rows: Any, old_rows: Any) -> Any:
    """The rows of a list about to be saved, each row that was there
    before with the id it had (``old_rows``: the list as saved until now,
    with its ids). A row that carries its id is that row: the interface
    sends the id back, and what Werkstatt itself moves - into the trash and
    back, to another address - takes it along. In a list with such rows a
    row without an id, or with an empty one, is a new one; given the id of a saved row that said
    the same, a widget back from the trash became the widget beside it, and
    a new name for that one went to the wrong widget (AP-19). Of two rows
    with the same id the first one has it. Only a list in which no row
    carries an id - a program other than the interface sent it - is told
    by what its rows say: the same list keeps its ids place by place, a
    changed one as well as that goes (_rows_by_content)."""
    if not isinstance(rows, list):
        return rows
    old_rows = old_rows if isinstance(old_rows, list) else []
    if any(isinstance(row, dict) and ROW_ID in row for row in rows):
        seen: set[str] = set()
        known: list[Any] = []
        for row in rows:
            if isinstance(row, dict) and ROW_ID in row and (not _id(row) or _id(row) in seen):
                row = {key: value for key, value in row.items() if key != ROW_ID}
            seen.add(_id(row))
            known.append(row)
        return known
    old, new = ([_text(row) for row in old_rows], [_text(row) for row in rows])
    owners: list[int | None] = list(range(len(rows))) if old == new else _rows_by_content(old, new, alike=False)
    return [{**row, ROW_ID: _id(old_rows[owner])} if owner is not None and isinstance(row, dict) and _id(old_rows[owner]) else row for row, owner in zip(rows, owners)]


def taken_row_ids(rows: list[Any]) -> list[list[str]]:
    """What site.json remembers of the ids of a list about to be saved,
    and the rows without them: the ids stand beside the rows, not in them,
    so that a row is saved as it always was. A row without an id is a new
    row and gets an id no row ever had: made from what the row says, the
    id of a row that went to the trash came back with the next new row
    saying the same, and an older view of the one was a view of the other."""
    import secrets
    ids = [_id(row) for row in rows]
    used = {row_id for row_id in ids if row_id}
    for position, row in enumerate(rows):
        if isinstance(row, dict):
            row.pop(ROW_ID, None)
        while not ids[position]:
            made = 'r' + secrets.token_hex(6)
            if made not in used:
                ids[position] = made
                used.add(made)
    return [[row_id, _digest(row)] for row_id, row in zip(ids, rows)]


def rows_order(ids: list[str], before: Any) -> list[str]:
    """The ids of the rows of a list in their order and, between them, the
    ids of the rows that left it, each before the row it stood before
    (``before``: that order as it was until now). A row back from the
    trash finds its place by it (row_place). What a row in the trash knew
    of its place were the rows around it when it left: of two rows that
    went one after the other the second knew nothing of the first, and
    brought back in the order they went, they stood the other way round;
    a widget knew only the number of its place, and came back before a
    widget it had stood behind (AP-28)."""
    order = list(ids)
    here = set(ids)
    behind: str | None = None
    for row_id in reversed(list(dict.fromkeys(value for value in before if isinstance(value, str) and _ROW_ID_RE.fullmatch(value))) if isinstance(before, list) else []):
        if row_id not in here:
            order.insert(order.index(behind) if behind is not None else len(order), row_id)
        behind = row_id
    return order


def row_place(rows: Any, item: Any, order: Any) -> int | None:
    """Where a row back from the trash goes in its list, by the order the
    list remembers (rows_order): before the nearest row that stood behind
    it and is there, else behind the nearest one that stood before it.
    None where that order does not know the row."""
    order = order if isinstance(order, list) else []
    if not _id(item) or _id(item) not in order:
        return None
    where = {_id(row): position for position, row in enumerate(rows) if _id(row)}
    at = order.index(_id(item))
    behind = next((where[other] for other in order[at + 1:] if other in where), None)
    if behind is not None:
        return behind
    return next((where[other] + 1 for other in reversed(order[:at]) if other in where), None)


def shows_same(one: Any, other: Any) -> bool:
    """Whether two menu items show the same: all Werkstatt reads of them, as
    it reads it (config._clean_menu). Compared as they were written, an item
    in a trash from before rel had one order was another item than the same
    one made anew, and came back beside it (AP-31)."""
    from .config import _clean_menu
    read = lambda item: [str(row.get(key) or '') for row in _clean_menu([item])[:1] for key in ROW_FIELDS['menu']]
    return read(one) == read(other)


_MENU_LISTS = {'header': 'menu', 'footer': 'footer_menu', 'widget': 'widget_menu'}


def _trash_rows(project: Any, strict: bool = False) -> list[dict[str, Any]]:
    """The rows that lie in the trash and may come back, each with the
    list it left ('list'), its id ('id'), the row itself ('item') and the
    entry of the trash it lies in ('kind', 'trash_file'); 'with' says
    whether it went with a page, post, tag or category (True) or was put
    there by its own button. An id says which row of ITS list a row is:
    lists of a project from before the ids hold rows with the same id
    where they say the same, and compared without their lists, a menu item
    in the trash was taken for the one of another menu (AP-38). ``strict``:
    a trash file that cannot be read is an error, not a file without rows -
    taken for one, a save left its trash as it was (AP-92)."""
    from .config import strict_json_loads
    from .content import _read_content_text
    from .domain import parse_frontmatter
    from .media import is_apple_double
    from .trash import trash_kind_dir
    found: list[dict[str, Any]] = []

    def take(kind: str, trash_file: str, references: Any, went_with: bool) -> None:
        for reference in references if isinstance(references, list) else []:
            if isinstance(reference, dict) and _id(reference.get('item')) and str(reference.get('menu_key') or '') in ROW_LISTS:
                found.append({'kind': kind, 'trash_file': trash_file, 'list': str(reference['menu_key']), 'id': _id(reference['item']), 'item': reference['item'], 'with': went_with})
    for entry in _trash_metadata(project, strict)[0]:
        data = entry.get('data') if isinstance(entry, dict) else None
        if not isinstance(data, dict):
            continue
        kind, trash_file = (str(entry.get('kind') or ''), str(entry.get('trash_file') or ''))
        if kind in ('menu', 'widget'):
            take(kind, trash_file, [{'menu_key': 'widgets' if kind == 'widget' else _MENU_LISTS.get(str(data.get('menu_key') or 'header'), 'menu'), 'item': data.get('item')}], False)
        else:
            take(kind, trash_file, data.get('menu_references'), True)
    for kind in ('post', 'page'):
        folder = trash_kind_dir(project, kind)
        try:
            files = sorted(file for file in folder.iterdir() if file.is_file() and not file.is_symlink() and not is_apple_double(file))
        except (OSError, ValueError) as exc:
            if strict and folder.exists():
                _trash_read(folder, lambda: (_ for _ in ()).throw(OSError(str(exc))))
            files = []
        for file in files:
            try:
                raw = _trash_read(file, lambda: _read_content_text(file)) if strict else _read_content_text(file)
                if 'trash_menu_references' in raw:
                    take(kind, file.name, strict_json_loads(str(parse_frontmatter(raw)[0].get('trash_menu_references') or '[]')), True)
            except TrashUnreadable:
                raise
            except (OSError, ValueError, RecursionError):
                continue
    return found


@_synchronized
def empty_trash_seen(project: Any, kind: Any='all', seen: Any=None) -> dict[str, Any] | None:
    """Empty the trash as a window showed it (``seen``: its entries by kind and name) and say what went:
    'count', and 'purged', the entries by kind and name - or None, and nothing is gone, where the trash
    holds an entry of that kind the window never showed. Looked at by the window and emptied with a
    second request, the trash lost for good what another window had moved there between the two (AP-43):
    both are one step here. A request that does not say what it saw empties the trash as it is. What a
    window showed and another one brought back meanwhile did not go here: the answer names what did."""
    from .trash import empty_trash, list_trash
    names = lambda: [(str(item.get('kind') or ''), str(item.get('trash_file') or '')) for item in list_trash(project)]
    before = names()
    if isinstance(seen, list):
        shown = {(str(item.get('kind') or ''), str(item.get('trash_file') or '')) for item in seen if isinstance(item, dict)}
        if any(name not in shown for name in before if kind in ('all', name[0])):
            return None
    count = empty_trash(project, kind)
    left = set(names())
    return {'count': count, 'purged': [{'kind': entry_kind, 'trash_file': name} for entry_kind, name in before if (entry_kind, name) not in left]}


def _trash_entry_names(project: Any) -> set[tuple[str, str]]:
    """The entries of the trash that hold a page, post, tag, category, menu item or widget, each by kind and name."""
    from .media import is_apple_double
    from .trash import read_trash_metadata, trash_kind_dir
    try:
        names = {(str(entry.get('kind') or ''), str(entry.get('trash_file') or '')) for entry in read_trash_metadata(project) if isinstance(entry, dict)}
    except (OSError, ValueError, RecursionError):
        names = set()
    for kind in ('post', 'page'):
        try:
            names.update((kind, file.name) for file in trash_kind_dir(project, kind).iterdir() if not is_apple_double(file))
        except (OSError, ValueError):
            pass
    return names


@_synchronized
def trashed_by(project: Any, action: Any, *args: Any) -> tuple[Any, list[dict[str, str]]]:
    """What ``action`` returns for the project, and the entries of the trash it made, each by kind and
    name. The window that asked needs them: a menu item that went with what this window itself moved to
    the trash is no conflict with another window (ES-1), one that went with what another window moved
    there is. Looked up afterwards by slug or title among the entries new to that window, the page
    another window had removed meanwhile counted as its own where its title was the slug of the page
    removed here, and a text typed into its menu item was gone without a word (AP-41)."""
    before = _trash_entry_names(project)
    result = action(project, *args)
    return (result, [{'kind': kind, 'trash_file': name} for kind, name in sorted(_trash_entry_names(project) - before)])


def trashed_row_ids(project: Any) -> dict[str, set[str]]:
    """The ids of the rows that lie in the trash and may come back, by the
    list they left: menu items and widgets put there by their button, and
    the menu items that went with their page, post, tag or category. Read
    for a save: a trash file not read is an error, not one without rows (AP-95)."""
    ids: dict[str, set[str]] = {}
    for row in _trash_rows(project, strict=True):
        ids.setdefault(row['list'], set()).add(row['id'])
    return ids


def content_trash_rows(project: Any) -> dict[str, dict[str, Any]]:
    """The menu items that went into the trash with their page, post, tag or category: by list, each by its id.
    Read for a save: a trash file not read was taken for one without rows, and the save spoke of another window (AP-95)."""
    rows: dict[str, dict[str, Any]] = {}
    for row in _trash_rows(project, strict=True):
        if row['with']:
            rows.setdefault(row['list'], {}).setdefault(row['id'], row['item'])
    return rows


def trash_rows_shown(project: Any, entries: Any) -> Any:
    """The trash as the interface gets it: a menu item or a widget put there
    by its button with the id of its row and the list it left
    ('werkstatt_list'), a page, post, tag or category with the menu items
    that went with it ('werkstatt_rows': list and id of each). A window
    that typed into a row knows by it why the server no longer has that
    row. Another window removed it - then the next save says so (AP-30).
    Or it went with what it led to, which this very window may have moved
    to the trash itself: told the same way, a reader alone in one window
    was refused the next save of the menu with a word about another window
    (ES-1). A row the trash does not name at all was removed for good:
    known only by the entries still there, a row another window had
    deleted for good stood in the menu again after the next save, or a
    text typed into it was gone without a word (AP-35)."""
    if not isinstance(entries, list):
        return entries
    button: dict[tuple[str, str], dict[str, Any]] = {}
    went: dict[tuple[str, str], list[list[str]]] = {}
    absent: dict[str, set[str]] = {}
    for row in _trash_rows(project):
        absent.setdefault(row['list'], set()).add(row['id'])
        if row['with']:
            went.setdefault((row['kind'], row['trash_file']), []).append([row['list'], row['id']])
        else:
            button[(row['kind'], row['trash_file'])] = {ROW_ID: row['id'], 'werkstatt_list': row['list']}
    # A held link can have moved after the form was opened. Send its saved
    # position and its next active neighbour alongside the trash reference.
    positions: dict[tuple[str, str], tuple[int, str]] = {}
    if went:
        for list_key, order in site_row_order(project).items():
            gone = absent.get(list_key, set())
            following = ''
            for index in reversed(range(len(order))):
                row_id = order[index]
                if row_id in gone:
                    positions[list_key, row_id] = (index, following)
                else:
                    following = row_id
    shown: list[Any] = []
    for entry in entries:
        key = (str(entry.get('kind')), str(entry.get('trash_file'))) if isinstance(entry, dict) else ('', '')
        if key in went:
            places = [[name, row_id, *positions[name, row_id]] for name, row_id in went[key] if (name, row_id) in positions]
            shown.append({**entry, 'werkstatt_rows': went[key], 'werkstatt_places': places})
        else:
            shown.append({**entry, **button[key]} if key in button else entry)
    return shown


def trash_settlement(project: Any, document: Any) -> tuple[dict[str, str], dict[str, float]]:
    """What the trash has to forget when ``document`` is saved as site.json: a menu item that stands in its
    menu is no longer an item of that menu in the trash. It went there with the page, post, tag or category it
    led to, and came back with a new link (_rows_returning) - the trash entry of what it led to forgets it. Left
    there, it came back a second time with its old target, beside the row it had become (AP-37). The texts of
    the trash files and trash.json, with the times of the trash files of pages (a page without a date in its
    head shows the time of its file, AP-77), for the one journal commit that saves the settings with them: saved
    one after the other, a failing or killed write left a menu without its trash, and a link removed afterwards
    came back with its page (AP-92). A trash file that cannot be read stops the save, naming the file."""
    from .archive_io import keeps_file_date
    from .config import strict_json_loads
    from .content import _read_content_text
    from .domain import parse_frontmatter
    from .head_fields import head_with_fields
    from .trash import _trash_metadata_text, trash_kind_dir
    from pathlib import Path
    active = {key: {row_id for row_id, _digest_of in _remembered(saved_row_ids(document).get(key))} for key in ROW_LISTS}
    stale = {(row['kind'], row['trash_file']) for row in _trash_rows(project, strict=True) if row['with'] and row['id'] in active[row['list']]}
    files: dict[str, str] = {}
    dates: dict[str, float] = {}
    if not stale:
        return files, dates

    def kept(references: Any) -> list[Any]:
        return [reference for reference in references if not (isinstance(reference, dict) and _id(reference.get('item')) and _id(reference.get('item')) in active.get(str(reference.get('menu_key') or ''), ()))]
    for kind in ('post', 'page'):
        for name in sorted(trash_file for entry_kind, trash_file in stale if entry_kind == kind):
            file = trash_kind_dir(project, kind) / name
            raw = _trash_read(file, lambda: _read_content_text(file))
            try:
                references = strict_json_loads(str(parse_frontmatter(raw)[0].get('trash_menu_references') or '[]'))
            except (ValueError, RecursionError):
                continue
            left = kept(references) if isinstance(references, list) else references
            if isinstance(references, list) and left != references:
                rel = file.relative_to(project).as_posix()
                files[rel] = head_with_fields(raw, {'trash_menu_references': json.dumps(left, ensure_ascii=False, separators=(',', ':'))}, file.name)  # line by line (AP-74)
                if keeps_file_date(Path(rel)):
                    dates[rel] = _trash_read(file, lambda: file.stat().st_mtime)
    items, readable = _trash_metadata(project, True)  # read once, and for this save (AP-99)
    if readable:
        changed = False
        for entry in items:
            data = entry.get('data') if isinstance(entry, dict) else None
            if isinstance(data, dict) and (str(entry.get('kind')), str(entry.get('trash_file'))) in stale and isinstance(data.get('menu_references'), list):
                data['menu_references'] = kept(data['menu_references'])
                changed = True
        if changed:
            files['trash/trash.json'] = _trash_metadata_text(items)
    return files, dates


def _trash_metadata(project: Any, strict: bool) -> tuple[list[dict[str, Any]], bool]:
    """The entries of trash.json and whether it could be read as a list. Read for a save (``strict``), a file
    that cannot be read stops the save and names it: read as empty, the save succeeded with the trash entry of a
    tag or category unchanged, and a link removed afterwards came back with it (AP-99). A damaged file is told
    elsewhere (_trash_metadata_parse_error) and settles nothing."""
    from .config import strict_json_loads
    from .trash import _trash_metadata_read_path, normalize_trash_metadata_items, read_trash_metadata
    if not strict:
        return read_trash_metadata(project), True
    path = _trash_metadata_read_path(project)
    if not path.exists():
        return [], True
    data = _trash_read(path, path.read_bytes)
    try:
        parsed = strict_json_loads(data.decode('utf-8'))
    except (ValueError, RecursionError):
        return [], False
    return normalize_trash_metadata_items(parsed), isinstance(parsed, list)


class TrashUnreadable(ValueError):
    """A file in the trash that could not be read while a save settles the trash (AP-92)."""


def _trash_read(file: Any, read: Any) -> Any:
    """``read()`` of a file in the trash; a failure stops the save it belongs to and names the file (AP-92)."""
    from .i18n import _
    try:
        return read()
    except OSError as exc:
        raise TrashUnreadable(_('Nothing was saved: Werkstatt could not read {file} in the trash ({error}). Please try again.').format(file=getattr(file, 'name', file), error=exc)) from exc


def same_row(one: Any, other: Any) -> bool:
    """Whether two rows of one list are the same row: both carry the same id."""
    return bool(_id(one)) and _id(one) == _id(other)


def rows_held(config: Any, references: Any) -> list[Any]:
    """The rows of the menus that are entries of ``references`` already:
    each the row with the id of the entry, in the menu of the entry. Such
    a row came back before what it led to did (_rows_returning)."""
    return [row for reference in (references if isinstance(references, list) else []) if isinstance(reference, dict) for row in (config.get(str(reference.get('menu_key') or '')) or [] if isinstance(config, dict) else []) if same_row(row, reference.get('item'))]


def note_rows(project: Any, output: dict[str, Any], clean: dict[str, Any], document: Any, old_rows: dict[str, Any]) -> None:
    """Put into the document about to be saved what site.json remembers of
    its rows: their ids beside them (taken_row_ids) and, for the rows
    that left a list and may come back, the order they stood in
    (rows_order), with their ids under 'left'. A row that leaves with
    this save is remembered; one that left before stays remembered while it
    lies in the trash (trashed_row_ids). Kept by number - the last hundred
    that left - the rows deleted for good crowded out those still in the
    trash, and a page with a hundred links knew the place of a hundred rows
    only (AP-33, AP-34)."""
    output['row_ids'] = {key: taken_row_ids(clean[key]) for key in ROW_LISTS}
    before = saved_row_order(document)
    order: dict[str, dict[str, list[str]]] = {}
    in_trash: dict[str, set[str]] | None = None
    for key in ROW_LISTS:
        ids = [pair[0] for pair in output['row_ids'][key]]
        was = [_id(row) for row in (old_rows.get(key) if isinstance(old_rows.get(key), list) else []) if _id(row)]
        now = rows_order(ids, rows_order(was, before.get(key, {}).get('order')))
        gone = [row_id for row_id in now if row_id not in ids]
        if in_trash is None and any(row_id not in was for row_id in gone):
            in_trash = trashed_row_ids(project)
        left = [row_id for row_id in gone if row_id in was or row_id in (in_trash or {}).get(key, ())]
        if left:
            order[key] = {'order': [row_id for row_id in now if row_id in ids or row_id in left], 'left': left}
    output.pop('row_order', None)
    if order:
        output['row_order'] = order


@_synchronized
def forget_rows(project: Any) -> None:
    """After entries left the trash for good: site.json no longer remembers the place of rows that cannot come back."""
    from .archive_io import atomic_write_text
    from .config import project_path, strict_json_loads
    from .locking import _build_process_lock
    path = project_path(project) / 'site.json'
    with _build_process_lock(project_path(project)):
        try:
            document = strict_json_loads(path.read_text(encoding='utf-8'))
        except (OSError, ValueError, RecursionError):
            return
        before = saved_row_order(document)
        if not before:
            return
        in_trash = trashed_row_ids(project)
        order = {key: {'order': [row_id for row_id in memory['order'] if row_id not in memory['left'] or row_id in in_trash.get(key, ())], 'left': [row_id for row_id in memory['left'] if row_id in in_trash.get(key, ())]} for key, memory in before.items()}
        order = {key: memory for key, memory in order.items() if memory['left']}
        if order == before:
            return
        document.pop('row_order', None)
        if order:
            document['row_order'] = order
        atomic_write_text(path, json.dumps(document, ensure_ascii=False, indent=2) + '\n')


def forgetting_rows(function: Any) -> Any:
    """A function that takes entries out of the trash for good, followed by forget_rows."""
    import functools

    @functools.wraps(function)
    def wrapped(project: Any, *args: Any, **kwargs: Any) -> Any:
        result = function(project, *args, **kwargs)
        forget_rows(project)
        return result
    return wrapped


def rows_replacing(rows: Any, old_rows: Any) -> Any:
    """The rows of a list that takes the place of the saved one (a reset to the defaults): each a new
    row, but for one that says exactly what a saved row says - that one it is."""
    free: dict[str, list[str]] = {}
    for row in old_rows if isinstance(old_rows, list) else []:
        free.setdefault(_text(row), []).append(_id(row))
    return [{**row, ROW_ID: (free.get(_text(row)) or ['']).pop(0)} if isinstance(row, dict) else row for row in rows] if isinstance(rows, list) else rows


def site_rows_replaced(project: Any, config: Any) -> Any:
    """Settings whose menus and widgets take the place of the saved ones (rows_replacing)."""
    from .config import read_site_config
    shown = site_rows_shown(project, read_site_config(project))
    return {key: rows_replacing(value, shown.get(key)) if key in ROW_LISTS else value for key, value in config.items()}


def site_rows_in_place(project: Any, config: Any) -> Any:
    """Settings whose menus and widgets Werkstatt changed row by row where each stood (the sample rows in
    another language): each row with the id of the saved row at its place."""
    from .config import read_site_config
    shown = site_rows_shown(project, read_site_config(project))

    def same(rows: Any, old_rows: Any) -> Any:
        if not (isinstance(rows, list) and isinstance(old_rows, list) and len(rows) == len(old_rows)):
            return rows
        return [{**row, ROW_ID: _id(old)} if isinstance(row, dict) and _id(old) else row for row, old in zip(rows, old_rows)]
    return {key: same(value, shown.get(key)) if key in ROW_LISTS else value for key, value in config.items()}


def row_back(rows: Any, item: Any) -> Any:
    """A row on its way back into a list (from the trash): with the id it
    left with, unless a row of the list has that id by now - or the list was
    read without the ids of its rows: among rows without ids the one row
    with an id would make all the others new rows (rows_known)."""
    rows = rows if isinstance(rows, list) else []
    if isinstance(item, dict) and ROW_ID in item and (not _id(item) or any(_id(row) == _id(item) for row in rows) or (rows and not any(_id(row) for row in rows))):
        return {key: value for key, value in item.items() if key != ROW_ID}
    return item


def saved_row_ids(document: Any) -> dict[str, Any]:
    """The ids site.json remembers, by list."""
    value = document.get('row_ids') if isinstance(document, dict) else None
    return value if isinstance(value, dict) else {}


def saved_row_order(document: Any) -> dict[str, dict[str, list[str]]]:
    """What site.json remembers of the rows that left a list (note_rows), by list: 'order', the ids of
    its rows with theirs between them, and 'left', theirs in the order they left."""
    value = document.get('row_order') if isinstance(document, dict) else None
    ids = lambda found: [row_id for row_id in found if isinstance(row_id, str) and _ROW_ID_RE.fullmatch(row_id)] if isinstance(found, list) else []
    return {key: {'order': ids(memory.get('order')), 'left': ids(memory.get('left'))} for key, memory in value.items() if isinstance(memory, dict)} if isinstance(value, dict) else {}


def site_row_order(project: Any) -> dict[str, list[str]]:
    """The order each list of a project remembers for the rows that left it (rows_order)."""
    from .config import project_path, strict_json_loads
    try:
        return {key: memory['order'] for key, memory in saved_row_order(strict_json_loads((project_path(project) / 'site.json').read_text(encoding='utf-8'))).items()}
    except (OSError, ValueError, RecursionError):
        return {}


def site_rows_shown(project: Any, config: Any) -> Any:
    """The settings as the interface gets them: each row of a menu and of the widgets with its id."""
    from .config import project_path, strict_json_loads
    if not isinstance(config, dict):
        return config
    try:
        remembered = saved_row_ids(strict_json_loads((project_path(project) / 'site.json').read_text(encoding='utf-8')))
    except (OSError, ValueError, RecursionError):
        remembered = {}
    return {key: rows_with_ids(value, remembered.get(key)) if key in ROW_LISTS else value for key, value in config.items()}


def row_index(rows: list[Any], item: Any, index: Any, widget: bool=False) -> int:
    """Where the row a trash button names stands in its list: the row
    with the id sent, and no other one. Taken by the place sent where no
    row had that id any more, the second of two windows that each put the
    upper of two rows saying the same into the trash took the lower one
    too, and an entry made anew went with a click on the one it replaced
    (AP-17, AP-18). Only a request without an id names a place. Says so if
    there is no such row."""
    from .i18n import _
    if _id(item):
        found = next((position for position, row in enumerate(rows) if _id(row) == _id(item)), None)
        if found is None:
            raise ValueError(_('This widget is no longer there: it was removed in another window meanwhile.') if widget else _('This menu item is no longer there: it was removed in another window meanwhile.'))
        return found
    try:
        place = int(index)
    except (TypeError, ValueError):
        place = -1
    if not 0 <= place < len(rows):
        raise ValueError(_('The widget was not found. Reload the widgets and try again.') if widget else _('The menu item was not found. Reload the menus and try again.'))
    return place
