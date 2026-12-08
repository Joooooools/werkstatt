# SPDX-License-Identifier: AGPL-3.0-only
# Werkstatt – © 2026 Jools – https://kjojo.de
# GNU AGPL v3 with additional terms under section 7, see LICENSE
"""The HTML of a Ghost export as Markdown."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from .html_reading import html_unescape
from .import_captions import FigureCaptions
from .wordpress_content import WordPressHTMLToMarkdown, anchor_id_set

# The parts of a link card as Ghost writes them, by the class of their element.
_CARD_PARTS = {'kg-bookmark-title': 'title', 'kg-bookmark-description': 'description', 'kg-bookmark-author': 'author', 'kg-bookmark-publisher': 'publisher',
               'kg-bookmark-icon': 'picture', 'kg-bookmark-thumbnail': 'picture'}


class GhostHTMLToMarkdown(FigureCaptions, WordPressHTMLToMarkdown):

    bare_text_paragraphs = False

    def __init__(self, media_map: dict[str, str] | None=None, link_map: dict[str, str] | None=None):
        super().__init__(media_map=media_map, link_map={})
        self.ghost_link_map = link_map or {}
        self.anchor_ids = anchor_id_set(link_map)
        self._player_depth = 0
        # The link card being read: its address and the texts of its parts (ZF-1).
        self._card: dict[str, Any] | None = None

    def mapped_media_url(self, ref: str) -> str:
        from .ghost import ghost_media_key_from_ref
        raw = html_unescape(str(ref or '').strip())
        if raw in self.media_map:
            return self.media_map[raw]
        key = ghost_media_key_from_ref(raw)
        if key:
            for candidate in [key, '/' + key, 'content/images/' + key, '/content/images/' + key, 'content/files/' + key, '/content/files/' + key, Path(key).name]:
                if candidate in self.media_map:
                    return self.media_map[candidate]
        return ''

    def mapped_link_url(self, href: str) -> str:
        from .ghost import map_ghost_link
        media = self.mapped_media_url(href)
        if media:
            return media
        mapped = map_ghost_link(href, self.ghost_link_map)
        if mapped != href or mapped.startswith('/'):
            self.stats['internal_links'] += 1
        return mapped

    def _start_tag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        from .ghost import ghost_own_address
        from .i18n import _
        from .wordpress import is_probably_external_url, markdown_escape_label, wordpress_ref_path
        tag_l = tag.lower()
        attrs = [(key, ghost_own_address(value.strip()) if key.lower() in {'href', 'src'} and value else value) for key, value in attrs]
        classes = set((dict(attrs).get('class') or '').split())
        # The buttons and times of a player are not text.
        if self._player_depth:
            self._player_depth += tag_l == 'div'
            return
        if tag_l == 'div' and ({'kg-video-player-container', 'kg-video-overlay', 'kg-audio-player'} & classes):
            self._player_depth = 1
            return
        if self._card is not None:
            card = self._card
            if tag_l == 'a' and not card['href']:
                card['href'] = (dict(attrs).get('href') or '').strip()
            elif tag_l in {'div', 'span', 'img'}:
                # The pictures of a card, the icon of the website and the preview, are not part of the text.
                card['part'] = next((part for name, part in _CARD_PARTS.items() if name in classes), 'picture' if tag_l == 'img' else card['part'] if tag_l == 'span' else 'text')
            return
        if tag_l == 'figure' and 'kg-bookmark-card' in classes:
            self.block()
            self._card = {'href': '', 'part': 'text', 'text': [], 'title': [], 'description': [], 'author': [], 'publisher': [], 'picture': []}
            return
        if tag_l == 'img':
            if self._caption is not None:
                self._caption['plain'] = False
            attrs_d = {k.lower(): v or '' for k, v in attrs}
            src = attrs_d.get('src', '').strip()
            # The picture of an audio card without one: part of the card, not of the post.
            if not src and 'kg-audio-thumbnail' in classes:
                return
            self.image_refs.append(src)
            alt = markdown_escape_label(attrs_d.get('alt', '') or Path(wordpress_ref_path(src)).name or _('Image'))
            mapped = self.mapped_media_url(src)
            if mapped:
                self.stats['local_media'] += 1
                self.parts.append(f'![{alt}]({mapped})')
            else:
                self.stats['external_media' if is_probably_external_url(src) else 'missing_media'] += 1
                self.parts.append('[' + _('Ghost image not imported: {label}').format(label=alt) + ']')
            return
        return super()._start_tag(tag, attrs)

    def handle_endtag(self, tag: str) -> None:
        tag_l = tag.lower()
        if self._player_depth:
            self._player_depth -= tag_l == 'div'
            return
        if self._card is not None:
            if tag_l in {'div', 'span'}:
                self._card[self._card['part']].append(' ')
                self._card['part'] = 'text'
            elif tag_l in {'a', 'figure'}:
                self._finish_card()
            if tag_l != 'figure':
                return
        super().handle_endtag(tag)

    def handle_data(self, data: str) -> None:
        if self._player_depth:
            return
        if self._card is not None:
            self._card[self._card['part']].append(data)
            return
        super().handle_data(data)

    def _finish_card(self) -> None:
        """A link card as a paragraph of its own (ZF-1): the title in bold as
        the link, under it the description and who wrote and published it.
        The whole card was one link before, its text the title, the
        description, the names and the notes on two pictures not imported."""
        from .wordpress import markdown_escape_label
        from .wordpress_content import escape_markdown_text, markdown_target
        card, self._card = self._card, None
        if card is None:
            return
        texts = {key: ' '.join(''.join(card[key]).split()) for key in ('text', 'title', 'description', 'author', 'publisher')}
        mapped = self.mapped_link_url(card['href']) if card['href'] else ''
        title = texts['title'] or texts['text']
        # The title is text: a star or an underscore in it is no emphasis.
        lines = [f'**[{escape_markdown_text(markdown_escape_label(title or mapped), False)}]({markdown_target(mapped)})**' if mapped else escape_markdown_text(title, True)]
        lines.append(escape_markdown_text(texts['description'], True))
        # Who wrote it and who published it, a name that is both only once (ZF-6).
        names = [texts['author']] + ([texts['publisher']] if texts['publisher'].casefold() != texts['author'].casefold() else [])
        lines.append(escape_markdown_text(' · '.join(name for name in names if name), True))
        lines = [line for line in lines if line]
        if lines:
            self.block()
            self.parts.append('\n'.join(lines))
            self.block()
