# SPDX-License-Identifier: AGPL-3.0-only
# Werkstatt – © 2026 Jools – https://kjojo.de
# GNU AGPL v3 with additional terms under section 7, see LICENSE
"""Public-site components, widgets, and reusable presentation helpers."""

from __future__ import annotations


import datetime as _dt


import html


import re


from pathlib import Path
from typing import Any


def render_header_search(config: dict[str, Any], root: str) -> str:
    """Compact search field for the site header, when search is active.

    A plain GET form to the search page (.../suche/?q=term). It needs
    no JavaScript on the content pages; only the search page itself evaluates the
    parameter. No external services are involved.
    """
    from .config import yes
    from .i18n import pt
    from .routing import local_href, search_url
    if not yes(config.get('search_enabled')):
        return ''
    action = local_href(root, search_url(config))
    return f'''<form class="header-search" role="search" method="get" action="{action}"><input type="search" name="q" placeholder="{html.escape(pt(config, 'Search …'), quote=True)}" aria-label="{html.escape(pt(config, 'Search this website'), quote=True)}"><button type="submit">{html.escape(pt(config, 'Search'), quote=False)}</button></form>'''

def latest_update(posts: list[dict[str, Any]], config: dict[str, Any] | None=None) -> str:
    from .content import display_datetime, is_missing_date, parse_datetime
    from .i18n import public_display_date
    # Only an unreadable date stands for none; a date up to the end of 1970,
    # 1970-01-01 00:00 included, is a real one (A-05, WS-02).
    values = [p.get('modified') or p.get('date') or '' for p in posts]
    dates = [parse_datetime(value) for value in values if not is_missing_date(value)]
    if not dates:
        return ''
    newest = max(dates).isoformat(timespec='minutes')
    en = public_display_date(config or {}, newest, with_time=True)
    return en if en is not None else display_datetime(newest)

def public_date_label(config: dict[str, Any], item: dict[str, Any], *, modified: bool=False, page: bool=False) -> str:
    from .config import yes
    from .content import display_date, display_datetime
    from .i18n import public_display_date
    if page:
        time_key = 'show_page_modified_time' if modified else 'show_page_date_time'
    else:
        time_key = 'show_modified_time' if modified else 'show_date_time'
    en = public_display_date(config, item.get('modified' if modified else 'date'), with_time=yes(config.get(time_key)))
    if en is not None:
        return en
    if page:
        if modified:
            if yes(config.get('show_page_modified_time')):
                return item.get('display_modified_datetime') or display_datetime(item.get('modified') or '')
            return item.get('display_modified') or display_date(item.get('modified') or '')
        if yes(config.get('show_page_date_time')):
            return item.get('display_datetime') or display_datetime(item.get('date') or '')
        return item.get('display_date') or display_date(item.get('date') or '')
    if modified:
        if yes(config.get('show_modified_time')):
            return item.get('display_modified_datetime') or display_datetime(item.get('modified') or '')
        return item.get('display_modified') or display_date(item.get('modified') or '')
    if yes(config.get('show_date_time')):
        return item.get('display_datetime') or display_datetime(item.get('date') or '')
    return item.get('display_date') or display_date(item.get('date') or '')

def tag_link(tag: str, config: dict[str, Any], root: str='') -> str:
    from .config import yes
    from .routing import local_href, tag_url
    if not yes(config.get('tags_enabled')):
        return f'<span class="tag">{html.escape(tag_label(config, tag))}</span>'
    return f'<a class="tag" href="{local_href(root, tag_url(config, tag))}">{html.escape(tag_label(config, tag))}</a>'

def public_time_html(config: dict[str, Any], item: dict[str, Any], *, modified: bool=False, page: bool=False) -> str:
    from .domain import normalize_datetime
    raw = normalize_datetime(item.get('modified' if modified else 'date') or '')
    label = html.escape(public_date_label(config, item, modified=modified, page=page))
    return f'<time datetime="{html.escape(raw, quote=True)}">{label}</time>' if raw else label

def meta_line(config: dict[str, Any], post: dict[str, Any], *, include_tags: bool=False, root: str='') -> str:
    from .config import yes
    from .i18n import pt
    parts = []
    if yes(config.get('show_date')):
        parts.append(public_time_html(config, post, modified=False))
    if yes(config.get('show_reading_time')) and post.get('reading_time'):
        parts.append(pt(config, '{n} min read', n=int(post.get('reading_time') or 1)))
    if yes(config.get('show_category')) and post.get('category'):
        parts.append(html.escape(str(post.get('category') or '')))
    if yes(config.get('show_author_public')):
        author = post.get('author') or config.get('author') or ''
        if author:
            parts.append(html.escape(author))
    if yes(config.get('show_modified_date')):
        parts.append(pt(config, 'updated {date}', date=public_time_html(config, post, modified=True)))
    if yes(config.get('show_status')):
        parts.append(html.escape(_status_word(config, post)))
    meta = ''.join((f'<span>{p}</span>' for p in parts if p))
    return f'<div class="entry-meta">{meta}</div>' if meta else ''

def _status_word(config: dict[str, Any], item: dict[str, Any]) -> str:
    """The status for the line above a title, in the language of the website:
    an English website showed the word Werkstatt stores, "veröffentlicht", and
    a German one the "published" of an English sample (EH-5). Any other word
    is the author's own and stays."""
    from .i18n import pt
    status = str(item.get('status') or '')
    return pt(config, 'published') if status.strip().lower() in {'veröffentlicht', 'veroeffentlicht', 'published'} else status

def page_meta_line(config: dict[str, Any], page: dict[str, Any]) -> str:
    from .config import yes
    from .i18n import pt
    parts = []
    if yes(config.get('show_page_date')):
        parts.append(public_time_html(config, page, modified=False, page=True))
    if yes(config.get('show_page_modified_date')):
        parts.append(pt(config, 'updated {date}', date=public_time_html(config, page, modified=True, page=True)))
    if yes(config.get('show_status')):
        parts.append(html.escape(_status_word(config, page)))
    meta = ''.join((f'<span>{p}</span>' for p in parts if p))
    return f'<div class="entry-meta">{meta}</div>' if meta else ''

def post_tags_html(config: dict[str, Any], post: dict[str, Any], root: str) -> str:
    from .config import yes
    if not yes(config.get('show_tags')):
        return ''
    tags = ''.join((tag_link(t, config, root) for t in post.get('tags', [])))
    return f'<div class="tags">{tags}</div>' if tags else ''

