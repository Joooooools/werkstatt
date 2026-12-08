# SPDX-License-Identifier: AGPL-3.0-only
# Werkstatt – © 2026 Jools – https://kjojo.de
# GNU AGPL v3 with additional terms under section 7, see LICENSE
"""Tags, categories, registry synchronization, and state validation."""

from __future__ import annotations


import copy


import json


import re


import unicodedata


from pathlib import Path
from contextvars import ContextVar
from typing import Any


from .domain import alphabet_key
from .locking import _synchronized
from .settings_merge import ROW_FIELDS, row_index, site_rows_shown

def taxonomy_name_key(value: Any) -> str:
    """Stable, Unicode-aware identity for taxonomy display names."""
    return unicodedata.normalize('NFKC', str(value or '')).strip().casefold()

def public_tag_names(posts: list[dict[str, Any]]) -> list[str]:
    """Every tag used by these posts, once per tag, in display order.

    A tag's identity is taxonomy_name_key(), the same rule the registry and
    every tag URL already use. Collecting the raw strings instead made two
    spellings of one tag ("Python" and "python") two tags for the build, while
    both of them still resolved to the single URL /tags/python/ - and the route
    check then refused to build the site at all, with no way to see or fix the
    duplicate in the tag panel. Categories were never affected because
    used_categories() has always deduplicated the same way.
    """
    names: dict[str, str] = {}
    for post in posts:
        for raw_tag in post.get('tags') or []:
            name = str(raw_tag or '').strip()
            if name:
                names.setdefault(taxonomy_name_key(name), name)
    return sorted(names.values(), key=lambda value: (alphabet_key(value), value))

def posts_with_tag(posts: list[dict[str, Any]], tag: Any) -> list[dict[str, Any]]:
    """Posts carrying one tag, matched by tag identity rather than by spelling."""
    wanted = taxonomy_name_key(tag)
    return [post for post in posts if any((taxonomy_name_key(value) == wanted for value in post.get('tags') or []))]

def posts_by_tag(posts: list[dict[str, Any]]) -> dict[str, list[dict[str, Any]]]:
    """posts_with_tag for every tag at once, by tag identity, in the order of ``posts``. Asked tag by tag, a project with
    hundreds of tags and thousands of posts compared every tag of every post hundreds of times on each save (L-08)."""
    found: dict[str, list[dict[str, Any]]] = {}
    for post in posts:
        for key in dict.fromkeys(taxonomy_name_key(value) for value in post.get('tags') or []):
            found.setdefault(key, []).append(post)
    return found

def posts_in_category(posts: list[dict[str, Any]], category: Any) -> list[dict[str, Any]]:
    """Posts of one category, matched by category identity rather than by spelling.

    used_categories() and the category URL already treat "Python" and
    "python" as one category; comparing the spelling here left the older post
    out of its category page, the count and the sitemap (W-05)."""
    wanted = taxonomy_name_key(category)
    return [post for post in posts if str(post.get('category') or '').strip() and taxonomy_name_key(post.get('category')) == wanted]

def _category_settings_moved(config: dict[str, Any], old_keys: set[str], new_name: str, *, keep: bool) -> bool:
    """Order and description of categories that no longer exist under their name.

    A renamed category (keep=True) takes its own along. Merged categories
    leave theirs behind (HT-03): only the target keeps its own, so a name used
    again later does not bring old settings back. Changes ``config`` only."""
    new_key = taxonomy_name_key(new_name)
    changed = False
    for setting in ('category_sort', 'category_descriptions', 'category_hide_home', 'category_hide_feed'):
        table = dict(config.get(setting) or {})
        moved = {key: table.pop(key) for key in old_keys - {new_key} if key in table}
        if keep and moved:
            table.setdefault(new_key, next(iter(moved.values())))
        changed = changed or bool(moved)
        config[setting] = table
    return changed

# The addresses a rename or merge of categories or tags moves, noted for the offer to move the links in the texts too
# (structure_links.taxonomy_offering_links, V102-01): the same the menus follow, never a second reckoning.
PAGE_MOVES: ContextVar[list[dict[str, str]] | None] = ContextVar('page_moves', default=None)

def _site_file_for_taxonomy(project: Path, config: dict[str, Any], moves: dict[str, str], changed: bool=False) -> dict[str, str]:
    """site.json for a taxonomy commit, with menu links to moved addresses
    following them (D4); empty when neither they nor the settings change."""
    from .config import _compute_site_document
    from .routing import _move_menu_paths
    noted = PAGE_MOVES.get()
    if noted is not None and moves:
        noted.append(dict(moves))
    if _move_menu_paths(config, moves, owned_paths(project, config)):
        changed = True
    return {'site.json': _compute_site_document(project, config, migrate_menu_links=False)} if changed else {}

def owned_paths(project: Path | str, config: dict[str, Any]) -> list[str]:
    """The addresses of the other features and of the posts: a menu link below a tag or category page that one of
    them owns - the search at /themen/wald/suche/ - is no page of the tag and neither moves nor goes with it (AP-135)."""
    from .config import yes
    from .content import load_posts, normalize_public_url
    from .routing import archive_url, category_index_url, post_index_url, post_url, search_url, tag_index_url
    found = [url(config) for key, url in (('search_enabled', search_url), ('archive_enabled', archive_url), ('tags_enabled', tag_index_url),
                                          ('category_enabled', category_index_url), ('post_index_enabled', post_index_url)) if yes(config.get(key))]
    return [normalize_public_url(url) for url in found + [post_url(config, post) for post in load_posts(project)]]

def canonical_tag_names(project: Path | str, names: list[str]) -> list[str]:
    """Map tag names onto the spelling this project already uses.

    Saving "python" beside an existing "Python" used to store a second tag that
    the registry never showed - it deduplicates by taxonomy_name_key - while the
    build treated them as two tags competing for one URL. Writing the known
    spelling keeps the stored file, the registry and the built site describing
    the same tag. Unknown tags are stored exactly as typed.
    """
    known = {taxonomy_name_key(item.get('name')): str(item.get('name') or '') for item in read_tag_registry(project)}
    out: list[str] = []
    seen: set[str] = set()
    for raw in names:
        name = str(raw or '').strip()
        if not name:
            continue
        key = taxonomy_name_key(name)
        canonical = known.get(key) or name
        if key in seen:
            continue
        seen.add(key)
        out.append(canonical)
    return out

