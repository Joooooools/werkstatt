# SPDX-License-Identifier: AGPL-3.0-only
# Werkstatt – © 2026 Jools – https://kjojo.de
# GNU AGPL v3 with additional terms under section 7, see LICENSE
"""Public pages, previews, pagination, and collection rendering."""

from __future__ import annotations


import html
import re


from pathlib import Path
from typing import Any


from .defaults import DEFAULT_SITE

def paginate(items: list[dict[str, Any]], config: dict[str, Any]) -> list[list[dict[str, Any]]]:
    from .config import yes
    if not yes(config.get('pagination_enabled')):
        return [items]
    try:
        per = max(1, min(99, int(config.get('posts_per_page') or 10)))
    except Exception:
        per = 10
    return [items[i:i + per] for i in range(0, len(items), per)] or [[]]

def page_rel_url(base: str, page_num: int, config: dict[str, Any] | None=None) -> str:
    from .routing import pagination_slug
    base = base if base.endswith('/') else base + '/'
    if page_num <= 1:
        return base
    return base + f'{pagination_slug(config or {})}/{page_num}/'

def pagination_nav(root: str, base: str, current: int, total: int, config: dict[str, Any] | None=None) -> str:
    from .i18n import pt
    from .routing import local_href
    config = config or {}
    if total <= 1:
        return ''
    links = []
    if current > 1:
        links.append(f'''<a href="{local_href(root, page_rel_url(base, current - 1, config))}">{pt(config, 'Newer')}</a>''')
    for i in range(1, total + 1):
        if i == current:
            links.append(f'<span aria-current="page">{i}</span>')
        else:
            links.append(f'<a href="{local_href(root, page_rel_url(base, i, config))}">{i}</a>')
    if current < total:
        links.append(f'''<a href="{local_href(root, page_rel_url(base, current + 1, config))}">{pt(config, 'Older')}</a>''')
    return '<nav class="pagination" aria-label="' + html.escape(pt(config, 'Pagination'), quote=True) + '">' + ''.join(links) + '</nav>'

def empty_public(message: str) -> str:
    return f'<p class="empty-public">{html.escape(str(message))}</p>'

def paged_title(config: dict[str, Any], title: str, page_num: int) -> str:
    """The title of a list page; from page 2 on it names the page, so that
    the pages of one list do not share one title."""
    from .i18n import pt
    return title if page_num <= 1 else title + ' – ' + pt(config, 'Page {n}', n=page_num)

def list_layout(config: dict[str, Any]) -> str:
    """The layout of the post lists other than the start page: category, tag,
    archive and post index pages. "same" follows the start page."""
    chosen = str(config.get('list_layout') or 'same')
    return str(config.get('layout') or 'list') if chosen == 'same' else chosen

def render_entries(posts: list[dict[str, Any]], config: dict[str, Any], root: str, layout: str | None=None) -> str:
    """A list of posts; layout defaults to the start page layout."""
    from .public_render import post_entry
    layout = str(config.get('layout') or 'list') if layout is None else layout
    if layout == 'magazine' and posts:
        rows = [post_entry(post, config, root, featured=index == 1, position=index) for index, post in enumerate(posts, start=1)]
        return '<div class="entry-list entry-list--magazine">' + ''.join(rows) + '</div>'
    cls = 'entry-list entry-list--compact' if layout == 'compact' else 'entry-list'
    return f'<div class="{cls}">' + '\n'.join((post_entry(post, config, root, position=index) for index, post in enumerate(posts, start=1))) + '</div>'

def plain_text_paragraphs(text: Any) -> str:
    """Plain text with its own line breaks and blank-line paragraphs (F-05).

    The start page text is a multi-line field of plain text: every line is
    escaped, nothing is read as Markdown or HTML. A line break stays a break,
    an empty line between paragraphs stays one empty line. It remains one
    paragraph: the themes place it as one block beside the heading, and a
    second paragraph would fall out of that grid.
    """
    paragraphs = [part.strip('\n') for part in re.split(r'\n[ \t]*\n', str(text or '').replace('\r\n', '\n').replace('\r', '\n')) if part.strip()]
    return '<p>' + '<br><br>'.join('<br>'.join(html.escape(line) for line in part.split('\n')) for part in paragraphs) + '</p>'

def home_content(config: dict[str, Any], pages: list[dict[str, Any]]) -> tuple[str, dict[str, Any] | None]:
    """What the start page shows: 'posts' (the newest posts, the default),
    'categories' (the category overview, only with category pages) or 'page'
    with the chosen public page. Whatever cannot be shown falls back to the posts."""
    from .config import yes
    mode = str(config.get('home_content') or 'posts')
    if mode == 'categories' and yes(config.get('category_enabled')):
        return ('categories', None)
    if mode == 'page':
        slug = str(config.get('home_page') or '').strip()
        page = next((entry for entry in pages if slug and entry.get('slug') == slug), None)
        if page:
            return ('page', page)
    return ('posts', None)

