# SPDX-License-Identifier: AGPL-3.0-only
# Werkstatt – © 2026 Jools – https://kjojo.de
# GNU AGPL v3 with additional terms under section 7, see LICENSE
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
import re
from typing import Any
from urllib.parse import urljoin

from .locking import _synchronized
from .domain import url_parts


def _moved_target(config: dict[str, Any], raw: str, entry_url: str, old_path: str, new_path: str) -> str | None:
    """The link ``raw`` pointed at the new address, or None when it does not lead to the old one."""
    from .content import normalize_public_url
    from .routing import _internal_menu_url_parts, _menu_url_with_path
    if not raw or raw.startswith(('#', '?')):
        return None
    try:
        parsed = url_parts(raw)
    except ValueError:
        return None
    if parsed.scheme or parsed.netloc or raw.startswith('/'):
        parts = _internal_menu_url_parts(config, raw)
        if not parts or parts[0] != old_path:
            return None
        return _menu_url_with_path(raw, parts[1], parts[2], new_path, parts[3])
    # Without a slash in front the link is read from the page it stands on.
    if not entry_url or not parsed.path or normalize_public_url(url_parts(urljoin(entry_url, parsed.path)).path) != old_path:
        return None
    return parsed._replace(path=new_path).geturl()


def _entry_change(config: dict[str, Any], entry_url: str, old_path: str, new_path: str, pairs: dict[str, str] | None) -> Any:
    """change(address) for one entry: with ``pairs`` each address written as one of them gets the one beside it,
    all in one pass (V102-01); else a link to the old address, also one relative to the entry, gets the new one."""
    if pairs is not None:
        return pairs.get
    return lambda address: _moved_target(config, address, entry_url, old_path, new_path)


def _counted(change: Any) -> tuple[Any, list[int]]:
    """``change`` and a counter of the addresses it gave a new place."""
    seen = [0]

    def counting(address: str) -> str | None:
        new = change(address)
        if new and new != address:
            seen[0] += 1
            return new
        return None
    return counting, seen


def _moved_html(markup: str, change: Any) -> tuple[str, int]:
    """HTML with its addresses moved, read as the build reads the HTML of a widget (relativize_public_html_urls)."""
    from .routing import relativize_public_html_urls
    counting, seen = _counted(change)
    return relativize_public_html_urls(markup, '', moved=counting), seen[0]


def _moved_head(meta: dict[str, Any], change: Any) -> tuple[dict[str, Any], int]:
    """The fields above the text whose links follow (V102-01): the caption of the featured image, written in
    Markdown (WS-102-02), and the canonical address, where it names one of the website."""
    from .rendered_text import with_addresses
    fields: dict[str, Any] = {}
    count = 0
    caption = meta.get('featured_image_caption')
    if isinstance(caption, str) and caption.strip():
        moved, found = with_addresses(caption, change, images=False)
        if found:
            fields['featured_image_caption'], count = moved, count + found
    canonical = meta.get('canonical')
    new = change(canonical.strip()) if isinstance(canonical, str) and canonical.strip() else None
    if new and new != canonical.strip():
        fields['canonical'], count = new, count + 1
    return fields, count


def _site_texts(config: dict[str, Any]) -> list[tuple[str, int | None, str, bool]]:
    """The texts of the settings that the website shows with their links (V102-01, N04): the footer text and the
    about, text and HTML widgets - (field, widget index, its name, whether it is HTML)."""
    from .i18n import _
    spots: list[tuple[str, int | None, str, bool]] = []
    if isinstance(config.get('footer_text'), str) and config['footer_text'].strip():
        spots.append(('footer_text', None, _('Footer text'), False))
    for index, widget in enumerate(config.get('widgets') if isinstance(config.get('widgets'), list) else []):
        kind = str(widget.get('type') or '') if isinstance(widget, dict) else ''
        if kind in ('about', 'text', 'html') and isinstance(widget.get('text'), str) and widget['text'].strip():
            spots.append(('widgets', index, _('Widget “{title}”').format(title=widget.get('title') or kind), kind == 'html'))
    return spots


def _spot(field: str, index: int | None) -> str:
    """The name of one text of the settings: footer_text, widgets:2, custom_head_html."""
    return field if index is None else f'{field}:{index}'


def _in_scope(site: Any, spot: str) -> bool:
    """Whether the text ``spot`` of the settings takes part: all (True), none (False), or those named (a list)."""
    return site is True or (isinstance(site, (list, tuple, set)) and spot in site)


