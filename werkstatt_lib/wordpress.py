# SPDX-License-Identifier: AGPL-3.0-only
# Werkstatt – © 2026 Jools – https://kjojo.de
# GNU AGPL v3 with additional terms under section 7, see LICENSE
"""WordPress WXR/XML safety, parsing, and low-level normalization."""

from __future__ import annotations





import re


import posixpath
import xml.etree.ElementTree as ET
from html.parser import HTMLParser

from pathlib import Path
from typing import Any
from urllib.parse import unquote

from .html_reading import BoundedReferenceFeed, attribute_unescape, html_unescape
from .defaults import IMAGE_IMPORT_EXTENSIONS
from .domain import url_parts

WORDPRESS_SHORTCODE_RE = re.compile('\\[(?!/?(?:caption|embed|gallery)\\b|WordPress[ -])([a-zA-Z][a-zA-Z0-9_-]*)(?:\\s[^\\]]{0,2000})?\\](?:[\\s\\S]{0,2000}?\\[/\\1\\])?', re.S)
WORDPRESS_MEDIA_EXTENSIONS = IMAGE_IMPORT_EXTENSIONS | {'.pdf', '.doc', '.docx', '.xls', '.xlsx', '.ppt', '.pptx', '.zip', '.txt', '.rtf', '.csv', '.mp3', '.mp4', '.webm', '.ogg', '.wav', '.mov'}

def xml_local_name(tag: str) -> str:
    tag = str(tag or '')
    if '}' in tag:
        return tag.rsplit('}', 1)[1]
    if ':' in tag:
        return tag.rsplit(':', 1)[1]
    return tag

def xml_namespace(tag: str) -> str:
    tag = str(tag or '')
    if tag.startswith('{') and '}' in tag:
        return tag[1:].split('}', 1)[0]
    return ''

def child_text_local(elem: ET.Element, local: str, default: str='') -> str:
    for child in list(elem):
        if xml_local_name(child.tag) == local:
            return str(child.text or '')
    return default

def child_text_ns(elem: ET.Element, namespace_hint: str, local: str, default: str='') -> str:
    for child in list(elem):
        if xml_local_name(child.tag) == local and namespace_hint in xml_namespace(child.tag):
            return str(child.text or '')
    return default

def parse_wordpress_date(*values: Any) -> str:
    """The first readable date. wp:post_date carries the blog wall clock and is
    asked for first; pubDate is the fallback and some exports write it in GMT."""
    from .domain import now_timestamp
    from .foreign_forms import read_datetime_text
    for value in values:
        raw = str(value or '').strip()
        if not raw or raw.startswith('0000-00-00'):
            continue
        readable = read_datetime_text(raw)
        if readable is not None:
            return readable.isoformat(timespec='minutes')
    return now_timestamp()

def wordpress_status(value: Any) -> str:
    status = str(value or '').strip().lower()
    if status == 'publish':
        return 'veröffentlicht'
    if status == 'private':
        return 'privat'
    return 'entwurf'

def wordpress_upload_subpath_from_parts(parts: list[str]) -> str:
    lower = [p.lower() for p in parts]
    start = -1
    for i in range(len(lower) - 1):
        if lower[i] == 'wp-content' and lower[i + 1] == 'uploads':
            start = i + 2
            break
    if start < 0 and 'uploads' in lower:
        start = lower.index('uploads') + 1
    if start < 0 or start >= len(parts):
        return ''
    rest = [p for p in parts[start:] if p]
    if not rest:
        return ''
    return posixpath.normpath('/'.join(rest)).lstrip('./')

def wordpress_upload_key_from_name(name: str) -> str:
    from .import_storage import archive_member_path
    rel = archive_member_path(name)
    sub = wordpress_upload_subpath_from_parts(list(rel.parts))
    if not sub:
        return ''
    suffix = Path(sub).suffix.lower()
    if suffix not in WORDPRESS_MEDIA_EXTENSIONS:
        return ''
    return sub.replace('\\', '/')

