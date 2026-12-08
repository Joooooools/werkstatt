# SPDX-License-Identifier: AGPL-3.0-only
# Werkstatt – © 2026 Jools – https://kjojo.de
# GNU AGPL v3 with additional terms under section 7, see LICENSE
"""Local studio bootstrap, language, limits, and process-wide state."""

from __future__ import annotations

from werkstatt_lib.api import MAX_ARCHIVE_UPLOAD_BODY_BYTES, MAX_MEDIA_UPLOAD_BODY_BYTES, set_backend_language, get_backend_language


import json

import os


import secrets


import sys

import threading
import time


from pathlib import Path


sys.dont_write_bytecode = True
BOOT_PROJECT = Path(__file__).resolve().parents[1]

def _bootstrap_language() -> str:
    """Read the interface language without importing the Python-3.12 core."""
    try:
        data = json.loads((BOOT_PROJECT / 'site.json').read_text(encoding='utf-8'))
    except (OSError, ValueError, TypeError, RecursionError):
        return 'en'
    if not isinstance(data, dict):
        return 'en'
    return 'de' if str(data.get('studio_language') or '').strip().lower() == 'de' else 'en'

def _pre_t(de: str, en: str) -> str:
    return de if _bootstrap_language() == 'de' else en
MIN_PYTHON = (3, 12)
PROJECT = BOOT_PROJECT
set_backend_language(_bootstrap_language())
# One reference holding (project, stamp, lang) as a unit: handler threads
# update the cache without a lock, and separate fields could pair a fresh
# stamp with a stale language for one request. A single tuple swap cannot.
_LANG_CACHE: dict[str, 'tuple[str, object, str] | None'] = {'entry': None}

def storage_error_answer(exc: OSError) -> tuple[str, int] | None:
    """A full disk, an exhausted quota or a file too large for the file
    system, named as such instead of 'internal server error' (GP-1). Every
    write of Werkstatt is atomic, so the previous state is kept."""
    import errno
    from werkstatt_lib.api import _
    if exc.errno in {errno.ENOSPC, errno.EDQUOT}:
        return (_('No space left on the disk, so nothing could be written. The previous state is kept; free up space and try again.'), 507)
    if exc.errno == errno.EFBIG:
        return (_('The file is too large for this disk or its file system, so nothing could be written. The previous state is kept.'), 507)
    return None

def unexpected_error_answer(exc: BaseException, message: str) -> tuple[str, int]:
    """The answer to an exception no branch expected: a full disk by name,
    anything else as the generic message (the traceback goes to the terminal)."""
    return (storage_error_answer(exc) if isinstance(exc, OSError) else None) or internal_error_answer(message)

def internal_error_answer(message: str) -> tuple[str, int]:
    """What to tell the interface about an unexpected failure."""
    from werkstatt_lib.api import _
    if not PROJECT.is_dir():
        return (_('The Werkstatt folder was moved or renamed while Werkstatt was running. Quit this window and start Werkstatt again from its new place.'), 409)
    return (message, 500)

def refresh_backend_language() -> str:
    site = PROJECT / 'site.json'
    try:
        stat = site.stat()
        stamp = (stat.st_mtime_ns, stat.st_size, stat.st_ino)
    except OSError:
        stamp = None
    cached = _LANG_CACHE['entry']
    same_project = cached is not None and cached[0] == str(PROJECT)
    cached_lang = str(cached[2]) if same_project else None
    if stamp is not None and same_project and (stamp == cached[1]) and (cached_lang is not None):
        set_backend_language(cached_lang)
        return cached_lang
    current = get_backend_language()
    try:
        data = json.loads(site.read_text(encoding='utf-8'))
    except (OSError, ValueError, TypeError, RecursionError):
        if cached_lang is not None:
            set_backend_language(cached_lang)
            return cached_lang
        return current
    if not isinstance(data, dict):
        if cached_lang is not None:
            set_backend_language(cached_lang)
            return cached_lang
        return current
    language = str(data.get('studio_language') or '').strip().lower()
    if language in {'de', 'en'}:
        set_backend_language(language)
        _LANG_CACHE['entry'] = (str(PROJECT), stamp, language)
        return language
    return current

def _localized_thread(target, *args, name: str | None=None) -> threading.Thread:
    lang = get_backend_language()

    def run() -> None:
        set_backend_language(lang)
        target(*args)
    return threading.Thread(target=run, name=name, daemon=True)
