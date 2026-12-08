# SPDX-License-Identifier: AGPL-3.0-only
# Werkstatt – © 2026 Jools – https://kjojo.de
# GNU AGPL v3 with additional terms under section 7, see LICENSE
"""Safe import staging, manifests, and imported-media helpers."""

from __future__ import annotations


import datetime as _dt


import hashlib
import json


import re
import shutil


import time

import unicodedata
import zipfile


from pathlib import Path
from typing import Any
from urllib.parse import unquote

from .domain import safe_urlparse
from .locking import _synchronized
from .restore import IMPORT_PREVIEW_TTL_SECONDS

def cleanup_stale_import_previews(project: Path | str, ttl_seconds: int=IMPORT_PREVIEW_TTL_SECONDS) -> None:
    """Clean up orphaned import preview folders.

    Apply and discard delete the token folder immediately. If the browser
    or the server dies in between, one folder per preview with the
    complete upload (up to 512 MiB) would otherwise stay permanently under imports/.
    Reports (*.report.json) are user data and stay untouched.
    """
    root = imports_dir(project)
    cutoff = time.time() - max(0, int(ttl_seconds))
    try:
        entries = list(root.iterdir())
    except OSError:
        return
    for entry in entries:
        if not entry.name.startswith('import-') or not entry.is_dir():
            continue
        try:
            if entry.stat().st_mtime < cutoff:
                shutil.rmtree(entry, ignore_errors=True)
        except OSError:
            continue

def cleanup_import_preview(project: Path | str, token: str) -> bool:
    from .domain import sanitize_filename
    token = sanitize_filename(token or '')
    if not token:
        return False
    folder = imports_dir(project) / token
    try:
        folder.relative_to(imports_dir(project))
    except ValueError:
        return False
    if folder.exists() and folder.is_dir():
        shutil.rmtree(folder, ignore_errors=True)
        return True
    return False


def finish_import(project: Path, token: str, report: dict[str, Any], prefix: str) -> dict[str, Any]:
    """The end every import shares, inside its change: what it took in has to
    fit into a backup. Measured after the preview had gone and the report said
    "finished", a refused import left a report of success and nothing to try
    again with (RN-06, NN-07)."""
    from .archives import require_backup_room
    require_backup_room(project)
    return {**report, 'report_prefix': prefix}


def record_import(project: Path, token: str, report: dict[str, Any]) -> dict[str, Any]:
    """Its report, and its preview set aside, as the last steps inside the
    import's change, both named in its mark: a stop before the end takes the
    report away and gives the preview back (T-06, D-05), a stop after it
    leaves no preview to import a second time (VA-02, VB-04). The preview
    set aside goes after the end (drop_previews_set_aside)."""
    from .archive_io import _fsync_directory, atomic_write_text, replace_path
    from .diagnostics import security_stamp, unique_report_path
    from .import_rollback import PREVIEW_SET_ASIDE, note_pending_change
    prefix = report.pop('report_prefix')
    report_path = unique_report_path(imports_dir(project), f'{prefix}-{security_stamp()}')
    note_pending_change(project, {'report': report_path.name})
    atomic_write_text(report_path, json.dumps(report, ensure_ascii=False, indent=2) + '\n')
    report['report'] = str(report_path)
    replace_path(imports_dir(project) / token, imports_dir(project) / (PREVIEW_SET_ASIDE + token))
    _fsync_directory(imports_dir(project))
    return report

@_synchronized
def restore_existing_backup(project: Path | str, backup_name: str) -> dict[str, Any]:
    from .config import project_path
    from .i18n import _
    from .restore import restore_backup
    project = project_path(project)
    # The file chosen from the list, by its own name: made portable, "Meine
    # Sicherung.zip" was "Meine-Sicherung.zip", another backup if there is one (WK-05).
    name = str(backup_name or '')
    if name in {'.', '..'} or any(char in '/\\\x00' for char in name) or Path(name).suffix.lower() != '.zip':
        raise ValueError(_('Please select a ZIP backup.'))
    path = (project / 'backups' / name).resolve()
    try:
        path.relative_to((project / 'backups').resolve())
    except ValueError as exc:
        raise ValueError(_('Backup path not allowed.')) from exc
    if not path.exists() or not path.is_file():
        raise ValueError(_('Backup was not found.'))
    return restore_backup(project, path, path.name)