def wordpress_ref_path(ref: str) -> str:
    raw = html_unescape(str(ref or '').strip().strip('"').strip("'"))
    if not raw:
        return ''
    try:
        parsed = url_parts(raw)
        path = parsed.path or raw
    except Exception:
        path = raw
    path = unquote(path.split('#', 1)[0].split('?', 1)[0])
    return posixpath.normpath(path).replace('\\', '/')

def wordpress_upload_key_from_ref(ref: str) -> str:
    raw = html_unescape(str(ref or '').strip())
    try:
        parsed = url_parts(raw)
    except Exception:
        parsed = url_parts('')
    path = wordpress_ref_path(raw).lstrip('/')
    if not path:
        return ''
    parts = [p for p in path.split('/') if p]
    sub = wordpress_upload_subpath_from_parts(parts)
    if sub:
        return sub
    if parsed.scheme and parsed.netloc:
        return ''
    suffix = Path(path).suffix.lower()
    if suffix in WORDPRESS_MEDIA_EXTENSIONS:
        return path
    return ''

def wordpress_expected_upload_path(key_or_ref: str) -> str:
    """Return the expected ZIP path for a WordPress upload reference."""
    key = wordpress_upload_key_from_ref(key_or_ref) or str(key_or_ref or '').replace('\\', '/').lstrip('/')
    key = key.strip()
    if not key or any((ch.isspace() for ch in key)) or any((ch in key for ch in '|<>[]{}"\'')):
        return ''
    if Path(key).suffix.lower() not in WORDPRESS_MEDIA_EXTENSIONS:
        return ''
    if key.lower().startswith('wp-content/uploads/'):
        return key
    return 'wp-content/uploads/' + key.lstrip('/')

def wordpress_expected_upload_paths(rows: list[dict[str, Any]], limit: int=2000) -> list[str]:
    """Copyable list of detected media paths from WordPress references."""
    paths: list[str] = []
    seen: set[str] = set()
    for row in rows or []:
        key = str(row.get('upload_key') or '').strip()
        expected = str(row.get('expected_zip_path') or '').strip() or wordpress_expected_upload_path(key)
        if expected and expected not in seen:
            seen.add(expected)
            paths.append(expected)
        if len(paths) >= limit:
            break
    return paths

def wordpress_archive_payload(path: Path) -> tuple[bytes, dict[str, Any]]:
    from .archive_io import _safe_zip, _text_import_file_size_ok, _zip_text_member_size_ok
    from .i18n import _
    from .import_storage import safe_plain_import_infos
    if path.suffix.lower() in {'.xml', '.wxr'}:
        _text_import_file_size_ok(path)
        return (path.read_bytes(), {'source_name': path.name, 'ignored_files': [], 'media_files': []})
    with _safe_zip(path) as zf:
        infos = safe_plain_import_infos(zf)
        xml_names = [info.filename for info in infos if Path(info.filename).suffix.lower() == '.xml']
        if not xml_names:
            raise ValueError(_('No WordPress WXR/XML file was found in this ZIP file.'))
        xml_names.sort(key=lambda name: (0 if 'wordpress' in name.lower() or 'wxr' in name.lower() else 1, len(name), name))
        chosen = xml_names[0]
        _zip_text_member_size_ok(zf, chosen)
        media_files: list[dict[str, str]] = []
        ignored: list[str] = []
        for info in infos:
            name = info.filename
            if name == chosen:
                continue
            if Path(name).suffix.lower() == '.xml':
                ignored.append(name)
                continue
            key = wordpress_upload_key_from_name(name)
            if key:
                media_files.append({'file': name, 'key': key, 'basename': Path(key).name.lower()})
            else:
                ignored.append(name)
        return (zf.read(chosen), {'source_name': chosen, 'ignored_files': ignored, 'media_files': media_files})

