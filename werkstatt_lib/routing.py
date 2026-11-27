"""Public URL structure, route migration, and metadata rendering."""

from __future__ import annotations


import copy


import html

import json


import re


from pathlib import Path
from typing import Any
from urllib.parse import quote, urlparse

from .html_reading import html_unescape
from .domain import safe_urlparse

def clean_segment(value: str, fallback: str) -> str:
    from .domain import slugify_optional
    return slugify_optional(value) or slugify_optional(fallback) or 'bereich'

def clean_path(value: str, fallback: str) -> str:
    """Normalize a user-facing structure folder while preserving real nesting.

    Empty, dot and traversal-like segments are discarded. Unsupported Unicode-only
    segments do not become a misleading ``beitrag`` directory; the field fallback
    is only used when no usable segment remains at all.
    """
    from .domain import slugify_optional
    raw = str(value or '').strip().replace('\\', '/').strip('/')
    parts: list[str] = []
    for raw_part in raw.split('/'):
        raw_part = raw_part.strip()
        if not raw_part or raw_part in {'.', '..'}:
            continue
        segment = slugify_optional(raw_part)
        if segment:
            parts.append(segment)
    if not parts:
        return clean_segment(fallback, fallback)
    return '/'.join(parts)[:240].strip('/') or clean_segment(fallback, fallback)

def pretty_href(root: str, url: str) -> str:
    """Return a safe relative public link with query and fragment kept in place.

    Directory URLs receive their trailing slash on the path component, never after
    ``?query`` or ``#fragment``. This matters for navigation links such as
    ``/privacy/?ref=footer#contact`` on nested public pages.
    """
    from .markdown import _safe_relative_url, safe_url
    raw = str(url or '').strip()
    if not raw:
        return html.escape(root or './', quote=True)
    checked = safe_url(raw)
    if checked == '#':
        return '#'
    if re.match('^(https?:|mailto:|#)', raw, re.I):
        return checked
    try:
        parsed = urlparse(raw)
    except Exception:
        return '#'
    path = parsed.path or ''
    if not path:
        suffix = ('?' + parsed.query if parsed.query else '') + ('#' + parsed.fragment if parsed.fragment else '')
        return html.escape(suffix or (root or './'), quote=True)
    relative_path = path.lstrip('/')
    if not _safe_relative_url(relative_path):
        return '#'
    if path == '/':
        target_path = root or './'
    elif Path(relative_path).suffix:
        target_path = root + relative_path
    else:
        target_path = root + relative_path.rstrip('/') + '/'
    rebuilt = target_path
    if parsed.query:
        rebuilt += '?' + parsed.query
    if parsed.fragment:
        rebuilt += '#' + parsed.fragment
    return html.escape(rebuilt, quote=True)

def local_href(root: str, url: str) -> str:
    return pretty_href(root, url)
# One tag at a time, as a browser reads the page: comments and declarations
# pass whole, the text of script, style, textarea and title is no markup, and an
# attribute value may be quoted or bare. Patterns over the whole page also hit
# an href="/..." inside a title text, a textarea or a data-src, and missed a
# bare href=/about/ (N9-5).
_HTML_TOKEN_RE = re.compile('<!--(?:-?>|.*?(?:--!?>|\\Z))|<![^>]*>|<\\?[^>]*>|</[A-Za-z][^>]*>|<(?P<name>[A-Za-z][A-Za-z0-9:-]*)(?P<attrs>(?:"[^"]*"|\'[^\']*\'|[^"\'>])*)>', flags=re.S)
_HTML_ATTR_RE = re.compile('(?P<lead>[\\s/]+)(?P<name>[^\\s"\'>/=]+)(?:(?P<eq>\\s*=\\s*)(?:"(?P<double>[^"]*)"|\'(?P<single>[^\']*)\'|(?P<bare>[^\\s"\'=<>`]+)))?')
# Every attribute whose value is an address the browser loads or opens (QA-6).
_URL_ATTRIBUTES = {'href', 'src', 'action', 'formaction', 'poster', 'xlink:href', 'data', 'background'}
# Their text is no markup: a browser runs it, shows it as written or ignores it (GK-1b: xmp, noembed, noframes, iframe).
# The content of a template is markup and moves along.
_RAW_TEXT_ELEMENTS = {'script', 'style', 'textarea', 'title', 'xmp', 'noembed', 'noframes', 'iframe'}

