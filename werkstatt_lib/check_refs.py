# SPDX-License-Identifier: AGPL-3.0-only
# Werkstatt – © 2026 Jools – https://kjojo.de
# GNU AGPL v3 with additional terms under section 7, see LICENSE
"""The addresses a built page or stylesheet refers to, for the project check."""
from __future__ import annotations

import posixpath
import re
from html.parser import HTMLParser
from typing import Any

from .html_reading import _HTML_SPACE, _TAG_NAME, _TAG_TEXT, BoundedReferenceFeed, ascii_lower, attribute_unescape, browser_markup, html_attributes
from .url_reading import URL_EDGE, browser_resolve

PROJECT_CHECK_ASSET_ATTRS = {'script': {'src'}, 'link': {'href'}, 'img': {'src', 'srcset'}, 'image': {'src', 'srcset'}, 'source': {'src', 'srcset'}, 'video': {'src', 'poster'}, 'audio': {'src'}, 'iframe': {'src'}, 'embed': {'src'}, 'object': {'data'}}


def _project_check_clean_ref(ref: str) -> str:
    """A reference as its reader gives it: an attribute value decoded once,
    as the browser decodes it; JSON-LD, <style> and stylesheets hold no
    character references. Decoding it again made [x](&#47;images/a.png),
    to the browser the address "&#47;images/a.png", the file /images/a.png,
    and published it (PC-1). Quotes left in a value are part of the address:
    [x]("/images/a.png") is the address %22/images/a.png%22 below the page,
    and taking them off published the file (PD-1). Only controls and blanks
    at the ends fall away, as in the browser; a no-break space stays."""
    return str(ref or '').strip(URL_EDGE)

def srcset_url_spans(value: str) -> list[tuple[int, int]]:
    """Where the addresses of a srcset stand, as a browser reads it: an address
    runs to the next blank, commas at its end close the candidate, else the
    descriptors run to the next comma. Split at every comma, a data URL fell
    apart and its second half was looked for as a file (N4-4)."""
    value = str(value or '')
    spans: list[tuple[int, int]] = []
    index = 0
    while index < len(value):
        while index < len(value) and (value[index] in _HTML_SPACE or value[index] == ','):
            index += 1
        start = index
        while index < len(value) and value[index] not in _HTML_SPACE:
            index += 1
        end = index
        while end > start and value[end - 1] == ',':
            end -= 1
        if end > start:
            spans.append((start, end))
        if end == index:
            while index < len(value) and value[index] != ',':
                index += 1
    return spans

def _project_check_srcset_urls(value: str) -> list[str]:
    return [str(value or '')[start:end] for start, end in srcset_url_spans(value)]

# A tag ends at the first > outside a quoted value: a title="a > b" hid the src after it (N4-4).
# Like the browser, "< img" with a blank is text, not a tag.
# An <image> of HTML is an <img> to the parser; <use>, <feImage> and an <a>
# with xlink:href load in SVG alone, where browser_markup names them svg:… (PE-3).
_PROJECT_CHECK_TAGS = ('a', 'area', 'script', 'link', 'img', 'image', 'source', 'video', 'audio', 'track', 'iframe', 'embed', 'object', 'input', 'meta', 'body', 'table', 'td', 'th', 'svg:a', 'svg:image', 'svg:use', 'svg:feimage', 'form', 'button', 'base')
# The media a post's own text names, for the check of missing files.
_PROJECT_CHECK_TAG_RE = re.compile('<(' + '|'.join(_PROJECT_CHECK_TAGS[:19] + ('use', 'feimage', 'form', 'button', 'base')) + ')(?=[\\t\\n\\f\\r />])(' + _TAG_TEXT + ')>', flags=re.I | re.A)

def _tag_scanner(skipped_tag: str) -> re.Pattern[str]:
    """A reader that goes from tag to tag as a browser does: text and every
    tag ``skipped_tag`` matches pass at C speed, a quoted value whole, so a
    "<img" inside title="..." starts nothing (GK-3). Each match ends at the
    next other tag (name, attribute text), at a lone "<" or at the end."""
    return re.compile('(?:[^<]++|</' + _TAG_NAME + _TAG_TEXT + '>|' + skipped_tag + '|<(?![a-zA-Z/]))*+(?:<(/?)(' + _TAG_NAME + ')(' + _TAG_TEXT + ')>|<|\\Z)', re.I | re.A)