def _xml_decode_for_dtd_scan(data: bytes) -> str:
    """Decode XML bytes to text for prolog inspection, honouring the encoding.

    A byte-only scan silently fails on UTF-16/UTF-32, where ``<`` is not the single
    byte ``0x3C`` and a ``<!DOCTYPE`` therefore never matches. expat autodetects the
    encoding from a byte-order mark or the first bytes of the document (XML spec
    appendix F). The same rules are applied here so the DTD guard cannot be bypassed
    by choosing an accepted-but-unscanned encoding. Single-byte encodings keep their
    ASCII-compatible prolog tokens, so a permissive UTF-8 decode is sufficient there.
    """
    if data[:3] == b'\xef\xbb\xbf':
        return data[3:].decode('utf-8', 'replace')
    if data[:4] == b'\xff\xfe\x00\x00':
        return data[4:].decode('utf-32-le', 'replace')
    if data[:4] == b'\x00\x00\xfe\xff':
        return data[4:].decode('utf-32-be', 'replace')
    if data[:2] == b'\xff\xfe':
        return data[2:].decode('utf-16-le', 'replace')
    if data[:2] == b'\xfe\xff':
        return data[2:].decode('utf-16-be', 'replace')
    if data[:4] == b'<\x00\x00\x00':
        return data.decode('utf-32-le', 'replace')
    if data[:4] == b'\x00\x00\x00<':
        return data.decode('utf-32-be', 'replace')
    if data[:4] == b'<\x00?\x00' or data[:2] == b'<\x00':
        return data.decode('utf-16-le', 'replace')
    if data[:4] == b'\x00<\x00?' or data[:2] == b'\x00<':
        return data.decode('utf-16-be', 'replace')
    return data.decode('utf-8', 'replace')

def _xml_has_dangerous_dtd(data: bytes) -> bool:
    """True if a DTD (``<!DOCTYPE ...>``) is declared in the XML prolog.

    Valid WordPress WXR exports have no DTD. A DTD is the prerequisite for
    entity definitions (entity expansion / "billion laughs" as a local
    denial of service) and for entity-based XXE. The protection is deliberately
    independent of the specific libexpat version, so that it also works on older systems
    whose built-in amplification brake may be missing.

    It does not search the raw text for patterns (that could be bypassed via comment
    padding and would falsely trigger on harmless content like ``<!ENTITY`` in the post text).
    Instead the prolog is decoded encoding-aware and walked correctly:
    byte-order mark, whitespace, XML declaration/processing instructions and comments
    are skipped. If ``<!DOCTYPE`` is hit **before** the root element, it is
    rejected; once the root element starts, a DTD is no longer possible.
    """
    text = _xml_decode_for_dtd_scan(data)
    n = len(text)
    i = 0
    while i < n:
        ch = text[i]
        if ch in ' \t\r\n\x0c\x0b':
            i += 1
            continue
        if text.startswith('<?', i):
            end = text.find('?>', i + 2)
            if end == -1:
                return False
            i = end + 2
            continue
        if text.startswith('<!--', i):
            end = text.find('-->', i + 4)
            if end == -1:
                return False
            i = end + 3
            continue
        if text[i:i + 9].upper() == '<!DOCTYPE':
            return True
        return False
    return False

def wordpress_root_from_bytes(data: bytes) -> ET.Element:
    from .i18n import _
    if _xml_has_dangerous_dtd(data):
        raise ValueError(_('This WordPress file contains a DTD or entity definition and is not processed for security reasons. Export the WXR file without a DTD.'))
    try:
        return ET.fromstring(data)
    except ET.ParseError as exc:
        raise ValueError(_('This file is not a valid WordPress WXR/XML file.')) from exc

def wordpress_items(root: ET.Element) -> list[ET.Element]:
    return [elem for elem in root.iter() if xml_local_name(elem.tag) == 'item']

def decode_wordpress_slug(value: str) -> str:
    """WordPress sometimes delivers post_name percent-encoded. Decode before slugifying."""
    raw = str(value or '').strip()
    if not raw:
        return ''
    try:
        return unquote(raw)
    except Exception:
        return raw

