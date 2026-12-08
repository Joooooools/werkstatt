# SPDX-License-Identifier: AGPL-3.0-only
# Werkstatt – © 2026 Jools – https://kjojo.de
# GNU AGPL v3 with additional terms under section 7, see LICENSE
"""Project archive analysis, option mapping, and application."""

from __future__ import annotations


import copy


import json


import re


import zipfile


from pathlib import Path
from typing import Any
from urllib.parse import unquote

from .defaults import DEFAULT_SITE
from .domain import safe_urlparse
from .domain import url_parts

PROJECT_STRUCTURE_KEYS = {'search_noscript_text', 'search_hit_text', 'search_highlight', 'post_url_mode', 'post_section_slug', 'post_section_title', 'post_section_description', 'post_index_enabled', 'category_enabled', 'category_slug', 'category_permalink_fallback', 'show_category', 'tags_enabled', 'tags_slug', 'archive_enabled', 'archive_slug', 'pagination_slug', 'tag_robots', 'category_robots', 'rss_enabled', 'feed_content', 'feed_count', 'title_site_name', 'seo_title_as_is', 'preview_title', 'title_separator', 'search_enabled', 'search_slug', 'search_header_position', 'label_categories', 'label_category', 'label_tags', 'label_tag', 'label_previous_post', 'label_next_post', 'label_related_posts', 'tag_prefix', 'label_count_one', 'label_count'}
PROJECT_MENU_WIDGET_KEYS = {'menu', 'footer_menu_enabled', 'footer_menu', 'widget_menu', 'widgets'}
# Code of someone else's project runs on this website: taken over only when asked, like custom.css.
PROJECT_CUSTOM_HTML_KEYS = {'custom_head_html', 'custom_body_html'}
PROJECT_SETTING_KEYS = set(DEFAULT_SITE) - PROJECT_STRUCTURE_KEYS - PROJECT_MENU_WIDGET_KEYS - PROJECT_CUSTOM_HTML_KEYS
# How whoever works here set up Werkstatt itself: an import that does not name these leaves them alone.
PROJECT_INTERFACE_KEYS = {'studio_language', 'studio_mode', 'zen_font_size', 'zen_width', 'setup_completed', 'starter_language', 'starter_profile'}

def safe_project_import_infos(zf: zipfile.ZipFile) -> list[zipfile.ZipInfo]:
    """Validate a Werkstatt project import. Trash/backups/exports/public stay excluded."""
    from .archives import _safe_local_theme_member, _safe_static_media_member
    from .i18n import _
    from .import_storage import archive_member_path
    infos: list[zipfile.ZipInfo] = []
    allowed_exact = {'manifest.json', 'site.json', 'tags.json', 'static/custom.css'}
    allowed_roots = {'content', 'pages'}
    for info in zf.infolist():
        name = info.filename
        if not name or name.endswith('/'):
            continue
        rel = archive_member_path(name)
        text = rel.as_posix()
        if text in allowed_exact:
            infos.append(info)
            continue
        if rel.parts and rel.parts[0] in allowed_roots:
            if rel.suffix.lower() != '.md':
                raise ValueError(_('Disallowed path in the project import: {name}').format(name=name))
            infos.append(info)
            continue
        if rel.parts and rel.parts[0] == 'static':
            if _safe_static_media_member(rel):
                infos.append(info)
                continue
            if len(rel.parts) >= 3 and rel.parts[1] in {'images', 'downloads'} and (rel.suffix.lower() == '.svg'):
                raise ValueError(_('SVG files are not allowed in project imports: {name}. Please convert them to JPG, PNG, GIF, WebP or AVIF.').format(name=name))
            raise ValueError(_('Disallowed path in the project import: {name}').format(name=name))
        if rel.parts and rel.parts[0] == 'themes-local' and _safe_local_theme_member(rel):
            infos.append(info)
            continue
        raise ValueError(_('Disallowed path in the project import: {name}').format(name=name))
    return infos

def import_project_item_files(zf: zipfile.ZipFile, kind: str) -> list[str]:
    folder = 'content/' if kind == 'posts' else 'pages/'
    return sorted([name for name in zf.namelist() if name.startswith(folder) and name.endswith('.md') and (not name.endswith('/'))])

def imported_site_config_from_zip(zf: zipfile.ZipFile) -> dict[str, Any]:
    from .config import site_config_from_data, strict_json_loads
    try:
        raw = strict_json_loads(zf.read('site.json').decode('utf-8'))
    except Exception:
        return {}
    if not isinstance(raw, dict) or not raw:
        return {}
    # A setting the project does not name yet has the value Werkstatt reads for a project without it: the detailed
    # share box, the accent an old project chose. The import left such a setting as the target had it, and an older
    # project came out with the compact share box of a fresh one (HB-44).
    read = site_config_from_data(Path('.'), copy.deepcopy(raw))
    return {**{key: read[key] for key in set(DEFAULT_SITE) - PROJECT_INTERFACE_KEYS - {'theme'} if key not in raw}, **copy.deepcopy(raw)}

def count_config_changes(current: dict[str, Any], imported: dict[str, Any], keys: set[str]) -> int:
    changed = 0
    for key in keys:
        if key in imported and imported.get(key) != current.get(key):
            changed += 1
    return changed

def project_options_clean(options: dict[str, Any] | None=None) -> dict[str, bool]:
    options = options if isinstance(options, dict) else {}

    def yes_opt(name: str) -> bool:
        value = options.get(name, False)
        if isinstance(value, str):
            return value.strip().lower() in {'1', 'true', 'yes', 'ja', 'on'}
        # Only a true choice counts: a list or an object is no answer (WS-03).
        return value is True
    return {'settings': yes_opt('settings'), 'structure': yes_opt('structure'), 'menus_widgets': yes_opt('menus_widgets'), 'custom_css': yes_opt('custom_css'), 'custom_html': yes_opt('custom_html')}

PREVIEW_CONFLICT_KEYS = ('conflict', 'reason', 'reserved_system_path', 'suggested_slug')

