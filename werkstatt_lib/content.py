# SPDX-License-Identifier: AGPL-3.0-only
# Werkstatt – © 2026 Jools – https://kjojo.de
# GNU AGPL v3 with additional terms under section 7, see LICENSE
"""Posts, pages, public status, and content slug coordination."""

from __future__ import annotations

import copy
import datetime as _dt
import hashlib
import json
import math
import re
from pathlib import Path
from typing import Any

from .content_cache import _cached_content
from .locking import _synchronized

def localize_starter_project(project: Path | str, lang: str) -> dict[str, Any]:
    from .starter import _starter_language, localize_sample_project
    result = localize_sample_project(project, lang)
    return {'localized': bool(result.get('changed')), 'language': _starter_language(lang), 'reason': 'localized' if result.get('changed') else 'not_pristine'}

def parse_tags(value: str | list[str]) -> list[str]:
    """The tags of a file. A character no tags.json holds - "\\u0000" or a lone surrogate, read from an escape -
    is U+FFFD, as a browser shows it: kept, it made tags.json unreadable and stopped every build (NG-03)."""
    from .domain import split_tag_values
    tags = []
    for item in value if isinstance(value, list) else split_tag_values(value):
        tag = re.sub('[\x00-\x08\x0b\x0c\x0e-\x1f\ud800-\udfff]', '\ufffd', str(item).strip())
        if tag and tag not in tags:
            tags.append(tag)
    return tags

def parse_datetime(value: str) -> _dt.datetime:
    from .foreign_forms import read_datetime_text
    return read_datetime_text(value) or _dt.datetime(1970, 1, 1, 0, 0)

def _unreadable_date_value(raw_date: Any) -> str:
    """The date a file names, when it cannot be read and the entry shows another."""
    from .foreign_forms import dates_unreadable
    return str(raw_date).strip() if dates_unreadable(raw_date) else ''

def parse_date(value: str) -> _dt.date:
    return parse_datetime(value).date()
# parse_datetime() answers "unreadable" with this value. It is a real moment as
# well: a post written at 1970-01-01 00:00 has that date (WS-02). Whether a date
# is missing is therefore asked of the text, never of this value; treating every
# earlier moment as missing hid a post from 1969 or from any day in 1970 (A-05).
MISSING_DATE = _dt.datetime(1970, 1, 1, 0, 0)

def is_missing_date(value: Any) -> bool:
    from .foreign_forms import read_datetime_text
    return read_datetime_text(str(value or '')) is None

def display_date(value: str) -> str:
    if is_missing_date(value):
        return 'ohne Datum'
    return parse_date(value).strftime('%d.%m.%Y')

def display_datetime(value: str) -> str:
    if is_missing_date(value):
        return 'ohne Datum'
    return parse_datetime(value).strftime('%d.%m.%Y, %H:%M Uhr')

def display_timestamp(value: str) -> str:
    from .domain import has_time_part
    return display_datetime(value) if has_time_part(value) else display_date(value)

def _shown_timestamp(raw: str, replacement: str) -> str:
    """What the website prints: what the file says, or what stands in for an unreadable date."""
    return display_timestamp(replacement if _unreadable_date_value(raw) else raw)

def reading_minutes(markdown: str, wpm: int=200) -> int:
    from .markdown import plain_words
    count = len(plain_words(markdown))
    return max(1, math.ceil(count / max(80, wpm)))

def _read_content_text(file: Path) -> str:
    """Read a content file leniently.

    A single manually pasted non-UTF-8 file (e.g. Latin-1) must not
    take down the whole UI (/api/state would otherwise be a 500 without
    a hint at the guilty file). UTF-8 with an optional BOM stays the
    normal case; as a fallback, Latin-1 decodes every byte losslessly, the
    content stays visible and can be re-saved normally in Werkstatt.
    """
    return _decode_content(file.read_bytes())

def _decode_content(data: bytes) -> str:
    try:
        return data.decode('utf-8-sig')
    except UnicodeDecodeError:
        return data.decode('latin-1')

def _read_entry(file: Path) -> tuple[str, str]:
    """The text of an entry file and its revision, from one reading.

    Read twice, a save between the two readings paired the older text with
    the revision of the newer file, and saving that text went through (GP-U1).
    """
    data = file.read_bytes()
    return _decode_content(data), hashlib.sha256(data).hexdigest()

def _post_from_file(file: Path, wpm: int=200, raw: str | None=None, dated: Path | None=None) -> dict[str, Any]:
    from .config import explicit_yes
    from .defaults import PRIVATE_STATUSES
    from .domain import file_modified_timestamp, normalize_datetime, normalize_loaded_bing_robots, normalize_loaded_optional_robots, normalize_loaded_robots, normalize_loaded_status, parse_frontmatter, slugify
    from .markdown import missing_media_marker_count
    raw = _read_content_text(file) if raw is None else raw
    meta, body = parse_frontmatter(raw)
    title = meta.get('title') or file.stem.replace('-', ' ').title()
    slug = slugify(meta.get('slug') or file.stem)
    # Without a date the file's own time counts, as for a page: the time of reading moved the post's address from
    # month to month (WA-02). ``dated``: the file whose time it takes, the trash file of a post not yet back (R-01).
    raw_date = meta.get('date') or file_modified_timestamp(dated or file)
    date = normalize_datetime(raw_date)
    raw_modified = meta.get('modified') or raw_date
    modified = normalize_datetime(raw_modified, fallback=date)
    status = normalize_loaded_status(meta.get('status'), default='entwurf')
    from .markdown import first_words
    # The lists show an automatic summary; the editor gets own_summary, the one written. Sent back, the
    # automatic one was saved as written and kept the old text after the post was corrected (W-03).
    summary = meta.get('summary') or first_words(body, 26)
    category = meta.get('category', '').strip()
    tags = parse_tags(meta.get('tags', ''))
    featured_image = meta.get('featured_image', '').strip()
    image = meta.get('image', '').strip()
    source_status = str(meta.get('source_status') or '').strip()
    import_source = str(meta.get('import_source') or '').strip()
    # An automatic excerpt is made of the body and holds no note of its own.
    missing_media_count = missing_media_marker_count(f"{body}\n\n{meta.get('summary') or ''}")
    needs_review = status in PRIVATE_STATUSES and (explicit_yes(meta.get('needs_review')) or bool(source_status or import_source or missing_media_count))
    return {'date_unreadable': _unreadable_date_value(raw_date), 'modified_unreadable': _unreadable_date_value(meta.get('modified')), 'title': title, 'date': date, 'modified': modified, 'display_date': display_date(date), 'display_datetime': _shown_timestamp(raw_date, date), 'display_modified': display_date(modified), 'display_modified_datetime': _shown_timestamp(raw_modified, modified), 'sort_date': parse_datetime(date), 'category': category, 'tags': tags, 'status': status, 'summary': summary, 'own_summary': str(meta.get('summary') or ''), 'featured_image': featured_image, 'featured_image_caption': ' '.join(str(meta.get('featured_image_caption') or '').split()), 'image': image, 'image_alt': meta.get('image_alt', '').strip(), 'sort_order': str(meta.get('sort_order') or '').strip(), 'slug': slug, 'body': body, 'file': file.name, 'path': str(file), 'seo_title': meta.get('seo_title', ''), 'meta_description': meta.get('meta_description', ''), 'canonical': meta.get('canonical', ''), 'robots': normalize_loaded_robots(meta.get('robots', 'index,follow'), allow_inherit=True), 'googlebot_robots': normalize_loaded_optional_robots(meta.get('googlebot_robots', 'inherit' if str(meta.get('robots') or '').strip().lower() == 'inherit' else 'off'), allow_inherit=True), 'googlebot_news_robots': normalize_loaded_optional_robots(meta.get('googlebot_news_robots', 'inherit' if str(meta.get('robots') or '').strip().lower() == 'inherit' else 'off'), allow_inherit=True), 'bing_robots': normalize_loaded_bing_robots(meta.get('bing_robots', 'inherit' if str(meta.get('robots') or '').strip().lower() == 'inherit' else 'none'), allow_inherit=True), 'author': meta.get('author', ''), 'source_status': source_status, 'import_source': import_source, 'needs_review': needs_review, 'missing_media': missing_media_count > 0, 'missing_media_count': missing_media_count, 'reading_time': reading_minutes(body, wpm)}