_STORED_TAG_SLUG_RE = re.compile('[a-z0-9]+(?:-[a-z0-9]+)*')

def tag_slug_ref(value: Any) -> str:
    """The slug a list, a dialog or tags.json names a tag by. One written as a
    slug stays as it is: slugify cut a 152-character slug that 1.0.1 gave a
    tag to 150 and named its neighbour, and its edit and deletion were refused
    as made in another window (W-02)."""
    from .domain import slugify
    raw = str(value or '').strip()
    if len(raw) <= 160 and _STORED_TAG_SLUG_RE.fullmatch(raw):
        return raw
    return slugify(raw)

def portable_tag_slug(value: Any) -> str:
    """The slug Werkstatt makes for a tag: one Windows can hold as a folder.
    A tag CON or NUL is an ordinary word, in a draft too, and its page con/
    stopped every build (W-01); it gets con-tag."""
    from .archive_io import _is_windows_reserved_component
    slug = tag_slug_ref(value)
    return f'{slug}-tag' if _is_windows_reserved_component(slug) else slug

def _typed_tag_slug(value: Any, tags: list[Any]) -> str:
    """A slug typed in a tag dialog: the one a tag has stays as it is, a new one keeps the length limit."""
    from .domain import slugify
    stored = tag_slug_ref(value)
    return stored if any(isinstance(tag, dict) and tag.get('slug') == stored for tag in tags) else slugify(value)

def _unique_taxonomy_slug(value: Any, used: set[str]) -> str:
    from .domain import SLUG_MAX_LENGTH
    base = portable_tag_slug(value)
    candidate = base
    suffix = 2
    while candidate in used:
        # The number fits in the length a slug may have: behind 150 characters it
        # made one that slugify cut back to its neighbour's (W-02).
        ending = f'-{suffix}'
        candidate = base[:SLUG_MAX_LENGTH - len(ending)].rstrip('-') + ending
        suffix += 1
    used.add(candidate)
    return candidate

def _planned_post_taxonomy_rewrites(project: Path | str, transform, *, include_trashed: bool=False, seen=None, places=None) -> tuple[dict[str, str], int]:
    """Plan frontmatter rewrites without writing them (for journal commits).

    Returns project-relative POSIX paths mapped to their intended full text,
    plus the number of files the plan touches. With include_trashed the
    transform's return value decides whether a file counts as changed (as in
    _rewrite_post_taxonomies_including_trash); without it any textual
    difference counts.
    """
    from .config import project_path
    from .content import _read_content_text
    from .domain import file_modified_timestamp, parse_frontmatter, slugify, split_tag_values
    from .head_fields import head_rewritten
    from .moved_links import _original_span, with_date_in_head
    from .trash import _post_taxonomy_paths
    project = project_path(project)
    planned: dict[str, str] = {}
    touched = 0
    active_root = project / 'content'
    for file in _post_taxonomy_paths(project, include_trashed=include_trashed):
        raw = _read_content_text(file)
        meta, body = parse_frontmatter(raw)
        # A post in the trash is named by its trash file (UF01).
        post_slug = slugify(meta.get('slug') or file.stem) if file.parent == active_root else 'trash:' + file.name
        updated = dict(meta)
        # Tags count as they are read: ["a", "b"] written anew as "a, b" changed a post without the tag (AP-90).
        shown = lambda data: {key: split_tag_values(value) if key == 'tags' else value for key, value in data.items() if str(value) != '' and value != []}
        changed = bool(transform(updated, post_slug)) or shown(updated) != shown(meta)
        # Only a post whose tags or category change is written; a file written as read lost its byte order mark, line ends and comments (N2-10).
        # Only such a post is asked, too: a post without the tag stopped the change at its head (AP-87).
        if changed:  # seen: the text of the post before; places: where a tag comes back in it (AP-110)
            seen(post_slug, raw) if seen else None
            new_raw = head_rewritten(raw, meta, updated, body, file.name, places(post_slug, raw) if places else None)  # only the lines of tags and category (AP-74)
            # A post that shows the date of its file keeps it: the date goes into its head, as when its links move (WA-05),
            # and only where a head takes it - a date written as a table stays, the file keeps its time then (WA-08).
            dated = with_date_in_head(new_raw, _original_span(new_raw, body)[0] if body else len(new_raw), file_modified_timestamp(file)) if not meta.get('date') else None
            planned[file.relative_to(project).as_posix()] = dated or new_raw
            touched += 1
    return (planned, touched)

def _rewrite_post_taxonomies_including_trash(project: Path | str, transform) -> int:
    """Rewrite active and trashed posts as one rollback-capable operation.

    Taxonomies may be restored before a related post is restored. Updating the
    trashed Markdown file as well makes the final result independent of restore
    order and prevents tags/categories from disappearing later.
    """
    from .archive_io import atomic_write_text
    from .config import project_path
    from .content import _read_content_text
    from .domain import parse_frontmatter, slugify
    from .head_fields import head_rewritten
    from .trash import _post_taxonomy_paths
    project = project_path(project)
    prepared: list[tuple[Path, str, str]] = []
    touched = 0
    active_root = project / 'content'
    for file in _post_taxonomy_paths(project, include_trashed=True):
        raw = _read_content_text(file)
        meta, body = parse_frontmatter(raw)
        # A post in the trash is named by its trash file (UF01).
        post_slug = slugify(meta.get('slug') or file.stem) if file.parent == active_root else 'trash:' + file.name
        updated = dict(meta)
        changed = bool(transform(updated, post_slug))
        if changed:  # only a post whose tags or category change is asked (AP-87)
            prepared.append((file, raw, head_rewritten(raw, meta, updated, body, file.name)))  # only the lines of tags and category (AP-74)
            touched += 1
    written: list[tuple[Path, str]] = []
    try:
        for file, raw, new_raw in prepared:
            atomic_write_text(file, new_raw)
            written.append((file, raw))
    except BaseException as exc:
        failed: list[str] = []
        for file, raw in reversed(written):
            try:
                atomic_write_text(file, raw)
            except BaseException as rollback_exc:
                failed.append(f'{file.name}: {rollback_exc}')
        if failed:
            # Swallowing this left half-rewritten front matter behind with no
            # signal at all; the user has to know which files to check.
            from .contracts import ProjectStateError
            from .i18n import _
            raise ProjectStateError(_('A tag or category change failed and could not be fully undone: {detail}. Please check these files and restore them from a backup if needed.').format(detail='; '.join(failed))) from exc
        raise
    return touched

