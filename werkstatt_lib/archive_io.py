# SPDX-License-Identifier: AGPL-3.0-only
# Werkstatt – © 2026 Jools – https://kjojo.de
# GNU AGPL v3 with additional terms under section 7, see LICENSE
"""Safe ZIP handling and atomic low-level file operations."""

from __future__ import annotations

from .contracts import ImportCancelled


import os
import re
import shutil
import stat
import struct
import tempfile


import time
import unicodedata
import zipfile


from pathlib import Path, PureWindowsPath
from typing import Any, Iterable


from .limits import MAX_ARCHIVE_MEMBER_BYTES, MAX_ARCHIVE_MEMBERS, MAX_ARCHIVE_TEXT_MEMBER_BYTES, MAX_ARCHIVE_TOTAL_UNPACKED_BYTES
_WINDOWS_RESERVED_ARCHIVE_COMPONENT_RE = re.compile('^(?:con|prn|aux|nul|conin\\$|conout\\$|com(?:[1-9¹²³])|lpt(?:[1-9¹²³]))(?:\\..*)?$', re.I)
_WINDOWS_FORBIDDEN_ARCHIVE_CHARS_RE = re.compile('[<>"|?*:]+')

def _is_windows_reserved_component(value: Any) -> bool:
    return _WINDOWS_RESERVED_ARCHIVE_COMPONENT_RE.fullmatch(str(value or '').strip()) is not None

def require_portable_slug(value: Any, label: str='Slug') -> str:
    from .i18n import _
    slug = str(value or '').strip()
    if _is_windows_reserved_component(slug):
        raise ValueError(_('{label} uses a filename reserved on Windows: {slug}').format(label=label, slug=slug))
    return slug

def _portable_archive_member_name(name: str) -> str:
    """Validate a ZIP member name consistently across Linux, macOS and Windows.

    ``pathlib.Path`` on Linux accepts names that become drive paths, alternate data
    streams, reserved devices or silently normalized duplicates on Windows. Reject
    those names before any restore/import staging path is created.
    """
    from .i18n import _
    raw = str(name or '')
    if not raw or '\x00' in raw or '\\' in raw or raw.startswith('/'):
        raise ValueError(_('The archive contains a non-portable or ambiguous file path: {name}').format(name=raw or '(leer)'))
    trimmed = raw[:-1] if raw.endswith('/') else raw
    parts = trimmed.split('/')
    if not trimmed or any((part in {'', '.', '..'} for part in parts)):
        raise ValueError(_('The archive contains a non-portable or ambiguous file path: {name}').format(name=raw))
    for part in parts:
        if any((ord(char) < 32 for char in part)) or _WINDOWS_FORBIDDEN_ARCHIVE_CHARS_RE.search(part) or part.endswith((' ', '.')):
            raise ValueError(_('The archive contains a non-portable or ambiguous file path: {name}').format(name=raw))
        if _is_windows_reserved_component(part):
            raise ValueError(_('The archive contains a non-portable or ambiguous file path: {name}').format(name=raw))
    return '/'.join(parts) + ('/' if raw.endswith('/') else '')

def _check_zip_limits(zf: 'zipfile.ZipFile') -> None:
    from .i18n import _
    infos = zf.infolist()
    if len(infos) > MAX_ARCHIVE_MEMBERS:
        raise ValueError(_('The archive contains too many entries and will not be processed for safety reasons.'))
    total = 0
    seen: set[str] = set()
    for info in infos:
        name = str(getattr(info, 'filename', '') or '')
        portable_name = _portable_archive_member_name(name)
        key = unicodedata.normalize('NFC', portable_name.rstrip('/')).casefold()
        if key and key in seen:
            raise ValueError(_('The archive contains a duplicate file path: {name}').format(name=name))
        if key:
            seen.add(key)
        if int(getattr(info, 'create_system', 0) or 0) == 3:
            mode = int(getattr(info, 'external_attr', 0) or 0) >> 16 & 65535
            file_type = stat.S_IFMT(mode)
            allowed_type = stat.S_IFDIR if info.is_dir() else stat.S_IFREG
            if file_type not in {0, allowed_type}:
                raise ValueError(_('The archive contains a symlink or disallowed special file type: {name}').format(name=name))
        size = int(getattr(info, 'file_size', 0) or 0)
        if size < 0 or size > MAX_ARCHIVE_MEMBER_BYTES:
            raise ValueError(_('The archive contains a file that is oversized when unpacked (possible decompression attack) and will not be processed.'))
        total += size
        if total > MAX_ARCHIVE_TOTAL_UNPACKED_BYTES:
            raise ValueError(_('The archive is too large when unpacked (possible decompression attack) and will not be processed.'))