IMPORT_KIND_INFO = {'posts': {'folder': 'content', 'label': 'Posts'}, 'pages': {'folder': 'pages', 'label': 'Pages'}}
IMPORT_REQUEST_INFO = {'posts': {'target': 'posts', 'source': 'werkstatt', 'label': 'Posts'}, 'pages': {'target': 'pages', 'source': 'werkstatt', 'label': 'Pages'}, 'markdown_posts': {'target': 'posts', 'source': 'markdown', 'label': 'Markdown folder → posts'}, 'markdown_pages': {'target': 'pages', 'source': 'markdown', 'label': 'Markdown folder → pages'}, 'project': {'target': 'project', 'source': 'project', 'label': 'Import Werkstatt project'}, 'wordpress': {'target': 'wordpress', 'source': 'wordpress', 'label': 'Import WordPress WXR'}, 'ghost': {'target': 'ghost', 'source': 'ghost', 'label': 'Import Ghost JSON'}}

def normalize_import_request(kind: str) -> dict[str, str]:
    from .i18n import _
    key = str(kind or 'posts').strip().lower().replace('-', '_')
    info = IMPORT_REQUEST_INFO.get(key)
    if not info:
        raise ValueError(_('Unknown import type.'))
    return {'requested': key, 'target': info['target'], 'source': info['source'], 'label': info['label']}

def imports_dir(project: Path | str) -> Path:
    from .diagnostics import security_dir
    return security_dir(project, 'imports')

def file_hash_path(path: Path) -> str:
    h = hashlib.sha256()
    with path.open('rb') as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b''):
            h.update(chunk)
    return h.hexdigest()

def import_token() -> str:
    return 'import-' + _dt.datetime.now().strftime('%Y%m%d-%H%M%S-%f')

def archive_member_path(name: str) -> Path:
    from .archive_io import _portable_archive_member_name
    from .i18n import _
    portable_name = _portable_archive_member_name(name)
    rel = Path(portable_name)
    if rel.is_absolute() or '..' in rel.parts:
        raise ValueError(_('The archive contains an unsafe path.'))
    return rel

def is_ignored_import_member(name: str) -> bool:
    from .defaults import IGNORED_IMPORT_DIRS, IGNORED_IMPORT_FILES
    rel = archive_member_path(name)
    parts = [p for p in rel.parts if p]
    if not parts:
        return True
    if parts[-1] in IGNORED_IMPORT_FILES:
        return True
    return any((part in IGNORED_IMPORT_DIRS for part in parts))

def safe_zip_infos(zf: zipfile.ZipFile) -> list[zipfile.ZipInfo]:
    from .archives import validate_archive_member
    from .i18n import _
    infos = []
    for info in zf.infolist():
        name = info.filename
        if not name or name.endswith('/'):
            continue
        rel = validate_archive_member(name)
        if rel.as_posix() == 'manifest.json':
            infos.append(info)
            continue
        if rel.parts and rel.parts[0] in {'content', 'pages', 'static'}:
            infos.append(info)
            continue
        if rel.as_posix() == 'tags.json':
            infos.append(info)
            continue
        raise ValueError(_('Disallowed path in the import: {name}').format(name=name))
    return infos

def safe_plain_import_infos(zf: zipfile.ZipFile) -> list[zipfile.ZipInfo]:
    infos = []
    for info in zf.infolist():
        name = info.filename
        if not name or name.endswith('/'):
            continue
        archive_member_path(name)
        if is_ignored_import_member(name) or _is_apple_double_member(zf, info):
            continue
        infos.append(info)
    return infos

def _is_apple_double_member(zf: zipfile.ZipFile, info: zipfile.ZipInfo) -> bool:
    """A ._name file of macOS outside __MACOSX/, as a ZIP packed from a stick
    holds it beside the text: the rule of media.is_apple_double (MAC-1-N3)."""
    from .media import APPLE_DOUBLE_MAGIC
    if not archive_member_path(info.filename).name.startswith('._') or info.file_size < 4:
        return False
    try:
        with zf.open(info) as handle:
            return handle.read(4) == APPLE_DOUBLE_MAGIC
    except (OSError, RuntimeError, zipfile.BadZipFile, NotImplementedError):
        return False

