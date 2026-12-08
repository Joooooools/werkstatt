# SPDX-License-Identifier: AGPL-3.0-only
# Werkstatt – © 2026 Jools – https://kjojo.de
# GNU AGPL v3 with additional terms under section 7, see LICENSE
"""Backup/export archive creation, validation, and durability."""

from __future__ import annotations


import hashlib
import json


import os
import re
import secrets
import shutil
import stat
import tempfile
import time


import zipfile


from pathlib import Path
from typing import Any


from .locking import _synchronized

ARCHIVE_NAME_ATTEMPTS = 10000
ARCHIVE_PLACEHOLDER_TTL_SECONDS = 24 * 3600

def _cleanup_stale_archive_placeholders(out_dir: Path) -> None:
    """Drop archive reservations left behind by a hard kill.

    A reservation holds only its marker and token until the finished archive
    replaces it. If the process dies in between it would otherwise linger as a
    file that is not an archive. Only long-stale entries are removed so a
    reservation held by a running archive operation is never touched. Empty
    files are still recognised, because reservations written by older versions
    carried no content at all.
    """
    from .archive_io import read_archive_reservation_token
    cutoff = time.time() - ARCHIVE_PLACEHOLDER_TTL_SECONDS
    try:
        entries = list(out_dir.glob('*.zip'))
    except OSError:
        return
    for entry in entries:
        try:
            info = entry.stat()
            if info.st_mtime >= cutoff:
                continue
            if info.st_size == 0 or read_archive_reservation_token(entry) is not None:
                entry.unlink(missing_ok=True)
        except OSError:
            continue

def _reserve_archive_target(out_dir: Path, prefix: str, stamp: str) -> Path:
    """Claim a free archive path atomically and return it.

    O_CREAT|O_EXCL makes the claim visible to every other process immediately, so
    two archives started in the same second get different names instead of racing
    for one. The placeholder holds a random token that identifies this claim; the
    caller replaces it with the finished archive and removes it again on failure.
    """
    from .archive_io import ARCHIVE_RESERVATION_MARKER
    from .i18n import _
    _cleanup_stale_archive_placeholders(out_dir)
    for counter in range(1, ARCHIVE_NAME_ATTEMPTS + 1):
        suffix = '' if counter == 1 else f'-{counter}'
        candidate = out_dir / f'{prefix}-{stamp}{suffix}.zip'
        # O_BINARY: in Windows text mode the marker's newline is written as
        # CRLF, and the reservation no longer matches its own token.
        try:
            fd = os.open(str(candidate), os.O_CREAT | os.O_EXCL | os.O_WRONLY | getattr(os, 'O_BINARY', 0), 0o600)
        except FileExistsError:
            continue
        token = secrets.token_hex(24).encode('ascii')
        payload = ARCHIVE_RESERVATION_MARKER + token
        try:
            offset = 0
            while offset < len(payload):
                written = os.write(fd, payload[offset:])
                if written <= 0:
                    raise OSError('archive reservation token could not be written')
                offset += written
        except BaseException:
            try:
                os.close(fd)
            except OSError:
                pass
            # The name was created by this call but was never registered as a
            # valid reservation. Do not leave an empty or truncated .zip file
            # that consumes the next backup name until stale cleanup runs.
            try:
                candidate.unlink(missing_ok=True)
            except OSError:
                pass
            raise
        try:
            os.close(fd)
        except BaseException:
            try:
                candidate.unlink(missing_ok=True)
            except OSError:
                pass
            raise
        _ARCHIVE_RESERVATIONS[str(candidate)] = token
        return candidate
    raise ValueError(_('No free file name could be found in the target folder.'))


# Token of every reservation this process still holds. The stale-placeholder
# cleanup may hand the same name to somebody else after a day, and the archive
# finished afterwards would then replace a file it never claimed.
_ARCHIVE_RESERVATIONS: dict[str, bytes] = {}


def _holds_own_archive_reservation(target: Path) -> bool:
    """Does the name still lead to the reservation this process wrote?"""
    from .archive_io import read_archive_reservation_token
    expected = _ARCHIVE_RESERVATIONS.get(str(target))
    if expected is None:
        return False
    actual = read_archive_reservation_token(target)
    return actual is not None and secrets.compare_digest(actual, expected)


