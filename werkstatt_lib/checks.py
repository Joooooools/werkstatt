# SPDX-License-Identifier: AGPL-3.0-only
# Werkstatt – © 2026 Jools – https://kjojo.de
# GNU AGPL v3 with additional terms under section 7, see LICENSE
"""Project, stability, data-loss, and full-run checks."""

from __future__ import annotations


import datetime as _dt


import json




import posixpath
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any
from urllib.parse import unquote

from .check_refs import _project_check_anchor_ids, _project_check_clean_ref, _project_check_css_refs, _project_check_html_refs, _project_check_inline_css_refs, address_with_base
from .domain import safe_urlparse
from .domain import url_parts

PROJECT_CHECK_EXTERNAL_SCHEMES = {'http', 'https'}
PROJECT_CHECK_EXTERNAL_IGNORE_SCHEMES = {'mailto', 'tel', 'sms', 'data', 'javascript'}
PROJECT_CHECK_CDN_MARKERS = ('cdn.', 'cdnjs.', 'jsdelivr', 'unpkg', 'googleapis', 'gstatic', 'typekit', 'fontawesome', 'bootstrapcdn')

def _check_severity(ok: bool, warnings: list[dict[str, str]], errors: list[dict[str, str]]) -> str:
    if errors or not ok:
        return 'error'
    if warnings:
        return 'warning'
    return 'ok'

def _check_item(level: str, text: str, where: str='') -> dict[str, Any]:
    return {'level': level, 'text': text, 'where': where}

def _project_check_is_ignored_ref(ref: str) -> bool:
    raw = _project_check_clean_ref(ref)
    if not raw or raw.startswith('#'):
        return True
    scheme = safe_urlparse(raw).scheme.lower()
    # Any scheme but http(s) names no file of the website: about:blank, xmpp:, web+ap: … (QA-5).
    return scheme in PROJECT_CHECK_EXTERNAL_IGNORE_SCHEMES or bool(scheme and scheme not in PROJECT_CHECK_EXTERNAL_SCHEMES)

def _project_check_is_external(ref: str) -> bool:
    raw = _project_check_clean_ref(ref)
    parsed = safe_urlparse(raw)
    if parsed.scheme.lower() in PROJECT_CHECK_EXTERNAL_SCHEMES:
        return True
    if raw.startswith('//'):
        return True
    return False

def _project_check_public_path(public: Path, html_file: Path, ref: str, public_file_keys: set[str] | None=None, resolved: bool=False) -> Path | None:
    """Resolve a local public reference without repeated filesystem realpath calls.

    ``check_project`` can inspect hundreds of thousands of repeated navigation and
    widget links. Resolving every target through ``Path.resolve()`` caused
    near-quadratic I/O on large sites. Public output contains no symlinks, so a
    lexical POSIX normalization plus a prebuilt set of file keys is sufficient
    and still rejects traversal outside ``public/``.

    A ``resolved`` path comes from ``_project_check_site_path`` with query and
    fragment cut off and the percent escapes read once. Reading it again made
    "%2562ild.png" bild.png, cut "bild.png%23fragment" at its "#" and trimmed
    the space of "bild.png%20": ready for files the server has not got (GPR-N1).
    """
    if resolved:
        clean = str(ref or '')
    else:
        raw = _project_check_clean_ref(ref)
        if _project_check_is_ignored_ref(raw) or _project_check_is_external(raw):
            return None
        clean = unquote(raw.split('#', 1)[0].split('?', 1)[0]).strip().replace('\\', '/')
    if not clean:
        return None
    try:
        if clean.startswith('/'):
            rel = posixpath.normpath(clean.lstrip('/'))
        else:
            base = html_file.parent.relative_to(public).as_posix()
            rel = posixpath.normpath(posixpath.join(base, clean))
    except Exception:
        return None
    if rel == '..' or rel.startswith('../') or rel.startswith('/'):
        return None
    keys = public_file_keys
    if clean.endswith('/'):
        rel = 'index.html' if rel in {'', '.'} else posixpath.join(rel, 'index.html')
    elif rel in {'', '.'}:
        rel = 'index.html'
    elif keys is not None:
        if rel not in keys and (not Path(clean).suffix):
            rel = posixpath.join(rel, 'index.html')
    else:
        candidate = public / rel
        if candidate.is_dir() or (not Path(clean).suffix and (not candidate.exists())):
            rel = posixpath.join(rel, 'index.html')
    return public / rel
def _project_check_site_path(ref: str, base_host: str, base_path: str, folder: str) -> str | None:
    """The path below the host a local asset address resolves to in the browser; None for an external one.

    ``folder`` is the public/ folder of the file the address stands in.
    Dot segments are applied the way the browser applies them, clamped at
    the host root, and ``%2e%2e`` is ``..`` to it. An address of the own
    host counts as local only below the website folder, as before.
    """
    raw = _project_check_clean_ref(ref)
    parsed = safe_urlparse(raw)
    prefix = str(base_path or '').rstrip('/')
    if _project_check_is_external(raw):
        # Host and port as in menu links: https://example.org:443 is the own
        # address (NAV-R2), which kept its file only by a text search (PB-1).
        from .routing import _same_site_address
        if not base_host or not _same_site_address(parsed, safe_urlparse('//' + base_host)):
            return None
        path = unquote((parsed.path or '/').replace('\\', '/'))
        if prefix and path != prefix and not path.startswith(prefix + '/'):
            return None
    else:
        # Relative or absolute is decided on the address as written: a
        # "%2F" at its start is a slash in a name, not the host root
        # (GPRNL-R1). A written backslash is a slash to the browser; one
        # read from "%5C" is a character of the name on the server (HYP-01).
        written = raw.split('#', 1)[0].split('?', 1)[0].replace('\\', '/')
        path = unquote(written)
        if not written.startswith('/'):
            path = posixpath.join(prefix + '/', folder).rstrip('/') + '/' + path
    full = posixpath.normpath('/' + path.lstrip('/'))
    return full + ('/' if path.endswith('/') and full != '/' else '')

def _project_check_leaves_site_folder(site_path: str | None, base_path: str) -> bool:
    """Below https://host/blog, ``/images/a.png`` names the host root, not the website.

    The build writes such addresses relative; one it did not rewrite was
    resolved against public/ here and passed as ready (GPA-R3). A relative
    ``../../images/a.png`` from assets/ leads there too, and ``/%2e%2e/`` is
    ``/../``: neither could be resolved inside public/, and both were dropped
    without a word (GPR-04).
    """
    prefix = str(base_path or '').rstrip('/')
    if not prefix or site_path is None:
        return False
    path = site_path.rstrip('/') or '/'
    return not (path == prefix or path.startswith(prefix + '/'))

def _project_check_ref_display(ref: dict[str, Any]) -> str:
    from .i18n import _
    where = str(ref.get('file') or '')
    tag = str(ref.get('tag') or '')
    attr = str(ref.get('attr') or '')
    target = str(ref.get('ref') or '')
    result = f'{where}: {tag}[{attr}] → {target}' if tag else f'{where}: {target}'
    occurrences = int(ref.get('occurrences') or 1)
    if occurrences > 1:
        result += ' · ' + _('{count} occurrences').format(count=occurrences)
    return result

