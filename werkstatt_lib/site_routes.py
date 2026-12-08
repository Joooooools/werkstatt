# SPDX-License-Identifier: AGPL-3.0-only
# Werkstatt – © 2026 Jools – https://kjojo.de
# GNU AGPL v3 with additional terms under section 7, see LICENSE
"""Every address of the website with what stands there.

The build writes each page at one address: the home page and its further
pages, the post index, the archive, the search, the overviews, each post,
each tag and category page with their further pages, each page. This module
names them once, each with a key that says what it is ("the archive, page
2", "the post ziel"), for the check of conflicting addresses before a build
(site_build.route_collisions) and for the links that follow a change of the
structure (structure_links): a link follows what it led to, not a pattern of
its address (WS-103-01, WS-103-02).
"""
from __future__ import annotations

from typing import Any

# Not a page of the website: the mark in an address table that its start page shows the list of posts.
HOME_LISTS = ('home lists posts',)


def site_routes(config: dict[str, Any], posts: list[dict[str, Any]], pages: list[dict[str, Any]]) -> list[tuple[str, tuple[Any, ...], str]]:
    """(name for a message, key of what stands there, address) for each page the build writes, in the order the
    check of conflicting addresses names them. The key of a list with further pages ends in the number of the page."""
    from .config import yes
    from .i18n import _
    from .page_render import home_content, page_rel_url, paginate
    from .routing import archive_url, category_index_url, category_url, post_index_url, post_url, search_url, tag_index_url, tag_url, used_categories
    from .site_build import posts_shown_on
    from .taxonomy import posts_by_tag, posts_in_category, public_tag_names, taxonomy_name_key
    routes: list[tuple[str, tuple[Any, ...], str]] = []

    def following(kind: str, key: tuple[Any, ...], base: str, items: list[dict[str, Any]]) -> None:
        # A listing writes /seite/2/ (or its chosen word) … below its address. Left out
        # here, a search or another listing could take such a page over without
        # a word, and the publishing check called the site ready (W-04).
        for number in range(2, len(paginate(items, config)) + 1):
            routes.append((_('{kind}, page {number}').format(kind=kind, number=number), (*key, number), page_rel_url(base, number, config)))
    routes.append((_('Home page'), ('home', 1), '/'))
    # Only the newest posts page through; an overview or a page is one start page.
    if home_content(config, pages)[0] == 'posts':
        following(_('Home page'), ('home',), '/', posts_shown_on(config, posts, 'home'))
    if yes(config.get('post_index_enabled')) and post_index_url(config) != '/':
        routes.append((_('Post index'), ('posts', 1), post_index_url(config)))
        following(_('Post index'), ('posts',), post_index_url(config), posts)
    if yes(config.get('archive_enabled')):
        routes.append((_('Archive'), ('archive', 1), archive_url(config)))
        following(_('Archive'), ('archive',), archive_url(config), posts)
    if yes(config.get('search_enabled')):
        routes.append((_('Search'), ('search',), search_url(config)))
    if yes(config.get('tags_enabled')):
        routes.append((_('Tags'), ('tags',), tag_index_url(config)))
    if yes(config.get('category_enabled')):
        routes.append((_('Categories'), ('categories',), category_index_url(config)))
    for post in posts:
        routes.append((_('Post: {title}').format(title=str(post.get('title') or post.get('slug'))), ('post', str(post.get('slug') or '')), post_url(config, post)))
    if yes(config.get('tags_enabled')):
        tagged = posts_by_tag(posts)
        for tag in public_tag_names(posts):
            routes.append((_('Tag') + ': ' + tag, ('tag', taxonomy_name_key(tag), 1), tag_url(config, tag)))
            following(_('Tag') + ': ' + tag, ('tag', taxonomy_name_key(tag)), tag_url(config, tag), tagged.get(taxonomy_name_key(tag), []))
    if yes(config.get('category_enabled')):
        for category in used_categories(posts, config):
            routes.append((_('Category') + ': ' + str(category), ('category', taxonomy_name_key(category), 1), category_url(config, category)))
            following(_('Category') + ': ' + str(category), ('category', taxonomy_name_key(category)), category_url(config, category), posts_in_category(posts, category))
    for page in pages:
        routes.append((_('Page: {title}').format(title=str(page.get('title') or page.get('slug'))), ('page', str(page.get('slug') or '')), f"/{page.get('slug')}/"))
    return routes


def address_table(config: dict[str, Any], posts: list[dict[str, Any]], pages: list[dict[str, Any]]) -> dict[tuple[Any, ...], str]:
    """What stands where on the website under ``config``: key → address. Where two want the same address, the
    first keeps it, as the check of conflicting addresses reads them; the feed is one more address. ``HOME_LISTS``
    marks a start page that shows the list of posts (not a page of its own)."""
    from .config import yes
    from .content import normalize_public_url
    from .page_render import home_content
    from .routing import feed_url
    table: dict[tuple[Any, ...], str] = {}
    taken: set[str] = set()
    for _name, key, url in site_routes(config, posts, pages):
        address = normalize_public_url(url)
        if address not in taken:
            taken.add(address)
            table.setdefault(key, address)
    if yes(config.get('rss_enabled')):
        table.setdefault(('feed',), normalize_public_url(feed_url(config)))
    if home_content(config, pages)[0] == 'posts':
        table[HOME_LISTS] = '/'
    return table


def new_place(key: tuple[Any, ...], new: dict[tuple[Any, ...], str]) -> str | None:
    """The address of ``key`` in the table ``new``; None where it is gone. The list of all posts is the start page
    where the website has no post index of its own and its start page shows the posts (WS-103-02); a start page that
    is a page of its own is no list of posts, and the list is gone then (WS-104-01)."""
    if key in new:
        return new[key]
    if key[:1] == ('posts',) and HOME_LISTS in new and ('home', *key[1:]) in new:
        return new[('home', *key[1:])]
    return None