def _require_own_archive_reservation(target: Path) -> None:
    """Refuse to publish over a name this process no longer owns.

    A reservation left behind by a hard kill is cleared after a day so the name
    becomes usable again. A process that was paused for longer - a suspended
    machine, a clock jump - would otherwise come back and overwrite whatever now
    carries its old name. The proof is the token inside the file, which no other
    operation can reproduce, rather than the inode number the file system is
    free to hand out again a moment later.

    The claim is deliberately kept until the publication succeeded. Answering
    "still mine" and forgetting it in the same breath left the window this check
    exists to close: between the answer and the rename, another process could
    clear the stale reservation, claim the name and publish its own archive -
    which the rename then replaced. The caller must hold the project lock across
    both steps, and only then call _forget_archive_reservation().
    """
    from .i18n import _
    if str(target) not in _ARCHIVE_RESERVATIONS:
        return
    if _holds_own_archive_reservation(target):
        return
    _ARCHIVE_RESERVATIONS.pop(str(target), None)
    raise ValueError(_('The reserved archive name was taken over by another operation: {path}. Nothing was overwritten; please create the archive again.').format(path=target))


def _forget_archive_reservation(target: Path) -> None:
    """Drop a claim whose archive is published; the name is a real archive now."""
    _ARCHIVE_RESERVATIONS.pop(str(target), None)


def _discard_own_archive_reservation(target: Path) -> None:
    """Clear this process's reservation, and only ever its own file.

    A failed archive used to delete the target name unconditionally. When the
    failure was precisely that somebody else had taken the name over, that
    deleted the other operation's finished archive - while the error said
    nothing had been overwritten.
    """
    if _holds_own_archive_reservation(target):
        target.unlink(missing_ok=True)
    _ARCHIVE_RESERVATIONS.pop(str(target), None)

def _require_archivable_sizes(project: Path, files: list[Path], manifest: dict[str, Any]) -> None:
    """Name the file that is too large before writing any archive.

    The archive check further down would reject an oversized member anyway,
    but only after the ZIP had been built, and its message names no file. A
    project that grew such a file (older versions accepted any size) needs to
    know which one to move out, and needs its own files left untouched.

    The wording stays free of the archive kind because backups and all three
    exports share this check; calling a refused export a backup named the
    wrong thing to the one person who has to act on it.

    It also promises no more than stays true. Crash recovery has to roll a
    pending journal forward before any state is read, which can rewrite
    site.json, so a blanket "no project file was changed" would be untrue
    exactly when a project is recovering. What always holds is that the named
    file is untouched and no archive exists.
    """
    from .i18n import _ as _text
    for path in files:
        # A name in an old encoding cannot go into an archive; it is named too.
        rel = path.relative_to(project).as_posix()
        try:
            rel.encode('utf-8')
        except UnicodeEncodeError:
            shown = rel.encode('utf-8', 'backslashreplace').decode('utf-8')
            raise ValueError(_text('A file name in the project is not valid text, so no archive was written: {name}').format(name=shown)) from None
    from .i18n import _
    from .limits import MAX_ARCHIVE_MEMBER_BYTES
    from .media import _format_size
    for path in files:
        try:
            size = path.stat().st_size
        except OSError:
            continue
        if size > MAX_ARCHIVE_MEMBER_BYTES:
            raise ValueError(_('This archive cannot be created because {path} is {size}, but at most {limit} per file is supported. Move this file out of the project folder, then try again. That file was not changed, and no archive was created.').format(path=path.relative_to(project).as_posix(), size=_format_size(size), limit=_format_size(MAX_ARCHIVE_MEMBER_BYTES)))
    # The whole too, the manifest included: the check after writing named a
    # decompression attack (WK-06), and only the files were counted (RN-04, NN-02).
    count, total = _archive_load({path.relative_to(project).as_posix(): _size(path) for path in files}, manifest)
    if _beyond_archive_limits(count, total):
        raise ValueError(_('This archive cannot be created because the project holds {count} files with {size} in all, but an archive holds at most {max_count} files and {max_size}. Move files out of the project folder, then try again. No archive was created.').format(**_archive_limit_words(count, total)))


BACKUP_DESCRIPTION = 'Safety backup of the current Werkstatt project.'


def _size(path: Path) -> int:
    try:
        return path.stat().st_size
    except OSError:
        return 0


def _archive_manifest(project: Path, mode: str, description: str, files: list[Path], includes: list[str] | None = None) -> dict[str, Any]:
    """What manifest.json of an archive says; written by create_archive, and
    measured before anything is taken in."""
    from .config import read_site_config
    from .diagnostics import archive_counts, security_now
    from .i18n import _
    from .routing import POST_ROUTING_KEYS
    from .version import APP_VERSION
    config = read_site_config(project)
    rel_files = includes if includes is not None else [p.relative_to(project).as_posix() for p in files]
    return {'format': 'werkstatt-archive-v1', 'type': mode, 'version': APP_VERSION, 'created_at': security_now(), 'description': _(description), 'project_title': config.get('title', ''), 'base_url': str(config.get('base_url') or ''), 'post_routing': {key: str(config.get(key) or '') for key in POST_ROUTING_KEYS}, 'counts': archive_counts(project, mode, files), 'includes': rel_files, 'integrity': 'sha256', 'sha256': {}, 'notes': [_('This archive is created locally by Werkstatt.'), _('It contains no external resources.'), _('public/, backups/, exports/ and program files are not part of this archive.')]}