def render_index(project: Path | str, config: dict[str, Any], posts: list[dict[str, Any]], *, page_num: int=1, total_pages: int=1, page_posts: list[dict[str, Any]] | None=None, root: str='', inline_assets: bool=False, custom_css_override: str | None=None) -> str:
    from .config import yes
    from .i18n import pt, public_site_title
    from .content import load_pages, public_pages
    from .public_render import latest_update, render_base, site_label
    from .routing import used_categories
    page_posts = page_posts if page_posts is not None else posts
    pages = config['_public_pages'] if '_public_pages' in config else public_pages(load_pages(project))
    mode, home_page = home_content(config, pages)
    entries = render_entries(page_posts, config, root) if page_posts else empty_public(pt(config, 'No public posts yet.'))
    intro = ''
    if yes(config.get('intro_enabled')) and page_num == 1:
        title = config.get('intro_title') or public_site_title(config)
        text = config.get('intro_text') or ''
        intro = f'<section class="hero"><h1>{html.escape(str(title))}</h1>{plain_text_paragraphs(text)}</section>'
    elif page_num > 1:
        heading = pt(config, 'Latest posts') + ' – ' + pt(config, 'Page {n}', n=page_num)
        intro = f'<section class="hero hero--small"><h1>{html.escape(heading)}</h1></section>'
    update = ''
    if yes(config.get('show_last_updated')) and config.get('last_updated_position') == 'home':
        upd = latest_update(posts, config)
        if upd:
            update = f"""<p class="last-updated">{html.escape(pt(config, 'Last updated:') if str(config.get('last_updated_text') or 'Letztes Update:').strip() == 'Letztes Update:' else str(config.get('last_updated_text')))} {html.escape(upd)}</p>"""
    content = f"""\n    {intro}\n    {update}\n    <section class="section-block">\n      <h2>{pt(config, 'Latest posts')}</h2>\n      {entries}\n      {pagination_nav(root, '/', page_num, total_pages, config)}\n    </section>\n    """
    description = str(config.get('meta_description') or config.get('subtitle') or '')
    image = image_alt = ''
    # The start page showing a page is that page at /: it takes the page's
    # search engine settings along (HT-02). Without an own canonical address
    # of the page, / names itself.
    seo: dict[str, str] = {}
    if mode == 'categories':
        categories = used_categories(posts, config)
        heading = html.escape(site_label(config, 'label_categories', 'Categories'))
        content = f"""\n    {intro}\n    {update}\n    <section class="section-block home-categories">\n      <h2>{heading}</h2>\n      {render_term_list(category_rows(config, categories, posts), root, config, heading='h3')}\n    </section>\n    """
    elif mode == 'page':
        # The page is the start page: its title is the heading, so the intro
        # section with a heading of its own stays away.
        content = f'\n    {update}\n    {page_article_html(config, home_page)}\n    '
        description = str(home_page.get('meta_description') or home_page.get('summary') or description)
        image, image_alt = str(home_page.get('image') or ''), str(home_page.get('image_alt') or '')
        seo = {key: str(home_page.get(key) or '') for key in ('seo_title', 'robots', 'googlebot_robots', 'googlebot_news_robots', 'bing_robots', 'canonical')}
        seo['robots'] = seo['robots'] or 'index,follow'
    page_title = public_site_title(config) if page_num == 1 else pt(config, 'Latest posts') + ' – ' + pt(config, 'Page {n}', n=page_num)
    # An SEO title of the start page of one's own (ZF-8): the title was always the website name,
    # with no field for another one. It stands as written, its further pages name their number;
    # the SEO title of a page shown as the start page goes first.
    own_title = str(config.get('home_seo_title') or '').strip()
    as_written = bool(own_title) and not seo.get('seo_title')
    if as_written:
        page_title = paged_title(config, own_title, page_num)
    return render_base(project, config, title=page_title, description=description, content=content, root=root, page_path=page_rel_url('/', page_num, config), image=image, image_alt=image_alt, inline_assets=inline_assets, posts_for_sidebar=posts, custom_css_override=custom_css_override, page_kind='home', page_marks={'home': mode}, title_as_written=as_written, **seo)

def render_collection_index(project: Path | str, config: dict[str, Any], posts: list[dict[str, Any]], *, page_num: int=1, total_pages: int=1, page_posts: list[dict[str, Any]] | None=None, root: str='', inline_assets: bool=False) -> str:
    from .i18n import pt
    from .public_render import render_base
    from .routing import post_index_url
    page_posts = page_posts if page_posts is not None else posts
    body = render_entries(page_posts, config, root, list_layout(config)) if page_posts else empty_public(pt(config, 'No public entries yet.'))
    title = str(config.get('post_section_title') or pt(config, 'Posts'))
    desc = str(config.get('post_section_description') or pt(config, 'All public entries.'))
    base = post_index_url(config)
    content = f'<section class="hero hero--small"><h1>{html.escape(title)}</h1><p>{html.escape(desc)}</p></section>{body}{pagination_nav(root, base, page_num, total_pages, config)}'
    return render_base(project, config, title=paged_title(config, title, page_num), description=desc, content=content, root=root, page_path=page_rel_url(base, page_num, config), inline_assets=inline_assets, posts_for_sidebar=posts, page_kind='posts')