def relativize_public_html_urls(markup: str, root: str) -> str:
    """Keep user-authored local URLs inside a site deployed below a URL prefix.

    Navigation and generated assets already use ``root``. Markdown and safe HTML
    widgets, however, may contain root-relative values such as ``/images/a.png``
    or ``/about/``. On a deployment below ``https://host/sub/site`` those values
    would escape to the host root. Rewriting the final HTML attributes keeps all
    local content links consistent without touching external/protocol-relative URLs.

    Only where the page names an address: the text of a script stays as
    written while its ``src`` moves; a ``srcset`` (each address as a browser
    reads it, a data URL whole), a ``<style>`` block and a ``style``
    attribute (``url()``, ``image-set()`` and ``@import``, read by the CSS
    reader of the build) move with the website's folder like ``src`` does.
    Values are read decoded, a ``&quot;`` or ``&#47;`` as what it stands for,
    and a ``>`` inside a quoted value ends no tag (N2-9, N3-F, N4-4).
    """
    from .check_refs import _META_FILE_FIELDS, json_ld_file_values, srcset_url_spans
    from .html_reading import attribute_unescape, is_json_ld_type
    from .theme_styles import relativize_css_root_urls
    markup = str(markup or '')
    # The tag whose attributes are read now: a meta content is an address only for its file fields and refresh.
    current: dict[str, str] = {}

    def href(raw: str) -> str:
        return local_href(root, attribute_unescape(raw))

    def srcset(value: str, quote: str) -> str:
        # Read decoded, as the browser and the check read it: a &#9; between
        # address and descriptor glued them into one file name (N5-3).
        decoded = attribute_unescape(value)
        rewritten = decoded
        for start, end in reversed(srcset_url_spans(decoded)):
            address = decoded[start:end]
            if address.startswith('/') and not address.startswith('//'):
                # The address is decoded already: through href() it was decoded twice, &amp;copy=2 became ©=2 (N6-3).
                rewritten = rewritten[:start] + html_unescape(local_href(root, address)) + rewritten[end:]
        return value if rewritten == decoded else html.escape(rewritten, quote=False).replace(quote, '&quot;' if quote == '"' else '&#x27;')

    def style(value: str, quote: str) -> str:
        decoded = attribute_unescape(value)
        rewritten = relativize_css_root_urls(decoded, root)
        return value if rewritten == decoded else rewritten.replace('&', '&amp;').replace(quote, '&quot;' if quote == '"' else '&#x27;')

    def json_ld(block: str) -> str:
        # The file fields of JSON-LD move like og:image; the rest of the block stays as written (R4-B).
        for start, end, value, _field in reversed(json_ld_file_values(block)):
            if isinstance(value, str) and value.startswith('/') and not value.startswith('//'):
                block = block[:start] + json.dumps(html_unescape(local_href(root, value)), ensure_ascii=False).replace('</', '<\\/') + block[end:]
        return block

    def attribute(match: re.Match) -> str:
        name = match.group('name').lower()
        quote = '"' if match.group('double') is not None else "'" if match.group('single') is not None else ''
        value = match.group('double') if quote == '"' else match.group('single') if quote else match.group('bare')
        if match.group('eq') is None or value is None:
            return match.group(0)
        # Decoded by the attribute rule: "/b&uumlcher" is that path, not /bücher (PG-5).
        decoded = attribute_unescape(value)
        rooted = decoded.startswith('/') and not decoded.startswith('//')
        if name in _URL_ATTRIBUTES:
            new = href(value) if rooted else value
        elif name in {'srcset', 'imagesrcset'}:
            new = srcset(value, quote or '"')
        elif name == 'style':
            new = style(value, quote or '"')
        elif name == 'srcdoc':
            # A page of its own; its addresses resolve against this page (QA-6).
            outer = dict(current)
            inner = rewrite(decoded, outer.get('_depth', 0) + 1) if outer.get('_depth', 0) < 2 else decoded
            current.clear()
            current.update(outer)
            new = value if inner == decoded else inner.replace('&', '&amp;').replace(quote or '"', '&quot;' if (quote or '"') == '"' else '&#x27;')
        elif name == 'content' and current.get('_tag') == 'meta':
            field = (current.get('property') or current.get('name') or current.get('itemprop') or '').strip().lower()
            refresh = re.match('(\\s*\\d*(?:\\.\\d*)?\\s*[;,]\\s*url\\s*=\\s*)(/(?!/).*)$', decoded, flags=re.I) if current.get('http-equiv', '').strip().lower() == 'refresh' else None
            if field in _META_FILE_FIELDS and rooted:
                new = href(value)
            elif refresh:
                new = html.escape(refresh.group(1) + html_unescape(local_href(root, refresh.group(2))), quote=True)
            else:
                return match.group(0)
        else:
            return match.group(0)
        if new == value:
            return match.group(0)
        # A bare value comes back quoted: the rewritten address may hold characters a bare value may not.
        return match.group('lead') + match.group('name') + match.group('eq') + (quote or '"') + new + (quote or '"')
    def rewrite(text: str, depth: int) -> str:
        out: list[str] = []
        done = 0
        while (token := _HTML_TOKEN_RE.search(text, done)) is not None:
            out.append(text[done:token.start()])
            done = token.end()
            if not token.group('name'):
                out.append(token.group(0))
                continue
            name = token.group('name')
            current.clear()
            if name.lower() == 'meta':
                for found in _HTML_ATTR_RE.finditer(token.group('attrs')):
                    current.setdefault(found.group('name').lower(), attribute_unescape(found.group('double') or found.group('single') or found.group('bare') or ''))
            current.update({'_tag': name.lower(), '_depth': depth})
            out.append('<' + name + _HTML_ATTR_RE.sub(attribute, token.group('attrs')) + '>')
            if name.lower() in _RAW_TEXT_ELEMENTS:
                closing = re.compile('</' + re.escape(name) + '\\b[^>]*>', flags=re.I).search(text, done)
                end = closing.start() if closing else len(text)
                inner = text[done:end]
                if name.lower() == 'script' and is_json_ld_type(token.group('attrs')):
                    inner = json_ld(inner)
                out.append(relativize_css_root_urls(inner, root) if name.lower() == 'style' else inner)
                done = end
        out.append(text[done:])
        return ''.join(out)
    return rewrite(markup, 0)

def reserved_content_paths(config: dict[str, Any], item_kind: str = 'posts') -> list[str]:
    """Public paths owned by the system, shared by validation and editor suggestions."""
    from .config import yes
    from .content import RESERVED_TOP_LEVEL
    systems = [('tags_enabled', tag_index_url), ('archive_enabled', archive_url),
               ('search_enabled', search_url), ('category_enabled', category_index_url)]
    if item_kind == 'pages':
        systems.append(('post_index_enabled', post_index_url))
    paths = sorted(RESERVED_TOP_LEVEL)
    for enabled, url in systems:
        if yes(config.get(enabled)):
            path = url(config).strip('/')
            if path:
                paths.append(path)
    return paths


def system_path_at(config: dict[str, Any], url: str, item_kind: str='posts') -> str:
    """The system path an address of a post or page lies on or inside, or ''.

    Only the path a system page really uses is taken: with tags under
    journal/tags, posts under journal/posts and a page /journal/ are free.
    Reserving the whole first segment refused them although the build put
    them where they belong (N9-3). Fixed top-level names (assets, images,
    feed.xml, ...) stay reserved as segments; a page may not take the post
    index either. Every caller - saving a post or page, Markdown, Werkstatt
    and project imports - reads the same rule."""
    from urllib.parse import unquote
    parts = [unquote(part).lower() for part in path_segments(url)]
    for path in reserved_content_paths(config, item_kind):
        base = [unquote(part).lower() for part in path_segments(path)]
        if parts[:len(base)] == base:
            return '/'.join(base)
    return ''