def read_import_manifest(zf: zipfile.ZipFile) -> dict[str, Any]:
    from .archive_io import _zip_text_member_size_ok
    from .config import strict_json_loads
    from .i18n import _
    try:
        _zip_text_member_size_ok(zf, 'manifest.json')
        manifest = strict_json_loads(zf.read('manifest.json').decode('utf-8'))
    except Exception as exc:
        raise ValueError(_('This file is not a valid Werkstatt export.')) from exc
    if not isinstance(manifest, dict) or manifest.get('format') != 'werkstatt-archive-v1':
        raise ValueError(_('This file is not a valid Werkstatt export.'))
    archive_type = manifest.get('type')
    if not isinstance(archive_type, str) or archive_type not in {'project', 'posts', 'pages', 'backup'}:
        raise ValueError(_('This file contains an unknown Werkstatt archive type.'))
    return manifest

def _import_manifest_name_key(name: str) -> str:
    return unicodedata.normalize('NFC', str(name or '').rstrip('/')).casefold()

def _validate_werkstatt_import_text(zf: zipfile.ZipFile, name: str) -> str:
    from .archive_io import _zip_text_member_size_ok
    from .i18n import _
    _zip_text_member_size_ok(zf, name)
    try:
        text = zf.read(name).decode('utf-8')
    except UnicodeDecodeError as exc:
        raise ValueError(_('Text file in the import is not valid UTF-8: {name}').format(name=name)) from exc
    if '\x00' in text:
        raise ValueError(_('Text file in the import contains an invalid null byte: {name}').format(name=name))
    return text

def _refuse_other_werkstatt_archives_in_project_import(zf: zipfile.ZipFile) -> None:
    """Name the right place before the path checks can mislead.

    A backup also holds the trash, which a project import never accepts, so
    the path checks used to reject it with “Disallowed path … trash/…” before
    the archive type was looked at. Nothing is accepted here: an archive that
    is not a Werkstatt archive at all still goes through the path checks and
    the full validation below.
    """
    from .i18n import _
    try:
        archive_type = str(read_import_manifest(zf).get('type') or '')
    except ValueError:
        return
    if archive_type != 'project':
        raise ValueError(_('Please choose a Werkstatt project export for the project import. Backups are loaded via “Restore backup”.'))