def _archive_load(sizes: dict[str, int], manifest: dict[str, Any]) -> tuple[int, int]:
    """Members and unpacked bytes of an archive of these files, its manifest
    with a checksum of each counted; 64 bytes more for the digits of its
    counts and a "-2" an upload's name may get."""
    written = json.dumps({**manifest, 'includes': list(sizes), 'sha256': dict.fromkeys(sizes, '0' * 64)}, ensure_ascii=False, indent=2)
    return len(sizes) + 1, sum(sizes.values()) + len(written.encode('utf-8')) + 64


def _beyond_archive_limits(count: int, total: int) -> bool:
    from .limits import MAX_ARCHIVE_MEMBERS, MAX_ARCHIVE_TOTAL_UNPACKED_BYTES
    return count > MAX_ARCHIVE_MEMBERS or total > MAX_ARCHIVE_TOTAL_UNPACKED_BYTES


def _archive_limit_words(count: int, total: int) -> dict[str, Any]:
    from .limits import MAX_ARCHIVE_MEMBERS, MAX_ARCHIVE_TOTAL_UNPACKED_BYTES
    from .media import _format_size
    return {'count': count - 1, 'size': _format_size(total), 'max_count': MAX_ARCHIVE_MEMBERS - 1, 'max_size': _format_size(MAX_ARCHIVE_TOTAL_UNPACKED_BYTES)}


def backup_room(project: Path, changes: dict[str, int | None] | None = None) -> tuple[bool, bool, dict[str, Any]]:
    """Whether a backup of the project would be beyond the limits of an
    archive after the changes (path: new size, None for a file that goes),
    whether they let it grow, and the words for saying so."""
    from .diagnostics import collect_archive_files
    try:
        files = collect_archive_files(project, 'backup')
    except ValueError:
        # A project no archive can be made of (a name it cannot hold) is refused
        # by the backup itself, with its reason; this measure blocks nothing.
        return False, False, {}
    sizes = {path.relative_to(project).as_posix(): _size(path) for path in files}
    before = (len(sizes), sum(sizes.values()))
    for rel, size in (changes or {}).items():
        if size is None:
            sizes.pop(rel, None)
        else:
            sizes[rel] = size
    count, total = _archive_load(sizes, _archive_manifest(project, 'backup', BACKUP_DESCRIPTION, files))
    return _beyond_archive_limits(count, total), len(sizes) > before[0] or sum(sizes.values()) > before[1], _archive_limit_words(count, total)


def archive_name_clash(project: Path) -> str:
    """Why no backup can be made of the project when two of its paths would be one on macOS or Windows, or ''. Files
    put in by hand on Linux can be named so; the project check names them before a backup fails (L-01)."""
    from .diagnostics import collect_archive_files
    try:
        collect_archive_files(project, 'backup')
    except ValueError as error:
        return str(error)
    return ''


def _raise(error: OSError) -> None:
    raise error


def _clearly_within_archive_limits(project: Path, changes: dict[str, int | None] | None = None) -> bool:
    """True when even every file of the folders a backup reads from, each change added on top, with room for the
    manifest, stays well inside the limits of an archive. Then no backup can be beyond them, and the exact measure -
    every file checked, the media of every text read, the manifest written - is not needed. It took seconds on each
    save of a project with thousands of posts (L-08). Anything unusual - a link in those folders, an unreadable
    entry - leaves the answer to the exact measure."""
    from .limits import MAX_ARCHIVE_MEMBERS, MAX_ARCHIVE_TOTAL_UNPACKED_BYTES
    from .media import DATA_FILES, DATA_ROOTS
    count = total = 0

    def add(rel: str, size: int) -> None:
        nonlocal count, total
        count += 1
        # Its bytes, and its name twice in the manifest with a checksum, written as JSON at its widest.
        total += max(0, size) + 6 * len(rel.encode('utf-8', 'surrogatepass')) + 200
    try:
        for name in DATA_FILES:
            path = project / name
            if path.is_symlink():
                return False
            if path.is_file():
                add(name, path.stat().st_size)
        for root_name in DATA_ROOTS:
            root = project / root_name
            if root.is_symlink():
                return False
            if not root.exists():
                continue
            for base, folders, names in os.walk(root, onerror=_raise):
                for name in folders + names:
                    full = os.path.join(base, name)
                    info = os.lstat(full)
                    if stat.S_ISLNK(info.st_mode):
                        return False
                    if stat.S_ISREG(info.st_mode):
                        add(os.path.relpath(full, project), info.st_size)
    except OSError:
        return False
    for rel, size in (changes or {}).items():
        add(str(rel), int(size or 0))
    # The manifest's own fields (title, description, notes, counts) and the archive's own entry.
    return count + 2 <= MAX_ARCHIVE_MEMBERS and total + (1 << 20) <= MAX_ARCHIVE_TOTAL_UNPACKED_BYTES