def fediverse_share_html(config: dict[str, Any], post: dict[str, Any]) -> str:
    """Render the controlled Fediverse share action for post detail pages only.

    The component contains no user-supplied HTML or JavaScript. Title and URL are
    escaped as data attributes and the behavior lives in the local generated asset
    ``assets/fediverse-share.js``. If no base URL is configured, the browser fills
    the copy field from the current location at runtime.
    """
    from .config import yes
    from .i18n import pt
    from .routing import absolute_url, post_url
    if not yes(config.get('fediverse_share_enabled')):
        return ''
    title = html.escape(str(post.get('title') or ''), quote=True)
    url = html.escape(absolute_url(config, post_url(config, post)), quote=True)
    from .share_box import compact_share_html, is_compact
    if is_compact(config):
        return compact_share_html(config, title, url)
    return f'''\n    <section class="fedi-share" data-fedi-share data-title="{title}" data-url="{url}"\n      data-empty-error="{html.escape(pt(config, 'Please enter the domain of your instance.'), quote=True)}"\n      data-invalid-error="{html.escape(pt(config, 'Enter a valid public instance domain without a path.'), quote=True)}"\n      data-popup-error="{html.escape(pt(config, 'The sharing window could not be opened. Allow pop-ups for this site and try again.'), quote=True)}"\n      data-copy-error="{html.escape(pt(config, 'The URL could not be copied. Select and copy it manually.'), quote=True)}"\n      data-copied-label="{html.escape(pt(config, 'COPIED!'), quote=True)}">\n      <h2 class="fedi-share__title">{html.escape(pt(config, 'Share this article in the Fediverse'))}</h2>\n      <p class="fedi-share__description">{html.escape(pt(config, 'Enter the domain of your instance to share this article.'))}</p>\n      <form class="fedi-share__form" novalidate>\n        <div class="fedi-share__input-group">\n          <input class="fedi-share__instance" type="text" inputmode="url" autocomplete="url" autocapitalize="none" spellcheck="false"\n            aria-label="{html.escape(pt(config, 'Instance domain'), quote=True)}"\n            placeholder="{html.escape(pt(config, 'e.g. mastodon.social or lemmy.world'), quote=True)}">\n          <button class="fedi-share__go" type="submit">{html.escape(pt(config, 'GO!'))}</button>\n        </div>\n      </form>\n      <p class="fedi-share__status" role="status" aria-live="polite"></p>\n      <hr class="fedi-share__divider">\n      <div class="fedi-share__copy-section">\n        <p class="fedi-share__subtext">{html.escape(pt(config, 'Alternatively, copy this URL and share it manually:'))}</p>\n        <div class="fedi-share__input-group">\n          <input class="fedi-share__link" type="url" readonly aria-label="{html.escape(pt(config, 'Article URL'), quote=True)}" value="{url}">\n          <button class="fedi-share__copy" type="button">{html.escape(pt(config, 'COPY'))}</button>\n        </div>\n      </div>\n      <p class="fedi-share__privacy"><strong>{html.escape(pt(config, 'Privacy:'))}</strong> {html.escape(pt(config, 'No third-party scripts and no tracking. During detection, your browser connects directly to the Fediverse instance you entered.'))}</p>\n    </section>\n    '''

def fediverse_share_js(compact: bool=False) -> str:
    """Local, dependency-free behavior for the controlled Fediverse share box;
    the compact box (FK-1) adds opening its field and the link to copy by hand."""
    if compact:
        from .share_box import compact_share_js
        return compact_share_js(fediverse_share_js())
    return "(function(){\n  'use strict';\n  function normalizeInstance(raw){\n    raw = String(raw || '').trim();\n    if(!raw) return {error:'empty'};\n    if(!/^(?:[a-z][a-z0-9+.-]*:\\/\\/)?[^\\/\\\\?#:%@]+\\/?$/i.test(raw)) return {error:'invalid'};\n    if(!/^[a-z][a-z0-9+.-]*:\\/\\//i.test(raw)) raw = 'https://' + raw;\n    var parsed;\n    try { parsed = new URL(raw); } catch(_err) { return {error:'invalid'}; }\n    if(parsed.protocol !== 'https:' || parsed.username || parsed.password || parsed.port || parsed.search || parsed.hash) return {error:'invalid'};\n    if(parsed.pathname && parsed.pathname !== '/') return {error:'invalid'};\n    var host = String(parsed.hostname || '').toLowerCase().replace(/\\.$/, '');\n    if(!host || host === 'localhost' || host.endsWith('.localhost') || host.endsWith('.local') || host.endsWith('.internal')) return {error:'invalid'};\n    if(/^\\d{1,3}(?:\\.\\d{1,3}){3}$/.test(host) || host.indexOf(':') !== -1 || host.indexOf('.') === -1) return {error:'invalid'};\n    var labels = host.split('.');\n    if(labels.length < 2) return {error:'invalid'};\n    for(var i=0;i<labels.length;i++){\n      if(!/^[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?$/.test(labels[i])) return {error:'invalid'};\n    }\n    return {host:host, origin:'https://' + host};\n  }\n  function timeoutSignal(ms){\n    var controller = new AbortController();\n    var timer = setTimeout(function(){ controller.abort(); }, ms);\n    return {signal:controller.signal, clear:function(){ clearTimeout(timer); }};\n  }\n  async function detectSoftware(origin, host){\n    var wait = timeoutSignal(3500);\n    try {\n      var pointerResponse = await fetch(origin + '/.well-known/nodeinfo', {signal:wait.signal, mode:'cors', credentials:'omit', cache:'no-store', referrerPolicy:'no-referrer'});\n      if(!pointerResponse.ok) throw new Error('nodeinfo-pointer');\n      if(pointerResponse.url && new URL(pointerResponse.url).origin !== origin) throw new Error('nodeinfo-pointer-origin');\n      var pointer = await pointerResponse.json();\n      var links = Array.isArray(pointer && pointer.links) ? pointer.links : [];\n      var href = '';\n      for(var i=0;i<links.length;i++){\n        if(links[i] && typeof links[i].href === 'string' && /nodeinfo/i.test(String(links[i].rel || ''))){ href = links[i].href; break; }\n      }\n      if(!href && links[0] && typeof links[0].href === 'string') href = links[0].href;\n      var infoUrl = new URL(href, origin);\n      if(infoUrl.protocol !== 'https:' || infoUrl.username || infoUrl.password || infoUrl.origin !== origin || infoUrl.hostname.toLowerCase() !== host) throw new Error('nodeinfo-origin');\n      var infoResponse = await fetch(infoUrl.href, {signal:wait.signal, mode:'cors', credentials:'omit', cache:'no-store', referrerPolicy:'no-referrer'});\n      if(!infoResponse.ok) throw new Error('nodeinfo-document');\n      if(infoResponse.url && new URL(infoResponse.url).origin !== origin) throw new Error('nodeinfo-document-origin');\n      var info = await infoResponse.json();\n      return String(info && info.software && info.software.name || 'mastodon').toLowerCase();\n    } catch(_err) {\n      return 'mastodon';\n    } finally {\n      wait.clear();\n    }\n  }\n  function shareUrl(origin, software, title, url){\n    var eTitle = encodeURIComponent(title);\n    var eUrl = encodeURIComponent(url);\n    var combined = encodeURIComponent((title ? title + ' ' : '') + url);\n    if(software.indexOf('friendica') !== -1) return origin + '/compose?title=' + eTitle + '&body=' + combined;\n    if(software.indexOf('hubzilla') !== -1) return origin + '/item?body=' + combined;\n    if(software.indexOf('lemmy') !== -1) return origin + '/create_post?url=' + eUrl + '&title=' + eTitle;\n    if(software.indexOf('diaspora') !== -1) return origin + '/bookmarklet?url=' + eUrl + '&title=' + eTitle;\n    return origin + '/share?text=' + combined;\n  }\n  function currentArticleUrl(box){\n    var configured = String(box.dataset.url || '').trim();\n    if(configured) return configured;\n    var here = new URL(window.location.href);\n    here.hash = '';\n    return here.href;\n  }\n  function navigatePopup(popup, url){\n    try {\n      var link = popup.document.createElement('a');\n      link.href = url;\n      link.target = '_self';\n      link.rel = 'noopener noreferrer';\n      popup.document.body.appendChild(link);\n      link.click();\n    } catch(_err) {\n      popup.location.replace(url);\n    }\n  }\n  async function copyText(value, field){\n    if(navigator.clipboard && typeof navigator.clipboard.writeText === 'function'){\n      await navigator.clipboard.writeText(value);\n      return;\n    }\n    field.focus();\n    field.select();\n    field.setSelectionRange(0, value.length);\n    if(!document.execCommand || !document.execCommand('copy')) throw new Error('copy');\n  }\n  function initBox(box){\n    var form = box.querySelector('.fedi-share__form');\n    var instance = box.querySelector('.fedi-share__instance');\n    var go = box.querySelector('.fedi-share__go');\n    var copy = box.querySelector('.fedi-share__copy');\n    var link = box.querySelector('.fedi-share__link');\n    var status = box.querySelector('.fedi-share__status');\n    if(!form || !instance || !go || !copy || !link || !status) return;\n    var articleUrl = currentArticleUrl(box);\n    link.value = articleUrl;\n    var originalGo = go.textContent;\n    var originalCopy = copy.textContent;\n    function message(text, error){\n      status.textContent = text || '';\n      status.classList.toggle('is-error', !!error);\n    }\n    form.addEventListener('submit', async function(ev){\n      ev.preventDefault();\n      message('', false);\n      var normalized = normalizeInstance(instance.value);\n      if(normalized.error){\n        message(normalized.error === 'empty' ? box.dataset.emptyError : box.dataset.invalidError, true);\n        instance.focus();\n        return;\n      }\n      var popup = window.open('about:blank', '_blank');\n      if(!popup){ message(box.dataset.popupError, true); return; }\n      try { popup.opener = null; } catch(_err) {}\n      go.disabled = true;\n      go.textContent = '…';\n      try {\n        var software = await detectSoftware(normalized.origin, normalized.host);\n        navigatePopup(popup, shareUrl(normalized.origin, software, String(box.dataset.title || ''), articleUrl));\n      } catch(_err) {\n        try { popup.close(); } catch(_closeErr) {}\n        message(box.dataset.popupError, true);\n      } finally {\n        go.disabled = false;\n        go.textContent = originalGo;\n      }\n    });\n    copy.addEventListener('click', async function(){\n      message('', false);\n      try {\n        await copyText(articleUrl, link);\n        copy.textContent = box.dataset.copiedLabel || originalCopy;\n        setTimeout(function(){ copy.textContent = originalCopy; }, 2000);\n      } catch(_err) {\n        message(box.dataset.copyError, true);\n        link.focus();\n        link.select();\n      }\n    });\n  }\n  function init(){ document.querySelectorAll('[data-fedi-share]').forEach(initBox); }\n  if(document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init); else init();\n})();\n"