def _list_categories_from_posts(posts: list[dict[str, Any]]) -> list[dict[str, Any]]:
    from .domain import slugify
    rows: dict[str, dict[str, Any]] = {}
    for post in posts:
        name = str(post.get('category') or '').strip()
        if not name:
            continue
        key = taxonomy_name_key(name)
        row = rows.setdefault(key, {'name': name, 'slug': slugify(name), 'key': name, 'count': 0})
        row['count'] += 1
    result = list(rows.values())
    result.sort(key=lambda row: alphabet_key(row.get('name')))
    return result

def list_categories(project: Path | str, public_only: bool=False) -> list[dict[str, Any]]:
    from .content import load_posts, public_posts
    posts = load_posts(project)
    if public_only:
        posts = public_posts(posts)
    return _list_categories_from_posts(posts)

def _resolve_category_name(project: Path | str, *, name: str='', slug: str='') -> str:
    from .domain import slugify
    from .i18n import _
    wanted_name = str(name or '').strip()
    rows = list_categories(project)
    if wanted_name:
        wanted_key = taxonomy_name_key(wanted_name)
        match = next((row for row in rows if taxonomy_name_key(row.get('name')) == wanted_key), None)
        if not match:
            raise ValueError(_('Category not found.'))
        return str(match['name'])
    matches = [row for row in rows if row.get('slug') == slugify(slug)]
    if not matches:
        raise ValueError(_('Category not found.'))
    if len(matches) > 1:
        raise ValueError(_('Several categories use this slug. Select the category by its name.'))
    return str(matches[0]['name'])

def _category_change_files(project: Path, old_names: list[str], target: str, *, keep: bool, settings: dict[str, Any] | None=None) -> dict[str, str]:
    """Every file a category rename or merge changes, planned before anything
    is written so that one journal commit takes all of them (D2): the posts (in the trash too, N8-8),
    the settings of the category and the menu links to its addresses (D4)."""
    from .config import read_site_config, yes
    from .content import load_posts
    from .routing import category_url, post_url
    old_keys = {taxonomy_name_key(name) for name in old_names}
    config = site_rows_shown(project, read_site_config(project))
    moves: dict[str, str] = {}
    for post in load_posts(project):
        if taxonomy_name_key(post.get('category')) in old_keys:
            old_url, new_url = (post_url(config, post), post_url(config, {**post, 'category': target}))
            if old_url != new_url:
                moves[old_url] = new_url
    for name in old_names if yes(config.get('category_enabled')) else []:  # no category pages: its address may be a post's (own find with AP-127)
        if category_url(config, name) != category_url(config, target):
            moves[category_url(config, name)] = category_url(config, target)

    def change(meta: dict[str, Any], _post_slug: str) -> None:
        if taxonomy_name_key(meta.get('category')) in old_keys:
            meta['category'] = target
    files, _touched = _planned_post_taxonomy_rewrites(project, change, include_trashed=True)
    changed = _category_settings_moved(config, old_keys, target, keep=keep)
    for setting, value in (settings or {}).items():
        table = dict(config.get(setting) or {})
        table[taxonomy_name_key(target)] = value
        config[setting] = table
        changed = True
    files.update(_site_file_for_taxonomy(project, config, moves, changed))
    from .content import _refuse_category_change_collisions
    config_after = json.loads(files['site.json']) if 'site.json' in files else None
    _refuse_category_change_collisions(project, target, old_keys=old_keys, config_after=config_after)
    return files

def _rename_category_locked(project: Path, old_name: str, new_name: str, settings: dict[str, Any] | None=None) -> None:
    from .archive_io import require_portable_slug
    from .domain import slugify
    from .i18n import _
    from .persistence import _commit_taxonomy_operation, _recover_project_transactions
    target = str(new_name or '').strip()
    if not target:
        raise ValueError(_('The category needs a name.'))
    _recover_project_transactions(project)
    ensure_state_files_valid_for_mutation(project)
    resolved_old = _resolve_category_name(project, name=old_name)
    old_key = taxonomy_name_key(resolved_old)
    target_key = taxonomy_name_key(target)
    rows = list_categories(project)
    same_name = next((row for row in rows if taxonomy_name_key(row.get('name')) == target_key), None)
    if same_name and target_key != old_key:
        raise ValueError(_('A category with this name already exists. Use the bulk action to merge it.'))
    # The same rule as saving a post (D3): a name the next build refuses
    # must not be accepted here first.
    target_slug = require_portable_slug(slugify(target), _('Category'))
    slug_conflict = next((row for row in rows if taxonomy_name_key(row.get('name')) != old_key and row.get('slug') == target_slug), None)
    if slug_conflict:
        raise ValueError(_('Another category already uses this slug.'))
    _commit_taxonomy_operation(project, _category_change_files(project, [resolved_old], target, keep=True, settings=settings))

@_synchronized
def rename_category(project: Path | str, old_name: str, new_name: str) -> list[dict[str, Any]]:
    from .config import project_path
    from .locking import _build_process_lock
    project = project_path(project)
    with _build_process_lock(project):
        _rename_category_locked(project, old_name, new_name)
        return list_categories(project)

