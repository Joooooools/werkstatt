# SPDX-License-Identifier: AGPL-3.0-only
# Werkstatt – © 2026 Jools – https://kjojo.de
# GNU AGPL v3 with additional terms under section 7, see LICENSE
"""Pure value normalization, validation, URLs, dates, and front matter."""

from __future__ import annotations


import datetime as _dt


import hashlib
import ipaddress

import re


import unicodedata


from pathlib import Path
from typing import Any
from urllib.parse import ParseResult, unquote, urlsplit

from .defaults import PAGE_STATUSES_PUBLIC, PRIVATE_STATUSES

def require_contained_path(project: Path, root: Path, candidate: Path) -> Path:
    """Keep a write inside the project folder, whatever links that folder holds.

    Werkstatt owns exactly one folder. A link inside a data directory used to
    redirect real writes out of it: uploads and posts landed elsewhere, and
    deleting a media file could move an unrelated outside file into the trash,
    so the original silently vanished from where its owner had put it. The
    project folder itself may legitimately be reached through a link, so only
    the components below it are checked; below that the resolved target has to
    stay under the resolved root.
    """
    from .i18n import _
    project, root, candidate = (Path(project), Path(root), Path(candidate))
    try:
        parts = root.relative_to(project).parts
    except ValueError:
        parts = ()
    current = project
    for part in parts:
        current = current / part
        if current.is_symlink():
            raise ValueError(_('The project folder contains a link where Werkstatt expects a real folder: {path}. Werkstatt only writes inside its own project folder; replace the link with a real folder and try again.').format(path=current.relative_to(project)))
    try:
        candidate.resolve().relative_to(root.resolve())
    except (OSError, ValueError) as exc:
        raise ValueError(_('This path leads outside the project folder and is not used: {path}.').format(path=candidate)) from exc
    return candidate

def require_contained_project_file(project: Path, name: str) -> Path:
    """project/name, refused behind a link out of the project.

    Saving a post checks content/, but the journals rewrote posts, tags.json,
    trash/trash.json and custom.css without that check (W03-R1, WGP-04)."""
    target = Path(project) / Path(name)
    return require_contained_path(project, target.parent, target)

# The folders Werkstatt keeps its data in. backups/, exports/ and imports/ only
# ever receive new files, so they may stay links, for example to another drive.
PROJECT_DATA_FOLDERS = ('content', 'pages', 'static/images', 'static/downloads', 'trash/posts', 'trash/pages',
                        'trash/media/images', 'trash/media/downloads')

def require_real_project_folders(project: Path) -> None:
    """Refuse a change while a data folder of the project is a link.

    The checks of single writers left others behind: through a linked content/,
    pages/, static/ or trash folder, tag and category changes, deleting and
    restoring, CSS, resets and imports still changed files elsewhere, and a
    change refused half-way had already written (WGP-01 to WGP-04). Every change
    therefore asks here first, before it writes anything.
    """
    project = Path(project)
    for folder in PROJECT_DATA_FOLDERS:
        require_contained_path(project, project / folder, project / folder)

def sanitize_filename(name: str) -> str:
    from .archive_io import _is_windows_reserved_component
    raw = unicodedata.normalize('NFC', str(name or '')).replace('/', '-').replace('\\', '-')  # Safari hands names over as NFD (V102-07)
    raw_suffix = Path(raw).suffix
    raw_stem = raw[:-len(raw_suffix)] if raw_suffix else raw
    replacements = {'ä': 'ae', 'ö': 'oe', 'ü': 'ue', 'ß': 'ss', 'Ä': 'Ae', 'Ö': 'Oe', 'Ü': 'Ue', 'æ': 'ae', 'ø': 'oe', 'å': 'a', 'Æ': 'Ae', 'Ø': 'Oe', 'Å': 'A'}

    def ascii_part(value: str, *, allow_dots: bool) -> str:
        for src, dst in replacements.items():
            value = value.replace(src, dst)
        value = unicodedata.normalize('NFKD', value).encode('ascii', 'ignore').decode('ascii')
        allowed = '[^a-zA-Z0-9._ -]' if allow_dots else '[^a-zA-Z0-9_-]'
        value = re.sub(allowed, '', value)
        return re.sub('\\s+', '-', value).strip('.-_ ')
    stem = ascii_part(raw_stem, allow_dots=True) or 'datei'
    suffix = ascii_part(raw_suffix.lstrip('.'), allow_dots=False) if raw_suffix else ''
    portable_candidate = f'{stem}.{suffix}' if suffix else stem
    if _is_windows_reserved_component(portable_candidate):
        stem = 'datei-' + stem
    if not suffix:
        return stem[:120] or 'datei'
    max_stem = max(1, 120 - len(suffix) - 1)
    stem = stem[:max_stem].rstrip('.-_ ') or 'datei'
    return f'{stem}.{suffix}'
