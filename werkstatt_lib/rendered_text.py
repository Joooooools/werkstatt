# SPDX-License-Identifier: AGPL-3.0-only
# Werkstatt – © 2026 Jools – https://kjojo.de
# GNU AGPL v3 with additional terms under section 7, see LICENSE
"""What the website shows of a Markdown text, rendered once and remembered.

The excerpt, the reading time, the search index and the media a text uses
are all read from the HTML the website gets (C1, ST-02). Every load of the
posts gives each its excerpt and reading time, and every state the interface
loads lists the media: rendered for each of them anew, a thousand posts took
seconds every time. One rendering per text serves all of them.
"""
from __future__ import annotations

import hashlib
import itertools
import re
import unicodedata
from typing import Any

# Texts up to this length are remembered; a longer one is rendered each time,
# so that a few huge posts cannot fill the memory.
_REMEMBERED_CHARS = 200_000
_REMEMBERED_TEXTS = 4096
_SEEN: dict[bytes, tuple[tuple[str, ...], tuple[str, ...], tuple[str, ...]]] = {}
# The last longer one: the excerpt and the reading time of a huge post read it one after the other.
_LAST_LONG: list[tuple[bytes, tuple[tuple[str, ...], tuple[str, ...], tuple[str, ...]]]] = []
# The addresses alone, for many more texts: the media in use are read from every text of the project on each save
# and each state. With more texts than _REMEMBERED_TEXTS every one was rendered anew each time (L-08); the addresses
# of a text are few, so remembering those of tens of thousands costs little memory.
_REMEMBERED_REFS = 65536
_REFS_SEEN: dict[bytes, tuple[str, ...]] = {}


def rendered_reading(markdown: str) -> tuple[tuple[str, ...], tuple[str, ...], tuple[str, ...]]:
    """The visible words of the rendered Markdown with their punctuation, code
    blocks and images left out, and every src and href of it, decoded once as
    the browser reads it; third, the words the search finds (_search_words).
    No setting changes any of them."""
    from .markdown import _VisibleTextParser, markdown_to_html
    source = str(markdown or '')
    key = hashlib.sha256(source.encode('utf-8', 'surrogatepass')).digest()
    found = _SEEN.get(key)
    if found is not None:
        return found
    if _LAST_LONG and _LAST_LONG[0][0] == key:
        return _LAST_LONG[0][1]
    rendered = markdown_to_html(source)
    parser = _VisibleTextParser()
    parser.feed(rendered)
    parser.close()
    found = (tuple(''.join(parser.parts).split()), _refs_of(rendered), _search_words(rendered))
    _remember_refs(key, found[1])
    if len(source) <= _REMEMBERED_CHARS:
        if len(_SEEN) >= _REMEMBERED_TEXTS:
            _SEEN.pop(next(iter(_SEEN)))
        _SEEN[key] = found
    else:
        _LAST_LONG[:] = [(key, found)]
    return found


def _remember_refs(key: bytes, refs: tuple[str, ...]) -> None:
    if key not in _REFS_SEEN and len(_REFS_SEEN) >= _REMEMBERED_REFS:
        _REFS_SEEN.pop(next(iter(_REFS_SEEN)))
    _REFS_SEEN[key] = refs


def rendered_refs(markdown: str) -> tuple[str, ...]:
    """Every src and href of the rendered Markdown, as rendered_reading gives them second."""
    source = str(markdown or '')
    key = hashlib.sha256(source.encode('utf-8', 'surrogatepass')).digest()
    found = _REFS_SEEN.get(key)
    return found if found is not None else rendered_reading(source)[1]