# Tags that name no file pass; a name ends where HTML ends it, so <a-foo> and <img-x> are other elements (GK-3).
_REF_TAG_SCAN_RE = _tag_scanner('<(?!(?:' + '|'.join(_PROJECT_CHECK_TAGS) + ')(?=[\\t\\n\\f\\r />]))' + _TAG_NAME + _TAG_TEXT + '>')
# Tags with no "style" anywhere pass; the others are read attribute by attribute (GK-3b).
_STYLE_TAG_SCAN_RE = _tag_scanner('<(?!style)[a-zA-Z](?:"(?:(?!style)[^"])*+"|\'(?:(?!style)[^\'])*+\'|(?!style)[^"\'>])*+>')

def _real_tags(markup: str, scanner: re.Pattern[str], names: tuple[str, ...] | None=None, contents: tuple[str, ...]=()) -> Any:
    """(name, attribute map, content) of every start tag a browser sees in
    ``markup``, of ``names`` or all. For a name in ``contents`` the text up
    to its end tag comes along and is no markup."""
    pos = 0
    length = len(markup)
    while pos < length:
        match = scanner.match(markup, pos)
        pos = max(match.end(), pos + 1)
        name = ascii_lower(match.group(2) or '')
        if match.group(1) or not name or (names is not None and name not in names):
            continue
        attr_map: dict[str, str] = {}
        for attr_name, value in html_attributes(match.group(3) or ''):
            attr_map.setdefault(attr_name, attribute_unescape(value))
        content = ''
        if name in contents:
            close = re.compile('</' + name + '(?=[\\t\\n\\f\\r />])', re.I | re.A).search(markup, pos)
            stop = close.start() if close else length
            content, pos = markup[pos:stop], stop
        yield (name, attr_map, content)

# Fields whose value is a file others load from the page: social media, search engines, Windows tiles.
_META_FILE_FIELDS = {'og:image', 'og:image:url', 'og:image:secure_url', 'og:video', 'og:video:url', 'og:video:secure_url', 'og:audio', 'og:audio:url',
                     'og:audio:secure_url', 'twitter:image', 'twitter:image:src', 'image', 'logo', 'thumbnailurl', 'contenturl', 'msapplication-tileimage',
                     'msapplication-square70x70logo', 'msapplication-square150x150logo', 'msapplication-wide310x150logo', 'msapplication-square310x310logo', 'msapplication-config'}
# The words of rel that load a file, each a word of its own: "fluid-icon" or
# "mas" + Kelvin sign + "-icon" loads nothing (PF-3b).
_LINK_ASSET_RELS = frozenset(('stylesheet', 'preload', 'modulepreload', 'prefetch', 'preconnect', 'icon', 'apple-touch-icon', 'apple-touch-icon-precomposed', 'manifest', 'mask-icon'))
_REFRESH_RE = re.compile('^[\\t\\n\\f\\r ]*[0-9]*(?:\\.[0-9]*)?[\\t\\n\\f\\r ]*[;,]?[\\t\\n\\f\\r ]*(?:url[\\t\\n\\f\\r ]*=[\\t\\n\\f\\r ]*)?(?:(["\'])(.*?)(?:\\1|$)|(.*))', re.I | re.A | re.S)  # a quote opened ends the address, else a ' belongs to it (ND-01)
_JSON_LD_FILE_KEYS = {'image', 'logo', 'thumbnailurl', 'contenturl'}

def _button_submits(attr_map: dict[str, str]) -> bool:
    """Whether a <button> sends its form. type="submit" does; without a valid
    type (missing, empty, unknown) it does only when it has neither a command
    nor a commandfor attribute, even an empty one: such a button opens a
    dialog or a popover and sends nothing. As a submit button it published
    the files of its formaction (PI-1). Chrome 156 and Firefox 155 give it
    the type "button", fire no submit and load nothing."""
    kind = ascii_lower(attr_map.get('type', ''))
    if kind in {'button', 'reset'}:
        return False
    return kind == 'submit' or 'command' not in attr_map and 'commandfor' not in attr_map

