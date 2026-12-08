# SPDX-License-Identifier: AGPL-3.0-only
# Werkstatt – © 2026 Jools – https://kjojo.de
# GNU AGPL v3 with additional terms under section 7, see LICENSE
"""Link-free reading of files the local server hands out from the project."""

from __future__ import annotations

from werkstatt_lib.api import _


import mimetypes


from pathlib import Path
from urllib.parse import unquote


def safe_relative_path(rel: str) -> Path:
    """Turn a request path into a relative path with nothing to climb with.

    Percent encoding is decoded first, and a NUL byte, a backslash or any
    ``..`` segment is refused outright rather than normalized away - a request
    that contains one is never a request for a project file. A browser sends a
    backslash it is given as "/"; one that arrives decoded from %5C is part of
    a file name, and read as a separator it served another file (WS-12).
    """
    decoded = unquote(str(rel or ''))
    if '\x00' in decoded or '\\' in decoded:
        raise ValueError(_('Path not allowed.'))
    parts = [part for part in decoded.split('/') if part not in {'', '.'}]
    if any((part == '..' for part in parts)):
        raise ValueError(_('Path not allowed.'))
    return Path(*parts) if parts else Path('index.html')


def copy_exactly(source, target, count: int) -> bool:
    """Stream exactly ``count`` bytes from one open file into another.

    The response header promises the size the descriptor had at that moment.
    Copying to the end of the file instead trusts the file to stand still: a
    media file that grows while it is being served pushes its extra bytes into
    the connection, where a keep-alive client reads them as the beginning of
    the next answer. A file that shrinks ends the transfer early instead and
    returns False: the caller must close the connection, or the next answer on
    it is read as the rest of this body (N9-8).
    """
    remaining = int(count)
    while remaining > 0:
        chunk = source.read(min(1024 * 1024, remaining))
        if not chunk:
            return False
        target.write(chunk)
        remaining -= len(chunk)
    return True


def content_disposition(name: str) -> str:
    """The header of a download: an ASCII name every client reads, and the
    real name as ``filename*`` (RFC 6266). A name outside Latin-1 could not
    go into the header at all, and the answer carried the file's status and
    length with a cut-off error as its body (N2-8)."""
    from urllib.parse import quote
    clean = ''.join(char for char in name if char not in '"\\\r\n')[:160]
    ascii_name = ''.join(char if 32 <= ord(char) < 127 else '_' for char in clean)
    if ascii_name == clean:
        return f'attachment; filename="{clean}"'
    return f'attachment; filename="{ascii_name}"; filename*=UTF-8\'\'{quote(clean, safe="")}'

