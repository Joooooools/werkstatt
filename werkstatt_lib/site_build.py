"""Static-site build, assets, feeds, search, and atomic publication."""

from __future__ import annotations

import email.utils
import html
import json
import os
import re
import shutil
from pathlib import Path
from typing import Any
from urllib.parse import unquote, urlparse

from .locking import _synchronized
from .archive_io import replace_path

def _copy_regular_media(project: Path, rel: Path, dst: Path, allowed_suffixes: set[str]) -> None:
    """Copy only real, safe media files into the public output.

    ``shutil.copytree`` would dereference symlinks and thereby copy the content of external or
    sensitive files (e.g. outside the project) into the uploadable ``public/``
    folder - an information leak. Additionally, active web files like
    HTML, JavaScript, XML or SVG are skipped from media folders. Uploads do not allow
    such files; this protection covers legacy leftovers and manually copied files.

    Each file is read through one descriptor opened from the project folder
    without following a link (W-02). Copying the name that was looked at
    copied whatever stood there a moment later, a link to an outside file
    included.
    """
    from .archive_io import open_contained_file
    dst.mkdir(parents=True, exist_ok=True)
    for entry in sorted((project / rel).iterdir(), key=lambda p: p.name):
        if entry.name == '.keep' or entry.is_symlink():
            continue
        if entry.is_dir():
            _copy_regular_media(project, rel / entry.name, dst / entry.name, allowed_suffixes)
        elif entry.is_file() and entry.suffix.lower() in allowed_suffixes:
            source = open_contained_file(project, rel / entry.name)
            if source is None:
                continue
            with source, open(dst / entry.name, 'wb') as target:
                shutil.copyfileobj(source, target)
                stat_result = os.fstat(source.fileno())
            os.utime(dst / entry.name, ns=(stat_result.st_atime_ns, stat_result.st_mtime_ns))

def _require_real_media_folders(project: Path) -> None:
    """Refuse the build when static/ or a media folder is a link (W-02).

    The start check refuses such links, but only at that moment; a folder
    replaced later, or a build run directly, copied the files behind the link
    into the uploadable output. The project folder itself may be a link."""
    from .domain import require_contained_path
    for folder in ('images', 'downloads'):
        root = project / 'static' / folder
        require_contained_path(project, root, root)

def copy_static(project: Path, public: Path, config: dict[str, Any]) -> None:
    from .archives import SAFE_PUBLIC_DOWNLOAD_EXTENSIONS, SAFE_PUBLIC_IMAGE_EXTENSIONS
    from .config import yes
    from .public_render import back_to_top_js, color_toggle_available, color_toggle_js, fediverse_share_js, lightbox_js, menu_toggle_js
    from .theme_styles import custom_css, relativize_css_root_urls, settings_css, theme_css, validate_custom_css_text
    _require_real_media_folders(project)
    assets = public / 'assets'
    assets.mkdir(parents=True, exist_ok=True)
    (assets / 'theme.css').write_text(relativize_css_root_urls(theme_css(project, config)), encoding='utf-8')
    (assets / 'settings.css').write_text(settings_css(config, project), encoding='utf-8')
    css_text = validate_custom_css_text(custom_css(project))
    (assets / 'custom.css').write_text(relativize_css_root_urls(css_text), encoding='utf-8')
    (assets / 'lightbox.js').write_text(lightbox_js(), encoding='utf-8')
    if not str(config.get('favicon') or '').strip():
        from .public_render import DEFAULT_FAVICON_NAME, default_favicon_source
        shutil.copyfile(default_favicon_source(project), assets / DEFAULT_FAVICON_NAME)
    if yes(config.get('back_to_top_enabled')):
        (assets / 'back-to-top.js').write_text(back_to_top_js(), encoding='utf-8')
    if str(config.get('mobile_menu') or 'open') == 'button':
        (assets / 'menu.js').write_text(menu_toggle_js(), encoding='utf-8')
    if color_toggle_available(config, project):
        (assets / 'color-mode.js').write_text(color_toggle_js(), encoding='utf-8')
    if yes(config.get('search_enabled')):
        (assets / 'suche.js').write_text(search_js(config), encoding='utf-8')
    if yes(config.get('fediverse_share_enabled')):
        (assets / 'fediverse-share.js').write_text(fediverse_share_js(config.get('fediverse_share_style') == 'compact'), encoding='utf-8')
    for folder in ['images', 'downloads']:
        src = project / 'static' / folder
        dst = public / folder
        if dst.exists():
            shutil.rmtree(dst)
        src.mkdir(parents=True, exist_ok=True)
        allowed = SAFE_PUBLIC_IMAGE_EXTENSIONS if folder == 'images' else SAFE_PUBLIC_DOWNLOAD_EXTENSIONS
        _copy_regular_media(project, Path('static', folder), dst, allowed)

def keep_only_used_media(public: Path, config: dict[str, Any] | None=None) -> None:
    """With the setting "publish only used media": remove from the output
    every image and download that no page or stylesheet of this build uses.
    Media of drafts and files nothing links to stay in the project and its
    backups, but not on the website (round M). Pages and stylesheets are read
    the way the check reads them, so an address written encoded keeps its file
    (QA-1, QA-2). Only a real reference keeps a file: a search for "images/"
    in every text also kept it for an address of another site, a query or
    fragment there, plain text, code, a CSS comment and the feed (PB-1)."""
    from .checks import media_named_by_output
    used: set[str] = media_named_by_output(public, config or {})
    for folder in ('images', 'downloads'):
        for path in sorted((public / folder).rglob('*'), reverse=True) if (public / folder).is_dir() else []:
            if path.is_file() and path.relative_to(public).as_posix() not in used:
                path.unlink()
            elif path.is_dir() and not any(path.iterdir()):
                path.rmdir()

def feed_pub_date(dt: Any) -> str | None:
    """RFC 2822 date for a stored wall clock time, or None to leave it out.

    Stored Werkstatt timestamps are the author's local wall clock (ADR-0005). The
    feed is where that value leaves Werkstatt, so it gets the local offset valid
    on that date. Where no true offset can be determined, the optional pubDate
    is left out: RFC 2822 ``-0000`` means UTC, so writing the local hour with it
    would state a wrong instant. RFC 2822 years start at 1900, and its offsets
    are whole minutes; an offset with seconds (historical local mean time) is
    written as the same instant in UTC.
    """
    from datetime import timezone
    if dt.year < 1900:
        return None
    try:
        moment = dt.astimezone()
    except (ValueError, OverflowError, OSError):
        # The calendar edges (years 1 and 9999), and on Windows any time
        # before 1970, leave the range the conversion can handle.
        return None
    offset = moment.utcoffset()
    if offset is not None and offset.total_seconds() % 60:
        moment = moment.astimezone(timezone.utc)
        if moment.year < 1900:
            return None
    return email.utils.format_datetime(moment)

# Characters XML 1.0 does not allow at all. html.escape() leaves them in, and
# one of them in a title made the whole feed unreadable while the build
# reported success (U-08).
_XML_FORBIDDEN_RE = re.compile('[\x00-\x08\x0b\x0c\x0e-\x1f\ud800-\udfff\ufffe\uffff]')

def _xml_text(value: Any) -> str:
    return html.escape(_XML_FORBIDDEN_RE.sub('', str(value or '')))

def feed_count(config: dict[str, Any]) -> int:
    """How many of the newest posts the feed holds (WF-3); 20 unless chosen."""
    value = str(config.get('feed_count') or '20')
    return int(value) if value.isdigit() and 1 <= int(value) <= 100 else 20

def posts_shown_on(config: dict[str, Any], posts: list[dict[str, Any]], place: str) -> list[dict[str, Any]]:
    """The posts of the start page ('home') or the feed ('feed'), without the categories chosen to stay off it (JP-7)."""
    from .taxonomy import taxonomy_name_key
    hidden = config.get(f'category_hide_{place}') if isinstance(config, dict) else None
    return [post for post in posts if taxonomy_name_key(post.get('category') or '') not in hidden] if isinstance(hidden, dict) and hidden else posts