def require_backup_room(project: Path, changes: dict[str, int | None] | None = None) -> None:
    """Whatever Werkstatt takes into a project still fits into a backup of it
    (limits.py): an upload, an import or a saved post past the limits of an
    archive made every later backup fail, and with it every reset (WK-06,
    RN-05, NN-03). Without changes the project as it stands is measured, as
    after an import; a change that lets nothing grow is never refused, so a
    project grown too large can always be made smaller."""
    from .i18n import _
    if _clearly_within_archive_limits(project, changes):
        return
    beyond, grew, words = backup_room(project, changes)
    if beyond and (grew or changes is None):
        raise ValueError(_('Not taken into the project: it would then hold {count} files with {size} in all, more than a backup can hold ({max_count} files, {max_size}). Move files out of the project folder first. The project was not changed.').format(**words))

@_synchronized
def create_archive(project: Path | str, mode: str, target_dir: str, prefix: str, description: str, report_extra: dict[str, Any] | None=None) -> dict[str, Any]:
    from .archive_io import _durable_replace
    from .config import project_path
    from .diagnostics import _write_archive_file, collect_archive_files, security_dir, security_stamp, write_report
    from .i18n import _
    from .import_storage import validate_werkstatt_import_archive
    from .locking import _build_process_lock
    from .media import _format_size
    from .persistence import _recover_project_transactions
    from .taxonomy import ensure_state_files_valid_for_mutation, sync_used_tags_to_registry
    project = project_path(project)
    target: Path | None = None
    try:
        with _build_process_lock(project):
            # Recovery must run before any state read or validation (the invariant
            # every other entry point follows): a state that merely looks damaged
            # because a transaction was interrupted heals itself here, instead of
            # refusing the backup with a manual-repair advice.
            _recover_project_transactions(project)
            # Damaged state blocks archiving on purpose: a backup promises a state that
            # can be restored, and validate_restore_archive() below would reject the
            # finished file anyway. Producing one regardless would hand the user
            # something that looks like a safety net and is not one. Saying so, and
            # naming the one way to secure the files right now, is what was missing.
            try:
                ensure_state_files_valid_for_mutation(project)
            except ValueError as exc:
                raise ValueError(f'{exc} ' + _('Werkstatt writes no archive of a damaged project state, because it could not be restored from. To secure the current files right now, copy the project folder manually; then repair the reported file.')) from exc
            # The size preflight runs before anything is written, because its own
            # message promises that no project file was changed. Synchronising the
            # tag registry first made that promise false: a backup refused for an
            # oversized file had already rewritten tags.json.
            files = collect_archive_files(project, mode)
            _require_archivable_sizes(project, files, _archive_manifest(project, mode, description, files))
            if mode in {'backup', 'project', 'posts'}:
                sync_used_tags_to_registry(project)
            out_dir = security_dir(project, target_dir)
            stamp = security_stamp()
            target = _reserve_archive_target(out_dir, prefix, stamp)
            fd, tmp_name = tempfile.mkstemp(dir=str(out_dir), prefix=f'.{target.name}.', suffix='.tmp')
            tmp = Path(tmp_name)
            try:
                os.close(fd)
            except BaseException:
                tmp.unlink(missing_ok=True)
                raise
    except BaseException:
        if target is not None:
            # Reservation and temp-file creation are one setup step. A full
            # volume or descriptor failure before the main archive try-block
            # must release the claimed name immediately, not after the 24-hour
            # stale-placeholder window.
            _discard_own_archive_reservation(target)
        raise
    try:
        hashes: dict[str, str] = {}
        with _build_process_lock(project):
            _recover_project_transactions(project)
            files = collect_archive_files(project, mode)
            manifest = _archive_manifest(project, mode, description, files)
            _require_archivable_sizes(project, files, manifest)
            counts, rel_files = manifest['counts'], manifest['includes']
            with zipfile.ZipFile(tmp, 'w', compression=zipfile.ZIP_DEFLATED, strict_timestamps=False) as zf:
                for path, rel in zip(files, rel_files):
                    hashes[rel] = _write_archive_file(zf, path, rel, project)
                manifest['sha256'] = hashes
                zf.writestr('manifest.json', json.dumps(manifest, ensure_ascii=False, indent=2) + '\n')
        with zipfile.ZipFile(tmp, 'r') as zf:
            if zf.testzip() is not None:
                raise ValueError(_('The created archive is damaged and was not saved.'))
            for rel, expected in hashes.items():
                if _zip_sha256(zf, rel) != expected:
                    raise ValueError(_('The created archive failed its integrity check and was not saved.'))
            if mode in {'project', 'posts', 'pages'}:
                validate_werkstatt_import_archive(zf, mode)
        if mode == 'backup':
            validate_restore_archive(tmp)
        # Checking the claim and publishing belong in one locked step. The
        # stale-reservation cleanup and every new claim run under this same
        # lock, so nothing can take the name over between the two lines - which
        # is exactly what a check outside the lock still allowed.
        with _build_process_lock(project):
            _require_own_archive_reservation(target)
            _durable_replace(tmp, target)
            _forget_archive_reservation(target)
    except BaseException:
        tmp.unlink(missing_ok=True)
        # Only this process's own reservation is cleared. If the name now
        # carries somebody else's finished archive, it stays: removing it would
        # destroy a backup that succeeded, on behalf of one that failed.
        _discard_own_archive_reservation(target)
        raise
    report = {'ok': True, 'kind': mode, 'file': target.name, 'path': str(target), 'display_size': _format_size(target.stat().st_size), 'created_at': manifest['created_at'], 'description': _(description), 'counts': counts, 'report': ''}
    if isinstance(report_extra, dict):
        report.update(report_extra)
    try:
        report['report'] = write_report(target, report)
    except OSError as exc:
        # The archive is already verified and published; the report is only its
        # sidecar. Deleting the archive here destroyed a finished backup at the
        # very moment - a filling disk - the user most needs it kept. The restore
        # path answers the same situation with a warning, and so does this one.
        report['report'] = ''
        report['report_error'] = str(exc)
        report['report_warning'] = _('The archive was created, but its report could not be saved.')
    return report