def _safe_zip(file: Any) -> 'zipfile.ZipFile':
    """Open an archive for reading and pre-check the uncompressed sizes (bomb protection)."""
    zf = zipfile.ZipFile(file)
    try:
        _check_zip_limits(zf)
    except BaseException:
        zf.close()
        raise
    return zf

def unique_import_key(key: str, used: dict[str, int]) -> str:
    """A key of its own for each entry of an export. Preview and apply address
    entries by it, so a key made up for a second "note" must also stay clear of
    a real "note-2": sharing one dropped an entry without a word."""
    stem, dot, extension = key.rpartition('.')
    candidate = key
    while candidate in used:
        used[key] += 1
        candidate = f'{stem}-{used[key]}{dot}{extension}'
    used[candidate] = 1
    return candidate

def _zip_text_member_size_ok(zf: 'zipfile.ZipFile', name: str) -> None:
    from .i18n import _
    try:
        size = int(zf.getinfo(name).file_size)
    except KeyError:
        raise
    if size < 0 or size > MAX_ARCHIVE_TEXT_MEMBER_BYTES:
        raise ValueError(_('Text file in the archive is too large when unpacked and is not processed for security reasons: {name}').format(name=name))

def _text_import_file_size_ok(path: 'Path') -> None:
    """Reject an on-disk text import (WordPress XML, Ghost JSON) before it is read.

    The same 16 MiB cap that protects ZIP members must apply to directly supplied
    XML/JSON files, otherwise a single large file can be loaded fully into a Python
    string, JSON object or XML tree and exhaust memory.
    """
    from .i18n import _
    try:
        size = int(Path(path).stat().st_size)
    except OSError:
        return
    if size > MAX_ARCHIVE_TEXT_MEMBER_BYTES:
        raise ValueError(_('Text file is too large and is not processed for security reasons: {name}').format(name=Path(path).name))

_FREE_SPACE_MARGIN_BYTES = 32 * 1024 * 1024