def _preview_conflict(config: dict[str, Any], shared: list[str], taken: set[str], item_kind: str, meta: dict[str, Any], slug: str) -> dict[str, Any]:
    """What the preview says of one entry under one structure: the reasons every
    structure shares, and the system path this one holds (HB-47)."""
    from .application import project_import_reserved_target, suggested_project_import_slug
    from .i18n import _
    reasons = list(shared)
    reserved_target = project_import_reserved_target([config], item_kind, meta, slug)
    if reserved_target:
        url, segment = reserved_target
        reasons.append(_('This URL ({url}) uses the reserved system path “{segment}”.').format(url=url, segment=segment))
    conflict = bool(reasons)
    suggested = suggested_project_import_slug(set(taken), item_kind, meta, slug, [config], reasons) if conflict else ''
    return {'conflict': conflict, 'reason': '; '.join(reasons), 'reserved_system_path': bool(reserved_target), 'suggested_slug': suggested}

def project_preview_for_options(preview: dict[str, Any], project_options: dict[str, Any] | None) -> dict[str, Any]:
    """The preview as it reads for the parts of the project that are ticked.

    A system path is held by the structure the import leaves: the one of this
    project, or the one that comes in when "Structure & public paths" is
    ticked. The preview is made before that is chosen, so an entry the two
    judge differently carries what the structure that comes in says of it as
    ``with_structure``. Naming the conflicts of both warned of a loss that did
    not happen and asked for new slugs nobody needed (HB-47)."""
    if not project_options_clean(project_options)['structure']:
        return preview
    items = [{**row, **{key: row['with_structure'].get(key) for key in PREVIEW_CONFLICT_KEYS}} if isinstance(row, dict) and isinstance(row.get('with_structure'), dict) else row for row in preview.get('items') or []]
    conflicts = [row for row in items if isinstance(row, dict) and row.get('conflict')]
    summary = preview.get('summary') if isinstance(preview.get('summary'), dict) else {}
    return {**preview, 'items': items, 'conflicts': conflicts, 'summary': {**summary, 'conflicts': len(conflicts), 'new': len(items) - len(conflicts)}}

def analyze_project_import_archive(project: Path | str, archive_path: Path, request: dict[str, str]) -> dict[str, Any]:
    from .archive_io import _safe_zip, archive_entry
    from .config import project_path, read_site_config, strict_json_loads
    from .content import content_slug_set, load_pages, load_posts
    from .domain import import_slug, slugify
    from .foreign_forms import dates_unreadable, kept_date_notes
    from .i18n import _
    from .import_storage import analyze_werkstatt_archive_media, validate_werkstatt_import_archive
    from .import_storage import count_import_tags
    from .theme_styles import read_custom_css, validate_custom_css_text
    project = project_path(project)
    rows: list[dict[str, Any]] = []
    conflicts: list[dict[str, Any]] = []
    media_rows: list[dict[str, Any]] = []
    unreadable: dict[str, list[str]] = {'posts': [], 'pages': [], 'modified': []}
    tags_new = 0
    tags_reuse = 0
    categories: set[str] = set()
    current_config = read_site_config(project)
    settings_changes = 0
    structure_changes = 0
    menu_widget_changes = 0
    custom_css_changed = False
    custom_html_changes = 0
    manifest: dict[str, Any] = {}
    existing_posts = {str(p.get('slug') or '') for p in load_posts(project)}
    existing_pages = {str(p.get('slug') or '') for p in load_pages(project)}
    existing_all = content_slug_set(project)
    with _safe_zip(archive_path) as zf:
        manifest = validate_werkstatt_import_archive(zf, 'project')
        archive_type = str(manifest.get('type') or '')
        imported_config = imported_site_config_from_zip(zf)
        # The structure this project keeps, and the one it has with the structure of the import (HB-47).
        structures = [current_config] + ([_config_after_project_options(current_config, imported_config, {'structure': True})] if imported_config else [])
        seen_by_kind = {'posts': set(), 'pages': set()}
        seen_all: set[str] = set()
        for item_kind, existing in [('posts', existing_posts), ('pages', existing_pages)]:
            for name in import_project_item_files(zf, item_kind):
                meta, body = archive_entry(zf, name, item_kind == 'posts')
                if dates_unreadable(meta.get('date')):
                    unreadable[item_kind].append(name)
                if dates_unreadable(meta.get('modified')):
                    unreadable['modified'].append(name)
                title = meta.get('title') or Path(name).stem.replace('-', ' ').title()
                slug = import_slug(meta.get('slug') or Path(name).stem or title)
                reasons: list[str] = []
                if slug in existing_all:
                    reasons.append(_('Slug already exists'))
                if slug in seen_all:
                    reasons.append(_('Slug appears multiple times in the import'))
                seen_by_kind[item_kind].add(slug)
                seen_all.add(slug)
                judged = [_preview_conflict(config, reasons, set(existing_all) | set(seen_all), item_kind, meta, slug) for config in structures]
                conflict = judged[0]['conflict']
                row = {'file': name, 'item_kind': item_kind, 'item_label': 'Post' if item_kind == 'posts' else 'Page', 'title': title, 'slug': slug, 'status': meta.get('status', ''), 'date': meta.get('date', ''), 'category': meta.get('category', ''), **judged[0]}
                if judged[-1] != judged[0]:
                    row['with_structure'] = judged[-1]
                if item_kind == 'posts':
                    category = str(meta.get('category') or '').strip()
                    if category:
                        categories.add(category)
                rows.append(row)
                if conflict:
                    conflicts.append(row)
        media_rows = analyze_werkstatt_archive_media(project, zf)
        try:
            imported_tags_raw = strict_json_loads(zf.read('tags.json').decode('utf-8'))
        except Exception:
            imported_tags_raw = []
        imported_tags = imported_tags_raw if isinstance(imported_tags_raw, list) else imported_tags_raw.get('tags', []) if isinstance(imported_tags_raw, dict) else []
        if isinstance(imported_tags, list):
            tags_new, tags_reuse = count_import_tags(project, ((tag.get('name'), str(tag.get('slug') or slugify(tag.get('name') or '')).strip()) for tag in imported_tags if isinstance(tag, dict)))
        if imported_config:
            settings_changes = count_config_changes(current_config, imported_config, PROJECT_SETTING_KEYS)
            structure_changes = count_config_changes(current_config, imported_config, PROJECT_STRUCTURE_KEYS)
            menu_widget_changes = count_config_changes(current_config, imported_config, PROJECT_MENU_WIDGET_KEYS)
            custom_html_changes = count_config_changes(current_config, imported_config, PROJECT_CUSTOM_HTML_KEYS)
        try:
            imported_css = zf.read('static/custom.css').decode('utf-8')
        except KeyError:
            custom_css_changed = False
        else:
            imported_css = validate_custom_css_text(imported_css)
            custom_css_changed = imported_css != read_custom_css(project)
    post_rows = [r for r in rows if r.get('item_kind') == 'posts']
    page_rows = [r for r in rows if r.get('item_kind') == 'pages']
    return {'migration_notes': kept_date_notes(unreadable['posts'], unreadable['pages'], unreadable['modified']), 'kind': 'project', 'requested_kind': request.get('requested', 'project'), 'source': 'project', 'kind_label': request.get('label', 'Import Werkstatt project'), 'manifest_type': manifest.get('type', 'project'), 'archive_file': archive_path.name, 'items': rows, 'conflicts': conflicts, 'media': media_rows, 'summary': {'items': len(rows), 'posts': len(post_rows), 'pages': len(page_rows), 'new': len(rows) - len(conflicts), 'conflicts': len(conflicts), 'media': len(media_rows), 'media_new': len([m for m in media_rows if m['state'] == 'new']), 'media_reuse': len([m for m in media_rows if m['state'] == 'reuse']), 'media_conflicts': len([m for m in media_rows if m['state'] == 'rename']), 'tags_new': tags_new, 'tags_reuse': tags_reuse, 'categories': len(categories), 'settings_changes': settings_changes, 'structure_changes': structure_changes, 'menu_widget_changes': menu_widget_changes, 'custom_css_changed': 1 if custom_css_changed else 0, 'custom_html_changed': custom_html_changes, 'ignored': 0}, 'project_options': {'settings_available': settings_changes, 'structure_available': structure_changes, 'menus_widgets_available': menu_widget_changes, 'custom_css_available': bool(custom_css_changed)}}