def featured_image_html(config: dict[str, Any], item: dict[str, Any], root: str, *, context: str='post') -> str:
    from .routing import local_href, post_url
    image = str(item.get('featured_image') or '').strip()
    if not image:
        return ''
    # The alt text of the preview image describes this picture as long as no
    # other preview image is set, as the editor says (HB-9).
    preview = str(item.get('image') or '').strip()
    alt_text = str(item.get('image_alt') or '').strip() if preview in {'', image} else ''
    alt = html.escape(alt_text or str(item.get('title') or ''), quote=True)
    src = local_href(root, image)
    if context == 'entry':
        return f'<a class="entry-image" href="{local_href(root, post_url(config, item))}"><img src="{src}" alt="{alt}" loading="lazy"></a>'
    # The picture above the post keeps its place while loading like the ones in the text (FT-11).
    from .image_sizes import size_attributes
    return f'<figure class="featured-image"><img src="{src}" alt="{alt}"{size_attributes(html.escape(image, quote=True))}>{featured_caption_html(item, config)}</figure>'

def featured_caption_html(item: dict[str, Any], config: dict[str, Any] | None=None) -> str:
    """The caption under the featured image (FB-1): one line of Markdown with
    links, italic and bold, a picture in it only its alt text; '' without one."""
    from .markdown import inline_markdown
    caption = ' '.join(str(item.get('featured_image_caption') or '').split())
    return f'<figcaption>{inline_markdown(caption, config, images=False)}</figcaption>' if caption else ''

# A link as Markdown writes it, an address in angle brackets or with one pair of parentheses and a title included;
# a bracket with a backslash before or in it is no link here, as it was none.
_FOOTER_LINK_RE = re.compile('(?<!\\\\)!?\\[[^\\]\\n\\\\]{1,300}\\]\\((?:<[^<>\\n]{1,1000}>|(?:[^()\\s]|\\([^()\\s]{0,1000}\\)){1,1000})(?:[ \\t]+"[^"\\n]{0,300}")?\\)')

def footer_text_html(text: str, config: dict[str, Any] | None=None) -> str:
    """The footer text (WF-5): plain text, and a link written as in Markdown,
    [text](address). Nothing else of Markdown is read - a text without such a
    link comes out as it always did - and a link is what the posts allow:
    no address that runs a script, and a picture is only its alt text."""
    from .markdown import inline_markdown
    parts, at = [], 0
    for found in _FOOTER_LINK_RE.finditer(text):
        parts.extend((html.escape(text[at:found.start()]), inline_markdown(found.group(0), config, images=False)))
        at = found.end()
    return ''.join(parts) + html.escape(text[at:])

def post_entry(post: dict[str, Any], config: dict[str, Any], root: str='', featured: bool=False, position: int=1) -> str:
    from .config import yes
    from .routing import local_href, post_url
    href = local_href(root, post_url(config, post))
    image_html = featured_image_html(config, post, root, context='entry') if yes(config.get('show_featured_image_list')) else ''
    classes = ['entry', 'entry--even' if position % 2 == 0 else 'entry--odd']
    if featured:
        classes.append('entry--featured')
    if image_html:
        classes.append('entry--has-image')
    cls = ' '.join(classes)
    return f'''\n    <article class="{cls}">\n      {image_html}\n      {meta_line(config, post)}\n      <h2><a href="{href}">{html.escape(post['title'])}</a></h2>\n      <p>{html.escape(post.get('summary') or '')}</p>\n      {post_tags_html(config, post, root)}\n    </article>\n    '''