def posts_on_system_paths(config: dict[str, Any], posts: list[dict[str, Any]]) -> list[str]:
    """What a structure leaves on a system path (ES-6): the place new posts get - a section, the category of posts
    without one, the month - and each post that is public or scheduled to become public."""
    from .content import is_public_status
    from .domain import now_timestamp
    from .i18n import _
    text = _('This URL ({url}) uses the reserved system path “{segment}”.')
    place = post_url(config, {'slug': 'x', 'category': '', 'date': now_timestamp()})[:-2]
    urls = [place]
    urls.extend(post_url(config, post) for post in posts
                if is_public_status(post.get('status')) and not post.get('date_unreadable'))
    return [text.format(url=url + '{slug}/' if number == 0 else url, segment=system_path_at(config, url)) for number, url in enumerate(urls) if system_path_at(config, url)]

def refuse_posts_newly_on_system_paths(config: dict[str, Any], before: list[dict[str, Any]], after: list[dict[str, Any]]) -> None:
    """Refuse a change that puts a public post on a system path it was not on before (ES-6)."""
    known = set(posts_on_system_paths(config, before))
    new = [text for text in posts_on_system_paths(config, after) if text not in known]
    if new:
        raise ValueError(new[0])

def path_segments(url_path: str) -> list[str]:
    return [part for part in str(url_path or '/').strip('/').split('/') if part]

def root_for_url(url_path: str) -> str:
    n = len(path_segments(url_path))
    return '../' * n

def output_file_for_url(public: Path, url_path: str) -> Path:
    parts = path_segments(url_path)
    if not parts:
        return public / 'index.html'
    return public.joinpath(*parts, 'index.html')

def post_section_slug(config: dict[str, Any]) -> str:
    return clean_path(config.get('post_section_slug') or 'blog', 'blog')

def tag_base_slug(config: dict[str, Any]) -> str:
    return clean_path(config.get('tags_slug') or 'tags', 'tags')

def archive_base_slug(config: dict[str, Any]) -> str:
    return clean_path(config.get('archive_slug') or 'archiv', 'archiv')

def pagination_slug(config: dict[str, Any]) -> str:
    return clean_path(config.get('pagination_slug') or 'seite', 'seite')

# The settings a post address depends on, and the folders of its tag and
# category pages. A posts export names them, so that an import can find links
# written in the structure of the source (IMP-01): a link to /de/themen/old/
# stayed when the target keeps its tags under /en/topics/ (PC-5, PC-5b).
POST_ROUTING_KEYS = ('post_url_mode', 'post_section_slug', 'category_permalink_fallback', 'tags_enabled', 'tags_slug', 'category_enabled', 'category_slug')

def post_url(config: dict[str, Any], post: dict[str, Any]) -> str:
    from .content import is_missing_date, parse_date
    from .domain import slugify
    slug = quote(str(post.get('slug') or ''), safe='')
    mode = str(config.get('post_url_mode') or 'root')
    if mode == 'section':
        return f'/{post_section_slug(config)}/{slug}/'
    if mode == 'date':
        # A post up to the end of 1970 has a real date too (A-05); only an
        # unreadable one has no date address.
        if not is_missing_date(post.get('date')):
            d = parse_date(post.get('date') or '')
            return f'/{d.year:04d}/{d.month:02d}/{slug}/'
    if mode == 'category':
        return f'/{slugify(category_name(post, config))}/{slug}/'
    return f'/{slug}/'

def post_index_url(config: dict[str, Any]) -> str:
    if str(config.get('post_url_mode') or 'root') == 'section':
        return f'/{post_section_slug(config)}/'
    return '/'

def tag_index_url(config: dict[str, Any]) -> str:
    return f'/{tag_base_slug(config)}/'

def tag_url(config: dict[str, Any], tag: str) -> str:
    from .taxonomy import tag_slug, taxonomy_name_key
    mapping = config.get('_tag_slug_map') if isinstance(config, dict) else None
    slug = mapping.get(taxonomy_name_key(tag)) if isinstance(mapping, dict) else None
    return f'/{tag_base_slug(config)}/{slug or tag_slug(tag)}/'

def archive_url(config: dict[str, Any]) -> str:
    return f'/{archive_base_slug(config)}/'

def search_base_slug(config: dict[str, Any]) -> str:
    return clean_path(config.get('search_slug') or 'suche', 'suche')

def search_url(config: dict[str, Any]) -> str:
    return f'/{search_base_slug(config)}/'

def feed_url(config: dict[str, Any]) -> str:
    return '/feed.xml'

def category_base_slug(config: dict[str, Any]) -> str:
    return clean_path(config.get('category_slug') or 'kategorien', 'kategorien')

def category_name(post: dict[str, Any], config: dict[str, Any]) -> str:
    cat = str(post.get('category') or '').strip()
    if cat:
        return cat
    return str(config.get('category_permalink_fallback') or 'allgemein').strip() or 'allgemein'

def category_index_url(config: dict[str, Any]) -> str:
    return f'/{category_base_slug(config)}/'

def category_url(config: dict[str, Any], category: str) -> str:
    from .domain import slugify
    return f'/{category_base_slug(config)}/{slugify(category)}/'

def used_categories(posts: list[dict[str, Any]], config: dict[str, Any]) -> list[str]:
    from .domain import alphabet_key
    from .taxonomy import taxonomy_name_key
    seen: dict[str, str] = {}
    for post in posts:
        cat = str(post.get('category') or '').strip()
        if not cat:
            continue
        seen.setdefault(taxonomy_name_key(cat), cat)
    return sorted(seen.values(), key=alphabet_key)

