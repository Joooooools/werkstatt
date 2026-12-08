# SPDX-License-Identifier: AGPL-3.0-only
# Werkstatt – © 2026 Jools – https://kjojo.de
# GNU AGPL v3 with additional terms under section 7, see LICENSE
"""High-level import orchestration and project reset use cases."""

from __future__ import annotations


import copy


import json


import os
import posixpath
import re
import shutil


import zipfile


from pathlib import Path
from typing import Any, Iterable
from urllib.parse import unquote

from .domain import safe_urlparse
from .locking import _synchronized
from .import_rollback import _rollback_import_from_backup, drop_previews_set_aside, drop_public_set_aside, set_public_aside, undone_unless_finished

def analyze_import_archive(project: Path | str, archive_path: Path, kind: str, progress: Any=None) -> dict[str, Any]:
    from .archive_io import import_progress
    from .ghost import analyze_ghost_import_archive
    from .i18n import _
    from .import_markdown import analyze_markdown_import_archive, analyze_werkstatt_import_archive
    from .import_project import analyze_project_import_archive
    from .import_storage import normalize_import_request
    from .wordpress_apply import analyze_wordpress_import_archive
    request = normalize_import_request(kind)
    import_progress(progress, 'analyze', _('Checking import file …'))
    if request['source'] == 'markdown':
        return analyze_markdown_import_archive(project, archive_path, request['target'], request)
    if request['source'] == 'project':
        return analyze_project_import_archive(project, archive_path, request)
    if request['source'] == 'wordpress':
        return analyze_wordpress_import_archive(project, archive_path, request, progress=progress)
    if request['source'] == 'ghost':
        return analyze_ghost_import_archive(project, archive_path, request, progress=progress)
    return analyze_werkstatt_import_archive(project, archive_path, request['target'], request)

def prepare_import(project: Path | str, data: 'bytes | bytearray | str | os.PathLike', filename: str, kind: str, progress: Any=None, consume_source: bool=False) -> dict[str, Any]:
    from .archive_io import atomic_write_bytes, atomic_write_text, import_progress
    from .config import project_path
    from .domain import sanitize_filename
    from .i18n import _
    from .import_storage import cleanup_stale_import_previews, import_token, imports_dir, normalize_import_request
    project = project_path(project)
    request = normalize_import_request(kind)
    default_name = 'import.xml' if request['source'] == 'wordpress' else 'import.json' if request['source'] == 'ghost' else 'import.zip'
    safe_name = sanitize_filename(filename or default_name)
    suffix = Path(safe_name).suffix.lower()
    if request['source'] == 'wordpress':
        if suffix not in {'.xml', '.wxr', '.zip'}:
            raise ValueError(_('Please choose a WordPress WXR/XML file or a ZIP file containing WXR/XML.'))
    elif request['source'] == 'ghost':
        if suffix not in {'.json', '.zip'}:
            raise ValueError(_('Please choose a Ghost export JSON file or a ZIP file containing Ghost JSON.'))
    elif suffix != '.zip':
        raise ValueError(_('Please choose a ZIP file.'))
    cleanup_stale_import_previews(project)
    token = import_token()
    folder = imports_dir(project) / token
    folder.mkdir(parents=True, exist_ok=True)
    try:
        os.chmod(folder, 0o700)
    except OSError:
        pass
    archive_path = folder / safe_name
    try:
        import_progress(progress, 'store', _('Saving import file locally …'))
        if isinstance(data, (bytes, bytearray)):
            atomic_write_bytes(archive_path, bytes(data))
        else:
            source = Path(data)
            if not source.is_file():
                raise ValueError(_('The import file was not fully transferred.'))
            # A file handed in is copied; only the server gives away its own upload file (N9-A).
            (shutil.move if consume_source else shutil.copyfile)(str(source), str(archive_path))
            try:
                os.chmod(archive_path, 0o600)
            except OSError:
                pass
        preview = analyze_import_archive(project, archive_path, kind, progress=progress)
        preview['token'] = token
        preview_path = folder / 'preview.json'
        atomic_write_text(preview_path, json.dumps(preview, ensure_ascii=False, indent=2) + '\n')
        import_progress(progress, 'done', _('Import preview is ready.'), 1, 1)
        return preview
    except zipfile.BadZipFile as exc:
        shutil.rmtree(folder, ignore_errors=True)
        raise ValueError(_('This file is not a valid ZIP archive. Please choose a Werkstatt export, a Markdown folder as ZIP, a WordPress WXR/XML file or a Ghost JSON export.')) from exc
    except Exception:
        shutil.rmtree(folder, ignore_errors=True)
        raise

def project_import_reserved_target(configs: list[dict[str, Any]], item_kind: str, meta: dict[str, Any], slug: str) -> tuple[str, str] | None:
    """Address and system path an imported public entry would lie on, by the
    same rule as saving (routing.system_path_at, N9-3). A status the file
    holds that Werkstatt does not know ("pending") is a draft, as on loading
    (PF-6b)."""
    from .content import is_public_status, normalize_public_url
    from .domain import normalize_loaded_status
    from .routing import post_url, system_path_at
    if item_kind not in {'posts', 'pages'} or not is_public_status(normalize_loaded_status(meta.get('status'))):
        return None
    for config in configs:
        if not isinstance(config, dict):
            continue
        url = normalize_public_url(f'/{slug}/' if item_kind == 'pages' else post_url(config, {**meta, 'slug': slug}))
        held = system_path_at(config, url, item_kind)
        if held:
            return (url, held)
    return None

def _numbered_import_slug(base: str, i: int) -> str:
    """Numbered rename candidate that survives the slugify length.

    A merely appended suffix can exceed the 90-character limit; on
    load, slugify() then trims the "renamed" slug back exactly to the existing
    slug and creates a URL collision. Therefore the base is trimmed before the
    suffix far enough that the candidate stays slugify-stable.
    """
    from .domain import SLUG_MAX_LENGTH
    suffix = f'-{i}'
    trimmed = base[:max(1, SLUG_MAX_LENGTH - len(suffix))].rstrip('-')
    return f'{trimmed}{suffix}'

def unique_project_import_slug(existing: set[str], item_kind: str, meta: dict[str, Any], slug: str, configs: list[dict[str, Any]]) -> str:
    """A free name for an imported entry. When a system path holds its
    address whatever its name - the category "labels" of a post under
    /labels/<slug>/ while tags live in labels - no new name helps: the
    search for one never ended and the import preview hung (PF-6). Then it
    says so (ValueError)."""
    from .domain import import_slug
    from .i18n import _
    base = import_slug(slug) or 'import'
    candidate = base
    i = 2
    while candidate in existing or project_import_reserved_target(configs, item_kind, meta, candidate):
        held = project_import_reserved_target(configs, item_kind, meta, candidate)
        if held and not _slug_inside_held_path(held, candidate) or i > 100000:
            url, segment = held or ('/', '')
            raise ValueError(_('No name frees the address of “{slug}”: it lies in the system path “{segment}” ({url}) whatever its name.').format(slug=slug, segment=segment, url=url))
        candidate = _numbered_import_slug(base, i)
        i += 1
    existing.add(candidate)
    return candidate