def archive_month_parts(config: dict[str, Any], d: '_dt.date') -> tuple[str, str]:
    """(Label, anchor) of an archive month in the website language."""
    from .i18n import _MONTHS_EN, public_lang
    anchor = f'archiv-{d.year:04d}-{d.month:02d}'
    if public_lang(config) == 'en':
        return (f'{_MONTHS_EN[d.month - 1]} {d.year}', anchor)
    return (f'{d.month:02d}.{d.year}', anchor)

def archive_months(posts: list[dict[str, Any]], config: dict[str, Any] | None=None) -> list[tuple[str, int, str]]:
    from .content import is_missing_date, parse_date
    config = config or {}
    counts: dict[tuple[int, int], int] = {}
    for p in posts:
        if is_missing_date(p.get('date')):
            continue
        d = parse_date(p.get('date') or '')
        counts[d.year, d.month] = counts.get((d.year, d.month), 0) + 1
    result: list[tuple[str, int, str]] = []
    for year, month in sorted(counts, reverse=True):
        label, anchor = archive_month_parts(config, _dt.date(year, month, 1))
        result.append((label, counts[year, month], anchor))
    return result

def archive_month_pages(posts: list[dict[str, Any]], config: dict[str, Any] | None=None) -> dict[str, int]:
    """The archive page each month first appears on, by its anchor (W-08).

    The archive is split into pages like every listing, so a month further
    back stands on a later page; linking every month to the first page led to
    a page without that month."""
    from .content import is_missing_date, parse_date
    from .page_render import paginate
    config = config or {}
    pages: dict[str, int] = {}
    for number, page_posts in enumerate(paginate(posts, config), start=1):
        for post in page_posts:
            if not is_missing_date(post.get('date')):
                pages.setdefault(archive_month_parts(config, parse_date(post.get('date') or ''))[1], number)
    return pages

def _widget_title_for_public(config: dict[str, Any], typ: str, raw_title: Any) -> str:
    """Emit default widget titles in the website language.

    Widget titles are generally project content and are not translated blindly.
    The bundled default titles from the German and English first install
    are however not real user texts; they follow the chosen website language,
    so that a later language switch produces no mixed language in the public build.
    """
    from .defaults import WIDGET_DEFAULT_TITLES_DE, WIDGET_DEFAULT_TITLES_EN
    from .i18n import pt
    raw = str(raw_title or '').strip()
    de = WIDGET_DEFAULT_TITLES_DE.get(typ, typ)
    en = WIDGET_DEFAULT_TITLES_EN.get(typ, de)
    if not raw or raw in {de, en}:
        # The key has to be the text defaults.py actually ships, or the catalog
        # is asked for a string this widget never uses.
        return pt(config, en)
    return raw

def _widget_text_for_public(config: dict[str, Any], typ: str, raw_text: Any, fallback: str='') -> str:
    from .defaults import WIDGET_DEFAULT_TEXT_DE, WIDGET_DEFAULT_TEXT_EN
    from .i18n import pt
    raw = str(raw_text or fallback or '').strip()
    de = WIDGET_DEFAULT_TEXT_DE.get(typ, '')
    en = WIDGET_DEFAULT_TEXT_EN.get(typ, '')
    if raw and raw in {de, en}:
        return pt(config, en)
    return raw

def _last_updated_label_for_public(config: dict[str, Any]) -> str:
    from .i18n import pt
    raw = str(config.get('last_updated_text') or '').strip()
    if not raw or raw in {'Letztes Update:', 'Last update:', 'Last updated:'}:
        return pt(config, 'Last updated:')
    return raw

def render_widgets(config: dict[str, Any], posts: list[dict[str, Any]], root: str, project: Path | str) -> str:
    from .config import _clean_widgets, yes
    from .i18n import pt
    from .markdown import markdown_to_html, sanitize_widget_html
    from .page_render import page_rel_url
    from .routing import archive_url, category_url, feed_url, local_href, post_url, render_menu, tag_url
    from .taxonomy import list_categories, list_tags
    if not yes(config.get('sidebar_enabled')):
        return ''
    widgets_html = []
    if yes(config.get('tags_enabled')):
        tag_source = config.get('_public_tag_rows') if '_public_tag_rows' in config else list_tags(project, public_only=True)
        tag_registry = [t for t in tag_source if int(t.get('count') or 0) > 0]
    else:
        tag_registry = []
    if yes(config.get('category_enabled')):
        category_source = config.get('_public_category_rows') if '_public_category_rows' in config else list_categories(project, public_only=True)
        category_rows = [row for row in category_source if int(row.get('count') or 0) > 0]
    else:
        category_rows = []
    for widget in _clean_widgets(config.get('widgets')):
        if widget.get('enabled') != 'yes':
            continue
        typ = widget.get('type') or 'text'
        title = html.escape(_widget_title_for_public(config, typ, widget.get('title') or ''))
        try:
            count = int(widget.get('count') or 5)
        except Exception:
            count = 5
        count = max(1, count)
        body = ''
        if typ == 'latest':
            items = posts[:count]
            if items:
                body = '<ul>' + ''.join((f'''<li><a href="{local_href(root, post_url(config, p))}">{html.escape(p['title'])}</a></li>''' for p in items)) + '</ul>'
        elif typ == 'tags' and yes(config.get('tags_enabled')):
            items = most_used(tag_registry, count)
            if items:
                body = '<div class="tags tags--widget">' + ''.join((f'''<a class="tag" href="{local_href(root, tag_url(config, t['name']))}">{html.escape(tag_label(config, t['name']))} <span>{t.get('count', 0)}</span></a>''' for t in items)) + '</div>'
        elif typ == 'categories' and yes(config.get('category_enabled')):
            items = most_used(category_rows, count)
            if items:
                body = '<ul>' + ''.join((f'''<li><a href="{local_href(root, category_url(config, row['name']))}">{html.escape(row['name'])} <span>{row.get('count', 0)}</span></a></li>''' for row in items)) + '</ul>'
        elif typ == 'archive' and yes(config.get('archive_enabled')):
            archive_source = config.get('_public_archive_months') if '_public_archive_months' in config else archive_months(posts, config)
            months = archive_source[:count]
            if months:
                month_pages = config.get('_public_archive_month_pages') if '_public_archive_month_pages' in config else archive_month_pages(posts, config)

                def month_href(anchor: str) -> str:
                    return local_href(root, page_rel_url(archive_url(config), month_pages.get(anchor, 1), config))
                body = '<ul>' + ''.join((f'<li><a href="{month_href(anchor)}#{anchor}">{html.escape(label)} <span>{n}</span></a></li>' if month_href(anchor) != '#' else f'<li>{html.escape(label)} <span>{n}</span></li>' for label, n, anchor in months)) + '</ul>'
        elif typ == 'about':
            about_text = _widget_text_for_public(config, 'about', widget.get('text'), str(config.get('subtitle') or ''))
            if about_text:
                body = markdown_to_html(about_text, config)
        elif typ == 'rss' and yes(config.get('rss_enabled')):
            body = f'''<p><a href="{local_href(root, feed_url(config))}">{pt(config, 'Subscribe to the RSS feed')}</a></p>'''
        elif typ == 'last_updated':
            value = latest_update(posts, config)
            if value:
                body = f'<p>{html.escape(_last_updated_label_for_public(config))} {html.escape(value)}</p>'
        elif typ == 'menu':
            menu_html = render_menu(config, root, widget.get('menu_key') or 'widget', project=project)
            if menu_html:
                body = '<nav class="widget-menu">' + menu_html + '</nav>'
        elif typ == 'text':
            text_value = _widget_text_for_public(config, 'text', widget.get('text'))
            if text_value:
                body = markdown_to_html(text_value, config)
        elif typ == 'html':
            html_value = sanitize_widget_html(widget.get('text') or '', strict=False)
            if html_value:
                body = html_value
        if body:
            position = len(widgets_html) + 1
            parity = 'widget--even' if position % 2 == 0 else 'widget--odd'
            widgets_html.append(f'<section class="widget {parity}"><h2>{title}</h2>{body}</section>')
    if yes(config.get('show_last_updated')) and config.get('last_updated_position') == 'sidebar':
        # F-10: the offered position "sidebar" used to switch the note off.
        value = latest_update(posts, config)
        if value:
            parity = 'widget--even' if (len(widgets_html) + 1) % 2 == 0 else 'widget--odd'
            # Set like the "last update" widget; the class last-updated is the start page's large note.
            widgets_html.append(f'<section class="widget {parity} widget--last-updated"><p>{html.escape(_last_updated_label_for_public(config))} {html.escape(value)}</p></section>')
    if not widgets_html:
        return ''
    return f'''<aside class="site-sidebar" aria-label="{html.escape(pt(config, 'Sidebar'), quote=True)}">''' + '\n'.join(widgets_html) + '</aside>'