def validate_structure_settings(config: dict[str, Any]) -> None:
    from .archive_io import require_portable_slug
    from .config import yes
    from .content import RESERVED_TOP_LEVEL
    from .i18n import _
    active_paths: list[tuple[str, str]] = []
    if str(config.get('post_url_mode') or 'root') == 'section':
        active_paths.append(('post_section_slug', post_section_slug(config)))
    if yes(config.get('category_enabled')):
        active_paths.append(('category_slug', category_base_slug(config)))
    if yes(config.get('tags_enabled')):
        active_paths.append(('tags_slug', tag_base_slug(config)))
    if yes(config.get('archive_enabled')):
        active_paths.append(('archive_slug', archive_base_slug(config)))
    if yes(config.get('search_enabled')):
        active_paths.append(('search_slug', search_base_slug(config)))
    following = pagination_slug(config)
    if '/' in following:
        raise ValueError(_('The address part of the following pages must be a single word, without “/”: {path}').format(path=following))
    require_portable_slug(following, _('Structure path'))
    for _key, path in active_paths:
        parts = path_segments(path)
        first = parts[0].lower() if parts else ''
        if first in RESERVED_TOP_LEVEL:
            raise ValueError(_('The structure path “{path}” starts with the reserved system path “{segment}”.').format(path=path, segment=first))
        for part in parts:
            require_portable_slug(part, _('Structure path'))

def _same_site_address(parsed: Any, base: Any) -> bool:
    """Host and port of a link are the site's own.

    https://example.org:443/ is https://example.org/: the default port of the
    scheme counts as no port. Comparing the raw host:port text left such links
    behind on every change (NAV-R2). Without a port on either side the scheme
    does not matter, as before; another port is another service."""
    try:
        link_port, base_port = parsed.port, base.port
    except ValueError:
        return False
    if not base.hostname or (parsed.hostname or '') != base.hostname:
        return False
    defaults = {'http': 80, 'https': 443}
    base_scheme = base.scheme.lower()
    link_scheme = parsed.scheme.lower() or base_scheme
    # http://example.org:80 is http://example.org, which counts as own under an
    # https base URL; comparing 80 with 443 made it another site (WGP-06).
    if link_port == defaults.get(link_scheme):
        link_port = None
    if base_port == defaults.get(base_scheme):
        base_port = None
    if link_port is None and base_port is None:
        return True
    # Port 0 is a port, not a missing one: http://example.org:0/ is no address
    # of the website on port 80 (PG-6).
    return (defaults.get(link_scheme) if link_port is None else link_port) == (defaults.get(base_scheme) if base_port is None else base_port)

def _internal_menu_url_parts(config: dict[str, Any], raw_url: Any) -> tuple[str, Any, bool, str] | None:
    """(Website path, parsed URL, absolute?, subfolder) of an own menu link.

    A site published in a subfolder (base URL https://example.org/subsite)
    addresses its archive as https://example.org/subsite/archive/. Comparing
    that whole path with /archive/ found no match, so a structure change left
    the link pointing at a folder that no longer existed (W-09). The subfolder
    is taken off for the comparison and handed back for rebuilding the link;
    a path outside it (/subsite2/…) is not this site's."""
    from .content import normalize_public_url
    raw = str(raw_url or '').strip()
    if not raw:
        return None
    try:
        parsed = urlparse(raw)
    except ValueError:
        return None
    base = safe_urlparse(str(config.get('base_url') or '').strip())
    absolute = bool(parsed.scheme or parsed.netloc)
    prefix = ''
    if absolute:
        if not _same_site_address(parsed, base):
            return None
        candidate = parsed.path or '/'
        base_path = base.path.strip('/')
        if base_path:
            prefix = '/' + base_path
            if candidate in (prefix, prefix + '/'):
                candidate = '/'
            elif candidate.startswith(prefix + '/'):
                candidate = candidate[len(prefix):]
            else:
                return None
    else:
        candidate = parsed.path or raw
    return (normalize_public_url(candidate), parsed, absolute, prefix)

def _menu_url_with_path(raw_url: Any, parsed: Any, absolute: bool, new_path: str, prefix: str='') -> str:
    from .content import normalize_public_url
    raw = str(raw_url or '')
    replacement = normalize_public_url(new_path)
    if absolute and prefix:
        replacement = prefix + replacement
    if not absolute and (not raw.startswith('/')) and (replacement != '/'):
        replacement = replacement.lstrip('/')
    return parsed._replace(path=replacement).geturl()

def _tag_page_moves(config: dict[str, Any], slugs: dict[str, str]) -> dict[str, str]:
    """Old tag page address to the new one, for each changed tag slug - none where no tag pages are made: there
    /themen/klee/ may be the address of a post, and its menu links stay (own find with AP-127)."""
    from .config import yes
    base = tag_base_slug(config)
    return {f'/{base}/{old}/': f'/{base}/{new}/' for old, new in slugs.items() if old != new} if yes(config.get('tags_enabled')) else {}

def _move_menu_paths(config: dict[str, Any], moves: dict[str, str], owned: Any=()) -> bool:
    """Point explicit menu links at local addresses that moved (D4).

    ``moves`` maps old to new public paths; a link below an old path (a further
    page of a tag or category) moves along - not one below an address of its own
    in ``owned``, a search at /themen/wald/suche/ (AP-135). Query and fragment stay,
    as does the subfolder of the base URL. Changes ``config``; True if a link moved."""
    from .content import normalize_public_url
    ordered = sorted(((normalize_public_url(old), normalize_public_url(new)) for old, new in moves.items()), key=lambda pair: -len(pair[0]))
    changed = False
    for menu_key in ('menu', 'footer_menu', 'widget_menu'):
        items = config.get(menu_key)
        for item in items if isinstance(items, list) else []:
            raw = str(item.get('url') or '').strip() if isinstance(item, dict) else ''
            parts = _internal_menu_url_parts(config, raw) if raw else None
            if not parts:
                continue
            path, parsed, absolute, prefix = parts
            for old, new in ordered:
                if path == old or (old.endswith('/') and path.startswith(old) and not any(o != old and o.startswith(old) and path.startswith(o) for o in owned)):
                    item['url'] = _menu_url_with_path(raw, parsed, absolute, normalize_public_url(new + path[len(old):]), prefix)
                    changed = True
                    break
    return changed