@_synchronized
def create_backup(project: Path | str, reason: str='manual') -> dict[str, Any]:
    return create_archive(project, 'backup', 'backups', 'werkstatt-backup', BACKUP_DESCRIPTION, report_extra={'reason': reason})

def make_backup(project: Path | str) -> str:
    result = create_backup(project, 'automatic')
    return str(Path('backups') / result['file'])

@_synchronized
def create_export(project: Path | str, kind: str) -> dict[str, Any]:
    from .i18n import _
    kind = str(kind or 'project')
    # The file is named in the language of the interface (EH-10); what an export holds is read from its report, not from its name.
    if kind == 'project':
        return create_archive(project, 'project', 'exports', _('werkstatt-export-project'), 'Export of the active Werkstatt project without trash, backups, export files, public/ and program files.')
    if kind == 'posts':
        return create_archive(project, 'posts', 'exports', _('werkstatt-export-posts'), 'Export of posts only, including tags/categories and used media.')
    if kind == 'pages':
        return create_archive(project, 'pages', 'exports', _('werkstatt-export-pages'), 'Export of pages only, including used media.')
    raise ValueError(_('Unknown export type.'))
SAFE_PUBLIC_IMAGE_EXTENSIONS = {'.jpg', '.jpeg', '.png', '.gif', '.webp', '.avif'}
SAFE_PUBLIC_DOWNLOAD_EXTENSIONS = {'.pdf', '.txt', '.md', '.markdown', '.csv', '.json', '.zip', '.doc', '.docx', '.xls', '.xlsx', '.ppt', '.pptx', '.odt', '.ods', '.rtf', '.mp3', '.mp4', '.webm', '.ogg', '.woff2', '.woff', '.ttf', '.otf'}