def _project_check_group_refs(refs: list[dict[str, str]]) -> list[dict[str, Any]]:
    """Group duplicates repeated across generated pages by actual target."""
    grouped: dict[tuple[str, str, str], dict[str, Any]] = {}
    order: list[tuple[str, str, str]] = []
    for ref in refs:
        raw = _project_check_clean_ref(ref.get('ref', ''))
        key = (str(ref.get('tag') or ''), str(ref.get('attr') or ''), raw)
        if key not in grouped:
            row: dict[str, Any] = dict(ref)
            row['ref'] = raw
            row['occurrences'] = 1
            grouped[key] = row
            order.append(key)
        else:
            grouped[key]['occurrences'] = int(grouped[key].get('occurrences') or 1) + 1
    return [grouped[key] for key in order]

def _project_check_group_missing(rows: list[tuple[str, dict[str, str]]]) -> list[dict[str, Any]]:
    grouped: dict[tuple[str, str], dict[str, Any]] = {}
    order: list[tuple[str, str]] = []
    for message, ref in rows:
        raw = _project_check_clean_ref(ref.get('ref', ''))
        target_key = str(ref.get('_target_key') or raw)
        key = (message, target_key)
        if key not in grouped:
            row: dict[str, Any] = dict(ref)
            row['ref'] = raw
            row['message'] = message
            row['occurrences'] = 1
            grouped[key] = row
            order.append(key)
        else:
            grouped[key]['occurrences'] = int(grouped[key].get('occurrences') or 1) + 1
    return [_check_item('error', str(grouped[key]['message']), _project_check_ref_display(grouped[key])) for key in order]

def _without_named_repeats(rows: list[tuple[str, dict[str, str]]], media_items: list[dict[str, Any]]) -> list[tuple[str, dict[str, str]]]:
    """The og:image, twitter:image and JSON-LD of a page name the image its
    tags load or the media check names: missing, it is one row, not another (QA-3)."""
    reported = {row.get('_target_key') for _message, row in rows if not row.get('named')} | {str(item.get('where') or '').lstrip('/') for item in media_items}
    return [(message, row) for message, row in rows if not (row.get('named') and row.get('_target_key') in reported)]

def _project_check_links_elsewhere(external_links: list[dict[str, Any]], info: list[dict[str, Any]]) -> dict[str, Any]:
    """Links to elsewhere are what a website is made of, and nothing is loaded
    from there: one line for the record with the list behind it, where every
    link was a warning of its own (decision of the owner, 17.11.2026)."""
    from .i18n import _
    item = _check_item('info', _('External links in the content: {count}').format(count=len(external_links)), 'public/')
    item['details'] = [_project_check_ref_display(ref) for ref in external_links[:500]]
    info.append(item)
    return item

def _project_check_base_location(config: dict[str, Any]) -> tuple[str, str, str]:
    """Host, folder and scheme of the website's address; a page of http://example.test is read as one of http, not https (PF-5)."""
    try:
        parsed = url_parts(str(config.get('base_url') or ''))
        host = (parsed.netloc or '').lower()
        raw_path = unquote(parsed.path or '/').replace('\\', '/')
        normalized = posixpath.normpath('/' + raw_path.lstrip('/'))
        base_path = '' if normalized in {'/', '/.'} else normalized.rstrip('/')
        return (host, base_path, 'http' if parsed.scheme.lower() == 'http' else 'https')
    except Exception:
        return ('', '', 'https')

def _project_check_local_ref(ref: str, base_host: str='', base_path: str='', folder: str='') -> str | None:
    """Return a local public ref for refs that should exist in public/, else None.

    Normal http(s) links are external. If they point to the configured base_url
    host, they are same-site links and should be checked like /path/ links.
    Protocol-relative same-site links are treated the same.

    The path comes back with query and fragment cut off and its percent
    escapes read once, ready for ``_project_check_public_path(resolved=True)``.
    Reading it there a second time made "%2562ild.png" bild.png, cut
    "bild.png%23fragment" at its "#" and trimmed the space of "bild.png%20":
    ready for links the server answers with 404 (GPRN-L1). A link resolves
    the way an asset does, from ``folder``, the public/ folder of its page:
    reading "%2Fblog/images/bild.png" before deciding that it is relative
    made it the website root and the file (GPRNL-R1).
    """
    raw = _project_check_clean_ref(ref)
    if _project_check_is_ignored_ref(raw):
        return None
    site_path = _project_check_site_path(raw, base_host, base_path, folder)
    if site_path is None or _project_check_leaves_site_folder(site_path, base_path):
        return None
    prefix = str(base_path or '').rstrip('/')
    # Root-relative paths in public/ (404.html) start with the website's
    # folder from the base URL; public/ itself is that folder.
    return site_path[len(prefix):] or '/'

def media_named_by_output(public: Path, config: dict[str, Any]) -> set[str]:
    """The files under images/ and downloads/ that the pages and stylesheets of
    public/ name, read the way the check reads them: percent and CSS escapes
    resolved, relative to the page, own host and website folder counted.
    "Publish only used media" keeps them: it looked for a literal "images/"
    and lost /%69mages/ and url(im\\61ges/) (QA-1, QA-2)."""
    from .theme_styles import css_address_value
    base_host, base_path, base_scheme = _project_check_base_location(config)
    named: set[str] = set()
    for file in public.rglob('*') if public.is_dir() else []:
        if not file.is_file() or file.suffix.lower() not in {'.html', '.css'} or file.relative_to(public).parts[0] in {'images', 'downloads'}:
            continue
        try:
            text = file.read_text(encoding='utf-8')
        except (OSError, UnicodeDecodeError):
            continue
        if file.suffix.lower() == '.css':
            refs = _project_check_css_refs(text, '')
        else:
            assets, links = _project_check_html_refs(text, '')
            refs = [*assets, *links, *_project_check_inline_css_refs(text, '')]
        folder = file.parent.relative_to(public).as_posix()
        for ref in refs:
            raw = ref.get('ref', '')
            value = address_with_base(css_address_value(raw) if ref.get('tag') == 'css' else raw, ref, base_host, base_path, '' if folder == '.' else folder, file.name, base_scheme)
            if _project_check_is_ignored_ref(value):
                continue
            site_path = _project_check_site_path(value, base_host, base_path, '' if folder == '.' else folder)
            if site_path is None or _project_check_leaves_site_folder(site_path, base_path):
                continue
            local_ref = site_path[len(base_path.rstrip('/')):] if base_path else site_path
            target = _project_check_public_path(public, file, local_ref or '/', None, resolved=True)
            try:
                key = target.relative_to(public).as_posix() if target is not None else ''
            except ValueError:
                continue
            if key.split('/', 1)[0] in {'images', 'downloads'}:
                named.add(key)
    return named

def _project_check_known_external_asset(ref: str) -> bool:
    raw = _project_check_clean_ref(ref).lower()
    return _project_check_is_external(raw) and any((marker in raw for marker in PROJECT_CHECK_CDN_MARKERS))