def _take_menu_paths(config: dict[str, Any], paths: list[str], owned: Any=()) -> list[dict[str, Any]]:
    """Take explicit menu links to local addresses that go away, and to the
    pages below them, out of ``config``; return them with their list and place
    for the trash entry that brings them back (NT-Z1)."""
    from .content import normalize_public_url
    wanted = [normalize_public_url(path) for path in paths]

    def goes(item: Any) -> bool:
        parts = _internal_menu_url_parts(config, item.get('url')) if isinstance(item, dict) else None
        return bool(parts) and any((parts[0] == path or (path.endswith('/') and parts[0].startswith(path) and not any(o != path and o.startswith(path) and parts[0].startswith(o) for o in owned)) for path in wanted))  # (AP-135)
    return _split_menus(config, goes)

def _split_menus(config: dict[str, Any], goes: Any) -> list[dict[str, Any]]:
    """Take the menu items ``goes`` names out of the three menus of
    ``config``; return each with its list, place and the items that stay next
    to it."""
    taken: list[dict[str, Any]] = []
    for menu_key in ('menu', 'footer_menu', 'widget_menu'):
        items = config.get(menu_key)
        if not isinstance(items, list):
            continue
        kept: list[Any] = []
        for index, item in enumerate(items):
            if goes(item):
                taken.append({'menu_key': menu_key, 'index': index, 'item': copy.deepcopy(item), 'place': len(kept), 'kept': kept})
            else:
                kept.append(item)
        config[menu_key] = kept
    for reference in taken:
        reference.update(_menu_neighbours(reference.pop('kept'), reference.pop('place')))
    return taken

def _menu_neighbours(kept: list[Any], place: int) -> dict[str, Any]:
    """The items that stay before and after a menu item taken out at
    ``place`` of the shortened list ``kept``, nearest first. A fixed place
    alone pointed into a menu that other entries had left or joined in
    between: restored in another order, an item came back ahead of its old
    neighbours (NTG-R4)."""
    def anchors(items: list[Any]) -> list[dict[str, Any]]:
        return [{'label': item.get('label'), 'url': item.get('url')} for item in items if isinstance(item, dict)]
    return {'previous': anchors(kept[:place][::-1]), 'next': anchors(kept[place:])}

def _menu_insert_index(menu: list[Any], reference: dict[str, Any], placed: list[Any]) -> int:
    """Where a menu item from the trash goes back: before the nearest item
    that followed it and is there, else after the nearest one before it and
    the items this restore put there already, else at its old place.
    ``placed`` holds those items. A neighbour is known by its text and link,
    or by its text alone: its link may have moved meanwhile, with a new post
    address or the post back from a replacement category."""
    from .domain import _restore_index
    others = [position for position, item in enumerate(menu) if isinstance(item, dict) and (not any((item is other for other in placed)))]

    def find(anchors: Any) -> int | None:
        for anchor in anchors if isinstance(anchors, list) else []:
            if isinstance(anchor, dict):
                for same in (('label', 'url'), ('label',)):
                    found = next((position for position in others if all((menu[position].get(key) == anchor.get(key) for key in same))), None)
                    if found is not None:
                        return found
        return None
    following = find(reference.get('next'))
    if following is not None:
        return following
    before = find(reference.get('previous'))
    if before is None:
        return _restore_index(reference.get('index'), len(menu))
    position = before + 1
    while position < len(menu) and any((menu[position] is other for other in placed)):
        position += 1
    return position

def migrate_structure_menu_links(project: Path | str, old_config: dict[str, Any], new_config: dict[str, Any]) -> bool:
    """Keep explicit menu targets valid when generated structure URLs change.

    Known post routes are mapped exactly across URL modes. Generated collection
    namespaces are rewritten by prefix, including pagination/detail links. When a
    feature is disabled, its now-dead internal menu links are removed. External
    domains remain untouched; query strings and fragments are preserved.
    """
    from .config import project_path, yes
    from .content import load_posts, normalize_public_url
    project = project_path(project)
    exact: dict[str, str | None] = {}
    prefixes: list[tuple[str, str | None]] = []
    try:
        posts = load_posts(project)
    except Exception:
        posts = []
    for post in posts:
        old_url = normalize_public_url(post_url(old_config, post))
        new_url = normalize_public_url(post_url(new_config, post))
        if old_url != new_url:
            exact[old_url] = new_url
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
    if yes(old_config.get('rss_enabled')) and (not yes(new_config.get('rss_enabled'))):
        exact[normalize_public_url(feed_url(old_config))] = None
    changed = False
    for menu_key in ('menu', 'footer_menu', 'widget_menu'):
        items = new_config.get(menu_key)
        if not isinstance(items, list):
            continue
        old_items = old_config.get(menu_key)
        old_urls = {str(item.get('url') or '').strip() for item in (old_items if isinstance(old_items, list) else []) if isinstance(item, dict)}
        kept: list[dict[str, Any]] = []
        for item in items:
            if not isinstance(item, dict):
                kept.append(item)
                continue
            raw_item_url = str(item.get('url') or '').strip()
            if raw_item_url not in old_urls:
                kept.append(item)
                continue
            parts = _internal_menu_url_parts(old_config, raw_item_url)
            if not parts:
                kept.append(item)
                continue
            path, parsed, absolute, prefix = parts
            unchanged = object()
            replacement: str | None | object = unchanged
            if path in exact:
                replacement = exact[path]
            else:
                for old_prefix, new_prefix in prefixes:
                    if old_prefix == old_section and any(path.startswith(owned) for owned in old_feature_paths):
                        continue
                    if any(owned != old_prefix and owned.startswith(old_prefix) and path.startswith(owned) for owned in old_feature_paths):
                        continue  # a feature further down owns it: a search at /themen/wald/suche/ is no tag page (AP-135)
                    if path == old_prefix or path.startswith(old_prefix):
                        if new_prefix is None:
                            replacement = None
                        else:
                            suffix = path[len(old_prefix):]
                            replacement = normalize_public_url(new_prefix + suffix)
                        break
            if replacement is unchanged:
                kept.append(item)
                continue
            changed = True
            if replacement is None:
                continue
            updated = copy.deepcopy(item)
            updated['url'] = _menu_url_with_path(item.get('url'), parsed, absolute, replacement, prefix)
            kept.append(updated)
        new_config[menu_key] = kept
    return changed