def _search_words(rendered: str) -> tuple[str, ...]:
    """The words the website search finds: the visible text, and also the captions
    and code blocks the website shows. The excerpt and the reading time leave
    those out and keep doing so (W111-03, W111-04); comments and alt texts stay
    out of both, the website does not show them as text."""
    from .markdown import _INLINE_TEXT_TAGS, _VisibleTextParser

    class _SearchTextParser(_VisibleTextParser):
        def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
            if tag not in _INLINE_TEXT_TAGS:
                self.parts.append(' ')

        def handle_endtag(self, tag: str) -> None:
            if tag not in _INLINE_TEXT_TAGS:
                self.parts.append(' ')

    parser = _SearchTextParser()
    parser.feed(rendered)
    parser.close()
    return tuple(''.join(parser.parts).split())


def bare_words(text: str) -> list[str]:
    """The words of a text without their punctuation, as the reading time counts them."""
    return re.findall('\\b[\\wÄÖÜäöüß]+\\b', re.sub('[`*_#>\\[\\]()~+\\-!|=:;.,/\\\\<]', ' ', text), flags=re.U)


def search_text(markdown: str, limit: int | None) -> str:
    """The text of a post in the search index: what the website shows, with its
    punctuation. The index held the bare words, and the passage under a search
    hit, cut from them, read "zeigen Titel kurze Beschreibung" (HB-45). The
    bare words were cut at the limit; the text ends with the word they ended
    with, so no word that was found is lost. A word of symbols (emojis) counts them, a dash nothing, and the text
    stops at twice the limit: thousands of emojis or one word of 100,000 letters went in whole (WS-002).
    Without a limit the whole text: the website search found nothing after the first 8000 characters (W109-03).
    Captions and code blocks are in it: the website shows them, and the search found neither (W111-03, W111-04)."""
    words = rendered_reading(markdown)[2]
    text = ' '.join(words)
    if limit is None or len(text) <= limit:
        return text
    kept = bare = 0
    for word in words:
        if bare >= limit:
            break
        kept += 1
        bare += sum(len(part) + 1 for part in bare_words(word)) or ((symbols := sum(unicodedata.category(char)[0] == 'S' for char in word)) and symbols + 1)
    return ' '.join(words[:kept])[:2 * limit]


def _named_refs(rendered: str) -> list[tuple[str, str]]:
    """('src' or 'href', value) of every src and href of rendered HTML, each
    value decoded once as the browser reads it."""
    from .check_refs import _PROJECT_CHECK_TAG_RE
    from .html_reading import attribute_unescape, html_attributes
    # Whole names, a value decoded once: -src is no src, &amp;#47; no slash (PC-1, PC-3).
    return [(name, attribute_unescape(value)) for tag in _PROJECT_CHECK_TAG_RE.finditer(rendered) for name, value in html_attributes(tag.group(2)) if name in {'src', 'href'}]


def _refs_of(rendered: str) -> tuple[str, ...]:
    """Every src and href of rendered HTML, each value decoded once as the
    browser reads it."""
    return tuple(dict.fromkeys(value for _name, value in _named_refs(rendered)))


# Where an address can begin in a text: behind "](" and behind the quote of an href or src.
_SPOT_START_RE = re.compile('\\]\\(|(?:href|src)\\s*=\\s*([\'"])', re.I)


def _destination_span(source: str, start: int, end: int) -> tuple[int, int]:
    """Where the address stands in the link target source[start:end], as
    markdown._parse_markdown_target reads it: without the blanks around it,
    without a title in quotes or parentheses behind it, and without the <…>
    around it."""
    from .markdown import _markdown_character_is_escaped
    while start < end and source[start].isspace():
        start += 1
    while end > start and source[end - 1].isspace():
        end -= 1
    value = source[start:end]
    opener = -1
    if value[-1:] in {'"', "'"}:
        opener = len(value) - 2
        while opener >= 0 and (value[opener] != value[-1] or _markdown_character_is_escaped(value, opener)):
            opener -= 1
    elif value.endswith(')'):
        depth = 0
        for index in range(len(value) - 1, -1, -1):
            if _markdown_character_is_escaped(value, index):
                continue
            depth += {')': 1, '(': -1}.get(value[index], 0)
            if value[index] == '(' and depth == 0:
                opener = index
                break
    if opener > 0 and value[opener - 1].isspace() and value[:opener].strip():
        end = start + len(value[:opener].rstrip())
    if end - start >= 2 and source[start] == '<' and source[end - 1] == '>':
        start, end = (start + 1, end - 1)
        # The blanks inside the <…> are dropped as well (safe_url).
        while start < end and source[start].isspace():
            start += 1
        while end > start and source[end - 1].isspace():
            end -= 1
    return (start, end)