def validate_werkstatt_import_archive(zf: zipfile.ZipFile, expected_type: str) -> dict[str, Any]:
    """Validate a Werkstatt-generated import before preview or apply.

    Old exports without SHA256 metadata remain readable, but whenever ``includes``
    or SHA256 data are present they must describe the exact ZIP contents. This
    prevents a modified export from looking authentic merely because its manifest
    still says it was created by Werkstatt.
    """
    from .archives import _zip_sha256
    from .config import THEME_MANIFEST_FORMAT, strict_json_loads
    from .i18n import _
    from .import_project import safe_project_import_infos
    from .theme_styles import validate_custom_css_text
    expected_type = str(expected_type or '').strip()
    if expected_type == 'project':
        _refuse_other_werkstatt_archives_in_project_import(zf)
        infos = safe_project_import_infos(zf)
    elif expected_type in {'posts', 'pages'}:
        infos = safe_zip_infos(zf)
    else:
        raise ValueError(_('Unknown import type.'))
    manifest = read_import_manifest(zf)
    archive_type = str(manifest.get('type') or '')
    if archive_type != expected_type:
        if expected_type == 'project':
            raise ValueError(_('Please choose a Werkstatt project export for the project import. Backups are loaded via “Restore backup”.'))
        raise ValueError(_('This export contains “{archive_type}” and does not match the import type “{kind}”.').format(archive_type=archive_type, kind=expected_type))
    actual = [info.filename for info in infos if info.filename != 'manifest.json' and (not info.is_dir())]
    actual_keys = [_import_manifest_name_key(name) for name in actual]
    if len(actual_keys) != len(set(actual_keys)):
        raise ValueError(_('The Werkstatt import contains duplicate file paths.'))
    actual_set = set(actual)
    required = {'site.json', 'tags.json'} if expected_type == 'project' else {'tags.json'} if expected_type == 'posts' else set()
    missing = sorted(required - actual_set)
    if missing:
        raise ValueError(_('Required files are missing from the Werkstatt import: {names}').format(names=', '.join(missing)))
    if expected_type == 'posts' and any((name.startswith('pages/') for name in actual)):
        raise ValueError(_('A post import may not contain page files.'))
    if expected_type == 'pages' and any((name.startswith('content/') for name in actual)):
        raise ValueError(_('A page import may not contain post files.'))
    includes = manifest.get('includes')
    if includes is not None:
        if not isinstance(includes, list) or not all((isinstance(name, str) for name in includes)):
            raise ValueError(_('The import manifest does not contain a valid file list.'))
        listed = [archive_member_path(name).as_posix() for name in includes]
        listed_keys = [_import_manifest_name_key(name) for name in listed]
        if len(listed_keys) != len(set(listed_keys)) or set(listed) != actual_set:
            raise ValueError(_('The file list and the actual Werkstatt import contents do not match.'))
    hashes = manifest.get('sha256')
    if manifest.get('integrity') == 'sha256' and (not isinstance(hashes, dict)):
        raise ValueError(_('The Werkstatt import is missing its declared SHA256 checksums.'))
    if hashes is not None:
        if not isinstance(hashes, dict) or set(hashes) != actual_set:
            raise ValueError(_('The SHA256 file list and the actual Werkstatt import contents do not match.'))
        for name in actual:
            expected = str(hashes.get(name) or '').lower()
            if not re.fullmatch('[0-9a-f]{64}', expected) or _zip_sha256(zf, name) != expected:
                raise ValueError(_('SHA256 verification failed for import file: {name}').format(name=name))
    for name in actual:
        rel = Path(name)
        if rel.parts and rel.parts[0] in {'content', 'pages'}:
            _validate_werkstatt_import_text(zf, name)
        elif name == 'site.json':
            try:
                state = strict_json_loads(_validate_werkstatt_import_text(zf, name))
            except (json.JSONDecodeError, ValueError, RecursionError) as exc:
                raise ValueError(_('State file in the import is not valid JSON: site.json')) from exc
            if not isinstance(state, dict):
                raise ValueError(_('State file in the import must be a JSON object: site.json'))
        elif name == 'tags.json':
            try:
                tags = strict_json_loads(_validate_werkstatt_import_text(zf, name))
            except (json.JSONDecodeError, ValueError, RecursionError) as exc:
                raise ValueError(_('Tag file in the import is not valid JSON: tags.json')) from exc
            if not isinstance(tags, (list, dict)):
                raise ValueError(_('Tag file in the import must be a list or JSON object: tags.json'))
        elif name == 'static/custom.css':
            validate_custom_css_text(_validate_werkstatt_import_text(zf, name))
        elif rel.parts and rel.parts[0] == 'themes-local':
            text = _validate_werkstatt_import_text(zf, name)
            if rel.name == 'theme.css':
                validate_custom_css_text(text)
            elif rel.name == 'theme.json':
                try:
                    theme_data = strict_json_loads(text)
                except (json.JSONDecodeError, ValueError, RecursionError) as exc:
                    raise ValueError(_('The theme description is invalid.')) from exc
                if not isinstance(theme_data, dict) or theme_data.get('format') != THEME_MANIFEST_FORMAT:
                    raise ValueError(_('The theme description is invalid.'))
    return manifest

def import_item_files(zf: zipfile.ZipFile, kind: str) -> list[str]:
    from .i18n import _
    if kind not in IMPORT_KIND_INFO:
        raise ValueError(_('Unknown import type.'))
    folder = IMPORT_KIND_INFO[kind]['folder'] + '/'
    return sorted([name for name in zf.namelist() if name.startswith(folder) and name.endswith('.md') and (not name.endswith('/'))])

def import_media_files(zf: zipfile.ZipFile) -> list[str]:
    from .archives import _safe_static_media_member
    allowed = ('static/images/', 'static/downloads/')
    # A ._name of macOS from an older archive became a medium under the cleaned name (MAC-1-N4).
    return sorted([name for name in zf.namelist() if name.startswith(allowed) and (not name.endswith('/')) and (Path(name).name != '.keep') and _safe_static_media_member(archive_member_path(name)) and not _is_apple_double_member(zf, zf.getinfo(name))])