# How much of an image is read to find its size; a JPEG may carry large
# metadata before the frame that names it.
IMAGE_SIZE_READ_MAX = 512 * 1024

def _image_size_from_bytes(data: bytes) -> tuple[int, int] | None:
    """Width and height from the start of a PNG, GIF, JPEG or WebP file."""
    if data.startswith(b'\x89PNG\r\n\x1a\n') and len(data) >= 24 and data[12:16] == b'IHDR':
        return int.from_bytes(data[16:20], 'big'), int.from_bytes(data[20:24], 'big')
    if data.startswith((b'GIF87a', b'GIF89a')) and len(data) >= 10:
        return int.from_bytes(data[6:8], 'little'), int.from_bytes(data[8:10], 'little')
    if data[:4] == b'RIFF' and data[8:12] == b'WEBP' and len(data) >= 30:
        chunk = data[12:16]
        if chunk == b'VP8 ' and data[23:26] == b'\x9d\x01\x2a':
            return int.from_bytes(data[26:28], 'little') & 0x3FFF, int.from_bytes(data[28:30], 'little') & 0x3FFF
        if chunk == b'VP8L' and data[20:21] == b'\x2f':
            bits = int.from_bytes(data[21:25], 'little')
            return (bits & 0x3FFF) + 1, ((bits >> 14) & 0x3FFF) + 1
        if chunk == b'VP8X':
            return int.from_bytes(data[24:27], 'little') + 1, int.from_bytes(data[27:30], 'little') + 1
        return None
    if data.startswith(b'\xff\xd8'):
        pos = 2
        while pos + 9 <= len(data):
            if data[pos] != 0xFF:
                return None
            marker = data[pos + 1]
            if marker in (0xD8, 0x01) or 0xD0 <= marker <= 0xD7 or marker == 0xFF:
                pos += 1 if marker == 0xFF else 2
                continue
            length = int.from_bytes(data[pos + 2:pos + 4], 'big')
            if 0xC0 <= marker <= 0xCF and marker not in (0xC4, 0xC8, 0xCC):
                return int.from_bytes(data[pos + 7:pos + 9], 'big'), int.from_bytes(data[pos + 5:pos + 7], 'big')
            if length < 2:
                return None
            pos += 2 + length
    return None

def image_dimensions(project: Path | str, url: str) -> tuple[int, int] | None:
    """Size of an image of the project named by its address (/images/…)."""
    from urllib.parse import unquote
    from .archive_io import open_contained_file
    from .config import project_path
    address = str(url or '').split('#', 1)[0].split('?', 1)[0]
    if not address.startswith('/images/'):
        return None
    try:
        handle = open_contained_file(project_path(project), Path('static', unquote(address).lstrip('/')))
        if handle is None:
            return None
        with handle:
            size = _image_size_from_bytes(handle.read(IMAGE_SIZE_READ_MAX))
    except (OSError, ValueError):
        return None
    return size if size and size[0] > 0 and size[1] > 0 else None

def most_used(rows: list[dict[str, Any]], count: int) -> list[dict[str, Any]]:
    """The count most used tags or categories of a widget, in their own
    alphabetical order. Taking the first ones of the alphabet left out the
    tags a website uses most; equally used ones keep the alphabet."""
    if len(rows) <= count:
        return list(rows)
    ranked = sorted(range(len(rows)), key=lambda index: -int(rows[index].get('count') or 0))
    keep = set(ranked[:max(0, count)])
    return [row for index, row in enumerate(rows) if index in keep]

def site_label(config: dict[str, Any], key: str, default: str, **values: Any) -> str:
    """A fixed text of the website, or the website's own wording of it.

    The label_* settings replace the texts of the list pages, e.g.
    "Category: {name}" by "Topic: {name}". {name} and {n} are replaced by
    the name and the number; the rest stays as written."""
    from .i18n import pt
    own = str(config.get(key) or '').strip()
    if not own:
        return pt(config, default, **values)
    for name, value in values.items():
        own = own.replace('{' + name + '}', str(value))
    return own

def tag_label(config: dict[str, Any], name: Any) -> str:
    """A tag as the website shows it: with the prefix of the settings, "#" unless changed."""
    return str(config.get('tag_prefix', '#') or '') + str(name)

def page_kind_attrs(page_kind: str, page_marks: dict[str, str] | None=None) -> str:
    """The kind of page on <body>, for the website's own CSS.

    data-page names the kind (home, post, page, category, tag, archive,
    categories, tags, posts, search, 404); data-category, data-tag and
    data-slug name the address part of the category, tag or entry, as in
    body[data-page="category"][data-category="linux"]."""
    if not page_kind:
        return ''
    attrs = [f' data-page="{html.escape(page_kind, quote=True)}"']
    for name, value in (page_marks or {}).items():
        if str(value or '').strip():
            attrs.append(f' data-{name}="{html.escape(str(value), quote=True)}"')
    return ''.join(attrs)

