"""Media inventory, reference analysis, and deletion."""

from __future__ import annotations




import re


import posixpath


import time
from pathlib import Path
from typing import Any
from urllib.parse import unquote

from .html_reading import html_unescape
from .domain import safe_urlparse
from .locking import _synchronized

def _format_size(num: int) -> str:
    n = float(num or 0)
    for unit in ['B', 'KB', 'MB', 'GB']:
        if n < 1024 or unit == 'GB':
            return f'{n:.0f} {unit}' if unit == 'B' else f'{n:.1f} {unit}'
        n /= 1024
    return str(num)
MEDIA_REF_ATTR_RE = re.compile('(?:src|href)\\s*=\\s*["\']([^"\']+)["\']', re.I)
MEDIA_REF_MARKDOWN_RE = re.compile('\\[[^\\]]*\\]\\(([^)\\s"\']+)')
MEDIA_REF_CSS_URL_RE = re.compile('url\\(\\s*["\']?([^"\')\\s]+)["\']?\\s*\\)', re.I)
MEDIA_REF_DIRECT_RE = re.compile('(?<![\\w/])(/(?:images|downloads)/[^\\s"\'`<>),}]+)', re.I)

def _normal_media_usage_url(value: Any, base_url: str='', decoded: bool=False) -> str:
    """/images/… or /downloads/… a value names, else ''. A ``decoded`` value
    is an address as the browser reads it: quotes in it are part of it, only
    blanks and controls at the ends and tabs inside fall away (PD-1). Text
    a link may be found in is read more loosely, to be on the safe side."""
    if decoded:
        from .check_refs import URL_EDGE
        raw = re.sub('[\t\n\r]', '', str(value or '').strip(URL_EDGE))
    else:
        raw = html_unescape(str(value or '').strip().strip('"\''))
    if not raw:
        return ''
    from .routing import _same_site_address
    parsed = safe_urlparse(raw)
    if parsed.scheme and parsed.scheme not in {'http', 'https'}:
        return ''
    path = parsed.path if parsed.scheme or parsed.path else raw
    if parsed.netloc:
        # The site's own host as the build reads it: with its default port or
        # the other scheme it is the same file (N3-C).
        base = safe_urlparse(str(base_url or '').strip())
        if not base.netloc or not _same_site_address(parsed, base):
            return ''
        base_path = posixpath.normpath(base.path or '/')
        if base_path not in {'', '/', '.'}:
            prefix = '/' + base_path.strip('/')
            if path == prefix:
                path = '/'
            elif path.startswith(prefix + '/'):
                path = path[len(prefix):]
    path = unquote(path.split('#', 1)[0].split('?', 1)[0])
    if not path.startswith('/'):
        return ''
    clean = posixpath.normpath(path)
    if not clean.startswith(('/images/', '/downloads/')) or '..' in clean.split('/'):
        return ''
    return clean

def _iter_local_media_refs(text: str, base_url: str='') -> list[str]:
    source = str(text or '')
    refs: list[str] = []
    seen: set[str] = set()

    def add(raw: str) -> None:
        url = _normal_media_usage_url(raw, base_url)
        if url and url not in seen:
            seen.add(url)
            refs.append(url)
    for regex in (MEDIA_REF_ATTR_RE, MEDIA_REF_MARKDOWN_RE, MEDIA_REF_CSS_URL_RE, MEDIA_REF_DIRECT_RE):
        for match in regex.finditer(source):
            add(match.group(1))
    return refs

def rendered_media_refs(markdown: str) -> tuple[str, ...]:
    """Every src and href of the HTML the website gets from this Markdown,
    decoded once, as the browser reads it. The renderer takes a target in <…>,
    after blanks, across lines or with %-escapes; a regex of its own did not,
    and a picture used so counted as unused, could go to the trash and stayed
    out of an export (ST-02)."""
    from .rendered_text import rendered_reading
    return rendered_reading(markdown)[1]

def markdown_media_urls(markdown: str, base_url: str='') -> list[str]:
    """The media a post or page text names: what the website gets from it,
    and on the safe side every path the text mentions besides (HB-7)."""
    urls = dict.fromkeys(_iter_local_media_refs(markdown, base_url))
    urls.update(dict.fromkeys(url for url in (_normal_media_usage_url(ref, base_url, decoded=True) for ref in rendered_media_refs(markdown)) if url))
    return list(urls)