def slug_with_suffix(base: str, suffix: str, max_len: int=90) -> str:
    """Append a short suffix without exceeding the slug length limit."""
    from .domain import slugify
    clean_base = slugify(base) or 'wordpress'
    clean_suffix = slugify(suffix) or 'import'
    tail = '-' + clean_suffix
    room = max(12, max_len - len(tail))
    trimmed = clean_base[:room].strip('-') or 'wordpress'
    return (trimmed + tail)[:max_len].strip('-') or clean_suffix

def make_unique_import_slug(base: str, used: set[str], suffix: str) -> str:
    candidate = slug_with_suffix(base, suffix)
    if candidate not in used:
        return candidate
    i = 2
    while True:
        candidate = slug_with_suffix(base, f'{suffix}-{i}')
        if candidate not in used:
            return candidate
        i += 1

def ensure_wordpress_record_slugs_unique(records: list[dict[str, Any]]) -> int:
    """Prevent import-internal slug collisions that only arise from empty/truncated WP slugs.

    Real existing project slugs stay normal conflicts. This is only about
    mapping several entries of the same WordPress export uniquely before writing.
    """
    from .i18n import _
    used: set[str] = set()
    adjusted = 0
    for index, record in enumerate(records, 1):
        slug = str(record.get('slug') or '').strip() or 'wordpress'
        if slug in used:
            old_slug = slug
            wp_id = str(record.get('wp_post_id') or '').strip() or str(index)
            base = decode_wordpress_slug(str(record.get('wp_post_name') or '')) or str(record.get('title') or 'wordpress')
            slug = make_unique_import_slug(base, used, wp_id)
            record['slug'] = slug
            record['slug_adjusted'] = True
            record['slug_adjusted_from'] = old_slug
            record['slug_adjustment_reason'] = _('The WordPress slug was empty, shortened, or appeared more than once in the export.')
            adjusted += 1
        used.add(slug)
    return adjusted

def is_wordpress_wxr(root: ET.Element) -> bool:
    if xml_local_name(root.tag).lower() != 'rss':
        return False
    for elem in root.iter():
        if xml_local_name(elem.tag) in {'wxr_version', 'post_type', 'post_id'}:
            return True
    return False

def wordpress_item_terms(item: ET.Element) -> tuple[list[str], list[str]]:
    categories: list[str] = []
    tags: list[str] = []
    for child in list(item):
        if xml_local_name(child.tag) != 'category':
            continue
        label = html_unescape(str(child.text or '').strip())
        if not label:
            label = html_unescape(str(child.attrib.get('nicename') or '').strip())
        if not label:
            continue
        domain = str(child.attrib.get('domain') or '').strip().lower()
        if domain == 'post_tag':
            if label not in tags:
                tags.append(label)
        elif domain == 'category':
            if label not in categories:
                categories.append(label)
    return (categories, tags)

class _HtmlText(BoundedReferenceFeed, HTMLParser):
    """The text of HTML without comments, scripts, styles and templates."""
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self.hidden = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self.hidden += tag in {'script', 'style', 'template'}
        self.parts.append(' ')

    def handle_endtag(self, tag: str) -> None:
        if tag in {'script', 'style', 'template'}:
            self.hidden = max(0, self.hidden - 1)
        self.parts.append(' ')

    def handle_data(self, data: str) -> None:
        if not self.hidden:
            self.parts.append(data)

# Inline elements: in a title they stand inside a word, "Mark<sup>up</sup>" is one word (L-02).
_INLINE_TAGS = frozenset({'a', 'abbr', 'b', 'bdi', 'bdo', 'cite', 'code', 'data', 'del', 'dfn', 'em', 'i', 'ins', 'kbd', 'mark', 'q', 's', 'samp', 'small', 'span', 'strong', 'sub', 'sup', 'time', 'u', 'var'})

class _TitleText(_HtmlText):
    """The text of a title: an inline element separates nothing."""
    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag not in _INLINE_TAGS:
            super().handle_starttag(tag, attrs)

    def handle_endtag(self, tag: str) -> None:
        if tag not in _INLINE_TAGS:
            super().handle_endtag(tag)

