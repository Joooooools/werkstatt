# SPDX-License-Identifier: AGPL-3.0-only
# Werkstatt – © 2026 Jools – https://kjojo.de
# GNU AGPL v3 with additional terms under section 7, see LICENSE
"""Trash metadata, restore, purge, and deleted-item workflows."""

from __future__ import annotations

import datetime as _dt
import json
import re
import shutil
from pathlib import Path
from typing import Any


from .locking import _synchronized
from .settings_merge import forgetting_rows

def trash_root(project: Path | str) -> Path:
    from .config import project_path
    d = project_path(project) / 'trash'
    d.mkdir(parents=True, exist_ok=True)
    return d

def trash_kind_dir(project: Path | str, kind: str) -> Path:
    from .i18n import _
    mapping = {'post': 'posts', 'page': 'pages', 'media': 'media'}
    folder = mapping.get(kind)
    if not folder:
        raise ValueError(_('Unknown trash type.'))
    d = trash_root(project) / folder
    d.mkdir(parents=True, exist_ok=True)
    return d

def _contained_trash_metadata(project: Path, path: Path) -> Path:
    """trash.json, refused when trash/ or the file itself leads out of the project.

    Every read, write and delete of the trash metadata goes through here. The
    checks of W-03 sat in the file branches only, so through a linked trash/
    an outside trash.json was overwritten, deleted and taken in (W03-R1).
    """
    from .domain import require_contained_path
    return require_contained_path(project, project / 'trash', path)

def trash_metadata_file(project: Path | str) -> Path:
    from .config import project_path
    return _contained_trash_metadata(project_path(project), trash_root(project) / 'trash.json')

def _trash_raw_stamp_from_value(value: Any) -> str:
    raw = str(value or '').strip()
    if not raw:
        return trash_stamp()
    for fmt in ('%Y-%m-%dT%H:%M', '%Y-%m-%d %H:%M', '%d.%m.%Y, %H:%M Uhr', '%d.%m.%Y, %H:%M'):
        try:
            return _dt.datetime.strptime(raw[:16] if fmt.startswith('%Y') else raw.replace(' Uhr', ''), fmt.replace(' Uhr', '')).strftime('%Y%m%d-%H%M')
        except Exception:
            pass
    match = re.search('(\\d{8}-\\d{4})', raw)
    if match:
        return match.group(1)
    return trash_stamp()

def normalize_trash_metadata_items(items: Any) -> list[dict[str, Any]]:
    """Return metadata trash items with stable unique IDs.

    Newly trashed metadata items get unique names, but projects written by
    older versions can still contain duplicate ``trash_file`` values for widgets,
    menus, tags or categories deleted in the same minute. The UI uses ``trash_file`` as
    the restore/delete handle, so duplicates are dangerous after an upgrade.
    Normalize in memory on every read; subsequent restore/purge writes persist
    the cleaned IDs without changing the actual trashed payload.
    """
    from .domain import slugify
    if not isinstance(items, list):
        return []
    clean: list[dict[str, Any]] = []
    used: set[str] = set()
    for raw_item in items:
        if not isinstance(raw_item, dict):
            continue
        item = dict(raw_item)
        candidate = str(item.get('trash_file') or '').strip()
        if not candidate:
            stamp = _trash_raw_stamp_from_value(item.get('deleted_at') or item.get('display_deleted_at'))
            kind = str(item.get('kind') or 'item').strip() or 'item'
            slug = str(item.get('slug') or item.get('title') or kind)
            candidate = f"{stamp}__{slugify(kind)}__{slugify(slug) or 'eintrag'}"
        unique = candidate
        counter = 2
        while unique in used:
            unique = f'{candidate}-{counter}'
            counter += 1
        item['trash_file'] = unique
        used.add(unique)
        data = item.get('data')
        if item.get('kind') in ('tag', 'category') and isinstance(data, dict):
            # The posts of a tag or category are named by text only; anything
            # else from a damaged backup names no post (UFG2-02).
            data = item['data'] = dict(data)
            for key in ('post_slugs', 'unclear_posts'):
                if key in data:
                    values = data[key] if isinstance(data[key], list) else []
                    data[key] = [value for value in values if isinstance(value, str) and value]
            # Only true marks the new form; "false", 1 or {} from a backup do not.
            if 'typed_post_refs' in data and data['typed_post_refs'] is not True:
                del data['typed_post_refs']
        clean.append(item)
    return clean

def _trash_metadata_read_path(project: Path | str) -> Path:
    """Path of trash.json without creating anything.

    trash_metadata_file() goes through trash_root(), which mkdirs. Readers must
    not do that: a directory that appears during restore_backup's swap can make
    the rename of the incoming trash/ fail.
    """
    from .config import project_path
    project = project_path(project)
    return _contained_trash_metadata(project, project / 'trash' / 'trash.json')

def read_trash_metadata(project: Path | str) -> list[dict[str, Any]]:
    from .config import strict_json_loads
    path = _trash_metadata_read_path(project)
    if not path.exists():
        return []
    try:
        data = strict_json_loads(path.read_text(encoding='utf-8'))
    except Exception:
        return []
    return normalize_trash_metadata_items(data)