# Werkstatt makes a folder of every address, and Windows allows about 260 characters
# for a path. WordPress goes up to 200, Ghost to 191; 150 keeps real addresses and
# leaves room for the project folder. One made from a title stays shorter.
SLUG_MAX_LENGTH = 150
TITLE_SLUG_MAX_LENGTH = 90
# Letters that NFKD does not decompose, so ASCII folding would drop them entirely
# ("Łódź" became "odz"). Cyrillic and Greek get a plain, widely used romanization
# so those languages produce readable slugs instead of nothing at all.
_SLUG_TRANSLITERATION = {
    'ä': 'ae', 'ö': 'oe', 'ü': 'ue', 'ß': 'ss', 'æ': 'ae', 'ø': 'oe', 'å': 'a',
    'ł': 'l', 'đ': 'd', 'ħ': 'h', 'ŧ': 't', 'ı': 'i', 'œ': 'oe', 'ð': 'd', 'þ': 'th',
    'а': 'a', 'б': 'b', 'в': 'v', 'г': 'g', 'д': 'd', 'е': 'e', 'ё': 'e', 'ж': 'zh',
    'з': 'z', 'и': 'i', 'й': 'i', 'к': 'k', 'л': 'l', 'м': 'm', 'н': 'n', 'о': 'o',
    'п': 'p', 'р': 'r', 'с': 's', 'т': 't', 'у': 'u', 'ф': 'f', 'х': 'h', 'ц': 'ts',
    'ч': 'ch', 'ш': 'sh', 'щ': 'shch', 'ъ': '', 'ы': 'y', 'ь': '', 'э': 'e', 'ю': 'yu',
    'я': 'ya', 'є': 'ie', 'і': 'i', 'ї': 'i', 'ґ': 'g',
    'α': 'a', 'β': 'v', 'γ': 'g', 'δ': 'd', 'ε': 'e', 'ζ': 'z', 'η': 'i', 'θ': 'th',
    'ι': 'i', 'κ': 'k', 'λ': 'l', 'μ': 'm', 'ν': 'n', 'ξ': 'x', 'ο': 'o', 'π': 'p',
    'ρ': 'r', 'σ': 's', 'ς': 's', 'τ': 't', 'υ': 'y', 'φ': 'f', 'χ': 'ch', 'ψ': 'ps',
    'ω': 'o',
}

def alphabet_key(value: Any) -> tuple[str, str]:
    """Names in the order of the alphabet: case and accents do not count, so
    "Äpfel" stands beside "Apfel" and not behind "Zwiebel" (FT-6)."""
    folded = unicodedata.normalize('NFKC', str(value or '')).strip().casefold()
    return (''.join(char for char in unicodedata.normalize('NFKD', folded) if not unicodedata.combining(char)), folded)

def slugify_optional(text: str) -> str:
    """Return an ASCII URL slug, but keep an empty result empty.

    Content slugs use :func:`slugify`, whose historical fallback is ``beitrag``.
    Structure paths need their own field-specific fallback, so they use this
    helper and can discard empty/unsupported path segments without inventing a
    misleading ``beitrag`` directory.
    """
    text = str(text or '').strip().lower()
    for src, dst in _SLUG_TRANSLITERATION.items():
        if src in text:
            text = text.replace(src, dst)
    text = unicodedata.normalize('NFKD', text).encode('ascii', 'ignore').decode('ascii')
    text = re.sub('[^a-z0-9]+', '-', text)
    text = re.sub('-+', '-', text).strip('-')
    return text[:SLUG_MAX_LENGTH].strip('-')

def slugify(text: str) -> str:
    """Return a content slug, distinct per title even without ASCII letters.

    Scripts with no romanization here - Chinese, Japanese, Korean, Arabic, Hebrew -
    fold away to nothing, and a shared constant fallback then gave every one of
    them the same slug: the second post in such a language could not be saved at
    all. A short digest of the original text keeps the fallback unique per title
    and stable across saves, so those languages behave like any other.
    """
    slug = slugify_optional(text)
    if slug:
        return slug
    raw = unicodedata.normalize('NFC', str(text or '')).strip()
    if not raw:
        return 'beitrag'
    return 'beitrag-' + hashlib.sha256(raw.encode('utf-8')).hexdigest()[:8]

def url_parts(url: Any, scheme: str='', allow_fragments: bool=True) -> Any:
    """urlparse, but a ";" stays in the path. urlparse splits it off the last
    segment as "parameters", which no web server does with a file: the file
    a;b.png was read as "a", refused locally and left out of the build (WS-04)."""
    # urlsplit keeps the path whole; a ";" at its end, with nothing behind it,
    # was lost as an empty parameter and "tail.png;" served "tail.png" (WS-12).
    split = urlsplit(url, scheme, allow_fragments)
    return ParseResult(split.scheme, split.netloc, split.path, '', split.query, split.fragment)

def safe_urlparse(ref: Any) -> Any:
    """The parts of an address. Text can hold anything: one like http://[broken has none."""
    try:
        return url_parts(str(ref or ''))
    except ValueError:
        return url_parts('')

def import_slug(text: str) -> str:
    """Slugify a slug that came from a foreign export, keeping it portable.

    Windows reserves device names (con, prn, aux, nul, com1…, lpt1…).
    ``save_post``/``save_page`` refuse them outright via require_portable_slug(),
    but an import must not fail just because a foreign blog used one - "con" is
    an ordinary word in Spanish and Italian, "aux" in French. It must not write
    one either: a project holding ``content/con.md`` can no longer be built,
    backed up or exported, so the user cannot even secure their data. The name is
    therefore nudged once, here, at every point where an imported slug is derived.
    """
    from .archive_io import _is_windows_reserved_component
    slug = slugify(text)
    if _is_windows_reserved_component(slug):
        return f'{slug}-import'
    return slug

def entry_slug(typed: str, title: str) -> str:
    """The address of an entry: as typed, or a short one made from its title."""
    return slugify(typed) if typed else slugify(title)[:TITLE_SLUG_MAX_LENGTH].strip('-')

def today() -> str:
    return _dt.date.today().isoformat()

def now_timestamp() -> str:
    return _dt.datetime.now().replace(second=0, microsecond=0).isoformat(timespec='minutes')

def has_time_part(value: Any) -> bool:
    raw = str(value or '').strip()
    return bool(re.search('\\d{1,2}:\\d{2}', raw))

