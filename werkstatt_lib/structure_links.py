# SPDX-License-Identifier: AGPL-3.0-only
# Werkstatt – © 2026 Jools – https://kjojo.de
# GNU AGPL v3 with additional terms under section 7, see LICENSE
"""Addresses that move, and the links that follow them (V102-01).

The structure of the website (the address of posts, the folders of categories,
tags, archive and search, the word of further pages), the name of a category
or the slug of a tag can give pages other addresses. The menus follow on their
own. The links Werkstatt writes onto a page from what people typed - the text
of posts and pages, the caption of a featured image, the canonical address,
the footer text and the text, about and HTML widgets - follow only when asked:
the texts belong to the person who wrote them (moved_links). Links in the own
HTML of head and body are named, not changed.

A link follows what it led to (WS-103-01..03): the addresses before and after
the change come from the same table the build writes its pages by
(site_routes), each with what stands there - a post, a page, the archive and
its second page, a category page. Where that has another address after the
change, the link gets it; an address that belongs to something that stays
keeps its links, also in a folder that moved (the page /blog/ beside posts
under /blog/). The list of all posts is the start page where the website has
no post index of its own. A post not yet online takes its links along only
where its address was and is nobody else's (N01). A link relative to its page
is read from where that page was; it is written anew, relative again, only
where it would lead elsewhere afterwards.
"""
from __future__ import annotations

import copy
import re
from pathlib import Path
from typing import Any

from .locking import _synchronized

UNCHANGED = object()