def validate_project_import_conflict_plan(project: Path | str, preview: dict[str, Any], conflict_strategy: str, conflict_map: dict[str, Any] | None=None, final_config: dict[str, Any] | None=None) -> dict[str, str]:
    from .application import project_import_reserved_target, validate_import_slug
    from .config import project_path
    from .content import content_slug_set
    from .i18n import _
    if conflict_strategy != 'manual':
        return {}
    project = project_path(project)
    if not isinstance(conflict_map, dict):
        conflict_map = {}
    items = preview.get('items') if isinstance(preview.get('items'), list) else []
    conflicts = [row for row in items if isinstance(row, dict) and row.get('conflict')]
    if not conflicts:
        return {}
    reserved_all = content_slug_set(project)
    for row in items:
        if not isinstance(row, dict) or row.get('conflict'):
            continue
        slug = str(row.get('slug') or '').strip()
        if slug:
            reserved_all.add(slug)
    planned: dict[str, str] = {}
    used_all: set[str] = set()
    for row in conflicts:
        file_name = str(row.get('file') or '')
        title = str(row.get('title') or row.get('slug') or file_name)
        new_slug = validate_import_slug(conflict_map.get(file_name, ''))
        if final_config is not None:
            reserved_target = project_import_reserved_target([final_config], str(row.get('item_kind') or ''), row, new_slug)
            if reserved_target:
                url, segment = reserved_target
                raise ValueError(_('This URL ({url}) uses the reserved system path “{segment}”.').format(url=url, segment=segment))
        if new_slug in reserved_all:
            raise ValueError(_('The manual slug “{slug}” for “{title}” is already taken.').format(slug=new_slug, title=title))
        if new_slug in used_all:
            raise ValueError(_('The manual slug “{slug}” was assigned more than once.').format(slug=new_slug))
        planned[file_name] = new_slug
        used_all.add(new_slug)
    return planned
# A target in <…> is one too, as the renderer reads it: left out, a link to
# a post that came in renamed still led to the other post of the old name (ST-02).
IMPORT_MARKDOWN_URL_RE = re.compile('(?P<prefix>!?\\[[^\\]]{0,2000}\\]\\(\\s*<?)(?P<url>[^)\\s<>]{1,4000})')
IMPORT_HTML_URL_RE = re.compile('(?P<prefix>(?<![\\w-])(?P<attr>href|src|srcset|imagesrcset|content|poster)\\s*=\\s*[\'\\"])(?P<url>[^\'\\"]{1,4000})', re.I)
IMPORT_CSS_URL_RE = re.compile('(?P<prefix>\\burl\\(\\s*[\'\\"]?)(?P<url>[^)\'\\"\\s]{1,4000})', re.I)

def _import_source_local_path(raw_url: Any, source_base_url: str='') -> tuple[str, Any, bool] | None:
    from .content import normalize_public_url
    from .routing import _same_site_address
    raw = str(raw_url or '').strip()
    if not raw:
        return None
    try:
        parsed = url_parts(raw)
    except ValueError:
        return None
    absolute = bool(parsed.scheme or parsed.netloc)
    if absolute:
        source = safe_urlparse(str(source_base_url or '').strip())
        # Only a web address names the source site. javascript://host/... or
        # ftp://host/... share the host, not the site (N3-01).
        # https://example.org:443/ is https://example.org/, as in menu links (NAV-R2); compared as text such a link stayed behind (TP-2).
        if parsed.scheme not in ('http', 'https', '') or not source.netloc or not _same_site_address(parsed, source):
            return None
        path = parsed.path or '/'
        base_path = normalize_public_url(source.path or '/')
        if base_path != '/':
            base_prefix = base_path.rstrip('/')
            if path == base_prefix:
                path = '/'
            elif path.startswith(base_prefix + '/'):
                path = path[len(base_prefix):]
            else:
                # The same host outside the source's folder is another site (N3-02).
                return None
    else:
        if raw.startswith(('#', '?')):
            return None
        path = parsed.path or raw
        if not path.startswith('/'):
            path = '/' + path.lstrip('./')
    return (normalize_public_url(path), parsed, absolute)