def _safe_static_media_member(rel: Path) -> bool:
    """True for static media files that may safely be archived/imported/published.

    Project archives are sometimes opened or uploaded elsewhere after a build. Active
    web document/script types under static/images or static/downloads (HTML, JS, SVG,
    XML, …) must therefore not travel through restore/import/export or public/.
    SVG is intentionally excluded even for images: upload already rejects SVG, and
    a direct SVG document on a normal web host can execute script without the local
    preview server's narrow SVG CSP.
    """
    parts = tuple((str(part) for part in rel.parts if part))
    if not parts:
        return False
    text = rel.as_posix()
    if text == 'static/custom.css':
        return True
    if parts[0] != 'static':
        return False
    if len(parts) == 2 and parts[1] in {'images', 'downloads'}:
        return True
    if len(parts) < 3 or parts[1] not in {'images', 'downloads'}:
        return False
    if parts[-1] == '.keep':
        return True
    suffix = Path(parts[-1]).suffix.lower()
    if parts[1] == 'images':
        return suffix in SAFE_PUBLIC_IMAGE_EXTENSIONS
    if parts[1] == 'downloads':
        return suffix in SAFE_PUBLIC_DOWNLOAD_EXTENSIONS
    return False

def _safe_static_backup_member(rel: Path) -> bool:
    """True for inert static project data that a full backup must preserve.

    Backup is a disaster-recovery format, not a publish/import format. Files under
    static/images and static/downloads are therefore kept byte-for-byte regardless
    of extension, while the stricter _safe_static_media_member() policy continues
    to control project exports/imports and public builds.
    """
    parts = tuple(str(part) for part in rel.parts if part)
    if not parts or parts[0] != 'static':
        return False
    if rel.as_posix() == 'static/custom.css':
        return True
    return len(parts) >= 2 and parts[1] in {'images', 'downloads'}


def _safe_static_project_file(project: Path, path: Path, *, backup: bool=False) -> bool:
    try:
        rel = path.relative_to(project)
    except ValueError:
        return False
    if rel.parts and rel.parts[0] == 'static':
        return _safe_static_backup_member(rel) if backup else _safe_static_media_member(rel)
    return True

def _safe_local_theme_member(rel: Path) -> bool:
    from .config import THEME_ORDER
    from .domain import sanitize_filename
    parts = rel.parts
    if not parts or parts[0] != 'themes-local':
        return False
    if len(parts) in {1, 2}:
        return True
    if len(parts) != 3 or sanitize_filename(parts[1]) != parts[1] or parts[1] in THEME_ORDER:
        return False
    return parts[2] in {'theme.css', 'theme.json'}

def archive_leaves_out(rel: Path, path: Path) -> bool:
    """Files of a data folder that no backup or export takes: anything in
    themes-local/ but theme.css and theme.json in a theme folder (a .DS_Store
    of the Finder there stopped every backup, MAC-1) and the metadata files
    macOS writes beside others (MAC-1-N3). Collecting an archive and restoring
    one both ask this, so what a backup leaves out, a restore keeps (MAC-1-N1).
    ``_safe_local_theme_member`` stays wider: older archives hold folder entries."""
    from .media import is_apple_double
    parts = rel.parts
    if parts and parts[0] == 'themes-local' and (len(parts) != 3 or not _safe_local_theme_member(rel)):
        return True
    return is_apple_double(path)

def validate_archive_member(name: str, *, backup: bool=False) -> Path:
    from .i18n import _
    from .media import DATA_FILES
    rel = Path(name)
    if rel.is_absolute() or '..' in rel.parts:
        raise ValueError(_('The archive contains an unsafe path.'))
    text = rel.as_posix()
    if text == 'manifest.json' or text in DATA_FILES:
        return rel
    if rel.parts and rel.parts[0] in {'content', 'pages'}:
        if len(rel.parts) == 1 or text.endswith('/') or rel.suffix.lower() == '.md':
            return rel
        raise ValueError(_('Disallowed path in the archive: {name}').format(name=name))
    if rel.parts and rel.parts[0] == 'trash':
        return rel
    if rel.parts and rel.parts[0] == 'static':
        allowed = _safe_static_backup_member(rel) if backup else _safe_static_media_member(rel)
        if allowed:
            return rel
        raise ValueError(_('Disallowed path in the archive: {name}').format(name=name))
    if rel.parts and rel.parts[0] == 'themes-local':
        if _safe_local_theme_member(rel):
            return rel
        raise ValueError(_('Disallowed path in the archive: {name}').format(name=name))
    raise ValueError(_('Disallowed path in the archive: {name}').format(name=name))

def _zip_sha256(zf: zipfile.ZipFile, name: str) -> str:
    h = hashlib.sha256()
    with zf.open(name, 'r') as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b''):
            h.update(chunk)
    return h.hexdigest()

def _validate_restore_text_member(zf: zipfile.ZipFile, name: str) -> str:
    from .archive_io import _zip_text_member_size_ok
    from .i18n import _
    _zip_text_member_size_ok(zf, name)
    try:
        text = zf.read(name).decode('utf-8')
    except UnicodeDecodeError as exc:
        raise ValueError(_('Text file in the backup is not valid UTF-8: {name}').format(name=name)) from exc
    if '\x00' in text:
        raise ValueError(_('Text file in the backup contains an invalid null character: {name}').format(name=name))
    return text