def _slug_inside_held_path(held: tuple[str, str], candidate: str) -> bool:
    """Whether the name is part of the system path that holds the address, so
    another name may free it: /tags/ for a page "tags" under tags, but not
    /labels/old/ for a post "old" in the category "labels" while tags live in
    labels - the path is held before the name begins. A fixed trial name
    proved nothing: a tag folder of that very name blocked "alpha" from
    becoming "alpha-2" (PG-7)."""
    from urllib.parse import unquote
    from .routing import path_segments
    url, segment = held
    parts = [unquote(part).lower() for part in path_segments(url)]
    taken = len([part for part in segment.split('/') if part])
    return any(part == candidate.lower() for part in parts[:taken])

def suggested_project_import_slug(existing: set[str], item_kind: str, meta: dict[str, Any], slug: str, configs: list[dict[str, Any]], reasons: list[str]) -> str:
    """The import preview's suggestion: a free name, or none with the reason (PF-6)."""
    try:
        return unique_project_import_slug(existing, item_kind, meta, slug, configs)
    except ValueError as exc:
        reasons.append(str(exc))
        return ''

def unique_slug_for_import(existing: set[str], slug: str) -> str:
    from .domain import import_slug
    base = import_slug(slug) or 'import'
    candidate = base
    i = 2
    while candidate in existing:
        candidate = _numbered_import_slug(base, i)
        i += 1
    existing.add(candidate)
    return candidate
IMPORT_SLUG_RE = re.compile('^[a-z0-9]+(?:-[a-z0-9]+)*$')

def validate_import_slug(value: str) -> str:
    from .archive_io import require_portable_slug
    from .domain import slugify
    from .i18n import _
    slug = str(value or '').strip()
    if not slug:
        raise ValueError(_('Please enter a new slug for every manual conflict.'))
    if not IMPORT_SLUG_RE.match(slug) or slugify(slug) != slug:
        raise ValueError(_('Manual slugs may only contain lowercase letters, numbers and single hyphens.'))
    require_portable_slug(slug, _('Manual slug'))
    return slug

def validate_import_conflict_plan(project: Path | str, preview: dict[str, Any], conflict_strategy: str, conflict_map: dict[str, Any] | None=None) -> dict[str, str]:
    """Check manual conflict resolutions before a safety backup is created."""
    from .config import project_path
    from .content import content_slug_set
    from .i18n import _
    from .import_storage import IMPORT_KIND_INFO
    if conflict_strategy != 'manual':
        return {}
    project = project_path(project)
    kind = preview.get('kind')
    if kind not in IMPORT_KIND_INFO:
        raise ValueError(_('Unknown import type.'))
    if not isinstance(conflict_map, dict):
        conflict_map = {}
    items = preview.get('items') if isinstance(preview.get('items'), list) else []
    conflicts = [row for row in items if isinstance(row, dict) and row.get('conflict')]
    if not conflicts:
        return {}
    reserved = {slug for slug in content_slug_set(project) if slug}
    for row in items:
        if not isinstance(row, dict) or row.get('conflict'):
            continue
        slug = str(row.get('slug') or '').strip()
        if slug:
            reserved.add(slug)
    planned: dict[str, str] = {}
    used: set[str] = set()
    for row in conflicts:
        file_name = str(row.get('file') or '')
        title = str(row.get('title') or row.get('slug') or file_name)
        new_slug = validate_import_slug(conflict_map.get(file_name, ''))
        if new_slug in reserved:
            raise ValueError(_('The manual slug “{slug}” for “{title}” is already taken.').format(slug=new_slug, title=title))
        if new_slug in used:
            raise ValueError(_('The manual slug “{slug}” was assigned more than once.').format(slug=new_slug))
        planned[file_name] = new_slug
        used.add(new_slug)
    return planned

def unique_media_target(project: Path, target: Path, reserved: set[str] | None=None) -> Path:
    """A free media path, avoiding both existing files and reserved names.

    ``reserved`` holds portable keys an ongoing operation has already handed
    out but not written yet, so two members of one import cannot be given the
    same target name.
    """
    from .config import _portable_path_key, _portable_target_exists
    taken = reserved or set()

    def free(candidate: Path) -> bool:
        return not _portable_target_exists(candidate) and _portable_path_key(candidate.as_posix()) not in taken
    if free(target):
        return target
    stem = target.stem
    suffix = target.suffix
    parent = target.parent
    i = 2
    while True:
        candidate = parent / f'{stem}-{i}{suffix}'
        if free(candidate):
            return candidate
        i += 1

# Characters that end a reference in Markdown, HTML, CSS or JSON text. What
# stands between the last of them and a media path decides whose path it is.
_MEDIA_REF_START = frozenset(' \t\r\n()[]<>"\'=,;{}`|')
# Inside an address "=", ";", "," and "|" belong to it: "?file=/downloads/a.pdf"
# of another site is not this site's file (W07-R1). So the whole reference is
# found first, up to these characters, and an address in it decides. Brackets
# belong to an address too: https://other.example/get?file=(/downloads/a.pdf)
# is one address, and a ")" that closes it ends it (WGP-05). An address inside
# another one is part of it (WGP2-01). Browsers keep "'", "`", "[", "]", "{"
# and "}" in an address (?name=O'Reilly, ?ids[]=1): they end it only when the
# same character opened it, as in '...' or [...] (WGP3-01).
_MEDIA_REF_EDGE = frozenset(' \t\r\n<>"')
_ADDRESS_CLOSER = {"'": "'", '`': '`', '[': ']', '{': '}'}
# "scheme://" and "//" start an address, and so do the schemes that need no
# slashes. "background:url(" in CSS is not one.
_ADDRESS_START = re.compile(r'(?<![A-Za-z0-9+.-])(?:[A-Za-z][A-Za-z0-9+.-]*://|//|(?:https?|mailto|data|javascript|tel|sms|ftp|file):)', re.IGNORECASE)

def _open_address(text: str, edge: int, start: int) -> re.Match[str] | None:
    """The first address between edge and start that start still lies in.

    The outermost one decides: in https://other.example/get?next=https://example.org/...
    the inner address is a value of the other site (WGP2-01). A bracket escaped
    as in Markdown, "\\)", is part of the address, not its end (WGP2-02). The
    character that opened an address, "'" in '...', ends it; in javascript: a
    quote starts a string (WGP3-01)."""
    for address in _ADDRESS_START.finditer(text, edge, start):
        closers = set(_ADDRESS_CLOSER.get(text[address.start() - 1:address.start()], ''))
        if address.group(0).lower() == 'javascript:':
            closers |= {"'", '`'}
        depth = 0
        escaped = False
        for char in text[address.start():start]:
            if escaped:
                escaped = False
                continue
            if char == '\\':
                escaped = True
                continue
            if char in closers:
                break
            depth += {'(': 1, ')': -1}.get(char, 0)
            if depth < 0:
                break
        else:
            return address
    return None