def _project_check_internal_media_missing(project: Path, posts: list[dict[str, Any]], pages: list[dict[str, Any]], *, include_site_media: bool=True) -> list[dict[str, str]]:
    from .config import read_site_config
    from .diagnostics import embedded_media_urls_for
    from .i18n import _
    missing: list[dict[str, str]] = []
    urls = embedded_media_urls_for(project, [*posts, *pages])
    config = read_site_config(project) if include_site_media else {}
    for key in ['social_image', 'favicon', 'header_logo']:
        value = str(config.get(key) or '').strip()
        if value.startswith(('/images/', '/downloads/')):
            urls.add(value)
    for url in sorted(urls):
        clean_url = unquote(str(url).split('#', 1)[0].split('?', 1)[0])
        path = project / 'static' / clean_url.lstrip('/')
        if not path.exists() or not path.is_file():
            missing.append(_check_item('error', _('Missing media file: {url}').format(url=url), str(path.relative_to(project)) if path.exists() else url))
    return missing

def _project_check_open_import_media_notes(project: Path, posts: list[dict[str, Any]], pages: list[dict[str, Any]]) -> list[dict[str, str]]:
    """Surface hidden import media markers that would otherwise disappear in public HTML.

    WordPress/Ghost/external media markers are intentionally stripped from the
    rendered public website so visitors do not see technical placeholders. For
    release/upload checks that must not make the problem invisible: a published
    item with such markers means visible content is missing and still needs
    editorial review.
    """
    from .content import is_public_post, is_public_status
    from .i18n import _
    items: list[dict[str, str]] = []
    for post in posts:
        if not is_public_post(post):
            continue
        count = int(post.get('missing_media_count') or 0)
        if count <= 0:
            continue
        title = str(post.get('title') or post.get('slug') or '').strip()
        text = _('Open import media note in published post: {title}').format(title=title) if count == 1 else _('Open import media notes in published post: {title} ({count})').format(title=title, count=count)
        items.append(_check_item('warning', text, f"content/{post.get('file') or (post.get('slug') or '') + '.md'}"))
    for page in pages:
        if not is_public_status(page.get('status')):
            continue
        count = int(page.get('missing_media_count') or 0)
        if count <= 0:
            continue
        title = str(page.get('title') or page.get('slug') or '').strip()
        text = _('Open import media note in published page: {title}').format(title=title) if count == 1 else _('Open import media notes in published page: {title} ({count})').format(title=title, count=count)
        items.append(_check_item('warning', text, f"pages/{page.get('file') or (page.get('slug') or '') + '.md'}"))
    return items

def _project_check_generated_output(project: Path, public: Path, config: dict[str, Any], posts: list[dict[str, Any]], pages: list[dict[str, Any]], categories: list[str]) -> list[dict[str, Any]]:
    """Validate generated machine-readable and special public files."""
    from .config import strict_json_loads, yes
    from .i18n import _
    from .routing import absolute_url, post_url
    from .site_build import SEARCH_INDEX_FILENAME, feed_count, posts_shown_on, robots_txt_text, search_index_page_urls, sitemap_urls
    from .taxonomy import public_tag_names
    items: list[dict[str, Any]] = []

    def error(text: str, where: str) -> None:
        items.append(_check_item('error', text, where))
    if yes(config.get('search_enabled')):
        path = public / SEARCH_INDEX_FILENAME
        try:
            data = strict_json_loads(path.read_text(encoding='utf-8'))
            if not isinstance(data, dict) or data.get('format') != 'werkstatt-search-v1' or (not isinstance(data.get('items'), list)):
                raise ValueError
            actual = [str(row.get('url') or '') for row in data['items'] if isinstance(row, dict)]
            expected = [post_url(config, post) for post in posts] + search_index_page_urls(config, pages)
            if len(actual) != len(expected) or set(actual) != set(expected):
                error(_('The search index does not contain exactly all public posts and pages.'), f'public/{SEARCH_INDEX_FILENAME}')
            else:
                items.append(_check_item('ok', _('The search index is valid and complete.'), f'public/{SEARCH_INDEX_FILENAME}'))
        except Exception:
            error(_('The search index is not valid Werkstatt search-index JSON.'), f'public/{SEARCH_INDEX_FILENAME}')
    if yes(config.get('rss_enabled')):
        path = public / 'feed.xml'
        try:
            root = ET.fromstring(path.read_text(encoding='utf-8'))
            channel = root.find('channel') if root.tag == 'rss' else None
            found = channel.findall('item') if channel is not None else []
            if channel is None or len(found) != min(feed_count(config), len(posts_shown_on(config, posts, 'feed'))):
                error(_('The RSS feed does not contain the expected public posts.'), 'public/feed.xml')
            else:
                items.append(_check_item('ok', _('The RSS feed is valid and complete.'), 'public/feed.xml'))
        except Exception:
            error(_('The RSS feed is not valid XML.'), 'public/feed.xml')
    sitemap_path = public / 'sitemap.xml'
    try:
        root = ET.fromstring(sitemap_path.read_text(encoding='utf-8'))
        found = [str(node.text or '') for node in root.findall('{http://www.sitemaps.org/schemas/sitemap/0.9}url/{http://www.sitemaps.org/schemas/sitemap/0.9}loc')]
        expected_paths = sitemap_urls(config, posts, set(public_tag_names(posts)), pages, categories)
        base = str(config.get('base_url') or '').rstrip('/')
        expected = [base + url if base else url for url in expected_paths]
        if set(found) != set(expected) or len(found) != len(expected):
            error(_('The sitemap does not contain exactly all expected public URLs.'), 'public/sitemap.xml')
        else:
            items.append(_check_item('ok', _('The sitemap is valid and complete.'), 'public/sitemap.xml'))
    except Exception:
        error(_('The sitemap is not valid XML.'), 'public/sitemap.xml')
    robots_path = public / 'robots.txt'
    try:
        robots = robots_path.read_text(encoding='utf-8')
        expected_rule = 'Allow: /'
        sitemap_ref = absolute_url(config, '/sitemap.xml') or '/sitemap.xml'
        if str(config.get('robots_txt') or '').strip():
            # An own robots.txt holds what its author chose (README).
            if robots != robots_txt_text(config):
                error(_('robots.txt does not match the own robots.txt in the settings.'), 'public/robots.txt')
            else:
                items.append(_check_item('ok', _('robots.txt is valid.'), 'public/robots.txt'))
        elif expected_rule not in robots or f'Sitemap: {sitemap_ref}' not in robots:
            error(_('robots.txt does not contain the expected indexing or sitemap directive.'), 'public/robots.txt')
        else:
            items.append(_check_item('ok', _('robots.txt is valid.'), 'public/robots.txt'))
    except Exception:
        error(_('robots.txt could not be read.'), 'public/robots.txt')
    not_found = public / '404.html'
    try:
        text = not_found.read_text(encoding='utf-8').lower()
        if 'noindex' not in text or '<html' not in text:
            error(_('The 404 page is missing or is not marked noindex.'), 'public/404.html')
        else:
            items.append(_check_item('ok', _('The 404 page exists and is marked noindex.'), 'public/404.html'))
    except Exception:
        error(_('The 404 page could not be read.'), 'public/404.html')
    return items