@_synchronized
def edit_category(project: Path | str, old_name: str, new_name: str, sort: Any=None, description: Any=None, hide_home: Any=None, hide_feed: Any=None) -> list[dict[str, Any]]:
    """Rename a category and/or set the order of its posts and its description (None keeps each).
    Only a changed name rewrites the posts; then name, settings and menu links change in one commit."""
    from .config import project_path, read_site_config, write_site_config
    from .defaults import CATEGORY_SORT_MODES
    from .i18n import _
    from .locking import _build_process_lock
    from .persistence import _recover_project_transactions
    project = project_path(project)
    if sort is not None and sort not in CATEGORY_SORT_MODES:
        raise ValueError(_('Unknown order of the posts.'))
    if description is not None and not isinstance(description, str):
        raise ValueError(_('The description must be text.'))
    settings = {setting: value for setting, value in (('category_sort', sort), ('category_descriptions', description), ('category_hide_home', hide_home), ('category_hide_feed', hide_feed)) if value is not None}
    with _build_process_lock(project):
        # A pending journal first: read before it, the settings were written back over what it completed (NTG-1).
        _recover_project_transactions(project)
        name = _resolve_category_name(project, name=old_name)
        target = str(new_name or '').strip() or name
        if target != name:
            _rename_category_locked(project, name, target, settings)
        elif settings:
            config = read_site_config(project)
            for setting, value in settings.items():
                table = dict(config.get(setting) or {})
                table[taxonomy_name_key(target)] = value
                config[setting] = table
            if hide_home is not None:
                from .config import clean_category_flags
                from .persistence import _refuse_new_route_conflicts
                config['category_hide_home'] = clean_category_flags(config['category_hide_home'])
                _refuse_new_route_conflicts(project, config)
            write_site_config(project, config, migrate_menu_links=False)
        return list_categories(project)

@_synchronized
def merge_categories(project: Path | str, names: list[str], target_name: str) -> list[dict[str, Any]]:
    from .archive_io import require_portable_slug
    from .config import project_path
    from .domain import slugify
    from .i18n import _
    from .locking import _build_process_lock
    from .persistence import _commit_taxonomy_operation, _recover_project_transactions
    project = project_path(project)
    selected_keys = {taxonomy_name_key(value) for value in (names if isinstance(names, list) else []) if str(value or '').strip()}
    target = str(target_name or '').strip()
    if not target:
        raise ValueError(_('The target category needs a name.'))
    with _build_process_lock(project):
        _recover_project_transactions(project)
        ensure_state_files_valid_for_mutation(project)
        existing_rows = list_categories(project)
        available = {taxonomy_name_key(row.get('name')): str(row.get('name')) for row in existing_rows}
        selected_keys &= set(available)
        if len(selected_keys) < 2:
            raise ValueError(_('Select at least two existing categories to merge.'))
        target_key = taxonomy_name_key(target)
        target_slug = require_portable_slug(slugify(target), _('Category'))
        conflict = next((row for row in existing_rows if taxonomy_name_key(row.get('name')) not in selected_keys | {target_key} and row.get('slug') == target_slug), None)
        if conflict:
            raise ValueError(_('Another category already uses this slug.'))
        _commit_taxonomy_operation(project, _category_change_files(project, [available[key] for key in sorted(selected_keys)], target, keep=False))
        return list_categories(project)

@_synchronized
def trash_menu_item(project: Path | str, menu_key: str, index: int, item: dict[str, Any]) -> dict[str, Any]:
    """Remove one saved menu item and place that exact item in metadata trash.

    The old UI used two independent writes: create the trash record first, then
    save the shortened menu. A validation error in another row could therefore
    leave the item active and in trash simultaneously. This operation now changes
    both files as one transaction and rolls back either side on failure.
    """
    from .config import _clean_menu, _compute_site_document, project_path, read_site_config
    from .i18n import _
    from .locking import _build_process_lock
    from .persistence import _commit_trash_operation, _recover_project_transactions
    from .routing import _menu_neighbours
    from .trash import read_trash_metadata, trash_now, unique_metadata_trash_id
    project = project_path(project)
    menu_key = {'menu': 'header', 'header': 'header', 'footer_menu': 'footer', 'footer': 'footer', 'widget_menu': 'widget', 'widget': 'widget'}.get(str(menu_key or 'header'), 'header')
    cfg_key = {'header': 'menu', 'footer': 'footer_menu', 'widget': 'widget_menu'}[menu_key]
    with _build_process_lock(project):
        _recover_project_transactions(project)
        config = site_rows_shown(project, read_site_config(project))
        menu = list(config.get(cfg_key) or [])
        index = row_index(menu, item, index)
        current = menu[index]
        submitted = _clean_menu([item])
        expected = submitted[0] if submitted else None
        # All a row shows counts: an option set in another window meanwhile went into the trash unseen (AP-20).
        if not isinstance(current, dict) or expected is None or any((str(current.get(key) or '') != str(expected.get(key) or '') for key in ROW_FIELDS['menu'])):
            raise ValueError(_('The menu item has changed in the meantime. Reload the menus and try again.'))
        # With its id: back from the trash it is the row it was (AP-19).
        removed = copy.deepcopy(current)
        menu.pop(index)
        config[cfg_key] = menu
        title = str(removed.get('label') or removed.get('url') or _('Menu item')).strip()
        raw, deleted_at, display_deleted_at = trash_now()
        old_trash = read_trash_metadata(project)
        trashed_item = {'kind': 'menu', 'kind_label': {'tag': 'Tag', 'category': 'Category', 'menu': 'Menu item', 'widget': 'Widget'}.get('menu', 'menu'), 'title': title, 'slug': str(removed.get('url') or title), 'trash_file': unique_metadata_trash_id(old_trash, raw, 'menu', str(removed.get('url') or title)), 'deleted_at': deleted_at, 'display_deleted_at': display_deleted_at, 'status': '', 'data': {'menu_key': menu_key, 'index': index, 'item': removed, **_menu_neighbours(menu, index)}}
        new_trash = list(old_trash)
        new_trash.append(trashed_item)
        site_text = _compute_site_document(project, config)
        _commit_trash_operation(project, site_text, new_trash)
        return trashed_item