def _own_site_bases(base_urls: Any) -> list[Any]:
    """Each address the site is published under, parsed."""
    bases = []
    for raw in base_urls or ():
        parsed = safe_urlparse(str(raw or '').strip())
        if parsed.scheme in {'http', 'https'} and parsed.netloc:
            bases.append(parsed)
    return bases

def _is_own_address(before: str, bases: list[Any]) -> bool:
    """Whether ``before`` - what stands in front of a media path - is the site.

    Host and port count as in menu links (NAV-R2): https://example.org:443 and
    //example.org are the site's own address, another port is not (WGP-06)."""
    from .routing import _same_site_address
    parsed = safe_urlparse(before)
    if parsed.scheme not in {'http', 'https', ''} or not parsed.netloc or parsed.params or parsed.query or parsed.fragment:
        return False
    return any(_same_site_address(parsed, base) and parsed.path == base.path.rstrip('/') for base in bases)

def replace_media_refs(text: str, media_map: dict[str, str], own_base_urls: Any=(), code: Any=None) -> str:
    """Point references to renamed imported media at their new names.

    ``code`` tells for a position whether it is shown as code: there the
    name stays as it was written, an example is no reference (TP-1).

    Only a local reference (``/downloads/guide.pdf``) or an absolute one of the
    site's own address is the imported file. The same path inside another
    address - https://other.example/downloads/guide.pdf - names a file there,
    and renaming it broke an unrelated link (W-07).
    """
    if not media_map:
        return text
    own = _own_site_bases(own_base_urls)
    # A single pass over the original text: rename chains like
    # "a b.png" -> "a-b.png" -> "a-b-2.png" would otherwise rewrite the result
    # of one rule with the next one and point every reference at the last file.
    # The lookahead stops a key from matching as a prefix of a longer path -
    # renaming a.png must not rewrite a reference to a.png.jpg. References end
    # at delimiters like ")", quotes, whitespace, "?" or "#", never in the
    # middle of a file name.
    alternation = '|'.join(re.escape(old) for old in sorted(media_map, key=len, reverse=True))
    # Written without its slash, downloads/a.txt, as the start page reads it: it is the file too, and kept its old
    # name, the file of that name the project had before (WK-04).
    relative = '|'.join(re.escape(old.lstrip('/')) for old in sorted(media_map, key=len, reverse=True))
    # A path with %-escapes, /%69mages/a.png, names the same file for the
    # browser and the build. Left as it was, the post showed the other file of
    # that name after its own came in renamed (ST-02).
    pattern = re.compile(f'(?:{alternation}|(?<![\\w./%~+-])(?:{relative}))(?![\\w.%~+-])|(?<!/)/(?!/)[^\\s"\'<>()?#\\\\]*%[0-9A-Fa-f]{{2}}[^\\s"\'<>()?#\\\\]*')

    def replace(match: re.Match[str]) -> str:
        start = match.start()
        if code is not None and code(start):
            return match.group(0)
        edge = start
        while edge > 0 and text[edge - 1] not in _MEDIA_REF_EDGE:
            edge -= 1
        address = _open_address(text, edge, start)
        if address:
            before = text[address.start():start]
        else:
            token = start
            while token > edge and text[token - 1] not in _MEDIA_REF_START:
                token -= 1
            before = text[token:start]
        # ../images/a.png is the file as well, written from a folder below: the
        # stylesheet under assets/ kept the old name of a renamed file (TP-3).
        if before and not re.fullmatch('\\.{1,2}(?:/\\.{1,2})*', before) and not _is_own_address(before, own):
            return match.group(0)
        # The file an address names is what it reads as once decoded, as for the
        # browser and the build; looked up by its letters first, the address of
        # "a b.png" found "a%20b.png" (WS-10).
        slash = '' if match.group(0).startswith('/') else '/'
        target = media_map.get(posixpath.normpath(unquote(slash + match.group(0))))
        if target is None:
            return match.group(0)
        from .media import media_href
        return media_href(target)[len(slash):]
    return pattern.sub(replace, text)

def renamed_media_refs(output: str, body: str, media_map: dict[str, str], own_base_urls: Any=()) -> str:
    """A written post or page - its fields, then its ``body`` - with every
    reference to an imported file that got a new name pointed at that name.

    replace_media_refs finds a name as it is written. A link or a picture
    says its address as the website reads it: ![Foto](/images/foto\\[1\\].png)
    is the file foto[1].png. Looked for by its letters it was not found, the
    file came in as foto1-2.png, and the page showed no picture (TP-23). So
    the places the website shows as a link or a picture and the search by
    letters would leave are given their new name first, read as the website
    reads them and written as it reads them back (rendered_text). The search
    by letters follows for everything else and passes over what was just
    written: one renaming, no chain of them."""
    from .import_markdown import markdown_code_at
    from .rendered_text import with_addresses
    if not media_map:
        return output
    tail = str(body or '').strip('\n')
    spans: list[tuple[int, int]] = []
    if tail and output.endswith(tail + '\n'):
        start = len(output) - len(tail) - 1
        by_letters = lambda text: replace_media_refs(text, media_map, own_base_urls)
        written: list[tuple[int, int]] = []
        tail = with_addresses(tail, by_letters, where=lambda first, last: by_letters(tail[first:last]) == tail[first:last], written=written)[0]
        output = output[:start] + tail + '\n'
        spans = [(start + first, start + last) for first, last in written]
    code = markdown_code_at(output, tail)
    return replace_media_refs(output, media_map, own_base_urls, lambda position: code(position) or any(first <= position < last for first, last in spans))

@_synchronized
def merge_import_tags(project: Path | str, tags: list[dict[str, Any]]) -> tuple[int, int]:
    """Add imported tags to the tag table; see plan_import_tags (PB-2)."""
    from .config import project_path
    from .import_project import plan_import_tags
    from .taxonomy import read_tag_registry, write_tag_registry
    project = project_path(project)
    if not isinstance(tags, list):
        return (0, 0)
    registry, added, reused, _slugs = plan_import_tags(read_tag_registry(project), tags)
    write_tag_registry(project, registry)
    return (added, reused)