_TITLE_MARKUP_RE = re.compile('<(?:/?[a-zA-Z]|[!?])')

def title_text(value: str) -> str:
    """A WordPress title as WordPress shows it. Markup in a title is HTML there ("Title <em>With</em> Markup"); taken
    over as text, the website showed the tags (L-02). Entities are decoded as before; "a < b" stays text. A title
    without markup is taken over exactly as before, its spaces included; in one with markup only the spaces HTML
    folds are folded, a no-break space stays (L-10)."""
    if not _TITLE_MARKUP_RE.search(value):
        return html_unescape(value)
    return strip_html_text(value, _TitleText, html_spaces=True)

def strip_html_text(value: str, reader: type[_HtmlText] = _HtmlText, html_spaces: bool = False) -> str:
    """The text of HTML as a browser shows it, on one line. Read by an HTML
    parser: patterns of a bounded length left a long comment, a comment with
    a ">" in it or a long script in the text, and an excerpt became the
    public summary with it (PN-2b)."""
    text = str(value or '')
    # A comment left open runs to the end, as in a browser, under every Python.
    if text.rfind('<!--') > text.rfind('-->'):
        text += '-->'
    parser = reader()
    parser.feed(text)
    # So does a tag left open at the end: it is no text. One Python dropped it, another wrote it out (TP-19).
    if re.match('</?[a-zA-Z]|<[!?]', parser.rawdata):
        parser.rawdata = ''
    parser.close()
    if html_spaces:
        return re.sub('[ \t\n\r\f]+', ' ', ''.join(parser.parts)).strip(' \t\n\r\f')
    return re.sub('\\s+', ' ', ''.join(parser.parts)).strip()

def markdown_escape_label(value: str) -> str:
    text = strip_html_text(value or '')
    text = text.replace('[', '(').replace(']', ')')
    # A backtick stays a character: as code it cut the note on a picture not taken over in two, and visitors read it (TP-20).
    # The backslashes in front of it are written twice, so that each stays one (TP-22).
    return re.sub('(\\\\*)`', lambda found: found.group(1) * 2 + '\\`', text).strip() or 'Link'

def is_probably_external_url(ref: str) -> bool:
    raw = str(ref or '').strip()
    return re.match('^[a-zA-Z][a-zA-Z0-9+.-]*:', raw) is not None and (not raw.lower().startswith('mailto:'))

def wordpress_url_keys(ref: str) -> list[str]:
    raw = html_unescape(str(ref or '').strip().strip('"').strip("'"))
    if not raw:
        return []
    keys: list[str] = []
    try:
        parsed = url_parts(raw)
    except Exception:
        parsed = url_parts('')
    query = parsed.query or ''
    if query:
        for pattern in ['(?:^|&)p=(\\d+)(?:&|$)', '(?:^|&)page_id=(\\d+)(?:&|$)']:
            m = re.search(pattern, query)
            if m:
                keys.append(f'?id={m.group(1)}')
    # "/?p=37" names an entry by its number. Its path is the home page, and taken as
    # a key every link to the home page of any site answered with that entry.
    path = '' if keys else unquote(parsed.path or raw).strip()
    if path:
        norm = posixpath.normpath(path).replace('\\', '/')
        if not norm.startswith('/'):
            norm = '/' + norm.lstrip('/')
        norm = norm.rstrip('/') or '/'
        if norm != '/':
            keys.append(norm.lower())
    if path:
        leaf = Path(path.rstrip('/')).name
        if leaf:
            keys.append(('/' + leaf).lower())
    seen: set[str] = set()
    out: list[str] = []
    for key in keys:
        if key and key not in seen:
            seen.add(key)
            out.append(key)
    return out

# The key of a link map under which the hosts of the old site are noted.
OWN_HOSTS_KEY = '//hosts'