def site_spots(config: dict[str, Any]) -> dict[str, tuple[Any, ...]]:
    """Each text of the settings with links (footer, about, text and HTML widgets, own HTML) by its name, with what
    it is - to tell after an import which of them it brought (WS-104-02)."""
    found: dict[str, tuple[Any, ...]] = {}
    for field, index, _name, _is_html in _site_texts(config):
        widget = config[field][index] if index is not None else None
        found[_spot(field, index)] = (field, widget.get('type'), widget.get('title'), widget['text']) if widget else (field, config[field])
    for field in ('custom_head_html', 'custom_body_html'):
        if str(config.get(field) or '').strip():
            found[field] = (field, config[field])
    return found


def _moved_site(project: Path, config: dict[str, Any], change: Any, site: Any = True) -> dict[str, Any] | None:
    """The settings with the links of their texts moved, as one entry of the change (the file site.json), or None."""
    import copy
    from .config import _compute_site_document
    from .rendered_text import with_addresses
    updated = copy.deepcopy(config)
    count, names = 0, []
    for field, index, name, is_html in _site_texts(config):
        if not _in_scope(site, _spot(field, index)):
            continue
        text = updated[field] if index is None else updated[field][index]['text']
        moved, found = _moved_html(text, change) if is_html else with_addresses(text, change, images=False)
        if found:
            count += found
            names.append(name)
            if index is None:
                updated[field] = moved
            else:
                updated[field][index]['text'] = moved
    if not count:
        return None
    return {'kind': 'site', 'slug': '', 'title': ', '.join(names), 'links': count, 'file': project / 'site.json',
            'text': _compute_site_document(project, updated, migrate_menu_links=False)}


def own_html_links(config: dict[str, Any], change: Any, site: Any = True) -> int:
    """How many links in the own HTML of head and body (custom_head_html, custom_body_html) lead to an address that
    moved. They are named, not changed: that HTML is code of its own (V102-01, F3)."""
    return sum(_moved_html(str(config.get(field) or ''), change)[1] for field in ('custom_head_html', 'custom_body_html') if _in_scope(site, field))


def moved_draft(project: Path, draft: Any, old_path: str, new_path: str, pairs: dict[str, str] | None) -> dict[str, Any] | None:
    """The footer text and widgets of a settings form not saved yet, with the links moved just as the saved ones
    were: saved afterwards, the form would bring the old links back (U03). The person's other changes stay."""
    import copy
    from .config import read_site_config
    from .content import normalize_public_url
    from .rendered_text import with_addresses
    if not isinstance(draft, dict):
        return None
    config = read_site_config(project)
    change = _entry_change(config, '', normalize_public_url(old_path), normalize_public_url(new_path), pairs)
    moved = copy.deepcopy(draft)
    if isinstance(draft.get('footer_text'), str) and len(draft['footer_text']) <= 100000:
        moved['footer_text'] = with_addresses(draft['footer_text'], change, images=False)[0]
    widgets = draft.get('widgets') if isinstance(draft.get('widgets'), list) and len(draft['widgets']) <= 500 else []
    for index, widget in enumerate(widgets):
        kind = str(widget.get('type') or '') if isinstance(widget, dict) else ''
        if kind in ('about', 'text', 'html') and isinstance(widget.get('text'), str) and len(widget['text']) <= 100000:
            moved['widgets'][index]['text'] = _moved_html(widget['text'], change)[0] if kind == 'html' else with_addresses(widget['text'], change, images=False)[0]
    return moved


def addresses_in_texts(project: Path, skip: Any = (), site: bool = True) -> list[str]:
    """Every address the texts carry as a link: the text, featured image caption and canonical address of posts and
    pages, the footer text, the about, text and HTML widgets and the own HTML - as the website reads them. Posts and
    pages in ``skip`` (kind, slug) and, without ``site``, the settings are left out (what an import brought, T02)."""
    from .content import _page_from_file, _post_from_file
    from .config import read_site_config
    from .content import _read_content_text, pages_dir
    from .domain import parse_frontmatter
    from .media import markdown_files
    from .rendered_text import with_addresses
    found: dict[str, None] = {}

    def note(address: str) -> None:
        found.setdefault(address, None)
    known = _known_entries(project)
    for kind, folder in (('posts', project / 'content'), ('pages', pages_dir(project))):
        for file in markdown_files(folder) if folder.is_dir() else ():
            try:
                text = _read_content_text(file)
                meta, body = parse_frontmatter(text)
                if skip and (kind, _known_entry(known, kind, file, text)['slug']) in skip:
                    continue
                with_addresses(body, note, images=False)
                _moved_head(meta, note)
            except Exception:
                continue
    try:
        config = read_site_config(project)
    except Exception:
        return list(found)
    for field, index, _name, is_html in _site_texts(config):
        if not _in_scope(site, _spot(field, index)):
            continue
        text = config[field] if index is None else config[field][index]['text']
        _moved_html(text, note) if is_html else with_addresses(text, note, images=False)
    own_html_links(config, note, site)
    return list(found)