def _project_check_css_files(public: Path, asset_target: Any, external_assets: list[dict[str, str]], note_missing: Any, leaving_key: Any, public_target_key: Any, public_file_keys: set[str]) -> None:
    """The addresses of every stylesheet in public/, sorted like those of the pages."""
    from .i18n import _
    for file in sorted(public.rglob('*.css')) if public.exists() else []:
        rel_file = file.relative_to(public).as_posix()
        try:
            text = file.read_text(encoding='utf-8')
        except Exception:
            continue
        for ref in _project_check_css_refs(text, rel_file):
            kind, target = asset_target(ref, file)
            if kind == 'external':
                external_assets.append(ref)
            elif kind == 'leaves':
                note_missing(_('A local asset address leaves the website folder.'), ref, leaving_key(ref))
            elif kind == 'local':
                target_key = public_target_key(target)
                if target_key and target_key not in public_file_keys:
                    note_missing(_('Local CSS asset file missing.'), ref, target_key)

def _project_check_link_notes(project: Path, fragment_refs: list[tuple[dict[str, str], str, str]], anchors: dict[str, set[str]]) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Warnings for links to anchors a page does not have (the check looked at
    the file alone, N2-13) and the note on media: with "publish only used
    media" on (the default, DS-1) the files that stay off the website, with
    it off those only unpublished content uses, which go onto it (N2-16)."""
    from .i18n import _
    from .media import media_used_only_unpublished
    anchor_items = [_check_item('warning', _('Internal link points to a missing anchor.'), f"{ref.get('file')}: {ref.get('ref')}") for ref, key, fragment in fragment_refs if fragment and fragment != 'top' and key in anchors and fragment not in anchors[key]]
    from .config import read_site_config, yes
    if yes(read_site_config(project).get('publish_used_media_only')):
        # On, the default (DS-1): name what stays off the website, so a file shared by link only is not missed.
        static = project / 'static'
        stays_off = sorted(('/' + path.relative_to(static).as_posix() for folder in ('images', 'downloads') for path in (static / folder).rglob('*') if path.is_file() and not any(part.startswith('.') for part in path.relative_to(static).parts) and not (project / 'public' / path.relative_to(static)).is_file()))
        notes = [_check_item('info', _('Media files no published content uses stay off the website: {count}.').format(count=len(stays_off)), ', '.join(stays_off[:10]))] if stays_off else []
        return (anchor_items[:40], notes)
    unpublished_only = media_used_only_unpublished(project)
    notes = [_check_item('info', _('Media files used only in unpublished content are part of the website: {count}.').format(count=len(unpublished_only)), ', '.join(unpublished_only[:10]))] if unpublished_only else []
    return (anchor_items[:40], notes)

def _backup_room_warning(project: Path, warnings: list[dict[str, str]]) -> list[dict[str, str]]:
    """A project grown past a backup by files put in by hand, named before its backup fails (NN-03)."""
    from .archives import archive_name_clash, backup_room
    from .i18n import _
    beyond, _grew, words = backup_room(project)
    if clash := archive_name_clash(project):
        warnings.append(_check_item('warning', clash, 'backups/'))
        return warnings[-1:]
    if not beyond:
        return []
    warnings.append(_check_item('warning', _('This project no longer fits into a backup: it holds {count} files with {size} in all, a backup holds at most {max_count} files and {max_size}. Move files out of the project folder, large downloads for example, then back it up.').format(**words), 'backups/'))
    return warnings[-1:]

def check_project(project: Path | str) -> dict[str, Any]:
    """Build and inspect the local project before publishing."""
    from .config import project_path, read_site_config, yes
    from .content import is_future_publication_date, is_public_status, load_pages, load_posts, public_pages, public_posts
    from .defaults import PRIVATE_STATUSES
    from .diagnostics import security_now
    from .i18n import _
    from .routing import archive_url, category_index_url, output_file_for_url, post_url, search_url, tag_index_url, used_categories
    from .site_build import SEARCH_INDEX_FILENAME, build_site
    from .taxonomy import config_with_tag_registry, public_tag_names
    from .theme_styles import css_address_value
    project = project_path(project)
    config = config_with_tag_registry(read_site_config(project), project)
    errors: list[dict[str, str]] = []
    warnings: list[dict[str, str]] = []
    info: list[dict[str, str]] = []
    sections: list[dict[str, Any]] = []
    build_result: dict[str, Any] | None = None
    built = False
    try:
        build_result = build_site(project)
        built = True
        info.append(_check_item('ok', _('Website built successfully.'), 'public/'))
    except Exception as exc:
        errors.append(_check_item('error', _('The website could not be built: {error}').format(error=exc), 'build.py'))
        sections.append({'title': _('Build'), 'status': 'error', 'items': errors[:]})
        return {'ok': False, 'status': 'error', 'message': _('The website is not ready for upload yet because the build fails.'), 'built': False, 'build': None, 'counts': {'errors': len(errors), 'warnings': len(warnings), 'info': len(info)}, 'errors': errors, 'warnings': warnings, 'info': info, 'sections': sections, 'autarky': {'ok': False, 'message': _('Self-sufficiency could not be checked because the build failed.'), 'external_assets': [], 'external_links': []}}
    posts_all = load_posts(project)
    pages_all = load_pages(project)
    posts = public_posts(posts_all)
    pages = public_pages(pages_all)
    draft_posts = [item for item in posts_all if item.get('status') in PRIVATE_STATUSES]
    draft_pages = [item for item in pages_all if item.get('status') in PRIVATE_STATUSES]
    scheduled_posts = [item for item in posts_all if item.get('status') not in PRIVATE_STATUSES and is_future_publication_date(item.get('date'))]
    review_items = [item for item in [*draft_posts, *draft_pages] if item.get('needs_review')]
    from .config import custom_html_problems
    from .foreign_forms import unreadable_date_warnings
    from .rendered_text import refused_address_notes
    from .routing import menu_links_not_online
    # Counted and shown alike: they stand in "Content before publishing" below (HB-40).
    content_notes = [_check_item('warning', text, rel) for text, rel in unreadable_date_warnings(project)]
    content_notes += [_check_item('warning', text, 'site.json') for text in custom_html_problems(config)]
    content_notes += [_check_item('warning', _('Menu item “{label}” is left out of the website, its target is not online: {url}').format(label=item.get('label', ''), url=item.get('url', '')), f'site.json: {menu_key}') for menu_key, item in menu_links_not_online(config, posts_all, pages_all)]
    content_notes += [_check_item('warning', text, rel) for text, rel in refused_address_notes(posts, pages, config)]  # W111-02
    warnings.extend(content_notes)
    public = project / 'public'
    required = ['index.html', 'sitemap.xml', 'robots.txt', '404.html']
    if yes(config.get('rss_enabled')):
        required.append('feed.xml')
    missing_required: list[dict[str, str]] = []
    for rel in required:
        path = public / rel
        if not path.exists():
            missing_required.append(_check_item('error', _('Required file missing: public/{rel}').format(rel=rel), rel))
    errors.extend(missing_required)
    output_items: list[dict[str, str]] = []
    if (public / 'index.html').exists():
        output_items.append(_check_item('ok', _('Home page present.'), 'public/index.html'))
    if yes(config.get('archive_enabled')):
        rel = output_file_for_url(public, archive_url(config)).relative_to(public).as_posix()
        level = 'ok' if (public / rel).exists() else 'error'
        item = _check_item(level, _('Archive page present.') if level == 'ok' else _('The archive is enabled but the archive page is missing.'), f'public/{rel}')
        output_items.append(item)
        if level == 'error':
            errors.append(item)
    if yes(config.get('tags_enabled')):
        rel = output_file_for_url(public, tag_index_url(config)).relative_to(public).as_posix()
        level = 'ok' if (public / rel).exists() else 'error'
        item = _check_item(level, _('Tag index present.') if level == 'ok' else _('Tags are enabled but the tag index is missing.'), f'public/{rel}')
        output_items.append(item)
        if level == 'error':
            errors.append(item)
    if yes(config.get('search_enabled')):
        rel = output_file_for_url(public, search_url(config)).relative_to(public).as_posix()
        level = 'ok' if (public / rel).exists() else 'error'
        item = _check_item(level, _('Search page present.') if level == 'ok' else _('The search is enabled but the search page is missing.'), f'public/{rel}')
        output_items.append(item)
        if level == 'error':
            errors.append(item)
        level = 'ok' if (public / SEARCH_INDEX_FILENAME).exists() else 'error'
        item = _check_item(level, _('Search index present.') if level == 'ok' else _('The search is enabled but the search index is missing.'), f'public/{SEARCH_INDEX_FILENAME}')
        output_items.append(item)
        if level == 'error':
            errors.append(item)
    categories = used_categories(posts, config)
    if yes(config.get('category_enabled')):
        rel = output_file_for_url(public, category_index_url(config)).relative_to(public).as_posix()
        level = 'ok' if (public / rel).exists() else 'error'
        item = _check_item(level, _('Category index present.') if level == 'ok' else _('Categories are enabled but the category index is missing.'), f'public/{rel}')
        output_items.append(item)
        if level == 'error':
            errors.append(item)
    for post in posts:
        rel = output_file_for_url(public, post_url(config, post)).relative_to(public).as_posix()
        if not (public / rel).exists():
            item = _check_item('error', _('Post page missing: {title}').format(title=post.get('title') or post.get('slug')), f'public/{rel}')
            errors.append(item)
            output_items.append(item)
    for page in pages:
        rel = output_file_for_url(public, f"/{page['slug']}/").relative_to(public).as_posix()
        if not (public / rel).exists():
            item = _check_item('error', _('Page missing: {title}').format(title=page.get('title') or page.get('slug')), f'public/{rel}')
            errors.append(item)
            output_items.append(item)
    if not posts and (not pages):
        item = _check_item('warning', _('There are no published posts or pages yet.'), 'content/, pages/')
        warnings.append(item)
        output_items.append(item)
    # Without the public address the sitemap, robots.txt and the feed can only
    # carry relative addresses. Building locally works anyway, so this is a
    # warning before uploading, not an error.
    base = url_parts(str(config.get('base_url') or '').strip())
    if base.scheme not in ('http', 'https') or not base.netloc:
        item = _check_item('warning', _('No public web address (base URL) is set yet. The sitemap, robots.txt and the RSS feed then contain only relative addresses, which search engines and feed readers do not accept. Enter it under Design → Website before uploading.'), 'site.json: base_url')
        warnings.append(item)
        output_items.append(item)
    for warning in (build_result or {}).get('warnings', []) or []:
        item = _check_item('warning', str(warning), 'URLs')
        warnings.append(item)
        output_items.append(item)
    missing_theme = str((build_result or {}).get('theme_missing') or '')
    if missing_theme:
        item = _check_item('warning', _('Built with the Werkstatt theme because the chosen theme "{name}" is missing.').format(name=missing_theme), f'themes-local/{missing_theme}')
        warnings.append(item)
        output_items.append(item)
    generated_items = _project_check_generated_output(project, public, config, posts, pages, categories)
    generated_errors = [item for item in generated_items if item.get('level') == 'error']
    errors.extend(generated_errors)
    output_items.extend(generated_items)
    sections.append({'title': _('Public output'), 'status': _check_severity(True, [i for i in output_items if i.get('level') == 'warning'], [i for i in output_items if i.get('level') == 'error']), 'items': output_items or [_check_item('ok', _('All expected public files are present.'), 'public/')]})
    readiness_items: list[dict[str, Any]] = []
    if draft_posts:
        readiness_items.append(_check_item('info', _('Drafts are not published: 1 post.') if len(draft_posts) == 1 else _('Drafts are not published: {count} posts.').format(count=len(draft_posts)), 'content/'))
    if draft_pages:
        readiness_items.append(_check_item('info', _('Drafts are not published: 1 page.') if len(draft_pages) == 1 else _('Drafts are not published: {count} pages.').format(count=len(draft_pages)), 'pages/'))
    if scheduled_posts:
        readiness_items.append(_check_item('info', _('Scheduled posts remain hidden until their publication date: {count}.').format(count=len(scheduled_posts)), 'content/'))
    if review_items:
        item = _check_item('warning', _('Unpublished content still needs review: {count}.').format(count=len(review_items)), 'content/, pages/')
        readiness_items.append(item)
        warnings.append(item)
    # Only what the scheduled posts use; favicon, logo and social image are checked below (F-18).
    scheduled_missing = _project_check_internal_media_missing(project, scheduled_posts, [], include_site_media=False)
    if scheduled_missing:
        item = _check_item('warning', _('Scheduled posts reference missing media: {count}.').format(count=len(scheduled_missing)), 'content/')
        readiness_items.append(item)
        warnings.append(item)
    readiness_items.extend(content_notes + _backup_room_warning(project, warnings))
    if not readiness_items:
        readiness_items.append(_check_item('ok', _('No unpublished or scheduled content is pending.'), 'content/, pages/'))
    if str(config.get('custom_head_html') or '').strip() or str(config.get('custom_body_html') or '').strip():
        readiness_items.append(_check_item('info', _('Custom HTML is active on every page.'), 'site.json'))
    sections.append({'title': _('Content before publishing'), 'status': _check_severity(True, [i for i in readiness_items if i.get('level') == 'warning'], []), 'items': readiness_items})
    media_items = _project_check_internal_media_missing(project, posts, pages)
    import_media_items = _project_check_open_import_media_notes(project, posts_all, pages_all)
    open_import_media_notes = sum((int(item.get('missing_media_count') or 0) for item in posts if item.get('missing_media_count')))
    open_import_media_notes += sum((int(item.get('missing_media_count') or 0) for item in pages if item.get('missing_media_count') and is_public_status(item.get('status'))))
    errors.extend(media_items)
    warnings.extend(import_media_items)
    html_asset_refs: list[dict[str, str]] = []
    html_link_refs: list[dict[str, str]] = []
    local_missing_refs: list[tuple[str, dict[str, str]]] = []
    external_assets: list[dict[str, str]] = []
    external_links: list[dict[str, str]] = []
    base_host, base_path, base_scheme = _project_check_base_location(config)
    public_file_keys = {path.relative_to(public).as_posix() for path in public.rglob('*') if path.is_file()} if public.exists() else set()

    def public_target_key(target: Path | None) -> str:
        if target is None:
            return ''
        try:
            return target.relative_to(public).as_posix()
        except Exception:
            return ''
    def asset_target(ref: dict[str, str], file: Path) -> tuple[str, Path | None]:
        """('ignored' | 'external' | 'leaves' | 'local', public file) of an asset address in ``file``.

        A CSS address is shown as written and resolved as what it names,
        its escapes read: "/images/\\62 ild.png" is /images/bild.png (GPR-03).
        """
        raw = ref.get('ref', '')
        folder = file.parent.relative_to(public).as_posix()
        value = address_with_base(css_address_value(raw) if ref.get('tag') == 'css' else raw, ref, base_host, base_path, '' if folder == '.' else folder, file.name, base_scheme)
        if _project_check_is_ignored_ref(value):
            return ('ignored', None)
        site_path = _project_check_site_path(value, base_host, base_path, '' if folder == '.' else folder)
        if site_path is None:
            return ('external' if _project_check_is_external(value) else 'ignored', None)
        if _project_check_leaves_site_folder(site_path, base_path):
            return ('leaves', None)
        local_ref = site_path[len(base_path.rstrip('/')):] if base_path else site_path
        return ('local', _project_check_public_path(public, file, local_ref or '/', public_file_keys, resolved=True))

    def note_missing(message: str, ref: dict[str, str], target_key: str) -> None:
        row = dict(ref)
        row['_target_key'] = target_key
        local_missing_refs.append((message, row))

    def leaving_key(ref: dict[str, str]) -> str:
        """One row per address and place it is written in, across pages: tag, attribute and address."""
        return f"{ref.get('tag') or ''}[{ref.get('attr') or ''}] " + _project_check_clean_ref(ref.get('ref', ''))
    html_files = sorted((path for path in public.rglob('*.html'))) if public.exists() else []
    anchors: dict[str, set[str]] = {}
    fragment_refs: list[tuple[dict[str, str], str, str]] = []
    for file in html_files:
        rel_file = file.relative_to(public).as_posix()
        try:
            text = file.read_text(encoding='utf-8')
        except Exception:
            continue
        anchors[rel_file] = _project_check_anchor_ids(text)
        asset_refs, link_refs = _project_check_html_refs(text, rel_file)
        asset_refs.extend(_project_check_inline_css_refs(text, rel_file))
        html_asset_refs.extend(asset_refs)
        html_link_refs.extend(link_refs)
        for ref in asset_refs:
            kind, target = asset_target(ref, file)
            if kind == 'external':
                external_assets.append(ref)
            elif kind == 'leaves':
                note_missing(_('A local asset address leaves the website folder.'), ref, leaving_key(ref))
            elif kind == 'local':
                target_key = public_target_key(target)
                if target_key and target_key not in public_file_keys:
                    note_missing(_('Local asset file missing.'), ref, target_key)
        for ref in link_refs:
            raw = address_with_base(ref.get('ref', ''), ref, base_host, base_path, '' if file.parent == public else file.parent.relative_to(public).as_posix(), file.name, base_scheme)
            if raw.startswith('#'):
                fragment_refs.append((ref, rel_file, unquote(raw[1:])))
            if _project_check_is_ignored_ref(raw):
                continue
            folder = file.parent.relative_to(public).as_posix()
            local_ref = _project_check_local_ref(raw, base_host, base_path, '' if folder == '.' else folder)
            if local_ref is None:
                if _project_check_is_external(raw) and not ref.get('named'):
                    external_links.append(ref)
                continue
            clean = local_ref
            target = _project_check_public_path(public, file, local_ref, public_file_keys, resolved=True)
            target_key = public_target_key(target)
            if '#' in raw and target_key in public_file_keys:
                fragment_refs.append((ref, target_key, unquote(raw.split('#', 1)[1])))
            if target_key and target_key not in public_file_keys:
                row = dict(ref)
                row['_target_key'] = target_key
                if clean.startswith(('/images/', '/downloads/')) or '/downloads/' in clean or '/images/' in clean:
                    message = _('Linked local media/download file missing.')
                elif _project_check_is_external(ref.get('ref', '')):
                    # Written with the own host: a second website in a subfolder may answer there, which Werkstatt
                    # cannot know. A link to elsewhere, not a missing page that keeps the website from being ready (HB-49).
                    if not ref.get('named'):
                        external_links.append(ref)
                    continue
                else:
                    message = _('Internal link points to a missing target.')
                local_missing_refs.append((message, row))
    _project_check_css_files(public, asset_target, external_assets, note_missing, leaving_key, public_target_key, public_file_keys)
    local_missing = _project_check_group_missing(_without_named_repeats(local_missing_refs, media_items))
    errors.extend(local_missing)
    media_section_items = media_items + local_missing + import_media_items
    anchor_items, unpublished_items = _project_check_link_notes(project, fragment_refs, anchors)
    warnings.extend(anchor_items)
    info.extend(unpublished_items)
    media_section_items.extend(anchor_items + unpublished_items)
    if import_media_items:
        media_section_items.insert(0, _check_item('warning', _('Published content still contains import notes for media that was not imported. These images/media are missing from the public output and should be checked or removed before uploading.'), 'content/, pages/'))
    sections.append({'title': _('Media and downloads'), 'status': _check_severity(True, [i for i in media_section_items if i.get('level') == 'warning'], [i for i in media_section_items if i.get('level') == 'error']), 'items': media_section_items or [_check_item('ok', _('No open import media notes found in published content.'), 'content/, pages/'), _check_item('ok', _('All detected local media and downloads are present.'), 'static/')]})
    external_assets = _project_check_group_refs(external_assets)
    external_links = _project_check_group_refs(external_links)
    autarky_items: list[dict[str, str]] = []
    if external_assets:
        for ref in external_assets[:40]:
            item = _check_item('error' if _project_check_known_external_asset(ref.get('ref', '')) else 'warning', _('External asset source found.'), _project_check_ref_display(ref))
            autarky_items.append(item)
            if item['level'] == 'error':
                errors.append(item)
            else:
                warnings.append(item)
        if len(external_assets) > 40:
            item = _check_item('warning', _('Additional external asset sources: {count}').format(count=len(external_assets) - 40), 'public/')
            warnings.append(item)
            autarky_items.append(item)
    else:
        autarky_items.append(_check_item('ok', _('No external scripts, stylesheets, fonts or media sources found in the built website.'), 'public/'))
    if external_links:
        autarky_items.append(_project_check_links_elsewhere(external_links, info))
    sections.append({'title': _('Self-sufficiency'), 'status': _check_severity(True, [i for i in autarky_items if i.get('level') == 'warning'], [i for i in autarky_items if i.get('level') == 'error']), 'items': autarky_items})
    public_files = public_file_keys
    counts = {'posts_public': len(posts), 'pages_public': len(pages), 'posts_draft': len(draft_posts), 'pages_draft': len(draft_pages), 'posts_scheduled': len(scheduled_posts), 'needs_review': len(review_items), 'scheduled_missing_media': len(scheduled_missing), 'categories': len(categories), 'tags': len(public_tag_names(posts)), 'public_files': len(public_file_keys), 'html_files': len(html_files), 'external_assets': len(external_assets), 'external_links': len(external_links), 'missing_local_assets': len(media_items) + len(local_missing), 'open_import_media_notes': open_import_media_notes, 'errors': len(errors), 'warnings': len(warnings), 'info': len(info)}
    ok = not errors
    if ok and (not warnings):
        message = _('The website builds, public/ is ready and the output is fully local/self-sufficient.')
        status = 'ready'
    elif ok:
        message = _('The website builds and public/ is ready, but there are notes you should review before uploading.')
        status = 'warnings'
    else:
        message = _('The website is not ready for upload yet. Please fix the errors and check again.')
        status = 'error'
    return {'ok': ok, 'status': status, 'message': message, 'built': built, 'build': build_result, 'counts': counts, 'errors': errors, 'warnings': warnings, 'info': info, 'sections': sections, 'checked_at': security_now(), 'autarky': {'ok': not external_assets, 'message': _('No external assets found.') if not external_assets else _('External asset sources found.'), 'external_assets': external_assets, 'external_links': external_links}}

def _stability_source_external_markers(project: Path) -> list[dict[str, str]]:
    """Find obvious external asset markers in editable/local source files.

    Normal links in content are allowed; this is meant to catch accidentally added
    CDN/fonts/script references in UI, templates, themes or custom CSS.
    """
    markers = ['cdn.', 'cdnjs', 'jsdelivr', 'unpkg', 'googleapis', 'gstatic', 'typekit', 'fontawesome', 'bootstrapcdn', 'analytics', 'googletagmanager']
    roots = ['werkstatt-ui', 'templates', 'themes', 'themes-local', 'static/custom.css']
    hits: list[dict[str, str]] = []
    for root in roots:
        base = project / root
        paths: list[Path]
        if base.is_file():
            paths = [base]
        elif base.is_dir():
            paths = [x for x in base.rglob('*') if x.is_file() and x.suffix.lower() in {'.html', '.css', '.js', '.svg'}]
        else:
            paths = []
        for path in paths:
            try:
                text = path.read_text(encoding='utf-8', errors='ignore').lower()
            except Exception:
                continue
            for marker in markers:
                if marker in text:
                    hits.append({'file': path.relative_to(project).as_posix(), 'marker': marker})
                    break
    return hits

def _stability_item(level: str, title: str, text: str='', where: str='') -> dict[str, str]:
    return {'level': level, 'title': title, 'text': text, 'where': where}

def data_loss_guard_check(project: Path | str) -> dict[str, Any]:
    from .config import project_path
    from .content import content_slug_sets, load_pages, load_posts, pages_dir
    from .i18n import _
    project = project_path(project)
    errors: list[str] = []
    warnings: list[str] = []
    ok: list[str] = []
    sets = content_slug_sets(project)
    duplicate_cross = sorted(sets.get('posts', set()) & sets.get('pages', set()))
    if duplicate_cross:
        errors.append(_('Project-wide slug collisions between posts and pages: ') + ', '.join(duplicate_cross[:20]))
    else:
        ok.append(_('No slug collisions between posts and pages found.'))
    for kind, label, folder, loader in [('posts', _('Posts'), project / 'content', load_posts), ('pages', _('Pages'), pages_dir(project), load_pages)]:
        seen: dict[str, str] = {}
        duplicates: list[str] = []
        for item in loader(project):
            slug = str(item.get('slug') or '').strip()
            file_name = str(item.get('file') or f'{slug}.md')
            if slug in seen:
                duplicates.append(slug)
            seen[slug] = file_name
            target = folder / f'{slug}.md'
            if slug and (not target.exists()):
                warnings.append(_('{label}: slug “{slug}” does not clearly match an existing Markdown file.').format(label=label, slug=slug))
        if duplicates:
            errors.append(_('{label}: duplicate slugs found: ').format(label=label) + ', '.join(sorted(set(duplicates))[:20]))
        else:
            ok.append(_('{label}: slugs are unique.').format(label=label))
    return {'ok': not errors, 'errors': errors, 'warnings': warnings, 'ok_checks': ok, 'counts': {'posts': len(sets.get('posts', set())), 'pages': len(sets.get('pages', set())), 'cross_slug_conflicts': len(duplicate_cross)}}

def check_stability(project: Path | str) -> dict[str, Any]:
    """Run a non-destructive status check of the whole project.

    The check intentionally avoids creating backups/imports. It verifies the current
    project can build, inspects the publication check, checks local package hygiene
    and returns a human-readable stability report for the UI.
    """
    from .config import project_path
    from .content import load_pages, load_posts
    from .diagnostics import list_security_files
    from .i18n import _
    from .media import list_media
    from .version import APP_VERSION
    project = project_path(project)
    errors: list[dict[str, str]] = []
    warnings: list[dict[str, str]] = []
    ok_items: list[dict[str, str]] = []
    required_dirs = ['content', 'pages', 'static', 'static/images', 'static/downloads', 'templates', 'themes', 'themes-local', 'werkstatt-ui']
    for rel in required_dirs:
        path = project / rel
        if path.exists() and path.is_dir():
            ok_items.append(_stability_item('ok', _('Folder present: {rel}').format(rel=rel), where=rel))
        else:
            item = _stability_item('error', _('Folder missing: {rel}').format(rel=rel), _('Werkstatt needs this folder.'), rel)
            errors.append(item)
    source_hits = _stability_source_external_markers(project)
    if source_hits:
        for hit in source_hits[:20]:
            warnings.append(_stability_item('warning', _('Possible external asset reference in the source package'), hit.get('marker', ''), hit.get('file', '')))
    else:
        ok_items.append(_stability_item('ok', _('No CDN/font/analytics markers found in UI, templates, themes or custom CSS.'), where=_('Self-sufficiency')))
    guard = data_loss_guard_check(project)
    for msg in guard.get('errors') or []:
        errors.append(_stability_item('error', _('Data-loss guard reports a slug conflict'), msg, _('Content')))
    for msg in guard.get('warnings') or []:
        warnings.append(_stability_item('warning', _('Data-loss guard reports a note'), msg, _('Content')))
    for msg in guard.get('ok_checks') or []:
        ok_items.append(_stability_item('ok', msg, where=_('Data-loss guard')))
    project_check: dict[str, Any]
    try:
        project_check = check_project(project)
        if project_check.get('ok'):
            ok_items.append(_stability_item('ok', _('The publish check passes.'), project_check.get('message', ''), 'public/'))
            if project_check.get('warnings'):
                warnings.append(_stability_item('warning', _('The publish check contains notes.'), _('{count} note(s)').format(count=len(project_check.get('warnings') or [])), 'public/'))
        else:
            errors.append(_stability_item('error', _('The publish check reports errors.'), project_check.get('message', ''), 'public/'))
    except Exception as exc:
        project_check = {'ok': False, 'status': 'error', 'message': str(exc), 'counts': {}}
        errors.append(_stability_item('error', _('The publish check could not be run.'), str(exc), 'public/'))
    safety = list_security_files(project)
    report_groups: dict[str, int] = {'backup': 0, 'export': 0, 'restore': 0, 'import': 0, 'check': 0, 'other': 0}
    for row in safety.get('reports', []):
        group = str(row.get('report_group') or 'other')
        report_groups[group] = report_groups.get(group, 0) + 1
    counts = {'errors': len(errors), 'warnings': len(warnings), 'ok': len(ok_items), 'posts': len(load_posts(project)), 'pages': len(load_pages(project)), 'media': len(list_media(project)), 'backups': len(safety.get('backups', [])), 'exports': len(safety.get('exports', [])), 'reports': len(safety.get('reports', [])), 'report_backups': report_groups.get('backup', 0), 'report_exports': report_groups.get('export', 0), 'report_restores': report_groups.get('restore', 0), 'report_imports': report_groups.get('import', 0), 'report_checks': report_groups.get('check', 0), 'slug_conflicts': int((guard.get('counts') or {}).get('cross_slug_conflicts') or 0)}
    status = 'ready' if not errors and (not warnings) else 'warnings' if not errors else 'error'
    message = _('The stability report found no errors or notes.') if status == 'ready' else _('The project is usable, but the notes should be reviewed.') if status == 'warnings' else _('The stability report found errors that should be fixed.')
    return {'ok': not errors, 'status': status, 'message': message, 'version': APP_VERSION, 'checked_at': _dt.datetime.now().isoformat(timespec='seconds'), 'counts': counts, 'items': {'ok': ok_items, 'warnings': warnings, 'errors': errors}, 'project_check_summary': {'ok': bool(project_check.get('ok')), 'status': project_check.get('status', ''), 'message': project_check.get('message', ''), 'counts': project_check.get('counts', {})}, 'recent_reports': (safety.get('reports', []) or [])[:5]}

def check_full_run(project: Path | str) -> dict[str, Any]:
    """Run the complete local workflow once: build, checks, backup and export.

    This is intentionally explicit in the UI: it builds the site, runs the
    publication and stability checks, creates a fresh backup and a project export,
    then stores a report. It does not edit content, import anything or restore
    anything automatically.
    """
    from .archives import create_backup, create_export
    from .config import project_path
    from .content import load_pages, load_posts
    from .diagnostics import list_security_files
    from .i18n import _
    from .media import list_media
    from .site_build import build_site
    from .version import APP_VERSION
    project = project_path(project)
    started_at = _dt.datetime.now().isoformat(timespec='seconds')
    errors: list[dict[str, str]] = []
    warnings: list[dict[str, str]] = []
    items: list[dict[str, str]] = []

    def add(level: str, text: str, where: str='', bucket: list[dict[str, str]] | None=None, section: str='auto') -> dict[str, str]:
        item = {'level': level, 'text': text, 'where': where, 'section': section}
        items.append(item)
        if bucket is not None:
            bucket.append(item)
        return item
    build_result: dict[str, Any] | None = None
    project_check: dict[str, Any] | None = None
    stability: dict[str, Any] | None = None
    backup: dict[str, Any] | None = None
    export: dict[str, Any] | None = None
    try:
        build_result = build_site(project)
        add('ok', _('Website built successfully.'), 'build.py')
        for warning in (build_result.get('warnings') or [])[:10]:
            add('warning', str(warning), 'Build', warnings)
    except Exception as exc:
        add('error', _('Build failed: {error}').format(error=exc), 'build.py', errors)
    try:
        project_check = check_project(project)
        if project_check.get('ok'):
            level = 'warning' if project_check.get('status') == 'warnings' else 'ok'
            add(level, project_check.get('message') or _('Publish check completed.'), 'public/', warnings if level == 'warning' else None)
        else:
            add('error', project_check.get('message') or _('The publish check reports errors.'), 'public/', errors)
    except Exception as exc:
        add('error', _('The publish check could not be run: {error}').format(error=exc), 'public/', errors)
    try:
        stability = check_stability(project)
        if stability.get('ok'):
            level = 'warning' if stability.get('status') == 'warnings' else 'ok'
            add(level, stability.get('message') or _('Stability report completed.'), _('Stability'), warnings if level == 'warning' else None)
        else:
            add('error', stability.get('message') or _('The stability report reports errors.'), _('Stability'), errors)
    except Exception as exc:
        add('error', _('Stability report could not be run: {error}').format(error=exc), _('Stability'), errors)
    try:
        backup = create_backup(project, 'full-run-check')
        add('ok', _('Fresh backup created: {file}').format(file=backup.get('file', '')), 'backups/')
    except Exception as exc:
        add('error', _('Backup could not be created: {error}').format(error=exc), 'backups/', errors)
    try:
        export = create_export(project, 'project')
        add('ok', _('Fresh project export created: {file}').format(file=export.get('file', '')), 'exports/')
    except Exception as exc:
        add('error', _('Project export could not be created: {error}').format(error=exc), 'exports/', errors)
    safety = list_security_files(project)
    counts = {'errors': len(errors), 'warnings': len(warnings), 'steps': len(items), 'posts': len(load_posts(project)), 'pages': len(load_pages(project)), 'media': len(list_media(project)), 'backups': len(safety.get('backups', [])), 'exports': len(safety.get('exports', [])), 'reports': len(safety.get('reports', [])), 'backup_created': 1 if backup else 0, 'export_created': 1 if export else 0}
    status = 'ready' if not errors and (not warnings) else 'warnings' if not errors else 'error'
    message = _('Full run finished: build, checks, backup and export look good.') if status == 'ready' else _('Full run finished with notes; please review them.') if status == 'warnings' else _('The full run found errors that should be fixed.')
    sections = [{'title': _('Automatic run'), 'status': 'error' if errors else 'warning' if warnings else 'ok', 'items': items}]
    return {'ok': not errors, 'status': status, 'kind': 'full_run', 'message': message, 'version': APP_VERSION, 'started_at': started_at, 'finished_at': _dt.datetime.now().isoformat(timespec='seconds'), 'counts': counts, 'errors': errors, 'warnings': warnings, 'sections': sections, 'backup': backup, 'export': export, 'build': build_result, 'project_check_summary': {'ok': bool(project_check and project_check.get('ok')), 'status': (project_check or {}).get('status', ''), 'message': (project_check or {}).get('message', ''), 'counts': (project_check or {}).get('counts', {})}, 'stability_summary': {'ok': bool(stability and stability.get('ok')), 'status': (stability or {}).get('status', ''), 'message': (stability or {}).get('message', ''), 'counts': (stability or {}).get('counts', {})}}

def write_check_report(project: Path | str, kind: str, data: dict[str, Any]) -> dict[str, Any]:
    """Persist a readable check report without hiding a successful check on I/O errors."""
    from .archive_io import atomic_write_text
    from .config import project_path
    from .diagnostics import security_dir, security_kind_label, security_now, security_stamp, unique_report_path
    from .i18n import _
    project = project_path(project)
    now = security_now()
    safe_kind = str(kind or 'check').strip().lower() or 'check'
    report = dict(data or {})
    report['kind'] = safe_kind
    report.setdefault('created_at', now)
    report.setdefault('finished_at', now)
    report.setdefault('message', str(report.get('message') or security_kind_label(safe_kind)))
    try:
        folder = security_dir(project, 'checks')
        path = unique_report_path(folder, f"werkstatt-{safe_kind.replace('_', '-')}-{security_stamp()}")
        report['report'] = str(path)
        report['report_name'] = path.name
        report['report_group'] = 'check'
        atomic_write_text(path, json.dumps(report, ensure_ascii=False, indent=2) + '\n')
    except Exception as exc:
        report.pop('report', None)
        report.pop('report_name', None)
        report.pop('report_group', None)
        report['report_error'] = _('The check report could not be saved: {error}').format(error=exc)
    return report