def moment_to_wall_clock(moment: _dt.datetime) -> _dt.datetime:
    """An instant as the wall clock time of this machine.

    Werkstatt stores time without a zone, so an offset has to be applied and
    then dropped. Carrying it along only pushes the decision onto a later
    reader, and readers truncate."""
    if moment.tzinfo is None:
        return moment
    return moment.astimezone().replace(tzinfo=None)

def normalize_datetime(value: Any, fallback: str | None=None) -> str:
    from .foreign_forms import read_datetime_text
    raw = str(value or '').strip()
    if not raw:
        raw = fallback or now_timestamp()
    dt = read_datetime_text(raw)
    if dt is None:
        if fallback is not None:
            return normalize_datetime(fallback)
        dt = _dt.datetime.now().replace(second=0, microsecond=0)
    return dt.isoformat(timespec='minutes')

def normalize_user_datetime(value: Any, *, field: str='', fallback: str | None=None) -> str:
    """Strict date input for UI/API save operations.

    When reading old files, normalize_datetime may be lenient. When saving
    new user input, a broken date must fail visibly so that
    no content is accidentally overwritten with the current time.
    """
    from .i18n import _
    field = field or _('Date')
    if value is None or value == '':
        raw = fallback or now_timestamp()
    elif not isinstance(value, str):
        raise ValueError(_('{field} must be a text in the format YYYY-MM-DD or YYYY-MM-DDTHH:MM.').format(field=field))
    else:
        raw = value.strip()
        if not raw:
            raw = fallback or now_timestamp()
    raw = raw.replace(' ', 'T')
    if re.fullmatch('\\d{4}-\\d{2}-\\d{2}', raw):
        raw += 'T00:00'
    if not re.fullmatch('\\d{4}-\\d{2}-\\d{2}T\\d{2}:\\d{2}', raw):
        raise ValueError(_('{field} is invalid. Expected YYYY-MM-DD or YYYY-MM-DDTHH:MM.').format(field=field))
    try:
        dt = _dt.datetime.fromisoformat(raw)
    except Exception as exc:
        raise ValueError(_('{field} is not a valid calendar date.').format(field=field)) from exc
    return dt.isoformat(timespec='minutes')

def normalize_import_datetime(value: Any, *, fallback: str | None=None) -> str:
    """Date normalization for Markdown imports.

    An empty date field takes ``fallback``, the time of the import, which is
    the same minute for every entry of one import, as WordPress and Ghost do
    for an entry without a date. The time of the file inside the ZIP is not
    used: it usually says when the archive was packed, and ZIP stores it
    without a time zone. A date that cannot be read takes the fallback too;
    without one it is visibly rejected. Whatever Werkstatt can read in a file of
    its own folder counts as readable here too: seconds and a time zone are what
    other programs usually write.
    """
    from .foreign_forms import read_datetime_text
    from .i18n import _
    raw = str(value or '').strip()
    if not raw:
        return normalize_datetime(fallback) if fallback else now_timestamp()
    readable = read_datetime_text(raw)
    if readable is not None:
        return readable.isoformat(timespec='minutes')
    if fallback:
        return normalize_datetime(fallback)
    return normalize_user_datetime(raw, field=_('Import date'))

TAG_SEPARATORS = ',;'


def split_tag_values(value: Any) -> list[str]:
    """Read a front matter tag line, honouring quotes around a single tag.

    Tags are stored as one separated line, so a tag that contains a separator
    itself - "Berlin, Germany" is an ordinary WordPress tag - used to come back
    as two tags, with two registry entries, two tag pages and wrong counts. Such
    a tag is written quoted by :func:`join_tag_values`, and only a *matching*
    pair of quotes counts as one here, so every file written by older versions
    keeps reading exactly as before.
    """
    raw = str(value or '')
    stripped = raw.strip()
    if stripped.startswith('[') and stripped.endswith(']') and len(stripped) >= 2:
        from .foreign_forms import yaml_flow_items  # a YAML list read as YAML reads it: ; \\u00f6 and \\ in it (AP-97)
        items = yaml_flow_items(stripped)  # a single tag starting with "[" is written quoted by join_tag_values
        if items is not None:
            return list(dict.fromkeys(item.strip() for item in items if item.strip()))
        raw = stripped[1:-1]
    out: list[str] = []
    current: list[str] = []
    quote: str | None = None
    index = 0
    while index < len(raw):
        char = raw[index]
        if quote:
            if char == '\\' and index + 1 < len(raw):
                current.append(raw[index + 1])
                index += 2
                continue
            if char == quote:
                quote = None
                index += 1
                continue
            current.append(char)
            index += 1
            continue
        if char in {'"', "'"} and not ''.join(current).strip():
            # A quote only opens a value when nothing but whitespace precedes
            # it, so an apostrophe inside a name stays part of the name.
            closing = _matching_tag_quote(raw, index)
            if closing > index:
                quote = char
                current = []
                index += 1
                continue
        if char in TAG_SEPARATORS:
            out.append(''.join(current))
            current = []
            index += 1
            continue
        current.append(char)
        index += 1
    out.append(''.join(current))
    tags: list[str] = []
    for item in out:
        tag = item.strip()
        if tag and tag not in tags:
            tags.append(tag)
    return tags


def _matching_tag_quote(raw: str, start: int) -> int:
    """Index of the quote that closes the one at ``start``, else ``start``."""
    quote = raw[start]
    index = start + 1
    while index < len(raw):
        if raw[index] == '\\' and index + 1 < len(raw):
            index += 2
            continue
        if raw[index] == quote:
            rest = raw[index + 1:].lstrip()
            if not rest or rest[0] in TAG_SEPARATORS:
                return index
            return start
        index += 1
    return start


