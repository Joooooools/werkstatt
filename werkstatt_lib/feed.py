# SPDX-License-Identifier: AGPL-3.0-only
# Werkstatt – © 2026 Jools – https://kjojo.de
# GNU AGPL v3 with additional terms under section 7, see LICENSE
"""The whole post in the RSS feed (WF-3).

A feed reader shows the post as plain HTML of its own: the text as the
website renders it, with every address complete, without the website's own
additions (the zoom link around an image, classes, lazy loading). Raw HTML of
the author is text on the website already, so the feed holds no script, form
or frame either; any that came along would be left out with their content.
Characters XML 1.0 does not carry as they are stand in the feed's HTML as
numbers, so a reader reads what the browser reads on the website (PL-1).
An image keeps its width and height, held to its size class (FD-2).
"""
from __future__ import annotations

import html
import re
from html.parser import HTMLParser
from typing import Any
from urllib.parse import urljoin

from .html_reading import BoundedReferenceFeed, escape_attribute_value

# What a feed reader shows: text structure, links, images and tables.
_FEED_TAGS = frozenset({'p', 'h1', 'h2', 'h3', 'h4', 'h5', 'h6', 'ul', 'ol', 'li', 'blockquote', 'pre', 'code', 'strong', 'b', 'em', 'i', 's', 'del', 'ins', 'u',
                        'sub', 'sup', 'mark', 'small', 'br', 'hr', 'a', 'img', 'figure', 'figcaption', 'table', 'thead', 'tbody', 'tfoot', 'tr', 'th', 'td',
                        'caption', 'dl', 'dt', 'dd', 'abbr', 'kbd', 'q', 'cite', 'span', 'div'})
_VOID_TAGS = frozenset({'br', 'hr', 'img'})
# Elements left out with all they contain.
_DROPPED_TAGS = frozenset({'script', 'style', 'iframe', 'object', 'embed', 'form', 'button', 'input', 'select', 'textarea', 'template', 'noscript', 'svg', 'math',
                           'video', 'audio', 'canvas', 'dialog'})
# Of those, the ones without an end tag.
_DROPPED_VOID_TAGS = frozenset({'input', 'embed'})
_KEPT_ATTRIBUTES = {'a': ('href', 'title'), 'img': ('src', 'alt', 'title', 'width', 'height'), 'ol': ('start',), 'th': ('colspan', 'rowspan'),
                    'td': ('colspan', 'rowspan'), 'abbr': ('title',), 'q': ('cite',)}
_FEED_ADDRESS_ATTRIBUTES = frozenset({'href', 'src', 'cite'})
# Kept by the browser, but not allowed as they are in XML 1.0: the feed's XML
# would leave them out and join what stood around them, priv\ufffeate.pdf became
# private.pdf (PL-1). Written as a number they reach the reader unchanged.
# NUL stays out: the browser does not keep it either.
_XML_UNCARRIED_RE = re.compile('[\x01-\x08\x0b\x0c\x0e-\x1f\ufffe\uffff]')


def complete_address(value: str, page_url: str, base: str) -> str:
    """An address of the website's HTML as a feed reader needs it: a path of
    the website below its base address, a fragment on the post's page,
    anything else read against the page; addresses with a scheme stay.
    Without a base address the paths stay as the feed's links give them."""
    value = value.strip()
    if not value:
        return value
    if value.startswith('#'):
        return page_url + value
    if value.startswith('/') and not value.startswith('//'):
        return base + value
    return urljoin(page_url, value) if base else value


class _FeedHTML(BoundedReferenceFeed, HTMLParser):

    def __init__(self, page_url: str, base: str) -> None:
        super().__init__(convert_charrefs=True)
        self.page_url = page_url
        self.base = base
        self.parts: list[str] = []
        self.dropped = 0
        self.links: list[bool] = []
        # The size class of each open figure: a reader knows no classes (FD-2).
        self.sizes: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        tag = tag.lower()
        if tag in _DROPPED_TAGS:
            self.dropped += tag not in _DROPPED_VOID_TAGS
            return
        if self.dropped or tag not in _FEED_TAGS:
            return
        read = dict(self.browser_attributes())
        if tag == 'a':
            # The zoom link around an image opens the same picture on the website: in a reader only the image stays.
            zoom = 'image-zoom-link' in str(read.get('class') or '').split()
            self.links.append(not zoom)
            if zoom:
                return
        if tag == 'figure':
            self.sizes.append(next((name[7:] for name in str(read.get('class') or '').split() if name.startswith('image--')), ''))
        if tag == 'img':
            read = _held_to_size(read, self.sizes[-1] if self.sizes else '')
        kept = []
        for name in _KEPT_ATTRIBUTES.get(tag, ()):
            value = read.get(name)
            if value is None:
                continue
            if name in _FEED_ADDRESS_ATTRIBUTES:
                value = complete_address(value, self.page_url, self.base)
            kept.append(f' {name}="{escape_attribute_value(value)}"')
        self.parts.append(f'<{tag}{"".join(kept)}>')

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self.handle_starttag(tag, attrs)
        if tag.lower() not in _VOID_TAGS | _DROPPED_VOID_TAGS:
            self.handle_endtag(tag)

    def handle_endtag(self, tag: str) -> None:
        tag = tag.lower()
        if tag in _DROPPED_TAGS:
            if tag not in _DROPPED_VOID_TAGS:
                self.dropped = max(0, self.dropped - 1)
            return
        if self.dropped or tag not in _FEED_TAGS or tag in _VOID_TAGS:
            return
        if tag == 'a' and not (self.links.pop() if self.links else True):
            return
        if tag == 'figure' and self.sizes:
            self.sizes.pop()
        self.parts.append(f'</{tag}>')

    def handle_data(self, data: str) -> None:
        if not self.dropped:
            self.parts.append(html.escape(data, quote=False))


def _held_to_size(read: dict[str, Any], size: str) -> dict[str, Any]:
    """An image's width and height as its size class shows it: three phone
    screenshots chosen "medium" filled a reader's whole column each (FD-2)."""
    from .image_sizes import limited_size
    width, height = str(read.get('width') or ''), str(read.get('height') or '')
    if not (width.isdecimal() and height.isdecimal() and int(width) > 0):
        return read
    shown = limited_size(int(width), int(height), size)
    return {**read, 'width': str(shown[0]), 'height': str(shown[1])}


def feed_html(markup: str, page_url: str, base: str) -> str:
    """The website's HTML of a post as the feed carries it."""
    parser = _FeedHTML(page_url, base)
    parser.feed(markup)
    parser.close()
    return _XML_UNCARRIED_RE.sub(lambda match: '&#x%X;' % ord(match.group(0)), ''.join(parser.parts).strip())


def feed_full_text(config: dict[str, Any], post: dict[str, Any], page_url: str) -> str:
    """The whole post for the feed: the featured image where the post's page
    shows it, then the text."""
    from .config import yes
    from .markdown import markdown_to_html
    from .public_render import featured_image_html
    base = str(config.get('base_url') or '').rstrip('/')
    featured = featured_image_html(config, post, '/', context='post') if yes(config.get('show_featured_image_post')) else ''
    return feed_html(featured + markdown_to_html(post.get('body') or '', config), page_url, base)