def load_posts(project: Path | str) -> list[dict[str, Any]]:
    from .media import markdown_files
    from .config import project_path, read_site_config
    project = project_path(project)
    content_dir = project / 'content'
    content_dir.mkdir(parents=True, exist_ok=True)
    try:
        wpm = int(read_site_config(project).get('reading_wpm') or 200)
    except Exception:
        wpm = 200

    def order(posts: list[dict[str, Any]]) -> list[dict[str, Any]]:
        posts.sort(key=lambda p: (p['sort_date'], p['title'].lower()), reverse=True)
        return posts
    # A folder or a dead link named x.md is no post: the build names it (NE-03).
    return _cached_content(content_dir, wpm, lambda: [file for file in markdown_files(content_dir) if file.is_file()], lambda file: _post_from_file(file, wpm), order)

def is_future_publication_date(value: Any, *, now: _dt.datetime | None=None) -> bool:
    """True if a post date still lies in the future.

    Werkstatt treats published posts with a future date as scheduled:
    they stay visible in the UI, but are not yet emitted when building the public
    site.
    """
    if not value:
        return False
    dt = parse_datetime(str(value))
    if dt <= _dt.datetime(1970, 1, 1, 0, 0):
        return False
    current = now or _dt.datetime.now().replace(second=0, microsecond=0)
    return dt > current

def is_public_post(post: dict[str, Any], *, now: _dt.datetime | None=None) -> bool:
    from .defaults import PRIVATE_STATUSES
    if post.get('status') in PRIVATE_STATUSES:
        return False
    # A date nobody can read does not say the post may appear yet (EPD2-01).
    if post.get('date_unreadable'):
        return False
    return not is_future_publication_date(post.get('date'), now=now)