@_synchronized
def trash_widget_item(project: Path | str, index: int, item: dict[str, Any]) -> dict[str, Any]:
    """Remove one saved widget and place exactly that widget in metadata trash."""
    from .config import _clean_widgets, _compute_site_document, project_path, read_site_config
    from .i18n import _
    from .locking import _build_process_lock
    from .persistence import _commit_trash_operation, _recover_project_transactions
    from .trash import read_trash_metadata, trash_now, unique_metadata_trash_id
    project = project_path(project)
    with _build_process_lock(project):
        _recover_project_transactions(project)
        config = site_rows_shown(project, read_site_config(project))
        widgets = list(config.get('widgets') or [])
        index = row_index(widgets, item, index, widget=True)
        current = widgets[index]
        submitted = _clean_widgets([item])
        expected = submitted[0] if submitted else None
        if not isinstance(current, dict) or expected is None or any((str(current.get(key) or '') != str(expected.get(key) or '') for key in ROW_FIELDS['widgets'])):
            raise ValueError(_('The widget has changed. Reload the widgets and try again.'))
        # With its id: back from the trash it is the row it was (AP-19).
        removed = copy.deepcopy(current)
        widgets.pop(index)
        config['widgets'] = widgets
        title = str(removed.get('title') or removed.get('type') or 'Widget').strip()
        raw, deleted_at, display_deleted_at = trash_now()
        old_trash = read_trash_metadata(project)
        trashed_item = {'kind': 'widget', 'kind_label': 'Widget', 'title': title, 'slug': title, 'trash_file': unique_metadata_trash_id(old_trash, raw, 'widget', title), 'deleted_at': deleted_at, 'display_deleted_at': display_deleted_at, 'status': '', 'data': {'index': index, 'item': removed}}
        new_trash = list(old_trash)
        new_trash.append(trashed_item)
        site_text = _compute_site_document(project, config)
        _commit_trash_operation(project, site_text, new_trash)
        return trashed_item

def tags_file(project: Path | str) -> Path:
    from .config import project_path
    return project_path(project) / 'tags.json'

def _clean_tag_registry_items(tags: list[dict[str, Any]]) -> list[dict[str, str]]:
    from .archive_io import _is_windows_reserved_component
    clean: list[dict[str, str]] = []
    entries: list[tuple[dict[str, Any], str, str]] = []
    used_names: set[str] = set()
    for item in tags:
        if not isinstance(item, dict):
            continue
        name = str(item.get('name') or '').strip()
        if not name:
            continue
        name_key = taxonomy_name_key(name)
        if name_key in used_names:
            continue
        used_names.add(name_key)
        entries.append((item, name, tag_slug_ref(item.get('slug')) if str(item.get('slug') or '').strip() else portable_tag_slug(name)))
    # Every address a tag can have keeps it first; only then does one Windows cannot hold get a free one.
    # Given in the order of the file, CON (con, written by 1.0.1) took con-tag from a tag published
    # under it and moved that one to con-tag-2 (W-05).
    used_slugs: set[str] = set()
    slugs: dict[int, str] = {}
    for index, (_item, _name, requested) in enumerate(entries):
        if not _is_windows_reserved_component(requested):
            slug = requested if requested not in used_slugs else _unique_taxonomy_slug(requested, used_slugs)
            used_slugs.add(slug)
            slugs[index] = slug
    for index, (_item, _name, requested) in enumerate(entries):
        if index not in slugs:  # written by 1.0.1 for a tag CON: no page was ever built under it (W-01)
            slugs[index] = _unique_taxonomy_slug(requested, used_slugs)
    for index, (item, name, _requested) in enumerate(entries):
        row = {key: copy.deepcopy(value) for key, value in item.items() if key not in {'name', 'slug', 'description', 'count'}}
        row.update({'name': name, 'slug': slugs[index], 'description': str(item.get('description') or '').strip()})
        clean.append(row)
    clean.sort(key=lambda item: taxonomy_name_key(item.get('name')))
    return clean

def read_tag_registry(project: Path | str) -> list[dict[str, str]]:
    from .config import strict_json_loads
    path = tags_file(project)
    if not path.exists():
        return []
    try:
        raw = strict_json_loads(path.read_text(encoding='utf-8'))
    except (json.JSONDecodeError, ValueError, RecursionError, OSError):
        return []
    items = raw if isinstance(raw, list) else raw.get('tags', []) if isinstance(raw, dict) else []
    return _clean_tag_registry_items(items if isinstance(items, list) else [])

def _tag_registry_text(project: Path, tags: list[dict[str, str]]) -> str:
    """The exact tags.json text a registry write would produce (for journal commits)."""
    from .config import strict_json_loads
    clean = _clean_tag_registry_items(tags)
    raw_document: Any = None
    try:
        raw_document = strict_json_loads((project / 'tags.json').read_text(encoding='utf-8'))
    except Exception:
        raw_document = None
    if isinstance(raw_document, dict):
        output = {key: copy.deepcopy(value) for key, value in raw_document.items() if key != 'tags'}
        output['tags'] = clean
    else:
        output = clean
    return json.dumps(output, ensure_ascii=False, indent=2) + '\n'

@_synchronized
def write_tag_registry(project: Path | str, tags: list[dict[str, str]]) -> None:
    """Replace the tag registry under the same discipline as every other writer.

    This used to hold only the in-process lock: a separate process could write
    tags.json between the read that built ``tags`` and this write, and a pending
    journal could replace the file again on the next recovery, undoing it. The
    lock is reentrant for this project, so callers that already hold it - every
    taxonomy operation and the first-run setup - are unaffected.
    """
    from .archive_io import atomic_write_text
    from .config import project_path
    from .locking import _build_process_lock
    from .persistence import _recover_project_transactions
    project = project_path(project)
    with _build_process_lock(project):
        _recover_project_transactions(project)
        ensure_state_files_valid_for_mutation(project)
        atomic_write_text(project / 'tags.json', _tag_registry_text(project, tags))

def tag_slug(tag: str) -> str:
    return portable_tag_slug(tag)

def tag_slug_map(project: Path | str) -> dict[str, str]:
    return {taxonomy_name_key(item.get('name')): str(item.get('slug')) for item in read_tag_registry(project)}

def config_with_tag_registry(config: dict[str, Any], project: Path | str) -> dict[str, Any]:
    enriched = dict(config)
    enriched['_tag_slug_map'] = tag_slug_map(project)
    return enriched