def render_feed(config: dict[str, Any], posts: list[dict[str, Any]]) -> str:
    from .content import parse_datetime
    from .domain import now_timestamp
    from .feed import feed_full_text
    from .i18n import public_site_title
    from .routing import post_url
    base = str(config.get('base_url') or '').rstrip('/')
    title = _xml_text(public_site_title(config))
    desc = _xml_text(config.get('meta_description') or config.get('subtitle') or '')
    items = []
    # The whole post goes along as content:encoded when chosen (WF-3); the description stays the summary.
    full = str(config.get('feed_content') or 'summary') == 'full'
    for post in posts_shown_on(config, posts, 'feed')[:feed_count(config)]:
        path = post_url(config, post)
        link = base + path if base else path
        dt = parse_datetime(post.get('date') or now_timestamp())
        pub = feed_pub_date(dt)
        pub_date = f"\n          <pubDate>{pub}</pubDate>" if pub else ''
        content = f"\n          <content:encoded>{_xml_text(feed_full_text(config, post, link))}</content:encoded>" if full else ''
        items.append(f"\n        <item>\n          <title>{_xml_text(post.get('title'))}</title>\n          <link>{_xml_text(link)}</link>\n          <guid>{_xml_text(link)}</guid>{pub_date}\n          <description>{_xml_text(post.get('summary'))}</description>{content}\n        </item>")
    namespace = ' xmlns:content="http://purl.org/rss/1.0/modules/content/"' if full else ''
    return f"""<?xml version="1.0" encoding="utf-8"?>\n<rss version="2.0"{namespace}>\n  <channel>\n    <title>{title}</title>\n    <link>{_xml_text(base or '/')}</link>\n    <description>{desc}</description>\n    {''.join(items)}\n  </channel>\n</rss>\n"""

# The order of the posts on a category page.
def category_sort_mode(config: dict[str, Any], category: Any) -> str:
    from .defaults import CATEGORY_SORT_MODES
    from .taxonomy import taxonomy_name_key
    table = config.get('category_sort') if isinstance(config, dict) else None
    mode = table.get(taxonomy_name_key(category)) if isinstance(table, dict) else None
    return mode if mode in CATEGORY_SORT_MODES else 'newest'

def natural_title_key(title: Any) -> tuple[Any, ...]:
    """Titles in the order a reader expects: case and accents do not count,
    and "Step 2" comes before "Step 10"."""
    import unicodedata
    folded = str(title or '').casefold()
    plain = ''.join(char for char in unicodedata.normalize('NFKD', folded) if not unicodedata.combining(char))
    parts = re.split(r'(\d+)', plain)
    # Digits compare by length, then as text: an integer of thousands of digits is beyond Python's limit (N2-15).
    return (tuple((len(part.lstrip('0')), part.lstrip('0')) if index % 2 else part for index, part in enumerate(parts)), folded)

def _post_position(post: dict[str, Any]) -> tuple[int, int]:
    raw = str(post.get('sort_order') or '').strip()
    return (0, int(raw)) if re.fullmatch(r'-?\d{1,6}', raw) else (1, 0)