def werkstatt_media_source_url(name: str) -> str:
    """Original public URL of a media member in a Werkstatt archive.

    The source URL must preserve Unicode, spaces and emoji exactly as exported.
    Portable ASCII cleanup belongs to the destination path only; applying it here
    would make encoded references in Markdown impossible to match during import.
    """
    rel = archive_member_path(name)
    if len(rel.parts) < 3 or rel.parts[0] != 'static' or rel.parts[1] not in {'images', 'downloads'}:
        return ''
    subparts = [str(part) for part in rel.parts[2:] if part]
    if not subparts or subparts[-1] == '.keep':
        return ''
    return '/' + rel.parts[1] + '/' + Path(*subparts).as_posix()

def _media_ref_key(value: Any) -> str:
    """The file an address names, read as the browser reads it: once decoded."""
    from .content import normalize_public_url
    raw = str(value or '').strip()
    path = unquote(safe_urlparse(raw).path or raw).replace('\\', '/')
    return normalize_public_url(path) if path.startswith(('/images/', '/downloads/')) else path

def target_for_werkstatt_media_url(project: Path, source_url: str, source_hash: str, reserved: dict[str, str] | None=None) -> tuple[Path, str, str]:
    """Compute target path, target URL and status for Werkstatt archive media.

    ``reserved`` collects the target names this import has already handed out.
    Two different archive members can sanitize to the same portable file name -
    ``a b.png`` and ``a-b.png`` both become ``a-b.png`` - and every target used
    to be computed before the first file was copied, so both were reported as
    new, both were written to the same path and the second silently replaced the
    first. A name is therefore taken as soon as it is planned, not once it
    exists on disk.
    """
    from .application import unique_media_target
    from .config import _portable_existing_sibling, _portable_path_key
    from .domain import sanitize_filename
    from .i18n import _
    url = str(source_url or '').strip()
    if not url.startswith(('/images/', '/downloads/')):
        raise ValueError(_('Invalid media path in the Werkstatt archive.'))
    rel = Path(url.lstrip('/'))
    safe_parts = [sanitize_filename(part) for part in rel.parts if part]
    if len(safe_parts) < 2 or safe_parts[0] not in {'images', 'downloads'}:
        raise ValueError(_('Invalid media path in the Werkstatt archive.'))
    taken = reserved if reserved is not None else {}
    target = project / 'static' / Path(*safe_parts)
    target_url = '/' + Path(*safe_parts).as_posix()
    state = 'new'
    planned = taken.get(_portable_path_key(target.as_posix()))
    existing = _portable_existing_sibling(target)
    if planned is not None and planned != str(source_url or ''):
        # Another member of this very archive already claimed the name.
        state = 'rename'
        target = unique_media_target(project, target, reserved=set(taken))
        target_url = '/' + target.relative_to(project / 'static').as_posix()
    elif existing is not None:
        if existing.is_file() and file_hash_path(existing) == source_hash:
            state = 'reuse'
            target = existing
            target_url = '/' + target.relative_to(project / 'static').as_posix()
        else:
            state = 'rename'
            target = unique_media_target(project, target, reserved=set(taken))
            target_url = '/' + target.relative_to(project / 'static').as_posix()
    taken.setdefault(_portable_path_key(target.as_posix()), str(source_url or ''))
    return (target, target_url, state)

def analyze_werkstatt_archive_media(project: Path | str, zf: zipfile.ZipFile) -> list[dict[str, Any]]:
    """Create a media preview for Werkstatt-own archives.

    Important: this is not an external media import. It is the return route for media
    that Werkstatt itself wrote into project, post or page exports.
    """
    from .archives import _zip_sha256
    from .config import project_path
    project = project_path(project)
    rows: list[dict[str, Any]] = []
    # One shared reservation for the whole archive: the plan is made before any
    # file is copied, so two members that sanitize to one name have to be told
    # apart here rather than on disk.
    reserved: dict[str, str] = {}
    for name in import_media_files(zf):
        source_url = werkstatt_media_source_url(name)
        if not source_url:
            continue
        info = zf.getinfo(name)
        source_hash = _zip_sha256(zf, name)
        target, target_url, state = target_for_werkstatt_media_url(project, source_url, source_hash, reserved)
        rows.append({'file': name, 'name': Path(name).name, 'source_url': source_url, 'target_url': target_url, 'target': target.relative_to(project).as_posix(), 'state': state, 'size': int(info.file_size)})
    return rows