def state_file_validation_errors(project: Path | str) -> list[str]:
    """Return blocking errors for core JSON state files without modifying them.

    The normal readers are intentionally tolerant so the UI can still open around
    damaged state files. Build/restore/reset style publishing paths must be stricter:
    silently falling back to defaults or rewriting tags.json during a build would hide
    corruption and may replace the public site with the wrong structure.
    """
    from .config import project_path, strict_json_loads, tags_document_ok
    from .i18n import _
    project = project_path(project)
    errors: list[str] = []
    checks: list[tuple[str, str]] = [('site.json', 'site'), ('tags.json', 'tags')]
    for rel, expected in checks:
        path = project / rel
        if not path.exists():
            if rel == 'site.json':
                errors.append(_('State file is missing: {rel}').format(rel=rel))
            continue
        try:
            text = path.read_text(encoding='utf-8')
        except OSError as exc:
            errors.append(_('State file is not readable: {rel} ({error})').format(rel=rel, error=exc.strerror or exc))
            continue
        except UnicodeDecodeError:
            # Damaged too (D1): left uncaught, it stopped the restore that is
            # meant to replace exactly such a file.
            errors.append(_('State file is not valid UTF-8 text: {rel}').format(rel=rel))
            continue
        try:
            raw = strict_json_loads(text)
        except (json.JSONDecodeError, ValueError, RecursionError):
            errors.append(_('State file is not valid JSON: {rel}').format(rel=rel))
            continue
        if expected == 'site' and (not isinstance(raw, dict)):
            errors.append(_('State file must be a JSON object: {rel}').format(rel=rel))
        elif expected == 'tags' and (not tags_document_ok(raw)):
            errors.append(_('Tag file must hold a list of tags, alone or under "tags" in an object: {rel}').format(rel=rel))
    return errors

def _state_text_shape_ok(rel: str, text: str) -> bool:
    """Whether a state file held by a recovery journal is what the file itself
    must be: site.json an object, tags.json a list or object, the trash
    metadata a list of entries. A damaged journal replaced a good site.json
    (NTG-2). Other members are post and page texts."""
    from .config import strict_json_loads, tags_document_ok
    shapes = {'site.json': lambda value: isinstance(value, dict), 'tags.json': tags_document_ok, 'trash/trash.json': lambda value: isinstance(value, list) and all((isinstance(item, dict) for item in value))}
    try:
        return rel not in shapes or shapes[rel](strict_json_loads(text))
    except (ValueError, RecursionError):
        return False

def ensure_state_files_valid_for_build(project: Path | str) -> None:
    from .i18n import _
    errors = state_file_validation_errors(project)
    if errors:
        detail = ' '.join(errors[:5])
        if len(errors) > 5:
            detail += ' ' + _('More errors are present.')
        raise ValueError(_('Build aborted: project state files are damaged.') + (' ' + detail if detail else ''))

def ensure_state_files_valid_for_mutation(project: Path | str) -> None:
    """Block normal mutations while core JSON state is damaged.

    Readers remain tolerant so the UI and diagnostics can open. Explicit restore
    paths may still replace damaged files from a known-good backup, but ordinary
    saves, exports, backups and resets must preserve the original bytes.

    First-run setup on a provably empty project is the one other exception: it
    exists to create these very files, and refusing there is what leaves a
    project with a lost site.json permanently unusable. That exemption is opened
    explicitly by _allow_state_repair() and never applies to anything else.
    """
    from .i18n import _
    from .locking import _STATE_REPAIR_SCOPE
    if getattr(_STATE_REPAIR_SCOPE, 'active', False):
        return
    errors = state_file_validation_errors(project)
    if errors:
        detail = ' '.join(errors[:5])
        if len(errors) > 5:
            detail += ' ' + _('More errors are present.')
        raise ValueError(_('Change aborted: project state files are damaged.') + (' ' + detail if detail else ''))

def _markdown_frontmatter_is_damaged(raw: str) -> bool:
    from .foreign_forms import head_is_damaged
    return head_is_damaged(raw)

def build_input_validation_errors(project: Path | str, config: dict[str, Any]) -> list[str]:
    """Validate mutable Markdown and required rendering inputs before building.

    Content remains readable in the editor for recovery, but publishing must not
    silently accept structurally damaged front matter or embedded NUL characters.
    """
    from .media import markdown_files
    from .archive_io import _is_windows_reserved_component
    from .config import _theme_directory, project_path
    from .defaults import DEFAULT_SITE
    from .i18n import _
    project = project_path(project)
    errors: list[str] = []
    theme_dir = _theme_directory(project, str(config.get('theme') or DEFAULT_SITE['theme']))
    required_files = [project / 'templates' / 'base.html', theme_dir / 'theme.css' if theme_dir is not None else project / 'themes' / 'werkstatt' / 'theme.css']
    custom_css_path = project / 'static' / 'custom.css'
    for path in [*required_files, custom_css_path]:
        rel = path.relative_to(project).as_posix()
        if path == custom_css_path and (not path.exists()):
            continue
        if not path.is_file() or path.is_symlink():
            errors.append(_('Required build file is missing or unsafe: {rel}').format(rel=rel))
            continue
        try:
            path.read_bytes().decode('utf-8')
        except UnicodeDecodeError:
            errors.append(_('Build file is not valid UTF-8 text: {rel}').format(rel=rel))
        except OSError as exc:
            errors.append(_('Build file is not readable: {rel} ({error})').format(rel=rel, error=exc.strerror or exc))
    for folder_name in ('content', 'pages'):
        folder = project / folder_name
        if folder.exists() and (not folder.is_dir()):
            errors.append(_('Project path is not a directory: {rel}').format(rel=folder_name))
            continue
        if not folder.exists():
            continue
        for path in sorted(markdown_files(folder), key=lambda item: item.name.casefold()):
            rel = path.relative_to(project).as_posix()
            if _is_windows_reserved_component(path.stem):
                errors.append(_('Markdown file uses a filename reserved on Windows: {rel}').format(rel=rel))
                continue
            if path.is_symlink():
                errors.append(_('Markdown file is a disallowed symlink: {rel}').format(rel=rel))
                continue
            try:
                data = path.read_bytes()
            except OSError:
                errors.append(_('Markdown file could not be read: {rel}').format(rel=rel))
                continue
            if b'\x00' in data:
                errors.append(_('Markdown file contains an invalid null character: {rel}').format(rel=rel))
                continue
            try:
                raw = data.decode('utf-8-sig')
            except UnicodeDecodeError:
                raw = data.decode('latin-1')
            if _markdown_frontmatter_is_damaged(raw):
                errors.append(_('Markdown file has damaged front matter: {rel}').format(rel=rel))
    return errors