def _tag_refs(tag: str, attr_map: dict[str, str], file_label: str, owned: bool=True) -> tuple[list[dict[str, str]], list[dict[str, str]], list[str]]:
    """(assets, links, documents) of one tag. Assets are what the browser
    loads with the page; links what it opens or others fetch. A file a meta
    field or rel=image_src names is a link marked ``named``: checked when it
    is a file of the website, but no external content of the page (QA-3).
    Documents are the srcdoc of an iframe, a page of its own to read.
    ``owned`` says whether a form, button or input is part of a form
    (form_owners); without one, its action and formaction send nothing."""
    assets: list[dict[str, str]] = []
    links: list[dict[str, str]] = []
    documents: list[str] = []

    def row(attr: str, value: str, named: bool=False) -> dict[str, str]:
        found = {'tag': tag, 'attr': attr, 'ref': value, 'file': file_label}
        if named:
            found['named'] = '1'
        return found
    # Keywords compare in A to Z alone: "mas" + Kelvin sign + "-icon" is no mask-icon (PF-3b).
    rels = set(re.split('[\t\n\f\r ]+', ascii_lower(attr_map.get('rel', ''))))
    for attr, value in attr_map.items():
        if not value:
            continue
        if tag in {'a', 'area', 'svg:a'} and attr == 'href' or tag == 'svg:a' and attr == 'xlink:href':
            links.append(row(attr, value))
        elif tag == 'meta' and attr == 'content':
            field = ascii_lower((attr_map.get('property') or attr_map.get('name') or attr_map.get('itemprop') or '').strip(_HTML_SPACE))
            if field in _META_FILE_FIELDS:
                links.append(row(attr, value.strip(URL_EDGE), named=True))
            elif ascii_lower(attr_map.get('http-equiv', '')) == 'refresh':
                # Keywords are compared as written, blanks are HTML's own: " refresh"
                # refreshes nothing, and a no-break space belongs to the address.
                target = _REFRESH_RE.match(value)
                address = (target.group(2) if target.group(1) else target.group(3)) if target else ''
                if address.strip(URL_EDGE):
                    links.append(row(attr, address))
        elif tag == 'link' and attr == 'href':
            if 'image_src' in rels:
                links.append(row(attr, value, named=True))
            elif rels & _LINK_ASSET_RELS:
                assets.append(row(attr, value))
        elif tag == 'link' and attr == 'imagesrcset':
            assets.extend(row(attr, one) for one in _project_check_srcset_urls(value) if one)
        elif tag == 'input' and attr == 'src':
            if ascii_lower(attr_map.get('type', '')) == 'image':
                assets.append(row(attr, value))
        elif tag in {'svg:image', 'svg:use', 'svg:feimage'} and attr in {'href', 'xlink:href'}:
            assets.append(row(attr, value))
        elif tag in {'body', 'table', 'td', 'th'} and attr == 'background':
            assets.append(row(attr, value))
        elif tag == 'track' and attr == 'src':
            assets.append(row(attr, value))
        elif tag == 'form' and attr == 'action':
            # Where a form sends to: a download form needs its file (PC-4).
            if owned:
                links.append(row(attr, value))
        elif attr == 'formaction' and (tag == 'button' and _button_submits(attr_map) or tag == 'input' and ascii_lower(attr_map.get('type', '')) in {'submit', 'image'}):
            # Only a button of a form sends: one without a form sends nothing (PD-4).
            if owned:
                links.append(row(attr, value))
        elif tag == 'iframe' and attr == 'srcdoc':
            documents.append(value)
        elif attr in PROJECT_CHECK_ASSET_ATTRS.get(tag, set()):
            assets.extend(row(attr, one) for one in (_project_check_srcset_urls(value) if attr == 'srcset' else [value]) if one)
    return (assets, links, documents)

_JSON_TOKEN_RE = re.compile('"(?:[^"\\\\]|\\\\.)*"|[{}\\[\\],]')

_SCHEMA_ORG_BASES = ('https://schema.org/', 'http://schema.org/')

class _JSONObject(list):
    """A JSON object as its pairs in order, duplicates kept: one per "{" of the text."""