def _foreign_link(parsed: Any, link_map: dict[str, str]) -> bool:
    """Whether a link leads away from the old site. A path means something only on its own server."""
    return link_map.get(OWN_HOSTS_KEY) is not None and bool(parsed.netloc) and not own_host(parsed, link_map)

def own_host_name(parsed: Any) -> str:
    """The host of an address of the old site as it is noted: in lower case,
    with its port only if that is not the default one of the scheme (TP-2)."""
    try:
        port = parsed.port
    except ValueError:
        return (parsed.netloc or '').lower()
    host = parsed.hostname or ''
    return host if not host or port is None or port == {'http': 80, 'https': 443}.get(parsed.scheme.lower()) else f'{host}:{port}'

def own_host(parsed: Any, link_map: dict[str, str]) -> bool:
    """Whether an address names a host of the old site. The default port of the
    scheme counts as no port, as in menu links (NAV-R2): compared as text,
    https://old.example:443/post/ led away from https://old.example (TP-2)."""
    from .domain import safe_urlparse
    from .routing import _same_site_address
    return any(_same_site_address(parsed, safe_urlparse('//' + host)) for host in str(link_map.get(OWN_HOSTS_KEY) or '').split(',') if host)

def map_wordpress_link(href: str, link_map: dict[str, str]) -> str:
    media_key = wordpress_upload_key_from_ref(href)
    if media_key:
        # A media reference never answers with a post. Post URLs are also
        # indexed by their last path segment, so a site with a post slug like
        # "holiday.jpg" puts /holiday.jpg into the link map and every link to a
        # picture of that name matched the article instead. The media map has
        # already been asked at this point, so what arrives here is a file that
        # was not imported - and its own address is a better answer than a
        # stranger's.
        return href
    try:
        # The address is decoded already, as the attribute was read: decoded again,
        # "#a&amp;copy=2" became "#a\u00a9=2" in the written link (PK-1).
        parsed = url_parts(str(href or '').strip())
    except ValueError:
        return href
    if _foreign_link(parsed, link_map):
        return href
    fragment = f'#{parsed.fragment}' if parsed.fragment else ''
    if OWN_HOSTS_KEY in link_map and parsed.netloc and not parsed.query and not parsed.path.strip('/'):
        return '/' + fragment
    for key in wordpress_url_keys(href):
        if key in link_map:
            return link_map[key] + fragment
    return href

def wordpress_media_refs_from_html(raw: str) -> list[str]:
    text = str(raw or '')
    # Attribute values, read by the attribute rule (PK-1).
    refs: list[str] = []
    for match in re.findall('(?:src|href)=[\'\\"]([^\'\\"]+)[\'\\"]', text, flags=re.I):
        refs.append(attribute_unescape(match))
    for match in re.findall('srcset=[\'\\"]([^\'\\"]+)[\'\\"]', text, flags=re.I):
        for part in match.split(','):
            candidate = part.strip().split(' ', 1)[0]
            if candidate:
                refs.append(attribute_unescape(candidate))
    seen: set[str] = set()
    clean: list[str] = []
    for ref in refs:
        key = wordpress_upload_key_from_ref(ref)
        if not key:
            continue
        if ref not in seen:
            seen.add(ref)
            clean.append(ref)
    return clean

def wordpress_missing_media_marker_label(src: str, alt_text: str='') -> str:
    """Create a placeholder for a WordPress media reference that is not present locally.

    Previously often only the alt text stood here. For real Friendica/WordPress exports the
    alt text is however often empty or ambiguous. Therefore the filename is always written
    into the note, so that the missing local media reference stays visible.
    """
    from .i18n import _
    key = wordpress_upload_key_from_ref(src)
    base = Path(key).name if key else Path(wordpress_ref_path(src)).name
    alt = markdown_escape_label(alt_text or base or _('Image'))
    expected = wordpress_expected_upload_path(key) if key else ''
    if expected and expected.lower() not in alt.lower():
        return f'{alt} | {expected}'
    if base and base.lower() not in alt.lower():
        return f'{alt} | {base}'
    return alt or base or _('Image')