def import_route_conflicts(project: Path) -> list[list[str]]:
    """What the build stops at - or will, on the day of a scheduled post - and what lies on a system path,
    where no post can be saved (ES-8)."""
    from .archive_io import _is_windows_reserved_component
    from .config import read_site_config
    from .content import load_pages, load_posts, public_pages, public_posts
    from .domain import slugify
    from .i18n import _
    from .routing import posts_on_system_paths, used_categories
    from .site_build import route_collisions
    from .taxonomy import config_with_tag_registry
    config, posts = read_site_config(project), load_posts(project)
    public = public_posts(posts, later=True)
    # A category CON is refused where it is typed (D3); brought in by an import, it stopped every build after it.
    reserved = [_('{label} uses a filename reserved on Windows: {slug}').format(label=_('Category'), slug=slugify(category))
                for category in used_categories(public, config) if _is_windows_reserved_component(slugify(category))]
    return [route_collisions(config_with_tag_registry(config, project), public, public_pages(load_pages(project))) + reserved, posts_on_system_paths(config, posts)]

def refuse_import_route_conflicts(project: Path, backup: Any, imported: bool=True) -> None:
    """Refuse an import that leaves two pages with one address (ES-8): a category of the file beside a
    category of the project that has the same address ("Mueller", "Müller"), and the build stopped - with a
    scheduled post, from its day on. And one that leaves a post on a system path: the structure of the
    file, taken over, under a post the project had. Every import calls this once its entries are written
    and before it reports: the error takes the way of every failed import, back to the safety backup, and
    the preview stays for another try. What the project had before (``route_conflicts`` of the backup,
    noted by apply_import) is not pinned on the import. A reset takes the same check (AP-59): the defaults
    it writes may meet what the project holds - tags back at /tags/ beside a post "Tags"."""
    from .i18n import _
    known = backup.get('route_conflicts') if isinstance(backup, dict) else None
    if known is None:
        return
    collisions, held = ([item for item in now if item not in before] for now, before in zip(import_route_conflicts(project), known))
    # Said with the reason: the entries were written, and apply_import takes them back (a rollback that fails says so itself).
    back = ' ' + _('The import was fully rolled back. Project content and media match the state from before the import again; the safety backup is retained.') if imported else ''
    if collisions:
        raise ValueError(_('The next build would stop at this: {detail}').format(detail=collisions[0]) + back)
    if held:
        raise ValueError(held[0] + back)

def _validate_import_before_backup(project: Path, preview: dict[str, Any], archive_path: Path, conflict_strategy: str, conflict_map: dict[str, Any] | None, project_options: dict[str, Any] | None=None, progress: Any=None) -> None:
    from .archive_io import _safe_zip
    from .config import read_site_config
    from .content import content_slug_set
    from .ghost import ghost_records_from_archive
    from .i18n import _
    from .import_markdown import analyze_markdown_import_archive
    from .import_project import _config_after_project_options, imported_site_config_from_zip, project_preview_for_options, validate_project_import_conflict_plan
    from .import_storage import IMPORT_KIND_INFO, normalize_import_request, validate_werkstatt_import_archive
    from .wordpress_content import wordpress_records_from_archive
    kind = str(preview.get('kind') or '')
    source = str(preview.get('source') or '')
    if kind == 'project':
        with _safe_zip(archive_path) as zf:
            validate_werkstatt_import_archive(zf, 'project')
            imported_config = imported_site_config_from_zip(zf)
        final_config = _config_after_project_options(read_site_config(project), imported_config, project_options)
        preview = project_preview_for_options(preview, project_options)
        manual_slugs = validate_project_import_conflict_plan(project, preview, conflict_strategy, conflict_map, final_config=final_config)
        existing = content_slug_set(project)
        for row in preview.get('items') or []:
            if not isinstance(row, dict):
                continue
            slug = str(row.get('slug') or '').strip()
            if row.get('conflict'):
                if conflict_strategy == 'skip':
                    continue
                if conflict_strategy == 'manual':
                    slug = manual_slugs.get(str(row.get('file') or ''), '')
                else:
                    slug = unique_project_import_slug(existing, str(row.get('item_kind') or ''), row, slug, [final_config])
            else:
                existing.add(slug)
            reserved_target = project_import_reserved_target([final_config], str(row.get('item_kind') or ''), row, slug)
            if reserved_target:
                url, segment = reserved_target
                raise ValueError(_('This URL ({url}) uses the reserved system path “{segment}”.').format(url=url, segment=segment))
        return
    if kind == 'wordpress':
        validate_project_import_conflict_plan(project, preview, conflict_strategy, conflict_map)
        wordpress_records_from_archive(archive_path, progress=progress)
        return
    if kind == 'ghost':
        validate_project_import_conflict_plan(project, preview, conflict_strategy, conflict_map)
        ghost_records_from_archive(archive_path, progress=progress)
        return
    if kind not in IMPORT_KIND_INFO:
        raise ValueError(_('Unknown import type.'))
    validate_import_conflict_plan(project, preview, conflict_strategy, conflict_map)
    if source == 'markdown':
        request = normalize_import_request(str(preview.get('requested_kind') or ('markdown_posts' if kind == 'posts' else 'markdown_pages')))
        analyze_markdown_import_archive(project, archive_path, kind, request)
    else:
        with _safe_zip(archive_path) as zf:
            validate_werkstatt_import_archive(zf, kind)

def _validate_import_preview_schema(preview: dict[str, Any]) -> None:
    from .i18n import _
    for key in ('items', 'conflicts', 'media'):
        val = preview.get(key)
        if val is not None and (not isinstance(val, list)):
            raise ValueError(_('Import preview not found.'))
    summary = preview.get('summary')
    if summary is not None and (not isinstance(summary, dict)):
        raise ValueError(_('Import preview not found.'))