def _schema_org_scopes(block: str) -> list[frozenset[str]]:
    """Per object of a JSON-LD block, in the order its "{" stands, the
    prefixes that hold there for schema.org: what the objects around it say,
    then its own @context - "schema" with the schema.org context itself, any
    other name it maps there, null clears. A context holds for its object and
    what lies inside it, not for its siblings (R7-1)."""
    import json
    scopes: list[frozenset[str]] = []

    def is_schema_org(value: Any) -> bool:
        text = str(value or '').strip().lower()
        return any(text.rstrip('/#') == base.rstrip('/') or text.startswith(base + 'docs/jsonldcontext') for base in _SCHEMA_ORG_BASES)

    def context(value: Any, prefixes: set[str]) -> set[str]:
        if value is None:
            return set()
        if isinstance(value, _JSONObject):
            for name, target in value:
                if not str(name).startswith('@'):
                    target_id = dict(target).get('@id') if isinstance(target, _JSONObject) else target
                    (prefixes.add if is_schema_org(target_id) else prefixes.discard)(str(name))
        elif isinstance(value, list):
            for item in value:
                prefixes = context(item, prefixes)
        elif is_schema_org(value):
            prefixes.add('schema')
        return prefixes

    def walk(node: Any, prefixes: frozenset[str]) -> None:
        if isinstance(node, _JSONObject):
            own = prefixes
            for name, value in node:
                if name == '@context':
                    own = frozenset(context(value, set(own)))
            scopes.append(own)
            for _name, value in node:
                walk(value, own)
        elif isinstance(node, list):
            for value in node:
                walk(value, prefixes)
    walk(json.loads(block, object_pairs_hook=_JSONObject), frozenset())
    return scopes

def json_ld_file_values(block: str) -> list[tuple[int, int, str, str]]:
    """(start, end, value, field) of each string a JSON-LD block names a file
    with, where it stands in the block: image, logo, thumbnailUrl and
    contentUrl, also nested and in lists, and the url of an image object -
    an object under image, logo or thumbnailUrl, or one of @type ImageObject
    (R5-1); names also written out or with a prefix the @context ties to
    schema.org (R6-1), each object with the prefixes that hold for it (R7-1).
    Any other url names a page and is none. A block that is no JSON has none. The check, "publish only used media" and the build below a
    folder read the same values."""
    import json
    try:
        scopes = _schema_org_scopes(block)
    except (ValueError, RecursionError):
        return []

    def term(value: str, prefixes: frozenset[str]) -> str:
        # A schema.org name written out ("https://schema.org/ImageObject",
        # "schema:url") is the short one; another vocabulary's stays (R6-1).
        lowered = value.lower()
        base = next((base for base in _SCHEMA_ORG_BASES if lowered.startswith(base)), '')
        prefix, colon, rest = value.partition(':')
        return lowered[len(base):] if base else rest.lower() if colon and prefix in prefixes and not rest.startswith('//') else lowered
    found: list[tuple[int, int, str, str]] = []
    # Per open object or list: its field, the field it stands in, its @types, its urls and its prefixes.
    frames: list[dict[str, Any]] = []
    objects = iter(scopes)
    for token in _JSON_TOKEN_RE.finditer(block):
        text = token.group(0)
        field = frames[-1]['key'] if frames else ''
        node = next((frame for frame in reversed(frames) if not frame.get('list')), {})
        if text == '{':
            frames.append({'key': '', 'under': field, 'types': set(), 'urls': [], 'prefixes': next(objects, frozenset())})
        elif text == '[':
            frames.append({'key': field, 'list': True})
        elif text in '}]':
            frame = frames.pop() if frames else {}
            if text == '}' and (frame.get('under') in _JSON_LD_FILE_KEYS or 'imageobject' in frame.get('types', ())):
                found.extend(frame['urls'])
        elif text != ',' and frames:
            value = json.loads(text)
            if block[token.end():].lstrip().startswith(':'):
                frames[-1]['key'] = term(value, frames[-1].get('prefixes', frozenset()))
            elif field == '@type':
                node.setdefault('types', set()).add(term(value, node.get('prefixes', frozenset())))
            elif field in _JSON_LD_FILE_KEYS:
                found.append((token.start(), token.end(), value, field))
            elif field == 'url':
                node.setdefault('urls', []).append((token.start(), token.end(), value, field))
    return sorted(found)

def _json_ld_refs(blocks: list[str], file_label: str) -> list[dict[str, str]]:
    """The files JSON-LD names for search engines (json_ld_file_values)."""
    return [{'tag': 'script', 'attr': 'ld+json:' + field, 'ref': value.strip(), 'file': file_label, 'named': '1'}
            for block in blocks for _start, _end, value, field in json_ld_file_values(block) if isinstance(value, str) and value.strip()]