def plan_import_tags(existing: list[dict[str, Any]], tags: Any) -> tuple[list[dict[str, Any]], int, int, dict[str, str]]:
    """The tag table after importing ``tags`` into ``existing``, the numbers of
    added and reused tags, and the slug each imported slug has here.

    A tag is its name, as posts name their tags. An imported tag of a known
    name is that tag and keeps its address here; another one whose slug is
    taken gets one of its own. A match by slug as well gave a tag of another
    name the imported description and sent the imported links to it (PB-2)."""
    from .taxonomy import _clean_tag_registry_items, _unique_taxonomy_slug, taxonomy_name_key
    registry = copy.deepcopy(existing)
    # Each tag by the address the source gives it, read as the source reads its table: a slug con
    # (written by 1.0.1 for CON) read as con-tag became the key of the tag that has con-tag there, and
    # its links went to CON's new address (W-06).
    source_slugs = {taxonomy_name_key(row['name']): str(row['slug']) for row in _clean_tag_registry_items([tag for tag in tags if isinstance(tag, dict)] if isinstance(tags, list) else [])}
    by_name = {taxonomy_name_key(item.get('name')): item for item in registry}
    used = {str(item.get('slug') or '') for item in registry}
    added = reused = 0
    slugs: dict[str, str] = {}
    for tag in tags if isinstance(tags, list) else []:
        name = str(tag.get('name') or '').strip() if isinstance(tag, dict) else ''
        slug = source_slugs.get(taxonomy_name_key(name), '') if name else ''
        if not slug:
            continue
        current = by_name.get(taxonomy_name_key(name))
        if current is None:
            current = {key: copy.deepcopy(value) for key, value in tag.items() if key not in {'name', 'slug', 'description', 'count'}}
            current.update({'name': name, 'slug': _unique_taxonomy_slug(slug, used), 'description': str(tag.get('description') or '').strip()})
            registry.append(current)
            by_name[taxonomy_name_key(name)] = current
            added += 1
        else:
            reused += 1
            current.update({key: copy.deepcopy(value) for key, value in tag.items() if key not in {'name', 'slug', 'description', 'count'} and key not in current})
            if not str(current.get('description') or '').strip():
                current['description'] = str(tag.get('description') or '').strip()
        slugs[slug] = str(current['slug'])
    return (registry, added, reused, slugs)

def archive_import_tags(zf: zipfile.ZipFile) -> list[Any]:
    """The tags of a Werkstatt export, or none."""
    from .config import strict_json_loads
    try:
        raw = strict_json_loads(zf.read('tags.json').decode('utf-8'))
    except KeyError:
        return []
    tags = raw if isinstance(raw, list) else raw.get('tags', []) if isinstance(raw, dict) else []
    return tags if isinstance(tags, list) else []

def was_public_at_source(kind: str, meta: dict[str, Any]) -> bool:
    """Whether an entry of an archive had its address on the source website.
    A draft, a private entry, a post still to come or one with a date nobody
    can read had none: its address is no claim on a tag or category page of
    the source standing there. Taking it first turned the working link /labels/
    into /articles/labels/ of the imported draft, a missing page (PE-6)."""
    from .content import is_public_post, is_public_status
    from .domain import normalize_loaded_status
    from .foreign_forms import dates_unreadable
    # A status Werkstatt does not know ("pending") is a draft, as on loading (PF-6b).
    status = normalize_loaded_status(meta.get('status'))
    if kind == 'pages':
        return is_public_status(status)
    return not dates_unreadable(meta.get('date')) and is_public_post({**meta, 'status': status})

def import_tag_link_map(project: Path, tags: list[Any], source_config: dict[str, Any], target_config: dict[str, Any], posts: list[Any]=()) -> dict[str, str]:
    """Each tag page address of the source mapped to the one its tag has after
    the import: links in the imported texts and menus follow the tag (PB-2).
    The overview and the category pages of the imported posts as well, from
    the folders of the source to those of the target (PC-5, PC-5b). An
    address that stays the same stays in the map: through it an absolute
    link to the source website becomes local (PC-6). An archive that names
    no folders was made with those of the target, as before."""
    from .content import normalize_public_url
    from .routing import category_index_url, category_name, category_url, tag_base_slug, tag_index_url
    from .taxonomy import read_tag_registry
    from .config import yes
    links: dict[str, str] = {}
    # Only what the source built: with its tags or categories switched off,
    # /tags/ there was no tag page and may be a post (PD-5). The overview is
    # built without any tag as well (PD-7).
    if yes(source_config.get('tags_enabled')):
        slugs = plan_import_tags(read_tag_registry(project), tags)[3]
        links[tag_index_url(source_config)] = tag_index_url(target_config)
        links.update({f'/{tag_base_slug(source_config)}/{old}/': f'/{tag_base_slug(target_config)}/{new}/' for old, new in slugs.items()})
    if yes(source_config.get('category_enabled')):
        links[category_index_url(source_config)] = category_index_url(target_config)
        links.update({category_url(source_config, category_name(meta, source_config)): category_url(target_config, category_name(meta, target_config)) for meta in posts if isinstance(meta, dict)})
    return {normalize_public_url(old): normalize_public_url(new) for old, new in links.items()}