def _spots(source: str) -> list[tuple[int, int, str, str]]:
    """Every place of a text that could hold an address: where it starts and
    ends, the quote that ends it in an HTML attribute ('' in Markdown), and
    the whole Markdown target it stands in, its title included.

    The target behind "](" is bounded as the renderer bounds it, with its own
    functions: parentheses in parentheses at any depth belong to the address
    (a pattern of its own knew one level, and a link to /a/?q=(b(c)) stayed
    behind, TP-11), and so does a blank in it."""
    from .markdown import _markdown_target_end, _parenthesis_partners
    from .markdown_figures import target_end_after_title
    partners: dict[int, int] | None = None
    spots: list[tuple[int, int, str, str]] = []
    for found in _SPOT_START_RE.finditer(source):
        start = found.end()
        if found.group(1):
            end = source.find(found.group(1), start, start + 4001)
            if end > start:
                spots.append((start, end, found.group(1), ''))
            continue
        if partners is None:
            partners = _parenthesis_partners(source)
        end = target_end_after_title(source, start, _markdown_target_end(source, start, partners), partners)
        # The renderer reads each paragraph alone: no target reaches across a blank line.
        if end > start and not re.search('\\n[ \\t]*\\n', source[start:end]):
            first, last = _destination_span(source, start, end)
            if last > first:
                spots.append((first, last, '', source[start:end]))
    return spots


# The tags of rendered HTML in their order, without their attributes.
_TAG_NAME_RE = re.compile('<(/?[a-zA-Z][a-zA-Z0-9]*)')
# So many places whose mark could change the reading of a text are asked one by one.
_ASKED_ALONE = 24


def _plain_text(rendered: str) -> str:
    """The text of rendered HTML that is neither a tag nor code."""
    parts: list[str] = []
    code = 0
    for found in re.finditer('<(/?)(?:pre|code)\\b[^>]*>|<[^>]*>|[^<]+', rendered):
        piece = found.group(0)
        if not piece.startswith('<'):
            parts.append(piece if code <= 0 else '')
        elif found.group(1) is not None:
            code += -1 if found.group(1) else 1
    return ' '.join(parts)


