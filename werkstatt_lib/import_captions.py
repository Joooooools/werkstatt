# SPDX-License-Identifier: AGPL-3.0-only
# Werkstatt – © 2026 Jools – https://kjojo.de
# GNU AGPL v3 with additional terms under section 7, see LICENSE
"""The caption of a picture in imported HTML: it belongs to its picture."""

from __future__ import annotations

import html

from typing import Any

from .wordpress_content import WordPressHTMLToMarkdown


class FigureCaptions:
    """For a converter of HTML to Markdown: what becomes of a <figcaption>.

    A picture and its caption are one. The caption of a picture that was
    taken over becomes its title, ![alt](address "caption"), which the
    website shows under the picture and in its enlarged view (ZF-2). The
    caption of a picture that was not taken over goes into the note that
    stands in its place: the note is not shown to visitors, and the caption
    stood alone on the page, a line without its picture (ZF-7). A caption
    with a link, the caption of a gallery or of a linked picture stays a
    paragraph: a title and a note are plain text."""

    # Where the figure being read began, and its caption while it is read.
    _figure_start = -1
    _caption: dict[str, Any] | None = None

    def _start_tag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        tag_l = tag.lower()
        if tag_l == 'figure':
            self._figure_start = len(self.parts)
        elif tag_l == 'figcaption':
            self._open_caption()
        elif self._caption is not None:
            if tag_l in {'a', 'img'}:
                self._caption['plain'] = False
            elif tag_l == 'br':
                self._caption['text'].append(' ')
        super()._start_tag(tag, attrs)

    def handle_endtag(self, tag: str) -> None:
        tag_l = tag.lower()
        if tag_l == 'figcaption' and self._caption is not None:
            self._close_caption()
        elif tag_l == 'figure':
            self._figure_start = -1
        super().handle_endtag(tag)

    def handle_data(self, data: str) -> None:
        if self._caption is not None:
            self._caption['text'].append(data)
        super().handle_data(data)

    def _open_caption(self) -> None:
        """Remember what a caption belongs to: the one picture of its figure
        or the note in its place, with nothing else beside it."""
        from .markdown import MISSING_MEDIA_MARKER_RE
        floor = max(self._figure_start, self._floor())
        last = next((index for index in range(len(self.parts) - 1, floor - 1, -1) if self.parts[index].strip()), -1)
        part = self.parts[last] if last >= 0 else ''
        alone = self._figure_start >= 0 and last >= 0 and not any(piece.strip() for piece in self.parts[floor:last])
        image = alone and part.startswith('![') and part.endswith(')') and '](' in part and not any(char in part.rsplit('](', 1)[1] for char in ' "\n')
        note = alone and bool(MISSING_MEDIA_MARKER_RE.fullmatch(part))
        self._caption = {'image': last if image else -1, 'note': last if note else -1, 'start': len(self.parts), 'text': [], 'plain': True}

    def _close_caption(self) -> None:
        from .i18n import _
        from .markdown import MISSING_MEDIA_MARKER_RE, markdown_to_html
        from .markdown_figures import NOTE_PART_SEPARATOR, note_text
        caption, self._caption = self._caption, None
        text = ' '.join(''.join(caption['text']).split())
        if not caption['plain'] or not text or any(frame['start'] >= caption['start'] for frame in self._frames):
            return
        if caption['image'] >= 0:
            written = self.parts[caption['image']][:-1] + ' "' + text.replace('\\', '\\\\').replace('"', '\\"') + '")'
            # Only as the website reads it back: the same picture with this caption.
            if f'<figcaption>{html.escape(text, quote=False)}</figcaption>' not in markdown_to_html(written):
                return
        elif caption['note'] >= 0:
            written = self.parts[caption['note']][:-1] + NOTE_PART_SEPARATOR + _('Caption: {caption}').format(caption=note_text(text)) + ']'
            if not MISSING_MEDIA_MARKER_RE.fullmatch(written):
                return
        else:
            return
        del self.parts[caption['start']:]
        self._inline_stack = [entry for entry in self._inline_stack if entry[1] < caption['start']]
        self._script_stack = [entry for entry in self._script_stack if entry[1] < caption['start']]
        self.parts[max(caption['image'], caption['note'])] = written


class WordPressFiguresToMarkdown(FigureCaptions, WordPressHTMLToMarkdown):
    """The converter for WordPress content, with the captions of its pictures."""