def _moved_entries(project: Path, old_path: str, new_path: str, pairs: dict[str, str] | None=None, relative: Any = None, skip: Any = (),
                   site: bool = True) -> list[dict[str, Any]]:
    """Each post and page with a link to the old address: its file, title, the number of links and its new text;
    ``kept`` for one that stays as it is, because the date it shows cannot go into its head (AP-75), or a field
    above its text cannot be written without changing more. Links are followed in the text, the caption of the
    featured image and the canonical address; the footer text and the widgets follow as one more entry, the
    settings (V102-01, WS-102-02, N04). ``relative`` holds for each entry (kind, slug) the references relative to
    it that lead elsewhere after the change, with the one that leads to the same target again (WS-103-03); entries in
    ``skip`` and, without ``site``, the settings stay as they are (an import brought them, T02)."""
    from .media import markdown_files
    from .config import read_site_config
    from .content import _page_from_file, _post_from_file, _read_content_text, normalize_public_url, pages_dir
    from .domain import parse_frontmatter
    from .head_fields import head_with_values
    from .rendered_text import with_addresses
    from .routing import post_url, system_public_urls
    config = read_site_config(project)
    old_path, new_path = normalize_public_url(old_path), normalize_public_url(new_path)
    # A link to the archive is no link to a draft named "archiv" (FT-28).
    if pairs is None and (old_path == new_path or old_path in system_public_urls(config)):
        return []
    found: list[dict[str, Any]] = []
    known = _known_entries(project)
    for kind, folder in (('posts', project / 'content'), ('pages', pages_dir(project))):
        for file in sorted(markdown_files(folder), key=lambda item: item.name.casefold()) if folder.is_dir() else ():
            try:
                text = _read_content_text(file)
                meta, body = parse_frontmatter(text)
                row = _known_entry(known, kind, file, text)
                entry_url = normalize_public_url(post_url(config, row) if kind == 'posts' else f"/{row['slug']}/")
            except Exception:
                # A file nobody can read is not changed by the way.
                continue
            if (kind, row['slug']) in skip:
                continue
            own = (relative or {}).get((kind, row['slug'])) or {}
            # Only the text is touched: the lines above it stay byte for byte, and each line keeps its end. The text is
            # read with its lines ending in LF; looked for as such, a text over several lines ending in CRLF or CR was
            # not found, and its links stayed behind without a word (WA-06).
            start, end = _original_span(text, body)
            if start < 0 and body.strip():
                continue
            if start < 0:
                # No text: a post of only a picture still has its caption and canonical address (T01).
                start = end = len(text)
            follow = _entry_change(config, entry_url, old_path, new_path, pairs)
            change = (lambda address, follow=follow, own=own: own.get(address) or follow(address)) if own else follow
            moved, count = with_addresses(body, change, images=pairs is None or bool(own))
            ends = re.findall('\r\n|\r|\n', text[start:end])
            pieces = moved.split('\n')
            moved = ''.join(piece + line_end for piece, line_end in zip(pieces, [*ends, ''])) if len(pieces) == len(ends) + 1 else moved
            fields, in_head = _moved_head(meta, change)
            if count or in_head:
                # A page or post that shows the date of its file gets that date into its head (AP-61, WA-05), as in the
                # editor: the file is new, and a backup program that goes by size and time sees the change. A head it
                # cannot go into stays as it is, and so does the entry: written anew, it showed today's date, though
                # the question promised nothing else changes. The answer names it (AP-75).
                written = text[:start] + moved + text[end:] if count else text
                new = head_with_values(written, fields) if fields else written
                if new is not None and not meta.get('date'):
                    # The head grew or shrank by the fields written above the text; the text starts that much later.
                    new = with_date_in_head(new, start + len(new) - len(written), row['date'])
                if new is None:
                    found.append({'kind': kind, 'slug': row['slug'], 'title': row['title'], 'links': count + in_head, 'kept': True})
                    continue
                found.append({'kind': kind, 'slug': row['slug'], 'title': row['title'], 'links': count + in_head, 'file': file, 'text': new})
    shared = _moved_site(project, config, _entry_change(config, '', old_path, new_path, pairs), site) if site else None
    return found + ([shared] if shared else [])