def shown_places(text: str, render: Any=None) -> list[tuple[int, int, str, bool, str]]:
    """Each place of a text that holds an address the website shows: where it
    starts and ends, the address as the browser reads it, whether it stands
    in an HTML attribute, and what the website makes of it - 'image' (it
    arrives in a src), 'link' (in an href alone) or 'text', shown as plain
    text like an <img> typed into a post. Code and comments hold no such place.

    The website itself is asked. A search of its own took a link behind a
    backslash, a link in a comment and data-href for links and changed them
    (TP-5); a link whose text holds brackets or a picture it did not find, and
    after an import that link led to another page of the same address (TP-6).
    Every place that could hold an address (_spots) gets a mark behind it,
    the text is rendered once, and the places whose mark arrives in an href
    or src are the links. For this one rendering the address before the mark
    is made harmless, its dots, slashes, colons and percent signs replaced:
    "../a.md" of a Markdown file is a link, though the website would write
    "#" for it. A place inside another one waits for a second rendering and
    is asked only when the outer one turned out to be no link.
    The marks must not change how the text is read. Where one could - a
    target that runs across a line can put it at the start of a line, where
    ">" or "1." would no longer open a quote or a list, and "</a>" in an
    address ends a link, and in the cell of a table "\\|" in an attribute is
    read as "|" - the tags of the marked rendering are compared with
    those of the text as it is; if they differ, such places are asked one by
    one and count only where the tags stay the same (TP-17).
    ``render`` is how the website reads this text; without it the text is the
    Markdown of a post or a page."""
    from .html_reading import attribute_unescape
    from .markdown import _parse_markdown_target
    from .url_reading import URL_EDGE
    import html
    source = str(text or '')
    waiting = _spots(source)
    if not waiting:
        return []
    if render is None:
        from .markdown import markdown_to_html
        # With the notes on files an import left out: their links are links as well.
        render = lambda marked: markdown_to_html(marked, {'show_missing_media_placeholders': 'yes'})
    stem = next(f'wk{number}x' for number in itertools.count() if f'wk{number}x' not in source)
    places: list[tuple[int, int, str, bool, str]] = []
    plain: list[str] | None = None
    plain_refs: set[str] = set()
    for _round in range(8):
        asked: list[tuple[int, int, str, str]] = []
        inside: list[tuple[tuple[int, int, str, str], int]] = []
        for spot in waiting:
            if asked and spot[0] < asked[-1][1]:
                inside.append((spot, len(asked) - 1))
            else:
                asked.append(spot)

        def ask(numbers: list[int]) -> tuple[dict[int, str], list[str]]:
            """What the website makes of these places, and the tags of that rendering."""
            marked, done = [], 0
            for number in numbers:
                start, end = asked[number][:2]
                marked.extend((source[done:start], re.sub('[./:%]', 'x', source[start:end]), f'{stem}{number}z'))
                done = end
            marked.append(source[done:])
            rendered = render(''.join(marked))
            found = {int(number): 'text' for number in re.findall(f'{stem}([0-9]+)z', _plain_text(rendered))}
            for name, ref in sorted(_named_refs(rendered)):
                at = re.search(f'{stem}([0-9]+)z$', ref)
                if at:
                    found[int(at.group(1))] = 'image' if name == 'src' else 'link'
            return (found, _TAG_NAME_RE.findall(rendered))
        shown, tags = ask(list(range(len(asked))))
        delicate = [number for number, (start, end, quote, target) in enumerate(asked) if re.search('[\\n\\t]', target + source[start:end]) or '</' in source[start:end] or (quote and '|' in source[start:end])]
        if delicate:
            if plain is None:
                rendered = render(source)
                plain, plain_refs = (_TAG_NAME_RE.findall(rendered), {ref.strip(URL_EDGE) for _name, ref in _named_refs(rendered)})
            if tags != plain:
                shown, tags = ask([number for number in range(len(asked)) if number not in set(delicate)])
                if tags != plain:
                    shown = {}
                for number in delicate[:_ASKED_ALONE]:
                    alone, tags = ask([number])
                    if tags == plain:
                        shown.update(alone)
        # The address of such a place is read from the website: across lines the renderer
        # joins it its own way, and in a quote the ">" of the next line is not part of it.
        told: dict[int, str] = {}
        across = [number for number in delicate if shown.get(number) in {'link', 'image'}]
        if across:
            marked, done = [], 0
            for number in across:
                marked.extend((source[done:asked[number][1]], f'{stem}{number}z'))
                done = asked[number][1]
            rendered = render(''.join(marked) + source[done:])
            if _TAG_NAME_RE.findall(rendered) == plain:
                for _name, ref in _named_refs(rendered):
                    at = re.search(f'^(.*){stem}([0-9]+)z$', ref, re.S)
                    if at:
                        told[int(at.group(2))] = at.group(1).strip(URL_EDGE)
        for number, (start, end, quote, target) in enumerate(asked):
            if number in told:
                if told[number] in plain_refs or '#' in plain_refs:
                    places.append((start, end, told[number], bool(quote), shown[number]))
            elif number in shown:
                # An attribute says its address as it stands; in a Markdown target a backslash
                # in front of a punctuation mark is not part of it, as the renderer reads it.
                # The target is read whole and once, as the renderer reads it: read again from
                # the address alone, "(Mitte)" of "/a/?q=Berlin (Mitte)" in front of a title was
                # taken for a title and was gone when the address was written (TP-17).
                # The renderer drops the blanks around the address, the browser the controls.
                address = attribute_unescape(source[start:end]).strip(URL_EDGE) if quote else _parse_markdown_target(html.escape(target, quote=False))[0].strip().strip(URL_EDGE)
                # Such a place counts with an address the website shows; "#" stands for one it does not write.
                if number not in delicate or shown[number] == 'text' or address in plain_refs or '#' in plain_refs:
                    places.append((start, end, address, bool(quote), shown[number]))
        waiting = [spot for spot, outer in inside if shown.get(outer) not in {'link', 'image'}]
        if not waiting:
            break
    return sorted(places)