def structure_summary(config: dict[str, Any]) -> list[dict[str, str]]:
    """The addresses the website has, named in the language of the interface (FT-14)."""
    from .config import yes
    from .i18n import _
    rows = [{'name': _('Home page'), 'url': '/', 'note': _('always active')}]
    mode = str(config.get('post_url_mode') or 'root')
    if mode == 'root':
        rows.append({'name': _('Posts'), 'url': '/{slug}/', 'note': _('directly under the domain')})
    elif mode == 'section':
        rows.append({'name': _('Posts'), 'url': f'/{post_section_slug(config)}/{{slug}}/', 'note': _('in a freely named section')})
        if yes(config.get('post_index_enabled')):
            rows.append({'name': _('Post index'), 'url': post_index_url(config), 'note': _('automatic index')})
    elif mode == 'date':
        rows.append({'name': _('Posts'), 'url': '/YYYY/MM/{slug}/', 'note': _('date-based permalinks')})
    else:
        rows.append({'name': _('Posts'), 'url': '/' + _('{category}') + '/{slug}/', 'note': _('permalink contains the post category')})
    if yes(config.get('category_enabled')):
        rows.append({'name': _('Categories'), 'url': category_index_url(config), 'note': _('index of all categories')})
        rows.append({'name': _('Category pages'), 'url': f'/{category_base_slug(config)}/' + _('{category}') + '/', 'note': _('automatic index pages from post categories')})
    if yes(config.get('tags_enabled')):
        rows.append({'name': _('Tags'), 'url': tag_index_url(config), 'note': _('index of all tags')})
        rows.append({'name': _('Tag pages'), 'url': f'/{tag_base_slug(config)}/{{tag}}/', 'note': _('automatically from post tags')})
    if yes(config.get('archive_enabled')):
        rows.append({'name': _('Archive'), 'url': archive_url(config), 'note': _('automatic index')})
    if yes(config.get('search_enabled')):
        rows.append({'name': _('Search'), 'url': search_url(config), 'note': _('local in-browser search, no external services')})
    if yes(config.get('rss_enabled')):
        rows.append({'name': 'RSS', 'url': feed_url(config), 'note': _('feed file')})
    rows.append({'name': _('Static pages'), 'url': '/' + _('{page-slug}') + '/', 'note': _('from the Pages tab')})
    return rows

def absolute_url(config: dict[str, Any], path: str) -> str:
    from .domain import is_http_url
    from .markdown import _safe_relative_url
    base = str(config.get('base_url') or '').strip().rstrip('/')
    if not is_http_url(base):
        return ''
    path = str(path or '').strip()
    if is_http_url(path):
        return path
    if not _safe_relative_url(path):
        return ''
    if not path.startswith('/'):
        path = '/' + path
    return base + path

def absolute_image(config: dict[str, Any], image: str) -> str:
    from .domain import is_http_url
    from .markdown import safe_url
    image = str(image or '').strip()
    if not image:
        return ''
    if is_http_url(image):
        return image
    if safe_url(image) == '#':
        return ''
    return absolute_url(config, image)

# Region written with a bare language code in og:locale; a language not listed
# gets no og:locale rather than a guessed one.
OG_LOCALE_REGIONS = {'cs': 'CZ', 'da': 'DK', 'de': 'DE', 'en': 'US', 'es': 'ES', 'fi': 'FI', 'fr': 'FR', 'it': 'IT', 'nl': 'NL', 'pl': 'PL', 'pt': 'PT', 'sv': 'SE'}

def og_locale(language: Any) -> str:
    """The og:locale for the website language (de -> de_DE, de-AT -> de_AT)."""
    match = re.fullmatch('([A-Za-z]{2,3})(?:[-_]([A-Za-z]{2}))?', str(language or '').strip())
    if not match:
        return ''
    code = match.group(1).lower()
    region = (match.group(2) or OG_LOCALE_REGIONS.get(code, '')).upper()
    return f'{code}_{region}' if region else ''

def iso_with_offset(value: Any) -> str:
    """A stored wall clock time with the local offset valid on that date.

    Stored times are the author's local wall clock (ADR-0005); search engines
    read a time without an offset in a time zone of their choosing. Where no
    true offset can be determined the time stays as stored; an offset with
    seconds (historical local mean time) is written as the same instant in UTC.
    """
    import datetime as _dt
    raw = str(value or '').strip()
    try:
        moment = _dt.datetime.fromisoformat(raw)
    except ValueError:
        return raw
    if moment.tzinfo is None:
        try:
            moment = moment.astimezone()
        except (ValueError, OverflowError, OSError):
            return raw
    offset = moment.utcoffset()
    if offset is not None and offset.total_seconds() % 60:
        moment = moment.astimezone(_dt.timezone.utc)
    return moment.isoformat(timespec='minutes')

def last_change_iso(entry: dict[str, Any]) -> str:
    """The last change of a post or page, at the earliest its publication,
    with the offset of that date: <lastmod> of the sitemap (JP-11) and
    dateModified (JP-11b). Empty when the date cannot be read or no offset is
    known: no guessed date."""
    import datetime as _dt
    if entry.get('date_unreadable'):
        return ''
    keys = ('date',) if entry.get('modified_unreadable') else ('date', 'modified')
    moments = []
    for key in keys:
        text = iso_with_offset(entry.get(key))
        try:
            moment = _dt.datetime.fromisoformat(text)
        except ValueError:
            continue
        if moment.tzinfo is not None:
            moments.append((moment, text))
    return max(moments)[1] if moments else ''