def rewrite_import_url_value(raw_url: Any, path_map: dict[str, str], source_base_url: str='') -> str:
    from .content import normalize_public_url
    raw = str(raw_url or '')
    parts = _import_source_local_path(raw, source_base_url)
    if not parts:
        return raw
    path, parsed, absolute = parts
    # With %-escapes the browser reads the same path (ST-02).
    # A media address names the file it reads as once decoded (WS-10); a page by its letters as well.
    replacement = path_map.get(unquote(path)) if path.startswith(('/images/', '/downloads/')) else (path_map.get(path) or path_map.get(unquote(path)))
    if not replacement and path.startswith(('/images/', '/downloads/')):
        # The media selection reads a media address's escapes once; looked up
        # the same way, /images/%61.png finds the imported a.png (N3-03).
        from .import_storage import _media_ref_key
        replacement = path_map.get(_media_ref_key(path))
    if not replacement:
        return raw
    replacement = normalize_public_url(replacement)
    if absolute:
        return parsed._replace(scheme='', netloc='', path=replacement).geturl()
    if not raw.startswith('/') and replacement != '/':
        # The way up stays: url(../images/a.png) of the stylesheet under assets/
        # came out as images/a.png, a file that is not there (TP-3).
        replacement = re.match('(?:\\.{1,2}/)*', parsed.path).group(0) + replacement.lstrip('/')
    return parsed._replace(path=replacement).geturl()

def rewrite_import_text_urls(text: Any, path_map: dict[str, str], source_base_url: str='', markdown: bool=False, render: Any=None) -> str:
    """The addresses in a text, moved along with the import. In a ``markdown``
    text - the body of a post or page - and in a text the website reads with
    ``render``, an address is what the website carries as a link or an image:
    code, a link behind a backslash or in a comment stay as they were written
    (TP-1, TP-5), and a link whose text holds brackets or a picture moves
    with the others (TP-6)."""
    source = str(text or '')
    if not source or not path_map:
        return source
    if markdown or render is not None:
        from .rendered_text import with_addresses
        return with_addresses(source, lambda address: rewrite_import_url_value(address, path_map, source_base_url), render)[0]

    def repl(match: re.Match[str]) -> str:
        return match.group('prefix') + rewrite_import_url_value(match.group('url'), path_map, source_base_url)

    def repl_attribute(match: re.Match[str]) -> str:
        # An attribute says its address with character references: "&amp;copy;"
        # is the file "&copy;", and read as written it was left behind while the
        # file came in renamed (WS-10). A srcset holds one address per candidate.
        import html
        value = html.unescape(match.group('url'))
        if match.group('attr').lower() in ('srcset', 'imagesrcset'):
            new = ', '.join(' '.join([rewrite_import_url_value(part.split()[0], path_map, source_base_url), *part.split()[1:]]) if part.split() else part for part in value.split(','))
        else:
            new = rewrite_import_url_value(value, path_map, source_base_url)
        return match.group(0) if new == value else match.group('prefix') + html.escape(new, quote=True)
    for pattern, change in ((IMPORT_MARKDOWN_URL_RE, repl), (IMPORT_HTML_URL_RE, repl_attribute), (IMPORT_CSS_URL_RE, repl)):
        source = pattern.sub(change, source)
    return source

def _settings_text_reading(key: str, holder: dict[str, Any]) -> Any:
    """How the website reads a text of the settings or of the fields above a
    post, or None for one it reads in no way of its own: the caption of the
    featured image, the text of a widget and the footer text (TP-5, TP-6)."""
    if key == 'featured_image_caption':
        from .public_render import featured_caption_html
        return lambda text: featured_caption_html({'featured_image_caption': text})
    if key == 'footer_text':
        from .public_render import footer_text_html
        return footer_text_html
    if key == 'text' and holder.get('type') in ('text', 'about'):
        from .markdown import markdown_to_html
        return markdown_to_html
    if key == 'text' and holder.get('type') == 'html':
        from .markdown import sanitize_widget_html
        return lambda text: sanitize_widget_html(text, strict=False)
    return None

def shown_media_renames(value: Any, media_map: dict[str, str], own_base_urls: Any=()) -> Any:
    """Settings, or the fields above a post, with the new name of an imported
    file in the texts the website reads in a way of its own - the caption of
    the featured image, the text of a widget, the footer text - where a link
    or a picture names the file as the website reads it and not by its
    letters: ![Foto](/images/foto\\[1\\].png) for foto[1].png (TP-23, as
    application.renamed_media_refs does for a body). The search by letters
    follows for the whole of them; a new name it would rename once more is
    left to it."""
    if not media_map:
        return value
    from .application import replace_media_refs
    from .rendered_text import with_addresses
    by_letters = lambda text: replace_media_refs(text, media_map, own_base_urls)

    def new_name(address: str) -> str | None:
        new = by_letters(address)
        return new if by_letters(new) == new else None

    def walk(item: Any, key: str='', holder: dict[str, Any] | None=None) -> Any:
        if isinstance(item, list):
            return [walk(part) for part in item]
        if isinstance(item, dict):
            return {name: walk(part, name, item) for name, part in item.items()}
        render = _settings_text_reading(key, holder or {}) if isinstance(item, str) else None
        if render is None:
            return item
        return with_addresses(item, new_name, render, where=lambda first, last: by_letters(item[first:last]) == item[first:last])[0]
    return walk(value)

def rewrite_import_config_urls(value: Any, path_map: dict[str, str], source_base_url: str='') -> Any:
    if isinstance(value, list):
        return [rewrite_import_config_urls(item, path_map, source_base_url) for item in value]
    if isinstance(value, dict):
        out: dict[str, Any] = {}
        for key, item in value.items():
            # An address field is one address; an image field too, so an image of
            # the source site named there becomes the local one (IMP-02).
            if key in ('url', 'image', 'featured_image', 'social_image', 'favicon', 'header_logo') and isinstance(item, str):
                out[key] = rewrite_import_url_value(item, path_map, source_base_url)
            elif isinstance(item, str):
                out[key] = rewrite_import_text_urls(item, path_map, source_base_url, render=_settings_text_reading(key, value))
            else:
                out[key] = rewrite_import_config_urls(item, path_map, source_base_url)
        return out
    if isinstance(value, str):
        return rewrite_import_text_urls(value, path_map, source_base_url)
    return copy.deepcopy(value)