def _trash_metadata_parse_error(project: Path | str) -> str:
    from .config import strict_json_loads
    from .i18n import _
    try:
        path = _trash_metadata_read_path(project)
    except ValueError as exc:
        # The list must still load; it names the link instead of its entries.
        return str(exc)
    if not path.exists():
        return ''
    try:
        data = strict_json_loads(path.read_text(encoding='utf-8'))
    except Exception as exc:
        return str(exc) or _('The trash metadata is damaged.')
    if not isinstance(data, list):
        return _('The trash metadata is damaged.')
    return ''

def _metadata_trash_item_is_restorable(item: dict[str, Any]) -> bool:
    kind = str(item.get('kind') or '')
    data = item.get('data')
    if not isinstance(data, dict):
        return False
    if kind == 'tag':
        return isinstance(data.get('tag'), dict)
    if kind == 'category':
        return bool(str(data.get('name') or item.get('title') or '').strip())
    if kind == 'menu':
        return isinstance(data.get('item'), dict) and str(data.get('menu_key') or 'header') in {'header', 'footer', 'widget'}
    if kind == 'widget':
        return isinstance(data.get('item'), dict)
    return False

def _trash_metadata_text(items: list[dict[str, Any]]) -> str:
    """The exact trash.json text a metadata write would produce (for journal commits)."""
    return json.dumps(normalize_trash_metadata_items(items), ensure_ascii=False, indent=2) + '\n'

def write_trash_metadata(project: Path | str, items: list[dict[str, Any]]) -> None:
    write_trash_metadata_text(project, _trash_metadata_text(items))

def write_trash_metadata_text(project: Path | str, text: str) -> None:
    from .archive_io import atomic_write_text
    atomic_write_text(trash_metadata_file(project), text)

def _post_taxonomy_paths(project: Path | str, *, include_trashed: bool=False) -> list[Path]:
    from .media import markdown_files
    from .config import project_path
    project = project_path(project)
    paths = sorted(markdown_files(project / 'content'))
    if include_trashed:
        paths.extend(sorted(markdown_files(trash_kind_dir(project, 'post'))))
    return [path for path in paths if not path.is_symlink() and path.is_file()]

def trash_stamp() -> str:
    return _dt.datetime.now().strftime('%Y%m%d-%H%M')

def trash_now() -> tuple[str, str, str]:
    dt = _dt.datetime.now().replace(second=0, microsecond=0)
    raw = dt.strftime('%Y%m%d-%H%M')
    return (raw, dt.isoformat(timespec='minutes'), dt.strftime('%d.%m.%Y, %H:%M Uhr'))

def trash_deleted_display(file_name: str) -> tuple[str, str]:
    from .content import TRASH_NAME_RE
    match = TRASH_NAME_RE.match(file_name)
    if not match:
        return ('', '')
    parts = match.group(1).split('-')
    raw = '-'.join(parts[:2])
    try:
        dt = _dt.datetime.strptime(raw, '%Y%m%d-%H%M')
        return (dt.isoformat(timespec='minutes'), dt.strftime('%d.%m.%Y, %H:%M Uhr'))
    except Exception:
        return ('', '')

def original_trash_name(file_name: str) -> str:
    from .content import TRASH_NAME_RE
    match = TRASH_NAME_RE.match(file_name)
    return match.group(2) if match else file_name

def unique_trash_target(folder: Path, file_name: str) -> Path:
    """A trash name never given before: tags and categories in the trash name
    a post by it. Built from the minute alone, a post deleted for good gave
    its name to the next one deleted in the same minute (UFG01)."""
    import secrets
    from .config import _portable_target_exists
    stamp = trash_stamp()
    target = folder / f'{stamp}-{secrets.token_hex(4)}__{file_name}'
    while _portable_target_exists(target):
        target = folder / f'{stamp}-{secrets.token_hex(4)}__{file_name}'
    return target

def media_folder_from_url(url: str) -> str:
    from .i18n import _
    if url.startswith('/images/'):
        return 'images'
    if url.startswith('/downloads/'):
        return 'downloads'
    raise ValueError(_('Invalid media path.'))

def move_to_trash(project: Path | str, file: Path, kind: str, *, media_folder: str='', media_subfolders: tuple[str, ...]=()) -> Path:
    """Move a post, page or media file into the trash.

    A media file keeps the folder it came from below images/ or downloads/
    (W-06); only its name used to be kept, so /downloads/manuals/guide.pdf came
    back as /downloads/guide.pdf. The trash is checked like every other write:
    a linked trash folder would carry the file out of the project (W-03).
    """
    from .config import _portable_note_created, project_path
    from .domain import require_contained_path, sanitize_filename
    project = project_path(project)
    folder = root = trash_kind_dir(project, kind)
    if kind == 'media':
        root = folder / sanitize_filename(media_folder or 'files')
        folder = root.joinpath(*media_subfolders)
    require_contained_path(project, root, folder)
    folder.mkdir(parents=True, exist_ok=True)
    require_contained_path(project, root, folder)
    target = unique_trash_target(folder, file.name)
    shutil.move(str(file), str(target))
    _portable_note_created(target)
    return target