def validate_restore_archive(path: Path) -> dict[str, Any]:
    """Fully validate an uploaded archive before a safety backup is created."""
    from .archive_io import _safe_zip
    from .i18n import _
    try:
        with _safe_zip(path) as zf:
            return _validate_restore_archive_zip(zf)
    except zipfile.BadZipFile as exc:
        raise ValueError(_('This file is not a valid Werkstatt archive. Please choose a backup ZIP file created by Werkstatt.')) from exc

def _validate_restore_archive_zip(zf: zipfile.ZipFile) -> dict[str, Any]:
    """Validate an already opened backup archive.

    Callers that validate and then extract must pass the same open handle to
    both steps: re-opening by name allows the file to be swapped in between,
    and the extraction would read content the validation never saw.
    """
    from .archive_io import _zip_text_member_size_ok
    from .config import THEME_MANIFEST_FORMAT, clean_robots_txt, strict_json_loads, tags_document_ok
    from .i18n import _
    from .theme_styles import validate_custom_css_text
    try:
        _zip_text_member_size_ok(zf, 'manifest.json')
        manifest = strict_json_loads(zf.read('manifest.json').decode('utf-8'))
    except KeyError as exc:
        raise ValueError(_('This archive is not a valid Werkstatt backup. The file manifest.json is missing.')) from exc
    except Exception as exc:
        raise ValueError(_('This archive is not a valid Werkstatt backup.')) from exc
    if not isinstance(manifest, dict):
        raise ValueError(_('This archive does not contain a valid manifest.'))
    if manifest.get('format') != 'werkstatt-archive-v1' or manifest.get('type') != 'backup':
        raise ValueError(_('Only complete Werkstatt backups can be restored.'))
    actual: list[str] = []
    for info in zf.infolist():
        rel = validate_archive_member(info.filename, backup=True)
        if not info.is_dir() and rel.as_posix() != 'manifest.json':
            actual.append(rel.as_posix())
    actual_set = set(actual)
    required = {'site.json', 'tags.json'}
    missing_required = sorted(required - actual_set)
    if missing_required:
        raise ValueError(_('Required files are missing from the backup: {names}').format(names=', '.join(missing_required)))
    includes = manifest.get('includes')
    if includes is not None:
        if not isinstance(includes, list) or not all((isinstance(name, str) for name in includes)):
            raise ValueError(_('The backup manifest does not contain a valid file list.'))
        listed = [validate_archive_member(name, backup=True).as_posix() for name in includes]
        if len(listed) != len(set(listed)) or set(listed) != actual_set:
            raise ValueError(_('The backup file list and actual archive contents do not match.'))
    hashes = manifest.get('sha256')
    if manifest.get('integrity') == 'sha256' and (not isinstance(hashes, dict)):
        raise ValueError(_('The backup is missing the declared SHA256 checksums.'))
    if hashes is not None:
        if not isinstance(hashes, dict) or set(hashes) != actual_set:
            raise ValueError(_('The SHA256 file list and actual backup contents do not match.'))
        for name in actual:
            expected = str(hashes.get(name) or '').lower()
            if not re.fullmatch('[0-9a-f]{64}', expected) or _zip_sha256(zf, name) != expected:
                raise ValueError(_('SHA256 verification failed for backup file: {name}').format(name=name))
    site_text = _validate_restore_text_member(zf, 'site.json')
    tags_text = _validate_restore_text_member(zf, 'tags.json')
    try:
        site_data = strict_json_loads(site_text)
    except (json.JSONDecodeError, ValueError, RecursionError) as exc:
        raise ValueError(_('State file in the backup is not valid JSON: site.json')) from exc
    if not isinstance(site_data, dict):
        raise ValueError(_('State file in the backup must be a JSON object: site.json'))
    # The own robots.txt is checked like custom.css below: a backup the
    # settings would refuse is not restored and published (G4).
    try:
        clean_robots_txt(site_data.get('robots_txt'))
    except ValueError as exc:
        raise ValueError(_('site.json in the backup: {error}').format(error=exc)) from exc
    try:
        tags_data = strict_json_loads(tags_text)
    except (json.JSONDecodeError, ValueError, RecursionError) as exc:
        raise ValueError(_('State file in the backup is not valid JSON: tags.json')) from exc
    # The shape the project needs, not only the outer type: {"tags": null} was
    # restored, and the build, saving and backups stopped after it (ST-01).
    if not tags_document_ok(tags_data):
        raise ValueError(_('Tag file must hold a list of tags, alone or under "tags" in an object: {rel}').format(rel='tags.json'))
    for name in actual:
        rel = Path(name)
        if rel.parts and rel.parts[0] in {'content', 'pages'}:
            _validate_restore_text_member(zf, name)
        elif rel.as_posix() == 'static/custom.css':
            validate_custom_css_text(_validate_restore_text_member(zf, name))
        elif rel.parts[:1] == ('trash',) and rel.parts[1:2] != ('media',) and (rel.suffix.lower() in {'.md', '.json'}):
            # Media in the trash keep their bytes like any download (D5).
            _validate_restore_text_member(zf, name)
        elif rel.parts and rel.parts[0] == 'themes-local':
            text = _validate_restore_text_member(zf, name)
            if rel.name == 'theme.css':
                validate_custom_css_text(text)
            elif rel.name == 'theme.json':
                try:
                    manifest_data = strict_json_loads(text)
                except (json.JSONDecodeError, ValueError, RecursionError) as exc:
                    raise ValueError(_('The theme description is invalid.')) from exc
                if not isinstance(manifest_data, dict) or manifest_data.get('format') != THEME_MANIFEST_FORMAT:
                    raise ValueError(_('The theme description is invalid.'))
    return manifest

