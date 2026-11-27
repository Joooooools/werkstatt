"""Links in the text of posts and pages to an address that moved.

A post or page that gets a new address takes its menu links along. A link in
the text of another post or page stayed on the old address, a page that is
gone after the next build, and only the check before uploading said so (TP-4).
Saving now tells how many posts and pages still link to the old address, and
Werkstatt offers to point these links at the new one. Nothing happens on its
own: the texts belong to the person who wrote them.

A link is what the page shows as one: the addresses the website carries as
href or src are asked of the renderer itself (rendered_text.shown_addresses),
so code, a link behind a backslash and a comment are no links, and a link
whose text holds brackets or a picture is one (TP-5, TP-6). It leads to the
old address when it names it from the root (/old/), with the address of the
website in front, or relative to the page it stands on.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any
from urllib.parse import urljoin, urlparse

from .locking import _synchronized


def _moved_target(config: dict[str, Any], raw: str, entry_url: str, old_path: str, new_path: str) -> str | None:
    """The link ``raw`` pointed at the new address, or None when it does not lead to the old one."""
    from .content import normalize_public_url
    from .routing import _internal_menu_url_parts, _menu_url_with_path
    if not raw or raw.startswith(('#', '?')):
        return None
    try:
        parsed = urlparse(raw)
    except ValueError:
        return None
    if parsed.scheme or parsed.netloc or raw.startswith('/'):
        parts = _internal_menu_url_parts(config, raw)
        if not parts or parts[0] != old_path:
            return None
        return _menu_url_with_path(raw, parts[1], parts[2], new_path, parts[3])
    # Without a slash in front the link is read from the page it stands on.
    if not entry_url or not parsed.path or normalize_public_url(urlparse(urljoin(entry_url, parsed.path)).path) != old_path:
        return None
    return parsed._replace(path=new_path).geturl()


def _moved_body(config: dict[str, Any], body: str, entry_url: str, old_path: str, new_path: str) -> tuple[str, int]:
    """The text with its links to the old address moved, and how many there were."""
    from .rendered_text import with_addresses
    return with_addresses(body, lambda address: _moved_target(config, address, entry_url, old_path, new_path))


def _moved_entries(project: Path, old_path: str, new_path: str) -> list[dict[str, Any]]:
    """Each post and page with a link to the old address: its file, title, the number of links and its new text;
    ``kept`` for a page that stays as it is, because the date it shows cannot go into its head (AP-75)."""
    from .config import read_site_config
    from .content import _page_from_file, _post_from_file, _read_content_text, normalize_public_url, pages_dir
    from .domain import parse_frontmatter
    from .routing import post_url, system_public_urls
    from .foreign_forms import head_keys
    config = read_site_config(project)
    old_path, new_path = normalize_public_url(old_path), normalize_public_url(new_path)
    # A link to the archive is no link to a draft named "archiv" (FT-28).
    if old_path == new_path or old_path in system_public_urls(config):
        return []
    found: list[dict[str, Any]] = []
    for kind, folder in (('posts', project / 'content'), ('pages', pages_dir(project))):
        for file in sorted(folder.glob('*.md'), key=lambda item: item.name.casefold()) if folder.is_dir() else ():
            try:
                text = _read_content_text(file)
                body = parse_frontmatter(text)[1]
                row = _post_from_file(file, raw=text) if kind == 'posts' else _page_from_file(file, raw=text)
                entry_url = normalize_public_url(post_url(config, row) if kind == 'posts' else f"/{row['slug']}/")
            except Exception:
                # A file nobody can read is not changed by the way.
                continue
            # Only the text is touched: the lines above it stay byte for byte.
            start = text.rfind(body) if body else -1
            if start < 0:
                continue
            moved, count = _moved_body(config, body, entry_url, old_path, new_path)
            if count:
                # A page that shows the date of its file gets that date into its head (AP-61), as in the editor:
                # the file is new, and a backup program that goes by size and time sees the change.
                # A head damaged by a field named twice (status, Status) gets it too (AP-71). A head it cannot go into -
                # one that cannot be read, two date fields, a date that is a map or a table, a key YAML reads and
                # Werkstatt does not - stays as it is, and so does the page: written anew, it showed today's date,
                # though the question promised nothing else changes. The answer names it (AP-75).
                head = text[:start]
                if kind == 'pages' and not parse_frontmatter(text)[0].get('date'):
                    keys = head_keys(text.lstrip('\ufeff'))
                    head = _head_with_date(head, row['date'], '\r\n' if '\r\n' in text else '\n') if keys is not None and keys.count('date') < 2 else head
                    if head == text[:start]:
                        found.append({'kind': kind, 'slug': row['slug'], 'title': row['title'], 'links': count, 'kept': True})
                        continue
                found.append({'kind': kind, 'slug': row['slug'], 'title': row['title'], 'links': count, 'file': file, 'text': head + moved + text[start + len(body):]})
    return found

def _head_with_date(head: str, date: str, newline: str) -> str:
    """The lines above the text of a page with ``date`` in them, each line ending as in the file: an empty date
    field filled once (AP-63), else a new line. In a TOML head it reads ``date = "…"`` and stands above the first
    table, a key there ("date" in quotes too) belongs to that table (AP-67). A page without a head gets one. A head
    the date would break, or whose date stands there as a table, stays as it is (AP-72): the page shows the date
    of its file then, as a page whose head cannot be read. A YAML head gets it only where it is one more key of
    the map at the margin (AP-73)."""
    import re
    from .defaults import FRONTMATTER_RE
    from .foreign_forms import TOML_HEAD_RE, TOML_KEY_RE, toml_key, toml_tables
    mark = 1 if head.startswith('\ufeff') else 0
    toml = TOML_HEAD_RE.match(head[mark:])
    match = toml or (FRONTMATTER_RE.match(head[mark:] + '\n') if head[mark:].startswith('---') else None)
    if not match:
        return head[:mark] + '---' + newline + 'date: ' + date + newline + '---' + newline + newline + head[mark:]
    line = f'date = "{date}"' if toml else 'date: ' + date
    start, end = mark + match.start(1), mark + match.end(1)
    end -= 1 if head[start:end].endswith('\r') else 0   # the CR of the line that closes the head
    parts = re.split('(\r\n|\r|\n)', head[start:end])
    starts = [sum(len(part) for part in parts[:index]) for index in range(0, len(parts), 2)]
    lines = parts[0::2]
    if toml:
        # The same tables as toml_head_fields reads (AP-69): a line in a string over several lines is no key.
        places = toml_tables(lines)
        key = lambda index: toml_key(found) if places[index] == '' and (found := TOML_KEY_RE.match(lines[index])) else ''
        top = next((index for index, place in enumerate(places) if place), len(lines))
    else:
        # "date" in quotes is the date for YAML too: an empty one is filled, as date: is (AP-73).
        key = lambda index: '' if lines[index][:1] in ' \t#' or ':' not in lines[index] else _yaml_key(lines[index])
        top = len(lines)
        if not _yaml_takes_a_line(lines):
            return head
    # The last date field is the one parse_frontmatter reads.
    fields = [index for index in range(top) if key(index) == 'date']
    inner = head[start:end]
    if fields:
        # An empty field whose value goes on below it - a map, a list, a text over several lines - is no empty
        # date: written over, its lines below were left hanging, and the head broke (AP-72).
        below = fields[-1] + 1
        if toml and below < len(lines) and places[below] is None:
            return head
        if not toml and _yaml_value_below(lines[below:]):
            return head
        at = starts[fields[-1]]
        new = inner[:at] + line + inner[at + len(lines[fields[-1]]):]
    elif top < len(lines):
        new = inner[:starts[top]] + line + newline + inner[starts[top]:]
    elif not toml and (next((part for part in reversed(lines) if part.strip()), '')[:1] in (' ', '\t') or any(part.startswith('...') for part in lines)):
        # The head ends in an indented line - a text block (| >) took a line break more if one came below it -, or
        # its document ends with "...", and a line after that is no part of it: the date goes on top (AP-73).
        new = line + newline + inner
    else:
        new = inner + newline + line
    return head[:start] + new + head[end:] if not toml or _toml_takes_date(inner, new, date) else head

def _yaml_value_below(lines: list[str]) -> bool:
    """Whether the value of a YAML field goes on in ``lines``, the lines below it: past empty lines and comments,
    an indented line or a list at the margin belongs to it - a map, a list, a value on the next line (AP-73)."""
    for line in lines:
        if line.strip() and not line.lstrip().startswith('#'):
            return line[:1] in (' ', '\t', '-')
    return False

def _yaml_key(line: str) -> str:
    """The key of a YAML line at the margin, lowercased, without the quotes around it."""
    name = line.partition(':')[0].strip()
    return (name[1:-1] if len(name) > 1 and name[0] == name[-1] and name[0] in '"\'' else name).lower()

def _yaml_takes_a_line(lines: list[str], name: str = 'date') -> bool:
    """Whether a YAML head is a map with its keys at the margin, so a line ``date: …`` there is one more key of
    it. Not so a head that is indented as a whole, a flow map or a list. Nor one with a key Werkstatt does not
    read and YAML does - a value for "date" in quotes, a key with "?" or merged in with "<<" (AP-73), a key that is
    an alias (*name), has a tag (!!str) or an escape in quotes ("da\\u0074e"): it can be the date, and a second
    one made the key appear twice (AP-76). Any letter can start a key, Ü too (AP-75). A field of Werkstatt's own
    (``name``, trash_menu_references) only needs the map."""
    import re
    content = [line for line in lines if line.strip() and not line.lstrip().startswith('#')]
    if content and content[0][:1] in (' ', '\t', '-'):
        return False
    margin = [line for line in content if line[:1] not in (' ', '\t')]
    if any(line[:1] in '{[%@`|>' or line.startswith('---') for line in margin):
        return False
    if name != 'date':
        return True
    if any(line[:1] in '*&!?' or line.startswith('<<') or re.match('"[^"]*\\\\', line) for line in margin):
        return False
    quoted = [line.partition(':')[2].strip() for line in margin if re.match('(["\'])date\\1\\s*:', line, re.I)]
    return all(value in ('', '""', "''") for value in quoted)

def _toml_takes_date(old: str, new: str, date: str) -> bool:
    """Whether a head that is TOML stays TOML with ``date`` written into it, every other value as it was. A date
    that stands there as a table (date.note, [date], date = { … }) is no missing date: a second date made the head
    break, the inline table was lost (AP-72). A head that is no TOML is read line by line, as before."""
    import tomllib
    try:
        before = tomllib.loads(old)
    except tomllib.TOMLDecodeError:
        return True
    try:
        after = tomllib.loads(new)
    except tomllib.TOMLDecodeError:
        return False
    # An empty date field ("date" or "Date") is filled (AP-63); every other key keeps its value.
    kept = {name: value for name, value in before.items() if not (name.lower() == 'date' and value == '')}
    return 'date' not in kept and after == {**kept, 'date': date}

def _moved_summary(found: list[dict[str, Any]], old_path: str, new_path: str) -> dict[str, Any]:
    from .content import normalize_public_url
    kept = [{'kind': row['kind'], 'slug': row['slug'], 'title': row['title']} for row in found if row.get('kept')]
    found = [row for row in found if not row.get('kept')]
    return {'old': normalize_public_url(old_path), 'new': normalize_public_url(new_path), 'entries': len(found), 'links': sum(row['links'] for row in found),
            'titles': [row['title'] for row in found[:5]], 'changed': [{'kind': row['kind'], 'slug': row['slug']} for row in found], 'kept': kept}


def links_left_behind(project: Path, entry: dict[str, Any], moved: Any) -> dict[str, Any]:
    """The saved entry, with a note under ``moved_links`` when texts still link to its old address.

    Called at the end of a save that is written already: whatever goes wrong
    while looking must not undo it, the note is left out then."""
    try:
        if moved and moved[0] and moved[1]:
            found = _moved_entries(project, str(moved[0]), str(moved[1]))
            if found:
                entry = {**entry, 'moved_links': _moved_summary(found, str(moved[0]), str(moved[1]))}
    except Exception:
        pass
    return entry


def _local_address(value: Any) -> str:
    from .i18n import _
    text = value.strip() if isinstance(value, str) else ''
    if not text.startswith('/') or text.startswith('//') or '\\' in text or len(text) > 2048:
        raise ValueError(_('The old and the new address of the links are missing.'))
    return text


@_synchronized
def move_links_to_address(project: Path | str, old_path: Any, new_path: Any) -> dict[str, Any]:
    """Point the links in the texts of all posts and pages from an old address at the new one.

    Written as one crash-safe unit, like a renamed tag in its posts: all texts
    or none. Only the links change; date, status and the lines above the text
    stay as they are. A page without a date in its head shows the date of its
    file, and written anew it showed today's: that date goes into its head,
    as it does when the page is saved in the editor (AP-61) - one written
    with the text, so it also stands after a hard kill (AP-62)."""
    from .config import project_path
    from .locking import _build_process_lock
    from .persistence import _commit_taxonomy_operation, _recover_project_transactions
    from .taxonomy import ensure_state_files_valid_for_mutation
    project = project_path(project)
    old_path, new_path = _local_address(old_path), _local_address(new_path)
    with _build_process_lock(project):
        _recover_project_transactions(project)
        ensure_state_files_valid_for_mutation(project)
        found = _moved_entries(project, old_path, new_path)
        if any(not row.get('kept') for row in found):
            _commit_taxonomy_operation(project, {row['file'].relative_to(project).as_posix(): row['text'] for row in found if not row.get('kept')})
        return _moved_summary(found, old_path, new_path)