def _plain_file_name(name: str) -> bool:
    """Whether a name can stay as it is: no path, no control character, nothing
    Windows reserves. A file put into the media folder by hand keeps such a name,
    and the text that shows it names it that way too."""
    from .archive_io import _is_windows_reserved_component
    return bool(name) and name not in {'.', '..'} and not any(char in '/\\' or ord(char) < 32 for char in name) and not _is_windows_reserved_component(name)

def media_restore_name(original: str) -> str:
    """The name a media file comes back from the trash under: its own, or for a
    name no file may have the cleaned one. Listing and restoring both ask here,
    so "restorable" says what restoring does (WS-13)."""
    from .domain import sanitize_filename
    return original if _plain_file_name(original) else sanitize_filename(original)

def _trash_entry_name(trash_file: Any) -> str:
    """The name of a trash file as the list gave it. Shortened to a portable
    name, an entry with a long address (allowed up to 150 characters) could
    neither be restored nor removed alone (N2-1); only a name that is no plain
    file name is refused."""
    from .i18n import _
    name = str(trash_file or '').strip()
    if not _plain_file_name(name) or name.startswith('.'):
        raise ValueError(_('The entry is no longer in the trash.'))
    return name

def _media_trash_parts(trash_file: str) -> tuple[str, list[str], str]:
    """Split a media trash entry into media folder, subfolders and file (W-06).

    ``downloads/<stamp>__guide.pdf`` is an entry from before subfolders were
    kept, ``downloads/manuals/<stamp>__guide.pdf`` keeps its folder. The name
    arrives from the browser, so each part has to be one plain name that
    cannot climb out of the trash or the media folder.
    """
    from .i18n import _
    parts = str(trash_file or '').split('/')
    if len(parts) < 2 or any((part in ('', '.', '..') or '\\' in part for part in parts)):
        raise ValueError(_('Invalid media path.'))
    return (parts[0], parts[1:-1], parts[-1])

def _media_trash_files(folder: Path) -> list[Path]:
    """Every file of one media trash folder, subfolders included, without following links."""
    found: list[Path] = []
    for entry in sorted(folder.iterdir(), key=lambda path: path.name):
        if entry.is_dir() and (not entry.is_symlink()):
            found.extend(_media_trash_files(entry))
        elif entry.is_file() or entry.is_symlink():
            found.append(entry)
    return found

def _remove_empty_trash_folders(folder: Path, stop: Path) -> None:
    """Remove subfolders a media entry leaves empty, up to its media folder."""
    while folder != stop and stop in folder.parents:
        try:
            folder.rmdir()
        except OSError:
            return
        folder = folder.parent

@_synchronized
def unique_metadata_trash_id(items: list[dict[str, Any]], raw: str, kind: str, slug: str) -> str:
    """A name no entry of the trash ever had, like unique_trash_target: made of minute, kind and slug alone, an
    entry brought back gave its name to the next one of that slug - in an older view of the trash its buttons
    deleted or restored that other entry, and a window took a tag another one removed for its own (AP-39, AP-40)."""
    import secrets
    from .domain import slugify
    existing = {str(item.get('trash_file') or '') for item in items}
    while (made := f"{raw}-{secrets.token_hex(4)}__{kind}__{slugify(slug) or 'eintrag'}") in existing:
        pass
    return made

def plan_metadata_trash_item(project: Path | str, kind: str, title: str, slug: str, data: dict[str, Any], *, items: list[dict[str, Any]] | None=None) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """Build the new trash item and the full item list without writing anything.

    ``items`` continues a list planned before, for several items in one commit."""
    raw, deleted_at, display_deleted_at = trash_now()
    items = read_trash_metadata(project) if items is None else list(items)
    item = {'kind': kind, 'kind_label': {'tag': 'Tag', 'category': 'Category', 'menu': 'Menu item', 'widget': 'Widget'}.get(kind, kind), 'title': title, 'slug': slug, 'trash_file': unique_metadata_trash_id(items, raw, kind, slug or title), 'deleted_at': deleted_at, 'display_deleted_at': display_deleted_at, 'status': '', 'data': data}
    items.append(item)
    return (item, items)

def add_metadata_trash_item(project: Path | str, kind: str, title: str, slug: str, data: dict[str, Any]) -> dict[str, Any]:
    item, items = plan_metadata_trash_item(project, kind, title, slug, data)
    write_trash_metadata(project, items)
    return item

def _media_trash_id(project: Path | str, file: Path) -> str:
    """The trash entry of a media file: its path below trash/media."""
    from .config import project_path
    return file.relative_to(project_path(project) / 'trash' / 'media').as_posix()