def join_tag_values(values: Any) -> str:
    """Render tags as one front matter line that reads back unchanged.

    Only a tag that would otherwise be split - it contains a separator or a
    quote, or it is padded - gets quoted, so ordinary tag lines keep the plain,
    familiar ``tags: a, b`` shape.
    """
    from .foreign_forms import yaml_text_safe
    if isinstance(values, str):
        values = split_tag_values(values)
    parts: list[str] = []
    tags: list[str] = []
    for raw in values or []:
        # The line holds all tags, so a line break inside one would end it and
        # the rest would turn into front matter of its own (U-02). Input is
        # refused before (reject_tag_line_breaks); a name arriving by another
        # way, an imported tag list for example, keeps its words.
        tag = re.sub('[\r\n]+', ' ', str(raw or '')).strip()
        if not tag:
            continue
        tags.append(tag)
        if any((char in tag for char in TAG_SEPARATORS)) or tag[0] in {'"', "'", '['}:
            parts.append('"' + tag.replace('\\', '\\\\').replace('"', '\\"') + '"')
        else:
            parts.append(tag)
    # A line a YAML reader reads as something else ("Nord: West", "b, c" in quotes) is written as a YAML list (AP-80).
    line = ', '.join(parts)
    return line if yaml_text_safe(line) else '[' + ', '.join('"' + tag.replace('\\', '\\\\').replace('"', '\\"') + '"' for tag in tags) + ']'


def require_mapping(data: Any, what: str='') -> dict[str, Any]:
    from .i18n import _
    if not isinstance(data, dict):
        raise ValueError(_('{what} must be a JSON object.').format(what=what or _('Data')))
    return data

def _restore_index(value: Any, length: int) -> int:
    """Read the restore index from trash metadata robustly.

    0 is a valid index (first position). Only missing or unreadable
    values fall back to the end of the list; everything is clamped to [0, length].
    """
    try:
        index = int(value)
    except (TypeError, ValueError):
        index = length
    return max(0, min(index, length))

def require_string_field(data: dict[str, Any], key: str, label: str, *, default: str='', allow_empty: bool=True, max_length: int=10000, kept: Any=None) -> str:
    from .i18n import _
    value = data.get(key, default)
    if value is None:
        value = default
    if not isinstance(value, str):
        raise ValueError(_('{label} must be a text.').format(label=label))
    value = value.replace('\x00', '').replace('\r\n', '\n').replace('\r', '\n')  # a lone CR ends a line too: removed, it joined paragraphs (WA-04)
    value = value.strip() if key != 'body' else value
    if not allow_empty and (not value.strip()):
        raise ValueError(_('{label} must not be empty.').format(label=label))
    # A stored value may stay as long as it is, or get shorter: an import may bring a longer one, and it
    # blocked every later edit of the entry (PN-4, WS-001). What grows past the limit is refused, counted as written:
    # counted without its blanks, "A B" grew by two million of them (WS-004).
    if len(value) > max_length and (kept is None or len(value) > len(str(kept))):
        raise ValueError(_('{label} is too long.').format(label=label))
    return value

def require_optional_boolish(data: dict[str, Any], key: str) -> None:
    from .i18n import _
    if key not in data or data.get(key) is None:
        return
    if isinstance(data.get(key), bool):
        return
    if isinstance(data.get(key), str) and data.get(key).strip().lower() in {'1', '0', 'true', 'false', 'yes', 'no', 'ja', 'nein'}:
        return
    raise ValueError(_('{key} must be true/false.').format(key=key))

def reject_tag_line_breaks(tag: str) -> str:
    """A tag is one line of the tag list; refuse a line break inside it (U-02) and a character tags.json cannot hold (NG-03)."""
    from .i18n import _
    if '\n' in tag or '\r' in tag:
        raise ValueError(_('A tag must not contain a line break.'))
    if re.search('[\x00-\x08\x0b\x0c\x0e-\x1f\ud800-\udfff]', tag):
        raise ValueError(_('A tag must not contain a control character.'))
    return tag

def parse_tags_strict(value: Any) -> list[str]:
    from .i18n import _
    if value is None or value == '':
        return []
    if isinstance(value, str):
        raw_items: list[Any] = split_tag_values(value)
    elif isinstance(value, list) and all((isinstance(item, str) for item in value)):
        raw_items = value
    else:
        raise ValueError(_('Tags must be a text or a list of texts.'))
    tags: list[str] = []
    for item in raw_items:
        tag = reject_tag_line_breaks(str(item).strip())
        if len(tag) > 120:
            raise ValueError(_('A tag may contain at most 120 characters.'))
        if tag and tag not in tags:
            tags.append(tag)
    return tags
VALID_CONTENT_STATUSES = PAGE_STATUSES_PUBLIC | PRIVATE_STATUSES
ROBOTS_MAX_NUMERIC_VALUE = 2147483647
ROBOTS_SIMPLE_FLAGS = {'nosnippet', 'noimageindex', 'notranslate', 'indexifembedded', 'noarchive', 'nocache'}
ROBOTS_IMAGE_PREVIEW_VALUES = {'none', 'standard', 'large'}
VALID_BING_ROBOTS = {'', 'none', 'noarchive', 'nocache', 'noarchive,nocache'}
ROBOTS_ISO_DATE_RE = re.compile('^\\d{4}-\\d{2}-\\d{2}(?:T\\d{2}:\\d{2}(?::\\d{2})?(?:Z|[+-]\\d{2}:\\d{2})?)?$')