@_synchronized
def apply_import(project: Path | str, token: str, conflict_strategy: str='skip', conflict_map: dict[str, Any] | None=None, project_options: dict[str, Any] | None=None, progress: Any=None) -> dict[str, Any]:
    from .contracts import ProjectStateError
    from .archive_io import import_progress
    from .archives import create_backup
    from .config import project_path, strict_json_loads
    from .domain import sanitize_filename
    from .i18n import _
    from .import_storage import imports_dir, record_import
    from .locking import _build_process_lock
    from .persistence import _recover_project_transactions
    project = project_path(project)
    clean_token = sanitize_filename(token or '')
    folder = imports_dir(project) / clean_token
    preview_path = folder / 'preview.json'
    if not preview_path.exists():
        raise ValueError(_('Import preview not found.'))
    preview = strict_json_loads(preview_path.read_text(encoding='utf-8'))
    if not isinstance(preview, dict):
        raise ValueError(_('Import preview not found.'))
    _validate_import_preview_schema(preview)
    conflict_strategy = str(conflict_strategy or 'skip')
    if conflict_strategy not in {'skip', 'rename', 'manual'}:
        raise ValueError(_('Unknown conflict resolution.'))
    archive_path = folder / str(preview.get('archive_file') or '')
    if not archive_path.is_file():
        raise ValueError(_('Import file not found.'))
    with _build_process_lock(project):
        _recover_project_transactions(project)
        _validate_import_before_backup(project, preview, archive_path, conflict_strategy, conflict_map, project_options=project_options, progress=progress)
        reason = {'project': 'before_project_import', 'wordpress': 'before_wordpress_import', 'ghost': 'before_ghost_import'}.get(str(preview.get('kind') or ''), 'before_import')
        import_progress(progress, 'backup', _('Creating safety backup …'))
        backup = {**create_backup(project, reason), 'route_conflicts': import_route_conflicts(project)}
        with undone_unless_finished(project, str(backup.get('file') or ''), preview=clean_token):
            try:
                report = record_import(project, clean_token, _apply_import_unchecked(project, clean_token, conflict_strategy, conflict_map, project_options, progress=progress, backup=backup))
            except BaseException as exc:
                try:
                    _rollback_import_from_backup(project, str(backup.get('file') or ''))
                except Exception as rollback_exc:
                    raise ProjectStateError(_('The import failed and the automatic rollback could not be completed: {error}').format(error=rollback_exc)) from exc
                raise
        drop_previews_set_aside(project)
        return report

