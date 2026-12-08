# SPDX-License-Identifier: AGPL-3.0-only
# Werkstatt – © 2026 Jools – https://kjojo.de
# GNU AGPL v3 with additional terms under section 7, see LICENSE
"""Tags and categories deleted for good (24.11.2026): no longer through the trash, all of them in one journal commit or
none, asked first with what goes (delete_preview), and only as it was asked (AP-122, AP-123).

The rule of the confirmation (AP-123 to AP-132). A deletion goes through as it was asked as long as, since the
question, Werkstatt has written none of the files it writes or that tell what goes: the posts it changes (each as a
file - saved meanwhile, even back to the same text, it is another), tags.json (as a file, for tags) and of site.json
the values the deletion changes (menu links taken or moved, the settings of the category). Then it asks again with
what goes now; nothing is deleted before. What it does not promise: it tells the saves Werkstatt itself makes (each
file written anew through os.replace, Linux, Windows and macOS alike), not every change any other program could make
to the files, nor on a file system without real file ids and with coarse times (FAT on a USB stick: a change undone
within two seconds can go unseen); site.json counts by its values, so a menu link added and taken out again
meanwhile, or a change of the title, does not ask again - nothing the question showed is then other than it was."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .locking import _synchronized
from .settings_merge import site_rows_shown
from .config import yes
from .taxonomy import (_category_settings_moved, _planned_post_taxonomy_rewrites, _resolve_category_name, _site_file_for_taxonomy, _tag_registry_text,
                       list_categories, list_tags, owned_paths, synced_tag_registry, tag_slug_ref, taxonomy_name_key)


class DeletionPreviewOutdated(ValueError):
    """What a deletion changes is no longer what its question showed (AP-123): nothing is deleted, the new
    preview (``preview``) asks again."""

    def __init__(self, preview: dict[str, Any]) -> None:
        from .i18n import _
        super().__init__(_('Since the question was asked, the posts or menu links this deletion changes have changed. Nothing was deleted.'))
        self.preview = preview

def _deletion_stamp(project: Path, keys: list[str], records: Any, planned: dict[str, str], taken: list[Any], site: dict[str, str]) -> str:
    """What a deletion writes, as a fingerprint: the question asked with it and the deletion confirmed with it must
    have the same, or another window changed what goes meanwhile (AP-123): the tags or categories themselves as
    they stand - deleted and made anew, or with another description, they are others (AP-126) -, the posts, the
    menu links taken, and of site.json the values the deletion changes - a menu link that follows a post to its
    new address (AP-124), not the title of the website (AP-130)."""
    import hashlib
    try:
        now = json.loads((project / 'site.json').read_text(encoding='utf-8')) if 'site.json' in site else {}
    except (OSError, ValueError):
        now = {}
    after = json.loads(site['site.json']) if 'site.json' in site else {}
    changes = {key: [now.get(key), after.get(key)] for key in sorted(set(now) | set(after)) if now.get(key) != after.get(key)}
    # Each post the deletion writes, as a file: saved meanwhile - the category or tag taken out and put back within the
    # minute, the text the same again -, it is another file, and the question is asked again (AP-132).
    written = {rel: _file_revision(project / rel) for rel in sorted(planned)}
    return hashlib.sha256(json.dumps([keys, records, sorted(planned.items()), written, [row.get('item') for row in taken], changes], ensure_ascii=False, sort_keys=True, default=str).encode('utf-8')).hexdigest()[:32]

def _registry_revision(project: Path) -> list[int]:
    """tags.json as a file, which every change of the registry writes anew (atomically, as a new file): a tag deleted
    and made anew with the same fields, or changed and changed back, leaves the same text but another file. Any
    change of the registry meanwhile asks the question again - rather once too often than a tag made anew deleted
    by an old question (AP-131). Older tags.json files and backups need nothing of their own for it."""
    return _file_revision(project / 'tags.json')

def _file_revision(path: Path) -> list[int]:
    """A file as written: Werkstatt writes each file anew through a new one that replaces it (os.replace), so a save
    gives another file id and change time even with the same text (AP-131, AP-132). It tells the saves Werkstatt
    makes; it is no history of every change any program could make."""
    try:
        stat = path.stat()
    except OSError:
        return []
    return [stat.st_ino, stat.st_mtime_ns, stat.st_ctime_ns, stat.st_size]

def _planned_site(project: Path, config: dict[str, Any], moves: dict[str, str], taken: list[Any], changed: bool = False) -> tuple[dict[str, str], list[str]]:
    """site.json as the deletion writes it, and the menu links that get a new address with it (AP-124)."""
    import copy
    before = {key: copy.deepcopy(config.get(key)) for key in ('menu', 'footer_menu', 'widget_menu')}
    site = _site_file_for_taxonomy(project, config, moves, changed=bool(taken) or changed)
    moved = [str(new.get('label') or new.get('url') or '') for key, rows in before.items() for old, new in zip(rows if isinstance(rows, list) else [], config.get(key) or [])
             if isinstance(old, dict) and isinstance(new, dict) and old.get('url') != new.get('url')]
    return site, moved

@_synchronized
def delete_tags(project: Path | str, slugs: list[str], *, plan_only: bool=False, stamp: Any=None) -> Any:
    """Delete tags for good, in one journal commit: from the registry, from each post that has them - in the
    trash too, named by its trash file: restored, it does not bring them back (B-3) - and the menu links to
    their pages (NT-Z1). Only the tag lines of those posts change; a head Werkstatt cannot change keeping all
    else refuses the whole deletion, naming the file, and nothing is written. Tags no longer go into the trash:
    putting them back in place after renames, merges and other tags taken out meanwhile was more than it was
    worth (24.11.2026). ``plan_only``: write nothing, say what would change (delete_preview)."""
    from .config import project_path, read_site_config
    from .content import parse_tags
    from .domain import join_tag_values
    from .i18n import _
    from .locking import _build_process_lock
    from .persistence import _commit_taxonomy_operation, _recover_project_transactions
    from .routing import _take_menu_paths, tag_base_slug
    project = project_path(project)
    with _build_process_lock(project):
        _recover_project_transactions(project)
        registry = synced_tag_registry(project)  # planned in memory, written in the one commit: refused, nothing is written (AP-122)
        wanted = list(dict.fromkeys(tag_slug_ref(slug) for slug in (slugs if isinstance(slugs, list) else []) if str(slug or '').strip()))
        tags = [next((item for item in registry if item['slug'] == slug), None) for slug in wanted]
        if not tags or None in tags:
            raise ValueError(_('Tag not found.'))
        names = {taxonomy_name_key(tag.get('name')) for tag in tags if tag}
        holders: list[str] = []

        def remove(meta: dict[str, Any], post_slug: str) -> None:
            values = parse_tags(meta.get('tags', ''))
            kept = [value for value in values if taxonomy_name_key(value) not in names]
            holders.extend([post_slug] if len(kept) != len(values) else [])
            meta['tags'] = join_tag_values(kept)
        planned, _touched = _planned_post_taxonomy_rewrites(project, remove, include_trashed=True)
        config = site_rows_shown(project, read_site_config(project))
        # Only where tag pages are made does a menu link lead to one: else /themen/klee/ may be a post (AP-127).
        taken = _take_menu_paths(config, [f'/{tag_base_slug(config)}/{slug}/' for slug in wanted], owned_paths(project, config)) if yes(config.get('tags_enabled')) else []
        site, moved = _planned_site(project, config, {}, taken)
        records = [index_record for slug in wanted for index_record in enumerate(registry) if index_record[1]['slug'] == slug]  # the tag itself, and where it stands (AP-126)
        records.append(_registry_revision(project))  # and the registry as written: changed and changed back, deleted and made anew, it is another (AP-131)
        now = _deletion_stamp(project, wanted, records, planned, taken, site)
        if plan_only:
            return holders, taken, moved, now
        if stamp is not None and stamp != now:
            raise DeletionPreviewOutdated(_delete_preview_of(project, holders, taken, moved, now))
        files = {'tags.json': _tag_registry_text(project, [item for item in registry if item['slug'] not in wanted])}
        files.update(planned)
        files.update(site)
        _commit_taxonomy_operation(project, files)
        return list_tags(project)

def delete_tag(project: Path | str, slug: str) -> list[dict[str, Any]]:
    return delete_tags(project, [slug])

@_synchronized
def delete_categories(project: Path | str, names: list[str], *, plan_only: bool=False, stamp: Any=None) -> Any:
    """Delete categories for good, in one journal commit: their posts (in the trash too, B-3) are left without
    one, their menu links go, and links to their posts follow them where addresses go by category (NT-Z1). As
    with tags, only the category lines change, or nothing (delete_tags)."""
    from .config import project_path, read_site_config
    from .content import _refuse_category_change_collisions, load_posts
    from .i18n import _
    from .locking import _build_process_lock
    from .persistence import _commit_taxonomy_operation, _recover_project_transactions
    from .routing import _take_menu_paths, category_url, post_url
    project = project_path(project)
    with _build_process_lock(project):
        _recover_project_transactions(project)
        resolved = list(dict.fromkeys(_resolve_category_name(project, name=str(name or '')) for name in (names if isinstance(names, list) else []) if str(name or '').strip()))
        keys = {taxonomy_name_key(name) for name in resolved}
        affected = [post for post in load_posts(project) if taxonomy_name_key(post.get('category')) in keys]
        if not resolved or any(not any(taxonomy_name_key(post.get('category')) == key for post in affected) for key in keys):
            raise ValueError(_('Category not found.'))
        _refuse_category_change_collisions(project, '', old_keys=keys)
        config = site_rows_shown(project, read_site_config(project))
        taken = _take_menu_paths(config, [category_url(config, name) for name in resolved], owned_paths(project, config)) if yes(config.get('category_enabled')) else []  # (AP-127, AP-135)
        records = {setting: {key: (config.get(setting) or {}).get(key) for key in sorted(keys)} for setting in ('category_sort', 'category_descriptions', 'category_hide_home', 'category_hide_feed')}  # (AP-126)
        settings_gone = _category_settings_moved(config, keys, '', keep=False)  # its order, description and hiding go with it (AP-128)
        moves = {post_url(config, post): post_url(config, {**post, 'category': ''}) for post in affected}
        holders: list[str] = []

        def clear_category(meta: dict[str, Any], post_slug: str) -> None:
            if taxonomy_name_key(meta.get('category')) in keys:
                meta['category'] = ''
                holders.append(post_slug)
        planned, _touched = _planned_post_taxonomy_rewrites(project, clear_category, include_trashed=True)
        site, moved = _planned_site(project, config, {old: new for old, new in moves.items() if old != new}, taken, settings_gone)
        now = _deletion_stamp(project, sorted(keys), records, planned, taken, site)
        if plan_only:
            return holders, taken, moved, now
        if stamp is not None and stamp != now:
            raise DeletionPreviewOutdated(_delete_preview_of(project, holders, taken, moved, now))
        files = dict(planned)
        files.update(site)
        _commit_taxonomy_operation(project, files)
        return list_categories(project)

def delete_category(project: Path | str, slug: str='', name: str='') -> list[dict[str, Any]]:
    return delete_categories(project, [name or _resolve_category_name(project, slug=slug)])

def delete_as_asked(project: Path | str, kind: str, keys: list[str], stamp: Any) -> dict[str, Any] | None:
    """Delete the tags or categories ``keys`` as their question showed them (``stamp``); None when done, else the new
    preview to ask with - nothing deleted (AP-123). Without a stamp nothing is deleted: a deletion is confirmed as
    it was asked, through the server too (AP-125)."""
    from .i18n import _
    if not stamp:
        raise ValueError(_('A deletion needs the confirmation of its question. Nothing was deleted.'))
    try:
        (delete_tags if kind == 'tag' else delete_categories)(project, keys, stamp=stamp)
    except DeletionPreviewOutdated as outdated:
        return outdated.preview
    return None

def delete_preview(project: Path | str, kind: str, keys: list[str], names: Any=None) -> dict[str, Any]:
    """What deleting the tags or categories ``keys`` would change, before anything is written: the posts (by
    title; those in the trash counted apart) and the menu links that go - or 'refused', the reason the deletion
    would be refused, naming the file -, 'menu_links_moved', those that get the new address of their post (AP-124),
    and 'stamp', for the confirmation (AP-123). Writes nothing (AP-122)."""
    try:
        if kind == 'tag' and isinstance(names, list):  # the tags the list showed: under a slug now another tag, nothing goes (AP-133)
            _same_tags(project, dict(zip(keys, names)))
        holders, taken, moved, stamp = (delete_tags if kind == 'tag' else delete_categories)(project, keys, plan_only=True)
    except ValueError as exc:
        return {'refused': str(exc), 'posts': [], 'trashed_posts': 0, 'menu_links': [], 'menu_rows': [], 'menu_links_moved': [], 'stamp': ''}
    return _delete_preview_of(project, holders, taken, moved, stamp)

def _same_tags(project: Path | str, shown: dict[Any, Any]) -> None:
    """Refuse where a tag a list or dialog showed (slug: name) is now another one: deleted meanwhile in another window
    and its slug given to a new tag (AP-133, AP-134)."""
    from .i18n import _
    registry = {item['slug']: item for item in synced_tag_registry(project)}
    for slug, name in shown.items():
        now = registry.get(tag_slug_ref(slug))  # as stored: cut to 150, a slug named its neighbour (W-02)
        if str(name or '').strip() and (now is None or taxonomy_name_key(now.get('name')) != taxonomy_name_key(name)):
            raise ValueError(_('The tag “{name}” was changed in another window meanwhile. Nothing was changed. Reload the list and try again.').format(name=str(name).strip()))

def _delete_preview_of(project: Path | str, holders: list[str], taken: list[Any], moved: list[str], stamp: str) -> dict[str, Any]:
    """The preview of a planned deletion; 'stamp' goes back with the confirmation (AP-123)."""
    from .content import load_posts
    titles = {str(post.get('slug')): str(post.get('title') or post.get('slug')) for post in load_posts(project)}
    return {'refused': '', 'posts': [titles.get(slug, slug) for slug in holders if not slug.startswith('trash:')],
            'trashed_posts': sum(1 for slug in holders if slug.startswith('trash:')),
            'menu_links': [str((row.get('item') or {}).get('label') or (row.get('item') or {}).get('url') or '') for row in taken],
            # the rows that go, by list and id: the window that deletes knows them for its own, and a save of a menu it
            # had typed into meanwhile is not refused with a word about another window (ES-19)
            'menu_rows': [[row.get('menu_key'), (row.get('item') or {}).get('werkstatt_row')] for row in taken if isinstance(row.get('item'), dict) and (row.get('item') or {}).get('werkstatt_row')],
            'menu_links_moved': moved, 'stamp': stamp}  # links that follow a post to its new address (AP-124)