def trash_item_from_file(project: Path | str, kind: str, file: Path) -> dict[str, Any] | None:
    from .archives import _safe_static_media_member
    from .content import _page_from_file, _post_from_file, _read_content_text
    from .domain import sanitize_filename
    from .i18n import _
    if file.is_symlink() or not file.is_file():
        deleted_at, display_deleted_at = trash_deleted_display(file.name)
        original = original_trash_name(file.name)
        trash_file = _media_trash_id(project, file) if kind == 'media' else file.name
        return {'kind': kind, 'kind_label': {'post': 'Post', 'page': 'Page', 'media': 'Media file'}.get(kind, kind), 'title': original, 'slug': '', 'trash_file': trash_file, 'deleted_at': deleted_at, 'display_deleted_at': display_deleted_at or _('unknown'), 'status': 'Damaged', 'restorable': False, 'damaged': True}
    try:
        if kind in ('post', 'page'):
            read, kind_label = (_post_from_file, 'Post') if kind == 'post' else (_page_from_file, 'Page')
            raw, original = _read_content_text(file), original_trash_name(file.name)
            item = read(file, raw=raw)
            # Without title or slug in its head: named after the file it comes back as, not the trash file (AP-65).
            named = read(file.with_name(original if _plain_file_name(original) else sanitize_filename(original)), raw=raw)
            item.update({key: named[key] for key in ('title', 'slug', 'menu_label') if key in named})
        else:
            original = original_trash_name(file.name)
            trash_file = _media_trash_id(project, file)
            folder, subfolders, _stored = _media_trash_parts(trash_file)
            url = '/' + '/'.join([folder, *subfolders, original])
            deleted_at, display_deleted_at = trash_deleted_display(file.name)
            restorable = folder in {'images', 'downloads'} and _safe_static_media_member(Path('static', folder, *subfolders, media_restore_name(original)))
            result = {'kind': 'media', 'kind_label': 'Media file', 'title': original, 'slug': url, 'url': url, 'media_folder': folder, 'media_kind': 'image' if folder == 'images' else 'download', 'trash_file': trash_file, 'deleted_at': deleted_at, 'display_deleted_at': display_deleted_at or _('unknown'), 'status': '' if restorable else _('File type not allowed'), 'restorable': restorable}
            if not restorable:
                result['damaged'] = True
            return result
    except Exception:
        return None
    deleted_at, display_deleted_at = trash_deleted_display(file.name)
    item.update({'kind': kind, 'kind_label': kind_label, 'trash_file': file.name, 'deleted_at': deleted_at, 'display_deleted_at': display_deleted_at or _('unknown'), 'original_file': original_trash_name(file.name), 'restorable': True})
    item.pop('body', None)
    item.pop('path', None)
    item.pop('sort_date', None)
    return item

@_synchronized
def list_trash(project: Path | str) -> list[dict[str, Any]]:
    """List the trash. Strictly read-only.

    This must never create trash/ or its subfolders. Doing so made the active
    trash/ non-empty, which broke the rename in restore_backup's swap: a plain
    /api/trash request could abort a perfectly valid restore. A missing folder
    simply means an empty trash.
    """
    from .config import project_path
    from .locking import _build_process_lock
    from .persistence import _recover_project_transactions
    project = project_path(project)
    with _build_process_lock(project):
        _recover_project_transactions(project, for_change=False)
        return _list_trash_unlocked(project)

def _list_trash_unlocked(project: Path) -> list[dict[str, Any]]:
    from .media import is_apple_double, markdown_files
    from .i18n import _
    items: list[dict[str, Any]] = []
    trash_dir = project / 'trash'
    for kind, folder_name in (('post', 'posts'), ('page', 'pages')):
        folder = trash_dir / folder_name
        if not folder.is_dir():
            continue
        for file in sorted(markdown_files(folder)):
            item = trash_item_from_file(project, kind, file)
            if item:
                items.append(item)
    media_root = trash_dir / 'media'
    for folder in ('images', 'downloads'):
        root = media_root / folder
        if not root.exists():
            continue
        if root.is_symlink() or not root.is_dir():
            continue
        for file in _media_trash_files(root):
            # Werkstatt names what it puts here by date (TRASH_NAME_RE): a name starting with "." is a file of the
            # system, ._ of macOS or the .DS_Store of the Finder, which showed as a damaged media file (W112-05).
            if file.name.startswith('.') or is_apple_double(file):
                continue
            item = trash_item_from_file(project, 'media', file)
            if item:
                items.append(item)
    metadata_error = _trash_metadata_parse_error(project)
    if metadata_error:
        items.append({'kind': 'metadata', 'kind_label': 'Trash data', 'title': _('Damaged trash metadata'), 'slug': 'trash/trash.json', 'trash_file': '__corrupt_trash_metadata__', 'deleted_at': '', 'display_deleted_at': 'unbekannt', 'status': 'Damaged', 'restorable': False, 'damaged': True, 'error': metadata_error})
    for item in [] if metadata_error else read_trash_metadata(project):
        if isinstance(item, dict):
            clean = dict(item)
            restorable = _metadata_trash_item_is_restorable(item)
            if not restorable:
                clean['original_kind'] = clean.get('kind')
                clean['kind'] = 'metadata'
                clean['kind_label'] = _('Trash data')
                clean['status'] = 'Damaged'
                clean['damaged'] = True
            clean['restorable'] = restorable and clean.get('kind') not in ('tag', 'category')  # an entry of an earlier version: delete it for good (24.11.2026)
            clean.pop('data', None)
            items.append(clean)
    items.sort(key=lambda item: item.get('deleted_at') or '', reverse=True)
    return items