def _apply_import_unchecked(project: Path | str, token: str, conflict_strategy: str='skip', conflict_map: dict[str, Any] | None=None, project_options: dict[str, Any] | None=None, progress: Any=None, backup: dict[str, Any] | None=None) -> dict[str, Any]:
    from .archive_io import _safe_zip, _zip_text_member_size_ok, archive_entry, atomic_write_text, import_progress, import_write_progress, keep_member_date
    from .archives import create_backup
    from .config import project_path, read_site_config, strict_json_loads
    from .content import content_slug_set, normalize_public_url
    from .diagnostics import security_now
    from .domain import import_slug, normalize_import_datetime, sanitize_filename, serialize_frontmatter, slugify, now_timestamp
    from .foreign_forms import dates_unreadable, foreign_head
    from .ghost import apply_ghost_import
    from .i18n import _
    from .import_markdown import link_imported_markdown_documents, mark_unimported_markdown_media, markdown_body_without_title, markdown_title_id, markdown_tags_from_meta, markdown_title_from
    from .import_project import _existing_content_target_by_slug, apply_project_import, archive_import_tags, import_tag_link_map, rewrite_import_config_urls, rewrite_import_text_urls, shown_media_renames, was_public_at_source
    from .import_storage import archive_media_refs, archive_source_config, finish_import, import_item_files, IMPORT_KIND_INFO, import_werkstatt_archive_media, imports_dir, media_link_map, safe_plain_import_infos, validate_werkstatt_import_archive
    from .routing import post_url
    from .wordpress_apply import apply_wordpress_import
    project = project_path(project)
    token = sanitize_filename(token or '')
    folder = imports_dir(project) / token
    preview_path = folder / 'preview.json'
    if not preview_path.exists():
        raise ValueError(_('Import preview not found.'))
    preview = strict_json_loads(preview_path.read_text(encoding='utf-8'))
    if not isinstance(preview, dict):
        raise ValueError(_('Import preview not found.'))
    _validate_import_preview_schema(preview)
    kind = preview.get('kind')
    conflict_strategy = str(conflict_strategy or 'skip')
    if conflict_strategy not in {'skip', 'rename', 'manual'}:
        raise ValueError(_('Unknown conflict resolution.'))
    archive_path = folder / str(preview.get('archive_file') or '')
    if not archive_path.exists():
        raise ValueError(_('Import file not found.'))
    if kind == 'project':
        return apply_project_import(project, token, preview, folder, archive_path, conflict_strategy, conflict_map, project_options, backup=backup, progress=progress)
    if kind == 'wordpress':
        return apply_wordpress_import(project, token, preview, archive_path, conflict_strategy, conflict_map, progress=progress, backup=backup)
    if kind == 'ghost':
        import_progress(progress, 'apply', _('Applying Ghost import …'))
        return apply_ghost_import(project, token, preview, archive_path, conflict_strategy, conflict_map, progress=progress, backup=backup)
    info = IMPORT_KIND_INFO.get(kind)
    if not info:
        raise ValueError(_('Unknown import type.'))
    manual_slugs = validate_import_conflict_plan(project, preview, conflict_strategy, conflict_map)
    backup = backup or create_backup(project, 'before_import')
    import_progress(progress, 'plan', _('Preparing import plan …'))
    imported = 0
    skipped = 0
    renamed = 0
    auto_renamed = 0
    manual_renamed = 0
    media_new = 0
    media_reused = 0
    media_renamed = 0
    media_marked = 0
    links_rewritten = 0
    media_map: dict[str, str] = {}
    target_folder = project / info['folder']
    target_folder.mkdir(parents=True, exist_ok=True)
    existing_slugs = content_slug_set(project)
    source = str(preview.get('source') or 'werkstatt')
    with _safe_zip(archive_path) as zf:
        if source == 'markdown':
            safe_plain_import_infos(zf)
            current_config = read_site_config(project)
            # One time for the whole import, so every entry without a date
            # gets the same one, however long the import takes.
            import_time = now_timestamp()
            markdown_tags: dict[str, str] = {}
            planned_files: list[tuple[str, str, dict[str, Any], str]] = []
            title_ids: dict[str, str] = {}
            rows = preview.get('items') or []
            for row_index, row in enumerate(rows, 1):
                if not isinstance(row, dict):
                    continue
                name = str(row.get('file') or '')
                if not name:
                    continue
                import_write_progress(progress, row_index, len(rows), name)
                _zip_text_member_size_ok(zf, name)
                raw = zf.read(name).decode('utf-8-sig')
                meta, body = foreign_head(raw, name)[:2]  # read as the preview read it
                title = markdown_title_from(meta, body, name)
                title_ids[name] = markdown_title_id(meta, body)
                body = markdown_body_without_title(meta, body)
                slug = import_slug(meta.get('slug') or title or Path(name).stem)
                # A reserved system path counts as a conflict exactly like a
                # taken slug: written verbatim it blocks every following build,
                # and the editor refuses the rename that would free it again.
                check_meta = dict(meta)
                check_meta['status'] = str(meta.get('status') or 'entwurf').strip().lower()
                slug_taken = slug in existing_slugs
                reserved_hit = project_import_reserved_target([current_config], kind, check_meta, slug)
                if slug_taken or reserved_hit:
                    if conflict_strategy == 'skip':
                        skipped += 1
                        continue
                    new_slug = manual_slugs.get(name) if conflict_strategy == 'manual' else ''
                    if conflict_strategy == 'manual' and (slug_taken or new_slug):
                        if not new_slug:
                            raise ValueError(_('Manual conflict resolution incomplete.'))
                        if new_slug in existing_slugs:
                            raise ValueError(_('The manual slug “{slug}” is already taken.').format(slug=new_slug))
                        manual_reserved = project_import_reserved_target([current_config], kind, check_meta, new_slug)
                        if manual_reserved:
                            url, segment = manual_reserved
                            raise ValueError(_('This URL ({url}) uses the reserved system path “{segment}”.').format(url=url, segment=segment))
                        existing_slugs.add(new_slug)
                        meta['slug'] = new_slug
                        slug = new_slug
                        renamed += 1
                        manual_renamed += 1
                    else:
                        new_slug = unique_project_import_slug(existing_slugs, kind, check_meta, slug, [current_config])
                        meta['slug'] = new_slug
                        slug = new_slug
                        renamed += 1
                        auto_renamed += 1
                else:
                    existing_slugs.add(slug)
                    meta['slug'] = slug
                meta['title'] = str(meta.get('title') or title).strip()
                if kind == 'posts':
                    # Given the time of the import, a mistyped date would look fine and
                    # the post would go online with the next build (EPD2-01).
                    if dates_unreadable(meta.get('date')):
                        meta['status'] = 'entwurf'
                    meta['date'] = normalize_import_datetime(meta.get('date'), fallback=import_time)
                    meta['modified'] = normalize_import_datetime(meta.get('modified') or meta.get('date'), fallback=meta['date'])
                    meta['status'] = str(meta.get('status') or 'entwurf').strip().lower()
                    for tag_name in markdown_tags_from_meta(meta):
                        tag_slug = slugify(tag_name)
                        if tag_slug:
                            markdown_tags[tag_slug] = tag_name
                else:
                    meta['date'] = normalize_import_datetime(meta.get('date'), fallback=import_time)
                    meta['modified'] = normalize_import_datetime(meta.get('modified') or meta.get('date'), fallback=meta['date'])
                    meta['status'] = str(meta.get('status') or 'entwurf').strip().lower()
                    meta['show_in_menu'] = str(meta.get('show_in_menu') or 'no').strip().lower()
                    meta['sort_order'] = str(meta.get('sort_order') or '100').strip()
                planned_files.append((name, slug, meta, body))
            # Every address is known only now: a link to a later file of the archive goes there too (N8-7).
            urls = {name: normalize_public_url(post_url(current_config, meta) if kind == 'posts' else f'/{slug}/') for name, slug, meta, _body in planned_files}
            for name, slug, meta, body in planned_files:
                body, linked = link_imported_markdown_documents(body, name, urls, title_ids)
                links_rewritten += 1 if linked else 0
                body, marked = mark_unimported_markdown_media(body)
                media_marked += marked
                atomic_write_text(target_folder / f'{slug}.md', serialize_frontmatter(meta, body))
                imported += 1
            tags_added = 0
            tags_reused = 0
            if kind == 'posts' and markdown_tags:
                import_progress(progress, 'tags', _('Merging tags …'))
                tag_rows = [{'name': name, 'slug': slug, 'description': ''} for slug, name in sorted(markdown_tags.items())]
                tags_added, tags_reused = merge_import_tags(project, tag_rows)
        else:
            manifest = validate_werkstatt_import_archive(zf, kind)
            current_config = read_site_config(project)
            source_config = archive_source_config(current_config, manifest)
            source_base = str(source_config.get('base_url') or '')
            plans: list[dict[str, Any]] = []
            path_map: dict[str, str] = {}
            # /slug/ of a post outside the root: a guess, below the real
            # addresses and the tag and category pages of the source (PD-5).
            aliases: dict[str, str] = {}
            unpublished: dict[str, str] = {}
            skipped_posts: list[dict[str, Any]] = []
            for name in import_item_files(zf, kind):
                meta, body = archive_entry(zf, name, kind == 'posts')
                title = meta.get('title') or Path(name).stem.replace('-', ' ').title()
                old_slug = import_slug(meta.get('slug') or Path(name).stem or title)
                slug = old_slug
                # Same rule as in the markdown branch and the project import:
                # a reserved system path is a conflict, not an importable slug.
                check_meta = dict(meta)
                check_meta['status'] = str(meta.get('status') or 'entwurf').strip().lower()
                slug_taken = slug in existing_slugs
                reserved_hit = project_import_reserved_target([current_config], kind, check_meta, slug)
                if (slug_taken or reserved_hit) and conflict_strategy == 'skip':
                    skipped += 1
                    existing_target = _existing_content_target_by_slug(project, current_config, old_slug)
                    real = path_map if was_public_at_source(kind, meta) else unpublished
                    (aliases if kind == 'posts' else real)[normalize_public_url(f'/{old_slug}/')] = existing_target
                    if kind == 'posts':
                        real[normalize_public_url(post_url(source_config, {**meta, 'slug': old_slug}))] = existing_target
                        # Its category still has its page: links to it follow (PD-6).
                        skipped_posts.append(meta)
                    continue
                if slug_taken or reserved_hit:
                    new_slug = manual_slugs.get(name) if conflict_strategy == 'manual' else ''
                    if conflict_strategy == 'manual' and (slug_taken or new_slug):
                        if not new_slug:
                            raise ValueError(_('Manual conflict resolution incomplete.'))
                        if new_slug in existing_slugs:
                            raise ValueError(_('The manual slug “{slug}” is already taken.').format(slug=new_slug))
                        manual_reserved = project_import_reserved_target([current_config], kind, check_meta, new_slug)
                        if manual_reserved:
                            url, segment = manual_reserved
                            raise ValueError(_('This URL ({url}) uses the reserved system path “{segment}”.').format(url=url, segment=segment))
                        slug = new_slug
                        manual_renamed += 1
                    else:
                        slug = unique_project_import_slug(existing_slugs, kind, check_meta, slug, [current_config])
                        auto_renamed += 1
                    renamed += 1
                existing_slugs.add(slug)
                meta['slug'] = slug
                plans.append({'name': name, 'meta': meta, 'body': body, 'old_slug': old_slug, 'slug': slug})
            for plan in plans:
                old_root = normalize_public_url(f"/{plan['old_slug']}/")
                if kind == 'pages':
                    new_url = normalize_public_url(f"/{plan['slug']}/")
                else:
                    row = dict(plan['meta'])
                    row['slug'] = plan['slug']
                    new_url = normalize_public_url(post_url(current_config, row))
                # The address of an entry the source did not publish yields to its tag pages (PE-6).
                real = path_map if was_public_at_source(kind, plan['meta']) else unpublished
                (aliases if kind == 'posts' else real)[old_root] = new_url
                if kind == 'posts':
                    old_row = dict(plan['meta'])
                    old_row['slug'] = plan['old_slug']
                    real[normalize_public_url(post_url(source_config, old_row))] = new_url
            allowed_media = archive_media_refs((serialize_frontmatter(plan['meta'], plan['body']) for plan in plans), current_config.get('base_url'), manifest)
            media_map, media_counts = import_werkstatt_archive_media(project, zf, preview, allowed_media, progress=progress)
            media_new = media_counts.get('media_new', 0)
            media_reused = media_counts.get('media_reused', 0)
            media_renamed = media_counts.get('media_renamed', 0)
            imported_tags = archive_import_tags(zf) if kind == 'posts' else []
            taxonomy_links = import_tag_link_map(project, imported_tags, source_config, current_config, [plan['meta'] for plan in plans] + skipped_posts if kind == 'posts' else [])
            link_map = {**aliases, **unpublished, **taxonomy_links, **path_map, **media_link_map(media_map)}
            for plan_index, plan in enumerate(plans, 1):
                import_write_progress(progress, plan_index, len(plans), str(plan['slug']))
                meta = rewrite_import_config_urls(plan['meta'], link_map, source_base)
                body_before = str(plan['body'] or '')
                body = rewrite_import_text_urls(body_before, link_map, source_base, markdown=True)
                if body != body_before:
                    links_rewritten += 1
                output = serialize_frontmatter(shown_media_renames(meta, media_map, (current_config.get('base_url'), source_base)), body)
                output = renamed_media_refs(output, body, media_map, (current_config.get('base_url'), source_base))
                target = target_folder / f"{plan['slug']}.md"
                atomic_write_text(target, output)
                if kind == 'pages':
                    keep_member_date(zf, plan['name'], target)
                imported += 1
            tags_added = 0
            tags_reused = 0
            if kind == 'posts':
                import_progress(progress, 'tags', _('Merging tags …'))
                tags_added, tags_reused = merge_import_tags(project, imported_tags)
    refuse_import_route_conflicts(project, backup)
    report = {'ok': True, 'kind': 'import', 'import_kind': kind, 'applied_at': security_now(), 'source': archive_path.name, 'conflict_strategy': conflict_strategy, 'safety_backup': backup.get('file', ''), 'counts': {'imported': imported, 'posts_imported': imported if kind == 'posts' else 0, 'pages_imported': imported if kind == 'pages' else 0, 'skipped': skipped, 'renamed': renamed, 'auto_renamed': auto_renamed, 'manual_renamed': manual_renamed, 'preview_conflicts': len(preview.get('conflicts') or []), 'media_new': media_new, 'media_reused': media_reused, 'media_renamed': media_renamed, 'tags_added': tags_added, 'tags_reused': tags_reused, 'media_marked': media_marked, 'links_rewritten': links_rewritten, 'ignored': (preview.get('summary') or {}).get('ignored', 0)}, 'message': _('Import finished. A safety backup was created automatically beforehand.') + (' ' + _('{n} media reference(s) from the ZIP were not imported and are marked as a note in the text.').format(n=media_marked) if media_marked else ''), 'source_format': source}
    return finish_import(project, token, report, 'werkstatt-import')