def _project_check_html_refs(text: str, file_label: str) -> tuple[list[dict[str, str]], list[dict[str, str]]]:
    """Extract links/assets from HTML with bounded regexes.

    A lightweight scanner is substantially faster than ``HTMLParser`` on several
    thousand pages while still accepting quoted and unquoted attribute values.
    It reads the markup as the browser does (``browser_markup``): nothing in
    comments, script or textarea text counts (QA-4). Shared by the check,
    "publish only used media" and the media list (QA-3).
    ``ProjectCheckHTMLParser`` remains available as a conservative fallback for
    unexpected markup.
    """
    assets: list[dict[str, str]] = []
    links: list[dict[str, str]] = []
    try:
        # The page and the srcdoc documents of its iframes, each with the
        # <base href> chain its addresses are read against. Two levels were
        # read; a deeper one lost its images (PD-11). A browser nests
        # them without end; the bound only stops a page made to never end.
        pending: list[tuple[str, int, str]] = [(text or '', 0, '')]
        while pending:
            document, depth, inherited = pending.pop(0)
            markup, json_ld = browser_markup(document)
            tags = list(_real_tags(markup, _REF_TAG_SCAN_RE, _PROJECT_CHECK_TAGS))
            bases = _document_bases(tags, inherited)
            owners = form_owners(markup) if any(name == 'form' or name in {'button', 'input'} and 'formaction' in attr_map for name, attr_map, _content in tags) else []
            controls = 0
            found: list[dict[str, str]] = []
            if depth:
                found.extend(_project_check_inline_css_refs(document, file_label, inherited))
                assets.extend(found)
            for tag, attr_map, _content in tags:
                owned = True
                if tag in {'form', 'button', 'input'}:
                    owned = owners[controls] if controls < len(owners) else True
                    controls += 1
                tag_assets, tag_links, documents = _tag_refs(tag, attr_map, file_label, owned)
                assets.extend(tag_assets)
                links.extend(tag_links)
                found.extend(tag_assets + tag_links)
                pending.extend((inner, depth + 1, bases) for inner in documents if depth < 64)
            json_refs = _json_ld_refs(json_ld, file_label)
            links.extend(json_refs)
            if bases:
                for row in found + json_refs:
                    row['base'] = bases
        return (assets, links)
    except Exception:
        parser = ProjectCheckHTMLParser(file_label)
        try:
            parser.feed(text or '')
        except Exception:
            pass
        return (parser.asset_refs, parser.link_refs)

class ProjectCheckHTMLParser(BoundedReferenceFeed, HTMLParser):

    def __init__(self, file_label: str):
        super().__init__(convert_charrefs=True)
        self.file_label = file_label
        self.asset_refs: list[dict[str, str]] = []
        self.link_refs: list[dict[str, str]] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attr_map: dict[str, str] = {}
        for name, value in self.browser_attributes():
            attr_map.setdefault(ascii_lower(str(name or '')), str(value or ''))
        assets, links, _documents = _tag_refs(ascii_lower(str(tag or '')), attr_map, self.file_label)
        self.asset_refs.extend(assets)
        self.link_refs.extend(links)

def _project_check_css_refs(text: str, file_label: str) -> list[dict[str, str]]:
    from .theme_styles import css_addresses
    refs: list[dict[str, str]] = []
    seen: set[str] = set()

    def add(attr: str, ref: str) -> None:
        key = _project_check_clean_ref(ref).split('#', 1)[0].split('?', 1)[0]
        if not key or key in seen:
            return
        seen.add(key)
        refs.append({'tag': 'css', 'attr': attr, 'ref': ref, 'file': file_label})
    # The same reader as the build: url(), strings in image-set() and after
    # @import. Own patterns for @import and url() left a missing or external
    # image in image-set() unreported (GPA-R1).
    for kind, address in css_addresses(text or ''):
        add(kind, address)
    return refs

def inline_css_of_html(text: str) -> str:
    """The CSS of a page's <style> blocks and style attributes, as one sheet.
    Only real tags count: no <style> or style= written inside an attribute
    value, and no data-style (GK-3b). A <style> runs to its </style>."""
    markup = browser_markup(text or '', keep_style=True)[0]
    blocks: list[str] = []
    attributes: list[str] = []
    for name, attr_map, content in _real_tags(markup, _STYLE_TAG_SCAN_RE, contents=('style',)):
        if 'style' in attr_map:
            attributes.append(attr_map['style'])
        if name == 'style':
            blocks.append(content)
    return '\n'.join(piece for piece in blocks + attributes if piece.strip())