def _local_theme_stylesheets(project: Path, strict: bool=False) -> list[tuple[str, str]]:
    """(Theme name, CSS) of every own theme, as far as it can be read.

    A broken byte leaves the addresses around it readable. strict reports a file
    that cannot be read at all, whose addresses nobody can know.
    """
    from .config import THEME_ORDER
    root = project / 'themes-local'
    sheets: list[tuple[str, str]] = []
    if not root.is_dir() or root.is_symlink():
        return sheets
    for child in sorted(root.iterdir(), key=lambda item: item.name):
        css = child / 'theme.css'
        try:
            if child.name in THEME_ORDER or child.is_symlink() or not child.is_dir() or css.is_symlink() or not css.is_file() or css.stat().st_size > 2 * 1024 * 1024:
                continue
            sheets.append((child.name, css.read_bytes().decode('utf-8', errors='replace')))
        except OSError:
            if strict:
                raise
    return sheets

def media_used_only_unpublished(project: Path | str) -> list[str]:
    """Media files that unpublished posts and pages alone use. They go into
    the website like every file (README); the check names them (N2-16)."""
    return sorted(set(_collect_used_media(project)) - set(_collect_used_media(project, public_only=True)))

def _collect_used_media(project: Path | str, strict: bool=False, public_only: bool=False) -> dict[str, set[str]]:
    """Where each media file is used. strict refuses when a stylesheet cannot be
    read: before removing a file, an unknown use is not the same as no use."""
    from .config import project_path, read_site_config
    from .content import is_public_post, is_public_status, load_pages, load_posts
    from .check_refs import inline_css_of_html
    from .theme_styles import custom_css
    project = project_path(project)
    used: dict[str, set[str]] = {}
    cfg = read_site_config(project)
    base_url = str(cfg.get('base_url') or '')

    def add(url: Any, where: str) -> None:
        clean = _normal_media_usage_url(url, base_url)
        if not clean:
            return
        used.setdefault(clean, set()).add(where)

    def add_text_refs(text: str, where: str, markdown: bool=False) -> None:
        from .check_refs import _project_check_html_refs, _project_check_inline_css_refs
        from .theme_styles import css_address_value
        # Both give the file path already, decoded once: read as an address
        # again, a file named a%20b.png counted as "a b.png" (PN-5).
        for ref in markdown_media_urls(text, base_url) if markdown else _iter_local_media_refs(text, base_url):
            used.setdefault(ref, set()).add(where)
        # Every way HTML names a file, read like the check and the build read
        # it: a meta image, srcset, an SVG image, /%69mages/ (QA-3). A file
        # used so went into the trash with "delete unused media".
        assets, links = _project_check_html_refs(str(text or ''), where)
        for ref in [*assets, *links, *_project_check_inline_css_refs(str(text or ''), where)]:
            raw = str(ref.get('ref') or '')
            add(css_address_value(raw) if ref.get('tag') == 'css' else raw, where)

    def add_css_refs(css: str, where: str) -> None:
        from .theme_styles import css_addresses, css_address_value
        add_text_refs(css, where)
        # The addresses the build reads: a string in image-set() is one too,
        # and only the address itself gets "/%69mages/" decoded (GPA-R2).
        # What they name: escapes read ("/im\61ges/" is "/images/", GPR-03),
        # and a relative address counted from assets/, where the built
        # stylesheets lie ("../%69mages/" is "/images/", GPR-02).
        for _kind, address in css_addresses(css):
            value = css_address_value(address)
            if value and not value.startswith('/') and not safe_urlparse(value).scheme:
                value = posixpath.join('/assets/', value)
            add(value, where)
    for post in load_posts(project):
        if public_only and not is_public_post(post):
            continue
        label = 'Post: ' + str(post.get('title') or post.get('slug'))
        add(post.get('featured_image', ''), label)
        add(post.get('image', ''), label)
        add_text_refs(post.get('body') or '', label, markdown=True)
        add_text_refs(post.get('featured_image_caption') or '', label, markdown=True)
    for page in load_pages(project):
        if public_only and not is_public_status(page.get('status')):
            continue
        label = 'Page: ' + str(page.get('title') or page.get('slug'))
        add(page.get('image', ''), label)
        add_text_refs(page.get('body') or '', label, markdown=True)
    for key, label in [('social_image', 'Website: Social-Bild'), ('favicon', 'Website: Favicon'), ('header_logo', 'Website: Header-Logo')]:
        add(cfg.get(key, ''), label)
    for key, label in [('intro_text', 'Website: Intro'), ('footer_text', 'Website: Footer'), ('custom_head_html', 'Website: Custom HTML'), ('custom_body_html', 'Website: Custom HTML')]:
        # A link in the footer text is written as in Markdown (WF-5): the file it names is used.
        add_text_refs(cfg.get(key, ''), label, markdown=key == 'footer_text')
        if key.startswith('custom_'):
            # Its <style> blocks and style attributes as the build reads them: escapes and image-set() included (N3-C).
            add_css_refs(inline_css_of_html(cfg.get(key, '')), label)
    for key, label in [('menu', 'Menü: Header'), ('footer_menu', 'Menü: Footer'), ('widget_menu', 'Menü: Widget')]:
        for item in cfg.get(key, []) or []:
            if isinstance(item, dict):
                add(item.get('url', ''), label)
    for widget in cfg.get('widgets', []) or []:
        if isinstance(widget, dict):
            add_text_refs(widget.get('text', ''), 'Widget: ' + str(widget.get('title') or widget.get('type') or 'Text'))
    from .i18n import _
    custom_path = project_path(project) / 'static' / 'custom.css'
    try:
        # custom_css answers "" for a file it cannot read; here that has to show.
        if custom_path.exists():
            custom_path.read_bytes()
        add_css_refs(custom_css(project), 'Website: Eigenes CSS')
    except Exception as exc:
        if strict:
            raise ValueError(_('Whether this file is still in use could not be determined, so it was not moved to the trash.')) from exc
    # An own theme, chosen or kept for later, needs its images like a post
    # does; they counted as unused and could be moved to the trash (A-03).
    try:
        sheets = _local_theme_stylesheets(project, strict)
    except OSError as exc:
        raise ValueError(_('Whether this file is still in use could not be determined, so it was not moved to the trash.')) from exc
    for name, css in sheets:
        add_css_refs(css, 'Theme: ' + name)
    return used