def _metadata_by_id(project: Path | str, trash_id: str) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    from .i18n import _
    items = read_trash_metadata(project)
    for item in items:
        if item.get('trash_file') == trash_id:
            return (items, item)
    raise ValueError(_('The entry is no longer in the trash.'))

def _remove_metadata_by_id(project: Path | str, trash_id: str) -> dict[str, Any]:
    items, item = _metadata_by_id(project, trash_id)
    write_trash_metadata(project, [x for x in items if x.get('trash_file') != trash_id])
    return item

@_synchronized
def restore_metadata_trash_item(project: Path | str, trash_id: str, *, expected_kind: str='') -> dict[str, Any]:
    """Restore a metadata trash entry through one crash-safe commit.

    Every branch first plans all file contents without writing, then commits
    them as a single journaled unit through the site+trash journal. The previous
    separate writes with an in-memory snapshot rollback left the entry active
    and in the trash at once after a hard kill between two writes.
    """
    from .config import _clean_widgets, _compute_site_document, project_path, read_site_config
    from .domain import _restore_index
    from .i18n import _
    from .locking import _build_process_lock
    from .persistence import _commit_trash_operation, _recover_project_transactions
    from .routing import _menu_insert_index
    from .settings_merge import row_back, row_place, shows_same, site_row_order, site_rows_shown
    project = project_path(project)
    with _build_process_lock(project):
        _recover_project_transactions(project)
        items, item = _metadata_by_id(project, trash_id)
        kind = str(item.get('kind') or '')
        if expected_kind and kind != expected_kind:
            raise ValueError(_('The trash entry belongs to another type.'))
        data = item.get('data') or {}
        remaining = [x for x in items if x.get('trash_file') != trash_id]
        if kind in ('tag', 'category'):
            # Tags and categories no longer go into the trash; an entry an earlier version put there can only be
            # deleted for good: putting a tag back in place was more than it was worth (24.11.2026).
            raise ValueError(_('Tags and categories can no longer be restored from the trash. You can delete this entry for good and create the tag or category again.'))
        if kind == 'menu':
            menu_key = data.get('menu_key') or 'header'
            cfg_key = {'header': 'menu', 'footer': 'footer_menu', 'widget': 'widget_menu'}.get(menu_key, 'menu')
            config = site_rows_shown(project, read_site_config(project))
            menu = list(config.get(cfg_key) or [])
            item_data = row_back(menu, data.get('item') or {})
            # The same item is one that shows the same: by text and link alone, one with other options could not come back (AP-25).
            if any((shows_same(m, item_data) for m in menu)):
                raise ValueError(_('This menu item already exists.'))
            place = row_place(menu, item_data, site_row_order(project).get(cfg_key))
            menu.insert(_menu_insert_index(menu, data, []) if place is None else place, item_data)
            config[cfg_key] = menu
            _commit_trash_operation(project, _compute_site_document(project, config), remaining)
        elif kind == 'widget':
            item_data = data.get('item') or {}
            cleaned = _clean_widgets([item_data])
            if not cleaned:
                raise ValueError(_('The widget in the trash is invalid.'))
            # The rows with their ids, and the widget with the one it left with (AP-19).
            config = site_rows_shown(project, read_site_config(project))
            widgets = list(config.get('widgets') or [])
            back = row_back(widgets, cleaned[0])
            place = row_place(widgets, back, site_row_order(project).get('widgets'))
            widgets.insert(_restore_index(data.get('index'), len(widgets)) if place is None else place, back)
            config['widgets'] = widgets
            _commit_trash_operation(project, _compute_site_document(project, config), remaining)
        else:
            raise ValueError(_('This trash type cannot be restored.'))
        result = {'kind': kind, 'title': item.get('title', ''), 'slug': item.get('slug', '')}
        if kind in ('tag', 'category') and unclear:
            result['not_assigned'] = unclear
        return result