def _require_free_space(target: 'Path', needed: int) -> None:
    """Refuse an extraction the target volume cannot hold.

    Archives may expand to several gigabytes. Without this check the failure
    only surfaced as a write error once the disk was already full, in the
    middle of a restore or import. Free space is queried best effort: a
    filesystem that cannot report it must not block legitimate work, and the
    answer is a snapshot anyway, so the atomic write paths stay the guarantee.
    """
    from .contracts import ProjectStateError
    from .i18n import _
    try:
        free = shutil.disk_usage(target).free
    except OSError:
        return
    required = int(needed) + _FREE_SPACE_MARGIN_BYTES
    if free < required:
        raise ProjectStateError(_('Not enough free space for this operation: {path} needs about {needed} MB, but only {free} MB are available. Free up space and try again.').format(path=target, needed=required // (1024 * 1024), free=free // (1024 * 1024)))

def keeps_file_date(rel: 'Path') -> bool:
    """Preserve media sort dates and the date shown for posts and pages without a date in front matter (WA-05)."""
    return rel.parts[:1] in {('static',), ('pages',), ('content',)} or rel.parts[:2] in {('trash', 'media'), ('trash', 'pages'), ('trash', 'posts')}

def set_file_date(path: 'Path', stamp: float) -> None:
    """Give a file the date ``stamp``: a page moved into the trash or back keeps the date of its file (AP-61)."""
    try:
        os.utime(path, (stamp, stamp))
    except (OSError, OverflowError, ValueError):
        pass

def journal_file_dates(dates: Any, files: dict[str, Any]) -> dict[str, float] | None:
    """The times a recovery journal gives the files it writes, or None when they are not of that form. Only a
    file that keeps its date gets one, and only when the journal writes it: a page moved into the trash or back
    has the date of its file, also when the journal is replayed after a hard kill (AP-62)."""
    import math
    ok = isinstance(dates, dict) and all(name in files and keeps_file_date(Path(name)) and type(stamp) in (int, float) and math.isfinite(stamp) for name, stamp in dates.items())
    return dict(dates) if ok else None

def set_file_dates(targets: dict[str, 'Path'], dates: dict[str, float]) -> None:
    """Set the times a journal holds. Unlike set_file_date a failure counts: the change is taken back, or its
    journal stays for a later attempt, instead of done with the date of today (AP-68)."""
    for name, stamp in dates.items():
        try:
            os.utime(targets[name], (stamp, stamp))
        except (OverflowError, ValueError) as exc:
            raise OSError(f'the time of {name} cannot be set: {exc}') from exc

def write_with_date(path: 'Path', data: bytes, stamp: float, strict: bool = True) -> None:
    """Write a file back as it was, with the date it had: a change of several files that fails is taken back
    whole, and a page without a date in its head shows the date of its file (AP-61). A time that cannot be set
    counts: the change is not taken back then, its journal stays and the next start completes it - taken back
    without its time, a page of 2013 showed today's date for good (AP-98), also one whose links were changed
    (AP-102). Only a file whose date can be shown (``strict``: a post or a page) needs its time; site.json or
    custom.css is taken back whole without it."""
    atomic_write_bytes(path, data)
    try:
        os.utime(path, (stamp, stamp))
    except (OverflowError, ValueError, OSError) as exc:
        if strict:
            raise OSError(f'the time of {Path(path).name} cannot be set: {exc}') from exc

def archive_entry(zf: 'zipfile.ZipFile', name: str, post: bool) -> tuple[dict[str, str], str]:
    """The head and text of the entry ``name`` of an archive. A post without a date shows the date of its file
    (WA-02); that date goes into its head here, before its address is planned: imported, the post kept the
    address it had (WA-05)."""
    from .domain import file_modified_timestamp, parse_frontmatter
    meta, body = parse_frontmatter(zf.read(name).decode('utf-8'))
    if post and not meta.get('date'):
        meta['date'] = file_modified_timestamp(zip_member_time(zf.getinfo(name)))
    return meta, body

def keep_member_date(zf: 'zipfile.ZipFile', name: str, target: 'Path') -> None:
    """A page written from an archive gets the date its file has there: imported, it shows the date it showed
    in the project it comes from (AP-61)."""
    try:
        set_file_date(target, zip_member_time(zf.getinfo(name)))
    except (KeyError, OverflowError, ValueError):
        pass

# The extra field "UT" (Info-ZIP extended timestamp): the time in seconds
# since 1970, the same in every time zone (PD-9).
ZIP_TIME_FIELD = 0x5455

def zip_time_field(mtime: float) -> bytes:
    """The UT field for ``mtime``; empty outside the years it holds (1901-2038)."""
    import math
    seconds = math.floor(mtime)
    return struct.pack('<HHBl', ZIP_TIME_FIELD, 5, 1, seconds) if -2 ** 31 <= seconds < 2 ** 31 else b''

def zip_member_time(info: 'zipfile.ZipInfo') -> float:
    """When a member was last changed: its UT field, else the local time
    ZIP keeps. That one has no time zone (unpacked elsewhere an hour moved)
    and no year before 1980 (an older file got 1980)."""
    extra = info.extra or b''
    index = 0
    while index + 4 <= len(extra):
        kind, size = struct.unpack('<HH', extra[index:index + 4])
        body = extra[index + 4:index + 4 + size]
        if kind == ZIP_TIME_FIELD and len(body) >= 5 and body[0] & 1:
            return float(struct.unpack('<l', body[1:5])[0])
        index += 4 + size
    return time.mktime(info.date_time + (0, 0, -1))

def _atomic_copy_zip_member(zf: 'zipfile.ZipFile', name: str, target: 'Path', keep_date: bool=False) -> None:
    """Write a ZIP member in chunks and atomically, without holding it fully in RAM.

    With ``keep_date`` the file gets the date the archive holds for it: an
    image restored or imported keeps its place when the media are sorted by
    date (WF-1)."""
    from .config import _portable_note_created
    target = Path(target)
    target.parent.mkdir(parents=True, exist_ok=True)
    try:
        member_size = int(zf.getinfo(name).file_size)
    except (KeyError, ValueError):
        member_size = 0
    _require_free_space(target.parent, member_size)
    fd, tmp_name = tempfile.mkstemp(dir=str(target.parent), prefix='.werkstatt-zip-', suffix='.tmp')
    tmp = Path(tmp_name)
    try:
        with os.fdopen(fd, 'wb') as out, zf.open(name, 'r') as src:
            shutil.copyfileobj(src, out, 1024 * 1024)
            out.flush()
            os.fsync(out.fileno())
        _apply_private_file_mode(tmp, target)
        if keep_date:
            stamp = zip_member_time(zf.getinfo(name))
            os.utime(tmp, (stamp, stamp))
        replace_path(tmp, target)
        _portable_note_created(target)
        # The file data is durable above; persist the directory entry too so a
        # power loss cannot make a successfully extracted member disappear.
        _fsync_directory(target.parent)
    except BaseException:
        tmp.unlink(missing_ok=True)
        raise

# An archive reservation carries this marker plus a random token, so it can be
# told from a finished archive by content rather than by size or by an inode
# number. File systems reuse inode numbers immediately - ext4 hands the number
# of a deleted file to the very next one - which made an identity built on them
# agree that a stranger's archive was this process's own reservation. It lives
# here, beside the other low-level file rules, because both the writer of
# reservations and the listing that must not show them need to read it.
ARCHIVE_RESERVATION_MARKER = b'WERKSTATT-ARCHIVE-RESERVATION-1\n'
ARCHIVE_RESERVATION_MAX_BYTES = 128


def read_archive_reservation_token(path: 'Path') -> 'bytes | None':
    """Return the reservation token in ``path``, or ``None`` if it holds none."""
    try:
        with Path(path).open('rb') as handle:
            head = handle.read(ARCHIVE_RESERVATION_MAX_BYTES + 1)
    except OSError:
        return None
    if len(head) > ARCHIVE_RESERVATION_MAX_BYTES or not head.startswith(ARCHIVE_RESERVATION_MARKER):
        return None
    return head[len(ARCHIVE_RESERVATION_MARKER):]


_PRIVATE_FILE_MODE = 0o600
_GROUP_AND_OTHER_BITS = 0o077


def _apply_private_file_mode(tmp: 'Path', target: 'Path') -> None:
    """Keep a project file readable by its owner only.

    Everything written through here is user data: settings, drafts, trash, media,
    backups and exports. On a shared machine another local account could read all
    of it, so the owner bits are kept and the group/other bits are dropped. An
    existing file keeps its owner bits (an intentional 0700 survives); only the
    sharing bits go. ``public/`` is the deliberate exception and is set to 0644 by
    _normalize_public_tree() after the build, because it exists to be uploaded.
    """
    try:
        mode = (target.stat().st_mode & 0o777) & ~_GROUP_AND_OTHER_BITS
    except OSError:
        mode = _PRIVATE_FILE_MODE
    try:
        os.chmod(tmp, mode or _PRIVATE_FILE_MODE)
    except OSError:
        pass


def atomic_write_bytes(path: 'Path', data: bytes) -> None:
    """Write a file atomically: first to a temp file in the same folder, then
    ``os.replace``. A crash/kill mid-write can thus never leave a half-
    written, corrupted file - the old version stays intact until the
    new one is fully on disk. Important for shared
    state files (``tags.json``, ``site.json``, trash metadata, ``custom.css``)
    and for content files whose loss the user experiences as data loss.
    """
    _write_replacing(path, data)

def write_dated(path: 'Path', text: str | bytes, stamp: float) -> None:
    """Write ``text`` with the time ``stamp``, set on the new file before it replaces the old one: where the time
    cannot be set, the file stays as it was (AP-89) - a journal commit takes the change back whole (AP-95)."""
    _write_replacing(path, text if isinstance(text, bytes) else str(text).encode('utf-8'), stamp)


def _is_utf8(data: bytes) -> bool:
    try:
        data.decode('utf-8')
        return True
    except UnicodeDecodeError:
        return False


def journal_bytes(journal: dict, files: dict[str, Any]) -> dict[str, bytes] | None:
    """The bytes a recovery journal writes for its files: UTF-8, or Latin-1 for those it names so - a page
    Werkstatt reads as Latin-1, put back as it was (AP-111). None when the journal is not of that form."""
    latin = journal.get('latin1', [])
    if not isinstance(latin, list) or any(name not in files for name in latin):
        return None
    try:
        return {name: text.encode('latin-1' if name in latin else 'utf-8') for name, text in files.items() if isinstance(text, str)}
    except UnicodeEncodeError:
        return None

def _write_replacing(path: 'Path', data: bytes, stamp: float | None = None) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=str(path.parent), prefix=f'.{path.name}.', suffix='.tmp')
    try:
        with os.fdopen(fd, 'wb') as fh:
            fh.write(data)
            fh.flush()
            os.fsync(fh.fileno())
        _apply_private_file_mode(Path(tmp), path)
        if stamp is not None:
            os.utime(tmp, (stamp, stamp))
        replace_path(tmp, path)
        _fsync_directory(path.parent)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise

def atomic_write_text(path: 'Path', text: str, *, encoding: str='utf-8') -> None:
    atomic_write_bytes(path, str(text).encode(encoding))

def import_progress(progress: Any, phase: str, message: str, current: int | None=None, total: int | None=None, detail: str='') -> None:
    """Optional progress report for long-running import jobs.

    The normal synchronous import endpoints call this function without a callback.
    The job endpoint, in contrast, passes a callback and can thereby show large WordPress
    exports visibly in phases and counts. If the callback returns ``False``,
    Werkstatt cancels the import in a controlled way. Other callback errors
    do not affect the import.
    """
    if not callable(progress):
        return
    payload: dict[str, Any] = {'phase': phase, 'message': message}
    if current is not None:
        payload['current'] = int(current)
    if total is not None:
        payload['total'] = int(total)
    if detail:
        payload['detail'] = str(detail)
    try:
        keep_running = progress(payload)
        if keep_running is False:
            raise ImportCancelled('Import was cancelled.')
    except ImportCancelled:
        raise
    except Exception:
        pass

def import_write_progress(progress: Any, index: int, total: int, detail: str='') -> None:
    """Report about 80 written entries per import; each report is a point where a cancel takes effect."""
    from .i18n import _
    if index == 1 or index == total or index % max(1, total // 80) == 0:
        import_progress(progress, 'write', _('Writing posts and pages …'), index, total, detail)

def _windows_final_path_for_handle(handle) -> Path | None:
    """Resolve the object actually opened by a Windows file handle.

    Path.resolve() before open cannot close a junction/reparse-point race. Windows
    exposes the final name of the object behind an already-open handle, so the
    fallback path can verify containment after the kernel has selected the file.
    ``None`` is fail-closed: serving a local source file is optional, escaping the
    project folder is not.
    """
    if os.name != 'nt':
        return None
    try:
        import ctypes
        import msvcrt
        from ctypes import wintypes
        kernel32 = ctypes.WinDLL('kernel32', use_last_error=True)
        get_final = kernel32.GetFinalPathNameByHandleW
        get_final.argtypes = [wintypes.HANDLE, wintypes.LPWSTR, wintypes.DWORD, wintypes.DWORD]
        get_final.restype = wintypes.DWORD
        buffer = ctypes.create_unicode_buffer(32768)
        result = get_final(msvcrt.get_osfhandle(handle.fileno()), buffer, len(buffer), 0)
        if not result or result >= len(buffer):
            return None
        raw = buffer.value
    except (AttributeError, OSError, ValueError):
        return None
    separator = chr(92)
    unc_prefix = separator * 2 + '?' + separator + 'UNC' + separator
    device_prefix = separator * 2 + '?' + separator
    if raw.startswith(unc_prefix):
        raw = separator * 2 + raw[len(unc_prefix):]
    elif raw.startswith(device_prefix):
        raw = raw[len(device_prefix):]
    return Path(raw)

def _opened_windows_file_is_contained(handle, base: Path) -> bool:
    if os.name != 'nt':
        return True
    final = _windows_final_path_for_handle(handle)
    if final is None:
        return False
    try:
        final.resolve(strict=False).relative_to(Path(base).resolve(strict=False))
        return True
    except (OSError, ValueError):
        return False

def open_contained_file(base: Path, relative: Path):
    """Open a file under ``base`` without following a link on the way in.

    A containment check resolves names and answers about the moment it ran.
    Between that answer and the open, anything in the project folder can be
    replaced - a synchronisation client, a restore, another program - and a
    reply built by reopening the name would carry whatever it points at by
    then. This walks the same route with the operating system holding it open,
    one component at a time, refusing every symbolic link, so a swap after the
    check can only make the open fail; it can never redirect it out of the
    folder.

    Windows has neither ``O_NOFOLLOW`` nor directory descriptors. The fallback
    therefore verifies the final object behind the opened Windows handle with
    ``GetFinalPathNameByHandleW`` before returning it; a reparse-point swap after
    the earlier resolved-path check is rejected instead of being served.

    ``base`` must be the folder that is allowed to be a link itself - the
    project folder. Passing a subfolder instead would open that subfolder by
    name and follow a link standing in for it, which is exactly the hole this
    closes: give the project folder and the whole path below it.

    ``relative`` has to be relative, and that is checked rather than assumed. An
    absolute path, a Windows drive path or a UNC path silently replaces the base
    when it is joined - and ``os.open`` ignores a directory descriptor as soon
    as the name below it is absolute - so such a path would read a file outside
    the folder this function exists to stay inside. Today's callers all hand in
    paths they derived relative to the project; the refusal is here so that a
    future one cannot quietly undo that.

    Returns an open binary handle, or ``None`` when the path no longer leads to
    a regular file inside ``base``.
    """
    nofollow = getattr(os, 'O_NOFOLLOW', 0)
    directory = getattr(os, 'O_DIRECTORY', 0)
    cloexec = getattr(os, 'O_CLOEXEC', 0)
    text = str(relative)
    candidate = Path(text)
    # Judged with Windows rules on every platform, because those are the strict
    # ones: they see a drive letter, a UNC prefix and a leading slash for what
    # they are. ``is_absolute()`` alone answers per platform - on POSIX it never
    # reports "C:\..." and on Windows it does not report "/x", which still means
    # the root of the current drive and would leave the folder when joined.
    shape = PureWindowsPath(text)
    if shape.drive or shape.root:
        return None
    parts = [part for part in candidate.parts if part not in ('', '.')]
    if not parts or any((part == '..' for part in parts)):
        return None
    if not nofollow or os.open not in os.supports_dir_fd:
        try:
            handle = (Path(base) / Path(relative)).open('rb')
        except OSError:
            return None
        try:
            if not stat.S_ISREG(os.fstat(handle.fileno()).st_mode):
                handle.close()
                return None
            if not _opened_windows_file_is_contained(handle, Path(base)):
                handle.close()
                return None
        except OSError:
            handle.close()
            return None
        return handle
    try:
        # ``base`` is the one folder that may legitimately be reached through a
        # link - it is the project folder the user pointed Werkstatt at. Every
        # component below it, including the media and output folders, must be a
        # real directory, so the walk below refuses a link at each step.
        current = os.open(str(base), os.O_RDONLY | directory | cloexec)
    except OSError:
        return None
    leaf = None
    try:
        for part in parts[:-1]:
            try:
                nxt = os.open(part, os.O_RDONLY | directory | nofollow | cloexec, dir_fd=current)
            except OSError:
                return None
            os.close(current)
            current = nxt
        try:
            # Non-blocking, so that a FIFO swapped in after the caller's check is
            # refused below instead of holding the reader until a writer comes (SEC-04).
            leaf = os.open(parts[-1], os.O_RDONLY | nofollow | cloexec | getattr(os, 'O_NONBLOCK', 0) | getattr(os, 'O_BINARY', 0), dir_fd=current)
        except OSError:
            return None
    finally:
        os.close(current)
    try:
        if not stat.S_ISREG(os.fstat(leaf).st_mode):
            os.close(leaf)
            return None
    except OSError:
        os.close(leaf)
        return None
    return os.fdopen(leaf, 'rb')

def _fsync_directory(path: 'Path') -> None:
    """Best-effort fsync of a directory entry (no-op where unsupported)."""
    try:
        dir_fd = os.open(str(path), os.O_RDONLY)
    except OSError:
        return
    try:
        os.fsync(dir_fd)
    except OSError:
        pass
    finally:
        os.close(dir_fd)

def _fsync_directory_tree(root: 'Path') -> None:
    """Best-effort fsync of every directory in ``root``, deepest first.

    File fsync alone does not make newly created names or nested directories
    durable.  A restore stages a complete tree before swapping it into place,
    so every directory that owns one of those names must be flushed before the
    transaction can publish its committed phase marker.
    """
    root = Path(root)
    if not root.is_dir():
        return
    for current, _dirs, _files in os.walk(root, topdown=False, followlinks=False):
        _fsync_directory(Path(current))

def replace_path(src: 'Path | str', dst: 'Path | str') -> None:
    """``os.replace``, retried briefly on Windows while another program holds a file.

    Windows refuses to replace or rename a file, or a folder with a file in it,
    while someone else has it open - a virus scanner looking at a file just
    written, the search indexer, a request reading the old version. The rename
    either happens or it does not, so trying again a moment later is safe.
    Linux and macOS have no such lock: there it is exactly one os.replace.
    """
    attempts = 20 if os.name == 'nt' else 1
    for attempt in range(1, attempts + 1):
        try:
            os.replace(src, dst)
            return
        except PermissionError:
            if attempt == attempts:
                raise
            time.sleep(0.1)

def _durable_replace(src: 'Path', dst: 'Path') -> None:
    """``os.replace(src, dst)`` with best-effort durability (REL-001).

    The source file's bytes are flushed and, after the rename, the destination
    directory entry is flushed, so a freshly confirmed archive survives an abrupt
    power/kernel/filesystem loss right after the rename - not only a clean process
    exit. Directory fsync is a no-op on platforms/filesystems that do not support
    it and never turns a successful publish into a failure.
    """
    src = Path(src)
    dst = Path(dst)
    try:
        fd = os.open(str(src), os.O_RDONLY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)
    except OSError:
        pass
    _apply_private_file_mode(src, dst)
    replace_path(src, dst)
    _fsync_directory(dst.parent)

def write_file(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding='utf-8')

def _snapshot_files(paths: Iterable[Path]) -> dict[Path, tuple[bytes, float] | None]:
    """Capture exact file bytes and times for a small rollback-capable transaction."""
    snapshot: dict[Path, tuple[bytes, float] | None] = {}
    for raw_path in paths:
        path = Path(raw_path)
        if path in snapshot:
            continue
        snapshot[path] = (path.read_bytes(), path.stat().st_mtime) if path.exists() and path.is_file() and (not path.is_symlink()) else None
    return snapshot

def _restore_file_snapshot(snapshot: dict[Path, tuple[bytes, float] | None], project: Path | None = None) -> None:
    """Put each file back as it was, a page with its time: without a date in its head it shows the date of its
    file, and taken back without it, a page of 2013 showed today's date (AP-102, own find). Every file is put
    back before an error is raised. Where that fails and ``project`` is known, the old texts and times go into
    the journal the next start completes, as for a change of several files (AP-107)."""
    failed: OSError | None = None
    for path, old in snapshot.items():
        try:
            if old is None:
                if path.exists() or path.is_symlink():
                    path.unlink(missing_ok=True)
                continue
            path.parent.mkdir(parents=True, exist_ok=True)
            if not path.exists() or path.read_bytes() != old[0]:  # a file never written keeps its time
                write_with_date(path, *old, strict=path.suffix == '.md')
        except OSError as exc:
            failed = failed or exc
    if failed is None:
        return
    if project is not None:
        _journal_snapshot(project, snapshot, failed)
    raise failed


def _journal_snapshot(project: Path, snapshot: dict[Path, tuple[bytes, float] | None], failed: OSError) -> None:
    """Leave the files of ``snapshot`` as a journal for the next start: their old texts, the times of those that
    keep their date, the files that were not there to be removed. Raises the error the user sees then."""
    import json
    from .contracts import ProjectStateError
    from .i18n import _
    from .persistence import _JOURNAL_MEMBER_RES, _durable_write_text, _journal_member_allowed, _taxonomy_journal_path
    try:
        root = Path(project).resolve()
        named = {Path(path).resolve().relative_to(root).as_posix(): old for path, old in snapshot.items()}
        # A page Werkstatt reads as Latin-1 comes back with its very bytes, not written as UTF-8 (AP-111).
        latin = [name for name, old in named.items() if old is not None and not _is_utf8(old[0])]
        files = {name: old[0].decode('latin-1' if name in latin else 'utf-8') for name, old in named.items() if old is not None}
    except (ValueError, OSError):
        return
    removed = [name for name, old in named.items() if old is None and (root / name).exists()]
    dates = {name: named[name][1] for name in files if keeps_file_date(Path(name))}
    op = next((op for op in ('taxonomy', 'rename') if all(_journal_member_allowed(op, name, files, removed) for name in [*files, *removed])), None)
    if op is None or op not in _JOURNAL_MEMBER_RES or _taxonomy_journal_path(project).exists():
        return
    _durable_write_text(_taxonomy_journal_path(project), json.dumps({'version': 1, 'op': op, 'files': files, **({'remove': removed} if removed else {}), **({'dates': dates} if dates else {}), **({'latin1': latin} if latin else {})}, ensure_ascii=False))
    raise ProjectStateError(_('A change of several files failed and the files could not be rolled back; site.json, tags.json, the trash and post files may be inconsistent until the next start completes the change from its journal.')) from failed