def clean_status(value: Any, default: str='entwurf') -> str:
    from .i18n import _
    if value is None or value == '':
        return default
    if not isinstance(value, str):
        raise ValueError(_('Status must be a text.'))
    status = value.strip().lower()
    if status not in VALID_CONTENT_STATUSES:
        raise ValueError(_('Unknown status.'))
    return status

def normalize_loaded_status(value: Any, default: str='entwurf') -> str:
    """Safely interpret status values read from existing Markdown files.

    Save/API paths are strict and reject unknown status values. Reading old or
    manually edited files has to be more defensive: an unknown status must not
    accidentally count as public just because it is not in PRIVATE_STATUSES.
    """
    raw = str(value or '').strip().lower()
    return raw if raw in VALID_CONTENT_STATUSES else default

def _clean_robots_number(raw: str, label: str) -> int:
    from .i18n import _
    value = str(raw or '').strip()
    if not re.fullmatch('-?\\d{1,10}', value):
        raise ValueError(_('{label} must be an integer.').format(label=_(label)))
    number = int(value)
    if number < -1 or number > ROBOTS_MAX_NUMERIC_VALUE:
        raise ValueError(_('{label} is outside the allowed range.').format(label=_(label)))
    return number

def _clean_unavailable_after(raw: str) -> str:
    from .i18n import _
    value = str(raw or '').strip()
    if not ROBOTS_ISO_DATE_RE.fullmatch(value):
        raise ValueError(_('Expiration must be an ISO date or ISO date-time.'))
    try:
        if 'T' in value:
            _dt.datetime.fromisoformat(value.replace('Z', '+00:00'))
        else:
            _dt.date.fromisoformat(value)
    except ValueError as exc:
        raise ValueError(_('Expiration date is invalid.')) from exc
    return value

def parse_robots(value: Any, *, allow_inherit: bool=False) -> dict[str, Any]:
    """Parse and validate a canonical robots directive string.

    The public format stays a comma-separated meta-robots value for backwards
    compatibility. The structured UI composes this value, while this parser is
    the authoritative server-side validation used by settings, content saves,
    previews, imports and builds.
    """
    from .i18n import _
    if value is None or value == '':
        value = 'index,follow'
    if not isinstance(value, str):
        raise ValueError(_('Robots value must be a text.'))
    raw = value.strip()
    if allow_inherit and raw.lower() == 'inherit':
        return {'inherit': True, 'canonical': 'inherit'}
    if not raw:
        raw = 'index,follow'
    tokens = [token.strip() for token in raw.split(',') if token.strip()]
    if not tokens:
        tokens = ['index', 'follow']
    index_value = 'index'
    follow_value = 'follow'
    explicit_index: str | None = None
    explicit_follow: str | None = None
    flags: set[str] = set()
    max_snippet: int | None = None
    image_preview: str | None = None
    max_video_preview: int | None = None
    unavailable_after: str | None = None
    for raw_token in tokens:
        token = raw_token.lower()
        if token == 'all':
            continue
        if token == 'none':
            if explicit_index and explicit_index != 'noindex':
                raise ValueError(_('Robots value contains conflicting indexing rules.'))
            if explicit_follow and explicit_follow != 'nofollow':
                raise ValueError(_('Robots value contains conflicting link rules.'))
            explicit_index = index_value = 'noindex'
            explicit_follow = follow_value = 'nofollow'
            continue
        if token in {'index', 'noindex'}:
            if explicit_index and explicit_index != token:
                raise ValueError(_('Robots value contains conflicting indexing rules.'))
            explicit_index = index_value = token
            continue
        if token in {'follow', 'nofollow'}:
            if explicit_follow and explicit_follow != token:
                raise ValueError(_('Robots value contains conflicting link rules.'))
            explicit_follow = follow_value = token
            continue
        if token in ROBOTS_SIMPLE_FLAGS:
            flags.add(token)
            continue
        if token.startswith('max-snippet:'):
            if max_snippet is not None:
                raise ValueError(_('Robots value contains max-snippet more than once.'))
            max_snippet = _clean_robots_number(token.split(':', 1)[1], 'Maximum snippet length')
            continue
        if token.startswith('max-image-preview:'):
            if image_preview is not None:
                raise ValueError(_('Robots value contains max-image-preview more than once.'))
            image_preview = token.split(':', 1)[1].strip()
            if image_preview not in ROBOTS_IMAGE_PREVIEW_VALUES:
                raise ValueError(_('Image preview setting is invalid.'))
            continue
        if token.startswith('max-video-preview:'):
            if max_video_preview is not None:
                raise ValueError(_('Robots value contains max-video-preview more than once.'))
            max_video_preview = _clean_robots_number(token.split(':', 1)[1], 'Maximum video preview')
            continue
        if token.startswith('unavailable_after:'):
            if unavailable_after is not None:
                raise ValueError(_('Robots value contains unavailable_after more than once.'))
            unavailable_after = _clean_unavailable_after(raw_token.split(':', 1)[1])
            continue
        raise ValueError(_('Robots value contains an unknown rule: {rule}').format(rule=token))
    if 'nosnippet' in flags and max_snippet is not None:
        raise ValueError(_('nosnippet and max-snippet cannot be set at the same time.'))
    if 'indexifembedded' in flags and index_value != 'noindex':
        raise ValueError(_('indexifembedded is only allowed together with noindex.'))
    canonical: list[str] = [index_value, follow_value]
    if 'nosnippet' in flags:
        canonical.append('nosnippet')
    elif max_snippet is not None:
        canonical.append(f'max-snippet:{max_snippet}')
    if image_preview is not None:
        canonical.append(f'max-image-preview:{image_preview}')
    if max_video_preview is not None:
        canonical.append(f'max-video-preview:{max_video_preview}')
    for flag in ('noimageindex', 'notranslate', 'indexifembedded', 'noarchive', 'nocache'):
        if flag in flags:
            canonical.append(flag)
    if unavailable_after is not None:
        canonical.append(f'unavailable_after: {unavailable_after}')
    return {'inherit': False, 'index': index_value, 'follow': follow_value, 'flags': flags, 'max_snippet': max_snippet, 'image_preview': image_preview, 'max_video_preview': max_video_preview, 'unavailable_after': unavailable_after, 'canonical': ','.join(canonical)}