def held_back_posts(posts: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Posts meant for the website that stay off it because of their date."""
    from .defaults import PRIVATE_STATUSES
    return [p for p in posts if p.get('date_unreadable') and p.get('status') not in PRIVATE_STATUSES]

def public_posts(posts: list[dict[str, Any]], later: bool=False) -> list[dict[str, Any]]:
    now = _dt.datetime.max if later else _dt.datetime.now().replace(second=0, microsecond=0)  # later: with every scheduled post (AP-52)
    return [p for p in posts if is_public_post(p, now=now)]

def content_revision(file: Path) -> str:
    """The saved state of an entry file, as the editor opened it (U-04)."""
    return hashlib.sha256(file.read_bytes()).hexdigest()

def _require_unchanged_entry(data: dict[str, Any], original_slug: str, old_file: Path) -> None:
    """Refuse a save made from a state of the entry that is no longer saved.

    The editor sends the revision it opened. Another window, or another program,
    may have saved the entry since; writing the older form over it lost that
    text without a word (U-04). A caller without a revision saves as before.
    """
    from .domain import require_string_field
    from .i18n import _
    base = require_string_field(data, 'base_revision', 'base_revision', default='', max_length=128)
    if not original_slug or not base:
        return
    current = content_revision(old_file) if old_file.is_file() else ''
    if current != base:
        raise ValueError(_('This entry was changed elsewhere after it was opened here, in another window or another program. Nothing was saved; your text is still in the editor. Copy what you need, open the entry again and add your changes there.'))

def _write_entry_files(project: Path, target: Path, text: str, old: Path | None, site_text: str | None, tags_text: str | None = None) -> None:
    """Write a saved post or page; a rename as one crash-safe unit.

    A rename writes the new file, removes the old one and moves the menu links
    along. Done one after the other, a killed process left the menu on the old
    address for good (U-05). The journal the tag and category moves use rolls
    such a change forward on the next start, with an allow-list of its own.
    """
    from .archive_io import atomic_write_text
    from .archives import require_backup_room
    from .persistence import _commit_taxonomy_operation
    removed = old if old is not None and old.exists() and old != target else None
    # A saved post or page that lets the project grow past a backup is refused, one that shrinks it never (RN-05, NN-03).
    changes = {target.relative_to(project).as_posix(): len(text.encode('utf-8')), **({removed.relative_to(project).as_posix(): None} if removed else {})}
    for name, written in (('site.json', site_text), ('tags.json', tags_text)):
        if written is not None:
            changes[name] = len(written.encode('utf-8'))
    require_backup_room(project, changes)
    if removed is None and site_text is None:
        atomic_write_text(target, text)
        return
    files = {target.relative_to(project).as_posix(): text}
    if site_text is not None:
        files['site.json'] = site_text
    _commit_taxonomy_operation(project, files, [removed.relative_to(project).as_posix()] if removed is not None else [], op='rename')

@_synchronized
def save_post(project: Path | str, data: dict[str, Any]) -> dict[str, Any]:
    from .archive_io import require_portable_slug
    from .config import explicit_yes, project_path, read_site_config
    from .defaults import PRIVATE_STATUSES
    from .foreign_forms import kept_unreadable_date
    from .domain import entry_slug
    from .domain import clean_bing_robots, clean_optional_robots, clean_robots, clean_status, file_modified_timestamp, join_tag_values, normalize_datetime, normalize_user_datetime, now_timestamp, parse_frontmatter, parse_tags_strict, require_contained_path, require_http_url_or_empty, require_mapping, require_optional_boolish, require_public_asset_url_or_empty, require_string_field, serialize_frontmatter, slugify
    from .i18n import _
    from .locking import _build_process_lock
    from .markdown import missing_media_marker_count
    from .moved_links import links_left_behind
    from .persistence import _recover_project_transactions
    from .routing import post_url
    from .taxonomy import _tag_registry_text, canonical_tag_names, ensure_state_files_valid_for_mutation, sync_used_tags_to_registry, synced_tag_registry
    from .archive_io import _restore_file_snapshot, _snapshot_files
    data = require_mapping(data, _('Post data'))
    require_optional_boolish(data, 'editing_existing')
    project = project_path(project)
    content_dir = project / 'content'
    require_contained_path(project, content_dir, content_dir)
    content_dir.mkdir(parents=True, exist_ok=True)
    title = require_string_field(data, 'title', _('Title'), default=_('Untitled post'), allow_empty=False, max_length=2000000)
    slug = require_portable_slug(entry_slug(require_string_field(data, 'slug', 'Slug', default='', max_length=160), title), _('Post slug'))
    original_slug = slugify(require_string_field(data, 'original_slug', _('Original slug'), default='', max_length=160)) if is_editing_existing(data) else ''
    date = normalize_user_datetime(data.get('date'), field=_('Date'), fallback=now_timestamp())
    modified = now_timestamp()
    status = clean_status(data.get('status'), 'entwurf')
    summary = require_string_field(data, 'summary', _('Summary'), default='', max_length=2000000)
    featured_image = require_public_asset_url_or_empty(require_string_field(data, 'featured_image', _('Featured image'), default='', max_length=2048), _('Featured image'))
    image = require_public_asset_url_or_empty(require_string_field(data, 'image', _('Image'), default='', max_length=2048), _('Image'))
    category = require_string_field(data, 'category', _('Category'), default='', max_length=160)
    if category:
        require_portable_slug(slugify(category), _('Category'))
    tags = parse_tags_strict(data.get('tags') or '')
    body = require_string_field(data, 'body', _('Content'), default='', max_length=16 * 1024 * 1024).strip('\n')  # checked below (WS-001)
    robots_value = clean_robots(data.get('robots'), allow_inherit=True)
    crawler_default, bing_default = ('inherit', 'inherit') if robots_value == 'inherit' else ('off', 'none')
    with _build_process_lock(project):
        _recover_project_transactions(project)
        ensure_state_files_valid_for_mutation(project)
        old_meta, _old_body = {}, ''
        old_file = _content_file_for_slug(project, 'posts', original_slug) if original_slug else None
        if original_slug and old_file is None:
            raise ValueError(_('The original post was not found. Please reload the list and try again.'))
        old_file = old_file or content_dir / f'{original_slug}.md'
        _require_unchanged_entry(data, original_slug, old_file)
        if old_file.exists():
            try:
                # Read like opening does; read strictly as UTF-8, a file with a
                # BOM or in Latin-1 lost its whole head here (GP-A01).
                old_meta, _old_body = parse_frontmatter(_read_content_text(old_file))
            except Exception:
                old_meta = {}
        date = kept_unreadable_date(data.get('date'), old_meta.get('date')) or date
        for _key, _label, _limit in (('title', _('Title'), 300), ('summary', _('Summary'), 2000), ('body', _('Content'), 2000000)):  # a text imported longer stays savable (WS-001)
            require_string_field({'title': title, 'summary': summary, 'body': body}, _key, _label, max_length=_limit, kept=_old_body if _key == 'body' else old_meta.get(_key))
        # A tag has one identity project-wide, so a second spelling of a known
        # tag is stored as that tag rather than beside it. Keeping both made the
        # registry show one tag while the build saw two, and both claimed the
        # same URL.
        tags = canonical_tag_names(project, tags)
        # The editor has no author field and sends none; an author of the post
        # itself, imported or written by hand, was cleared at the first edit
        # (A-01). Only an author sent along, even an empty one, replaces it.
        author_source = data if 'author' in data else {'author': old_meta.get('author', '')}
        meta = {'title': title, 'date': date, 'modified': modified, 'category': category, 'tags': join_tag_values(tags), 'status': status, 'summary': summary, 'featured_image': featured_image, 'image': image, 'slug': slug, 'seo_title': require_string_field(data, 'seo_title', _('SEO title'), default='', max_length=300, kept=old_meta.get('seo_title')), 'meta_description': require_string_field(data, 'meta_description', _('Meta description'), default='', max_length=1000, kept=old_meta.get('meta_description')), 'canonical': require_http_url_or_empty(data.get('canonical'), _('Canonical URL')), 'robots': robots_value, 'googlebot_robots': clean_optional_robots(data.get('googlebot_robots', crawler_default), allow_inherit=True), 'googlebot_news_robots': clean_optional_robots(data.get('googlebot_news_robots', crawler_default), allow_inherit=True), 'bing_robots': clean_bing_robots(data.get('bing_robots', bing_default), allow_inherit=True), 'author': require_string_field(author_source, 'author', _('Author'), default='', max_length=200, kept=old_meta.get('author'))}
        # Like the author: an alt text not sent along stays as it was.
        alt_source = data if 'image_alt' in data else {'image_alt': old_meta.get('image_alt', '')}
        image_alt = require_string_field(alt_source, 'image_alt', _('Alt text of the preview image'), default='', max_length=500, kept=old_meta.get('image_alt')).strip()
        if image_alt:
            meta['image_alt'] = image_alt
        # The caption of the featured image, one line (FB-1); like the alt text it stays when not sent along.
        caption_source = data if 'featured_image_caption' in data else {'featured_image_caption': old_meta.get('featured_image_caption', '')}
        caption = ' '.join(require_string_field(caption_source, 'featured_image_caption', _('Caption of the featured image'), default='', max_length=1000, kept=old_meta.get('featured_image_caption')).split())
        if caption:
            meta['featured_image_caption'] = caption
        # The position in a category sorted by own order (empty: none). Like
        # the alt text it stays as it was when it is not sent along.
        order_source = data if 'sort_order' in data else {'sort_order': old_meta.get('sort_order', '')}
        post_order = require_string_field(order_source, 'sort_order', _('Position in the category'), default='', max_length=10).strip()
        if post_order and not re.fullmatch('-?\\d{1,6}', post_order):
            raise ValueError(_('The position in the category must be a whole number.'))
        if post_order:
            meta['sort_order'] = post_order
        for _key in ('source_status', 'import_source'):
            _value_source = data.get(_key) if data.get(_key) not in (None, '') else old_meta.get(_key, '')
            _value = require_string_field({_key: _value_source}, _key, _key, default='', max_length=120).strip()
            if _value:
                meta[_key] = _value
        if status in PRIVATE_STATUSES and (explicit_yes(data.get('needs_review')) or explicit_yes(old_meta.get('needs_review')) or meta.get('source_status') or meta.get('import_source') or missing_media_marker_count(body)):
            meta['needs_review'] = 'yes'
        for key, value in old_meta.items():
            if key not in meta and key not in ('needs_review', 'image_alt', 'featured_image_caption', 'sort_order') and (not key.startswith('trash_')):
                meta[key] = value
        validate_post_save(project, data, slug=slug, original_slug=original_slug, status=status, title=title, date=date, category=category, tags=tags)
        target = require_contained_path(project, content_dir, content_dir / f'{slug}.md')
        old = old_file if original_slug else None
        snapshot = _snapshot_files([target, old or target, project / 'site.json', project / 'tags.json', project / 'trash' / 'trash.json'])
        try:
            site_text = moved = None
            if original_slug:
                config = read_site_config(project)
                old_post = {'slug': slugify(str(old_meta.get('slug') or '') or original_slug), 'date': normalize_datetime(str(old_meta.get('date') or '') or file_modified_timestamp(old_file), fallback=date), 'category': str(old_meta.get('category') or '').strip()}  # without a date, that of its file (NE-01)
                moved = (post_url(config, old_post), post_url(config, {'slug': slug, 'date': date, 'category': category}))
                site_text = _rewrite_menu_references_for_path(project, *moved, write=False)
            # The tags new to the registry count too: it grows after the post is written (T-04, D-03).
            _write_entry_files(project, target, serialize_frontmatter(meta, body), old, site_text, _tag_registry_text(project, synced_tag_registry(project, tags, posts=())))
            sync_used_tags_to_registry(project)
            # Texts that still link to the old address are named, not changed (TP-4).
            return links_left_behind(project, get_post(project, slug, saved=True) or {'slug': slug, 'title': title}, moved)
        except BaseException:
            _restore_file_snapshot(snapshot, project)
            raise

def require_entry_slug(value: Any, kind: str) -> str:
    """The slug a delete request names; a request without one changes
    nothing, it does not fall back to "beitrag" (F03)."""
    from .i18n import _
    if not isinstance(value, str) or not value.strip():
        raise ValueError(_('Which post to delete is missing.') if kind == 'posts' else _('Which page to delete is missing.'))
    return value

def _content_file_for_slug(project: Path | str, kind: str, slug: str, *, trust_direct: bool=False) -> Path | None:
    """Resolve the Markdown file for a slug, even with a frontmatter mismatch.

    The slug is the one the list shows, derived as on load. The file named
    after it is not taken on its own: with a frontmatter slug set by hand it
    may hold another entry, which was then opened, saved or moved to the trash
    in its place (F02). Two files with the same slug are named, not guessed.
    An empty slug finds nothing: slugify() makes "beitrag" of it, and a delete
    request without one moved that entry to the trash (F03). ``trust_direct``
    hands over the file named after the slug unread: opening checks its slug
    in the one reading that also gives the text and the revision (GP-U1).
    """
    from .config import project_path
    from .domain import slugify
    from .i18n import _
    project = project_path(project)
    if not str(slug or '').strip():
        return None
    slug = slugify(slug)
    folder = project / 'content' if kind == 'posts' else pages_dir(project)
    direct = folder / f'{slug}.md'
    if trust_direct and direct.is_file():
        return direct
    # Always through the list, the file named after the slug too: another
    # file with the same slug was passed over and the named one taken
    # without a word (N3B-01). The list is cached.
    return _only_file_with_slug(project, kind, slug)

def _only_file_with_slug(project: Path, kind: str, slug: str) -> Path | None:
    """The one file whose entry has ``slug``; two of them are named, not guessed."""
    from .i18n import _
    folder = project / 'content' if kind == 'posts' else pages_dir(project)
    items = load_posts(project) if kind == 'posts' else load_pages(project)
    found = [folder / str(item.get('file') or '') for item in items if item.get('slug') == slug]
    found = [candidate for candidate in found if candidate.is_file()]
    if len(found) > 1:
        raise ValueError(_('Several files use the slug “{slug}”: {files}. Give one of them another slug first.').format(slug=slug, files=', '.join(sorted(candidate.name for candidate in found))))
    return found[0] if found else None

@_synchronized
def delete_post(project: Path | str, slug: str) -> bool:
    """Move a post into the trash as one crash-safe unit (UFG01).

    The journal writes the trash file, trash.json with the post's slug turned
    into its trash file and site.json without its menu links, then removes the
    post. Done one after the other, a kill after the move left tags and
    categories in the trash naming the post by a slug a new post could take."""
    from .config import _compute_site_document, _portable_note_created, project_path, read_site_config
    from .domain import require_contained_path
    from .head_fields import head_with_fields
    from .locking import _build_process_lock
    from .persistence import _commit_taxonomy_operation, _recover_project_transactions
    from .routing import post_url
    from .trash import trash_kind_dir, unique_trash_target
    project = project_path(project)
    with _build_process_lock(project):
        _recover_project_transactions(project)
        file = _content_file_for_slug(project, 'posts', slug)
        if file is None:
            return False
        original_raw = _read_content_text(file)
        post = _post_from_file(file)
        config = read_site_config(project)
        old_public_url = post_url(config, post)
        config_without_links, references = _remove_menu_references_for_path(project, old_public_url)
        folder = trash_kind_dir(project, 'post')
        # A linked trash folder would carry the post out of the project (W-03).
        require_contained_path(project, folder, folder)
        folder.mkdir(parents=True, exist_ok=True)
        require_contained_path(project, folder, folder)
        target = unique_trash_target(folder, file.name)
        trash_raw = original_raw
        files: dict[str, str] = {}
        if references:
            trash_raw = head_with_fields(original_raw, {'trash_menu_references': json.dumps(references, ensure_ascii=False, separators=(',', ':')),  # line by line (AP-74)
                                                        'trash_public_url': old_public_url, 'trash_base_url': str(config.get('base_url') or '')}, file.name)
            files['site.json'] = _compute_site_document(project, config_without_links)
        files[target.relative_to(project).as_posix()] = trash_raw  # with the date of its file, as a page (WA-05)
        _commit_taxonomy_operation(project, files, [file.relative_to(project).as_posix()], op='delete', dates={target.relative_to(project).as_posix(): file.stat().st_mtime})
        _portable_note_created(target)
    return True

def get_post(project: Path | str, slug: str, *, saved: bool=False) -> dict[str, Any] | None:
    """The post with ``slug``, text and revision from one reading (GP-U1).
    A slug in two files is named, not guessed (N3B-01); a save that just
    checked its slug passes ``saved`` and skips the second look."""
    from .config import project_path, read_site_config
    project = project_path(project)
    file = _content_file_for_slug(project, 'posts', slug, trust_direct=True)
    if file is None:
        return None
    try:
        wpm = int(read_site_config(project).get('reading_wpm') or 200)
    except Exception:
        wpm = 200
    raw, revision = _read_entry(file)
    post = _post_from_file(file, wpm, raw)
    if post.get('slug') != _requested_slug(slug) or (not saved and _only_file_with_slug(project, 'posts', post['slug']) != file):
        # The file named after the slug holds another entry (F02).
        file = _content_file_for_slug(project, 'posts', slug)
        if file is None:
            return None
        raw, revision = _read_entry(file)
        post = _post_from_file(file, wpm, raw)
    return {**post, 'revision': revision}

def _requested_slug(slug: Any) -> str:
    from .domain import slugify
    return slugify(slug)

def pages_dir(project: Path | str) -> Path:
    from .config import project_path
    d = project_path(project) / 'pages'
    d.mkdir(parents=True, exist_ok=True)
    return d

def _page_from_file(file: Path, raw: str | None=None) -> dict[str, Any]:
    from .config import explicit_yes
    from .defaults import PRIVATE_STATUSES
    from .domain import file_modified_timestamp, normalize_datetime, normalize_loaded_bing_robots, normalize_loaded_optional_robots, normalize_loaded_robots, normalize_loaded_status, parse_frontmatter, slugify
    from .markdown import missing_media_marker_count
    raw = _read_content_text(file) if raw is None else raw
    meta, body = parse_frontmatter(raw)
    title = meta.get('title') or file.stem.replace('-', ' ').title()
    slug = slugify(meta.get('slug') or file.stem)
    status = normalize_loaded_status(meta.get('status'), default='entwurf')
    raw_date = meta.get('date') or file_modified_timestamp(file)
    date = normalize_datetime(raw_date)
    raw_modified = meta.get('modified') or raw_date
    modified = normalize_datetime(raw_modified, fallback=date)
    summary = meta.get('summary', '')
    source_status = str(meta.get('source_status') or '').strip()
    import_source = str(meta.get('import_source') or '').strip()
    missing_media_count = missing_media_marker_count(f'{body}\n\n{summary}')
    needs_review = status in PRIVATE_STATUSES and (explicit_yes(meta.get('needs_review')) or bool(source_status or import_source or missing_media_count))
    return {'date_unreadable': _unreadable_date_value(raw_date), 'modified_unreadable': _unreadable_date_value(meta.get('modified')), 'title': title, 'slug': slug, 'date': date, 'modified': modified, 'display_date': display_date(date), 'display_datetime': _shown_timestamp(raw_date, date), 'display_modified': display_date(modified), 'display_modified_datetime': _shown_timestamp(raw_modified, modified), 'status': status, 'summary': summary, 'image': meta.get('image', ''), 'image_alt': meta.get('image_alt', '').strip(), 'body': body, 'file': file.name, 'path': str(file), 'seo_title': meta.get('seo_title', ''), 'meta_description': meta.get('meta_description', ''), 'canonical': meta.get('canonical', ''), 'robots': normalize_loaded_robots(meta.get('robots', 'index,follow'), allow_inherit=True), 'googlebot_robots': normalize_loaded_optional_robots(meta.get('googlebot_robots', 'inherit' if str(meta.get('robots') or '').strip().lower() == 'inherit' else 'off'), allow_inherit=True), 'googlebot_news_robots': normalize_loaded_optional_robots(meta.get('googlebot_news_robots', 'inherit' if str(meta.get('robots') or '').strip().lower() == 'inherit' else 'off'), allow_inherit=True), 'bing_robots': normalize_loaded_bing_robots(meta.get('bing_robots', 'inherit' if str(meta.get('robots') or '').strip().lower() == 'inherit' else 'none'), allow_inherit=True), 'show_in_menu': meta.get('show_in_menu', 'no'), 'menu_label': meta.get('menu_label', title), 'sort_order': meta.get('sort_order', '100'), 'source_status': source_status, 'import_source': import_source, 'needs_review': needs_review, 'missing_media': missing_media_count > 0, 'missing_media_count': missing_media_count}

def load_pages(project: Path | str) -> list[dict[str, Any]]:
    from .media import markdown_files
    folder = pages_dir(project)

    def key(p: dict[str, Any]) -> tuple[int, str]:
        try:
            order = int(p.get('sort_order') or 100)
        except Exception:
            order = 100
        return (order, p.get('title', '').lower())

    def order(pages: list[dict[str, Any]]) -> list[dict[str, Any]]:
        pages.sort(key=key)
        return pages
    return _cached_content(folder, 0, lambda: [file for file in markdown_files(folder) if file.is_file()], _page_from_file, order)  # as posts (NE-03)

def public_pages(pages: list[dict[str, Any]]) -> list[dict[str, Any]]:
    from .defaults import PRIVATE_STATUSES
    return [p for p in pages if p.get('status') not in PRIVATE_STATUSES]

def content_slug_sets(project: Path | str) -> dict[str, set[str]]:
    """Project-wide slug sets for data-loss protection.

    Posts and pages do live in separate folders, but slugs are the
    human-readable content identity in the UI and often also part of the
    public URL. Therefore we treat a slug as taken across both content types.
    This prevents silent overwrites and later
    URL/import collisions.
    """
    return {'posts': {str(p.get('slug') or '').strip() for p in load_posts(project) if str(p.get('slug') or '').strip()}, 'pages': {str(p.get('slug') or '').strip() for p in load_pages(project) if str(p.get('slug') or '').strip()}}

def content_slug_set(project: Path | str) -> set[str]:
    sets = content_slug_sets(project)
    taken = set(sets.get('posts', set())) | set(sets.get('pages', set()))
    # Writers target "<slug>.md" by file name, but an entry whose frontmatter
    # slug differs from its file name only occupies the frontmatter slug here.
    # Whoever claims the bare file name next would silently replace that file,
    # so the file stem counts as taken alongside the slug.
    for item in (*load_posts(project), *load_pages(project)):
        stem = Path(str(item.get('file') or '')).stem.strip()
        if stem:
            taken.add(stem)
    return taken

def content_slug_owner(project: Path | str, slug: str, *, exclude_kind: str='', exclude_slug: str='', posts: list[dict[str, Any]] | None=None, pages: list[dict[str, Any]] | None=None) -> dict[str, str] | None:
    from .domain import slugify
    from .i18n import _
    slug = slugify(slug)
    exclude_slug = slugify(exclude_slug)
    page_items = load_pages(project) if pages is None else pages
    post_items = load_posts(project) if posts is None else posts
    for page in page_items:
        page_slug = str(page.get('slug') or '')
        if exclude_kind == 'pages' and page_slug == exclude_slug:
            continue
        # The file stem is claimed as well: saving "<slug>.md" would replace
        # this entry's file even when its frontmatter slug differs.
        page_stem = Path(str(page.get('file') or '')).stem
        if page_slug == slug or (page_stem and page_stem == slug):
            return {'kind': 'pages', 'label': _('page'), 'title': str(page.get('title') or slug), 'slug': slug}
    for post in post_items:
        post_slug = str(post.get('slug') or '')
        if exclude_kind == 'posts' and post_slug == exclude_slug:
            continue
        post_stem = Path(str(post.get('file') or '')).stem
        if post_slug == slug or (post_stem and post_stem == slug):
            return {'kind': 'posts', 'label': _('post'), 'title': str(post.get('title') or slug), 'slug': slug}
    return None

def ensure_content_slug_available(project: Path | str, slug: str, *, kind: str, original_slug: str='', posts: list[dict[str, Any]] | None=None, pages: list[dict[str, Any]] | None=None) -> None:
    from .i18n import _
    owner = content_slug_owner(project, slug, exclude_kind=kind, exclude_slug=original_slug, posts=posts, pages=pages)
    if owner:
        article = 'dem' if owner.get('kind') == 'posts' else 'der'
        raise ValueError(_('The slug “{slug}” is already used by the {label} “{title}”.').format(slug=slug, article=article, label=owner.get('label'), title=owner.get('title')))
STRUCTURE_PATH_DEFAULTS = {'post_section_slug': 'blog', 'category_slug': 'kategorien', 'tags_slug': 'tags', 'archive_slug': 'archiv', 'search_slug': 'suche', 'pagination_slug': 'seite'}
RESERVED_TOP_LEVEL = {'assets', 'images', 'downloads', 'feed.xml', 'sitemap.xml', 'robots.txt', '404', 'werkstatt', 'admin', 'api', 'site', 'public'}

def is_public_status(status: str) -> bool:
    from .defaults import PRIVATE_STATUSES
    return str(status or '').strip().lower() not in PRIVATE_STATUSES

def is_editing_existing(data: dict[str, Any]) -> bool:
    return str(data.get('editing_existing') or '').strip().lower() in {'1', 'true', 'yes', 'ja'}

def normalize_public_url(value: str) -> str:
    value = str(value or '/').strip()
    if not value.startswith('/'):
        value = '/' + value
    if not Path(value).suffix and (not value.endswith('/')):
        value += '/'
    return value

def _same_public_url(a: str, b: str) -> bool:
    return normalize_public_url(a) == normalize_public_url(b)

def validate_post_save(project: Path | str, data: dict[str, Any], *, slug: str, original_slug: str, status: str, title: str, date: str, category: str, tags: list[str] | None=None) -> None:
    from .config import project_path, read_site_config
    from .i18n import _
    from .routing import post_url, system_path_at
    project = project_path(project)
    config = read_site_config(project)
    posts = load_posts(project)
    pages = load_pages(project)
    if original_slug and _content_file_for_slug(project, 'posts', original_slug) is None:
        raise ValueError(_('The original post was not found. Please reload the list and try again.'))
    ensure_content_slug_available(project, slug, kind='posts', original_slug=original_slug, posts=posts, pages=pages)
    for post in posts:
        if post.get('slug') == slug and (not original_slug or post.get('slug') != original_slug):
            raise ValueError(_('The slug “{slug}” is already used by another post.').format(slug=slug))
    if not is_public_status(status):
        return
    candidate = {'slug': slug, 'title': title, 'date': date, 'category': category}
    candidate_url = post_url(config, candidate)
    held = system_path_at(config, candidate_url, 'posts')
    if held:
        raise ValueError(_('This URL ({url}) uses the reserved system path “{segment}”.').format(url=candidate_url, segment=held))
    for page in public_pages(pages):
        if _same_public_url(candidate_url, f"/{page.get('slug')}/"):
            raise ValueError(_('This URL ({url}) is already used by the page “{title}”.').format(url=candidate_url, title=page.get('title')))
    for post in public_posts(posts):
        if post.get('slug') == original_slug:
            continue
        if _same_public_url(candidate_url, post_url(config, post)):
            raise ValueError(_('This URL ({url}) is already used by the post “{title}”.').format(url=candidate_url, title=post.get('title')))
    _refuse_new_route_collisions(project, config, (posts, pages), ([{**candidate, 'status': status, 'tags': list(tags or [])}, *(post for post in posts if post.get('slug') != original_slug)], pages))

def _refuse_new_route_collisions(project: Path, config: dict[str, Any], before: tuple[list[dict[str, Any]], list[dict[str, Any]]], after: tuple[list[dict[str, Any]], list[dict[str, Any]]], *, config_after: dict[str, Any] | None=None) -> None:
    from .i18n import _
    from .site_build import new_route_collisions
    conflicts = new_route_collisions(project, config, before, after, config_after=config_after)
    if conflicts:
        raise ValueError(_('The next build would stop at this: {detail}').format(detail=conflicts[0]))

def _refuse_category_change_collisions(project: Path | str, target: str, *, old_keys: Any=(), slugs: Any=(), config_after: dict[str, Any] | None=None) -> None:
    """Refuse a category change the next build would stop at: the posts of the
    categories ``old_keys`` and the posts ``slugs`` get ``target`` in the probe.
    Saving and renaming had the probe, merging and restoring went around it (N3-B)."""
    from .config import project_path, read_site_config
    from .routing import refuse_posts_newly_on_system_paths
    from .taxonomy import taxonomy_name_key
    project = project_path(project)
    posts, pages, keys, names = load_posts(project), load_pages(project), set(old_keys), set(slugs)
    changed = [{**post, 'category': target} if taxonomy_name_key(post.get('category')) in keys or post.get('slug') in names else post for post in posts]
    refuse_posts_newly_on_system_paths(read_site_config(project), posts, changed)
    _refuse_new_route_collisions(project, read_site_config(project), (posts, pages), (changed, pages), config_after=config_after)

def validate_page_save(project: Path | str, data: dict[str, Any], *, slug: str, original_slug: str, status: str, title: str, config_after: dict[str, Any] | None=None) -> None:
    from .config import project_path, read_site_config, yes
    from .i18n import _
    from .routing import archive_url, post_index_url, post_url, system_path_at
    project = project_path(project)
    config = read_site_config(project)
    posts = load_posts(project)
    pages = load_pages(project)
    if original_slug and _content_file_for_slug(project, 'pages', original_slug) is None:
        raise ValueError(_('The original page was not found. Please reload the list and try again.'))
    ensure_content_slug_available(project, slug, kind='pages', original_slug=original_slug, posts=posts, pages=pages)
    for page in pages:
        if page.get('slug') == slug and (not original_slug or page.get('slug') != original_slug):
            raise ValueError(_('The slug “{slug}” is already used by another page.').format(slug=slug))
    if not is_public_status(status):
        from .site_build import refuse_home_page_removal_conflicts
        refuse_home_page_removal_conflicts(project, config, original_slug)
        return
    candidate_url = f'/{slug}/'
    # The post index keeps its own message below (N9-3: only paths really used count).
    if system_path_at(config, candidate_url, 'posts'):
        raise ValueError(_('The slug “{slug}” is reserved for system paths.').format(slug=slug))
    if _same_public_url(candidate_url, '/'):
        raise ValueError(_('The slug must not overwrite the home page.'))
    if yes(config.get('post_index_enabled')) and _same_public_url(candidate_url, post_index_url(config)):
        raise ValueError(_('This URL ({url}) is already used by the post index.').format(url=candidate_url))
    if yes(config.get('archive_enabled')) and _same_public_url(candidate_url, archive_url(config)):
        raise ValueError(_('This URL ({url}) is already used by the archive.').format(url=candidate_url))
    for post in public_posts(posts):
        if _same_public_url(candidate_url, post_url(config, post)):
            raise ValueError(_('This URL ({url}) is already used by the post “{title}”.').format(url=candidate_url, title=post.get('title')))
    _refuse_new_route_collisions(project, config, (posts, pages), (posts, [{'slug': slug, 'title': title, 'status': status}, *(page for page in pages if page.get('slug') != original_slug)]), config_after=config_after)

def get_page(project: Path | str, slug: str, *, saved: bool=False) -> dict[str, Any] | None:
    """The page with ``slug``, like get_post."""
    from .config import project_path
    project = project_path(project)
    file = _content_file_for_slug(project, 'pages', slug, trust_direct=True)
    if file is None:
        return None
    raw, revision = _read_entry(file)
    page = _page_from_file(file, raw)
    if page.get('slug') != _requested_slug(slug) or (not saved and _only_file_with_slug(project, 'pages', page['slug']) != file):
        file = _content_file_for_slug(project, 'pages', slug)
        if file is None:
            return None
        raw, revision = _read_entry(file)
        page = _page_from_file(file, raw)
    return {**page, 'revision': revision}

def _menu_url_matches_page_path(config: dict[str, Any], raw_url: Any, page_path: str) -> bool:
    """Return whether a menu URL points to a local page path.

    Relative URLs always belong to the current project. Absolute URLs are only
    considered internal when they use the configured ``base_url`` address,
    including the subfolder it may have. Query strings and fragments do not
    affect the path match. The structure change uses the same reading; this
    one compared the whole path and missed links of a site in a subfolder
    (NAV-R1).
    """
    from .routing import _internal_menu_url_parts
    parts = _internal_menu_url_parts(config, raw_url)
    return bool(parts) and parts[0] == normalize_public_url(page_path)

def _remove_page_menu_references(project: Path | str, slug: str) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """Prepare a config without explicit links to a page and return removed items.

    The returned references contain their original list and index so a page
    restored from the trash can restore its navigation entries as well.
    """
    from .domain import slugify
    return _remove_menu_references_for_path(project, f'/{slugify(slug)}/')

def _remove_menu_references_for_path(project: Path | str, target_path: str) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """Prepare settings without explicit menu links to one local public path."""
    from .config import project_path, read_site_config
    from .routing import _split_menus, system_public_urls
    from .settings_merge import site_rows_shown
    project = project_path(project)
    # The rows with their ids: a link that goes into the trash with its page comes back as the row it was (AP-19).
    config = site_rows_shown(project, read_site_config(project))
    target_path = normalize_public_url(target_path)
    if target_path in system_public_urls(config):
        return (config, [])
    references = _split_menus(config, lambda item: isinstance(item, dict) and _menu_url_matches_page_path(config, item.get('url'), target_path))
    return (config, references)

def _retarget_trash_menu_references(references: Any, *, old_config: dict[str, Any], old_path: str, new_path: str) -> list[dict[str, Any]]:
    """Retarget stored menu references when a restored post now has another URL."""
    from .routing import _internal_menu_url_parts, _menu_url_with_path
    if not isinstance(references, list):
        return []
    old_path = normalize_public_url(old_path)
    new_path = normalize_public_url(new_path)
    clean: list[dict[str, Any]] = []
    for reference in references:
        if not isinstance(reference, dict):
            continue
        updated = copy.deepcopy(reference)
        item = updated.get('item')
        if isinstance(item, dict):
            parts = _internal_menu_url_parts(old_config, item.get('url'))
            if parts:
                path, parsed, absolute, prefix = parts
                if path == old_path:
                    item['url'] = _menu_url_with_path(item.get('url'), parsed, absolute, new_path, prefix)
        clean.append(updated)
    return clean

def _restore_page_menu_references(project: Path | str, references: Any, *, write: bool=True) -> Any:
    """Put menu entries of an entry back from the trash; with write=False the
    new site.json text (None when nothing changes), for a journal commit."""
    from .config import _compute_site_document, project_path, read_site_config, write_site_config
    if not isinstance(references, list) or not references:
        return False if write else None
    project = project_path(project)
    from .settings_merge import site_row_order, site_rows_shown
    config = site_rows_shown(project, read_site_config(project))
    changed = _insert_menu_references(config, references, site_row_order(project))
    if not write:
        return _compute_site_document(project, config) if changed else None
    if changed:
        write_site_config(project, config)
    return changed

def _insert_menu_references(config: dict[str, Any], references: Any, order: Any=None) -> bool:
    """Put menu entries from the trash back at their place in ``config``; an entry the menu holds again already is not
    doubled. Each goes where the menu remembers it stood (``order``: settings_merge.rows_order), else between the items it
    stood between, as far as they are there (NTG-R4). Held again already is an entry for which the menu has an item of its
    own that shows the same - one item for one entry, and not one that came back with it: by text and link alone the second
    of two entries to the same page counted as held with the first one back, and was lost with its options (AP-25) - or the
    row with the id of the entry: saved with a new link meanwhile, it came back beside itself (AP-37)."""
    from .routing import _menu_insert_index
    from .settings_merge import row_back, row_place, rows_held, same_row, shows_same
    changed = False
    placed: list[Any] = []
    held: list[Any] = rows_held(config, references)
    for reference in sorted((r for r in (references if isinstance(references, list) else []) if isinstance(r, dict)), key=lambda r: (str(r.get('menu_key') or ''), int(r.get('index') or 0))):
        menu_key = str(reference.get('menu_key') or '')
        if menu_key not in {'menu', 'footer_menu', 'widget_menu'}:
            continue
        item = reference.get('item')
        if not isinstance(item, dict):
            continue
        menu = list(config.get(menu_key) or [])
        again = next((existing for existing in menu if isinstance(existing, dict) and (same_row(existing, item) or (shows_same(existing, item) and not any((existing is other for other in placed + held))))), None)
        if again is not None:
            held.append(again)
            continue
        restored = row_back(menu, copy.deepcopy(item))
        place = row_place(menu, restored, (order or {}).get(menu_key) if isinstance(order, dict) else None)
        menu.insert(_menu_insert_index(menu, reference, placed) if place is None else place, restored)
        placed.append(restored)
        config[menu_key] = menu
        changed = True
    return changed

def _rewrite_page_menu_references(project: Path | str, old_slug: str, new_slug: str, *, write: bool=True) -> Any:
    """Keep explicit internal menu links valid when a page slug changes.

    Automatic page links already follow the page slug. Explicit header/footer/widget
    menu items store a URL, so without this rewrite they would silently point to the
    removed old path after a page rename. External URLs are only rewritten when they
    use the configured site base URL. Query strings and fragments are preserved.
    """
    from .domain import slugify
    old_slug = slugify(old_slug)
    new_slug = slugify(new_slug)
    if not old_slug or not new_slug or old_slug == new_slug:
        return False if write else None
    return _rewrite_menu_references_for_path(project, f'/{old_slug}/', f'/{new_slug}/', write=write)

def _rewrite_menu_references_for_path(project: Path | str, old_path: str, new_path: str, *, write: bool=True) -> Any:
    """Rewrite explicit menu links from a local public path to a new one.

    With ``write=False`` nothing is written: the result is the new site.json
    text, or None when no link changes, for a caller that commits it together
    with other files (U-05).
    """
    from .config import _compute_site_document, project_path, read_site_config, write_site_config
    from .routing import _internal_menu_url_parts, _menu_url_with_path, system_public_urls
    project = project_path(project)
    from .settings_merge import site_rows_shown
    config = site_rows_shown(project, read_site_config(project))
    old_path = normalize_public_url(old_path)
    new_path = normalize_public_url(new_path)
    # A link to the archive is no link to a draft named "archiv" (FT-28).
    if old_path == new_path or old_path in system_public_urls(config):
        return False if write else None
    changed = False
    for menu_key in ('menu', 'footer_menu', 'widget_menu'):
        items = config.get(menu_key)
        if not isinstance(items, list):
            continue
        for item in items:
            if not isinstance(item, dict):
                continue
            raw = str(item.get('url') or '').strip()
            parts = _internal_menu_url_parts(config, raw)
            if not parts or parts[0] != old_path:
                continue
            _path, parsed, absolute, prefix = parts
            # The subfolder of the base URL goes back in front (NAV-R1).
            item['url'] = _menu_url_with_path(raw, parsed, absolute, new_path, prefix)
            changed = True
    home = str(config.get('home_page') or '').strip()
    if home and normalize_public_url(f'/{home}/') == old_path and '/' not in new_path.strip('/'):
        # The home page follows its slug; it fell back to the posts without a word (N2-5).
        config['home_page'] = new_path.strip('/')
        changed = True
    if not write:
        return _compute_site_document(project, config) if changed else None
    if changed:
        write_site_config(project, config)
    return changed

MENU_LABEL_MAX_LENGTH = 200

def page_menu_label(data: dict[str, Any], title: str, kept: Any=None) -> str:
    """The menu label of a page: as typed, or made of its title. A title may
    have 300 characters, a label 200; the label the editor fills in from a long
    title refused the page, its menu link switched off or not (W-04). Made of
    the title, it takes the first 200."""
    from .domain import require_string_field
    from .i18n import _
    automatic = title[:MENU_LABEL_MAX_LENGTH]
    sent = data.get('menu_label')
    if sent is None or (isinstance(sent, str) and sent.replace('\x00', '').replace('\r', '').strip() in ('', title.strip())):
        return automatic
    return require_string_field(data, 'menu_label', _('Menu label'), default='', max_length=MENU_LABEL_MAX_LENGTH, kept=kept) or automatic

@_synchronized
def save_page(project: Path | str, data: dict[str, Any]) -> dict[str, Any]:
    from .archive_io import require_portable_slug
    from .config import explicit_yes, project_path
    from .defaults import PRIVATE_STATUSES
    from .foreign_forms import kept_unreadable_date
    from .domain import entry_slug
    from .domain import clean_bing_robots, clean_optional_robots, clean_robots, clean_status, normalize_user_datetime, now_timestamp, parse_frontmatter, require_contained_path, require_http_url_or_empty, require_mapping, require_optional_boolish, require_public_asset_url_or_empty, require_string_field, serialize_frontmatter, slugify
    from .i18n import _
    from .locking import _build_process_lock
    from .markdown import missing_media_marker_count
    from .moved_links import links_left_behind
    from .persistence import _recover_project_transactions
    from .taxonomy import ensure_state_files_valid_for_mutation
    from .archive_io import _restore_file_snapshot, _snapshot_files
    data = require_mapping(data, _('Page data'))
    require_optional_boolish(data, 'editing_existing')
    project = project_path(project)
    require_contained_path(project, project / 'pages', project / 'pages')
    title = require_string_field(data, 'title', _('Title'), default=_('Untitled page'), allow_empty=False, max_length=2000000)
    slug = require_portable_slug(entry_slug(require_string_field(data, 'slug', 'Slug', default='', max_length=160), title), _('Page slug'))
    original_slug = slugify(require_string_field(data, 'original_slug', _('Original slug'), default='', max_length=160)) if is_editing_existing(data) else ''
    status = clean_status(data.get('status'), 'entwurf')
    body = require_string_field(data, 'body', _('Content'), default='', max_length=16 * 1024 * 1024).strip('\n')  # checked below (WS-001)
    show_in_menu = require_string_field(data, 'show_in_menu', _('Menu display'), default='no', max_length=20).lower()
    if show_in_menu not in {'yes', 'no', 'ja', 'nein', 'true', 'false', '1', '0'}:
        raise ValueError(_('Menu visibility must be yes/no.'))
    sort_order = require_string_field(data, 'sort_order', _('Sort order'), default='100', max_length=10)
    if not re.match('^-?\\d{1,6}$', sort_order):
        raise ValueError(_('Sort order must be a number.'))
    robots_value = clean_robots(data.get('robots'), allow_inherit=True)
    crawler_default, bing_default = ('inherit', 'inherit') if robots_value == 'inherit' else ('off', 'none')
    with _build_process_lock(project):
        _recover_project_transactions(project)
        ensure_state_files_valid_for_mutation(project)
        old_meta, _old_body = {}, ''
        old_file = _content_file_for_slug(project, 'pages', original_slug) if original_slug else None
        if original_slug and old_file is None:
            raise ValueError(_('The original page was not found. Please reload the list and try again.'))
        old_file = old_file or pages_dir(project) / f'{original_slug}.md'
        _require_unchanged_entry(data, original_slug, old_file)
        if old_file.exists():
            try:
                # Read like opening does; read strictly as UTF-8, a file with a
                # BOM or in Latin-1 lost its whole head here (GP-A01).
                old_meta, _old_body = parse_frontmatter(_read_content_text(old_file))
            except Exception:
                old_meta = {}
        date = kept_unreadable_date(data.get('date'), old_meta.get('date')) or normalize_user_datetime(data.get('date'), field=_('Date'), fallback=old_meta.get('date') or now_timestamp())
        modified = now_timestamp()
        for _key, _label, _limit in (('title', _('Title'), 300), ('body', _('Content'), 2000000)):  # a text imported longer stays savable (WS-001)
            require_string_field({'title': title, 'body': body}, _key, _label, max_length=_limit, kept=_old_body if _key == 'body' else old_meta.get(_key))
        meta = {'title': title, 'date': date, 'modified': modified, 'slug': slug, 'status': status, 'summary': require_string_field(data, 'summary', _('Summary'), default='', max_length=2000, kept=old_meta.get('summary')), 'image': require_public_asset_url_or_empty(require_string_field(data, 'image', _('Image'), default='', max_length=2048), _('Image')), 'seo_title': require_string_field(data, 'seo_title', _('SEO title'), default='', max_length=300, kept=old_meta.get('seo_title')), 'meta_description': require_string_field(data, 'meta_description', _('Meta description'), default='', max_length=1000, kept=old_meta.get('meta_description')), 'canonical': require_http_url_or_empty(data.get('canonical'), _('Canonical URL')), 'robots': robots_value, 'googlebot_robots': clean_optional_robots(data.get('googlebot_robots', crawler_default), allow_inherit=True), 'googlebot_news_robots': clean_optional_robots(data.get('googlebot_news_robots', crawler_default), allow_inherit=True), 'bing_robots': clean_bing_robots(data.get('bing_robots', bing_default), allow_inherit=True), 'show_in_menu': 'yes' if show_in_menu in {'yes', 'ja', 'true', '1'} else 'no', 'menu_label': page_menu_label(data, title, old_meta.get('menu_label')), 'sort_order': sort_order}
        # Like the author: an alt text not sent along stays as it was.
        alt_source = data if 'image_alt' in data else {'image_alt': old_meta.get('image_alt', '')}
        image_alt = require_string_field(alt_source, 'image_alt', _('Alt text of the preview image'), default='', max_length=500, kept=old_meta.get('image_alt')).strip()
        if image_alt:
            meta['image_alt'] = image_alt
        for _key in ('source_status', 'import_source'):
            _value_source = data.get(_key) if data.get(_key) not in (None, '') else old_meta.get(_key, '')
            _value = require_string_field({_key: _value_source}, _key, _key, default='', max_length=120).strip()
            if _value:
                meta[_key] = _value
        if status in PRIVATE_STATUSES and (explicit_yes(data.get('needs_review')) or explicit_yes(old_meta.get('needs_review')) or meta.get('source_status') or meta.get('import_source') or missing_media_marker_count(body)):
            meta['needs_review'] = 'yes'
        for key, value in old_meta.items():
            if key not in meta and key not in ('needs_review', 'image_alt') and (not key.startswith('trash_')):
                meta[key] = value
        site_text = _rewrite_page_menu_references(project, original_slug, slug, write=False) if original_slug and original_slug != slug else None
        validate_page_save(project, data, slug=slug, original_slug=original_slug, status=status, title=title,
                           config_after=json.loads(site_text) if site_text is not None else None)
        target = require_contained_path(project, project / 'pages', pages_dir(project) / f'{slug}.md')
        old = old_file if original_slug else None
        snapshot = _snapshot_files([target, old or target, project / 'site.json'])
        try:
            _write_entry_files(project, target, serialize_frontmatter(meta, body), old, site_text)
            return links_left_behind(project, get_page(project, slug, saved=True) or {'slug': slug, 'title': title}, (f'/{original_slug}/', f'/{slug}/') if original_slug else None)
        except BaseException:
            _restore_file_snapshot(snapshot, project)
            raise

TRASH_NAME_RE = re.compile('^(\\d{8}-\\d{4}(?:-[0-9a-f]+)?)__(.+)$')