def render_archive(project: Path | str, config: dict[str, Any], posts: list[dict[str, Any]], *, page_num: int=1, total_pages: int=1, page_posts: list[dict[str, Any]] | None=None, root: str='') -> str:
    from .content import is_missing_date, parse_date
    from .i18n import pt
    from .public_render import archive_month_parts, render_base
    from .routing import archive_url
    page_posts = page_posts if page_posts is not None else posts
    if page_posts:
        month_order: list[tuple[str, str]] = []
        buckets: dict[str, list[dict[str, Any]]] = {}
        for p in page_posts:
            if not is_missing_date(p.get('date')):
                label, anchor = archive_month_parts(config, parse_date(p.get('date') or ''))
            else:
                label, anchor = (pt(config, 'No date'), 'archiv')
            if label not in buckets:
                buckets[label] = []
                month_order.append((label, anchor))
            buckets[label].append(p)
        rows = '\n'.join((f'<section class="archive-month"><h2 class="archive-month-heading" id="{html.escape(anchor, quote=True)}">{html.escape(label)}</h2>' + render_entries(buckets[label], config, root, list_layout(config)) + '</section>' for label, anchor in month_order))
    else:
        rows = empty_public(pt(config, 'No posts yet.'))
    base = archive_url(config)
    content = f"""<section class="hero hero--small"><h1>{pt(config, 'Archive')}</h1></section>{rows}{pagination_nav(root, base, page_num, total_pages, config)}"""
    return render_base(project, config, title=paged_title(config, pt(config, 'Archive'), page_num), description='', content=content, root=root, page_path=page_rel_url(base, page_num, config), posts_for_sidebar=posts, page_kind='archive')

def count_label(n: int, config: dict[str, Any] | None=None) -> str:
    from .public_render import site_label
    cfg = config or {}
    return site_label(cfg, 'label_count_one', '1 post', n=n) if n == 1 else site_label(cfg, 'label_count', '{n} posts', n=n)

def render_term_list(rows: list[dict[str, Any]], root: str, config: dict[str, Any] | None=None, heading: str='h2') -> str:
    """The cards of a tag or category overview; heading names the level of their titles."""
    from .i18n import pt
    config = config or {}
    if not rows:
        return empty_public(pt(config, 'No entries yet.'))
    items = []
    for row in rows:
        desc = ' · ' + html.escape(str(row.get('description') or '')) if row.get('description') else ''
        items.append(f'''<article class="entry term-entry"><{heading}><a href="{html.escape(root + str(row.get('url') or '').lstrip('/'))}">{html.escape(str(row.get('label') or ''))}</a></{heading}><p>{html.escape(str(row.get('count_text') or ''))}{desc}</p></article>''')
    return '<div class="entry-list term-index">' + '\n'.join(items) + '</div>'

def render_term_index(title: str, description: str, rows: list[dict[str, Any]], root: str, config: dict[str, Any] | None=None) -> str:
    body = render_term_list(rows, root, config)
    subtitle = f'<p>{html.escape(description)}</p>' if str(description or '').strip() else ''
    return f'<section class="hero hero--small"><h1>{html.escape(title)}</h1>{subtitle}</section><section class="section-block">{body}</section>'

def render_tag_index_page(project: Path | str, config: dict[str, Any], tags: list[str], posts: list[dict[str, Any]], *, root: str='') -> str:
    from .i18n import pt
    from .public_render import render_base, site_label, tag_label
    from .routing import tag_index_url, tag_url
    from .domain import alphabet_key
    from .taxonomy import list_tags, posts_by_tag, taxonomy_name_key
    tag_source = config.get('_public_tag_rows') if '_public_tag_rows' in config else list_tags(project)
    registry = {taxonomy_name_key(t['name']): t for t in tag_source}
    rows: list[dict[str, Any]] = []
    tagged = posts_by_tag(posts)
    for tag in sorted(tags, key=alphabet_key):
        info = registry.get(taxonomy_name_key(tag), {})
        count = len(tagged.get(taxonomy_name_key(tag), []))
        rows.append({'label': tag_label(config, info.get('name') or tag), 'url': tag_url(config, tag), 'count_text': count_label(count, config), 'description': info.get('description') or ''})
    title = site_label(config, 'label_tags', 'Tags')
    content = render_term_index(title, '', rows, root, config)
    return render_base(project, config, title=title, description='', content=content, root=root, page_path=tag_index_url(config), posts_for_sidebar=posts, robots=str(config.get('tag_robots') or ''), page_kind='tags')

def category_description(config: dict[str, Any], category: Any) -> str:
    from .taxonomy import taxonomy_name_key
    table = config.get('category_descriptions') if isinstance(config, dict) else None
    return str(table.get(taxonomy_name_key(category)) or '') if isinstance(table, dict) else ''