def clean_robots(value: Any, *, allow_inherit: bool=False) -> str:
    return str(parse_robots(value, allow_inherit=allow_inherit)['canonical'])

def clean_optional_robots(value: Any, *, allow_inherit: bool=False) -> str:
    """Validate an optional crawler-specific robots value.

    An empty value means that no crawler-specific meta tag is emitted. Content
    records may use ``inherit`` to take the website-level value.
    """
    from .i18n import _
    if value is None:
        return ''
    if not isinstance(value, str):
        raise ValueError(_('Robots value must be a text.'))
    raw = value.strip()
    lowered = raw.lower()
    if allow_inherit and lowered in {'inherit', 'off'}:
        return lowered
    if not raw:
        return ''
    return clean_robots(raw)

def clean_bing_robots(value: Any, *, allow_inherit: bool=False) -> str:
    from .i18n import _
    if value is None:
        return ''
    if not isinstance(value, str):
        raise ValueError(_('Bing robots value must be a text.'))
    raw = value.strip().lower()
    if allow_inherit and raw == 'inherit':
        return 'inherit'
    if raw == 'none':
        return 'none' if allow_inherit else ''
    parts = {part.strip() for part in raw.split(',') if part.strip()}
    if not parts:
        return ''
    if not parts <= {'noarchive', 'nocache'}:
        raise ValueError(_('Bing robots value not allowed.'))
    return ','.join((part for part in ('noarchive', 'nocache') if part in parts))

def normalize_loaded_robots(value: Any, *, default: str='index,follow', allow_inherit: bool=False) -> str:
    try:
        return clean_robots(value, allow_inherit=allow_inherit)
    except (TypeError, ValueError):
        return default

def normalize_loaded_optional_robots(value: Any, *, default: str='', allow_inherit: bool=False) -> str:
    try:
        return clean_optional_robots(value, allow_inherit=allow_inherit)
    except (TypeError, ValueError):
        return default

def normalize_loaded_bing_robots(value: Any, *, default: str='', allow_inherit: bool=False) -> str:
    try:
        return clean_bing_robots(value, allow_inherit=allow_inherit)
    except (TypeError, ValueError):
        return default

def resolve_robots(config: dict[str, Any], value: Any='') -> str:
    raw = str(value or '').strip()
    if raw.lower() == 'inherit' or not raw:
        raw = str(config.get('index_robots') or 'index,follow')
    return clean_robots(raw)

def resolve_specific_robots(config: dict[str, Any], config_key: str, value: Any='') -> str:
    raw = str(value or '').strip()
    if raw.lower() == 'off':
        return ''
    if not raw or raw.lower() == 'inherit':
        raw = str(config.get(config_key) or '')
    return clean_optional_robots(raw)

def resolve_bing_robots(config: dict[str, Any], value: Any='') -> str:
    raw = str(value or '').strip().lower()
    if raw == 'inherit' or not raw:
        raw = str(config.get('index_bing_robots') or '')
    elif raw == 'none':
        return ''
    return clean_bing_robots(raw)

def robots_with_forced_noindex(value: Any) -> str:
    parsed = parse_robots(value)
    tokens = str(parsed['canonical']).split(',')
    tokens[0] = 'noindex'
    candidate = ','.join(tokens)
    return clean_robots(candidate)

def robots_allow_indexing(config: dict[str, Any], value: Any='') -> bool:
    return parse_robots(resolve_robots(config, value))['index'] == 'index'

def _valid_http_hostname(hostname: str) -> bool:
    host = str(hostname or '').rstrip('.')
    if not host:
        return False
    try:
        ipaddress.ip_address(host)
        return True
    except ValueError:
        pass
    if host.lower() == 'localhost':
        return True
    try:
        encoded = host.encode('idna').decode('ascii')
    except UnicodeError:
        return False
    if len(encoded) > 253:
        return False
    labels = encoded.split('.')
    return all((label and len(label) <= 63 and (not label.startswith('-')) and (not label.endswith('-')) and (re.fullmatch('[A-Za-z0-9-]+', label) is not None) for label in labels))

def _parsed_http_url(value: Any) -> Any | None:
    raw = str(value or '').strip()
    if not raw or len(raw) > 2048 or '\\' in raw or any((ord(char) < 32 or char.isspace() for char in raw)):
        return None
    try:
        decoded = unquote(raw)
        if any((ord(char) < 32 for char in decoded)):
            return None
        parsed = url_parts(raw)
        port = parsed.port
    except Exception:
        return None
    if parsed.scheme not in {'http', 'https'} or not parsed.netloc or (not parsed.hostname):
        return None
    if parsed.username is not None or parsed.password is not None:
        return None
    if port is not None and (not 1 <= port <= 65535):
        return None
    if not _valid_http_hostname(parsed.hostname):
        return None
    return parsed