def ensure_build_inputs_valid(project: Path | str, config: dict[str, Any]) -> None:
    from .i18n import _
    errors = build_input_validation_errors(project, config)
    if errors:
        detail = ' '.join(errors[:5])
        if len(errors) > 5:
            detail += ' ' + _('More errors are present.')
        raise ValueError(_('Build aborted: project files are damaged or incomplete.') + (' ' + detail if detail else ''))

def sync_used_tags_to_registry(project: Path | str) -> None:
    """Write the registry with the tags the posts use; unchanged, it is not written again (AP-122)."""
    from .config import project_path
    project = project_path(project)
    registry = synced_tag_registry(project)
    if (project / 'tags.json').is_file() and (project / 'tags.json').read_text(encoding='utf-8') == _tag_registry_text(project, registry):
        return
    write_tag_registry(project, registry)

def synced_tag_registry(project: Path | str, also: Any = (), posts: Any = None) -> list[dict[str, Any]]:
    """The registry with each tag the posts use and it lacks, in memory: a deletion, rename or merge plans with it and
    writes tags.json in its one commit - a preview or a refused change wrote it before (AP-122). also: the tags of a
    post still to be saved, so its save can measure the registry it will leave (T-04, D-03); a save gives no posts,
    the registry holds theirs already (it is brought up to date with every save)."""
    from .config import project_path
    from .content import load_posts
    project = project_path(project)
    registry = read_tag_registry(project)
    by_name = {taxonomy_name_key(item.get('name')): item for item in registry}
    used_slugs = {str(item.get('slug')) for item in registry}
    for tags in [*(post.get('tags', []) for post in (load_posts(project) if posts is None else posts)), also]:
        for raw_tag in tags:
            name = str(raw_tag or '').strip()
            key = taxonomy_name_key(name)
            if not name or key in by_name:
                continue
            slug = _unique_taxonomy_slug(name, used_slugs)
            item = {'name': name, 'slug': slug, 'description': ''}
            registry.append(item)
            by_name[key] = item
    return registry

def _list_tags_from_posts(project: Path | str, posts: list[dict[str, Any]]) -> list[dict[str, Any]]:
    from .config import project_path
    project = project_path(project)
    registry = read_tag_registry(project)
    by_name = {taxonomy_name_key(item.get('name')): dict(item) for item in registry}
    counts: dict[str, int] = {}
    used_slugs = {str(item.get('slug')) for item in registry}
    for post in posts:
        seen_post: set[str] = set()
        for raw_tag in post.get('tags', []):
            name = str(raw_tag or '').strip()
            key = taxonomy_name_key(name)
            if not name or key in seen_post:
                continue
            seen_post.add(key)
            counts[key] = counts.get(key, 0) + 1
            if key not in by_name:
                slug = _unique_taxonomy_slug(name, used_slugs)
                by_name[key] = {'name': name, 'slug': slug, 'description': ''}
    result = []
    for key, item in by_name.items():
        out = dict(item)
        out['count'] = counts.get(key, 0)
        result.append(out)
    result.sort(key=lambda item: alphabet_key(item.get('name')))
    return result

def list_tags(project: Path | str, public_only: bool=False) -> list[dict[str, Any]]:
    from .config import project_path
    from .content import load_posts, public_posts
    project = project_path(project)
    posts = load_posts(project)
    if public_only:
        posts = public_posts(posts)
    return _list_tags_from_posts(project, posts)

@_synchronized
def save_tag(project: Path | str, data: dict[str, Any]) -> list[dict[str, Any]]:
    from .archive_io import require_portable_slug
    from .config import project_path, read_site_config
    from .content import parse_tags
    from .routing import _tag_page_moves
    from .domain import join_tag_values, reject_tag_line_breaks, require_mapping, require_string_field, slugify
    from .i18n import _
    from .locking import _build_process_lock
    from .persistence import _commit_taxonomy_operation, _recover_project_transactions
    data = require_mapping(data, _('Tag data'))
    project = project_path(project)
    name = reject_tag_line_breaks(require_string_field(data, 'name', _('Tag name'), allow_empty=False, max_length=120))
    description = require_string_field(data, 'description', _('Tag description'), default='', max_length=20000)
    original_raw = require_string_field(data, 'original_slug', _('Original tag slug'), default='', max_length=160)
    original_slug = tag_slug_ref(original_raw) if original_raw else ''
    editing = bool(original_raw)
    raw_slug = require_string_field(data, 'slug', _('Tag slug'), default='', max_length=160)
    explicit_slug = bool(raw_slug.strip())
    with _build_process_lock(project):
        _recover_project_transactions(project)
        registry = synced_tag_registry(project)  # planned in memory, written in the one commit: refused, nothing is written (AP-122)
        old_item = next((item for item in registry if item.get('slug') == original_slug), None) if editing else None
        if editing and (not old_item):
            raise ValueError(_('Tag not found.'))
        if editing and str(data.get('original_name') or '').strip():  # the dialog was opened for this tag, not for one made since under its slug (AP-134)
            from .taxonomy_delete import _same_tags
            _same_tags(project, {original_slug: data.get('original_name')})
        old_name_key = taxonomy_name_key(old_item.get('name')) if old_item else ''
        name_key = taxonomy_name_key(name)
        duplicate_name = next((item for item in registry if taxonomy_name_key(item.get('name')) == name_key and item is not old_item), None)
        if duplicate_name:
            raise ValueError(_('A tag with this name already exists.'))
        # Typed, a slug Windows cannot hold is refused; made of the name, it gets one it can (W-01).
        requested_slug = require_portable_slug(_typed_tag_slug(raw_slug, [old_item]), _('Tag slug')) if explicit_slug else portable_tag_slug(name)
        slug_conflict = next((item for item in registry if item.get('slug') == requested_slug and item is not old_item), None)
        if slug_conflict:
            if explicit_slug or editing:
                raise ValueError(_('A tag with this slug already exists.'))
            requested_slug = _unique_taxonomy_slug(requested_slug, {str(item.get('slug')) for item in registry})
        if not old_item:
            registry.append({'name': name, 'slug': requested_slug, 'description': description})
            write_tag_registry(project, registry)
            return list_tags(project)

        def rename(meta: dict[str, Any], _post_slug: str) -> None:
            values = parse_tags(meta.get('tags', ''))
            if name == old_item.get('name') or not any(taxonomy_name_key(value) == old_name_key for value in values):
                return  # only its description or slug changed, or a post without the tag: untouched (AP-90, AP-93)
            out: list[str] = []
            for value in values:
                candidate = name if taxonomy_name_key(value) == old_name_key else value
                # Only the renamed tag goes in once: Bahn and bahn of another tag stayed two before (AP-93).
                if taxonomy_name_key(candidate) != name_key or not any(taxonomy_name_key(item) == name_key for item in out):
                    out.append(candidate)
            meta['tags'] = join_tag_values(out)
        # Posts, also those in the trash (N8-8), registry and menu links in one journal commit (D2, D4).
        files, _touched = _planned_post_taxonomy_rewrites(project, rename, include_trashed=True)
        registry[registry.index(old_item)] = {**old_item, 'name': name, 'slug': requested_slug, 'description': description}  # further fields stay (PB-7)
        from .site_build import refuse_tag_change_collisions
        refuse_tag_change_collisions(project, registry, lambda post: [name if taxonomy_name_key(value) == old_name_key else value for value in post.get('tags', [])])
        files['tags.json'] = _tag_registry_text(project, registry)
        config = site_rows_shown(project, read_site_config(project))
        files.update(_site_file_for_taxonomy(project, config, _tag_page_moves(config, {str(old_item.get('slug')): requested_slug})))
        _commit_taxonomy_operation(project, files)
        return list_tags(project)