def render_json_ld(config: dict[str, Any], *, title: str, description: str, page_path: str, image: str='', page_type: str='website', date: str='', modified: str='', author: str='') -> str:
    from .domain import today
    base_url = absolute_url(config, page_path)
    if page_type != 'article':
        return ''
    data = {'@context': 'https://schema.org', '@type': 'Article', 'headline': title, 'description': description, 'url': base_url}
    # An author without a name is no author for search engines.
    name = str(author or config.get('author') or '').strip()
    if name:
        data['author'] = {'@type': 'Person', 'name': name}
    data['datePublished'] = iso_with_offset(date) if date else today()
    later = last_change_iso({'date': date, 'modified': modified}) if date else ''
    data['dateModified'] = later or (iso_with_offset(modified or date) if modified or date else today())
    img = absolute_image(config, image)
    if img:
        data['image'] = [img]
    payload = json.dumps(data, ensure_ascii=False).replace('&', '\\u0026').replace('<', '\\u003C').replace('>', '\\u003E')
    return '<script type="application/ld+json">' + payload + '</script>'

def page_titles(config: dict[str, Any], title: str, seo_title: str='', as_written: bool=False) -> tuple[str, str, str]:
    """(browser title, title of link previews, title of structured data) of a
    page. The website name was always added, also to an own SEO title, and
    link previews and JSON-LD always took the SEO title (FI-1, JP-12). As
    chosen under Design: the name everywhere (default), in the browser title
    alone or nowhere; an own SEO title as written; previews and structured
    data with the title of the post; the separator of one's own.
    ``as_written``: the title stands as it is everywhere - the SEO title of
    the start page, which stands where the website name alone stood (ZF-8)."""
    from .config import yes
    from .i18n import public_site_title
    if as_written:
        return (title, title, title)
    site_title = public_site_title(config)
    mode = str(config.get('title_site_name') or 'always')
    separator = str(config.get('title_separator') or '').strip() or '\u00b7'
    seo_title = str(seo_title or '').strip()
    as_is = bool(seo_title) and yes(config.get('seo_title_as_is') or 'no')

    def named(text: str, place: str) -> str:
        if text == site_title or mode == 'never' or (mode == 'browser' and place == 'preview'):
            return text
        return f'{text} {separator} {site_title}'
    browser = seo_title if as_is else named(seo_title or title, 'browser')
    data = title if str(config.get('preview_title') or 'seo') == 'title' and title else (seo_title or title)
    preview = data if as_is and data == seo_title else named(data, 'preview')
    return (browser, preview, data)

def render_meta_tags(config: dict[str, Any], *, title: str, description: str, page_path: str, image: str='', page_type: str='website', robots: str='index,follow', googlebot_robots: str='', googlebot_news_robots: str='', bing_robots: str='', seo_title: str='', canonical_override: str='', date: str='', modified: str='', author: str='', image_alt: str='', image_size: tuple[int, int] | None=None, title_as_written: bool=False) -> str:
    from .domain import clean_bing_robots, clean_optional_robots, clean_robots, is_http_url
    from .i18n import public_site_title
    desc = description or config.get('meta_description') or config.get('subtitle') or ''
    site_title = public_site_title(config)
    _browser_title, page_title, display_title = page_titles(config, title, seo_title, title_as_written)
    canonical = canonical_override.strip() if isinstance(canonical_override, str) else ''
    if canonical and (not is_http_url(canonical)):
        canonical = ''
    canonical = canonical or absolute_url(config, page_path)
    img_abs = absolute_image(config, image or config.get('social_image') or '')
    canonical_robots = clean_robots(robots or 'index,follow')
    canonical_googlebot_robots = clean_optional_robots(googlebot_robots)
    canonical_googlebot_news_robots = clean_optional_robots(googlebot_news_robots)
    canonical_bing_robots = clean_bing_robots(bing_robots)
    tags = [f'<meta name="description" content="{html.escape(desc, quote=True)}">', f'<meta name="robots" content="{html.escape(canonical_robots, quote=True)}">', f'<meta property="og:site_name" content="{html.escape(site_title, quote=True)}">', f'<meta property="og:title" content="{html.escape(page_title, quote=True)}">', f'<meta property="og:description" content="{html.escape(desc, quote=True)}">', f'<meta property="og:type" content="{html.escape(page_type, quote=True)}">', f'''<meta name="twitter:card" content="{('summary_large_image' if img_abs else 'summary')}">''', f'<meta name="twitter:title" content="{html.escape(page_title, quote=True)}">', f'<meta name="twitter:description" content="{html.escape(desc, quote=True)}">']
    crawler_tags: list[str] = []
    if canonical_googlebot_robots:
        crawler_tags.append(f'<meta name="googlebot" content="{html.escape(canonical_googlebot_robots, quote=True)}">')
    if canonical_googlebot_news_robots:
        crawler_tags.append(f'<meta name="googlebot-news" content="{html.escape(canonical_googlebot_news_robots, quote=True)}">')
    if canonical_bing_robots:
        crawler_tags.append(f'<meta name="bingbot" content="{html.escape(canonical_bing_robots, quote=True)}">')
    tags[2:2] = crawler_tags
    locale = og_locale(config.get('language'))
    if locale:
        tags.insert(tags.index(f'<meta property="og:type" content="{html.escape(page_type, quote=True)}">') + 1, f'<meta property="og:locale" content="{locale}">')
    if canonical:
        tags.append(f'<link rel="canonical" href="{html.escape(canonical, quote=True)}">')
        tags.append(f'<meta property="og:url" content="{html.escape(canonical, quote=True)}">')
    if img_abs:
        tags.append(f'<meta property="og:image" content="{html.escape(img_abs, quote=True)}">')
        if image_size:
            tags.append(f'<meta property="og:image:width" content="{int(image_size[0])}">')
            tags.append(f'<meta property="og:image:height" content="{int(image_size[1])}">')
        alt = str(image_alt or '').strip()
        if alt:
            tags.append(f'<meta property="og:image:alt" content="{html.escape(alt, quote=True)}">')
        tags.append(f'<meta name="twitter:image" content="{html.escape(img_abs, quote=True)}">')
        if alt:
            tags.append(f'<meta name="twitter:image:alt" content="{html.escape(alt, quote=True)}">')
    json_ld = render_json_ld(config, title=display_title, description=desc, page_path=page_path, image=image, page_type=page_type, date=date, modified=modified, author=author)
    if json_ld:
        tags.append(json_ld)
    return '\n  '.join(tags)