def render_base(project: Path | str, config: dict[str, Any], *, title: str, description: str, content: str, root: str, page_path: str='/', image: str='', page_type: str='website', inline_assets: bool=False, inline_styles: bool=False, posts_for_sidebar: list[dict[str, Any]] | None=None, robots: str='', googlebot_robots: str='', googlebot_news_robots: str='', bing_robots: str='', seo_title: str='', canonical: str='', date: str='', modified: str='', custom_css_override: str | None=None, author: str='', image_alt: str='', page_kind: str='', page_marks: dict[str, str] | None=None, title_as_written: bool=False) -> str:
    from .config import yes
    from .defaults import DEFAULT_SITE
    from .domain import resolve_bing_robots, resolve_robots, resolve_specific_robots
    from .i18n import pt, public_site_title
    from .routing import feed_url, local_href, page_titles, relativize_public_html_urls, render_brand_html, render_menu, render_meta_tags
    from .theme_styles import custom_css, render_template, settings_css, theme_css
    site_title = public_site_title(config)
    page_title = page_titles(config, title, seo_title, title_as_written)[0]
    subtitle = str(config.get('subtitle') or '') if config.get('show_subtitle') != 'no' else ''
    posts_for_sidebar = posts_for_sidebar if posts_for_sidebar is not None else []
    sidebar = render_widgets(config, posts_for_sidebar, root, project)
    sidebar_position = str(config.get('sidebar_position') or 'right')
    main_class = 'layout'
    if sidebar:
        main_class += ' has-sidebar sidebar-' + html.escape(sidebar_position, quote=True)
        if config.get('sidebar_mobile') == 'hide':
            main_class += ' sidebar-mobile-hide'
    # The preview image of the entry, or the website's; its alt text goes with it.
    preview_image = str(image or config.get('social_image') or '').strip()
    preview_alt = str((image_alt if str(image or '').strip() else config.get('social_image_alt')) or '').strip()
    preview_size = image_dimensions(project, preview_image) if preview_image else None
    # Previews run without the website's scripts, so they show no switch.
    toggle = not inline_assets and not inline_styles and color_toggle_available(config, project)
    # Without an author the line names the website; a bare year says nothing.
    owner = str(config.get('author') or '').strip() or str(config.get('title') or '').strip()
    # The line can be switched off or written by hand, {year} and {name} filled in (JP-4).
    own_line = str(config.get('copyright_text') or '').strip().replace('{year}', str(_dt.date.today().year)).replace('{name}', owner)
    footer_parts = [] if str(config.get('copyright_enabled') or 'yes') == 'no' else [f'<span>{html.escape(own_line)}</span>'] if own_line else [f"<span>© {_dt.date.today().year} {html.escape(owner)}</span>"] if owner else []
    if config.get('footer_text'):
        footer_parts.append(f"<span>{footer_text_html(str(config.get('footer_text') or ''), config)}</span>")
    if yes(config.get('footer_menu_enabled')):
        footer_menu_html = render_menu(config, root, 'footer')
        if footer_menu_html:
            footer_parts.append(f'''<nav class="footer-menu" aria-label="{html.escape(pt(config, 'Footer menu'), quote=True)}">{footer_menu_html}</nav>''')
    # Without a sidebar the note chosen for the sidebar falls back to the footer instead of vanishing (F-10).
    if yes(config.get('show_last_updated')) and (config.get('last_updated_position') == 'footer' or (config.get('last_updated_position') == 'sidebar' and not sidebar)):
        upd = latest_update(posts_for_sidebar, config)
        if upd:
            footer_parts.append(f"<span>{html.escape(pt(config, 'Last updated:') if str(config.get('last_updated_text') or 'Letztes Update:').strip() == 'Letztes Update:' else str(config.get('last_updated_text')))} {html.escape(upd)}</span>")
    ctx = {'lang': html.escape(str(config.get('language') or 'de'), quote=True), 'color_mode': html.escape(str(config.get('color_mode') or 'auto'), quote=True), 'page_title': html.escape(page_title, quote=False), 'meta_tags': render_meta_tags(config, title=title, description=description, page_path=page_path, image=image, page_type=page_type, title_as_written=title_as_written, robots=resolve_robots(config, robots), googlebot_robots=resolve_specific_robots(config, 'index_googlebot_robots', googlebot_robots), googlebot_news_robots=resolve_specific_robots(config, 'index_googlebot_news_robots', googlebot_news_robots), bing_robots=resolve_bing_robots(config, bing_robots), seo_title=seo_title, canonical_override=canonical, date=date, modified=modified, author=author, image_alt=preview_alt, image_size=preview_size) + (f'''\n  <link rel="icon" href="{local_href(root, str(config.get('favicon') or ''))}">''' if str(config.get('favicon') or '').strip() else f'''\n  <link rel="icon" href="{root}assets/{DEFAULT_FAVICON_NAME}" type="image/png">'''), 'rss_link': f'<link rel="alternate" type="application/rss+xml" title="RSS" href="{local_href(root, feed_url(config))}">' if yes(config.get('rss_enabled')) else '', 'root': root, 'home_href': local_href(root, '/'), 'brand_html': render_brand_html(config, root), 'site_title': html.escape(site_title, quote=False), 'site_subtitle': html.escape(subtitle, quote=False), 'site_subtitle_class': 'is-hidden' if not subtitle else '', 'nav_html': render_menu(config, root, 'header', project), 'search_html': render_header_search(config, root) if str(config.get('search_header_position') or 'header') == 'header' else '', 'search_bar_html': '<div class="search-bar"><div class="wrap">' + render_header_search(config, root) + '</div></div>' if str(config.get('search_header_position') or 'header') == 'below' and render_header_search(config, root) else '', 'skip_label': html.escape(pt(config, 'Skip to content'), quote=False), 'nav_aria': html.escape(pt(config, 'Main navigation'), quote=True), 'footer_menu_aria': html.escape(pt(config, 'Footer menu'), quote=True), 'sidebar_aria': html.escape(pt(config, 'Sidebar'), quote=True), 'header_class': 'header--' + html.escape(str(config.get('header_style') or 'split'), quote=True), 'footer_class': 'footer--' + html.escape(str(config.get('footer_align') or 'split'), quote=True), 'footer_inner': '\n      '.join(footer_parts), 'main_class': main_class, 'content': content, 'sidebar': sidebar, 'body_attrs': f'''data-image-lightbox="{html.escape(str(config.get('image_lightbox') or 'yes'), quote=True)}" data-theme="{html.escape(str(config.get('theme') or DEFAULT_SITE['theme']), quote=True)}"''' + page_kind_attrs(page_kind, page_marks), 'back_to_top_markup': '' if inline_assets else back_to_top_markup(config), 'menu_toggle_html': '' if inline_assets else menu_toggle_markup(config), 'menu_toggle_script': '' if inline_assets or str(config.get('mobile_menu') or 'open') != 'button' else back_to_top_script(f'{root}assets/menu.js'), 'back_to_top_script': '' if inline_assets or not yes(config.get('back_to_top_enabled')) else back_to_top_script(f'{root}assets/back-to-top.js'), 'lightbox_markup': lightbox_markup(config), 'color_toggle_html': color_toggle_markup(config) if toggle else '', 'color_toggle_script': f'<script src="{html.escape(root, quote=True)}assets/color-mode.js"></script>' if toggle else '', 'lightbox_script': lightbox_script() if inline_assets else lightbox_script(f'{root}assets/lightbox.js')}
    rendered = render_template(project, 'base.html', ctx)
    if inline_assets or inline_styles:
        # inline_styles embeds only the stylesheets, for a published page whose
        # address is unknown (404.html); scripts stay files, the website allows
        # no inline script.
        rendered = rendered.replace(f'<link rel="stylesheet" href="{root}assets/theme.css">', f'<style>\n{_inline_style_safe(theme_css(project, config))}\n</style>')
        rendered = rendered.replace(f'<link rel="stylesheet" href="{root}assets/settings.css">', f'<style>\n{_inline_style_safe(settings_css(config, project))}\n</style>')
        preview_custom_css = custom_css(project) if custom_css_override is None else custom_css_override
        rendered = rendered.replace(f'<link rel="stylesheet" href="{root}assets/custom.css">', f'<style>\n{_inline_style_safe(preview_custom_css)}\n</style>')
    if inline_assets:
        rendered = re.sub('<link rel="alternate" type="application/rss\\+xml"[^>]+>', '', rendered)
    # Before the addresses are adjusted: /images/a.png works here as it does in a post.
    # The preview shows it too: its frame runs no script and loads nothing from outside.
    return relativize_public_html_urls(_with_custom_html(rendered, config), root)