def sorted_category_posts(config: dict[str, Any], category: Any, posts: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """The posts of one category in the order chosen for it: newest first
    (the order of the posts themselves), oldest first, by title, or by the
    position given in each post; posts without a position follow by title."""
    from .content import parse_datetime
    from .taxonomy import posts_in_category
    chosen = posts_in_category(posts, category)
    mode = category_sort_mode(config, category)
    if mode == 'oldest':
        return sorted(chosen, key=lambda post: (post.get('sort_date') or parse_datetime(str(post.get('date') or '')), natural_title_key(post.get('title'))))
    if mode == 'title':
        return sorted(chosen, key=lambda post: natural_title_key(post.get('title')))
    if mode == 'manual':
        return sorted(chosen, key=lambda post: (_post_position(post), natural_title_key(post.get('title'))))
    return chosen

def robots_txt_text(config: dict[str, Any]) -> str:
    """The robots.txt of the website: the own one from the settings, with a
    Sitemap line added when it has none, or else the default one. An own one
    the settings would refuse, edited into site.json by hand, stops the build
    like a stylesheet it refuses."""
    from .config import clean_robots_txt
    from .routing import absolute_url
    sitemap = f"Sitemap: {absolute_url(config, '/sitemap.xml') or '/sitemap.xml'}"
    own = clean_robots_txt(config.get('robots_txt'))
    if not own:
        return f'User-agent: *\nAllow: /\n{sitemap}\n'
    if not any((line.strip().lower().startswith('sitemap:') for line in own.split('\n'))):
        own += f'\n\n{sitemap}'
    return own + '\n'

def sitemap_urls(config: dict[str, Any], posts: list[dict[str, Any]], tags: set[str], pages: list[dict[str, Any]], categories: list[str] | None=None) -> list[str]:
    """All indexable public URLs, including pagination pages.

    Collection pages use the website default. Posts and pages may explicitly
    override that default. URLs carrying an effective ``noindex`` directive are
    deliberately omitted from the sitemap to avoid sending contradictory
    indexing signals.
    """
    from .config import yes
    from .domain import robots_allow_indexing
    from .page_render import home_content
    from .routing import archive_url, category_index_url, category_url, post_index_url, post_url, tag_index_url, tag_url
    from .taxonomy import posts_in_category, posts_with_tag, public_tag_names
    urls: list[str] = []
    global_indexable = robots_allow_indexing(config)

    def add_paginated(base_url: str, items: list[dict[str, Any]], indexable: bool | None=None) -> None:
        from .page_render import page_rel_url, paginate
        if not (global_indexable if indexable is None else indexable):
            return
        for idx, _ in enumerate(paginate(items, config), start=1):
            urls.append(page_rel_url(base_url, idx, config))
    home_mode, home_entry = home_content(config, pages)
    if home_mode == 'posts':
        add_paginated('/', posts_shown_on(config, posts, 'home'))
    elif home_entry is not None:
        # A page shown on the start page brings its robots setting along
        # (HT-02); resolved against the website default only for "inherit",
        # like every other page (HTG-01).
        if robots_allow_indexing(config, home_entry.get('robots')):
            urls.append('/')
    elif global_indexable:
        urls.append('/')
    if yes(config.get('post_index_enabled')) and post_index_url(config) != '/':
        add_paginated(post_index_url(config), posts)
    if yes(config.get('archive_enabled')):
        add_paginated(archive_url(config), posts)
    urls += [post_url(config, post) for post in posts if robots_allow_indexing(config, post.get('robots'))]
    # Tag and category pages may have robots of their own (JP-3).
    tags_indexable = robots_allow_indexing(config, config.get('tag_robots'))
    categories_indexable = robots_allow_indexing(config, config.get('category_robots'))
    if tags_indexable and yes(config.get('tags_enabled')):
        urls.append(tag_index_url(config))
        # The caller may still hand in raw spellings; one tag must produce one
        # URL here, or the sitemap lists /tags/python/ twice and the publish
        # check compares it against a build that emitted it once.
        for tag in public_tag_names([{'tags': list(tags)}]):
            add_paginated(tag_url(config, tag), posts_with_tag(posts, tag), tags_indexable)
    if categories_indexable and yes(config.get('category_enabled')):
        urls.append(category_index_url(config))
        for category in categories or []:
            cat_posts = sorted_category_posts(config, category, posts)
            add_paginated(category_url(config, category), cat_posts, categories_indexable)
    # The page shown on the start page is listed as the start page.
    urls += [f"/{page['slug']}/" for page in pages if page is not home_entry and robots_allow_indexing(config, page.get('robots'))]
    seen: set[str] = set()
    unique: list[str] = []
    for url in urls:
        if url in seen:
            continue
        seen.add(url)
        unique.append(url)
    return unique

def render_sitemap(config: dict[str, Any], posts: list[dict[str, Any]], tags: set[str], pages: list[dict[str, Any]], categories: list[str] | None=None) -> str:
    from .page_render import home_content
    from .routing import post_url, last_change_iso
    base = str(config.get('base_url') or '').rstrip('/')
    # Posts and pages carry their last change (JP-11); lists get none.
    entries = {post_url(config, post): post for post in posts} | {f"/{page['slug']}/": page for page in pages}
    home_entry = home_content(config, pages)[1]
    if home_entry is not None:
        entries['/'] = home_entry
    body = []
    for url in sitemap_urls(config, posts, tags, pages, categories):
        loc = base + url if base else url
        lastmod = last_change_iso(entries[url]) if url in entries else ''
        body.append(f'  <url><loc>{html.escape(loc)}</loc>' + (f'<lastmod>{lastmod}</lastmod>' if lastmod else '') + '</url>')
    return '<?xml version="1.0" encoding="utf-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + '\n'.join(body) + '\n</urlset>\n'
SEARCH_INDEX_FILENAME = 'suche-index.json'
SEARCH_INDEX_TEXT_LIMIT = 8000

def search_index_page_urls(config: dict[str, Any], pages: list[dict[str, Any]]) -> list[str]:
    """The address of each public page in the search index: the page shown
    on the start page is found as the start page. The check uses the same
    rule, which once expected /{slug}/ for it and called a correct index
    wrong (W07)."""
    from .page_render import home_content
    _home_mode, home_entry = home_content(config, pages)
    return ['/' if page is home_entry else f"/{page.get('slug')}/" for page in pages]

def build_search_index(config: dict[str, Any], posts: list[dict[str, Any]], pages: list[dict[str, Any]]) -> dict[str, Any]:
    """Create the local search index for the built website.

    Contains only public content (the same lists that are also built) -
    drafts, private and scheduled posts never land in the index. The full text
    is stored as the website shows it, with a length cap, so that the file
    stays small and fast to load even with many posts.
    """
    from .rendered_text import search_text
    from .config import yes
    from .public_render import public_date_label
    # A hit shows its date only where the entry itself shows it.
    show_post_date, show_page_date = yes(config.get('show_date')), yes(config.get('show_page_date'))
    from .page_render import home_content
    from .routing import post_url
    items: list[dict[str, Any]] = []
    for post in posts:
        items.append({'kind': 'post', 'title': str(post.get('title') or ''), 'url': post_url(config, post), 'date': str(post.get('date') or ''), 'display_date': public_date_label(config, post, modified=False) if show_post_date else '', 'tags': [str(t) for t in post.get('tags') or []], 'category': str(post.get('category') or ''), 'summary': str(post.get('summary') or ''), 'text': search_text(post.get('body') or '', SEARCH_INDEX_TEXT_LIMIT)})
    # The page shown on the start page is found as the start page.
    page_urls = dict(zip((id(page) for page in pages), search_index_page_urls(config, pages)))
    for page in pages:
        items.append({'kind': 'page', 'title': str(page.get('title') or ''), 'url': page_urls[id(page)], 'date': str(page.get('date') or ''), 'display_date': public_date_label(config, page, modified=False, page=True) if show_page_date else '', 'tags': [], 'category': '', 'summary': str(page.get('summary') or ''), 'text': search_text(page.get('body') or '', SEARCH_INDEX_TEXT_LIMIT)})
    timestamps = [str(item.get('modified') or item.get('date') or '').strip() for item in [*posts, *pages] if str(item.get('modified') or item.get('date') or '').strip()]
    return {'format': 'werkstatt-search-v1', 'generated_at': max(timestamps, default=''), 'items': items}

def search_js(config: dict[str, Any] | None=None) -> str:
    from .i18n import pt
    config = config or {}
    "Local search script for the public site.\n\n    Deliberately a standalone file under assets/ (no inline script): this way\n    a CSP with ``script-src 'self'`` suffices on the web space. No\n    external services are contacted; the index comes via fetch from the same\n    source. Results are built exclusively via textContent, so that\n    content from the index is never interpreted as HTML.\n    "
    # A failed index request is not remembered: its message stays, and the next
    # search asks again instead of reporting no results until a reload (PUB-02).
    script = "(function () {\n  'use strict';\n  var form = document.getElementById('wsSearchForm');\n  if (!form) return;\n  var input = document.getElementById('wsSearchInput');\n  var results = document.getElementById('wsSearchResults');\n  var status = document.getElementById('wsSearchStatus');\n  var indexUrl = form.getAttribute('data-index') || 'suche-index.json';\n  var root = form.getAttribute('data-root') || './';\n  var entries = null;\n  var loadPromise = null;\n  var timer = null;\n  var PAGE_SIZE = 50;\n  var shown = 0;\n  var moreButton = null;\n  var HIT_TEXT = JSOPT_HIT_TEXT;\n  var HIGHLIGHT = JSOPT_HIGHLIGHT;\n\n  function norm(value) {\n    var text = String(value || '').toLowerCase();\n    try { text = text.normalize('NFD').replace(/[\\u0300-\\u036f]/g, ''); } catch (e) {}\n    return text;\n  }\n\n  function loadIndex() {\n    if (loadPromise) return loadPromise;\n    status.textContent = JSTEXT_LOADING;\n    loadPromise = fetch(indexUrl, { credentials: 'same-origin' })\n      .then(function (res) { if (!res.ok) throw new Error('HTTP ' + res.status); return res.json(); })\n      .then(function (data) {\n        entries = ((data && data.items) || []).map(function (item) {\n          return {\n            item: item,\n            title: norm(item.title),\n            tags: norm((item.tags || []).join(' ') + ' ' + (item.category || '')),\n            summary: norm(item.summary),\n            text: norm(item.text)\n          };\n        });\n        status.textContent = '';\n        return true;\n      })\n      .catch(function () {\n        entries = null;\n        loadPromise = null;\n        status.textContent = JSTEXT_LOADFAIL;\n        return false;\n      });\n    return loadPromise;\n  }\n\n  // The passage with the search word: some 70 characters before it and 110 after, cut between words - it read\n  // '... ügst du in einen Beitrag ... entscheid ...'. Where only a few characters of the text would be left out\n  // at its beginning or its end, the passage takes them instead of a mark for them (HB-46).\n  // Of several search words the one that stands first in the text gives the passage: with the first one typed\n  // alone, 'Reise Nachtzug' showed the summary and 'Nachtzug Reise' the passage (AP-5).\n  function excerptFor(item, terms) {\n    var text = String(item.text || item.summary || '');\n    // Folded letter by letter, each with its place in the text: a letter stored as letter and accent is one\n    // letter folded, and a place counted in the folded text cut the passage beside the search word (AP-10).\n    var folded = '', from = [], pos = -1, term = '';\n    for (var i = 0; i < text.length;) {\n      var one = String.fromCodePoint(text.codePointAt(i)), part = norm(one).replace(/ς/g, 'σ');\n      for (var j = 0; j < part.length; j += 1) { folded += part.charAt(j); from.push(i); }\n      i += one.length;\n    }\n    terms.forEach(function (word) { var at = folded.indexOf(word.replace(/ς/g, 'σ')); if (at >= 0 && (pos < 0 || at < pos)) { pos = at; term = word; } });\n    if (pos < 0) return String(item.summary || '').slice(0, 180);\n    var start = Math.max(0, from[pos] - 70);\n    var end = Math.min(text.length, (pos + term.length < from.length ? from[pos + term.length] : text.length) + 110);\n    var gap = function (at) { return text.charCodeAt(at) <= 32; };\n    for (var back = 0; start > 0 && !gap(start - 1) && back < 30; back += 1) start -= 1;\n    for (var on = 0; end < text.length && !gap(end) && on < 30; on += 1) end += 1;\n    if (start <= 15) start = 0;\n    if (text.length - end <= 15) end = text.length;\n    return (start > 0 ? '… ' : '') + text.slice(start, end).trim() + (end < text.length ? ' …' : '');\n  }\n\n  // Each search word in the shown text in a <mark>, found as the search finds\n  // it: without case and accents. Text nodes only, never markup (FI-2).\n  // Character by character, a pair of surrogates as one, and a final sigma\n  // as any sigma: the search lowers the whole text, which turns a closing\n  // \u03a3 into \u03c2, and \u03bf\u03c2 or a letter beyond U+FFFF stayed unmarked (PN-6).\n  function marked(node, text, terms) {\n    var folded = '', from = [], to = [];\n    for (var i = 0; i < text.length;) {\n      var one = String.fromCodePoint(text.codePointAt(i));\n      var part = norm(one).replace(/\u03c2/g, '\u03c3');\n      for (var j = 0; j < part.length; j += 1) { folded += part.charAt(j); from.push(i); to.push(i + one.length); }\n      i += one.length;\n    }\n    var ranges = [];\n    terms.forEach(function (term) {\n      term = term.replace(/\u03c2/g, '\u03c3');\n      var at = folded.indexOf(term);\n      while (at >= 0) { ranges.push([from[at], to[at + term.length - 1]]); at = folded.indexOf(term, at + 1); }\n    });\n    ranges.sort(function (a, b) { return a[0] - b[0]; });\n    var pos = 0, merged = [];\n    ranges.forEach(function (range) {\n      var last = merged[merged.length - 1];\n      if (last && range[0] <= last[1]) last[1] = Math.max(last[1], range[1]); else merged.push(range.slice());\n    });\n    merged.forEach(function (range) {\n      if (range[0] > pos) node.appendChild(document.createTextNode(text.slice(pos, range[0])));\n      var mark = document.createElement('mark');\n      mark.textContent = text.slice(range[0], range[1]);\n      node.appendChild(mark);\n      pos = range[1];\n    });\n    if (pos < text.length) node.appendChild(document.createTextNode(text.slice(pos)));\n  }\n\n  function run(query) {\n    var terms = norm(query).split(/\\s+/).filter(function (t) { return t.length >= 2; });\n    results.textContent = '';\n    if (!terms.length) {\n      status.textContent = query.trim() ? JSTEXT_TOOSHORT : '';\n      return;\n    }\n    var hits = [];\n    (entries || []).forEach(function (entry) {\n      var score = 0;\n      for (var i = 0; i < terms.length; i += 1) {\n        var t = terms[i];\n        var s = 0;\n        if (entry.title.indexOf(t) >= 0) s += 4;\n        if (entry.tags.indexOf(t) >= 0) s += 3;\n        if (entry.summary.indexOf(t) >= 0) s += 2;\n        if (entry.text.indexOf(t) >= 0) s += 1;\n        if (!s) { score = 0; break; }\n        score += s;\n      }\n      if (score > 0) hits.push({ entry: entry, score: score });\n    });\n    hits.sort(function (a, b) {\n      if (b.score !== a.score) return b.score - a.score;\n      return String(b.entry.item.date || '').localeCompare(String(a.entry.item.date || ''));\n    });\n    shown = 0;\n    if (!hits.length) { status.textContent = JSTEXT_NONE; return; }\n    showMore(hits, terms, false);\n  }\n\n  // 50 hits at a time; a button below the list shows the next 50.\n  function showMore(hits, terms, focusFirst) {\n    if (moreButton && moreButton.parentNode) moreButton.parentNode.removeChild(moreButton);\n    moreButton = null;\n    var next = hits.slice(shown, shown + PAGE_SIZE);\n    next.forEach(function (hit, index) {\n      var link = renderHit(hit, terms);\n      if (focusFirst && index === 0) link.focus();\n    });\n    shown += next.length;\n    status.textContent = hits.length === 1 ? JSTEXT_ONE : JSTEXT_MANY.replace('{n}', String(hits.length)) + (hits.length > shown ? JSTEXT_LIMIT.replace('{shown}', String(shown)) : '');\n    if (hits.length > shown) {\n      var more = document.createElement('button');\n      more.type = 'button';\n      more.className = 'search-more';\n      more.textContent = JSTEXT_MORE;\n      more.addEventListener('click', function () { showMore(hits, terms, true); });\n      results.appendChild(more);\n      moreButton = more;\n    }\n  }\n\n  function renderHit(hit, terms) {\n      var item = hit.entry.item;\n      var article = document.createElement('article');\n      article.className = 'entry search-hit';\n      var h2 = document.createElement('h2');\n      var link = document.createElement('a');\n      link.href = root + String(item.url || '/').replace(/^\\//, '');\n      link.textContent = item.title || item.url;\n      h2.appendChild(link);\n      article.appendChild(h2);\n      var meta = document.createElement('div');\n      meta.className = 'entry-meta';\n      var kind = document.createElement('span');\n      kind.textContent = item.kind === 'page' ? JSTEXT_PAGE : JSTEXT_POST;\n      meta.appendChild(kind);\n      if (item.display_date) {\n        var when = document.createElement('span');\n        when.textContent = item.display_date;\n        meta.appendChild(when);\n      }\n      article.appendChild(meta);\n      var p = document.createElement('p');\n      // The summary as the lists show it, or the passage with the search word (FI-2).\n      var text = HIT_TEXT === 'summary' && item.summary ? String(item.summary) : excerptFor(item, terms);\n      if (HIGHLIGHT) marked(p, text, terms); else p.textContent = text;\n      article.appendChild(p);\n      results.appendChild(article);\n      return link;\n  }\n\n  function schedule() {\n    if (timer) window.clearTimeout(timer);\n    timer = window.setTimeout(function () {\n      loadIndex().then(function (ready) { if (ready) run(input.value); });\n    }, 140);\n  }\n\n  form.addEventListener('submit', function (ev) {\n    ev.preventDefault();\n    loadIndex().then(function (ready) { if (ready) run(input.value); });\n  });\n  input.addEventListener('input', schedule);\n  input.addEventListener('focus', function () { loadIndex(); }, { once: true });\n\n  try {\n    var q = new URLSearchParams(window.location.search).get('q') || '';\n    if (q) {\n      input.value = q;\n      loadIndex().then(function (ready) { if (ready) run(q); });\n    }\n  } catch (e) {}\n})();\n"
    values = {'JSTEXT_LOADING': pt(config, 'Loading search index …'), 'JSTEXT_LOADFAIL': pt(config, 'The search index could not be loaded.'), 'JSTEXT_TOOSHORT': pt(config, 'Please enter at least two characters.'), 'JSTEXT_ONE': pt(config, '1 result'), 'JSTEXT_MANY': pt(config, '{n} results'), 'JSTEXT_LIMIT': ' ' + pt(config, '{n} results (showing the first {shown})').replace(pt(config, '{n} results'), '').strip(), 'JSTEXT_NONE': pt(config, 'No results.'), 'JSTEXT_MORE': pt(config, 'Show more results'), 'JSTEXT_PAGE': pt(config, 'Page'), 'JSTEXT_POST': pt(config, 'Post')}
    for key, value in values.items():
        script = script.replace(key, json.dumps(value, ensure_ascii=False))
    # What stands under a hit and whether the search words are marked (FI-2).
    hit_text = 'summary' if str(config.get('search_hit_text') or '') == 'summary' else 'excerpt'
    return script.replace('JSOPT_HIT_TEXT', json.dumps(hit_text)).replace('JSOPT_HIGHLIGHT', 'true' if str(config.get('search_highlight') or '') == 'yes' else 'false')

def render_search_page(project: Path | str, config: dict[str, Any], posts: list[dict[str, Any]], *, root: str='') -> str:
    from .domain import robots_with_forced_noindex
    from .i18n import pt
    from .page_render import search_noscript_note
    from .public_render import render_base
    from .routing import search_url
    content = f'''<section class="hero hero--small"><h1>{pt(config, 'Search')}</h1></section>\n    <section class="section-block search-block">\n      <form id="wsSearchForm" class="search-form" role="search" action="" method="get" data-index="{html.escape(root, quote=True)}{SEARCH_INDEX_FILENAME}" data-root="{html.escape(root, quote=True)}">\n        <label class="search-label" for="wsSearchInput">{pt(config, 'Search term')}</label>\n        <div class="search-row">\n          <input id="wsSearchInput" name="q" type="search" autocomplete="off" placeholder="{pt(config, 'What are you looking for?')}">\n          <button type="submit">{pt(config, 'Search')}</button>\n        </div>\n      </form>\n      <p id="wsSearchStatus" class="search-status" aria-live="polite"></p>\n      <div id="wsSearchResults" class="entry-list search-results"></div>\n      <noscript><p class="empty-public">{search_noscript_note(config, root)}</p></noscript>\n    </section>\n    <script src="{html.escape(root, quote=True)}assets/suche.js" defer></script>'''
    return render_base(project, config, title=pt(config, 'Search'), description='', content=content, root=root, page_path=search_url(config), posts_for_sidebar=posts, robots=robots_with_forced_noindex(config.get('index_robots') or 'index,follow'), page_kind='search')

def _write_paginated(public: Path, base_url: str, renderer, pages: list[list[dict[str, Any]]], config: dict[str, Any]) -> None:
    from .archive_io import write_file
    from .page_render import page_rel_url
    from .routing import output_file_for_url, root_for_url
    total = len(pages)
    for idx, page_items in enumerate(pages, start=1):
        url_path = page_rel_url(base_url, idx, config)
        path = output_file_for_url(public, url_path)
        root = root_for_url(url_path)
        write_file(path, renderer(idx, total, page_items, root))

def route_collisions(config: dict[str, Any], posts: list[dict[str, Any]], pages: list[dict[str, Any]]) -> list[str]:
    from .config import yes
    from .i18n import _
    from .page_render import home_content, page_rel_url, paginate
    from .routing import archive_url, category_index_url, category_url, post_index_url, post_url, search_url, tag_index_url, tag_url, used_categories
    from .taxonomy import posts_in_category, posts_with_tag, public_tag_names
    seen: dict[str, str] = {}
    warnings: list[str] = []

    def add(kind: str, url: str, *, allow_reserved: bool=False) -> None:
        from .content import RESERVED_TOP_LEVEL, normalize_public_url
        from .i18n import _
        from .routing import path_segments
        normalized = normalize_public_url(url)
        parts = path_segments(normalized)
        first = unquote(parts[0]).lower() if parts else ''
        if first and first in RESERVED_TOP_LEVEL and (not allow_reserved):
            warnings.append(_('Reserved system path: {url} is used by {kind}.').format(url=normalized, kind=kind))
        if normalized in seen:
            warnings.append(_('URL conflict: {url} is used by {first} and {second}.').format(url=normalized, first=seen[normalized], second=kind))
            return
        seen[normalized] = kind

    def add_following_pages(kind: str, base: str, items: list[dict[str, Any]]) -> None:
        # A listing writes /seite/2/ (or its chosen word) … below its address. Left out
        # here, a search or another listing could take such a page over without
        # a word, and the publishing check called the site ready (W-04).
        for number in range(2, len(paginate(items, config)) + 1):
            add(_('{kind}, page {number}').format(kind=kind, number=number), page_rel_url(base, number, config))
    add(_('Home page'), '/', allow_reserved=True)
    # Only the newest posts page through; an overview or a page is one start page.
    if home_content(config, pages)[0] == 'posts':
        add_following_pages(_('Home page'), '/', posts_shown_on(config, posts, 'home'))
    if yes(config.get('post_index_enabled')) and post_index_url(config) != '/':
        add(_('Post index'), post_index_url(config))
        add_following_pages(_('Post index'), post_index_url(config), posts)
    if yes(config.get('archive_enabled')):
        add(_('Archive'), archive_url(config))
        add_following_pages(_('Archive'), archive_url(config), posts)
    if yes(config.get('search_enabled')):
        add(_('Search'), search_url(config))
    if yes(config.get('tags_enabled')):
        add(_('Tags'), tag_index_url(config))
    if yes(config.get('category_enabled')):
        add(_('Categories'), category_index_url(config))
    for p in posts:
        add(_('Post: {title}').format(title=str(p.get('title') or p.get('slug'))), post_url(config, p))
    if yes(config.get('tags_enabled')):
        for tag in public_tag_names(posts):
            add(_('Tag') + ': ' + tag, tag_url(config, tag))
            add_following_pages(_('Tag') + ': ' + tag, tag_url(config, tag), posts_with_tag(posts, tag))
    if yes(config.get('category_enabled')):
        for category in used_categories(posts, config):
            add(_('Category') + ': ' + str(category), category_url(config, category))
            add_following_pages(_('Category') + ': ' + str(category), category_url(config, category), posts_in_category(posts, category))
    for page in pages:
        add(_('Page: {title}').format(title=str(page.get('title') or page.get('slug'))), f"/{page.get('slug')}/")
    return warnings

def new_route_collisions(project: Path, config: dict[str, Any], before: tuple[list[dict[str, Any]], list[dict[str, Any]]], after: tuple[list[dict[str, Any]], list[dict[str, Any]]], registry_after: list[dict[str, Any]] | None=None, *, config_after: dict[str, Any] | None=None) -> list[str]:
    """The URL conflicts (posts, pages) ``after`` adds to those of ``before``.
    A change the next build would stop at is refused where it is made, a
    category whose address another one has or a name that takes the tag
    path (N2-2); a conflict the project already had is not pinned on it.
    Scheduled posts count as they will be on their day (AP-52)."""
    from .content import public_pages, public_posts
    from .taxonomy import config_with_tag_registry
    from .taxonomy import read_tag_registry
    registry = read_tag_registry(project)
    known = set(route_collisions({**config, '_tag_slug_map': tag_slug_map_after(registry, before[0])}, public_posts(before[0], later=True), public_pages(before[1])))
    next_config = config if config_after is None else config_after
    return [warning for warning in route_collisions({**next_config, '_tag_slug_map': tag_slug_map_after(registry_after if registry_after is not None else registry, after[0])}, public_posts(after[0], later=True), public_pages(after[1])) if warning not in known]

def refuse_home_page_removal_conflicts(project: Path, config: dict[str, Any], slug: str) -> None:
    """Removing the selected public page exposes the paginated list of posts at the root."""
    if not slug or config.get('home_content') != 'page' or config.get('home_page') != slug:
        return
    from .content import _refuse_new_route_collisions, load_pages, load_posts
    posts, pages = load_posts(project), load_pages(project)
    remaining = [page for page in pages if page.get('slug') != slug]
    _refuse_new_route_collisions(project, config, (posts, pages), (posts, remaining))

def tag_slug_map_after(registry: list[dict[str, Any]], posts: list[dict[str, Any]]) -> dict[str, str]:
    """The slug table the build's synchronization will have: a tag of a post
    not in the registry gets a slug of its own, as sync_used_tags_to_registry
    gives it; the probe took the taken slug and refused a valid post (N5-2)."""
    from .taxonomy import _unique_taxonomy_slug, taxonomy_name_key
    table = {taxonomy_name_key(item.get('name')): str(item.get('slug')) for item in registry}
    used = set(table.values())
    for post in posts:
        for raw in post.get('tags', []) or []:
            name = str(raw or '').strip()
            if name and taxonomy_name_key(name) not in table:
                table[taxonomy_name_key(name)] = _unique_taxonomy_slug(name, used)
    return table

def refuse_tag_change_collisions(project: Path, registry: list[dict[str, Any]], tags_after: Any) -> None:
    """Refuse a tag change the next build would stop at: ``registry`` is the
    tag table after it, ``tags_after(post)`` the tags of a post after it.
    Renaming, merging and restoring a tag went around the probe (N4-2)."""
    from .config import read_site_config
    from .content import load_pages, load_posts
    from .i18n import _
    posts, pages = load_posts(project), load_pages(project)
    changed = [{**post, 'tags': list(tags_after(post))} for post in posts]
    conflicts = new_route_collisions(project, read_site_config(project), (posts, pages), (changed, pages), registry)
    if conflicts:
        raise ValueError(_('The next build would stop at this: {detail}').format(detail=conflicts[0]))

def _remove_build_path(path: Path) -> None:
    """Remove a build-internal path without following directory symlinks."""
    try:
        if path.is_symlink() or path.is_file():
            path.unlink()
        elif path.exists():
            shutil.rmtree(path)
    except FileNotFoundError:
        pass

def _recover_interrupted_restore_swap(project: Path) -> None:
    """Recover after a hard kill during restore_backup's directory swap.

    Every phase is resolved here and now; none may be left pending. A workspace
    that survives this call is a workspace a human has to look at. Leaving an
    unfinished transaction lying around is what makes it detonate later: months
    on, one vanished path (an empty themes-local/ dropped by a sync client is
    enough) would reactivate it and roll back everything saved since.

    * ``preserved`` - rollback/ is the only surviving copy of a damaged old state.
                      Keep it untouched until the next restore archives it.
    * ``done``      - the swap committed. rollback/ is stale bookkeeping the
                      normal path would have deleted, so delete it.
    * ``install``   - the transaction never committed, no matter how complete the
                      installed state looks. Roll back fully.
    * ``rollback``  - interrupted while moving the old state away, so whatever is
                      still in the project IS the old state. Only move rollback/
                      entries back; deleting anything here would destroy
                      untouched originals that exist nowhere else.

    Fail-closed: if anything could not be recovered, the workspace is kept intact
    and a RuntimeError blocks every caller, because continuing would publish,
    archive or mutate a half-restored project.
    """
    from .contracts import ProjectStateError
    from .i18n import _
    from .media import DATA_FILES, DATA_ROOTS
    from .restore import RESTORE_PHASE_DONE, RESTORE_PHASE_INSTALL, RESTORE_PHASE_PRESERVED, RESTORE_PHASE_ROLLBACK, _RESTORE_SWAP_OWNER, _read_restore_swap_state, _return_left_out_files_after_restore, _write_restore_swap_phase
    if getattr(_RESTORE_SWAP_OWNER, 'active', False):
        return
    restore_dir = project / '.werkstatt-restore'
    if not restore_dir.exists():
        return
    rollback = restore_dir / 'rollback'
    state = _read_restore_swap_state(project)
    if state is None:
        _resolve_untrusted_restore_workspace(project, restore_dir, rollback)
        return
    phase = state['phase']
    if phase == RESTORE_PHASE_PRESERVED:
        return
    if phase == RESTORE_PHASE_DONE:
        _settle_set_aside_website(project, restore_dir, back=False, keep=False)
        if not _return_left_out_files_after_restore(project, restore_dir):
            _require_discarded_workspace(project, restore_dir)
        return
    expected = [*DATA_ROOTS, *DATA_FILES]
    errors: list[str] = []
    if phase == RESTORE_PHASE_INSTALL:
        recorded = state['rollback']
        present = [rel for rel in recorded if (rollback / rel).exists() or (rollback / rel).is_symlink()]
        if not present:
            _settle_set_aside_website(project, restore_dir, back=True)
            _discard_restore_workspace(project, restore_dir)
            return
        if len(present) != len(recorded):
            raise ProjectStateError(_('An interrupted backup restore left an incomplete previous state: {detail}. It is kept unchanged in {path}. Please recover it manually before working with this project again.').format(detail=', '.join(sorted(set(recorded) - set(present))), path=restore_dir))
        for rel_name in expected:
            target = project / rel_name
            if (target.exists() or target.is_symlink()) and rel_name not in recorded:
                try:
                    if target.is_dir() and (not target.is_symlink()):
                        shutil.rmtree(target)
                    else:
                        target.unlink(missing_ok=True)
                except OSError as exc:
                    errors.append(f'remove {rel_name}: {exc}')
        try:
            if errors:
                raise OSError('; '.join(errors))
            # From here each entry put back is one less in rollback/. Said so,
            # a retry after a passing error finishes the rest; it found the old
            # state "incomplete" and needed a person (ST-06).
            _write_restore_swap_phase(project, RESTORE_PHASE_ROLLBACK)
        except OSError as exc:
            raise ProjectStateError(_('An interrupted backup restore could not be completed: {detail}. The previous project state is kept unchanged in {path}. Please recover it manually before working with this project again.').format(detail=exc, path=restore_dir)) from exc
    for rel_name in expected:
        source = rollback / rel_name
        target = project / rel_name
        if source.exists() or source.is_symlink():
            try:
                if target.exists() or target.is_symlink():
                    if target.is_dir() and (not target.is_symlink()):
                        shutil.rmtree(target)
                    else:
                        target.unlink(missing_ok=True)
                target.parent.mkdir(parents=True, exist_ok=True)
                replace_path(source, target)
            except OSError as exc:
                errors.append(f'restore {rel_name}: {exc}')
    remaining = [rel for rel in expected if not (project / rel).exists() and (rollback / rel).exists()]
    if remaining or errors:
        detail = '; '.join([*errors, *(f'missing {rel}' for rel in remaining)])
        raise ProjectStateError(_('An interrupted backup restore could not be completed: {detail}. The previous project state is kept unchanged in {path}. Please recover it manually before working with this project again.').format(detail=detail, path=restore_dir))
    _settle_set_aside_website(project, restore_dir, back=True)
    _discard_restore_workspace(project, restore_dir)

def _settle_set_aside_website(project: Path, restore_dir: Path, *, back: bool, keep: bool=True) -> bool:
    """The website set aside by a restore (N5-1): back to public/ when the
    swap was rolled back and the project has none; kept in backups/ when it
    cannot go back and the project has no website (the project folder
    refused, N6-2); removed with its permissions repaired when public/ is
    there again or the swap was committed (``keep=False``), so the
    workspace can go and no replaced website is served (N2-4). Best effort,
    the website is built again anyway. Returns whether the workspace is free
    of it; left there, the workspace must not be deleted (N7-1)."""
    from .restore import _remove_tree_with_repair
    aside = restore_dir / 'public-old'
    if not aside.exists() and not aside.is_symlink():
        return True
    public = project / 'public'
    present = public.exists() or public.is_symlink()
    if back and not present:
        try:
            replace_path(aside, public)
            return True
        except OSError:
            pass
    if keep and not present:
        from .diagnostics import security_dir, security_stamp
        try:
            backups = security_dir(project, 'backups')
            dest = backups / f'werkstatt-public-old-{security_stamp()}'
            counter = 2
            while dest.exists():
                dest = backups / f'werkstatt-public-old-{security_stamp()}-{counter}'
                counter += 1
            replace_path(aside, dest)
            return True
        except OSError:
            return False
    try:
        _remove_tree_with_repair(aside)
    except Exception:
        pass
    return not aside.exists() and not aside.is_symlink()

def _discard_restore_workspace(project: Path, restore_dir: Path) -> bool:
    """Remove a workspace that is no longer needed, without hiding it silently.

    Three steps, in this order: delete it; if that fails, move it into backups/ so
    the replaced old project becomes visible and listed instead of lingering
    invisibly; if even that fails, keep it self-describing so the next operation
    can report it rather than mis-classify it.

    Returns True when the workspace is gone from the project - removed, or moved
    into backups/. It does not promise that what landed there is complete: the
    removal runs first and takes everything it can reach with it.
    """
    from .restore import RESTORE_PHASE_DONE, _archive_restore_workspace, _leftover_archive_path, _remember_leftover_archive, _write_restore_swap_phase
    archived = _leftover_archive_path(restore_dir)
    # A website set aside that can go nowhere stays, and with it the workspace:
    # deleted, the only copy of the website went with it (N7-1).
    settled = _settle_set_aside_website(project, restore_dir, back=False)
    try:
        if not settled:
            raise OSError('the website set aside by the restore could not be put anywhere')
        shutil.rmtree(restore_dir)
    except FileNotFoundError:
        return True
    except OSError:
        pass
    if not restore_dir.exists():
        return True
    if archived is None:
        archived = _archive_restore_workspace(project, restore_dir, 'restore-leftover')
        if archived is not None and (not restore_dir.exists()):
            return True
    if archived is not None:
        _remember_leftover_archive(restore_dir, archived)
    if settled:
        # Marked as stale bookkeeping only without the website in it: with it, the
        # marker stays, and the next start puts the website back (N7-1).
        try:
            _write_restore_swap_phase(project, RESTORE_PHASE_DONE)
        except OSError:
            pass
    return False

def _require_discarded_workspace(project: Path, restore_dir: Path) -> None:
    """Discard a workspace that is no longer needed, or block fail-closed.

    A workspace that survives this is a workspace a human has to look at:
    continuing would publish, archive or mutate a project that still has a full
    hidden copy of a replaced state sitting next to it.

    The two ways of surviving need different words. Usually the copy was made
    and only the original could not be removed - saying "could neither be
    removed nor archived" there is untrue, and it withholds the one thing that
    makes the situation easy to settle: where the copy is.

    What the copy holds is not promised. The removal runs first and deletes
    everything it can reach before it gives up, so the archive can hold less
    than the workspace did a moment earlier. It names where to look; the folder
    itself is still there to be looked at.
    """
    from .contracts import ProjectStateError
    from .i18n import _
    from .restore import _leftover_archive_path
    if _discard_restore_workspace(project, restore_dir):
        return
    archived = _leftover_archive_path(restore_dir)
    if archived is not None:
        raise ProjectStateError(_('A finished backup restore left the folder {path} behind and it could not be removed. What was still in it was archived as {archive}. Please delete that folder manually, then try again.').format(archive=archived, path=restore_dir))
    raise ProjectStateError(_('A finished backup restore left a copy of the replaced project in {path}, and it could neither be removed nor archived. It would stay there unnoticed. Please move that folder somewhere safe or delete it, then try again.').format(path=restore_dir))

def _resolve_untrusted_restore_workspace(project: Path, restore_dir: Path, rollback: Path) -> None:
    """Deal with a restore workspace whose marker cannot be trusted.

    Without a valid marker the phase is unknown, and no per-path repair is safe.
    Filling single gaps from rollback/ looks harmless because it overwrites
    nothing, but it composes a project out of both states that is neither of them
    - and it treats stage/ as scratch, throwing away data that exists nowhere
    else. Per-file non-destructiveness is not atomicity.

    So the decision is all-or-nothing and it is made on the active project:

    * complete and valid -> this is a usable state. Leave it exactly as it is and
      move the whole workspace into backups/, where it stays visible.
    * anything missing or damaged -> the swap provably did not finish. Change
      nothing at all, keep the whole workspace, and say what to do.
    """
    from .contracts import ProjectStateError
    from .i18n import _
    from .media import DATA_ROOTS
    from .restore import _archive_restore_workspace, _restore_workspace_holds_data
    from .taxonomy import state_file_validation_errors
    if not _restore_workspace_holds_data(restore_dir):
        _discard_restore_workspace(project, restore_dir)
        return
    # trash/ and themes-local/ are created on first use, so a healthy project may
    # legitimately have neither. Judging completeness by them declared a perfectly
    # usable project unusable and blocked every operation on it.
    required = [rel for rel in DATA_ROOTS if rel not in {'trash', 'themes-local'}]
    incomplete = [rel for rel in required if not (project / rel).exists()]
    invalid = state_file_validation_errors(project)
    if incomplete or invalid:
        raise ProjectStateError(_('A restore workspace was found whose progress marker is missing or unreadable, and the project is not in a usable state ({detail}). Werkstatt cannot tell which parts belong to which state, so it changes nothing. Everything is kept in {path}. Please move that folder somewhere safe, then put the project back from it or from a backup.').format(detail='; '.join([*incomplete, *invalid]), path=restore_dir))
    # Without a marker nothing was moved yet (the first marker precedes every
    # move): a website set aside here belongs to this project and goes back
    # before the workspace is archived (N6-1).
    if not rollback.exists() or (rollback.is_dir() and not rollback.is_symlink() and not any(rollback.iterdir())):
        _settle_set_aside_website(project, restore_dir, back=True)
    if _archive_restore_workspace(project, restore_dir, 'restore-leftover') is None:
        raise ProjectStateError(_('A leftover restore workspace was found in {path}, and Werkstatt could not archive it in the backups folder. It may hold the only copy of a previous project state, so nothing was changed. Please move that folder somewhere safe or delete it, then try again.').format(path=restore_dir))
    _require_discarded_workspace(project, restore_dir)

def _recover_interrupted_public_swap(project: Path) -> None:
    """Recover the previous public/ after a process died inside the swap window."""
    final_public = project / 'public'
    old_public = project / '.werkstatt-build-public.old'
    if not (old_public.exists() or old_public.is_symlink()):
        return
    if not (final_public.exists() or final_public.is_symlink()):
        replace_path(old_public, final_public)
    else:
        _remove_build_path(old_public)

def _not_found_root(config: dict[str, Any]) -> str:
    """Folder of the website for 404.html, from the base URL.

    Web servers answer every missing address with this page, also
    /old/path/missing/, where relative paths point below that address. With a
    base URL its links start at the website's own folder (_rooted_urls).
    Without one the folder is unknown; the caller then embeds the styles, so
    the page keeps its design at any depth.
    """
    base = str(config.get('base_url') or '').strip()
    if not base:
        return ''
    path = urlparse(base).path or '/'
    return path if path.endswith('/') else path + '/'

# Only the attribute itself, not "data-action" or a word in a script; and
# only a value that names something: an empty one means this page (G3-6).
_RELATIVE_URL_ATTR_RE = re.compile('(?P<prefix>(?<![\\w-])(?:href|src|action)\\s*=\\s*)(?P<quote>["\'])(?P<url>(?![a-zA-Z][a-zA-Z0-9+.-]*:|/|#)[^"\']+)(?P=quote)')

def _rooted_urls(markup: str, root: str) -> str:
    """Put root in front of every relative href and src of a page rendered for
    the website's top folder; with an empty root the page stays as it is."""
    if not root:
        return markup

    def repl(match: re.Match[str]) -> str:
        url = match.group('url')
        url = url[2:] if url.startswith('./') else url
        return match.group('prefix') + match.group('quote') + root + url + match.group('quote')
    return _RELATIVE_URL_ATTR_RE.sub(repl, markup)

def _normalize_public_tree(public: Path) -> None:
    """Apply portable upload-safe modes independent of umask/source modes."""
    from .i18n import _
    entries = [public, *sorted(public.rglob('*'), key=lambda path: path.as_posix())]
    for entry in entries:
        if entry.is_symlink():
            raise ValueError(_('Build aborted: the public output contains a disallowed symlink.'))
        if entry.is_dir():
            os.chmod(entry, 493)
        elif entry.is_file():
            os.chmod(entry, 420)

def _commit_public_build(project: Path, build_public: Path, final_public: Path) -> None:
    """Swap a completely rendered public/ directory into place.

    The build itself happens in a temporary sibling directory. Only after every
    file has been written successfully do we replace ``public/``. If the final
    swap fails, the previous directory is restored before the error is reported.
    Once the new directory is live, removing the set-aside old directory is only
    cleanup: a locked local file must not turn a successful publication into a
    reported failure and roll back state files that already match the live site.
    """
    old_public = project / '.werkstatt-build-public.old'
    # A stale tree from an earlier interrupted build must be resolved before a
    # new swap starts, while no live path has been changed yet.
    _remove_build_path(old_public)
    moved_old = False
    try:
        if final_public.exists() or final_public.is_symlink():
            replace_path(final_public, old_public)
            moved_old = True
        replace_path(build_public, final_public)
    except BaseException:
        # Restore the previous public tree whenever the publication itself did
        # not complete. Cleanup is best effort here so it cannot prevent the
        # rollback attempt or replace the original, more useful swap error.
        # Nothing under public/ is ours to delete here: os.replace is atomic,
        # so after a failed first swap the old tree still lives there and after
        # a failed second swap the path is empty. Deleting it threw the
        # previous website away when the first swap failed (W01).
        if moved_old and (old_public.exists() or old_public.is_symlink()) and (not (final_public.exists() or final_public.is_symlink())):
            try:
                replace_path(old_public, final_public)
            except BaseException:
                # Keep the set-aside tree under its recovery name. The next
                # locked build restores it before doing any other work, while
                # callers still receive the original publication error.
                pass
        try:
            _remove_build_path(build_public)
        except OSError:
            pass
        raise
    # The new public tree is committed. An old directory that is still open on
    # Windows, watched by a sync tool or held by an antivirus may remain until
    # the next build, whose recovery step removes it before starting another
    # swap. That recoverable cleanup condition is not a failed publication.
    try:
        _remove_build_path(old_public)
    except OSError:
        pass
    try:
        _remove_build_path(build_public)
    except OSError:
        pass

def _build_site_once(project: Path | str) -> dict[str, Any]:
    from .archive_io import require_portable_slug, write_file
    from .config import MENU_ITEMS_MAX, WIDGET_ITEMS_MAX, project_path, read_site_config, yes
    from .content import held_back_posts, load_pages, load_posts, public_pages, public_posts
    from .domain import require_base_url_or_empty, robots_with_forced_noindex, slugify
    from .i18n import _, pt
    from .page_render import home_content, paginate, render_archive, render_category_index_page, render_category_page, render_collection_index, render_index, render_page, render_post, render_tag_index_page, render_tag_page
    from .public_render import archive_month_pages, archive_months, render_base
    from .routing import menu_links_not_online
    from .routing import archive_url, category_index_url, category_url, output_file_for_url, post_index_url, post_url, root_for_url, search_url, structure_summary, tag_index_url, tag_url, used_categories, validate_structure_settings
    from .taxonomy import _list_categories_from_posts, _list_tags_from_posts, config_with_tag_registry, ensure_build_inputs_valid, ensure_state_files_valid_for_build, posts_in_category, posts_with_tag, public_tag_names, read_tag_registry, sync_used_tags_to_registry
    project = project_path(project)
    ensure_state_files_valid_for_build(project)
    config = read_site_config(project)
    ensure_build_inputs_valid(project, config)
    validate_structure_settings(config)
    if config.get('base_url'):
        require_base_url_or_empty(config.get('base_url'), _('Base URL'))
    for menu_key, label in (('menu', 'Header menu'), ('footer_menu', 'Footer menu'), ('widget_menu', 'Widget menu')):
        if len(config.get(menu_key) or []) > MENU_ITEMS_MAX:
            raise ValueError(_('{label} may contain at most {count} entries.').format(label=_(label), count=MENU_ITEMS_MAX))
    if len(config.get('widgets') or []) > WIDGET_ITEMS_MAX:
        raise ValueError(_('Widgets may contain at most {count} entries.').format(count=WIDGET_ITEMS_MAX))
    all_posts = load_posts(project)
    posts = public_posts(all_posts)
    all_pages = load_pages(project)
    pages = public_pages(all_pages)
    for row in read_tag_registry(project):
        require_portable_slug(row.get('slug'), _('Tag slug'))
    for category in used_categories(posts, config):
        require_portable_slug(slugify(category), _('Category'))
    sync_used_tags_to_registry(project)
    config = config_with_tag_registry(config, project)
    config['_public_tag_rows'] = _list_tags_from_posts(project, posts)
    config['_public_category_rows'] = _list_categories_from_posts(posts)
    config['_public_archive_months'] = archive_months(posts, config)
    config['_public_archive_month_pages'] = archive_month_pages(posts, config)
    config['_public_pages'] = pages
    # Left out of this build only: the settings keep them, and they return with the entry.
    left_out = menu_links_not_online(config, all_posts, all_pages)
    for menu_key, item in left_out:
        config[menu_key] = [row for row in config.get(menu_key) or [] if not (isinstance(row, dict) and str(row.get('url') or '').strip() == str(item.get('url') or '').strip())]
    warnings = route_collisions(config, posts, pages)
    if warnings:
        detail = ' '.join((str(item) for item in warnings[:5]))
        if len(warnings) > 5:
            detail += ' ' + _('Additional URL conflicts exist.')
        raise ValueError(_('Build aborted: please fix the URL conflicts in the structure first.') + (' ' + detail if detail else ''))
    final_public = project / 'public'
    public = project / '.werkstatt-build-public.tmp'
    _remove_build_path(public)
    public.mkdir(parents=True, exist_ok=True)
    try:
        copy_static(project, public, config)
        # Only the newest posts page through; an overview or a page is one start page.
        home_mode, home_entry = home_content(config, pages)
        index_pages = paginate(posts_shown_on(config, posts, 'home'), config) if home_mode == 'posts' else [posts]
        _write_paginated(public, '/', lambda n, total, items, root: render_index(project, config, posts, page_num=n, total_pages=total, page_posts=items, root=root), index_pages, config)
        if yes(config.get('post_index_enabled')) and post_index_url(config) != '/':
            collection_pages = paginate(posts, config)
            _write_paginated(public, post_index_url(config), lambda n, total, items, root: render_collection_index(project, config, posts, page_num=n, total_pages=total, page_posts=items, root=root), collection_pages, config)
        if yes(config.get('archive_enabled')):
            archive_pages = paginate(posts, config)
            _write_paginated(public, archive_url(config), lambda n, total, items, root: render_archive(project, config, posts, page_num=n, total_pages=total, page_posts=items, root=root), archive_pages, config)
        for post in posts:
            url = post_url(config, post)
            write_file(output_file_for_url(public, url), render_post(project, config, post, all_posts=posts))
        # One entry per tag identity, not per spelling: two spellings share one
        # URL, so a raw set of strings would try to build /tags/python/ twice.
        all_tags = public_tag_names(posts)
        if yes(config.get('tags_enabled')):
            write_file(output_file_for_url(public, tag_index_url(config)), render_tag_index_page(project, config, all_tags, posts, root=root_for_url(tag_index_url(config))))
            for tag in all_tags:
                tagged = posts_with_tag(posts, tag)
                tag_pages = paginate(tagged, config)
                _write_paginated(public, tag_url(config, tag), lambda n, total, items, root, tag=tag, tagged=tagged: render_tag_page(project, config, tag, tagged, posts, page_num=n, total_pages=total, page_posts=items, root=root), tag_pages, config)
        categories = used_categories(posts, config)
        if yes(config.get('category_enabled')):
            write_file(output_file_for_url(public, category_index_url(config)), render_category_index_page(project, config, categories, posts, root=root_for_url(category_index_url(config))))
            for category in categories:
                cat_posts = sorted_category_posts(config, category, posts)
                cat_pages = paginate(cat_posts, config)
                _write_paginated(public, category_url(config, category), lambda n, total, items, root, category=category, cat_posts=cat_posts: render_category_page(project, config, category, cat_posts, posts, page_num=n, total_pages=total, page_posts=items, root=root), cat_pages, config)
        for page in pages:
            write_file(output_file_for_url(public, f"/{page['slug']}/"), render_page(project, config, page, all_posts=posts, is_home=home_entry is page))
        if yes(config.get('search_enabled')):
            write_file(output_file_for_url(public, search_url(config)), render_search_page(project, config, posts, root=root_for_url(search_url(config))))
            write_file(public / SEARCH_INDEX_FILENAME, json.dumps(build_search_index(config, posts, pages), ensure_ascii=False) + '\n')
        if yes(config.get('rss_enabled')):
            write_file(public / 'feed.xml', render_feed(config, posts))
        write_file(public / 'sitemap.xml', render_sitemap(config, posts, all_tags, pages, categories))
        write_file(public / 'robots.txt', robots_txt_text(config))
        not_found_root = _not_found_root(config)
        # Own HTML is not rooted: it goes in afterwards as written, and only
        # its root-relative addresses move with the website's folder, as on
        # every page. Rooted along with the page, an "action=" in an own
        # script became an address and the script invalid (G3G-2).
        page_config = {**config, 'custom_head_html': '', 'custom_body_html': ''} if not_found_root else config
        not_found_page = _rooted_urls(render_base(project, page_config, title='404', description=pt(config, 'Not found'), content=f"""<section class="hero hero--small"><h1>{pt(config, 'Not found')}</h1><p>{pt(config, 'This page does not exist here.')}</p></section>""", root='', inline_styles=not not_found_root, page_path='/404.html', posts_for_sidebar=posts, robots=robots_with_forced_noindex(config.get('index_robots') or 'index,follow'), page_kind='404'), not_found_root)
        if not_found_root:
            from .public_render import _with_custom_html
            from .routing import relativize_public_html_urls
            not_found_page = _with_custom_html(not_found_page, {key: relativize_public_html_urls(str(config.get(key) or ''), not_found_root) for key in ('custom_head_html', 'custom_body_html')})
        write_file(public / '404.html', not_found_page)
        if yes(config.get('publish_used_media_only')):
            keep_only_used_media(public, config)
        _normalize_public_tree(public)
        _commit_public_build(project, public, final_public)
    except BaseException:
        _remove_build_path(public)
        raise
    from .config import missing_theme_name
    return {'public': str(final_public), 'count': len(posts), 'pages': len(pages), 'structure': structure_summary(config), 'warnings': warnings, 'held_back': [str(post.get('title') or post.get('slug') or '') for post in held_back_posts(all_posts)], 'menu_left_out': list(dict.fromkeys(str(item.get('label') or item.get('url') or '') for _menu_key, item in left_out)), 'theme_missing': missing_theme_name(project)}

@_synchronized
def build_site(project: Path | str) -> dict[str, Any]:
    from .archive_io import _fsync_directory, atomic_write_bytes
    from .config import project_path
    from .locking import _build_process_lock
    from .persistence import _recover_project_transactions
    from .taxonomy import ensure_state_files_valid_for_build
    project = project_path(project)
    with _build_process_lock(project):
        _recover_project_transactions(project)
        _recover_interrupted_public_swap(project)
        ensure_state_files_valid_for_build(project)
        tags_path = project / 'tags.json'
        tags_before = tags_path.read_bytes() if tags_path.exists() else None
        from .image_sizes import IMAGE_SIZES, project_image_sizes
        sizes = IMAGE_SIZES.set(project_image_sizes(project))
        try:
            return _build_site_once(project)
        except BaseException:
            if tags_before is None:
                tags_path.unlink(missing_ok=True)
                _fsync_directory(tags_path.parent)
            else:
                atomic_write_bytes(tags_path, tags_before)
            raise
        finally:
            IMAGE_SIZES.reset(sizes)