def category_rows(config: dict[str, Any], categories: list[str], posts: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """The cards of the category overview: name, number of posts, description."""
    from .routing import category_url
    from .taxonomy import posts_in_category
    return [{'label': category, 'url': category_url(config, category), 'count_text': count_label(len(posts_in_category(posts, category)), config), 'description': category_description(config, category)} for category in categories]

def render_category_index_page(project: Path | str, config: dict[str, Any], categories: list[str], posts: list[dict[str, Any]], *, root: str='') -> str:
    from .i18n import pt
    from .public_render import render_base, site_label
    from .routing import category_index_url, category_url
    from .taxonomy import posts_in_category
    rows = category_rows(config, categories, posts)
    title = site_label(config, 'label_categories', 'Categories')
    content = render_term_index(title, '', rows, root, config)
    return render_base(project, config, title=title, description='', content=content, root=root, page_path=category_index_url(config), posts_for_sidebar=posts, robots=str(config.get('category_robots') or ''), page_kind='categories')

def render_tag_page(project: Path | str, config: dict[str, Any], tag: str, posts: list[dict[str, Any]], all_posts: list[dict[str, Any]], *, page_num: int=1, total_pages: int=1, page_posts: list[dict[str, Any]] | None=None, root: str='') -> str:
    from .i18n import pt
    from .public_render import render_base, site_label, tag_label
    from .routing import tag_url
    from .taxonomy import list_tags, taxonomy_name_key
    tag_source = config.get('_public_tag_rows') if '_public_tag_rows' in config else list_tags(project)
    tag_info = {taxonomy_name_key(t['name']): t for t in tag_source}.get(taxonomy_name_key(tag), {})
    description = str(tag_info.get('description') or '').strip()
    page_posts = page_posts if page_posts is not None else posts
    rows = render_entries(page_posts, config, root, list_layout(config))
    base = tag_url(config, tag)
    subtitle = f'<p>{html.escape(description)}</p>' if description else ''
    content = f"""<section class="hero hero--small"><h1>{html.escape(tag_label(config, tag_info.get('name') or tag))}</h1>{subtitle}</section>{rows}{pagination_nav(root, base, page_num, total_pages, config)}"""
    return render_base(project, config, title=paged_title(config, site_label(config, 'label_tag', 'Tag: {name}', name=tag_info.get('name') or tag), page_num), description=description, content=content, root=root, page_path=page_rel_url(base, page_num, config), posts_for_sidebar=all_posts, robots=str(config.get('tag_robots') or ''), page_kind='tag', page_marks={'tag': base.rstrip('/').rsplit('/', 1)[-1]})

def post_end_html(config: dict[str, Any], post: dict[str, Any], posts: list[dict[str, Any]], root: str) -> str:
    """Where to read on at the end of a post (FD-1), as chosen under Design:
    the previous (older) and next (newer) post, and/or more posts with a tag
    or the category of this one, those with more tags in common first. Only
    the public posts of the website take part; nothing is shown by default."""
    from .i18n import pt
    from .public_render import site_label
    from .routing import local_href, post_url
    from .taxonomy import taxonomy_name_key
    choice = str(config.get('post_end') or 'none')
    if choice not in {'neighbours', 'related', 'both'} or not posts:
        return ''
    slug = str(post.get('slug') or '')
    others = [item for item in posts if str(item.get('slug') or '') != slug]
    if len(others) == len(posts):
        return ''
    parts: list[str] = []
    if choice in {'neighbours', 'both'}:
        ordered = sorted(posts, key=lambda item: str(item.get('date') or ''), reverse=True)
        place = next(index for index, item in enumerate(ordered) if str(item.get('slug') or '') == slug)
        links = []
        for kind, neighbour, key, default in (('previous', ordered[place + 1] if place + 1 < len(ordered) else None, 'label_previous_post', 'Previous post'),
                                              ('next', ordered[place - 1] if place > 0 else None, 'label_next_post', 'Next post')):
            if neighbour is not None:
                links.append(f'<a class="post-end__{kind}" rel="{"prev" if kind == "previous" else "next"}" href="{local_href(root, post_url(config, neighbour))}"><span class="post-end__label">{html.escape(site_label(config, key, default))}</span> <span class="post-end__title">{html.escape(str(neighbour.get("title") or ""))}</span></a>')
        if links:
            parts.append('<div class="post-end__neighbours">' + ''.join(links) + '</div>')
    if choice in {'related', 'both'}:
        tags = {taxonomy_name_key(tag) for tag in post.get('tags') or []} - {''}
        category = taxonomy_name_key(post.get('category') or '')
        scored = []
        for item in others:
            shared = len(tags & ({taxonomy_name_key(tag) for tag in item.get('tags') or []} - {''}))
            score = shared * 2 + (1 if category and taxonomy_name_key(item.get('category') or '') == category else 0)
            if score:
                scored.append((score, str(item.get('date') or ''), item))
        scored.sort(key=lambda row: (row[0], row[1]), reverse=True)
        count = int(config.get('related_count') or 3) if str(config.get('related_count') or '').isdecimal() else 3
        related = [item for _score, _date, item in scored[:max(1, min(10, count))]]
        if related:
            rows = ''.join(f'<li><a href="{local_href(root, post_url(config, item))}">{html.escape(str(item.get("title") or ""))}</a></li>' for item in related)
            parts.append(f'<div class="post-end__related"><h2 class="post-end__heading">{html.escape(site_label(config, "label_related_posts", "More posts"))}</h2><ul>{rows}</ul></div>')
    return f'<nav class="post-end" aria-label="{html.escape(pt(config, "Read on"), quote=True)}">' + ''.join(parts) + '</nav>' if parts else ''

def render_post(project: Path | str, config: dict[str, Any], post: dict[str, Any], inline_assets: bool=False, all_posts: list[dict[str, Any]] | None=None) -> str:
    from .config import yes
    from .domain import slugify
    from .markdown import markdown_to_html
    from .public_render import featured_image_html, fediverse_share_html, fediverse_share_js, meta_line, post_tags_html, render_base
    from .routing import post_url, root_for_url
    body = markdown_to_html(post.get('body') or '', config)
    root = root_for_url(post_url(config, post))
    featured = featured_image_html(config, post, root, context='post') if yes(config.get('show_featured_image_post')) else ''
    social_image = post.get('image') or post.get('featured_image') or ''
    share_box = fediverse_share_html(config, post)
    if yes(config.get('fediverse_share_enabled')):
        if inline_assets:
            share_script = '<script>\n' + fediverse_share_js(config.get('fediverse_share_style') == 'compact').replace('</script', '<\\/script') + '\n</script>'
        else:
            share_script = f'<script src="{html.escape(root, quote=True)}assets/fediverse-share.js" defer></script>'
    else:
        share_script = ''
    content = f'''\n    <article class="article">\n      {meta_line(config, post)}\n      <h1>{html.escape(post.get('title') or '')}</h1>\n      {(f"""<p class="summary">{html.escape(post.get('summary') or '')}</p>""" if yes(config.get('show_post_summary_detail')) and (post.get('summary') or '') else '')}\n      {featured}\n      {post_tags_html(config, post, root)}\n      <hr>\n      {body}\n      {share_box}\n      {post_end_html(config, post, all_posts or [], root)}\n    </article>\n    {share_script}\n    '''
    return render_base(project, config, title=post.get('title') or 'Beitrag', description=post.get('meta_description') or post.get('summary') or '', content=content, root=root, page_path=post_url(config, post), image=social_image, image_alt=post.get('image_alt') or '', page_type='article', inline_assets=inline_assets, posts_for_sidebar=all_posts or [], robots=post.get('robots') or 'index,follow', googlebot_robots=post.get('googlebot_robots') or '', googlebot_news_robots=post.get('googlebot_news_robots') or '', bing_robots=post.get('bing_robots') or '', seo_title=post.get('seo_title') or '', canonical=post.get('canonical') or '', date=post.get('date') or '', modified=post.get('modified') or '', author=str(post.get('author') or ''), page_kind='post', page_marks={'slug': str(post.get('slug') or ''), 'category': slugify(post.get('category') or '') if str(post.get('category') or '').strip() else ''})

def _require_preview_texts(data: Any, keys: list[str]) -> dict[str, Any]:
    """The preview takes the editor's fields as text; anything else is a
    refusal with a reason, not an internal error (FS-01). Tags may also be a
    list, as the editor sends them."""
    from .domain import require_mapping
    from .i18n import _
    data = require_mapping(data, _('Preview data'))
    for key in keys:
        value = data.get(key)
        if value is None or isinstance(value, str) or (key == 'tags' and isinstance(value, list)):
            continue
        raise ValueError(_('{label} must be a text.').format(label=_('Preview field {name}').format(name=key)))
    return data

def render_post_preview(project: Path | str, config: dict[str, Any], data: dict[str, Any]) -> str:
    from .content import display_date, display_timestamp, parse_tags, reading_minutes
    from .domain import normalize_datetime, now_timestamp, slugify
    from .taxonomy import config_with_tag_registry
    data = _require_preview_texts(data, ['author', 'bing_robots', 'body', 'canonical', 'category', 'date', 'featured_image', 'featured_image_caption', 'googlebot_news_robots', 'googlebot_robots', 'image', 'image_alt', 'meta_description', 'modified', 'robots', 'seo_title', 'slug', 'status', 'summary', 'tags', 'title'])
    config = config_with_tag_registry(config, project)
    try:
        wpm = int(config.get('reading_wpm') or 200)
    except Exception:
        wpm = 200
    raw_date = data.get('date') or now_timestamp()
    date = normalize_datetime(raw_date)
    raw_modified = data.get('modified') or now_timestamp()
    modified = normalize_datetime(raw_modified)
    post = {'title': data.get('title') or 'Vorschau', 'date': date, 'modified': modified, 'display_date': display_date(date), 'display_datetime': display_timestamp(raw_date), 'display_modified': display_date(modified), 'display_modified_datetime': display_timestamp(raw_modified), 'category': data.get('category') or '', 'tags': parse_tags(data.get('tags') or ''), 'status': data.get('status') or 'entwurf', 'summary': data.get('summary') or '', 'featured_image': data.get('featured_image') or '', 'featured_image_caption': data.get('featured_image_caption') or '', 'image': data.get('image') or '', 'image_alt': data.get('image_alt') or '', 'slug': slugify(data.get('slug') or data.get('title') or 'vorschau'), 'body': data.get('body') or '', 'seo_title': data.get('seo_title') or '', 'meta_description': data.get('meta_description') or '', 'canonical': data.get('canonical') or '', 'robots': data.get('robots') or 'index,follow', 'googlebot_robots': data.get('googlebot_robots') or '', 'googlebot_news_robots': data.get('googlebot_news_robots') or '', 'bing_robots': data.get('bing_robots') or '', 'author': data.get('author') or '', 'reading_time': reading_minutes(data.get('body') or '', wpm)}
    return render_post(project, config, post, inline_assets=True, all_posts=[])

def render_category_page(project: Path | str, config: dict[str, Any], category: str, category_posts: list[dict[str, Any]], all_posts: list[dict[str, Any]], *, page_num: int=1, total_pages: int=1, page_posts: list[dict[str, Any]] | None=None, root: str='', inline_assets: bool=False) -> str:
    from .i18n import pt
    from .domain import slugify
    from .public_render import render_base, site_label
    from .routing import category_url
    page_posts = page_posts if page_posts is not None else category_posts
    description = category_description(config, category)
    intro = f'<p class="category-description">{html.escape(description)}</p>' if description else ''
    content = f"""<section class="section-block">\n      <h1>{html.escape(site_label(config, 'label_category', 'Category: {name}', name=category))}</h1>{intro}\n      {render_entries(page_posts, config, root, list_layout(config))}\n      {pagination_nav(root, category_url(config, category), page_num, total_pages, config)}\n    </section>"""
    return render_base(project, config, title=paged_title(config, site_label(config, 'label_category', 'Category: {name}', name=category), page_num), description=description, content=content, root=root, page_path=page_rel_url(category_url(config, category), page_num, config), inline_assets=inline_assets, posts_for_sidebar=all_posts, robots=str(config.get('category_robots') or ''), page_kind='category', page_marks={'category': slugify(category)})

def page_article_html(config: dict[str, Any], page: dict[str, Any]) -> str:
    """The article of a page, on its own address or on the start page."""
    from .config import yes
    from .markdown import markdown_to_html
    from .public_render import page_meta_line
    body = markdown_to_html(page.get('body') or '', config)
    return f'''\n    <article class="article page-article">\n      {page_meta_line(config, page)}\n      <h1>{html.escape(page.get('title') or '')}</h1>\n      {(f"""<p class="summary">{html.escape(page.get('summary') or '')}</p>""" if yes(config.get('show_page_summary_detail')) and (page.get('summary') or '') else '')}\n      <hr>\n      {body}\n    </article>\n    '''

def render_page(project: Path | str, config: dict[str, Any], page: dict[str, Any], inline_assets: bool=False, all_posts: list[dict[str, Any]] | None=None, is_home: bool=False) -> str:
    """A page; the page shown on the start page names the start page as its canonical address."""
    from .public_render import render_base
    from .routing import absolute_url
    content = page_article_html(config, page)
    return render_base(project, config, title=page.get('title') or 'Seite', description=page.get('meta_description') or page.get('summary') or '', content=content, root='../', page_path=f"/{page.get('slug')}/", image=page.get('image') or '', image_alt=page.get('image_alt') or '', page_type='website', inline_assets=inline_assets, posts_for_sidebar=all_posts or [], robots=page.get('robots') or 'index,follow', googlebot_robots=page.get('googlebot_robots') or '', googlebot_news_robots=page.get('googlebot_news_robots') or '', bing_robots=page.get('bing_robots') or '', seo_title=page.get('seo_title') or '', canonical=page.get('canonical') or (absolute_url(config, '/') if is_home else ''), date=page.get('date') or '', modified=page.get('modified') or '', page_kind='page', page_marks={'slug': str(page.get('slug') or '')})
DESIGN_PREVIEW_KEYS = set(DEFAULT_SITE)

def design_preview_config(project: Path | str, overrides: dict[str, Any] | None=None) -> dict[str, Any]:
    """Merge unsaved Studio controls into a validated, non-persistent site config.

    The Design panel sends the same public settings that would be persisted by
    ``write_site_config``.  This function deliberately applies them only in memory,
    so the preview can show unsaved layout, menu, widget and metadata changes without
    touching ``site.json``.
    """
    from .config import CUSTOM_HTML_MAX, _available_theme_name, _clean_hex_color, _clean_menu, _clean_widgets, _string, _yes_no_string, clean_category_descriptions, clean_category_flags, clean_category_sort, project_path, read_site_config
    from .content import STRUCTURE_PATH_DEFAULTS
    from .defaults import ALLOWED, DEFAULT_SITE
    from .domain import require_base_url_or_empty, require_public_asset_url_or_empty
    from .i18n import _, public_site_title
    from .routing import clean_path
    project = project_path(project)
    config = read_site_config(project)
    source = overrides if isinstance(overrides, dict) else {}
    for key in DESIGN_PREVIEW_KEYS:
        if key not in source:
            continue
        if key in {'menu', 'footer_menu', 'widget_menu'}:
            config[key] = _clean_menu(source[key])
        elif key == 'widgets':
            config[key] = _clean_widgets(source[key])
        elif key in {'custom_head_html', 'custom_body_html'}:
            config[key] = _string(source[key]).replace('\r', '')[:CUSTOM_HTML_MAX]
        elif key == 'category_sort':
            config[key] = clean_category_sort(source[key])
        elif key == 'category_descriptions':
            config[key] = clean_category_descriptions(source[key])
        elif key in ('category_hide_home', 'category_hide_feed'):
            config[key] = clean_category_flags(source[key])
        else:
            config[key] = _string(source[key]).replace('\r', '')[:10000]
    config['theme'] = _available_theme_name(project, config.get('theme'))
    for key, allowed in ALLOWED.items():
        if allowed == {'yes', 'no'}:
            config[key] = _yes_no_string(config.get(key), DEFAULT_SITE[key])
        elif _string(config.get(key)) not in allowed:
            config[key] = DEFAULT_SITE[key]
    for key, fallback in STRUCTURE_PATH_DEFAULTS.items():
        config[key] = clean_path(config.get(key), fallback)
    if config.get('layout') == 'cards':
        config['layout'] = 'list'
    for color_key in ('accent', 'background_color', 'panel_color', 'text_color', 'line_color', 'code_background_color'):
        config[color_key] = _clean_hex_color(config.get(color_key), DEFAULT_SITE[color_key])
    for numkey, default, lo, hi in (('posts_per_page', '10', 1, 99), ('reading_wpm', '200', 80, 500)):
        try:
            number = int(_string(config.get(numkey) or default))
            if number < lo or number > hi:
                raise ValueError
            config[numkey] = str(number)
        except Exception:
            config[numkey] = default
    try:
        config['base_url'] = require_base_url_or_empty(config.get('base_url'), _('Base URL'))
    except ValueError:
        config['base_url'] = ''
    for media_key, label in (('social_image', 'Social-Bild'), ('favicon', 'Favicon'), ('header_logo', 'Header-Logo')):
        try:
            config[media_key] = require_public_asset_url_or_empty(config.get(media_key), label)
        except ValueError:
            config[media_key] = ''
    config['title'] = _string(public_site_title(config))[:200]
    config['subtitle'] = _string(config.get('subtitle') or DEFAULT_SITE['subtitle'])[:300]
    config['intro_title'] = _string(config.get('intro_title') or '')[:300]
    config['intro_text'] = _string(config.get('intro_text') or '')[:2000]
    return config

PREVIEW_IMAGE_TYPES = {'.png': 'image/png', '.jpg': 'image/jpeg', '.jpeg': 'image/jpeg', '.gif': 'image/gif', '.webp': 'image/webp', '.avif': 'image/avif'}
PREVIEW_IMAGE_MAX_BYTES = 2 * 1024 * 1024
PREVIEW_IMAGES_MAX_BYTES = 8 * 1024 * 1024

def _embed_preview_images(project: Path, html_text: str) -> str:
    """Carry the project's own raster images into the design preview (F-06).

    The preview frame is sandboxed without same-origin, and the server answers
    images only to its own origin; an image the frame requested itself was
    therefore blocked. Both protections stay. Only real raster images from
    static/images, bounded in size, become data: URLs, which the Studio's
    img-src already allows; SVG, files that only claim to be images and paths
    leaving the folder stay plain references and are not read.

    The file is read like the media server reads it (LOW-01): one open below
    the project folder that refuses a link at every step, so neither a linked
    static or images folder nor a file swapped after a check leads outside.
    Size, budget and image type are judged on the bytes actually read.
    """
    import base64
    from urllib.parse import unquote
    from .archive_io import open_contained_file
    from .persistence import _looks_like_allowed_image
    from .config import project_path
    project = project_path(project)
    budget = [PREVIEW_IMAGES_MAX_BYTES]

    def embed(match: re.Match) -> str:
        quote, url = match.group(1), match.group(2)
        rel = unquote(url.split('#', 1)[0].split('?', 1)[0])
        rel = rel[2:] if rel.startswith('./') else rel.lstrip('/')
        suffix = Path(rel).suffix.lower()
        mime = PREVIEW_IMAGE_TYPES.get(suffix)
        if not mime:
            return match.group(0)
        limit = min(PREVIEW_IMAGE_MAX_BYTES, budget[0])
        try:
            handle = open_contained_file(project, Path('static', rel))
            if handle is None:
                return match.group(0)
            with handle:
                data = handle.read(limit + 1)
        except (OSError, ValueError):
            return match.group(0)
        if len(data) > limit:
            return match.group(0)
        if not _looks_like_allowed_image(suffix, data):
            return match.group(0)
        budget[0] -= len(data)
        return f'src={quote}data:{mime};base64,{base64.b64encode(data).decode("ascii")}{quote}'
    return re.sub(r'\bsrc=(["\'])((?:\./|/)?images/[^"\']*)\1', embed, html_text)

def render_design_preview(project: Path | str, overrides: dict[str, Any] | None=None, custom_css_text: Any=None) -> str:
    """Render Design through the public homepage renderer without persisting edits."""
    from .config import yes
    from .content import display_date, display_timestamp
    from .domain import normalize_datetime, slugify
    from .i18n import pt
    from .theme_styles import custom_css, validate_custom_css_text
    config = design_preview_config(project, overrides)
    preview_custom_css = custom_css(project) if custom_css_text is None else validate_custom_css_text(custom_css_text)
    sample_rows = [('2026-01-15T10:00:00', pt(config, 'Example post'), pt(config, 'Optional short summary of a post.'), ['Design', 'Lokal']), ('2026-01-08T09:30:00', pt(config, 'A second entry'), pt(config, 'Quotes and lists remain calmly typeset.'), ['Notizen']), ('2025-12-21T17:45:00', pt(config, 'Short note'), pt(config, 'Presentation:'), [])]
    posts: list[dict[str, Any]] = []
    for raw_date, title, summary, tags in sample_rows:
        normalized = normalize_datetime(raw_date)
        posts.append({'title': title, 'slug': slugify(title), 'date': normalized, 'modified': normalized, 'display_date': display_date(normalized), 'display_datetime': display_timestamp(normalized), 'display_modified': display_date(normalized), 'display_modified_datetime': display_timestamp(normalized), 'category': pt(config, 'Post'), 'tags': tags, 'status': 'veröffentlicht', 'summary': summary, 'featured_image': '', 'image': '', 'author': config.get('author') or '', 'reading_time': 2, 'body': ''})
    if yes(config.get('intro_enabled')):
        config['intro_title'] = config.get('intro_title') or pt(config, 'A calm page title')
        config['intro_text'] = config.get('intro_text') or pt(config, 'Optional short summary of a page.')
    rendered = render_index(project, config, posts, page_posts=posts, root='', inline_assets=True, custom_css_override=preview_custom_css)
    # The preview is loaded through iframe.srcdoc and therefore inherits the
    # Studio's strict ``script-src 'self'`` policy. Public-page scripts are not
    # needed for this visual sample; removing them avoids a blocked inline
    # script and keeps the browser console clean without weakening Studio CSP.
    return _embed_preview_images(Path(project), re.sub(r'<script\b[^>]*>[\s\S]*?</script>', '', rendered, flags=re.I))

def render_page_preview(project: Path | str, config: dict[str, Any], data: dict[str, Any]) -> str:
    from .content import display_date, display_timestamp
    from .domain import normalize_datetime, now_timestamp, slugify
    from .taxonomy import config_with_tag_registry
    data = _require_preview_texts(data, ['bing_robots', 'body', 'canonical', 'date', 'googlebot_news_robots', 'googlebot_robots', 'image', 'image_alt', 'meta_description', 'modified', 'robots', 'seo_title', 'slug', 'status', 'summary', 'title'])
    config = config_with_tag_registry(config, project)
    raw_date = data.get('date') or now_timestamp()
    date = normalize_datetime(raw_date)
    raw_modified = data.get('modified') or now_timestamp()
    modified = normalize_datetime(raw_modified)
    page = {'title': data.get('title') or 'Vorschau', 'slug': slugify(data.get('slug') or data.get('title') or 'vorschau'), 'date': date, 'modified': modified, 'display_date': display_date(date), 'display_datetime': display_timestamp(raw_date), 'display_modified': display_date(modified), 'display_modified_datetime': display_timestamp(raw_modified), 'status': data.get('status') or 'entwurf', 'summary': data.get('summary') or '', 'image': data.get('image') or '', 'image_alt': data.get('image_alt') or '', 'body': data.get('body') or '', 'seo_title': data.get('seo_title') or '', 'meta_description': data.get('meta_description') or '', 'canonical': data.get('canonical') or '', 'robots': data.get('robots') or 'index,follow', 'googlebot_robots': data.get('googlebot_robots') or '', 'googlebot_news_robots': data.get('googlebot_news_robots') or '', 'bing_robots': data.get('bing_robots') or ''}
    return render_page(project, config, page, inline_assets=True, all_posts=[])

def search_noscript_note(config: dict[str, Any], root: str) -> str:
    """The note of the search page for visitors without JavaScript.

    The website's own text when one is set; otherwise one built from what the
    website has: archive, tags and categories as far as they are switched on,
    with their own names and links. A fixed sentence named all three even when
    they were switched off or called otherwise (FH-2)."""
    from .config import yes
    from .i18n import pt
    from .public_render import site_label
    from .routing import archive_url, category_index_url, local_href, tag_index_url
    own = str(config.get('search_noscript_text') or '').strip()
    if own:
        return html.escape(own, quote=False)
    places = []
    for enabled_key, name, url_func in (('archive_enabled', pt(config, 'Archive'), archive_url), ('tags_enabled', site_label(config, 'label_tags', 'Tags'), tag_index_url), ('category_enabled', site_label(config, 'label_categories', 'Categories'), category_index_url)):
        if yes(config.get(enabled_key)):
            places.append(f'<a href="{local_href(root, url_func(config))}">{html.escape(name, quote=False)}</a>')
    sentence = pt(config, 'The search requires JavaScript in your browser.')
    if len(places) == 1:
        sentence += ' ' + pt(config, '{place} helps you browse instead.', place=places[0])
    elif places:
        joined = pt(config, '{first} and {last}', first=', '.join(places[:-1]), last=places[-1])
        sentence += ' ' + pt(config, '{places} help you browse instead.', places=joined)
    return sentence