RESET_MODES = {'design', 'menus_widgets', 'structure', 'settings', 'demo_content', 'project'}
RESET_STRUCTURE_KEYS = ['search_noscript_text', 'search_hit_text', 'search_highlight', 'post_url_mode', 'post_section_slug', 'post_section_title', 'post_section_description', 'post_index_enabled', 'category_enabled', 'category_slug', 'category_permalink_fallback', 'tags_enabled', 'tags_slug', 'archive_enabled', 'archive_slug', 'pagination_slug', 'tag_robots', 'category_robots', 'rss_enabled', 'search_enabled', 'search_slug', 'search_header_position', 'label_categories', 'label_category', 'label_tags', 'label_tag', 'tag_prefix', 'label_count_one', 'label_count', 'publish_used_media_only']  # the structure panel and what shapes addresses; title and feed texts go with "all settings" (W113-04)

def _reset_default_menus_for_current_structure(project: Path, config: dict[str, Any], default_config: dict[str, Any]) -> dict[str, Any]:
    """Return localized starter menus whose generated targets match the current structure."""
    from .structure_links import migrate_structure_menu_links
    adjusted = copy.deepcopy(default_config)
    for key in RESET_STRUCTURE_KEYS:
        adjusted[key] = copy.deepcopy(config.get(key, adjusted.get(key)))
    migrate_structure_menu_links(project, default_config, adjusted)
    return adjusted

def _remove_reset_post_menu_links(config: dict[str, Any], removed_paths: Iterable[str]) -> bool:
    """Remove explicit menu links to posts intentionally replaced by a demo reset."""
    from .content import _menu_url_matches_page_path, normalize_public_url
    targets = {normalize_public_url(path) for path in removed_paths if str(path or '').strip()}
    if not targets:
        return False
    changed = False
    for menu_key in ('menu', 'footer_menu', 'widget_menu'):
        items = config.get(menu_key)
        if not isinstance(items, list):
            continue
        kept: list[dict[str, Any]] = []
        for item in items:
            if isinstance(item, dict) and any((_menu_url_matches_page_path(config, item.get('url'), target) for target in targets)):
                changed = True
                continue
            kept.append(item)
        config[menu_key] = kept
    return changed

@_synchronized
def reset_project(project: Path | str, mode: str) -> dict[str, Any]:
    from .contracts import ProjectStateError
    from .archives import make_backup
    from .config import _compute_site_document, project_path, read_site_config, write_site_config
    from .content import load_pages, load_posts
    from .diagnostics import list_security_files
    from .i18n import _
    from .locking import _build_process_lock
    from .media import list_media
    from .persistence import _commit_settings_pair, _recover_project_transactions
    from .routing import post_url, structure_summary
    from .site_build import build_site
    from .starter import _public_language_from_config, localized_default_site, localized_empty_site, localized_sample_site, write_demo_content_for_language
    from .taxonomy import ensure_state_files_valid_for_mutation, list_tags, write_tag_registry
    from .theme_styles import read_custom_css
    from .trash import list_trash
    project = project_path(project)
    mode = str(mode or '').strip()
    if mode not in RESET_MODES:
        raise ValueError(_('Unknown reset option.'))
    # The lock is taken before the first read and held without a gap across the
    # safety backup and the change. Reading the settings first and locking later
    # meant a separate process could save between the backup and the reset, and
    # that saved change was then silently overwritten by the state read earlier;
    # the backup no longer described the moment right before the reset either.
    # The lock is reentrant for this project, so the backup keeps working inside.
    with _build_process_lock(project):
        _recover_project_transactions(project)
        return _reset_project_locked(project, mode)