def is_http_url(value: Any) -> bool:
    return _parsed_http_url(value) is not None

def require_http_url_or_empty(value: Any, label: str) -> str:
    from .i18n import _
    if value is None or value == '':
        return ''
    if not isinstance(value, str):
        raise ValueError(_('{label} must be an http:// or https:// URL.').format(label=label))
    raw = value.strip()
    if not raw:
        return ''
    if not is_http_url(raw):
        raise ValueError(_('{label} may only use http:// or https://.').format(label=label))
    return raw

def require_base_url_or_empty(value: Any, label: str) -> str:
    from .i18n import _
    raw = require_http_url_or_empty(value, label)
    if not raw:
        return ''
    parsed = _parsed_http_url(raw)
    # A bare ? or # counts too: kept, every address of the website began with it (WK-001).
    if parsed is None or parsed.query or parsed.fragment or '?' in raw or '#' in raw:
        raise ValueError(_('{label} must be a complete website address without a query or fragment.').format(label=label))
    # The address goes into feed.xml and sitemap.xml as it is. With a character
    # XML forbids, the build reported success with a sitemap no XML reader
    # could read (GP-U3).
    if re.search('[\ud800-\udfff\ufffe\uffff]', raw):
        raise ValueError(_('{label} contains a character a website address cannot hold.').format(label=label))
    return raw

def require_public_link_url_or_empty(value: Any, label: str) -> str:
    """Strict link check for saved navigation targets.

    Allowed are local relative paths, fragment links, mailto, tel, sms (W111-02) and http/https.
    Dangerous schemes, or ones unsuitable for a local offline app, such as
    javascript:, data: and file: are not silently rewritten to #, but
    rejected visibly on save.
    """
    from .i18n import _
    from .markdown import _safe_relative_url
    if value is None or value == '':
        return ''
    if not isinstance(value, str):
        raise ValueError(_('{label} must be a link text.').format(label=label))
    raw = value.strip()
    if not raw:
        return ''
    if len(raw) > 4096:
        raise ValueError(_('{label} is too long.').format(label=label))
    if raw.startswith('#'):
        return raw
    try:
        parsed = url_parts(raw)
    except Exception as exc:
        raise ValueError(_('{label} is not a valid link.').format(label=label)) from exc
    scheme = parsed.scheme.lower()
    if scheme:
        if scheme in {'http', 'https'} and is_http_url(raw):
            return raw
        if (scheme == 'mailto' and ('@' in parsed.path) or scheme in {'tel', 'sms'}) and parsed.path and (not parsed.netloc):
            return raw
        raise ValueError(_('{label} may only use local paths, mailto:, tel:, sms:, http:// or https://.').format(label=label))
    if parsed.netloc or raw.startswith(('//', '\\')) or (not _safe_relative_url(raw)):
        raise ValueError(_('{label} does not contain an allowed local path.').format(label=label))
    return raw

def require_public_asset_url_or_empty(value: Any, label: str) -> str:
    """Strict check for image/asset fields.

    Allowed are local project paths and http/https URLs. Script, data and
    file schemes are rejected. Unlike safe_url(), this function returns
    no replacement value, so the UI can report the error visibly.
    """
    from .i18n import _
    from .markdown import _safe_relative_url
    if value is None or value == '':
        return ''
    if not isinstance(value, str):
        raise ValueError(_('{label} must be a link text.').format(label=label))
    raw = value.strip()
    if not raw:
        return ''
    if len(raw) > 4096:
        raise ValueError(_('{label} is too long.').format(label=label))
    try:
        parsed = url_parts(raw)
    except Exception as exc:
        raise ValueError(_('{label} is not a valid link.').format(label=label)) from exc
    scheme = parsed.scheme.lower()
    if scheme:
        if scheme in {'http', 'https'} and is_http_url(raw):
            return raw
        raise ValueError(_('{label} may only use local paths or http:// or https:// URLs.').format(label=label))
    if parsed.netloc or raw.startswith(('//', '\\')) or (not _safe_relative_url(raw)):
        raise ValueError(_('{label} does not contain an allowed local path.').format(label=label))
    return raw

def _is_public_asset_url(value: Any) -> bool:
    try:
        require_public_asset_url_or_empty(value, 'URL')
        return True
    except ValueError:
        return False

def file_modified_timestamp(file: Path | float) -> str:
    """The time of ``file``, or the time ``file`` is, as a post or page without a date shows it."""
    try:
        return _dt.datetime.fromtimestamp(file if isinstance(file, (int, float)) else file.stat().st_mtime).replace(second=0, microsecond=0).isoformat(timespec='minutes')
    except Exception:
        return now_timestamp()

_FRONTMATTER_UNESCAPES = {'n': '\n', 'r': '\r', 't': '\t', '\\': '\\', '"': '"', "'": "'"}
_FRONTMATTER_ESCAPES = {'\\': '\\\\', '"': '\\"', '\n': '\\n', '\r': '\\r', '\t': '\\t'}

def unquote_frontmatter_value(value: str) -> str:
    """Read one front matter value, undoing a quoted form if there is one.

    Only a *matching* pair of surrounding quotes counts as quoting. Stripping
    quote characters unconditionally, as this used to, silently ate them from
    every value that merely happened to end in one - a title like ``"Der
    Prozess"``, an author like ``O'Brien "Bob"``, a tag like ``"D"`` - and the
    loss was permanent, because the shortened value was what got written back.
    """
    raw = str(value or '').strip()
    if len(raw) < 2 or raw[0] != raw[-1] or raw[0] not in {'"', "'"}:
        return raw
    inner = raw[1:-1]
    if raw[0] == "'":
        return inner
    out: list[str] = []
    index = 0
    while index < len(inner):
        char = inner[index]
        if char == '\\' and index + 1 < len(inner):
            out.append(_FRONTMATTER_UNESCAPES.get(inner[index + 1], inner[index + 1]))
            index += 2
            continue
        out.append(char)
        index += 1
    return ''.join(out)