def system_public_urls(config: dict[str, Any]) -> set[str]:
    """The addresses Werkstatt builds itself. A menu link to one of them is no
    link to a page, whatever draft or trashed page carries that slug (N2-6)."""
    from .config import yes
    from .content import normalize_public_url
    urls = ['/']
    for key, url in (('post_index_enabled', post_index_url), ('archive_enabled', archive_url), ('search_enabled', search_url), ('tags_enabled', tag_index_url), ('category_enabled', category_index_url)):
        if yes(config.get(key)):
            urls.append(url(config))
    return {normalize_public_url(url) for url in urls}

def menu_links_not_online(config: dict[str, Any], posts: list[dict[str, Any]], pages: list[dict[str, Any]]) -> list[tuple[str, dict[str, str]]]:
    """(Menu, item) of every switched-on link to a post or page that is not on the website.

    Only entries Werkstatt knows: a link to nothing at all stays, and the
    project check reports it as a dead link."""
    from .config import _clean_menu
    from .content import is_public_post, is_public_status, normalize_public_url
    public: set[str] = set()
    hidden: set[str] = set()
    for post in posts:
        (public if is_public_post(post) else hidden).add(normalize_public_url(post_url(config, post)))
    for page in pages:
        (public if is_public_status(page.get('status')) else hidden).add(normalize_public_url(f"/{page.get('slug')}/"))
    hidden -= public | system_public_urls(config)
    # With dated addresses an unreadable date no longer says which address the post had.
    undated = {str(post.get('slug')) for post in posts if post.get('date_unreadable')} if str(config.get('post_url_mode') or '') == 'date' else set()
    found: list[tuple[str, dict[str, str]]] = []
    for menu_key in ('menu', 'footer_menu', 'widget_menu'):
        for item in _clean_menu(config.get(menu_key)):
            parts = _internal_menu_url_parts(config, item.get('url'))
            dated = re.fullmatch('/[0-9]{4}/[0-9]{2}/([^/]+)/', parts[0]) if parts else None
            if item.get('enabled') != 'no' and parts and (parts[0] in hidden or (dated and dated.group(1) in undated and parts[0] not in public)):
                found.append((menu_key, item))
    return found

def menu_items(config: dict[str, Any], menu_key: str='header') -> list[dict[str, str]]:
    from .config import _clean_menu
    if menu_key == 'footer':
        return _clean_menu(config.get('footer_menu'))
    if menu_key == 'widget':
        return _clean_menu(config.get('widget_menu'))
    return _clean_menu(config.get('menu'))

def render_menu(config: dict[str, Any], root: str, menu_key: str='header', project: Path | str | None=None) -> str:
    """Render one navigation menu exactly as the project stored it.

    Menu labels used to be run through a small German-to-English table on
    English sites, so a label the author had typed themselves - "Archiv" is a
    perfectly good German word on an English page too - was silently replaced in
    the published output, with no setting to stop it. The starter menus are
    localized where they are created (starter.py), which is where a language
    decision belongs; what the project has stored is the author's text and is
    published unchanged.
    """
    from .config import yes
    from .content import load_pages, normalize_public_url, public_pages
    links = []
    used_urls: set[str] = set()
    for item in menu_items(config, menu_key):
        if item.get('enabled') == 'no':
            continue
        label = html.escape(str(item.get('label', '')))
        raw_url = item.get('url', '')
        href = local_href(root, raw_url)
        internal_parts = _internal_menu_url_parts(config, raw_url)
        if internal_parts:
            used_urls.add(internal_parts[0])
        # Both only when chosen for this item: nothing is added on its own (round M).
        target = ' target="_blank"' if item.get('new_window') == 'yes' else ''
        rel = ' '.join(str(item.get('rel') or '').split())
        links.append(f'<a href="{href}"{target}' + (f' rel="{html.escape(rel, quote=True)}"' if rel else '') + f'>{label}</a>')
    if menu_key == 'header' and project is not None:
        automatic_pages = config.get('_public_pages') if '_public_pages' in config else public_pages(load_pages(project))
        for page in automatic_pages:
            if not yes(page.get('show_in_menu')):
                continue
            url = f"/{page.get('slug')}/"
            normalized = normalize_public_url(url)
            if normalized in used_urls:
                continue
            raw_label = str(page.get('menu_label') or page.get('title') or page.get('slug') or '')
            label = html.escape(raw_label)
            href = local_href(root, url)
            used_urls.add(normalized)
            links.append(f'<a href="{href}">{label}</a>')
    return '\n        '.join(links)

def render_brand_html(config: dict[str, Any], root: str) -> str:
    from .i18n import public_site_title
    plain_title = public_site_title(config)
    title = html.escape(plain_title, quote=False)
    subtitle = str(config.get('subtitle') or '') if config.get('show_subtitle') != 'no' else ''
    subtitle_html = html.escape(subtitle, quote=False)
    logo = str(config.get('header_logo') or '').strip()
    branding = str(config.get('header_branding') or 'title_slogan')
    show_logo = branding in {'logo_title', 'logo_title_slogan', 'logo_only'} and bool(logo)
    show_title = branding in {'title', 'title_slogan', 'logo_title', 'logo_title_slogan'} or not show_logo
    show_subtitle = branding in {'title_slogan', 'logo_title_slogan'} and bool(subtitle)
    parts: list[str] = []
    if show_logo:
        alt = plain_title if not show_title else ''
        parts.append(f'<img class="brand-logo" src="{local_href(root, logo)}" alt="{html.escape(alt, quote=True)}">')
    if show_title:
        text_parts = [f'<span class="brand-title">{title}</span>']
        text_parts.append(f"""<span class="brand-subtitle {('is-hidden' if not show_subtitle else '')}">{subtitle_html}</span>""")
        parts.append('<span class="brand-text">' + ''.join(text_parts) + '</span>')
    return ''.join(parts)