def content_type_and_policy(path: Path, *, public_site: bool, fediverse_enabled: bool, custom_html: bool=False) -> tuple[str, str]:
    """Content type and Content-Security-Policy for one served project file.

    An SVG is a document that can carry script, so it is sandboxed and allowed
    no sources of its own. A published page gets the policy the uploaded site
    is meant to run under, widened by ``https:`` for connections only when
    Fediverse sharing is switched on - that feature asks the instance the
    reader names. Everything else takes the default policy of the response.
    """
    suffix = path.suffix.lower()
    # Fixed for every type Werkstatt serves: on Windows, mimetypes takes the
    # registry's word over its own table, and a PC that lists .js as text/plain
    # left the studio blank - with nosniff the browser refuses such a script.
    # The values are what Linux answered before, so nothing changes there.
    known = {'.html': 'text/html', '.htm': 'text/html', '.css': 'text/css', '.js': 'text/javascript', '.json': 'application/json', '.xml': 'application/xml', '.txt': 'text/plain', '.md': 'text/markdown', '.markdown': 'text/markdown', '.csv': 'text/csv',
             '.svg': 'image/svg+xml', '.png': 'image/png', '.jpg': 'image/jpeg', '.jpeg': 'image/jpeg', '.gif': 'image/gif', '.webp': 'image/webp', '.avif': 'image/avif', '.ico': 'image/x-icon',
             '.pdf': 'application/pdf', '.zip': 'application/zip', '.doc': 'application/msword', '.docx': 'application/vnd.openxmlformats-officedocument.wordprocessingml.document', '.xls': 'application/vnd.ms-excel',
             '.xlsx': 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet', '.ppt': 'application/vnd.ms-powerpoint', '.pptx': 'application/vnd.openxmlformats-officedocument.presentationml.presentation',
             '.odt': 'application/vnd.oasis.opendocument.text', '.ods': 'application/vnd.oasis.opendocument.spreadsheet', '.rtf': 'application/rtf', '.mp3': 'audio/mpeg', '.mp4': 'video/mp4', '.webm': 'video/webm', '.ogg': 'audio/ogg',
             '.woff2': 'font/woff2', '.woff': 'font/woff', '.ttf': 'font/ttf', '.otf': 'font/otf'}
    ctype = known.get(suffix) or mimetypes.guess_type(str(path))[0] or 'application/octet-stream'
    if ctype.startswith('text/') or suffix in {'.js', '.css', '.svg', '.xml'}:
        if 'charset' not in ctype:
            ctype += '; charset=utf-8'
    if suffix == '.svg':
        return (ctype, "default-src 'none'; style-src 'unsafe-inline'; img-src data:; sandbox")
    if public_site and suffix in {'.html', '.htm'}:
        connect = "'self' https:" if fediverse_enabled else "'self'"
        # Embedded pictures, videos and frames of the own HTML show here as they will on the
        # web space. Scripts do not: this address is also the one Werkstatt itself runs under.
        outside = ' https:' if custom_html else ''
        frames = '; frame-src https:' if custom_html else ''
        return (ctype, f"default-src 'self'; base-uri 'none'; object-src 'none'; frame-ancestors 'none'; form-action 'self'; connect-src {connect}; img-src 'self' data:{outside}; media-src 'self'{outside}; font-src 'self' data:{outside}; style-src 'self' 'unsafe-inline'{outside}; script-src 'self'{frames}")
    return (ctype, '')


def local_not_found_page(project: Path) -> tuple[bytes, str] | None:
    """The website's own 404 page for an unknown address of the local view.

    The page is written for the root of the webspace and names its files from
    there (/assets/..., or /blog/assets/... below a path); locally the website
    lives under /site/, so those addresses are pointed there. Answering with the
    JSON of the studio showed a bare error text instead (B-4). Returns the page
    and its content security policy, or None without a built 404 page.
    """
    import re
    from urllib.parse import urljoin
    from werkstatt_lib.api import url_parts
    from werkstatt_lib.api import open_contained_file, read_site_config, relativize_public_html_urls
    handle = open_contained_file(project, Path('public') / '404.html')
    if handle is None:
        return None
    with handle:
        text = handle.read().decode('utf-8', 'replace')
    site = read_site_config(project)
    root = url_parts(str(site.get('base_url') or '')).path.rstrip('/') + '/'

    def local(address: str) -> str | None:
        # From the root of the website, or relative to it as the page is written without a base URL: read from
        # /site/no/such/page/, "archiv/" and "./" led nowhere (NE-04). Read by the rules of the build, tag by tag: an
        # address in a srcset each, a data-href, a script or the text of the page stay as they are (NE-05, NE-06).
        address = address.strip()  # as the browser reads it
        if address.startswith(root) and not address[len(root):].startswith('/'):
            return '/site/' + address[len(root):]
        return None if not address.strip() or re.match('[A-Za-z][A-Za-z0-9+.-]*:|[/#?]', address) else '/site/' + urljoin('/', address).lstrip('/')
    text = relativize_public_html_urls(text, '/site/', local)
    own_html = bool(str(site.get('custom_head_html') or '').strip() or str(site.get('custom_body_html') or '').strip())
    _content_type, policy = content_type_and_policy(project / 'public' / '404.html', public_site=True, fediverse_enabled=site.get('fediverse_share_enabled') == 'yes', custom_html=own_html)
    return (text.encode('utf-8'), policy)