def _tree_inventory(root: Path) -> 'set[tuple[str, str, int, str]] | None':
    """Every node below ``root``, or ``None`` when the tree cannot be read.

    Nodes are judged by lstat and a symlink is described by its target string,
    never by what it points at: a copy counts as faithful only when it
    reproduced the links themselves. Used to check an archive before it is
    reported as one.
    """
    inventory: set[tuple[str, str, int, str]] = set()
    stack = [root]
    try:
        while stack:
            for entry in stack.pop().iterdir():
                rel = entry.relative_to(root).as_posix()
                info = entry.lstat()
                if stat.S_ISLNK(info.st_mode):
                    inventory.add((rel, 'link', 0, os.readlink(entry)))
                elif stat.S_ISDIR(info.st_mode):
                    inventory.add((rel, 'dir', 0, ''))
                    stack.append(entry)
                else:
                    inventory.add((rel, 'file', info.st_size, ''))
    except OSError:
        return None
    return inventory

def _remove_archive_attempt(path: Path) -> None:
    """Remove an archive copy that did not finish. Never raises.

    Only ever pointed at a destination this process has just created itself.
    A half-written copy in backups/ is indistinguishable from a complete one,
    so leaving it there hands the user an archive that quietly holds less than
    it appears to. Modes are copied along with the tree, so a read-only folder
    from the source can block the removal - it gets cleared on the way.
    """
    if not (path.exists() or path.is_symlink()):
        return
    stack = [path]
    while stack:
        current = stack.pop()
        try:
            if current.is_symlink() or not current.is_dir():
                continue
            os.chmod(current, 448)
            stack.extend(current.iterdir())
        except OSError:
            continue
    shutil.rmtree(path, ignore_errors=True)

def _preserve_damaged_rollback(rollback: Path, backups_dir: Path, preferred: Path) -> Path | None:
    """Preserve the damaged previous state (the rollback tree) inside backups/.

    Returns the final location, or ``None`` if it could not be preserved at all.
    An atomic rename is tried first; on cross-device or permission failures a
    verified copy and finally a uniquely named salvage rename are attempted, so
    the only surviving copy of a damaged state is never lost by cleanup.

    The copy keeps symlinks as symlinks. Following them would archive whatever
    they point at - a project may well link its media folder to somewhere else
    entirely - and a single dangling link would abort the whole copy. It is
    also verified against the source afterwards: an incomplete copy is not an
    archive, so it is removed again rather than left to look like one.
    """
    from .archive_io import replace_path
    from .diagnostics import security_stamp
    try:
        backups_dir.mkdir(parents=True, exist_ok=True)
    except OSError:
        pass
    try:
        replace_path(rollback, preferred)
        return preferred
    except OSError:
        pass
    try:
        _remove_archive_attempt(preferred)
        shutil.copytree(rollback, preferred, symlinks=True)
        source = _tree_inventory(rollback)
        if source is not None and source == _tree_inventory(preferred):
            return preferred
    except Exception:
        pass
    _remove_archive_attempt(preferred)
    try:
        salvage = backups_dir / f'werkstatt-damaged-state-{security_stamp()}-salvage'
        counter = 2
        while salvage.exists():
            salvage = backups_dir / f'werkstatt-damaged-state-{security_stamp()}-salvage-{counter}'
            counter += 1
        replace_path(rollback, salvage)
        return salvage
    except OSError:
        return None
