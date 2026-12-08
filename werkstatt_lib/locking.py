# SPDX-License-Identifier: AGPL-3.0-only
# Werkstatt – © 2026 Jools – https://kjojo.de
# GNU AGPL v3 with additional terms under section 7, see LICENSE
"""In-process and cross-process synchronization primitives."""

from __future__ import annotations

import contextlib


import errno


import functools


import os


import stat as _stat


import time
import threading


from pathlib import Path


_STATE_LOCK = threading.RLock()

def _synchronized(fn):

    @functools.wraps(fn)
    def wrapper(*args, **kwargs):
        with _STATE_LOCK:
            return fn(*args, **kwargs)
    return wrapper
_BUILD_LOCK_REENTRY = threading.local()
_BUILD_LOCK_TIMEOUT_SECONDS = 600.0
_POSIX_LOCK_CONTENTION_ERRNOS = frozenset({errno.EAGAIN, errno.EWOULDBLOCK, errno.EINTR})
_WINDOWS_LOCK_CONTENTION_ERRNOS = frozenset({errno.EACCES, errno.EDEADLK, errno.EINTR})

def _lock_error_is_contention(exc: OSError) -> bool:
    """Whether a failed non-blocking lock attempt means the lock is held.

    The answer is backend-specific: flock(2) reports a held lock as
    EAGAIN/EWOULDBLOCK, msvcrt.locking as EACCES/EDEADLK; EINTR is a retryable
    interruption on both. One shared set treated the Windows values as
    contention on POSIX too, so a permanent POSIX permission or deadlock error
    was retried for the full deadline and then blamed on another process.
    Everything outside the backend's set is a real file problem: waiting
    cannot help, and the caller must report the actual cause instead.
    """
    contention = _WINDOWS_LOCK_CONTENTION_ERRNOS if os.name == 'nt' else _POSIX_LOCK_CONTENTION_ERRNOS
    return exc.errno in contention

def _open_lock_file(lock_path: Path, error_cls: type[Exception]):
    """Open a lock file without ever following a symbolic link.

    open('a+b') plus a chmod by path followed an existing link: a stray
    symlink named like the lock changed a foreign file's permissions to 0600,
    and on Windows the initialization byte would have landed in the link
    target. The descriptor is confirmed to be a regular file with exactly one
    name, and its mode is set through the descriptor, never through the path.
    """
    from .i18n import _
    link_message = _('The lock file is a symbolic link and will not be used: {path}. Remove the link, then try again.')
    if lock_path.is_symlink():
        raise error_cls(link_message.format(path=lock_path))
    flags = os.O_RDWR | os.O_CREAT | getattr(os, 'O_NOFOLLOW', 0) | getattr(os, 'O_CLOEXEC', 0) | getattr(os, 'O_BINARY', 0)
    try:
        fd = os.open(lock_path, flags, 384)
    except OSError as exc:
        if exc.errno == errno.ELOOP:
            raise error_cls(link_message.format(path=lock_path)) from exc
        raise
    try:
        info = os.fstat(fd)
        if not _stat.S_ISREG(info.st_mode):
            raise error_cls(_('The lock file is not a regular file and will not be used: {path}. Remove it, then try again.').format(path=lock_path))
        # A hard link passes every check a symlink fails: fstat sees an ordinary
        # regular file. The mode change below would then reach a file that only
        # shares this inode, anywhere on the same filesystem.
        if info.st_nlink != 1:
            raise error_cls(_('The lock file has a second name (hard link) and will not be used: {path}. Delete it - Werkstatt creates it again - then try again.').format(path=lock_path))
        if hasattr(os, 'fchmod'):
            try:
                os.fchmod(fd, 384)
            except OSError:
                pass
    except BaseException:
        os.close(fd)
        raise
    return os.fdopen(fd, 'r+b')