def quote_frontmatter_value(value: str) -> str:
    """Render one front matter value so that reading it back returns it exactly, here and in any YAML reader.
    A value that survives the round trip stays bare; one surrounded by quotes, padded, with a line break, or one
    a YAML reader reads otherwise ("Nord: West", "Nord # West", AP-80) is quoted and escaped."""
    from .foreign_forms import yaml_plain_safe
    text = str(value)
    if '\n' in text or '\r' in text or unquote_frontmatter_value(text) != text or not yaml_plain_safe(text):
        return '"' + ''.join(_FRONTMATTER_ESCAPES.get(char, char) for char in text) + '"'
    return text


def frontmatter_lines(meta_raw: str) -> list[str]:
    """Split a front matter block at the line breaks it is written with.

    quote_frontmatter_value() quotes a value for "\\n" and "\\r" only, so only
    these end a line. str.splitlines() also splits at U+2028, U+0085, a form
    feed and more: a title holding one came back cut short, and its rest made
    the file count as damaged (U-01).
    """
    return meta_raw.replace('\r\n', '\n').replace('\r', '\n').split('\n')

def frontmatter_field_lines(meta_raw: str) -> list[str]:
    """The lines of a head without the "- x" lines of a tag list, which
    parse_frontmatter() reads as a part of "tags:"."""
    lines = frontmatter_lines(meta_raw)
    fields: list[str] = []
    index = 0
    while index < len(lines):
        fields.append(lines[index])
        key, _colon, value = lines[index].partition(':')
        index += 1
        if key.strip().lower() == 'tags' and not value.strip():
            while index < len(lines) and re.match('^\\s*-', lines[index]):
                index += 1
    return fields

def parse_frontmatter(raw: str) -> tuple[dict[str, str], str]:
    from .defaults import FRONTMATTER_RE
    from .foreign_forms import TOML_HEAD_RE, fields_once, toml_head_fields, yaml_tags_field
    # A byte order mark in front of the head belongs to the encoding, not to
    # the text. Left in place, the head went unrecognised, and an import of
    # an own export brought the entry without its head (GP-A01).
    raw = raw[1:] if raw.startswith('\ufeff') else raw
    # Read as it is shown and saved: a lone CR ends a line too (WA-03, WA-04), with a head or without one.
    raw = raw.replace('\r\n', '\n').replace('\r', '\n')
    toml = TOML_HEAD_RE.match(raw)
    if toml:
        return (toml_head_fields(toml.group(1)), (toml.group(2) or '').strip('\n'))
    match = FRONTMATTER_RE.match(raw)
    if not match:
        return ({}, raw)
    meta_raw, body = match.groups()
    pairs: list[tuple[str, str]] = []  # a field named twice counts as not given (AP-71)
    lines = frontmatter_lines(meta_raw)
    index = 0
    while index < len(lines):
        line = lines[index]
        index += 1
        # An indented line belongs to a nested map or a text over several lines, not to the entry (ES-10).
        if not line.strip() or line.strip().startswith('#') or line[:1] in ' \t':
            continue
        if ':' not in line:
            continue
        key, value = line.split(':', 1)
        key = key.strip().lower()
        if not key:
            continue
        if key == 'tags':
            # Tags keep their quotes here: split_tag_values() reads them per value. A YAML list is kept as a flow list
            # any reader reads alike, with its comments, texts over several lines and aliases read as YAML reads them.
            value, index = yaml_tags_field(lines, index - 1)
            pairs.append((key, value))
            continue
        pairs.append((key, unquote_frontmatter_value(value)))
    return (fields_once(pairs), body.strip('\n'))

def serialize_frontmatter(meta: dict[str, Any], body: str) -> str:
    order = ['title', 'date', 'modified', 'category', 'tags', 'status', 'summary', 'image', 'image_alt', 'slug', 'seo_title', 'meta_description', 'canonical', 'robots', 'googlebot_robots', 'googlebot_news_robots', 'bing_robots', 'author', 'show_in_menu', 'menu_label', 'sort_order']
    lines = ['---']

    def rendered(key: str, value: Any) -> str:
        from .foreign_forms import yaml_value
        if key == 'tags':
            # Tags share one line, so a tag containing a separator is quoted, or reading the file back splits it in two.
            return join_tag_values(value)
        if isinstance(value, list):
            value = ', '.join((str(item) for item in value))
        return yaml_value(key, str(value).strip())  # a title 007 stays a text for a YAML reader too (AP-82)
    for key in order:
        if key not in meta:
            continue
        lines.append(f'{key}: {rendered(key, meta.get(key, ""))}')
    for key, value in meta.items():
        if key in order:
            continue
        lines.append(f'{key}: {rendered(key, value)}')
    if len(lines) == 1:
        # Nothing to say: no head at all. An empty one (---, ---) reads as a damaged head and stopped the build (ES-9).
        # A text that starts with --- or +++ keeps a blank line in front: without it, that would be read as a head (AP-66).
        text = body.strip('\n')
        return ('\n' if text.startswith(('---', '+++')) else '') + text + '\n'
    lines.append('---')
    lines.append('')
    lines.append(body.strip('\n'))
    lines.append('')
    return '\n'.join(lines)
STARTER_REVISION = '2'