def _relative_path(page: str, target: str) -> str:
    """``target`` written relative to ``page``, the address of a page (a folder): ../artikel/ziel/ from /blog/."""
    import posixpath
    base = page if page.endswith('/') else posixpath.dirname(page) + '/'
    written = posixpath.relpath(target, base)
    if target.endswith('/') and not written.endswith('/'):
        written = './' if written == '.' else written + '/'
    return written


def _relative_follow(address: str, before: str, now: str, moved: Any, was_there: Any) -> str | None:
    """A reference relative to its page, read from where the page was (``before``) and written again from where it
    is (``now``), where it would lead elsewhere otherwise; None to leave it: it is no relative one, it led nowhere
    before, what it led to is gone, or it still leads there (WS-103-03). The website takes no ".." in an address
    (markdown.safe_url writes "#" for it): a reference with one never led anywhere, and where the target is no
    longer below the page, the new one is written from the root, as Werkstatt writes its links."""
    from .content import normalize_public_url
    if not address or address.startswith(('#', '?', '/', '\\')) or re.match('[A-Za-z][A-Za-z0-9+.-]*:', address):
        return None
    try:
        parsed = url_parts(address)
    except ValueError:
        return None
    if parsed.scheme or parsed.netloc or not parsed.path or '..' in parsed.path.replace('\\', '/').split('/'):
        return None
    old_target = normalize_public_url(url_parts(urljoin(before, parsed.path)).path)
    if not was_there(old_target):
        return None
    target = moved(old_target)
    if target is None:
        return None
    if not isinstance(target, str):
        target = old_target
    if normalize_public_url(url_parts(urljoin(now, parsed.path)).path) == target:
        return None
    written = _relative_path(now, target)
    return parsed._replace(path=target if '..' in written.split('/') else written).geturl()


def relative_moves(project: Path, moved: Any, former: Any, was_there: Any, skip: Any = (), only_moved: bool = False) -> dict[tuple[str, str], dict[str, str]]:
    """For each post and page (kind, slug): its references relative to it - links, pictures, downloads, in the text
    and the caption of its featured image - that lead elsewhere after the change, each with the reference that leads
    to the same target again (WS-103-03). ``moved(path)`` is the new address of a path (None: gone, anything not a
    string: it stays), ``former(address)`` the address a page had before (None: the same), ``was_there(path)``
    whether the path led somewhere before. With ``only_moved`` only pages that moved themselves are read."""
    from .config import read_site_config
    from .content import _page_from_file, _post_from_file, _read_content_text, normalize_public_url, pages_dir
    from .domain import parse_frontmatter
    from .media import markdown_files
    from .rendered_text import with_addresses
    from .routing import post_url
    config = read_site_config(project)
    found: dict[tuple[str, str], dict[str, str]] = {}
    known = _known_entries(project)
    for kind, folder in (('posts', project / 'content'), ('pages', pages_dir(project))):
        for file in markdown_files(folder) if folder.is_dir() else ():
            try:
                text = _read_content_text(file)
                meta, body = parse_frontmatter(text)
                row = _known_entry(known, kind, file, text)
                now = normalize_public_url(post_url(config, row) if kind == 'posts' else f"/{row['slug']}/")
            except Exception:
                continue
            before = former(now) or now
            if (kind, row['slug']) in skip or (only_moved and before == now):
                continue
            refs: dict[str, str] = {}

            def note(address: str, before: str = before, now: str = now, refs: dict[str, str] = refs) -> None:
                new = _relative_follow(address, before, now, moved, was_there)
                if new:
                    refs[address] = new
            with_addresses(body, note, images=True)
            caption = meta.get('featured_image_caption')
            if isinstance(caption, str) and caption.strip():
                with_addresses(caption, note, images=False)
            if refs:
                found[(kind, row['slug'])] = refs
    return found