DEFAULT_HOST = '127.0.0.1'
DEFAULT_PORT = 7070
PORT_RANGE = 30
RUNTIME_FILE = PROJECT / '.werkstatt-runtime.json'
INSTANCE_LOCK_FILE = PROJECT / '.werkstatt-instance.lock'
# Open file object of the instance-ownership lock while this process owns the
# project. Held for the whole server lifetime, so the operating system releases
# it even if the process is killed. None means this process is not the owner.
INSTANCE_LOCK_HANDLE = None
# The resolved project path the held handle belongs to. The ownership check
# compares against it: a bare "some lock is held" answered True even for a
# different project whose lock another process owned.
INSTANCE_LOCK_PROJECT = None
# Opaque identifier of the currently held instance lock. It is regenerated on
# every successful ownership claim and written into the owner-private lock file
# so another start of this same local project can identify the running server
# without exposing a deterministic fingerprint of the project path.
INSTANCE_LOCK_KEY = None
# Byte 0 of the lock file is the byte Windows locks with msvcrt.locking(). That
# lock is mandatory, so another process cannot read it; the key starts behind it.
INSTANCE_LOCK_KEY_OFFSET = 1
UPLOAD_TMP_DIR = PROJECT / '.werkstatt-tmp'
# Loopback alone does not say who is calling: every process and every other user
# account on this computer can reach the port. The key is handed to the browser
# through the start address and is otherwise only readable in the runtime file,
# which belongs to the person who started Werkstatt.
SESSION_COOKIE_NAME = 'werkstatt_session'
SESSION_TOKEN = secrets.token_urlsafe(32)
# A cookie of 127.0.0.1 is sent to every port of that address, so any service
# there that the browser visits receives it (W-01). The cookie therefore only
# opens the interface page and the media files, carries a value of its own and
# a name with the port; the API wants SESSION_TOKEN in this header, which the
# interface sends only to its own address.
SESSION_COOKIE_VALUE = secrets.token_urlsafe(32)
SESSION_KEY_HEADER = 'X-Werkstatt-Key'


def session_cookie_name(port: int) -> str:
    """One cookie name per instance: a browser keeps cookies per address, not
    per port, so a shared name let a second project sign the first out."""
    return f'{SESSION_COOKIE_NAME}_{port}'


def session_cookie_ok(cookie_header: str, port: int) -> bool:
    """Does the request carry this instance's session cookie?

    It is enough only for the interface page and the media files, which the
    browser loads without headers of Werkstatt's own. The cookie also reaches
    every other port of this address, so it opens nothing else."""
    wanted = session_cookie_name(port)
    for part in cookie_header.split(';'):
        name, separator, value = part.strip().partition('=')
        if separator and name == wanted and value.isascii() and secrets.compare_digest(value, SESSION_COOKIE_VALUE):
            return True
    return False


def session_key_ok(value: str) -> bool:
    """Is this the key of the session, as the API wants it in its header?

    The interface keeps the key for its own address and sends it only there."""
    return bool(value) and value.isascii() and secrets.compare_digest(value, SESSION_TOKEN)
STARTED_AT = time.strftime('%Y-%m-%d %H:%M:%S')
HOST = DEFAULT_HOST
PORT = DEFAULT_PORT
_RUNTIME_WARNING_LOCK = threading.Lock()
_RUNTIME_WARNING_KEYS: set[str] = set()

def _enabled_environment_flag(name: str) -> bool:
    return str(os.environ.get(name) or '').strip().lower() in {'1', 'true', 'yes', 'on'}

def _warn_runtime_metadata_failure(action: str, exc: BaseException) -> None:
    """Emit one redacted warning per failed runtime-metadata action."""
    key = str(action or 'update')
    with _RUNTIME_WARNING_LOCK:
        if key in _RUNTIME_WARNING_KEYS:
            return
        _RUNTIME_WARNING_KEYS.add(key)
    error_name = type(exc).__name__
    print(f'Werkstatt warning: local runtime metadata could not be {key} ({error_name}); falling back to loopback port probing.', file=sys.stderr)
