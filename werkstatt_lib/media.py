# SPDX-License-Identifier: AGPL-3.0-only
# Werkstatt – © 2026 Jools – https://kjojo.de
# GNU AGPL v3 with additional terms under section 7, see LICENSE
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

def _normal_media_usage_url(value: Any, base_url: str='', decoded: bool=False, entities: bool=True, relative: bool=False) -> str:
    """/images/… or /downloads/… a value names, else ''. A ``decoded`` value
    is an address as the browser reads it: quotes in it are part of it, only
    blanks and controls at the ends and tabs inside fall away (PD-1). Text
    a link may be found in is read more loosely, to be on the safe side;
    ``entities`` reads &amp; and the like as HTML does - only right where the
    text is HTML: in Markdown, CSS or JSON "&copy;" is part of the name (WS-09). A ``relative`` address in a text
    (downloads/a.txt) is read from the root, where the start page shows it - "../" leads no higher; on the safe side
    for a page deeper down too. Read as no file, one the start page linked could go to the trash (WK-01, WK-02)."""
    if decoded:
        from .check_refs import URL_EDGE
        raw = re.sub('[\t\n\r]', '', str(value or '').strip(URL_EDGE))
    else:
        raw = str(value or '').strip().strip('"\'')
        raw = html_unescape(raw) if entities else raw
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
        path = posixpath.normpath(path) if path else path  # /subsite/../downloads/ lies outside, as the browser reads it (WK-05)
        if base_path not in {'', '/', '.'}:
            prefix = '/' + base_path.strip('/')
            if path == prefix:
                path = '/'
            elif path.startswith(prefix + '/'):
                path = path[len(prefix):]
            else:
                return ''  # the same host outside the website's own path is another website (WK-03)
    path = unquote(path.split('#', 1)[0].split('?', 1)[0])
    if relative and path and not parsed.scheme and not parsed.netloc and not path.startswith('/'):
        path = '/' + path
    if not path.startswith('/'):
        return ''
    clean = posixpath.normpath(path)
    if not clean.startswith(('/images/', '/downloads/')) or '..' in clean.split('/'):
        return ''
    return clean

def _iter_local_media_refs(text: str, base_url: str='', html: bool=False) -> list[str]:
    """Every media path a text mentions, on the safe side. Character references
    are read only in an attribute of a text that is HTML: Markdown shows
    "&copy;" as written, and CSS and JSON have none - read as "©", the file
    a page used counted as unused and the one beside it as used (WS-09)."""
    source = str(text or '')
    refs: list[str] = []
    seen: set[str] = set()

    def add(raw: str, entities: bool) -> None:
        url = _normal_media_usage_url(raw, base_url, entities=entities, relative=True)
        if url and url not in seen:
            seen.add(url)
            refs.append(url)
    for regex in (MEDIA_REF_ATTR_RE, MEDIA_REF_MARKDOWN_RE, MEDIA_REF_CSS_URL_RE, MEDIA_REF_DIRECT_RE):
        for match in regex.finditer(source):
            # A path inside an address of another website (https://…/subsite/../downloads/a.txt) is no path of ours (WK-05).
            if regex is not MEDIA_REF_DIRECT_RE or '://' not in re.split('[\\s"\'<>()\\[\\]]', source[max(0, match.start() - 2048):match.start()])[-1]:
                add(match.group(1), html and regex is MEDIA_REF_ATTR_RE)
    return refs

def rendered_media_refs(markdown: str) -> tuple[str, ...]:
    """Every src and href of the HTML the website gets from this Markdown,
    decoded once, as the browser reads it. The renderer takes a target in <…>,
    after blanks, across lines or with %-escapes; a regex of its own did not,
    and a picture used so counted as unused, could go to the trash and stayed
    out of an export (ST-02)."""
    from .rendered_text import rendered_refs
    return rendered_refs(markdown)

def markdown_media_urls(markdown: str, base_url: str='', shown_only: bool=False) -> list[str]:
    """The media a post or page text names: what the website gets from it,
    and on the safe side every path the text mentions besides (HB-7).
    shown_only takes what the website gets alone: a note that names a missing
    file named "Foto" for </images/Foto Garten.png> (W111-01)."""
    urls = dict.fromkeys(() if shown_only else _iter_local_media_refs(markdown, base_url))
    urls.update(dict.fromkeys(url for url in (_normal_media_usage_url(ref, base_url, decoded=True, relative=True) for ref in rendered_media_refs(markdown)) if url))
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