# The marks a link target reads a backslash in front of, as markdown._unescape_markdown_punctuation knows them.
_TARGET_MARK = '([\\\\`*{}\\[\\]()#+\\-.!_>~|"\'])'


def shown_addresses(text: str, render: Any=None) -> list[tuple[int, int, str, bool]]:
    """Each address in a text that the website carries as a link or an image
    (shown_places): where it starts and ends, the address as the browser
    reads it, and whether it stands in an HTML attribute."""
    return [place[:4] for place in shown_places(text, render) if place[4] != 'text']


def with_addresses(text: str, change: Any, render: Any=None, images: bool=True, where: Any=None, written: list[tuple[int, int]] | None=None) -> tuple[str, int]:
    """The text with each address the website carries as a link or an image
    given to ``change``, and how many it changed: change(address) is the new
    address, or None or the same one to leave it. Without ``images`` only
    the addresses of links. Nothing else of the text is touched.

    What is written is read back, and an address is written in the first
    way the website shows as that address in that place: as it is, with a
    backslash before its parentheses - "/a/?q=b\\)c" was found and then left
    behind, written without its backslash it ended the link early (TP-15) -
    or with character references in an attribute. One no way fits is not
    written. ``where(start, end)`` chooses among the places; ``written``
    takes where each new address stands in the text returned."""
    import html
    source = str(text or '')
    wanted: list[tuple[int, int, str, list[str]]] = []
    for start, end, address, in_tag, shown in shown_places(source, render):
        if shown == 'text' or (shown == 'image' and not images) or (where is not None and not where(start, end)):
            continue
        new = change(address)
        if new is None or new == address:
            continue
        if in_tag:
            # Written as the place was: with its character references, or plain; at last with a
            # reference for the backtick and the "|" as well, which the text around could read.
            escaped = html.escape(new, quote=True)
            ways = ([escaped, new] if source[start:end] != address else [new, escaped]) + [escaped.replace('`', '&#96;').replace('|', '&#124;')]
        else:
            # Then with a backslash before every mark the target reads: "/a/ \\"b\\"" stays an
            # address, "|" does not end the cell of a table, and a backtick opens no code with one
            # behind the link - "/a/?q=b\\`" in front of `code` was found and left behind (TP-21).
            # The last way puts one before every mark a target reads a backslash in front of
            # (markdown._unescape_markdown_punctuation); before another one, like "<", it would stay.
            ways = [new, re.sub('([()])', '\\\\\\1', new), re.sub('([()])', '\\\\\\1', new.replace('\\', '\\\\')), re.sub('([\\\\()>"\'|`])', '\\\\\\1', new), re.sub(_TARGET_MARK, '\\\\\\1', new)]
        wanted.append((start, end, new, list(dict.fromkeys(ways))))
    for _round in range(2 * len(wanted) + 3):
        if not wanted:
            return (source, 0)
        parts, done, at, moved = [], 0, [], 0
        for start, end, new, ways in wanted:
            parts.extend((source[done:start], ways[0]))
            at.append(start + moved)
            moved += len(ways[0]) - (end - start)
            done = end
        parts.append(source[done:])
        changed = ''.join(parts)
        read = {place[0]: place[2] for place in shown_places(changed, render) if place[4] != 'text'}
        if all(read.get(position) == item[2] for item, position in zip(wanted, at)):
            if written is not None:
                written.extend((position, position + len(item[3][0])) for item, position in zip(wanted, at))
            return (changed, len(wanted))
        # The next way for the first that did not fit - it may have taken those behind it along;
        # without a way left it stays as it was.
        first = next(index for index, (item, position) in enumerate(zip(wanted, at)) if read.get(position) != item[2])
        wanted[first] = (*wanted[first][:3], wanted[first][3][1:])
        wanted = [item for item in wanted if item[3]]
    return (source, 0)