@_synchronized
def merge_tags(project: Path | str, source_slugs: list[str], target_name: str, target_slug: str='', source_names: Any=None) -> list[dict[str, Any]]:
    from .archive_io import require_portable_slug
    from .config import project_path, read_site_config
    from .routing import _tag_page_moves
    from .domain import slugify
    from .i18n import _
    from .locking import _build_process_lock
    from .content import parse_tags
    from .domain import join_tag_values, reject_tag_line_breaks
    from .persistence import _commit_taxonomy_operation, _recover_project_transactions
    project = project_path(project)
    source_slugs = source_slugs if isinstance(source_slugs, list) else []
    wanted_slugs = {tag_slug_ref(value) for value in source_slugs if str(value or '').strip()}
    target = reject_tag_line_breaks(str(target_name or '').strip())
    if not target:
        raise ValueError(_('The target tag needs a name.'))
    explicit_slug = bool(str(target_slug or '').strip())
    with _build_process_lock(project):
        _recover_project_transactions(project)
        registry = synced_tag_registry(project)  # planned in memory, written in the one commit: refused, nothing is written (AP-122)
        if isinstance(source_names, dict):  # the tags the dialog showed (AP-134)
            from .taxonomy_delete import _same_tags
            _same_tags(project, source_names)
        sources = [item for item in registry if item.get('slug') in wanted_slugs]
        if len(sources) < 2:
            raise ValueError(_('Select at least two existing tags to merge.'))
        target_key = taxonomy_name_key(target)
        existing_target = next((item for item in registry if taxonomy_name_key(item.get('name')) == target_key), None)
        if explicit_slug:
            requested_slug = require_portable_slug(_typed_tag_slug(target_slug, [existing_target, *sources]), _('Tag slug'))
        else:
            requested_slug = tag_slug_ref(existing_target.get('slug')) if existing_target and str(existing_target.get('slug') or '').strip() else portable_tag_slug(target)
        collision = next((item for item in registry if item.get('slug') == requested_slug and item is not existing_target and (item not in sources)), None)
        if collision:
            if explicit_slug:
                raise ValueError(_('A tag with this slug already exists.'))
            requested_slug = _unique_taxonomy_slug(requested_slug, {str(item.get('slug')) for item in registry if item not in sources})
        source_keys = {taxonomy_name_key(item.get('name')): str(item.get('slug')) for item in sources}

        def merge(values: list[str]) -> list[str]:
            if not any(taxonomy_name_key(value) in source_keys for value in values):
                return list(values)  # a post without the tags merged stays as it is (AP-93)
            out: list[str] = []
            for value in values:
                candidate = target if taxonomy_name_key(value) in source_keys else value
                if taxonomy_name_key(candidate) != target_key or not any(taxonomy_name_key(item) == target_key for item in out):
                    out.append(candidate)
            return out

        def update(meta: dict[str, Any], _post_slug: str) -> None:
            meta['tags'] = join_tag_values(merge(parse_tags(meta.get('tags', ''))))
        retained = [item for item in registry if item not in sources]
        description = str((existing_target or sources[0]).get('description') or '')
        target_item = {**{key: value for key, value in (existing_target or sources[0]).items() if key != 'count'}, 'name': target, 'slug': requested_slug, 'description': description}
        retained = [item for item in retained if taxonomy_name_key(item.get('name')) != target_key]
        retained.append(target_item)
        from .site_build import refuse_tag_change_collisions
        refuse_tag_change_collisions(project, retained, lambda post: merge(list(post.get('tags', []))))
        # Posts, also those in the trash (N8-8), the registry and the menu links go through one journal commit (WGP-01): all of it or
        # nothing. The tags merged are gone for good, as deleted ones (24.11.2026).
        files, _touched = _planned_post_taxonomy_rewrites(project, update, include_trashed=True, places=lambda _post_slug, _raw: {'once': target})  # Neu once, also where it stood (AP-116)
        files['tags.json'] = _tag_registry_text(project, retained)
        config = site_rows_shown(project, read_site_config(project))
        files.update(_site_file_for_taxonomy(project, config, _tag_page_moves(config, {str(item.get('slug')): requested_slug for item in sources})))
        _commit_taxonomy_operation(project, files)
        return list_tags(project)