def _collect_used_media(project: Path | str, strict: bool=False, public_only: bool=False, only: tuple[str, str] | None=None) -> dict[str, set[str]]:
    """Where each media file is used. strict refuses when a stylesheet cannot be
    read: before removing a file, an unknown use is not the same as no use.
    only=(kind, slug) reads that one post or page and nothing else, by the same
    rules: a file two posts show was named for the first one taken back from the
    trash only, when the use of the whole project was compared (W109-05)."""
    from .config import project_path, read_site_config
    from .content import is_public_post, is_public_status, load_pages, load_posts
    from .check_refs import inline_css_of_html
    from .theme_styles import custom_css
    project = project_path(project)
    used: dict[str, set[str]] = {}
    cfg = read_site_config(project)
    base_url = str(cfg.get('base_url') or '')

    def add(url: Any, where: str, field: bool=False, relative: bool=False) -> None:
        # A field holds an address, which the build writes into an attribute as
        # it stands: read as HTML, "/images/a&copy;.png" counted "a©.png" and the
        # file the page shows looked unused (WS-05).
        clean = _normal_media_usage_url(url, base_url, decoded=field, relative=relative)
        if not clean:
            return
        used.setdefault(clean, set()).add(where)

    def add_text_refs(text: str, where: str, markdown: bool=False, html: bool=False) -> None:
        from .check_refs import _project_check_html_refs, _project_check_inline_css_refs
        from .markdown import markdown_to_html
        from .theme_styles import css_address_value
        # Both give the file path already, decoded once: read as an address
        # again, a file named a%20b.png counted as "a b.png" (PN-5).
        for ref in markdown_media_urls(text, base_url, shown_only=only is not None) if markdown else _iter_local_media_refs(text, base_url, html=html):
            used.setdefault(ref, set()).add(where)
        # Every way HTML names a file, read like the check and the build read
        # it: a meta image, srcset, an SVG image, /%69mages/ (QA-3). A file
        # used so went into the trash with "delete unused media".
        # For the note on one entry, Markdown as the website shows it: an <img> in a code block is no file (W112-03).
        scanned = markdown_to_html(str(text or '')) if markdown and only is not None else str(text or '')
        assets, links = _project_check_html_refs(scanned, where)
        for ref in [*assets, *links, *_project_check_inline_css_refs(scanned, where)]:
            raw = str(ref.get('ref') or '')
            # Read in its place already: an attribute decoded, JSON-LD and CSS as written (WS-09).
            add(css_address_value(raw) if ref.get('tag') == 'css' else raw, where, field=True)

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
            add(value, where, field=True)
    for post in load_posts(project):
        if public_only and not is_public_post(post):
            continue
        if only is not None and only != ('post', post.get('slug')):
            continue
        label = 'Post: ' + str(post.get('title') or post.get('slug'))
        add(post.get('featured_image', ''), label, field=True)
        add(post.get('image', ''), label, field=True)
        add_text_refs(post.get('body') or '', label, markdown=True)
        add_text_refs(post.get('featured_image_caption') or '', label, markdown=True)
    for page in load_pages(project):
        if public_only and not is_public_status(page.get('status')):
            continue
        if only is not None and only != ('page', page.get('slug')):
            continue
        label = 'Page: ' + str(page.get('title') or page.get('slug'))
        add(page.get('image', ''), label, field=True)
        add_text_refs(page.get('body') or '', label, markdown=True)
    if only is not None:
        return used
    for key, label in [('social_image', 'Website: Social-Bild'), ('favicon', 'Website: Favicon'), ('header_logo', 'Website: Header-Logo')]:
        add(cfg.get(key, ''), label, field=True)
    for key, label in [('intro_text', 'Website: Intro'), ('footer_text', 'Website: Footer'), ('custom_head_html', 'Website: Custom HTML'), ('custom_body_html', 'Website: Custom HTML')]:
        # A link in the footer text is written as in Markdown (WF-5): the file it names is used.
        add_text_refs(cfg.get(key, ''), label, markdown=key == 'footer_text', html=key.startswith('custom_'))
        if key.startswith('custom_'):
            # Its <style> blocks and style attributes as the build reads them: escapes and image-set() included (N3-C).
            add_css_refs(inline_css_of_html(cfg.get(key, '')), label)
    for key, label in [('menu', 'Menü: Header'), ('footer_menu', 'Menü: Footer'), ('widget_menu', 'Menü: Widget')]:
        for item in cfg.get(key, []) or []:
            if isinstance(item, dict):
                add(item.get('url', ''), label, field=True, relative=True)  # downloads/a.txt in a menu too (WK-06)
    for widget in cfg.get('widgets', []) or []:
        if isinstance(widget, dict):
            # A text or about widget is built as Markdown, and a file it shows is read so: as plain text,
            # a picture named in <...> with a space counted as unused (W109-02).
            add_text_refs(widget.get('text', ''), 'Widget: ' + str(widget.get('title') or widget.get('type') or 'Text'), markdown=widget.get('type') in {'text', 'about'}, html=widget.get('type') == 'html')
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