def _config_after_project_options(current: dict[str, Any], imported: dict[str, Any], options: dict[str, Any] | None) -> dict[str, Any]:
    from .config import _string, _yes_no_string
    from .content import STRUCTURE_PATH_DEFAULTS
    from .defaults import ALLOWED, DEFAULT_SITE
    from .routing import clean_path
    final = copy.deepcopy(current)
    clean = project_options_clean(options)
    for option_key, keys in [('settings', PROJECT_SETTING_KEYS), ('structure', PROJECT_STRUCTURE_KEYS), ('menus_widgets', PROJECT_MENU_WIDGET_KEYS), ('custom_html', PROJECT_CUSTOM_HTML_KEYS)]:
        if not clean[option_key]:
            continue
        for key in keys:
            if key in imported:
                final[key] = copy.deepcopy(imported.get(key))
    for key, allowed in ALLOWED.items():
        if allowed == {'yes', 'no'}:
            final[key] = _yes_no_string(final.get(key), DEFAULT_SITE[key])
        elif _string(final.get(key)) not in allowed:
            final[key] = DEFAULT_SITE[key]
    for key, fallback in STRUCTURE_PATH_DEFAULTS.items():
        final[key] = clean_path(final.get(key), fallback)
    return final

def _existing_content_target_by_slug(project: Path, config: dict[str, Any], slug: str) -> str:
    from .content import load_pages, load_posts, normalize_public_url
    from .domain import slugify
    from .routing import post_url
    slug = slugify(slug)
    for post in load_posts(project):
        if str(post.get('slug') or '') == slug:
            return normalize_public_url(post_url(config, post))
    for page in load_pages(project):
        if str(page.get('slug') or '') == slug:
            return normalize_public_url(f'/{slug}/')
    return normalize_public_url(f'/{slug}/')

def _import_local_themes(project: Path, zf: zipfile.ZipFile, imported: dict[str, Any]) -> tuple[dict[str, Any], dict[str, int]]:
    from .archive_io import atomic_write_bytes
    from .archives import _safe_local_theme_member
    grouped: dict[str, dict[str, bytes]] = {}
    for info in zf.infolist():
        if info.is_dir():
            continue
        rel = Path(info.filename)
        if not (rel.parts and rel.parts[0] == 'themes-local' and _safe_local_theme_member(rel)):
            continue
        grouped.setdefault(rel.parts[1], {})[rel.name] = zf.read(info.filename)
    if not grouped:
        return (imported, {'themes_imported': 0, 'themes_reused': 0, 'themes_renamed': 0})
    root = project / 'themes-local'
    root.mkdir(parents=True, exist_ok=True)
    mapping: dict[str, str] = {}
    counts = {'themes_imported': 0, 'themes_reused': 0, 'themes_renamed': 0}
    for source_name in sorted(grouped):
        files = grouped[source_name]
        if 'theme.css' not in files:
            continue
        target_name = source_name
        target = root / target_name
        if target.exists():
            same = target.is_dir() and all(((target / name).is_file() and (target / name).read_bytes() == data for name, data in files.items()))
            # Only the files a theme consists of: a .DS_Store of the Finder made the same theme a copy (MAC-1-N2).
            same = same and all((path.name in files for path in target.iterdir() if path.is_file() and path.name in {'theme.css', 'theme.json'}))
            if same:
                mapping[source_name] = target_name
                counts['themes_reused'] += 1
                continue
            index = 2
            while (root / f'{source_name}-{index}').exists():
                index += 1
            target_name = f'{source_name}-{index}'
            target = root / target_name
            counts['themes_renamed'] += 1
        target.mkdir(parents=True, exist_ok=False)
        for name, data in files.items():
            atomic_write_bytes(target / name, data)
        mapping[source_name] = target_name
        counts['themes_imported'] += 1
    selected = str(imported.get('theme') or '')
    if selected in mapping:
        imported = copy.deepcopy(imported)
        imported['theme'] = mapping[selected]
    return (imported, counts)

def apply_project_config_options(project: Path | str, zf: zipfile.ZipFile, options: dict[str, Any] | None, imported_config: dict[str, Any] | None=None, imported_css: str | None=None) -> dict[str, int]:
    from .archive_io import atomic_write_text
    from .config import project_path, read_site_config, strict_json_loads, write_site_config
    from .defaults import DEFAULT_SITE
    from .settings_merge import ROW_LISTS, rows_with_ids, saved_row_ids
    from .theme_styles import read_custom_css, validate_custom_css_text, write_custom_css
    project = project_path(project)
    clean_options = project_options_clean(options)
    imported = copy.deepcopy(imported_config) if isinstance(imported_config, dict) else imported_site_config_from_zip(zf)
    counts = {'settings_applied': 0, 'structure_applied': 0, 'menus_widgets_applied': 0, 'custom_css_applied': 0, 'custom_html_applied': 0, 'themes_imported': 0, 'themes_reused': 0, 'themes_renamed': 0}
    if clean_options['settings']:
        imported, theme_counts = _import_local_themes(project, zf, imported)
        counts.update(theme_counts)
    if imported and any((clean_options[k] for k in ['settings', 'structure', 'menus_widgets', 'custom_html'])):
        current = read_site_config(project)
        groups = [('settings', PROJECT_SETTING_KEYS, 'settings_applied'), ('structure', PROJECT_STRUCTURE_KEYS, 'structure_applied'), ('menus_widgets', PROJECT_MENU_WIDGET_KEYS, 'menus_widgets_applied'), ('custom_html', PROJECT_CUSTOM_HTML_KEYS, 'custom_html_applied')]
        for option_key, keys, count_key in groups:
            if not clean_options[option_key]:
                continue
            for key in keys:
                if key in imported:
                    if current.get(key) != imported.get(key):
                        counts[count_key] += 1
                    # A menu or the widgets come with the ids their rows have in the project they are from.
                    current[key] = rows_with_ids(imported.get(key), saved_row_ids(imported).get(key)) if key in ROW_LISTS else imported.get(key)
        write_site_config(project, current)
        if clean_options['settings']:
            try:
                persisted = strict_json_loads((project / 'site.json').read_text(encoding='utf-8'))
            except Exception:
                persisted = {}
            if isinstance(persisted, dict):
                changed = False
                for key, value in imported.items():
                    # Not the ids of the rows: they belong to the lists, and a list not chosen kept its rows
                    # and got the ids of the other project - a window open on it was refused its save (AP-21).
                    if key not in DEFAULT_SITE and key not in {'row_ids', 'row_order'} and persisted.get(key) != value:
                        persisted[key] = copy.deepcopy(value)
                        changed = True
                if changed:
                    atomic_write_text(project / 'site.json', json.dumps(persisted, ensure_ascii=False, indent=2) + '\n')
    if clean_options['custom_css']:
        if imported_css is None:
            try:
                css = zf.read('static/custom.css').decode('utf-8')
            except KeyError:
                counts['custom_css_applied'] = 0
                css = None
        else:
            css = imported_css
        if css is not None:
            css = validate_custom_css_text(css)
            if css != read_custom_css(project):
                counts['custom_css_applied'] = 1
            write_custom_css(project, css)
    return counts