# Without an icon of its own the website shows the Werkstatt icon (TH-5): a
# browser asks for an icon anyway, and an answer beats a 404 in the host's log.
DEFAULT_FAVICON_NAME = 'werkstatt-favicon.png'

def default_favicon_source(project: Path | str) -> Path:
    from .config import project_path
    return project_path(project) / 'werkstatt-ui' / DEFAULT_FAVICON_NAME

def _with_custom_html(rendered: str, config: dict[str, Any]) -> str:
    """Own code as written, before </head> and before </body> of a page."""
    head = str(config.get('custom_head_html') or '').strip()
    body = str(config.get('custom_body_html') or '').strip()
    if head:
        rendered = rendered.replace('</head>', f'{head}\n</head>', 1)
    if body:
        at = rendered.rfind('</body>')
        rendered = f'{rendered[:at]}{body}\n{rendered[at:]}'
    return rendered

def _inline_style_safe(css: str) -> str:
    """Make CSS safe before it is embedded into a <style> element.

    When embedding (preview), the CSS content must not end the <style> element
    prematurely. A `</style>` in the own CSS - e.g. from an imported project with
    a malicious `static/custom.css` - would otherwise break out of the style context and
    execute script in the same origin as the Werkstatt UI (stored XSS via
    import). Standard CSS never contains a `<`; we replace every `<` with the
    valid CSS hex escape sequence `\\3c `. The HTML parser then sees no
    closing tag anymore, while legitimate CSS keeps working unchanged (even `content:"<"`
    stays correct via the escape).
    """
    return str(css or '').replace('<', '\\3c ')

def lightbox_markup(config: dict[str, Any] | None=None) -> str:
    from .i18n import pt
    config = config or {}
    return f'''<div id="wsLightbox" class="ws-lightbox" hidden aria-hidden="true" role="dialog" aria-modal="true" aria-label="{html.escape(pt(config, 'Image preview'), quote=True)}" aria-describedby="wsLightboxCaption"><div class="ws-lightbox__inner"><button type="button" class="ws-lightbox__close" aria-label="{html.escape(pt(config, 'Close image'), quote=True)}">×</button><div class="ws-lightbox__media-wrap"><img class="ws-lightbox__img" alt=""></div><div id="wsLightboxCaption" class="ws-lightbox__caption"></div></div></div>'''

def lightbox_js() -> str:
    """Local lightbox script for public builds.

    The finished website loads it from ``assets/lightbox.js``. Only the
    self-contained Werkstatt preview embeds the same checked content.
    """
    return "(function(){\n  function init(){\n    var overlay = document.getElementById('wsLightbox');\n    if(!overlay) return;\n    var image = overlay.querySelector('.ws-lightbox__img');\n    var caption = overlay.querySelector('.ws-lightbox__caption');\n    var closeBtn = overlay.querySelector('.ws-lightbox__close');\n    var globalMode = document.body.getAttribute('data-image-lightbox') || 'yes';\n    var previousFocus = null;\n    function close(){\n      overlay.hidden = true;\n      overlay.setAttribute('aria-hidden', 'true');\n      document.body.classList.remove('ws-lightbox-open');\n      image.removeAttribute('src');\n      image.alt = '';\n      caption.textContent = '';\n      if(previousFocus && previousFocus.isConnected && typeof previousFocus.focus === 'function') previousFocus.focus();\n      previousFocus = null;\n    }\n    function open(link){\n      previousFocus = link;\n      image.src = link.getAttribute('href');\n      image.alt = (link.querySelector('img') || {}).alt || '';\n      caption.textContent = link.dataset.caption || image.alt || '';\n      overlay.hidden = false;\n      overlay.setAttribute('aria-hidden', 'false');\n      document.body.classList.add('ws-lightbox-open');\n      closeBtn.focus();\n    }\n    document.addEventListener('click', function(ev){\n      var link = ev.target.closest('a.image-zoom-link');\n      if(!link) return;\n      var mode = link.getAttribute('data-lightbox') || 'auto';\n      var enable = mode === 'yes' || (mode !== 'no' && globalMode !== 'no');\n      if(!enable) return;\n      ev.preventDefault();\n      open(link);\n    });\n    overlay.addEventListener('click', function(ev){ if(ev.target === overlay) close(); });\n    closeBtn.addEventListener('click', close);\n    document.addEventListener('keydown', function(ev){\n      if(overlay.hidden) return;\n      if(ev.key === 'Escape'){ ev.preventDefault(); close(); return; }\n      if(ev.key === 'Tab'){ ev.preventDefault(); closeBtn.focus(); }\n    });\n  }\n  if(document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init); else init();\n})();"

def lightbox_script(src: str='') -> str:
    if src:
        return f'<script src="{html.escape(src, quote=True)}" defer></script>'
    return '<script>\n' + lightbox_js() + '\n</script>'

def color_toggle_available(config: dict[str, Any], project: Path | str | None=None) -> bool:
    """Whether the website offers its visitors the light/dark switch.

    Own colors are the same in both modes, and a theme that is always dark
    has no light mode: there the switch would change nothing."""
    from .config import yes
    from .theme_styles import _theme_palette_info
    if not yes(config.get('color_toggle_enabled')) or yes(config.get('custom_palette')):
        return False
    info = _theme_palette_info(project, str(config.get('theme') or ''))
    return not (info and info.get('always_dark'))