LOCAL_HOSTNAMES = {'127.0.0.1', 'localhost', '::1'}
JSON_POST_ENDPOINTS = {'/api/save-post', '/api/delete-post', '/api/save-page', '/api/move-links', '/api/delete-page', '/api/trash', '/api/localize-starter', '/api/setup-project', '/api/sample-localization', '/api/restore-trash', '/api/purge-trash', '/api/empty-trash', '/api/save-site', '/api/save-tag', '/api/build', '/api/project-check', '/api/stability-check', '/api/full-run-check', '/api/preview', '/api/design-preview', '/api/media', '/api/delete-media', '/api/delete-tags', '/api/delete-categories', '/api/delete-preview', '/api/merge-tags', '/api/rename-category', '/api/merge-categories', '/api/trash-menu-item', '/api/trash-widget', '/api/safety', '/api/create-backup', '/api/create-export', '/api/report-detail', '/api/restore-existing-backup', '/api/import-apply-job', '/api/import-cancel-job', '/api/import-apply', '/api/import-discard', '/api/open-backups', '/api/open-exports', '/api/reset', '/api/open-public', '/api/open-site', '/api/shutdown'}
BINARY_POST_ENDPOINTS = {'/api/upload', '/api/restore-backup', '/api/import-preview-job', '/api/import-preview'}
# Only what Werkstatt actually parses. multipart/form-data used to be allowed
# although nothing unpacks it, so such an upload was accepted and then reported
# as a broken XML or JSON file instead of an unsupported transfer.
RAW_BINARY_CONTENT_TYPES = {'', 'application/octet-stream'}
UPLOAD_CONTENT_TYPES = set(RAW_BINARY_CONTENT_TYPES)
ZIP_CONTENT_TYPES = RAW_BINARY_CONTENT_TYPES | {'application/zip', 'application/x-zip-compressed'}
XML_CONTENT_TYPES = RAW_BINARY_CONTENT_TYPES | {'application/xml', 'text/xml'}
JSON_FILE_CONTENT_TYPES = RAW_BINARY_CONTENT_TYPES | {'application/json'}
# An import kind decides which document format may arrive; everything else is a
# ZIP archive.
IMPORT_KIND_CONTENT_TYPES = {'wordpress': XML_CONTENT_TYPES | ZIP_CONTENT_TYPES, 'ghost': JSON_FILE_CONTENT_TYPES | ZIP_CONTENT_TYPES}
MAX_JSON_BODY_BYTES = 4 * 1024 * 1024
CONTENT_JSON_POST_ENDPOINTS = {'/api/save-post', '/api/save-page'}
MAX_CONTENT_JSON_BODY_BYTES = 16 * 1024 * 1024
MAX_UPLOAD_BODY_BYTES = MAX_MEDIA_UPLOAD_BODY_BYTES
MAX_ARCHIVE_BODY_BYTES = MAX_ARCHIVE_UPLOAD_BODY_BYTES
IMPORT_JOBS: dict[str, dict] = {}
IMPORT_JOBS_LOCK = threading.Lock()
IMPORT_JOB_TTL_SECONDS = 60 * 60
IMPORT_JOB_HARD_TTL_SECONDS = 24 * 60 * 60
# Every import task holds a worker thread, a staging folder and the transferred
# file. Without a ceiling, repeated requests could exhaust memory, threads and
# file descriptors of the machine Werkstatt runs on. One person imports one
# archive at a time, so a small number is enough for real work.
MAX_ACTIVE_IMPORT_JOBS = 3
# Finished tasks are only kept so the interface can still read their result.
MAX_STORED_IMPORT_JOBS = 50
SHUTDOWN_EVENT = threading.Event()
SHUTDOWN_REASON = 'normal'


class GoneOnMacWriter:
    """The answer writer of a request. macOS reports a write to a connection the
    browser has just closed as EPROTOTYPE ("Protocol wrong type for socket")
    instead of a broken pipe. Werkstatt treats a closed connection as normal but
    did not know this report: the terminal showed a traceback for a cancelled
    design preview (L-09). It now counts as the broken pipe it is."""

    def __init__(self, writer) -> None:
        self._writer = writer

    def write(self, data):
        import errno
        try:
            return self._writer.write(data)
        except OSError as error:
            if error.errno == errno.EPROTOTYPE:
                raise BrokenPipeError(error.errno, error.strerror) from error
            raise

    def __getattr__(self, name: str):
        return getattr(self._writer, name)