def caption_refs(caption: str) -> tuple[str, ...]:
    """Every href of the caption of a featured image as the website shows it
    (FB-1): a picture in it is only its alt text."""
    from .public_render import featured_caption_html
    return _refs_of(featured_caption_html({'featured_image_caption': caption}))


def shown_featured_caption(post: dict[str, Any], config: dict[str, Any]) -> str:
    """The caption of the featured image as the post page shows it: only where
    that page shows the picture (featured_image_html), else ''."""
    from .config import yes
    caption = str(post.get('featured_image_caption') or '')
    return caption if caption.strip() and str(post.get('featured_image') or '').strip() and yes(config.get('show_featured_image_post')) else ''


def featured_caption_search_text(post: dict[str, Any], config: dict[str, Any]) -> str:
    """The words of that caption for the website search: shown above the text,
    it was not found (W112-01)."""
    from .public_render import featured_caption_html
    caption = shown_featured_caption(post, config)
    return ' '.join(_search_words(featured_caption_html({'featured_image_caption': caption}, config))) if caption else ''


def refused_address_notes(posts: list[dict[str, Any]], pages: list[dict[str, Any]], config: dict[str, Any]) -> list[tuple[str, str]]:
    """(Note, file) for each link or image of the website that leads nowhere: an
    address the website writes as # (markdown.safe_url), such as ../about/ or
    javascript:. It was written so without a word, and the publish check said
    the website was ready (W111-02). Read where and as the website shows it:
    public posts and pages, the caption of a featured image shown, the footer
    text (a picture there is only its alt text, W112-02) and the text widgets
    of the sidebar."""
    from .i18n import _
    from .markdown import safe_url
    from .public_render import featured_caption_html, footer_text_html
    caption_render = lambda marked: featured_caption_html({'featured_image_caption': marked}, config)
    texts = [(str(post.get('title') or post.get('slug') or ''), f"content/{post.get('slug')}.md", post.get('body'), None) for post in posts]
    texts += [(str(post.get('title') or post.get('slug') or ''), f"content/{post.get('slug')}.md", shown_featured_caption(post, config), caption_render) for post in posts]
    texts += [(str(page.get('title') or page.get('slug') or ''), f"pages/{page.get('slug')}.md", page.get('body'), None) for page in pages]
    texts.append((_('Footer text'), 'site.json', config.get('footer_text'), lambda marked: footer_text_html(marked, config)))
    if str(config.get('sidebar_enabled') or '') == 'yes':
        texts += [(_('Widget “{title}”').format(title=widget.get('title') or widget.get('type')), 'site.json', widget.get('text'), None)
                  for widget in config.get('widgets') or [] if isinstance(widget, dict) and widget.get('type') in {'text', 'about'} and str(widget.get('enabled') or 'yes') == 'yes']
    notes: list[tuple[str, str]] = []
    for where, rel, text, render in texts:
        for address in dict.fromkeys(place[2] for place in shown_addresses(str(text or ''), render)):
            if address and not address.startswith('#') and safe_url(address) == '#':
                notes.append((_('“{where}”: the link or image “{address}” leads nowhere. Werkstatt takes addresses from the root of the website such as /about/, and links with http, https, mailto, tel or sms.').format(where=where, address=address), rel))
    return notes