# Drawn for Werkstatt on a grid of 24: a circle with another cut out of it, and a circle with eight rays.
COLOR_TOGGLE_SIGNS = (('moon', '<path d="M19.36 14.54A8.5 8.5 0 1 1 9.46 4.64A7.2 7.2 0 0 0 19.36 14.54Z"/>'),
                      ('sun', '<circle cx="12" cy="12" r="3.7"/><path d="M18.7 12L21.3 12M16.74 16.74L18.58 18.58M12 18.7L12 21.3M7.26 16.74L5.42 18.58M5.3 12L2.7 12M7.26 7.26L5.42 5.42M12 5.3L12 2.7M16.74 7.26L18.58 5.42"/>'))

def color_toggle_markup(config: dict[str, Any]) -> str:
    """The switch in the header. It stays hidden until its script runs, so a
    browser without JavaScript shows no button that does nothing.

    It shows a sign and no words: a moon while the page is light, a sun while
    it is dark - the mode a click leads to. The words "Dark mode" stood there
    whichever mode was on (HB-48). They stay the name a screen reader says
    with the state of the switch; the hint names what a click does."""
    from .i18n import pt
    name, to_dark, to_light = (html.escape(pt(config, text), quote=True) for text in ('Dark mode', 'Switch to dark mode', 'Switch to light mode'))
    signs = ''.join((f'<svg class="color-toggle__icon color-toggle__icon--{sign}" viewBox="0 0 24 24" width="20" height="20" aria-hidden="true" focusable="false">{drawn}</svg>' for sign, drawn in COLOR_TOGGLE_SIGNS))
    return f'<button type="button" class="color-toggle" data-color-toggle aria-pressed="false" aria-label="{name}" data-to-dark="{to_dark}" data-to-light="{to_light}" hidden>{signs}</button>'

def color_toggle_js() -> str:
    """Loaded in <head> without defer: a stored choice is applied before the
    page is drawn, so it does not flash in the other mode first."""
    return """(function () {
  'use strict';
  var KEY = 'werkstatt-color-mode';
  var root = document.documentElement;
  var stored = null;
  try { stored = window.localStorage.getItem(KEY); } catch (e) {}
  if (stored === 'light' || stored === 'dark') root.setAttribute('data-color-mode', stored);
  function current() {
    var mode = root.getAttribute('data-color-mode');
    if (mode === 'light' || mode === 'dark') return mode;
    return window.matchMedia && window.matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light';
  }
  function bind() {
    var button = document.querySelector('[data-color-toggle]');
    if (!button) return;
    var show = function () {
      var dark = current() === 'dark';
      button.setAttribute('aria-pressed', dark ? 'true' : 'false');
      button.title = button.getAttribute(dark ? 'data-to-light' : 'data-to-dark') || '';
    };
    button.hidden = false;
    show();
    var device = window.matchMedia ? window.matchMedia('(prefers-color-scheme: dark)') : null;
    if (device && device.addEventListener) device.addEventListener('change', show);
    button.addEventListener('click', function () {
      var next = current() === 'dark' ? 'light' : 'dark';
      root.setAttribute('data-color-mode', next);
      try { window.localStorage.setItem(KEY, next); } catch (e) {}
      show();
    });
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', bind);
  else bind();
})();
"""

def menu_toggle_markup(config: dict[str, Any]) -> str:
    """The menu button of narrow screens (WF-4), when chosen under Design.
    It stays hidden until its script shows it: without JavaScript the menu
    stays open as before. The minimal header keeps what its theme shows of
    it, without a button."""
    if str(config.get('mobile_menu') or 'open') != 'button' or str(config.get('header_style') or '') == 'minimal':
        return ''
    label = html.escape(site_label(config, 'label_menu_button', 'Menu'), quote=False)
    return f'<button class="menu-toggle" type="button" hidden aria-expanded="false" aria-controls="wsHeaderActions"><span class="menu-toggle__icon" aria-hidden="true"></span><span class="menu-toggle__label">{label}</span></button>'

def menu_toggle_js() -> str:
    return ("(function(){\n  function init(){\n    var button = document.querySelector('.menu-toggle');\n    var header = document.querySelector('.site-header');\n"
            "    var panel = document.getElementById('wsHeaderActions');\n    if(!button || !header || !panel) return;\n"
            "    var narrow = window.matchMedia ? window.matchMedia('(max-width: 820px)') : null;\n"
            "    document.documentElement.classList.add('has-menu-toggle');\n    button.hidden = false;\n"
            "    function set(open, focus){\n      header.classList.toggle('is-menu-open', open);\n      button.setAttribute('aria-expanded', open ? 'true' : 'false');\n      if(!open && focus) button.focus();\n    }\n"
            "    button.addEventListener('click', function(){ set(button.getAttribute('aria-expanded') !== 'true', false); });\n"
            "    document.addEventListener('keydown', function(ev){ if(ev.key === 'Escape' && button.getAttribute('aria-expanded') === 'true') set(false, true); });\n"
            "    panel.addEventListener('click', function(ev){ if(ev.target && ev.target.closest && ev.target.closest('a')) set(false, false); });\n"
            "    function wide(){ if(narrow && !narrow.matches) set(false, false); }\n"
            "    if(narrow && narrow.addEventListener) narrow.addEventListener('change', wide); else if(narrow && narrow.addListener) narrow.addListener(wide);\n"
            "  }\n  if(document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init); else init();\n})();")

def back_to_top_markup(config: dict[str, Any]) -> str:
    from .config import yes
    from .i18n import pt
    if not yes(config.get('back_to_top_enabled')):
        return ''
    label = html.escape(pt(config, 'Back to top'), quote=True)
    text = html.escape(pt(config, 'Back to top'), quote=False)
    return f'<button class="back-to-top" type="button" hidden aria-label="{label}" title="{label}"><span class="back-to-top__icon" aria-hidden="true">↑</span><span class="back-to-top__label">{text}</span></button>'

def back_to_top_js() -> str:
    return "(function(){\n  function init(){\n    var button = document.querySelector('.back-to-top');\n    if(!button) return;\n    var brand = document.querySelector('.brand');\n    var ticking = false;\n    function update(){\n      var visible = window.scrollY > Math.max(360, window.innerHeight * 0.55);\n      button.hidden = !visible;\n      button.setAttribute('aria-hidden', visible ? 'false' : 'true');\n      ticking = false;\n    }\n    function schedule(){\n      if(ticking) return;\n      ticking = true;\n      window.requestAnimationFrame(update);\n    }\n    button.addEventListener('click', function(){\n      var reduce = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;\n      window.scrollTo({top: 0, left: 0, behavior: reduce ? 'auto' : 'smooth'});\n      if(brand && typeof brand.focus === 'function') brand.focus({preventScroll:true});\n    });\n    window.addEventListener('scroll', schedule, {passive:true});\n    window.addEventListener('resize', schedule);\n    update();\n  }\n  if(document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init); else init();\n})();"

def back_to_top_script(src: str) -> str:
    return f'<script src="{html.escape(src, quote=True)}" defer></script>' if src else ''