# Characters an address gives a meaning of its own, or Markdown or HTML read
# as something else. A file put into static/ by hand may have them in its name:
# /images/a#b.png lost "#b.png" as a fragment, /images/a%20b.png showed
# "a b.png" (WS-01), a;b.png lost ";b.png" as parameters (WS-04), and
# a&copy;.png was read as "a©.png" (WS-05).
_MEDIA_HREF_UNSAFE = re.compile('[%#?;&()\\[\\]<>"\'\\\\`^{}|\\s\\x00-\\x1f\\x7f]')

def media_href(url: str) -> str:
    """The address of a media file named by its path (/images/…): exactly these
    characters percent-encoded, so that reading the address once, as the build
    and the check do, gives the path back. Letters of every script stay."""
    return _MEDIA_HREF_UNSAFE.sub(lambda match: ''.join(f'%{byte:02X}' for byte in match.group(0).encode('utf-8')), str(url or ''))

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
            # url names the file (used_by, delete); href is its address (WS-01).
            items.append({'kind': kind, 'name': path.name, 'url': url, 'href': media_href(url), 'size': info.st_size, 'display_size': _format_size(info.st_size), 'modified': modified, 'mtime': info.st_mtime, 'used': bool(used_by), 'used_by': used_by})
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
    # The path names one file exactly: trimmed, "manual.txt " moved "manual.txt" (WS-07).
    url = str(url or '')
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
        # A name the trash cannot give back unchanged, or no backup can hold,
        # stays where it is: in the trash it could neither come back nor let a
        # backup be made (WS-13). Renamed in the media folder, it can go.
        from .archive_io import _portable_archive_member_name
        from .archives import _safe_static_media_member
        from .trash import media_restore_name
        member = target.relative_to(project / 'static' / folder)
        try:
            _portable_archive_member_name(Path('static', folder, member).as_posix())
            portable = media_restore_name(target.name) == target.name and _safe_static_media_member(Path('static', folder, member))
        except ValueError:
            portable = False
        if not portable:
            raise ValueError(_('The name of this file cannot go to the trash and come back unchanged, and no backup can hold it. Rename the file in the media folder first.'))
        subfolders = target.relative_to(project / 'static' / folder).parent.parts
        move_to_trash(project, target, 'media', media_folder=folder, media_subfolders=subfolders)
        return {'deleted': url, 'used_by': used_by, 'media': _list_media_unlocked(project), 'trash': list_trash(project)}
DATA_ROOTS = ('content', 'pages', 'static', 'trash', 'themes-local')

APPLE_DOUBLE_MAGIC = b'\x00\x05\x16\x07'

def is_apple_double(path: Path) -> bool:
    """A ._name file macOS writes beside a file it copies or saves on a disk
    without Apple's own metadata (exFAT, FAT, some network shares). The Finder
    never shows it. Taken for a post, page or trash entry, it stopped the build,
    backups, exports and imports, and its entry could neither be saved nor
    deleted (MAC-1-N3). Only the name together with the fixed opening counts,
    so a hidden file of the user stays what it is."""
    if not path.name.startswith('._') or path.is_symlink() or not path.is_file():
        return False
    try:
        with path.open('rb') as handle:
            return handle.read(4) == APPLE_DOUBLE_MAGIC
    except OSError:
        return False

def markdown_files(folder: Path) -> list[Path]:
    """The *.md entries of a content, pages or trash folder, without the
    metadata files macOS writes beside them (MAC-1-N3)."""
    return [path for path in folder.glob('*.md') if not is_apple_double(path)]
DATA_FILES = ('site.json', 'tags.json')