@_synchronized
def list_media(project: Path | str) -> list[dict[str, Any]]:
    """List the media library. Strictly read-only.

    This must never create static/images or static/downloads. Doing so made the
    active static/ non-empty, which broke the rename in restore_backup's swap and
    destroyed the previous media library. A missing folder simply has no media.
    """
    from .config import project_path
    from .locking import _build_process_lock
    from .persistence import _recover_project_transactions
    project = project_path(project)
    with _build_process_lock(project):
        _recover_project_transactions(project, for_change=False)
        return _list_media_unlocked(project)

def _list_media_unlocked(project: Path) -> list[dict[str, Any]]:
    used = _collect_used_media(project)
    items: list[dict[str, Any]] = []
    for folder, kind in [('images', 'image'), ('downloads', 'download')]:
        root = project / 'static' / folder
        if not root.is_dir():
            continue
        # Path.is_file() follows symlinks, so a link into the file system outside
        # the project used to appear here as an ordinary media file. The build
        # deliberately never dereferences one, so the entry could only ever become
        # a broken link. Inventory and build now describe the same set.
        for path in sorted([p for p in root.rglob('*') if p.is_file() and (not p.is_symlink()) and (not p.name.startswith('.'))]):
            rel = path.relative_to(root).as_posix()
            url = f'/{folder}/{rel}'
            used_by = sorted(used.get(url, set()))
            info = path.stat()
            # The date of the file, for sorting newest or oldest first (WF-1):
            # the instant itself, to the fraction of a second and the same in
            # every time zone; local minutes put two files of one minute and
            # the hour the clocks go back in the wrong order (PD-8).
            modified = time.strftime('%Y-%m-%dT%H:%M', time.localtime(info.st_mtime))
            items.append({'kind': kind, 'name': path.name, 'url': url, 'size': info.st_size, 'display_size': _format_size(info.st_size), 'modified': modified, 'mtime': info.st_mtime, 'used': bool(used_by), 'used_by': used_by})
    return items

@_synchronized
def delete_media(project: Path | str, url: str, force: bool=False) -> dict[str, Any]:
    from .config import project_path
    from .domain import require_contained_path
    from .i18n import _
    from .locking import _build_process_lock
    from .persistence import _recover_project_transactions
    from .trash import list_trash, media_folder_from_url, move_to_trash
    project = project_path(project)
    url = str(url or '').strip()
    # Only a segment that is a parent reference is one: a name with two dots inside is a name (N2-7).
    if not url.startswith(('/images/', '/downloads/')) or '\\' in url or any(part in {'', '.', '..'} for part in url.split('/')[1:]):
        raise ValueError(_('Invalid media path.'))
    with _build_process_lock(project):
        _recover_project_transactions(project)
        used_by = sorted(_collect_used_media(project, strict=not force).get(url, set()))
        if used_by and (not force):
            raise ValueError(_('This file is still in use and was not moved to the trash.'))
        folder = media_folder_from_url(url)
        target = project / 'static' / url.lstrip('/')
        # A link below the media folder would otherwise move an outside file
        # into the trash, where its owner would never look for it.
        require_contained_path(project, project / 'static' / folder, target)
        if not target.exists() or not target.is_file():
            raise ValueError(_('File not found.'))
        subfolders = target.relative_to(project / 'static' / folder).parent.parts
        move_to_trash(project, target, 'media', media_folder=folder, media_subfolders=subfolders)
        return {'deleted': url, 'used_by': used_by, 'media': _list_media_unlocked(project), 'trash': list_trash(project)}
DATA_ROOTS = ('content', 'pages', 'static', 'trash', 'themes-local')
DATA_FILES = ('site.json', 'tags.json')