def archive_source_config(current_config: dict[str, Any], manifest: dict[str, Any]) -> dict[str, Any]:
    """The target's settings with the address and post structure of the source.

    A partial import worked out the old addresses of its entries with the
    target's structure, so a link to /journal/second/ stayed although the post
    now lives at /second/ (IMP-01). An archive without these keys keeps the
    target's settings, as before.
    """
    from .routing import POST_ROUTING_KEYS
    config = dict(current_config)
    routing = (manifest or {}).get('post_routing')
    if isinstance(routing, dict):
        config.update({key: value for key, value in routing.items() if key in POST_ROUTING_KEYS and isinstance(value, str)})
    source = str((manifest or {}).get('base_url') or '').strip()
    if safe_urlparse(source).scheme in {'http', 'https'} and safe_urlparse(source).netloc:
        config['base_url'] = source
    return config

def archive_media_refs(texts: Any, target_base_url: Any, manifest: dict[str, Any]) -> set[str]:
    """The media a partial import may bring along: every local reference in the
    entries, read with the target's address and with the one the export was made
    under. Read with the target's address alone, a file that the entries name by
    the old absolute address was promised in the preview and then left out (U-07).
    """
    from .domain import parse_frontmatter
    from .media import _iter_local_media_refs, _normal_media_usage_url, markdown_media_urls
    bases = [str(target_base_url or '')]
    source = str((manifest or {}).get('base_url') or '').strip()
    parsed = safe_urlparse(source)
    if parsed.scheme in {'http', 'https'} and parsed.netloc:
        bases.append(source)
    refs: set[str] = set()
    for text in texts:
        # The head too, on the safe side; the text as the website renders it (ST-02).
        meta, body = parse_frontmatter(text)
        for base in bases:
            refs.update(_iter_local_media_refs(text, base))
            refs.update(markdown_media_urls(body, base))
            # The caption of the featured image is Markdown as well (FB-1).
            refs.update(markdown_media_urls(str(meta.get('featured_image_caption') or ''), base))
            # An image field is one address, read as the build and the export read it: the
            # search through the text ended at a blank in it, and the file stayed behind (WS-11).
            refs.update(url for url in (_normal_media_usage_url(meta.get(key, ''), base, decoded=True) for key in ('featured_image', 'image')) if url)
    return refs

def media_link_map(media_map: dict[str, str]) -> dict[str, str]:
    """Each file of the archive under its own address, for the link rewriting.

    With the other addresses of an import, an absolute address of the source
    site in a link, image, href, src or CSS url() then becomes the local one:
    the file lives in this project now, and the old host named a file the old
    site may never have had (IMP-02). A new file name follows afterwards, once,
    in replace_media_refs. Text outside such a reference keeps its address.
    """
    # Keyed by the file's path, it gives the file's address: written as the path,
    # "/images/a%20b.png" (the file with a percent sign) was read as "a b.png"
    # by the next step and the post showed the other picture (WS-10).
    from .media import media_href
    return {path: media_href(path) for path in media_map if path.startswith(('/images/', '/downloads/'))}

def media_rows_for_refs(rows: list[dict[str, Any]], allowed_source_urls: set[str]) -> list[dict[str, Any]]:
    # Both are file paths already: decoded again, "a%20b.png" chose "a b.png" (WS-10).
    allowed = {str(url) for url in allowed_source_urls if str(url).startswith(('/images/', '/downloads/'))}
    return [row for row in rows if str(row.get('source_url') or '') in allowed]