def _project_check_inline_css_refs(text: str, file_label: str, inherited: str='') -> list[dict[str, str]]:
    """The CSS addresses of a page's <style> blocks and style attributes.
    Custom HTML carries them, and the check counted no external asset for an
    @import or a background from outside (N2-9). They are read against the
    page's <base href> like its other addresses (PC-2)."""
    css = inline_css_of_html(text)
    refs = _project_check_css_refs(css, file_label) if css else []
    bases = inherited
    if refs and _BASE_TAG_RE.search(text or ''):
        bases = _document_bases(list(_real_tags(browser_markup(text)[0], _REF_TAG_SCAN_RE, ('base',))), inherited)
    for row in refs if bases else ():
        row['base'] = bases
    return refs

def address_with_base(value: str, ref: dict[str, str], base_host: str, base_path: str, folder: str, name: str, scheme: str='https') -> str:
    """``value``, written on the page ``folder``/``name``, as the browser
    reads it against the page's <base href> (ref['base']): a full address
    on another website, a path from the root on this one; 'about:invalid'
    for one it cannot read. A file of cdn.example named /images/a.png kept
    the private file of this website; with <base href="/"> a relative
    images/a.png in a post was the one at the root and was left out (PC-2).
    The URL standard reads it (browser_resolve), not urljoin: \\/images/a.png
    and ///images/a.png name the host "images", https:///cdn.example/ is
    cdn.example, a base of ftp: or file: leaves no address on this website,
    and a base that is no address (https://[x, a port "bad") counts as none
    (PD-1, PD-2, PD-3). An ordinary address without a base stays as written.
    The page has the scheme of the website's address: under
    http://example.test a link to http://EXAMPLE.test:443/ is another service,
    not the page's own https default port (PF-5)."""
    bases = ref.get('base') or ''
    if not bases and _PLAIN_ADDRESS_RE.match(value or ''):
        return value
    from .domain import safe_urlparse
    from .routing import _same_site_address
    page = browser_resolve(scheme + '://' + (base_host or 'werkstatt.invalid') + posixpath.join('/' + base_path.strip('/'), folder, name), '') or 'https://werkstatt.invalid/'
    document = page
    for base in bases.split('\n') if bases else ():
        joined = browser_resolve(base, document)
        # An address that is none, and data: and javascript:, set no base.
        if joined is not None and not joined.lower().startswith(('data:', 'javascript:')):
            document = joined
    full = browser_resolve(value, document)
    if full is None:
        return 'about:invalid'
    parsed = safe_urlparse(full)
    if parsed.scheme in {'http', 'https'} and _same_site_address(parsed, safe_urlparse(page)):
        return parsed._replace(scheme='', netloc='').geturl() or '/'
    return full

# An address the old reading already reads as the browser does: no base, no
# controls, blanks or backslashes in it, a path, a query or a fragment, or an
# http(s) address with a plain host name: no xn-- label to check and no
# last label like 0x9, which is a number (PE-1, PE-2), and a port of up to five
# digits: a longer one, such as 80 after zeros, the URL standard reads (PF-5b).
_PLAIN_ADDRESS_RE = re.compile('(?:(?![a-zA-Z][a-zA-Z0-9+.-]*:)(?![/\\\\][/\\\\])|[hH][tT][tT][pP][sS]?://(?!(?:[a-z0-9-]+\\.)*xn--)(?:[a-z0-9-]+\\.)*(?!0x[0-9a-f]*\\.?(?![a-z0-9-]))[a-z0-9-]*[a-z][a-z0-9-]*\\.?(?::[0-9]{0,5})?(?![^/?#]))[^\\x00-\\x20\\x7f\\\\]*\\Z')

_BASE_TAG_RE = re.compile('<base[\\t\\n\\f\\r />]', re.I | re.A)