def _reset_project_locked(project: Path, mode: str) -> dict[str, Any]:
    from .contracts import ProjectStateError
    from .archives import make_backup
    from .config import _compute_site_document, read_site_config, write_site_config
    from .content import load_pages, load_posts
    from .diagnostics import list_security_files
    from .i18n import _
    from .media import list_media
    from .persistence import _commit_settings_pair
    from .routing import post_url, structure_summary
    from .site_build import build_site
    from .starter import _public_language_from_config, localized_default_site, localized_empty_site, localized_sample_site, write_demo_content_for_language
    from .taxonomy import ensure_state_files_valid_for_mutation, list_tags, write_tag_registry
    from .theme_styles import read_custom_css
    from .trash import list_trash
    # The rows with their ids; a list the reset replaces holds new rows (settings_merge.rows_replacing).
    from .settings_merge import site_rows_replaced, site_rows_shown
    config = site_rows_shown(project, read_site_config(project))
    public_language = _public_language_from_config(config)
    if config.get('starter_profile') == 'empty':
        default_config = localized_empty_site(public_language, config.get('studio_language'))
    elif config.get('starter_profile') == 'sample':
        default_config = localized_sample_site(public_language, config.get('studio_language'))
    else:
        default_config = localized_default_site(public_language, config.get('studio_language'))
    default_config['setup_completed'] = config.get('setup_completed') or 'yes'
    default_config['starter_profile'] = config.get('starter_profile') or 'legacy'
    default_config['starter_language'] = config.get('starter_language') or public_language
    known = import_route_conflicts(project)
    backup = make_backup(project)
    ensure_state_files_valid_for_mutation(project)
    with undone_unless_finished(project, Path(backup).name, public=(project / 'public').exists() or (project / 'public').is_symlink()):
        try:
            if mode == 'design':
                design_reset_keys = ['custom_head_html', 'custom_body_html', 'theme', 'accent', 'custom_accent', 'custom_palette', 'background_color', 'panel_color', 'text_color', 'line_color', 'code_background_color', 'title_mark', 'layout', 'list_layout', 'color_toggle_enabled', 'width', 'color_mode', 'header_style', 'header_branding', 'show_subtitle', 'title_width', 'footer_text', 'footer_align', 'copyright_enabled', 'copyright_text', 'post_title_size', 'typography_style', 'content_density', 'block_style', 'corner_style', 'shadow_style', 'image_lightbox', 'show_featured_image_post', 'show_featured_image_list', 'show_post_summary_detail', 'show_page_summary_detail', 'fediverse_share_enabled', 'fediverse_share_style', 'mobile_menu', 'label_menu_button', 'post_end', 'related_count', 'label_previous_post', 'label_next_post', 'label_related_posts', 'back_to_top_enabled', 'show_date', 'show_date_time', 'show_tags', 'show_category', 'show_status', 'show_reading_time', 'show_author_public', 'show_modified_date', 'show_modified_time', 'show_page_date', 'show_page_date_time', 'show_page_modified_date', 'show_page_modified_time', 'reading_wpm', 'pagination_enabled', 'posts_per_page', 'sidebar_enabled', 'sidebar_position', 'sidebar_mobile', 'show_last_updated', 'last_updated_position', 'last_updated_text', 'studio_mode', 'zen_width', 'zen_font_size']
                for key in design_reset_keys:
                    config[key] = copy.deepcopy(default_config[key])
                _commit_settings_pair(project, _compute_site_document(project, config), '')
            elif mode == 'menus_widgets':
                adjusted_defaults = _reset_default_menus_for_current_structure(project, config, default_config)
                for key in ['menu', 'footer_menu_enabled', 'footer_menu', 'widget_menu', 'widgets']:
                    config[key] = copy.deepcopy(adjusted_defaults[key])
                write_site_config(project, site_rows_replaced(project, config))
            elif mode == 'structure':
                for key in RESET_STRUCTURE_KEYS:
                    config[key] = copy.deepcopy(default_config[key])
                write_site_config(project, config)
            elif mode == 'settings':
                _commit_settings_pair(project, _compute_site_document(project, site_rows_replaced(project, default_config)), '')
            elif mode == 'demo_content':
                old_post_paths = {post_url(config, post) for post in load_posts(project)}
                write_demo_content_for_language(project, _public_language_from_config(config))
                new_post_paths = {post_url(config, post) for post in load_posts(project)}
                if _remove_reset_post_menu_links(config, old_post_paths - new_post_paths):
                    write_site_config(project, config)
            elif mode == 'project':
                for d in [project / 'content', project / 'pages', project / 'static' / 'images', project / 'static' / 'downloads', project / 'trash']:
                    if d.exists() or d.is_symlink():
                        if d.is_dir() and (not d.is_symlink()):
                            shutil.rmtree(d)
                        else:
                            d.unlink(missing_ok=True)
                    d.mkdir(parents=True, exist_ok=True)
                for keep in [project / 'static' / 'images' / '.keep', project / 'static' / 'downloads' / '.keep']:
                    keep.touch()
                empty_config = localized_empty_site(public_language, config.get('studio_language'))
                _commit_settings_pair(project, _compute_site_document(project, site_rows_replaced(project, empty_config)), '')
                write_tag_registry(project, [])
            # What the reset wrote may not leave two pages with one address; refused, it goes back like any failed reset (AP-59).
            refuse_import_route_conflicts(project, {'route_conflicts': known}, imported=False)
        except BaseException as exc:
            try:
                _rollback_import_from_backup(project, Path(backup).name)
            except Exception as rollback_exc:
                raise ProjectStateError(_('The reset failed and the automatic rollback could not be completed: {error}').format(error=rollback_exc)) from exc
            raise
        # The website is rebuilt inside the change, the old one set aside: a
        # stop before the rebuild left the old website beside the reset project
        # (RN-08), one after it the new website beside the project put back
        # (T-01, D-04). Now the next entry puts back both.
        set_public_aside(project)
        build_result: dict[str, Any] | None = None
        public_rebuilt = False
        public_error = ''
        try:
            build_result = build_site(project)
            public_rebuilt = True
        except Exception as exc:
            public_error = str(exc)
            public = project / 'public'
            if public.exists():
                shutil.rmtree(public, ignore_errors=True)
            public.mkdir(parents=True, exist_ok=True)
    drop_public_set_aside(project)
    fresh_config = read_site_config(project)
    # sort_date is a datetime and cannot be serialised; the HTTP layer only
    # ever overwrote it by accident, through the order of its dict merge.
    posts = [{key: value for key, value in post.items() if key != 'sort_date'} for post in load_posts(project)]
    return {'backup': backup, 'site': fresh_config, 'custom_css': read_custom_css(project), 'posts': posts, 'pages': load_pages(project), 'tags': list_tags(project), 'media': list_media(project), 'trash': list_trash(project), 'safety': list_security_files(project), 'structure': structure_summary(fresh_config), 'build': build_result, 'public_rebuilt': public_rebuilt, 'public_error': public_error}