def _acquire_process_lock_handle(handle, lock_path: Path) -> None:
    """Take the OS lock with a bounded wait instead of blocking forever.

    A healthy but stuck holder (an endless build or hung import) used to freeze
    every later build, import and restore silently and without a way out.
    Retrying non-blocking against a monotonic deadline keeps normal
    serialization - long legitimate holders are waited for - while a truly
    stuck holder becomes one clear, actionable error. Only real contention is
    retried: a permanent lock failure (I/O error, unsupported file system,
    broken handle) cannot heal by waiting and used to surface after the full
    deadline with a wrong "another process" diagnosis and the cause lost.
    """
    deadline = time.monotonic() + _BUILD_LOCK_TIMEOUT_SECONDS
    while True:
        try:
            if os.name == 'nt':
                import msvcrt
                handle.seek(0)
                msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
            return
        except OSError as exc:
            from .contracts import ProjectStateError
            from .i18n import _
            if not _lock_error_is_contention(exc):
                raise ProjectStateError(_('The project lock file could not be locked: {path} ({error}). This is a file or file system problem, not a running Werkstatt process. Check the project folder and its file system, then try again.').format(path=lock_path, error=exc)) from exc
            if time.monotonic() >= deadline:
                raise ProjectStateError(_('Another Werkstatt process has held the project lock for more than {seconds} seconds: {path}. Wait until the other build, import, or restore has finished, or close that process, then try again.').format(seconds=int(_BUILD_LOCK_TIMEOUT_SECONDS), path=lock_path)) from exc
            time.sleep(0.05)

@contextlib.contextmanager
def _build_process_lock(project: Path):
    """Serialize builds and state mutations across separate Werkstatt/CLI processes.

    The in-process RLock protects server threads, but ``build.py`` can run beside
    the server or another CLI build. A small OS-level lock file prevents both
    processes from sharing the fixed staging/swap paths and stops a concurrent
    build from reading a half-written multi-file mutation. The file deliberately
    remains as a top-level runtime marker; the operating-system lock itself is
    released automatically when a process exits or crashes. The lock is reentrant
    within a thread so a holder may call build_site() without deadlocking, and
    waiting for a foreign holder is bounded so a stuck process cannot freeze
    every later build, import and restore forever.
    """
    # Reentrancy is bound to the resolved project path: a bare counter treated
    # any nested acquisition in this thread as reentrant, so code working with
    # two project paths silently bypassed the other project's lock even while
    # a foreign process held it.
    lock_key = str(Path(project).resolve())
    depths = getattr(_BUILD_LOCK_REENTRY, 'depths', None)
    if depths is None:
        depths = {}
        _BUILD_LOCK_REENTRY.depths = depths
    if depths.get(lock_key, 0) > 0:
        depths[lock_key] += 1
        try:
            yield
        finally:
            depths[lock_key] -= 1
        return
    lock_path = project / '.werkstatt-build.lock'
    from .contracts import ProjectStateError
    handle = _open_lock_file(lock_path, ProjectStateError)
    try:
        if os.name == 'nt':
            handle.seek(0, os.SEEK_END)
            if handle.tell() == 0:
                handle.write(b'\x00')
                handle.flush()
        _acquire_process_lock_handle(handle, lock_path)
    except BaseException:
        handle.close()
        raise
    try:
        depths[lock_key] = 1
        yield
    finally:
        depths.pop(lock_key, None)
        try:
            if os.name == 'nt':
                import msvcrt
                handle.seek(0)
                msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                import fcntl
                fcntl.flock(handle.fileno(), fcntl.LOCK_UN)
        finally:
            handle.close()
_STATE_REPAIR_SCOPE = threading.local()

@contextlib.contextmanager
def _allow_state_repair():
    previous = getattr(_STATE_REPAIR_SCOPE, 'active', False)
    _STATE_REPAIR_SCOPE.active = True
    try:
        yield
    finally:
        _STATE_REPAIR_SCOPE.active = previous