# Every tag, for the form a control is part of.
_FORM_SCAN_RE = re.compile('(?:[^<]++|<(?![a-zA-Z/]))*+(?:<(/?)(' + _TAG_NAME + ')(' + _TAG_TEXT + ')>|<|\\Z)', re.I | re.A)
# The tree builder's rules a form's controls depend on: start tags that close
# an open <p>, elements that end themselves, void elements, special
# elements, and the elements that fence a scope (browser_markup names those
# of SVG and MathML "svg:foreignobject", "math:mi" …).
_CLOSES_P = frozenset('address article aside blockquote center details dialog dir div dl fieldset figcaption figure footer form h1 h2 h3 h4 h5 h6 header hgroup hr listing main menu nav ol p pre search section summary table ul xmp'.split())
_IMPLIED_END = frozenset('dd dt li optgroup option p rb rp rt rtc'.split())
_VOID = frozenset('area base basefont bgsound br col embed frame hr image img input keygen link meta param source track wbr'.split())
_SPECIAL = frozenset(('address applet area article aside base basefont bgsound blockquote body br button caption center col colgroup dd details dir div dl dt embed fieldset figcaption figure footer '
                      'form frame frameset h1 h2 h3 h4 h5 h6 head header hgroup hr html iframe img input keygen li link listing main marquee menu meta nav noembed noframes noscript object ol p '
                      'param plaintext pre script search section select source style summary table tbody td template textarea tfoot th thead title tr track ul wbr xmp '
                      'math:mi math:mo math:mn math:ms math:mtext math:annotation-xml svg:foreignobject svg:desc svg:title').split())
_SCOPE = frozenset('applet caption html table td th marquee object template math:mi math:mo math:mn math:ms math:mtext math:annotation-xml svg:foreignobject svg:desc svg:title'.split())
# End tags with a rule of their own: they close their element, and all in it,
# when it is in scope, however many special elements stand in between (PH-1).
_CONTAINER_END = frozenset('address article aside blockquote button center details dialog dir div dl fieldset figcaption figure footer header hgroup listing main menu nav ol pre search section summary ul applet marquee object'.split())
_HEADINGS = frozenset('h1 h2 h3 h4 h5 h6'.split())