def _shown(posts: list[dict[str, Any]], pages: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    from .content import is_public_post, public_pages
    return [post for post in posts if is_public_post(post)], public_pages(pages)


def _contents(project: Path) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    from .content import load_pages, load_posts
    try:
        return load_posts(project), load_pages(project)
    except Exception:
        return [], []


def structure_moves(project: Path | str, old_config: dict[str, Any], new_config: dict[str, Any], before: Any = None, after: Any = None) -> dict[str, Any]:
    """What a change moves: ``paths`` maps each address that belonged to something to its new address, None where
    it is gone; ``old`` holds every address the website had. ``before`` and ``after`` are the posts and pages
    before and after the change, where it brought others (an import); else both are the posts and pages there."""
    from .config import project_path
    from .content import is_public_post, normalize_public_url
    from .routing import post_url
    from .site_routes import HOME_LISTS, address_table, new_place
    from .taxonomy import config_with_tag_registry
    project = project_path(project)
    now = _contents(project)
    old_posts, old_pages = before or now
    new_posts, new_pages = after or now
    old_config, new_config = config_with_tag_registry(old_config, project), config_with_tag_registry(new_config, project)
    old = address_table(old_config, *_shown(old_posts, old_pages))
    new = address_table(new_config, *_shown(new_posts, new_pages))
    paths: dict[str, str | None] = {}
    for key, address in old.items():
        if key == HOME_LISTS:
            continue
        place = new_place(key, new)
        if place != address:
            paths[address] = place
    taken_old, taken_new = set(old.values()), set(new.values())
    later = {str(post.get('slug') or ''): post for post in new_posts}
    for post in old_posts:
        # A post off the website takes no address the website shows, before or after (N01).
        if is_public_post(post) or str(post.get('slug') or '') not in later:
            continue
        old_url = normalize_public_url(post_url(old_config, post))
        new_url = normalize_public_url(post_url(new_config, later[str(post.get('slug') or '')]))
        if old_url != new_url and old_url not in taken_old and new_url not in taken_new:
            paths[old_url] = new_url
    return {'paths': paths, 'old': taken_old, 'new': taken_new, 'folders': _folder_moves(old_config, new_config)}


def _folder_moves(old_config: dict[str, Any], new_config: dict[str, Any]) -> dict[str, Any]:
    """The folders of the features and of the posts that move, and the word of further pages: how an address that
    belongs to nothing yet - the second page of a list with one, the page of a tag a planned post brings - follows
    its folder, as the menus always did (WS-102-01)."""
    from .config import yes
    from .content import normalize_public_url
    from .routing import archive_url, category_index_url, pagination_slug, post_index_url, post_section_slug, search_url, tag_index_url
    exact: dict[str, str | None] = {}
    prefixes: list[tuple[str, str | None]] = []
    old_mode = str(old_config.get('post_url_mode') or 'root')
    new_mode = str(new_config.get('post_url_mode') or 'root')
    old_section: str | None = None
    if old_mode == 'section':
        old_prefix = old_section = normalize_public_url(f'/{post_section_slug(old_config)}/')
        if new_mode == 'section':
            new_prefix = normalize_public_url(f'/{post_section_slug(new_config)}/')
            if old_prefix != new_prefix:
                prefixes.append((old_prefix, new_prefix))
        else:
            prefixes.append((old_prefix, None))
        if yes(old_config.get('post_index_enabled')):
            exact[old_prefix] = post_index_url(new_config) if new_mode == 'section' and yes(new_config.get('post_index_enabled')) else '/'
    feature_specs = [('category_enabled', category_index_url), ('tags_enabled', tag_index_url), ('archive_enabled', archive_url), ('search_enabled', search_url)]
    # The post section may share its folder with the archive, tags, categories
    # or search; addresses there belong to that feature, not to the section.
    old_feature_paths = [normalize_public_url(url_fn(old_config)) for enabled_key, url_fn in feature_specs if yes(old_config.get(enabled_key))]
    for enabled_key, url_fn in feature_specs:
        if not yes(old_config.get(enabled_key)):
            continue
        old_prefix = normalize_public_url(url_fn(old_config))
        if yes(new_config.get(enabled_key)):
            new_prefix = normalize_public_url(url_fn(new_config))
            if old_prefix != new_prefix:
                prefixes.append((old_prefix, new_prefix))
        else:
            prefixes.append((old_prefix, None))
    # Lists that have further pages: the home page, the post index, the archive, category and tag pages (WS-102-01).
    listing = ['/'] + ([normalize_public_url(post_index_url(old_config))] if old_mode == 'section' and yes(old_config.get('post_index_enabled')) else [])
    listing += [normalize_public_url(archive_url(old_config))] if yes(old_config.get('archive_enabled')) else []
    below = [normalize_public_url(url_fn(old_config)) for key, url_fn in (('category_enabled', category_index_url), ('tags_enabled', tag_index_url)) if yes(old_config.get(key))]
    return {'exact': exact, 'prefixes': prefixes, 'old_section': old_section, 'old_feature_paths': old_feature_paths,
            'pages': (pagination_slug(old_config), pagination_slug(new_config)), 'listing': listing, 'below': below}


def _moved_by_prefix(path: str, moves: dict[str, Any]) -> Any:
    """The new place of ``path`` by its exact address or the folder it lies in; UNCHANGED, or None where it goes."""
    from .content import normalize_public_url
    if path in moves['exact']:
        return moves['exact'][path]
    for old_prefix, new_prefix in moves['prefixes']:
        if old_prefix == moves['old_section'] and any(path.startswith(owned) for owned in moves['old_feature_paths']):
            continue
        if any(owned != old_prefix and owned.startswith(old_prefix) and path.startswith(owned) for owned in moves['old_feature_paths']):
            continue  # a feature further down owns it: a search at /themen/wald/suche/ is no tag page (AP-135)
        if path == old_prefix or path.startswith(old_prefix):
            return None if new_prefix is None else normalize_public_url(new_prefix + path[len(old_prefix):])
    return UNCHANGED


def _folder_path(path: str, moves: dict[str, Any]) -> Any:
    """The new address of ``path`` by its folder: a string, None where its page goes away, or UNCHANGED. A further
    page of a list follows its list and the new word of further pages (WS-102-01)."""
    from .content import normalize_public_url
    old_word, new_word = moves['pages']
    found = re.fullmatch('(.*/)' + re.escape(old_word) + '/([0-9]+)/', path) if old_word != new_word and path not in moves['exact'] else None
    if found and (found.group(1) in moves['listing'] or any(found.group(1).startswith(folder) and found.group(1) != folder for folder in moves['below'])):
        base = _moved_by_prefix(found.group(1), moves)
        if base is None:
            return None
        return normalize_public_url(f"{found.group(1) if base is UNCHANGED else base}{new_word}/{found.group(2)}/")
    return _moved_by_prefix(path, moves)


def moved_structure_path(path: str, moves: dict[str, Any]) -> Any:
    """The new address of ``path`` after the change ``moves`` describes: a string, None where its page goes away,
    or UNCHANGED. An address that belongs to something follows it, or stays with it (WS-103-01, WS-103-02); one
    that belongs to nothing yet follows its folder, unless its new address belongs to something else."""
    if path in moves['paths']:
        return moves['paths'][path]
    if path in moves['old']:
        return UNCHANGED
    place = _folder_path(path, moves['folders'])
    return UNCHANGED if isinstance(place, str) and place in moves['new'] else place


def migrate_structure_menu_links(project: Path | str, old_config: dict[str, Any], new_config: dict[str, Any]) -> bool:
    """Keep explicit menu targets valid when generated structure URLs change.

    Known post routes are mapped exactly across URL modes, each only by the post
    that owns its address (N01). Generated collection namespaces are rewritten
    by prefix, including pagination/detail links, and further pages follow the
    word of further pages (WS-102-01). When a feature is disabled, its now-dead
    internal menu links are removed. External domains remain untouched; query
    strings and fragments are preserved."""
    from .routing import _internal_menu_url_parts, _menu_url_with_path
    moves = structure_moves(project, old_config, new_config)
    changed = False
    for menu_key in ('menu', 'footer_menu', 'widget_menu'):
        items = new_config.get(menu_key)
        if not isinstance(items, list):
            continue
        old_items = old_config.get(menu_key)
        old_urls = {str(item.get('url') or '').strip() for item in (old_items if isinstance(old_items, list) else []) if isinstance(item, dict)}
        kept: list[Any] = []
        for item in items:
            raw_item_url = str(item.get('url') or '').strip() if isinstance(item, dict) else ''
            saved = raw_item_url in old_urls
            parts = _internal_menu_url_parts(old_config, raw_item_url) if raw_item_url else None
            replacement = moved_structure_path(parts[0], moves) if parts else UNCHANGED
            if not saved and not (isinstance(replacement, str) and parts[0] not in moves['new']):
                # A row added with this save keeps its address, unless that address leads nowhere afterwards and has
                # a new place: the choice of targets offers the addresses saved (W107-04). It is never removed.
                replacement = UNCHANGED
            if replacement is UNCHANGED:
                kept.append(item)
                continue
            changed = True
            if replacement is None:
                continue
            updated = copy.deepcopy(item)
            updated['url'] = _menu_url_with_path(item.get('url'), parts[1], parts[2], replacement, parts[3])
            kept.append(updated)
        new_config[menu_key] = kept
    return changed


def _link_follower(config: dict[str, Any], moved: Any) -> Any:
    """change(address) for the texts: the address a link written from the root or with the address of the website
    gets, where ``moved(path)`` gives its path a new place; None to leave it."""
    from .routing import _internal_menu_url_parts, _menu_url_with_path

    def change(address: str) -> str | None:
        if not (address.startswith('/') and not address.startswith('//')) and not re.match('[A-Za-z][A-Za-z0-9+.-]*://', address):
            return None  # relative to its page: read from where that page was (moved_links.relative_moves)
        parts = _internal_menu_url_parts(config, address)
        new = moved(parts[0]) if parts else None
        if not isinstance(new, str) or new == parts[0]:
            return None
        return _menu_url_with_path(address, parts[1], parts[2], new, parts[3])
    return change


def links_to_moved(project: Path, config: dict[str, Any], moved: Any, relative: Any = None, skip: Any = (), site: Any = True) -> dict[str, Any] | None:
    """What the texts still link to where ``moved(path)`` gives an address a new place: the summary of moved_links
    with the pairs (old address, new address), the relative references of each entry (``relative``, see
    moved_links.relative_moves) and the entries and settings left out (``skip``, ``site``: what an import brought) to
    hand back to /api/move-links; None when nothing links there."""
    from .config import read_site_config
    from .moved_links import _moved_entries, _moved_summary, addresses_in_texts, own_html_links
    change = _link_follower(config, moved)
    skip = {tuple(row) for row in skip}
    pairs: dict[str, str] = {}
    for address in addresses_in_texts(project, skip=skip, site=site):
        new = change(address)
        if new:
            pairs[address] = new
    relative = {key: refs for key, refs in (relative or {}).items() if refs and key not in skip}
    if not pairs and not relative:
        return None
    found = _moved_entries(project, '', '', pairs, relative=relative, skip=skip, site=site)
    own = own_html_links(read_site_config(project), pairs.get, site) if site else 0
    if not found and not own:
        return None
    first = next(iter(pairs.items()), None) or next(iter(next(iter(relative.values())).items()))
    return {**_moved_summary(found, first[0], first[1]), 'old': first[0], 'new': first[1], 'pairs': [[old, new] for old, new in pairs.items()],
            'relative': [[kind, slug, old, new] for (kind, slug), refs in relative.items() for old, new in refs.items()],
            'skip': [list(row) for row in sorted(skip)], 'site': site if site is True or site is False else list(site), 'own_html_links': own}


def _was_there(project: Path, addresses: set[str]) -> Any:
    """Whether a path led somewhere before the change: one of ``addresses``, or a file of static/ (images,
    downloads), which no change of the structure moves."""
    static = project / 'static'

    def there(path: str) -> bool:
        if path in addresses:
            return True
        try:
            return (static / path.lstrip('/')).is_file() and static.resolve() in (static / path.lstrip('/')).resolve().parents
        except (OSError, ValueError):
            return False
    return there


def links_to_old_structure(project: Path, old_config: dict[str, Any], new_config: dict[str, Any], before: Any = None, after: Any = None,
                           skip: Any = (), site: Any = True) -> dict[str, Any] | None:
    """What the texts still link to after the structure changed (see links_to_moved)."""
    from .moved_links import relative_moves
    moves = structure_moves(project, old_config, new_config, before, after)
    back = {new: old for old, new in moves['paths'].items() if new}
    relative = relative_moves(project, lambda path: moved_structure_path(path, moves), back.get, _was_there(project, moves['old']), skip=skip)
    return links_to_moved(project, old_config, lambda path: moved_structure_path(path, moves), relative, skip, site)


def links_to_moved_pages(project: Path, config: dict[str, Any], moves: dict[str, str], was_there: Any = None) -> dict[str, Any] | None:
    """What the texts still link to after a category or tag got another address (``moves``, as the menus follow
    them: the page and the pages below it, and in the structure by category the posts in it). ``was_there`` tells
    the addresses there were before, for references relative to their page."""
    from .content import normalize_public_url
    from .moved_links import relative_moves
    from .taxonomy import owned_paths
    ordered = sorted(((normalize_public_url(old), normalize_public_url(new)) for old, new in moves.items()), key=lambda pair: -len(pair[0]))
    owned = owned_paths(project, config)

    def moved(path: str) -> Any:
        for old, new in ordered:
            if path == old or (old.endswith('/') and path.startswith(old) and not any(o != old and o.startswith(old) and path.startswith(o) for o in owned)):
                return normalize_public_url(new + path[len(old):])
        return None
    back = {new: old for old, new in ordered}
    relative = relative_moves(project, lambda path: moved(path) or UNCHANGED, back.get, was_there) if was_there else None
    return links_to_moved(project, config, moved, relative)


def _quietly(find: Any) -> Any:
    """What ``find`` gives, or None: whatever goes wrong while looking must not undo what was saved."""
    try:
        return find()
    except Exception:
        return None


@_synchronized
def save_site_offering_links(project: Path | str, data: Any) -> dict[str, Any] | None:
    """Save the settings form (config.save_site_form) and say which texts still link to addresses the
    structure moved. The settings are written first; the note is left out where looking fails."""
    from .config import project_path, read_site_config, save_site_form
    project = project_path(project)
    before = _quietly(lambda: read_site_config(project))
    save_site_form(project, data)
    return _quietly(lambda: links_to_old_structure(project, before, read_site_config(project))) if before else None


@_synchronized
def reset_offering_links(project: Path | str, mode: str) -> dict[str, Any]:
    """Reset a part of the project (application.reset_project) and, where the reset gave the structure its
    first addresses again, say which texts still link to the addresses it had. The interface builds the
    website again once the links are moved (WS-102-04)."""
    from .application import reset_project
    from .config import project_path, read_site_config
    project = project_path(project)
    before = _quietly(lambda: read_site_config(project))
    result = reset_project(project, mode)
    if before is not None and mode in ('structure', 'settings'):
        result = {**result, 'moved_links': _quietly(lambda: links_to_old_structure(project, before, read_site_config(project)))}
    return result


# The part of a project import each text of the settings with links comes with (import_project: the keys of
# the settings, of menus and widgets, of the own HTML).
_IMPORT_PART = {'footer_text': 'settings', 'widgets': 'menus_widgets', 'custom_head_html': 'custom_html', 'custom_body_html': 'custom_html'}


def _entry_marks(posts: list[dict[str, Any]], pages: list[dict[str, Any]]) -> dict[tuple[str, str], Any]:
    """Each post and page by (kind, slug) with what says whether it changed: its fields with links and its time."""
    return {(kind, str(row.get('slug') or '')): tuple(row.get(field) for field in ('body', 'featured_image_caption', 'canonical', 'modified', 'date', 'title'))
            for kind, rows in (('posts', posts), ('pages', pages)) for row in rows}


@_synchronized
def import_offering_links(project: Path | str, apply: Any, *args: Any, **kwargs: Any) -> dict[str, Any]:
    """Apply an import (``apply``, application.apply_import) and, where it brought another structure along,
    say which texts still link to the addresses it had (A10). Only what was there before the import is looked at:
    an imported post or page, and settings texts the import brought, are written for the new structure already,
    and read by the old one they led elsewhere (T02)."""
    from .config import project_path, read_site_config
    from .import_project import project_options_clean
    from .moved_links import site_spots
    project = project_path(project)
    before = _quietly(lambda: read_site_config(project))
    contents = _contents(project)
    result = apply(project, *args, **kwargs)
    if before is None or not isinstance(result, dict):
        return result

    def offer() -> dict[str, Any] | None:
        after = read_site_config(project)
        now = _contents(project)
        marks = _entry_marks(*contents)
        skip = [key for key, mark in _entry_marks(*now).items() if marks.get(key, UNCHANGED) != mark]
        # Each text of the settings by itself: one the import brought stays, the others take part (WS-104-02). It
        # came with the import when its part was chosen - the same words in both projects can lead elsewhere in
        # each (WS-105-01) - or when it is no longer as it was.
        chosen = project_options_clean(kwargs['project_options'] if 'project_options' in kwargs else (args[3] if len(args) > 3 else None))
        had = set(site_spots(before).values())
        kept = [spot for spot, what in site_spots(after).items() if what in had and not chosen[_IMPORT_PART[spot.partition(':')[0]]]]
        return links_to_old_structure(project, before, after, contents, now, skip, kept)
    return {**result, 'moved_links': _quietly(offer)}


@_synchronized
def taxonomy_offering_links(project: Path | str, change: Any, *args: Any) -> tuple[Any, dict[str, Any] | None]:
    """Rename or merge categories or tags (``change``, a function of taxonomy) and say which texts still link to
    the pages that moved: the very addresses the menus followed, noted by the change itself (A8, A9)."""
    from .config import project_path, read_site_config
    from .taxonomy import PAGE_MOVES
    from .site_routes import address_table
    from .taxonomy import config_with_tag_registry
    project = project_path(project)
    config = _quietly(lambda: read_site_config(project))
    # The addresses there were before, for references relative to their page.
    there = _quietly(lambda: _was_there(project, set(address_table(config_with_tag_registry(config, project), *_shown(*_contents(project))).values())))
    token = PAGE_MOVES.set([])
    try:
        result = change(project, *args)
        noted = PAGE_MOVES.get() or []
    finally:
        PAGE_MOVES.reset(token)
    moves = {old: new for moved in noted for old, new in moved.items()}
    return result, (_quietly(lambda: links_to_moved_pages(project, config, moves, there)) if moves and config else None)