@_synchronized
def delete_page(project: Path | str, slug: str) -> bool:
    """Move a page into the trash as one crash-safe unit, like a post (UFG01).

    The journal writes the trash file and site.json without the page's menu
    links and, was it the home page, without that choice (N2-5), then removes
    the page. Done one after the other, a kill between the steps left a menu
    link to a page in the trash (N2-12)."""
    from .config import _compute_site_document, _portable_note_created, project_path
    from .content import _content_file_for_slug, _read_content_text, _remove_page_menu_references
    from .domain import require_contained_path, slugify
    from .head_fields import head_with_fields
    from .locking import _build_process_lock
    from .persistence import _commit_taxonomy_operation, _recover_project_transactions
    project = project_path(project)
    clean_slug = slugify(slug) if str(slug or '').strip() else ''
    with _build_process_lock(project):
        _recover_project_transactions(project)
        file = _content_file_for_slug(project, 'pages', clean_slug)
        if file is None:
            return False
        original_raw, stamp = _read_content_text(file), file.stat().st_mtime
        config_without_links, references = _remove_page_menu_references(project, clean_slug)
        from .site_build import refuse_home_page_removal_conflicts
        refuse_home_page_removal_conflicts(project, config_without_links, clean_slug)
        was_home = str(config_without_links.get('home_page') or '').strip() == clean_slug
        folder = trash_kind_dir(project, 'page')
        require_contained_path(project, folder, folder)
        folder.mkdir(parents=True, exist_ok=True)
        require_contained_path(project, folder, folder)
        target = unique_trash_target(folder, file.name)
        trash_raw = original_raw
        files: dict[str, str] = {}
        if references or was_home:
            fields = {'trash_menu_references': json.dumps(references, ensure_ascii=False, separators=(',', ':'))} if references else {}
            if was_home:
                fields['trash_home_page'] = 'yes'
                config_without_links['home_page'] = ''
            trash_raw = head_with_fields(original_raw, fields, file.name)  # line by line: the rest of the head as it was (AP-74)
            files['site.json'] = _compute_site_document(project, config_without_links)
        files[target.relative_to(project).as_posix()] = trash_raw
        # In the trash the page keeps the date of its file, the one it shows without a date in its head (AP-61),
        # also when the journal is replayed after a hard kill (AP-62).
        _commit_taxonomy_operation(project, files, [file.relative_to(project).as_posix()], op='delete', dates={target.relative_to(project).as_posix(): stamp})
        _portable_note_created(target)
    return True

def restore_trash_item_naming_media(project: Path | str, kind: str, trash_file: str) -> dict[str, Any]:
    """Restore an entry from the trash; a post or page also names the files it shows that are not there.

    A post deleted, then its picture as unused, then the post taken back: the
    picture stayed in the trash and nothing said so (W109-05). The files of the
    entry itself are read, by the rules the media library uses, and held
    against static/ and the trash: compared across the whole project, a file a
    second post shows was not named once the first one was back. Reading them
    is an addition: when it fails, the entry is back all the same, without the note."""
    from .config import project_path
    from .media import _collect_used_media, list_media
    project = project_path(project)
    item = restore_trash_item(project, kind, trash_file)
    if kind not in ('post', 'page'):
        return item
    try:
        own = set(_collect_used_media(project, only=(kind, str(item.get('slug') or ''))))
        present = {str(media.get('url') or '') for media in list_media(project)}
        trashed = {str(entry.get('url') or '') for entry in list_trash(project) if entry.get('kind') == 'media'}
    except (OSError, ValueError):
        return item
    gone = sorted(own - present)
    item['media_in_trash'] = [url for url in gone if url in trashed]
    item['media_missing'] = [url for url in gone if url not in trashed]
    return item