def form_owners(markup: str) -> list[bool]:
    """For each form, button and input start tag of ``markup``, in order,
    whether it is part of a form, as the HTML parser decides it (PD-4).
    A control with a form attribute belongs to the form that id names, if
    the first element with that id is a form. One without it belongs to the
    form the parser points at when it makes the control, or else to a form
    it stands in: after <form><div></form> the <div> is still inside the
    form (PF-4b). The tree is kept as the parser keeps it: a new <button>,
    <li>, <dt> or <dd> closes the open one and what it holds, a block
    closes an open <p>, and </form> behind an <object>, <table> or an SVG
    <foreignObject> leaves the form open but frees the parser for a new
    one (PG-3). Container and heading end tags close their element through
    an open <p> (PH-1). The parser points at one form, by identity: a
    second </form> after a freed pointer closes no form still open (PH-2).
    A <form> while the parser points at one is dropped: it is no form and
    no part of one. A button with a formaction outside any form
    sends nothing; counted as a use, it published the file it named."""
    ids: dict[str, str] = {}
    controls: list[tuple[bool, str | None]] = []
    # The form the parser points at, by number, or 0.
    pointer = 0
    forms = 0
    merged: set[str] = set()
    # The open elements, each with the number of the form it lies in (or is), or 0.
    stack: list[tuple[str, int]] = []

    def in_scope(names: set[str] | frozenset[str], extra: frozenset[str] = frozenset()) -> int:
        for index in range(len(stack) - 1, -1, -1):
            if stack[index][0] in names:
                return index
            if stack[index][0] in _SCOPE or stack[index][0] in extra:
                return -1
        return -1

    def close_at(index: int, keep: str = '') -> None:
        while stack and len(stack) - 1 > index and stack[-1][0] in _IMPLIED_END and stack[-1][0] != keep:
            stack.pop()
        del stack[index:]

    def close_p() -> None:
        index = in_scope({'p'}, frozenset({'button'}))
        if index >= 0:
            close_at(index, 'p')

    def close_item(names: set[str]) -> None:
        for index in range(len(stack) - 1, -1, -1):
            if stack[index][0] in names:
                close_at(index, stack[index][0])
                return
            if stack[index][0] in _SPECIAL and stack[index][0] not in {'address', 'div', 'p'}:
                return
    pos = 0
    length = len(markup)
    while pos < length:
        match = _FORM_SCAN_RE.match(markup, pos)
        pos = max(match.end(), pos + 1)
        name = ascii_lower(match.group(2) or '')
        if not name:
            continue
        if match.group(1):
            if name == 'form':
                # The form the pointer names, if it is in scope; a freed pointer closes none.
                index = next((at for at in range(len(stack) - 1, -1, -1) if stack[at] == ('form', pointer)), -1) if pointer else -1
                pointer = 0
                if index >= 0 and not any(stack[at][0] in _SCOPE for at in range(index + 1, len(stack))):
                    while stack and stack[-1][0] in _IMPLIED_END:
                        stack.pop()
                    del stack[index]
            elif name == 'p':
                index = in_scope({'p'}, frozenset({'button'}))
                if index >= 0:
                    close_at(index, 'p')
            elif name in _CONTAINER_END or name in _HEADINGS or name in {'li', 'dd', 'dt'} or name in _SCOPE:
                index = in_scope(_HEADINGS if name in _HEADINGS else {name}, frozenset({'ol', 'ul'}) if name == 'li' else frozenset())
                if index >= 0:
                    close_at(index, name)
            else:
                for index in range(len(stack) - 1, -1, -1):
                    if stack[index][0] == name:
                        close_at(index, name)
                        break
                    if stack[index][0] in _SPECIAL:
                        break
            continue
        if name == 'form' and pointer:
            controls.append((False, None))
            continue
        if name in _CLOSES_P:
            close_p()
        if name == 'li':
            close_item({'li'})
        elif name in {'dd', 'dt'}:
            close_item({'dd', 'dt'})
        elif name == 'button':
            index = in_scope({'button'})
            if index >= 0:
                close_at(index)
        elif name in {'h1', 'h2', 'h3', 'h4', 'h5', 'h6'} and stack and stack[-1][0] in {'h1', 'h2', 'h3', 'h4', 'h5', 'h6'}:
            stack.pop()
        inside = pointer or (stack[-1][1] if stack else 0)
        attr_map = {key: attribute_unescape(value) for key, value in reversed(html_attributes(match.group(3) or ''))}
        if 'id' in attr_map and name in {'body', 'html'}:
            # browser_markup gives a later <body> or <html> only the attributes
            # the page's own one lacks; its id comes before all others (PF-4, PG-4).
            if name not in merged:
                ids[attr_map['id']] = name
                merged.add(name)
        elif 'id' in attr_map:
            ids.setdefault(attr_map['id'], name)
        if name == 'form':
            controls.append((True, None))
            forms += 1
            pointer = inside = forms
        elif name in {'button', 'input'}:
            controls.append((bool(inside), attr_map.get('form')))
        if name not in _VOID and name not in {'html', 'head', 'body'} and not (':' in name and (match.group(3) or '').endswith('/')):
            stack.append((name, inside))
    return [inside if owner is None else ids.get(owner) == 'form' for inside, owner in controls]

def _document_bases(tags: list[Any], inherited: str) -> str:
    """The <base href> chain a document's addresses are read against, one
    per line: those of the documents around it, then its own first base
    with an href. Tabs and line breaks are no part of an address, and only
    controls and blanks fall away at its ends: a no-break space before
    https://cdn.example/ makes it an address on this website (PE-5)."""
    own = next((attr_map['href'] for name, attr_map, _content in tags if name == 'base' and 'href' in attr_map), None)
    if own is None:
        return inherited
    own = re.sub('[\t\n\r]', '', own).strip(URL_EDGE)
    return f'{inherited}\n{own}' if inherited else own

class _AnchorIds(BoundedReferenceFeed, HTMLParser):
    """The ids and names a page's tags carry, as a browser reads them: comments,
    scripts, styles and attribute texts are no tags, a > inside a quoted value
    ends none, and references are decoded (N3-G, N4-3)."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.ids: set[str] = set()

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        for name, value in self.browser_attributes():
            # A name is an anchor on an a element alone; a form field's name is none (N5-4).
            if value and (name.lower() == 'id' or (name.lower() == 'name' and tag.lower() == 'a')):
                self.ids.add(value)

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self.handle_starttag(tag, attrs)

def _project_check_anchor_ids(text: str) -> set[str]:
    parser = _AnchorIds()
    try:
        parser.feed(text or '')
        parser.close()
    except Exception:
        pass
    return parser.ids