def import_werkstatt_archive_media(project: Path | str, zf: zipfile.ZipFile, preview: dict[str, Any], allowed_source_urls: set[str] | None=None, progress: Any=None) -> tuple[dict[str, str], dict[str, int]]:
    """Copy media from Werkstatt-own archives and return URL rewrites.

    External import formats stay media-free. This function is used only for
    Werkstatt exports, so that export and import round-trip cleanly.
    """
    from .archive_io import _atomic_copy_zip_member, import_progress
    from .config import project_path
    from .domain import require_contained_path
    from .i18n import _
    project = project_path(project)
    rows = analyze_werkstatt_archive_media(project, zf)
    if allowed_source_urls is not None:
        rows = media_rows_for_refs(rows, allowed_source_urls)
    media_map: dict[str, str] = {}
    counts = {'media_new': 0, 'media_reused': 0, 'media_renamed': 0}
    for index, row in enumerate(rows, 1):
        import_progress(progress, 'media', _('Copying media …'), index, len(rows))
        name = str(row.get('file') or '')
        source_url = str(row.get('source_url') or werkstatt_media_source_url(name))
        target_url = str(row.get('target_url') or source_url)
        if not name or not source_url or (not target_url.startswith(('/images/', '/downloads/'))):
            continue
        state = str(row.get('state') or 'new')
        # Every file of the archive is mapped, an unchanged one to itself: an
        # address of the source site then names the local file (IMP-02).
        # One key per file, its path. With its address beside it, "a%20b.png"
        # (the path of one file) was also the address of "a b.png", and both
        # posts showed one picture after the import (WS-10).
        media_map[source_url] = target_url
        if state == 'reuse':
            counts['media_reused'] += 1
            continue
        target = project / 'static' / target_url.lstrip('/')
        # The same rule as an upload (W-03): a linked media folder, static/ or
        # subfolder would carry the imported file out of the project.
        media_root = project / 'static' / target_url.lstrip('/').split('/', 1)[0]
        require_contained_path(project, media_root, target)
        target.parent.mkdir(parents=True, exist_ok=True)
        require_contained_path(project, media_root, target)
        _atomic_copy_zip_member(zf, name, target, keep_date=True)
        if state == 'rename':
            counts['media_renamed'] += 1
        else:
            counts['media_new'] += 1
    return (media_map, counts)

def backup_takes(rel: Path, path: Path) -> bool:
    """Whether a full backup takes this file of a data folder: the rule of
    collect_archive_files for backups, read for a path relative to the project
    and the file itself, wherever it lies now."""
    from .archives import _safe_static_backup_member, archive_leaves_out
    parts = rel.parts
    if not (path.is_file() and not path.is_symlink()) or not parts or '__pycache__' in parts:
        return False
    if parts[0] in {'content', 'pages'} and rel.suffix.lower() != '.md':
        return False
    if archive_leaves_out(rel, path):
        return False
    return parts[0] != 'static' or _safe_static_backup_member(rel)

def return_files_backups_leave_out(project: Path, held: Path) -> list[str]:
    """Move back from ``held`` every file and link a backup leaves out on
    purpose (notes, foreign formats, symbolic links), where nothing stands in
    its place now. The import rollback restores the data folders from the
    safety backup; without this they were deleted with the folders they were
    held in (N9-1). The import itself writes none of them. Returns what could
    not be moved back."""
    from .archive_io import replace_path
    import os
    failed: list[str] = []
    for folder, dirs, files in os.walk(held):
        for name in [*files, *[entry for entry in dirs if (Path(folder) / entry).is_symlink()]]:
            path = Path(folder) / name
            rel = path.relative_to(held)
            target = project / rel
            if backup_takes(rel, path):
                continue
            if target.exists() or target.is_symlink():
                # Something stands there now: the file stays, named as not put back.
                failed.append(rel.as_posix())
                continue
            try:
                target.parent.mkdir(parents=True, exist_ok=True)
                replace_path(path, target)
            except OSError:
                failed.append(rel.as_posix())
    return failed

def set_aside_rollback_leftover(project: Path, leftover: Path) -> Path:
    """Keep what an earlier failed rollback held under backups/ instead of
    deleting it with the workspace (N9-2)."""
    from .archive_io import replace_path
    import os
    from .diagnostics import security_stamp
    target = project / 'backups' / f'werkstatt-import-rollback-kept-{security_stamp()}'
    counter = 2
    while target.exists():
        target = project / 'backups' / f'werkstatt-import-rollback-kept-{security_stamp()}-{counter}'
        counter += 1
    target.parent.mkdir(parents=True, exist_ok=True)
    replace_path(leftover, target)
    return target

def count_import_tags(project: Path | str, tags: Any) -> tuple[int, int]:
    """New and known tags of an import, ``tags`` as (name, slug) pairs. A tag is
    known by its name first, the rule every tag address follows, then by its
    address; a known tag with an own address counted as new (JP-2)."""
    from .taxonomy import list_tags, taxonomy_name_key
    existing = list_tags(project)
    names = {taxonomy_name_key(row.get('name')) for row in existing}
    slugs = {str(row.get('slug') or '') for row in existing}
    new = reuse = 0
    for name, slug in tags:
        if not str(name or '').strip() and not str(slug or '').strip():
            continue
        if taxonomy_name_key(name) in names or str(slug or '') in slugs:
            reuse += 1
        else:
            new += 1
    return (new, reuse)