@_synchronized
def restore_trash_item(project: Path | str, kind: str, trash_file: str) -> dict[str, Any]:
    from .archive_io import keeps_file_date
    from .archives import _safe_static_media_member
    from .config import _compute_site_document, _portable_note_created, _portable_target_exists, project_path, read_site_config, strict_json_loads
    from .content import _page_from_file, _post_from_file, _read_content_text, _insert_menu_references, _retarget_trash_menu_references, ensure_content_slug_available, pages_dir, validate_page_save, validate_post_save
    from .domain import parse_frontmatter, require_contained_path, sanitize_filename, slugify
    from .head_fields import head_without_fields
    from .i18n import _
    from .locking import _build_process_lock
    from .persistence import _commit_taxonomy_operation, _recover_project_transactions
    from .routing import post_url
    project = project_path(project)
    if not isinstance(kind, str):
        raise ValueError(_('Unknown trash type.'))
    if kind == 'metadata':
        raise ValueError(_('Damaged trash data cannot be restored.'))
    if kind in {'tag', 'category', 'menu', 'widget'}:
        return restore_metadata_trash_item(project, trash_file, expected_kind=kind)
    if kind == 'media':
        folder, subfolders, file_name = _media_trash_parts(trash_file)
        trash_folder = trash_kind_dir(project, 'media') / folder
        source = trash_folder.joinpath(*subfolders, file_name)
        with _build_process_lock(project):
            _recover_project_transactions(project)
            # The source checks belong under the lock: checked before it, a
            # concurrent process could swap the file between check and move.
            if source.is_symlink() or not source.exists() or (not source.is_file()):
                if source.is_symlink():
                    raise ValueError(_('Unsafe or damaged trash files cannot be restored.'))
                raise ValueError(_('The file is no longer in the trash.'))
            require_contained_path(project, trash_folder, source)
            original = original_trash_name(source.name)
            safe_original = media_restore_name(original)
            if folder not in {'images', 'downloads'} or not _safe_static_media_member(Path('static', folder, *subfolders, safe_original)):
                raise ValueError(_('This media file type may not be restored from the trash.'))
            # Back into the folder it came from, under the same rule as an
            # upload: a link on the way would carry it out of the project (W-03).
            media_root = project / 'static' / folder
            target = media_root.joinpath(*subfolders, safe_original)
            require_contained_path(project, media_root, target)
            if _portable_target_exists(target):
                raise ValueError(_('A file with this name already exists.'))
            target.parent.mkdir(parents=True, exist_ok=True)
            require_contained_path(project, media_root, target)
            shutil.move(str(source), str(target))
            _portable_note_created(target)
            _remove_empty_trash_folders(source.parent, trash_folder)
        # Back under another name, it says so: the old name was reported as restored (WS-13).
        restored = {'kind': 'media', 'title': safe_original, 'slug': '/' + '/'.join([folder, *subfolders, safe_original])}
        if safe_original != original:
            restored['renamed_from'] = '/' + '/'.join([folder, *subfolders, original])
        return restored
    source = trash_kind_dir(project, kind) / _trash_entry_name(trash_file)
    with _build_process_lock(project):
        _recover_project_transactions(project)
        if source.is_symlink() or not source.exists() or (not source.is_file()):
            if source.is_symlink():
                raise ValueError(_('Unsafe or damaged trash files cannot be restored.'))
            raise ValueError(_('The entry is no longer in the trash.'))
        original_name = original_trash_name(source.name)
        target_folder = project / 'content' if kind == 'post' else pages_dir(project)
        target_folder.mkdir(parents=True, exist_ok=True)
        target = target_folder / (original_name if _plain_file_name(original_name) else sanitize_filename(original_name))
        if target.exists():
            raise ValueError(_('An entry with this slug already exists. Restore it once the slug is free.'))
        # Read like opening does, strictly as UTF-8: a Latin-1 entry could not come back from the trash (GP-A01).
        original_raw = _read_content_text(source)
        menu_references: list[dict[str, Any]] = []
        cleaned_raw = original_raw
        old_public_url = old_base_url = ''
        if kind in {'post', 'page'}:
            meta = parse_frontmatter(original_raw)[0]
            raw_references = meta.pop('trash_menu_references', '')
            home_page_back = str(meta.pop('trash_home_page', '') or '') == 'yes'
            old_public_url = str(meta.pop('trash_public_url', '') or '')
            old_base_url = str(meta.pop('trash_base_url', '') or '')
            if raw_references:
                try:
                    loaded_references = strict_json_loads(raw_references)
                    if isinstance(loaded_references, list):
                        menu_references = loaded_references
                except (TypeError, ValueError, json.JSONDecodeError):
                    menu_references = []
            cleaned_raw = head_without_fields(original_raw)  # without the lines the trash added, all else as it was (AP-66, AP-74)
            restore_slug = slugify(str(meta.get('slug') or '') or Path(original_name).stem)
            ensure_content_slug_available(project, restore_slug, kind='posts' if kind == 'post' else 'pages')
        # File and menu entries come back as one unit: the journal writes the
        # cleaned entry file and site.json, then removes the trash file, and a
        # killed process is rolled forward on the next start. Done one after
        # the other, a kill between the steps lost the menu entry for good
        # (F05). The entry is read and the menu computed before anything is
        # written, so an error leaves the trash as it was.
        rel_target = target.relative_to(project).as_posix()
        if kind == 'post':
            item = _post_from_file(target, raw=cleaned_raw, dated=source)  # its address planned with the date it shows (R-01, T-01)
            item.pop('sort_date', None)
            # An address can have been taken while the entry lay here. Saving
            # refuses it, and brought back it would stop the next build.
            validate_post_save(project, item, slug=item['slug'], original_slug='', status=item['status'], title=item['title'], date=item['date'], category=item['category'], tags=item['tags'])
            if menu_references:
                current_config = read_site_config(project)
                new_public_url = post_url(current_config, item)
                old_config = dict(current_config)
                if old_base_url:
                    old_config['base_url'] = old_base_url
                menu_references = _retarget_trash_menu_references(menu_references, old_config=old_config, old_path=old_public_url or new_public_url, new_path=new_public_url)
        else:
            item = _page_from_file(target, raw=cleaned_raw)
            validate_page_save(project, item, slug=item['slug'], original_slug='', status=item['status'], title=item['title'])
        from .settings_merge import site_row_order, site_rows_shown
        site_config = site_rows_shown(project, read_site_config(project))
        site_changed = _insert_menu_references(site_config, menu_references, site_row_order(project))
        if kind == 'page' and home_page_back and not str(site_config.get('home_page') or '').strip():
            # The page was the home page when it went into the trash (N2-5), and
            # none was chosen since: that choice stands (N3-E).
            site_config['home_page'] = str(item.get('slug') or '')
            site_changed = True
        site_text = _compute_site_document(project, site_config) if site_changed else None
        files = {rel_target: cleaned_raw, **({'site.json': site_text} if site_text is not None else {})}
        dates = {rel_target: source.stat().st_mtime} if keeps_file_date(Path(rel_target)) else {}
        _commit_taxonomy_operation(project, files, [source.relative_to(project).as_posix()], op='restore', dates=dates)
        # Read once the file is there: before, a page without a date in its head showed today's (AP-64).
        return item if kind == 'post' else _page_from_file(target, raw=cleaned_raw)