def _original_span(text: str, body: str) -> tuple[int, int]:
    """Where ``body``, the text of an entry as parse_frontmatter reads it - its lines ending in LF -, stands in
    ``text`` as the file has it; (-1, -1) where it does not. A CRLF is one character of the text read."""
    from bisect import bisect_left
    at = text.replace('\r\n', '\n').replace('\r', '\n').rfind(body) if body else -1
    if at < 0:
        return (-1, -1)
    read = [found.start() - index for index, found in enumerate(re.finditer('\r\n', text))]
    return (at + bisect_left(read, at), at + len(body) + bisect_left(read, at + len(body)))

def with_date_in_head(text: str, start: int, date: str) -> str | None:
    """``text`` with ``date`` in the head that ends at ``start``, its lines ending as the file's first line does;
    None for a head it cannot go into - one that cannot be read, two date fields, a date that is a map or a table,
    a key YAML reads and Werkstatt does not (AP-75). A head damaged by a field named twice gets it too (AP-71)."""
    from .foreign_forms import head_keys
    keys = head_keys(text.lstrip('\ufeff'))
    line_end = re.search('\r\n|\r|\n', text)
    head = _head_with_date(text[:start], date, line_end.group() if line_end else '\n') if keys is not None and keys.count('date') < 2 else text[:start]
    return None if head == text[:start] else head + text[start:]

def _head_with_date(head: str, date: str, newline: str) -> str:
    """The lines above the text of a page with ``date`` in them, each line ending as in the file: an empty date
    field filled once (AP-63), else a new line. In a TOML head it reads ``date = "…"`` and stands above the first
    table, a key there ("date" in quotes too) belongs to that table (AP-67). A page without a head gets one. A head
    the date would break, or whose date stands there as a table, stays as it is (AP-72): the page shows the date
    of its file then, as a page whose head cannot be read. A YAML head gets it only where it is one more key of
    the map at the margin (AP-73)."""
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
        at, written = starts[fields[-1]], lines[fields[-1]]
        comment = re.match('[^:=]*[:=](?:[ \t]*(?:""|\'\'))?([ \t]+#.*)?$', written)  # a comment behind it stays (WA-09)
        new = inner[:at] + line + (comment.group(1) or '' if comment else '') + inner[at + len(written):]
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
    from .foreign_forms import toml_loads
    try:
        before = toml_loads(old)
    except tomllib.TOMLDecodeError:
        return True
    try:
        after = toml_loads(new)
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




def _known_entries(project: Path) -> dict[str, dict[str, dict[str, Any]]]:
    """The entries of the posts and pages as load_posts and load_pages have them, by file name: read once and kept
    while a file is unchanged (L-08). Reading every file anew rendered the Markdown of each one again."""
    from .content import load_pages, load_posts
    return {'posts': {row.get('file'): row for row in load_posts(project)}, 'pages': {row.get('file'): row for row in load_pages(project)}}


def _known_entry(known: dict[str, dict[str, dict[str, Any]]], kind: str, file: Path, text: str) -> dict[str, Any]:
    """The known entry of the file, or the file read as before - a link named x.md is known to no list."""
    from .content import _page_from_file, _post_from_file
    row = known.get(kind, {}).get(file.name)
    if row is not None and row.get('path') == str(file):
        return row
    return _post_from_file(file, raw=text) if kind == 'posts' else _page_from_file(file, raw=text)


def links_left_behind(project: Path, entry: dict[str, Any], moved: Any) -> dict[str, Any]:
    """The saved entry, with a note under ``moved_links`` when texts still link to its old address, or when its
    own references relative to it lead elsewhere from its new address (WS-103-03).

    Called at the end of a save that is written already: whatever goes wrong
    while looking must not undo it, the note is left out then."""
    try:
        if moved and moved[0] and moved[1]:
            from .config import read_site_config
            from .content import normalize_public_url
            from .structure_links import _contents, _shown, _was_there
            from .site_routes import address_table
            from .taxonomy import config_with_tag_registry
            old, new = normalize_public_url(str(moved[0])), normalize_public_url(str(moved[1]))
            if old == new:
                # Saved under its address: no link leads elsewhere now, and reading every entry for it made each save
                # of a project with thousands of posts take seconds (L-08).
                return entry
            config = read_site_config(project)
            there = set(address_table(config_with_tag_registry(config, project), *_shown(*_contents(project))).values()) - {new} | {old}
            nearby = relative_moves(project, lambda path: new if path == old else False, lambda address: old if address == new else None,
                                    _was_there(project, there), only_moved=True)
            found = _moved_entries(project, str(moved[0]), str(moved[1]), relative=nearby)
            own = own_html_links(config, _entry_change(config, '', old, new, None))
            if found or own:
                note = {**_moved_summary(found, str(moved[0]), str(moved[1])), 'own_html_links': own}
                if nearby:
                    note['relative'] = [[kind, slug, before, after] for (kind, slug), refs in nearby.items() for before, after in refs.items()]
                entry = {**entry, 'moved_links': note}
    except Exception:
        pass
    return entry