def apply_project_import(project: Path | str, token: str, preview: dict[str, Any], folder: Path, archive_path: Path, conflict_strategy: str, conflict_map: dict[str, Any] | None, project_options: dict[str, Any] | None, backup: dict[str, Any] | None=None, progress: Any=None) -> dict[str, Any]:
    from .application import merge_import_tags, project_import_reserved_target, refuse_import_route_conflicts, renamed_media_refs, replace_media_refs, unique_project_import_slug
    from .archive_io import _safe_zip, archive_entry, atomic_write_text, import_progress, import_write_progress, keep_member_date
    from .archives import create_backup
    from .config import project_path, read_site_config, strict_json_loads
    from .content import content_slug_set, normalize_public_url
    from .diagnostics import security_now
    from .domain import import_slug, serialize_frontmatter
    from .i18n import _
    from .import_storage import finish_import, import_werkstatt_archive_media, media_link_map, validate_werkstatt_import_archive
    from .taxonomy import sync_used_tags_to_registry
    project = project_path(project)
    preview = project_preview_for_options(preview, project_options)
    manual_slugs = validate_project_import_conflict_plan(project, preview, conflict_strategy, conflict_map)
    backup = backup or create_backup(project, 'before_project_import')
    import_progress(progress, 'plan', _('Preparing import plan …'))
    imported = posts_imported = pages_imported = skipped = 0
    renamed = auto_renamed = manual_renamed = 0
    media_new = media_reused = media_renamed = 0
    tags_added = tags_reused = 0
    links_rewritten = 0
    config_counts = {'settings_applied': 0, 'structure_applied': 0, 'menus_widgets_applied': 0, 'custom_css_applied': 0, 'custom_html_applied': 0, 'themes_imported': 0, 'themes_reused': 0, 'themes_renamed': 0}
    rows_by_file = {str(row.get('file') or ''): row for row in preview.get('items') or [] if isinstance(row, dict)}
    existing_all = content_slug_set(project)
    current_config = read_site_config(project)
    target_folder_by_kind = {'posts': project / 'content', 'pages': project / 'pages'}
    for folder_path in target_folder_by_kind.values():
        folder_path.mkdir(parents=True, exist_ok=True)
    with _safe_zip(archive_path) as zf:
        validate_werkstatt_import_archive(zf, 'project')
        imported_config = imported_site_config_from_zip(zf)
        final_config = _config_after_project_options(current_config, imported_config, project_options)
        source_base_url = str(imported_config.get('base_url') or '')
        own_base_urls = (current_config.get('base_url'), source_base_url, final_config.get('base_url'))
        plans: list[dict[str, Any]] = []
        path_map: dict[str, str] = {}
        aliases: dict[str, str] = {}
        unpublished: dict[str, str] = {}
        skipped_posts: list[dict[str, Any]] = []

        def source_url(item_kind: str, meta: dict[str, Any], slug: str) -> str:
            from .content import normalize_public_url
            from .routing import post_url
            if item_kind == 'pages':
                return normalize_public_url(f'/{slug}/')
            row = dict(meta)
            row['slug'] = slug
            return normalize_public_url(post_url(imported_config, row))

        def target_url(item_kind: str, meta: dict[str, Any], slug: str) -> str:
            from .content import normalize_public_url
            from .routing import post_url
            if item_kind == 'pages':
                return normalize_public_url(f'/{slug}/')
            row = dict(meta)
            row['slug'] = slug
            return normalize_public_url(post_url(final_config, row))
        for item_kind in ['posts', 'pages']:
            for name in import_project_item_files(zf, item_kind):
                meta, body = archive_entry(zf, name, item_kind == 'posts')
                title = meta.get('title') or Path(name).stem.replace('-', ' ').title()
                old_slug = import_slug(meta.get('slug') or Path(name).stem or title)
                slug = old_slug
                # Judged by the structure the import leaves (HB-38), as the preview for the parts
                # ticked says it (HB-47); a slug typed by hand is still used.
                conflict = slug in existing_all or bool(project_import_reserved_target([final_config], item_kind, meta, slug)) or (conflict_strategy == 'manual' and bool(manual_slugs.get(name)))
                if conflict and conflict_strategy == 'skip':
                    skipped += 1
                    old_url = source_url(item_kind, meta, old_slug)
                    existing_target = _existing_content_target_by_slug(project, final_config, old_slug)
                    (path_map if was_public_at_source(item_kind, meta) else unpublished)[old_url] = existing_target
                    aliases.setdefault(normalize_public_url(f'/{old_slug}/'), existing_target)
                    if item_kind == 'posts':
                        # Its category still has its page: links to it follow (PD-6).
                        skipped_posts.append(meta)
                    continue
                if conflict:
                    if conflict_strategy == 'manual':
                        new_slug = manual_slugs.get(name)
                        if not new_slug:
                            raise ValueError(_('Manual conflict resolution incomplete.'))
                        if new_slug in existing_all:
                            raise ValueError(_('The manual slug “{slug}” is already taken.').format(slug=new_slug))
                        slug = new_slug
                        manual_renamed += 1
                    else:
                        slug = unique_project_import_slug(existing_all, item_kind, meta, slug, [final_config])
                        auto_renamed += 1
                    renamed += 1
                existing_all.add(slug)
                meta['slug'] = slug
                plans.append({'file': name, 'item_kind': item_kind, 'meta': meta, 'body': body, 'old_slug': old_slug, 'slug': slug})
        for plan in plans:
            old_url = source_url(plan['item_kind'], plan['meta'], plan['old_slug'])
            new_url = target_url(plan['item_kind'], plan['meta'], plan['slug'])
            (path_map if was_public_at_source(plan['item_kind'], plan['meta']) else unpublished)[old_url] = new_url
            aliases.setdefault(normalize_public_url(f"/{plan['old_slug']}/"), new_url)
        imported_tags = archive_import_tags(zf)
        # A real address of the source wins, then its tag and category pages,
        # then the address an unpublished entry would have had, then the
        # /slug/ guess: a disabled tag folder "tags" is no claim on the post
        # /tags/ (PD-5), a draft "labels" none on the tag page /labels/ (PE-6).
        taxonomy_links = import_tag_link_map(project, imported_tags, imported_config, final_config, [plan['meta'] for plan in plans if plan['item_kind'] == 'posts'] + skipped_posts)
        for old, new in {**aliases, **unpublished, **taxonomy_links}.items():
            path_map.setdefault(old, new)
        transformed_config = rewrite_import_config_urls(imported_config, path_map, source_base_url)
        # The home page is named by its slug, no address: it follows its page when the import renames it, as it follows a
        # page renamed in Werkstatt (N2-5). It stayed on the slug, and the target's page of that name became the home page (WN-01).
        home = str(transformed_config.get('home_page') or '').strip().strip('/')
        renamed_home = next((plan['slug'] for plan in plans if plan['item_kind'] == 'pages' and plan['old_slug'] == home and plan['slug'] != home), '')
        if home and renamed_home:
            transformed_config['home_page'] = renamed_home
        try:
            imported_css = zf.read('static/custom.css').decode('utf-8')
        except KeyError:
            imported_css = ''
        imported_css = rewrite_import_text_urls(imported_css, path_map, source_base_url)
        media_map, media_counts = import_werkstatt_archive_media(project, zf, preview, progress=progress)
        # Only the media addresses: the page addresses are rewritten already, and a
        # second pass with them would carry a new address on to another one.
        media_links = media_link_map(media_map)
        transformed_config = rewrite_import_config_urls(transformed_config, media_links, source_base_url)
        imported_css = rewrite_import_text_urls(imported_css, media_links, source_base_url)
        path_map.update(media_links)
        media_new = media_counts.get('media_new', 0)
        media_reused = media_counts.get('media_reused', 0)
        media_renamed = media_counts.get('media_renamed', 0)
        for plan_index, plan in enumerate(plans, 1):
            import_write_progress(progress, plan_index, len(plans), str(plan['slug']))
            meta = rewrite_import_config_urls(plan['meta'], path_map, source_base_url)
            body_before = str(plan['body'] or '')
            body = rewrite_import_text_urls(body_before, path_map, source_base_url, markdown=True)
            if body != body_before:
                links_rewritten += 1
            output = serialize_frontmatter(shown_media_renames(meta, media_map, own_base_urls), body)
            output = renamed_media_refs(output, body, media_map, own_base_urls)
            target = target_folder_by_kind[plan['item_kind']] / f"{plan['slug']}.md"
            atomic_write_text(target, output)
            if plan['item_kind'] == 'pages':
                keep_member_date(zf, plan['file'], target)
            imported += 1
            if plan['item_kind'] == 'posts':
                posts_imported += 1
            else:
                pages_imported += 1
        import_progress(progress, 'tags', _('Merging tags …'))
        tags_added, tags_reused = merge_import_tags(project, imported_tags)
        if media_map:
            transformed_config = strict_json_loads(replace_media_refs(json.dumps(shown_media_renames(transformed_config, media_map, own_base_urls), ensure_ascii=False), media_map, own_base_urls))
            imported_css = replace_media_refs(imported_css, media_map, own_base_urls)
        import_progress(progress, 'apply', _('Applying import …'))
        config_counts = apply_project_config_options(project, zf, project_options, imported_config=transformed_config, imported_css=imported_css)
    sync_used_tags_to_registry(project)
    refuse_import_route_conflicts(project, backup)
    report = {'ok': True, 'kind': 'project_import', 'import_kind': 'project', 'applied_at': security_now(), 'source': archive_path.name, 'conflict_strategy': conflict_strategy, 'project_options': project_options_clean(project_options), 'safety_backup': backup.get('file', ''), 'counts': {'imported': imported, 'posts_imported': posts_imported, 'pages_imported': pages_imported, 'skipped': skipped, 'renamed': renamed, 'auto_renamed': auto_renamed, 'manual_renamed': manual_renamed, 'preview_conflicts': len(preview.get('conflicts') or []), 'media_new': media_new, 'media_reused': media_reused, 'media_renamed': media_renamed, 'tags_added': tags_added, 'tags_reused': tags_reused, 'links_rewritten': links_rewritten, 'ignored': 0, **config_counts}, 'message': _('Project import finished. A safety backup was created automatically beforehand. Existing content was not overwritten.'), 'source_format': 'project'}
    return finish_import(project, token, report, 'werkstatt-projektimport')
WORDPRESS_SUPPORTED_TYPES = {'post': 'posts', 'page': 'pages'}