@_synchronized
@forgetting_rows
def purge_trash_item(project: Path | str, kind: str, trash_file: str) -> bool:
    from .config import project_path
    from .domain import require_contained_path, sanitize_filename
    from .i18n import _
    from .locking import _build_process_lock
    from .persistence import _recover_project_transactions
    project = project_path(project)
    if not isinstance(kind, str):
        raise ValueError(_('Unknown trash type.'))
    with _build_process_lock(project):
        _recover_project_transactions(project)
        if kind == 'metadata':
            if trash_file == '__corrupt_trash_metadata__':
                path = trash_metadata_file(project)
                if path.exists() or path.is_symlink():
                    path.unlink()
                    return True
                raise ValueError(_('The entry is no longer in the trash.'))
            _remove_metadata_by_id(project, trash_file)
            return True
        if kind in {'tag', 'category', 'menu', 'widget'}:
            _items, item = _metadata_by_id(project, trash_file)
            if str(item.get('kind') or '') != kind:
                raise ValueError(_('The trash entry belongs to another type.'))
            _remove_metadata_by_id(project, trash_file)
            return True
        if kind not in {'post', 'page', 'media'}:
            raise ValueError(_('Unknown trash type.'))
        stop = None
        if kind == 'media':
            folder, subfolders, file_name = _media_trash_parts(trash_file)
            stop = trash_kind_dir(project, 'media') / sanitize_filename(folder)
            source = stop.joinpath(*subfolders, file_name)
        else:
            source = trash_kind_dir(project, kind) / _trash_entry_name(trash_file)
        # Deleting through a linked trash folder would delete an outside file.
        require_contained_path(project, stop or source.parent, source.parent)
        if source.exists() or source.is_symlink():
            source.unlink()
            if stop is not None:
                _remove_empty_trash_folders(source.parent, stop)
            return True
        raise ValueError(_('The entry is no longer in the trash.'))

@_synchronized
@forgetting_rows
def empty_trash(project: Path | str, kind: str='all') -> int:
    from .config import project_path
    from .domain import require_contained_path
    from .media import is_apple_double
    from .i18n import _
    from .locking import _build_process_lock
    from .persistence import _recover_project_transactions
    project = project_path(project)
    with _build_process_lock(project):
        _recover_project_transactions(project)
        valid = {'all', 'post', 'page', 'media', 'tag', 'category', 'menu', 'widget', 'metadata'}
        if not isinstance(kind, str) or kind not in valid:
            raise ValueError(_('Unknown trash type.'))
        # Before any file goes: a linked trash.json would stop the end half-done.
        trash_metadata_file(project)
        count = 0
        file_kinds = ('post', 'page', 'media') if kind == 'all' else (kind,)
        for item_kind in file_kinds:
            if item_kind == 'media':
                folder = trash_kind_dir(project, 'media')
                require_contained_path(project, folder, folder)
                for file in _media_trash_files(folder):
                    # Counted as list_trash shows it: a name with a dot in front is no entry (W112-05, W113-01).
                    count += 0 if is_apple_double(file) or file.name.startswith('.') else 1
                    file.unlink()
                    # Subfolders of a media folder go, the media folder stays.
                    _remove_empty_trash_folders(file.parent, folder / file.relative_to(folder).parts[0])
            elif item_kind in {'post', 'page'}:
                folder = trash_kind_dir(project, item_kind)
                require_contained_path(project, folder, folder)
                files = list(folder.glob('*.md'))
                for file in files:
                    count += 0 if is_apple_double(file) else 1
                    file.unlink()
        metadata_error = _trash_metadata_parse_error(project)
        meta = [] if metadata_error else read_trash_metadata(project)
        if kind == 'all':
            count += len(meta) + (1 if metadata_error else 0)
            write_trash_metadata(project, [])
        elif kind in {'tag', 'category', 'menu', 'widget'}:
            kept = [item for item in meta if item.get('kind') != kind]
            count += len(meta) - len(kept)
            write_trash_metadata(project, kept)
        elif kind == 'metadata':
            # The trash list shows "metadata" only for damaged entries, so
            # emptying that group must keep every restorable tag, category,
            # menu and widget entry. Clearing the whole file here silently
            # deleted entries the list still offered to restore.
            kept = [item for item in meta if _metadata_trash_item_is_restorable(item)]
            count += len(meta) - len(kept) + (1 if metadata_error else 0)
            write_trash_metadata(project, kept)
        return count