def _local_address(value: Any) -> str:
    from .i18n import _
    text = value.strip() if isinstance(value, str) else ''
    if not text.startswith('/') or text.startswith('//') or '\\' in text or len(text) > 2048:
        raise ValueError(_('The old and the new address of the links are missing.'))
    return text


def _rows(value: Any, size: int, empty: bool = False) -> list[list[str]]:
    """``value`` as the summary handed it out: a list of up to 10,000 rows of ``size`` printable texts."""
    from .i18n import _
    good = isinstance(value, list) and (empty or value) and len(value) <= 10000 and all(
        isinstance(row, list) and len(row) == size and all(isinstance(part, str) and 0 < len(part) <= 2048 and part.isprintable() for part in row)
        for row in value)
    if not good:
        raise ValueError(_('The old and the new address of the links are missing.'))
    return value


def _address_pairs(value: Any, empty: bool = False) -> dict[str, str]:
    """The pairs (old address, new address) of a structure change, as the summary handed them out (V102-01)."""
    return {old: new for old, new in _rows(value, 2, empty)}


def _relative_rows(value: Any) -> dict[tuple[str, str], dict[str, str]]:
    """The relative references of each entry, as the summary handed them out: (kind, slug, old, new) (WS-103-03)."""
    from .i18n import _
    found: dict[tuple[str, str], dict[str, str]] = {}
    for kind, slug, old, new in _rows(value, 4, empty=True):
        if kind not in ('posts', 'pages'):
            raise ValueError(_('The old and the new address of the links are missing.'))
        found.setdefault((kind, slug), {})[old] = new
    return found


@_synchronized
def move_links_to_address(project: Path | str, old_path: Any, new_path: Any, pairs: Any=None, relative: Any=None, skip: Any=None,
                          site: Any=True, draft: Any=None) -> dict[str, Any]:
    """Point the links in the texts of all posts and pages from an old address at the new one.

    Written as one crash-safe unit, like a renamed tag in its posts: all texts
    or none. Only the links change; date, status and the lines above the text
    stay as they are. A page without a date in its head shows the date of its
    file, and written anew it showed today's: that date goes into its head,
    as it does when the page is saved in the editor (AP-61) - one written
    with the text, so it also stands after a hard kill (AP-62). ``relative``,
    ``skip`` and ``site`` come back as the summary handed them out: the
    references relative to their page, and what an import brought. ``draft``
    holds the footer text and widgets of a settings form not saved yet: they
    come back with the same links moved (U03)."""
    from .config import project_path
    from .locking import _build_process_lock
    from .persistence import _commit_taxonomy_operation, _recover_project_transactions
    from .taxonomy import ensure_state_files_valid_for_mutation
    project = project_path(project)
    nearby = _relative_rows(relative) if relative is not None else {}
    moved = _address_pairs(pairs, empty=bool(nearby)) if pairs is not None else None
    left = {tuple(row) for row in _rows(skip, 2, empty=True)} if skip is not None else set()
    if isinstance(site, list):
        site = [spot for (spot,) in _rows([[spot] for spot in site], 1, empty=True)]
    elif site is not False:
        site = True
    if moved:
        old_path, new_path = next(iter(moved.items()))
    elif moved is not None:
        old_path, new_path = next(iter(next(iter(nearby.values())).items()))
    else:
        old_path, new_path = _local_address(old_path), _local_address(new_path)
    with _build_process_lock(project):
        _recover_project_transactions(project)
        ensure_state_files_valid_for_mutation(project)
        found = _moved_entries(project, old_path, new_path, moved, relative=nearby, skip=left, site=site)
        if any(not row.get('kept') for row in found):
            _commit_taxonomy_operation(project, {row['file'].relative_to(project).as_posix(): row['text'] for row in found if not row.get('kept')})
        summary = _moved_summary(found, old_path, new_path)
        if draft is not None and site is not False:
            summary['draft'] = moved_draft(project, draft, old_path, new_path, moved)
        return summary
