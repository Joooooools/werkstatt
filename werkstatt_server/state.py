# SPDX-License-Identifier: AGPL-3.0-only
# Werkstatt – © 2026 Jools – https://kjojo.de
# GNU AGPL v3 with additional terms under section 7, see LICENSE
"""Studio state projection, summaries, and asynchronous import jobs."""

from __future__ import annotations

from werkstatt_lib.api import (
    SLUG_LETTERS,
    category_url,
    site_rows_shown,
    trash_rows_shown,
    apply_import,
    import_offering_links,
    prepare_import,
    ImportCancelled,
    read_site_config,
    is_future_publication_date,
    is_public_status,
    load_pages,
    load_posts,
    list_security_files,
    _,
    _build_process_lock,
    _synchronized,
    list_media,
    list_theme_catalog,
    list_theme_problems,
    list_themes,
    read_custom_css,
    _recover_project_transactions,
    post_url,
    structure_summary,
    reserved_content_paths,
    list_categories,
    list_tags,
    state_file_validation_errors,
    damaged_project_has_content,
    list_trash,
    APP_VERSION,
)


import json
import os
import re


import platform

import signal
import socket


import threading
from typing import Any

import time

import uuid


from http.server import ThreadingHTTPServer
from pathlib import Path
from urllib.parse import quote


def safe_index(value: object) -> int:
    """Robust index conversion for trash metadata.

    The index is purely restore information. Invalid values (None, text, float) must
    not trigger a 500; negative values are clamped to 0 so that a later restore does
    not index into the list from the end.
    """
    try:
        return max(0, int(value))
    except (TypeError, ValueError):
        return 0

def project_key() -> str:
    """Opaque identifier of the process that currently owns this project.

    The health endpoint is intentionally open on loopback so a second start can
    discover an existing local instance. A deterministic hash of the absolute
    path made that endpoint a path oracle. The owner now stores a random token in
    the private instance-lock file; another process started from the same project
    can read that token, while callers that only know the port learn nothing
    about the folder name or location.
    """
    from . import bootstrap
    project = Path(bootstrap.PROJECT)
    resolved = str(project.resolve())
    key = bootstrap.INSTANCE_LOCK_KEY
    if bootstrap.INSTANCE_LOCK_PROJECT == resolved and isinstance(key, str) and key:
        return key
    path = project / bootstrap.INSTANCE_LOCK_FILE.name
    try:
        with path.open('rb') as fh:
            fh.seek(bootstrap.INSTANCE_LOCK_KEY_OFFSET)
            raw = fh.read(160)
    except OSError:
        return ''
    try:
        candidate = raw.decode('ascii').strip()
    except UnicodeDecodeError:
        return ''
    return candidate if re.fullmatch(r'[A-Za-z0-9_-]{24,128}', candidate) else ''

def ui_url(port: int, host: str | None=None) -> str:
    from .bootstrap import HOST
    return f'http://{host or HOST}:{port}'

def session_url(port: int, token: str='', host: str | None=None) -> str:
    """Start address that hands the browser the key for this session."""
    from .bootstrap import SESSION_TOKEN
    key = str(token or SESSION_TOKEN)
    return f'{ui_url(port, host)}/?token={quote(key, safe="")}'

def about_info() -> dict:
    from .bootstrap import HOST, PORT, PROJECT, RUNTIME_FILE

    def rel_path(name: str) -> str:
        from .bootstrap import PROJECT
        return str((PROJECT / name).resolve())

    def package_file_count() -> int:
        """Return the release-package file count without runtime artefacts.

        MANIFEST.sha256 lists every packaged user file except the manifest itself.
        Using it keeps the displayed number stable while Werkstatt is running and
        while user-generated folders such as public/ or backups/ change.
        """
        from .bootstrap import PROJECT
        manifest = PROJECT / 'MANIFEST.sha256'
        try:
            entries = [line for line in manifest.read_text(encoding='utf-8').splitlines() if line.strip()]
            valid = []
            for line in entries:
                digest, separator, relative = line.partition('  ')
                if separator and relative and (len(digest) == 64) and all((char in '0123456789abcdef' for char in digest.lower())):
                    valid.append(line)
            if entries and len(valid) == len(entries):
                return len(entries) + 1
        except (OSError, UnicodeError):
            pass
        ignored = {'__pycache__', '.pytest_cache', '.git', 'public', 'backups', 'trash', 'exports', 'imports', 'checks', '.werkstatt-restore', '.werkstatt-tmp', '.werkstatt-runtime.json', '.werkstatt-instance.lock', '.werkstatt-build.lock'}
        total = 0
        for path in PROJECT.rglob('*'):
            if any((part in ignored for part in path.parts)):
                continue
            if path.is_file() and (not path.is_symlink()):
                total += 1
        return total
    system_name = platform.system() or 'lokal'
    system_release = platform.release().strip()
    system_label = ' '.join((part for part in (system_name, system_release) if part))
    return {'name': 'Werkstatt', 'website': 'kjojo.de', 'website_url': 'https://kjojo.de', 'version': APP_VERSION, 'license': 'GNU Affero General Public License v3.0', 'copyright': '© 2026 Jools', 'mode': 'lokal', 'host': HOST, 'preferred_port': PORT, 'project_name': PROJECT.name, 'project_key': project_key(), 'runtime_file': str(RUNTIME_FILE.resolve()), 'python': platform.python_version(), 'python_requirement': 'Python 3.12 oder neuer', 'system': system_label, 'architecture': platform.machine() or '—', 'target': 'Linux, macOS und Windows', 'output': 'statische Webseite', 'dependencies': 'Keine pip- oder npm-Pakete; Python-Standardbibliothek und mitgelieferte lokale Webdateien.', 'online_assets': 'Keine automatisch geladenen Online-Assets.', 'program_path': str((PROJECT / 'werkstatt.py').resolve()), 'project_path': str(PROJECT.resolve()), 'content_path': rel_path('content'), 'pages_path': rel_path('pages'), 'media_path': rel_path('static'), 'images_path': rel_path('static/images'), 'downloads_path': rel_path('static/downloads'), 'output_path': rel_path('public'), 'backups_path': rel_path('backups'), 'trash_path': rel_path('trash'), 'license_file': str((PROJECT / 'LICENSE').resolve()), 'readme_file': str((PROJECT / 'README.md').resolve()), 'package_files': package_file_count()}

# A client that opens a connection and then stops sending used to hold its
# thread for as long as it liked. This is an inactivity limit, not a total
# duration: a large upload may take minutes as long as data keeps arriving.
REQUEST_IDLE_TIMEOUT_SECONDS = 60.0
# A connection that has not even sent its request line is not working on
# anything. The generous inactivity limit above is meant for a transfer in
# progress; applying it to an unopened request let a connection hold a thread
# a whole minute without ever asking for something.
REQUEST_HEADER_TIMEOUT_SECONDS = 10.0
# The whole request line and header block of a new request must be complete
# within this time, however steadily single bytes trickle in (W09).
REQUEST_HEADER_DEADLINE_SECONDS = 30.0

def _header_deadline_hit(handler: Any) -> None:
    handler.close_connection = True
    try:
        handler.connection.shutdown(socket.SHUT_RDWR)
    except OSError:
        pass

def start_header_deadline(handler: Any) -> threading.Timer | None:
    """The inactivity timeout restarts with every byte, so a sender that
    trickles header bytes could hold a handler for good. This timer closes the
    socket when request line and headers are not complete in time (W09);
    parse_request cancels it as soon as they are. The clock starts with the
    first byte of the request, so a kept-alive connection that waits for the
    browser's next request keeps its ordinary inactivity limit. None when the
    wait for that byte ended in a timeout or a closed socket: the handler
    then closes the connection, as the standard library did before."""
    peek = getattr(handler.rfile, 'peek', None)
    try:
        if peek is not None:
            peek(1)
    except (OSError, ValueError):
        handler.close_connection = True
        return None
    timer = threading.Timer(REQUEST_HEADER_DEADLINE_SECONDS, _header_deadline_hit, (handler,))
    timer.daemon = True
    handler._werkstatt_header_deadline = timer
    timer.start()
    return timer

def cancel_header_deadline(handler: Any) -> None:
    timer = getattr(handler, '_werkstatt_header_deadline', None)
    if timer is not None:
        timer.cancel()
# A rejected request may still have body bytes in flight. Reading a bounded
# leftover away lets the client collect the answer - closing at once can turn
# into a TCP reset that destroys the already sent 403/413 in the browser.
# Anything larger is not worth a thread's time and closes the connection.
REQUEST_BODY_DISCARD_LIMIT_BYTES = 1024 * 1024
REQUEST_BODY_DISCARD_TIMEOUT_SECONDS = 1.0
# The inactivity limit above restarts with every byte: a rejected request
# whose body trickled in held its handler for the whole leftover (G3-7a).
# The leftover must be gone within this time, or the connection closes.
REQUEST_BODY_DISCARD_DEADLINE_SECONDS = 2.0

def discard_body_within_deadline(handler: Any, leftover: int) -> int:
    """Read leftover bytes away and return how many are still missing; -1
    when the connection failed or the deadline closed it."""
    timer = threading.Timer(REQUEST_BODY_DISCARD_DEADLINE_SECONDS, _header_deadline_hit, (handler,))
    timer.daemon = True
    timer.start()
    try:
        handler.connection.settimeout(REQUEST_BODY_DISCARD_TIMEOUT_SECONDS)
        while leftover > 0:
            chunk = handler.rfile.read(min(65536, leftover))
            if not chunk:
                break
            leftover -= len(chunk)
        handler.connection.settimeout(REQUEST_IDLE_TIMEOUT_SECONDS)
    except (OSError, ValueError):
        leftover = -1
    finally:
        timer.cancel()
    return -1 if handler.close_connection else leftover
# One person's interface opens a handful of requests at a time. The limit is far
# above that, but it is a limit: without one, every accepted connection created
# another thread before anything about the request was known.
MAX_ACTIVE_REQUESTS = 64

class ReusableHTTPServer(ThreadingHTTPServer):
    allow_reuse_address = True
    daemon_threads = True
    block_on_close = False
    # The interface opens several requests at once. With the inherited queue of
    # five, connections that arrive while the accept loop is busy are reset by
    # the operating system, and the interface sees a dead connection instead of
    # an answer.
    request_queue_size = 128
    max_active_requests = MAX_ACTIVE_REQUESTS

    def __init__(self, *args, **kwargs):
        self._active_requests = 0
        self._active_requests_lock = threading.Lock()
        super().__init__(*args, **kwargs)

    def get_request(self):
        request, address = super().get_request()
        request.settimeout(REQUEST_IDLE_TIMEOUT_SECONDS)
        return (request, address)

    def process_request(self, request, client_address):
        """Take a connection only if a handler slot is free."""
        with self._active_requests_lock:
            accepted = self._active_requests < int(self.max_active_requests)
            if accepted:
                self._active_requests += 1
        if not accepted:
            self.refuse_request(request)
            return
        super().process_request(request, client_address)

    def shutdown_request(self, request):
        """Every accepted connection passes here exactly once, however it ended."""
        with self._active_requests_lock:
            if self._active_requests > 0:
                self._active_requests -= 1
        super().shutdown_request(request)

    def refuse_request(self, request):
        """Answer over the limit on the accept thread, without spending one."""
        payload = json.dumps({'ok': False, 'error': _('Werkstatt is handling too many local requests at once. Please try again in a moment.')}, ensure_ascii=False).encode('utf-8')
        head = f'HTTP/1.1 503 Service Unavailable\r\nContent-Type: application/json; charset=utf-8\r\nContent-Length: {len(payload)}\r\nCache-Control: no-store\r\nConnection: close\r\n\r\n'.encode('ascii')
        try:
            request.sendall(head + payload)
        except OSError:
            pass
        self.close_request(request)

def mark_shutdown(reason: str='normal') -> None:
    from . import bootstrap
    if reason:
        bootstrap.SHUTDOWN_REASON = reason
    bootstrap.SHUTDOWN_EVENT.set()

def request_server_shutdown(server: ThreadingHTTPServer | None, reason: str='normal') -> None:
    """Request a clean stop without blocking the current request or signal handler."""
    from .bootstrap import _localized_thread
    mark_shutdown(reason)
    if server is None:
        return

    def stop_server() -> None:
        try:
            server.shutdown()
        except Exception:
            pass
    _localized_thread(stop_server, name='werkstatt-shutdown').start()

def signal_name(signum: int) -> str:
    try:
        return signal.Signals(signum).name
    except Exception:
        return f'Signal {signum}'

def install_exit_handlers(server: ThreadingHTTPServer, port: int) -> None:

    def handle_signal(signum, frame):
        name = signal_name(int(signum))
        print('\n' + _('Werkstatt received {name} and is shutting down cleanly …').format(name=name), flush=True)
        request_server_shutdown(server, name)
    for name in ('SIGINT', 'SIGTERM', 'SIGHUP', 'SIGBREAK'):
        signum = getattr(signal, name, None)
        if signum is None:
            continue
        try:
            signal.signal(signum, handle_signal)
        except (OSError, RuntimeError, ValueError):
            continue

def install_project_watchdog(server: ThreadingHTTPServer, interval_seconds: float=15.0) -> None:
    """Shut Werkstatt down cleanly when the project folder disappears.

    If the project folder is deleted or moved to the trash, the operating system
    sends no signal to running processes; the signal handlers from
    install_exit_handlers then never fire. Without this self-check the server would
    keep running invisibly and hold on to its port. Two consecutive failures avoid
    false alarms during brief filesystem hiccups.
    """
    from .bootstrap import _localized_thread

    def watch() -> None:
        from .bootstrap import PROJECT, SHUTDOWN_EVENT
        misses = 0
        while not SHUTDOWN_EVENT.wait(interval_seconds):
            try:
                still_da = (PROJECT / 'werkstatt.py').exists()
            except OSError:
                still_da = False
            if still_da:
                misses = 0
                continue
            misses += 1
            if misses < 2:
                continue
            print('\n' + _('The Werkstatt project folder was deleted or moved. Werkstatt is shutting down cleanly …'), flush=True)
            request_server_shutdown(server, 'Project folder removed')
            return
    _localized_thread(watch, name='werkstatt-watchdog').start()

def close_server(server: ThreadingHTTPServer | None, port: int) -> None:
    from .runtime import clear_runtime_file, release_instance_ownership
    try:
        if server is not None:
            server.server_close()
    except Exception:
        pass
    clear_runtime_file(port)
    release_instance_ownership()

def _saved_ms(entry: dict) -> int:
    """When the entry's file was written last, in milliseconds.

    Dates have minute precision; within one minute the overview shows the entry
    saved last first. Only the overview uses it; the website keeps its order.
    """
    try:
        return os.stat(entry.get('path') or '').st_mtime_ns // 1_000_000
    except (OSError, ValueError):
        return 0

def overview_taxonomy(post: dict, labels: dict | None=None) -> dict:
    """Category and tags of a post for the filters of the overview: each
    with the identity the website gives it (taxonomy_name_key: "Straße" and
    "STRASSE" are one, PD-10) and the name to show, ``labels`` by identity."""
    from werkstatt_lib.api import taxonomy_name_key
    labels = labels or {}
    category = str(post.get('category') or '').strip()
    category_key = taxonomy_name_key(category) if category else ''
    tag_keys: list[str] = []
    tag_labels: list[str] = []
    for raw in post.get('tags') or []:
        name = str(raw or '').strip()
        key = taxonomy_name_key(name)
        if name and key not in tag_keys:
            tag_keys.append(key)
            tag_labels.append(labels.get(('tag', key), name))
    return {'category_key': category_key, 'category_label': labels.get(('category', category_key), category) if category else '', 'tag_keys': tag_keys, 'tag_labels': tag_labels}

def overview_taxonomy_labels(project: Path, posts: list[dict]) -> dict:
    """The name of each category and tag the overview shows: a tag's from
    "Categories & tags", else the spelling a post has first."""
    from werkstatt_lib.api import read_tag_registry, taxonomy_name_key
    labels: dict = {}
    for item in read_tag_registry(project):
        name = str(item.get('name') or '').strip() if isinstance(item, dict) else ''
        if name:
            labels.setdefault(('tag', taxonomy_name_key(name)), name)
    for post in posts:
        category = str(post.get('category') or '').strip()
        if category:
            labels.setdefault(('category', taxonomy_name_key(category)), category)
        for raw in post.get('tags') or []:
            name = str(raw or '').strip()
            if name:
                labels.setdefault(('tag', taxonomy_name_key(name)), name)
    return labels

def post_summary(post: dict, config: dict | None=None, labels: dict | None=None) -> dict:
    from .bootstrap import PROJECT
    if config is None:
        config = read_site_config(PROJECT)
    return {**overview_taxonomy(post, labels), 'held_back': bool(post.get('date_unreadable') and is_public_status(post.get('status', ''))), 'title': post.get('title', ''), 'date': post.get('date', ''), 'modified': post.get('modified', ''), 'display_date': post.get('display_date', ''), 'display_datetime': post.get('display_datetime', ''), 'display_modified': post.get('display_modified', ''), 'display_modified_datetime': post.get('display_modified_datetime', ''), 'category': post.get('category', ''), 'tags': post.get('tags', []), 'status': post.get('status', ''), 'scheduled': bool(is_public_status(post.get('status', '')) and is_future_publication_date(post.get('date'))), 'source_status': post.get('source_status', ''), 'import_source': post.get('import_source', ''), 'needs_review': bool(post.get('needs_review')), 'missing_media': bool(post.get('missing_media')), 'missing_media_count': int(post.get('missing_media_count') or 0), 'summary': post.get('summary', ''), 'featured_image': post.get('featured_image', ''), 'featured_image_caption': post.get('featured_image_caption', ''), 'image': post.get('image', ''), 'image_alt': post.get('image_alt', ''), 'sort_order': post.get('sort_order', ''), 'slug': post.get('slug', ''), 'file': post.get('file', ''), 'public_url': post_url(config, post), 'category_url': category_url(config, post['category']) if str(post.get('category') or '').strip() else '', 'saved_ms': _saved_ms(post)}

def page_summary(page: dict) -> dict:
    return {'title': page.get('title', ''), 'date': page.get('date', ''), 'modified': page.get('modified', ''), 'display_date': page.get('display_date', ''), 'display_modified': page.get('display_modified', ''), 'display_datetime': page.get('display_datetime', ''), 'display_modified_datetime': page.get('display_modified_datetime', ''), 'status': page.get('status', ''), 'source_status': page.get('source_status', ''), 'import_source': page.get('import_source', ''), 'needs_review': bool(page.get('needs_review')), 'missing_media': bool(page.get('missing_media')), 'missing_media_count': int(page.get('missing_media_count') or 0), 'summary': page.get('summary', ''), 'image': page.get('image', ''), 'image_alt': page.get('image_alt', ''), 'slug': page.get('slug', ''), 'file': page.get('file', ''), 'show_in_menu': page.get('show_in_menu', 'no'), 'menu_label': page.get('menu_label', ''), 'sort_order': page.get('sort_order', '100'), 'saved_ms': _saved_ms(page)}

def post_summaries(config: dict | None=None) -> list[dict]:
    from .bootstrap import PROJECT
    if config is None:
        config = read_site_config(PROJECT)
    posts = load_posts(PROJECT)
    labels = overview_taxonomy_labels(PROJECT, posts)
    return [post_summary(p, config, labels) for p in posts]

def page_summaries() -> list[dict]:
    from .bootstrap import PROJECT
    return [page_summary(p) for p in load_pages(PROJECT)]

def with_row_ids(data: Any) -> Any:
    """An answer to the interface, the rows of its menus and widgets each with its id: a row is
    known by its id when it comes back, changed, moved or beside one that says the same (AP-14, AP-16)."""
    from .bootstrap import PROJECT
    if isinstance(data, dict) and isinstance(data.get('site'), dict) and PROJECT:
        # With the settings always the trash, its menu items and widgets with the ids of their rows (trash_rows_shown).
        routes = {kind: reserved_content_paths(data['site'], kind) for kind in ('posts', 'pages')}
        return {**data, 'reserved_paths': routes, 'site': site_rows_shown(PROJECT, data['site']), 'trash': trash_rows_shown(PROJECT, data['trash'] if isinstance(data.get('trash'), list) else list_trash(PROJECT))}
    if isinstance(data, dict) and isinstance(data.get('trash'), list) and PROJECT:
        return {**data, 'trash': trash_rows_shown(PROJECT, data['trash'])}
    return data

# The state lock before the project lock, as everywhere: the readers below take the state lock too (N8-2).
@_synchronized
def _consistent_settings_snapshot() -> tuple[dict, str]:
    """Read site config and custom CSS as one consistent pair under the build lock.

    Runs journal recovery first so an interrupted commit is completed before any
    reads. The lock is held across recovery + both reads so a concurrent
    save_site_and_css() cannot leave the reader with a mixed pair.
    """
    from .bootstrap import PROJECT
    with _build_process_lock(PROJECT):
        _recover_project_transactions(PROJECT, for_change=False)
        config = read_site_config(PROJECT)
        css = read_custom_css(PROJECT)
    return (config, css)

def last_build_time(project: Path) -> str:
    """When the website in public/ was last built (its home page), in local
    time to the minute like a post date; '' before the first build. A
    scheduled post appears only with a build after its time (GZ-1)."""
    import datetime as _datetime
    try:
        stamp = (Path(project) / 'public' / 'index.html').stat().st_mtime
    except OSError:
        return ''
    return _datetime.datetime.fromtimestamp(stamp).strftime('%Y-%m-%dT%H:%M')

@_synchronized
def state_payload() -> dict:
    """Read the whole project state under one lock, so it describes one moment.

    Holding the lock only for the settings and reading posts, media and trash
    afterwards produced answers that never existed as a project state: the title
    from before a change together with the posts from after it. Everything a
    caller receives is now read inside a single locked window; the readers take
    the same project lock and it is reentrant, so nothing below changes.
    """
    from .bootstrap import PROJECT
    with _build_process_lock(PROJECT):
        _recover_project_transactions(PROJECT, for_change=False)
        config = read_site_config(PROJECT)
        css = read_custom_css(PROJECT)
        state_errors = state_file_validation_errors(PROJECT)
        return {'site': config, 'slug_letters': SLUG_LETTERS, 'structure': structure_summary(config), 'custom_css': css, 'posts': post_summaries(config), 'pages': page_summaries(), 'last_build': last_build_time(PROJECT), 'tags': list_tags(PROJECT), 'categories': list_categories(PROJECT), 'media': list_media(PROJECT), 'trash': list_trash(PROJECT), 'safety': list_security_files(PROJECT), 'state_errors': state_errors, 'state_ok': not state_errors, 'setup_blocked': bool(state_errors) and damaged_project_has_content(PROJECT)}

@_synchronized
def interface_state_payload() -> dict:
    """The state plus the themes, read inside one locked window.

    The themes used to be collected after ``state_payload()`` had given the lock
    up again, so an answer could name a theme the settings in that very answer
    did not know yet, or drop the one they select. The project lock is reentrant,
    so taking it around both reads costs nothing.
    """
    from .bootstrap import PROJECT
    with _build_process_lock(PROJECT):
        return {**state_payload(), 'themes': list_themes(PROJECT), 'theme_catalog': list_theme_catalog(PROJECT), 'theme_problems': list_theme_problems(PROJECT)}

class ImportJobLimitError(RuntimeError):
    """More import tasks were requested than Werkstatt runs at once."""

def _forget_oldest_finished_jobs(limit: int) -> None:
    """Keep the registry bounded, dropping the least recently touched results first.

    Only called with IMPORT_JOBS_LOCK held.
    """
    from .bootstrap import IMPORT_JOBS
    finished = sorted((job for job in IMPORT_JOBS.values() if job.get('done')), key=lambda job: float(job.get('updated_at') or 0))
    for job in finished:
        if len(IMPORT_JOBS) < limit:
            return
        IMPORT_JOBS.pop(str(job.get('id') or ''), None)

def new_import_job(kind: str, label: str='Import') -> str:
    from .bootstrap import IMPORT_JOBS, IMPORT_JOBS_LOCK, MAX_ACTIVE_IMPORT_JOBS, MAX_STORED_IMPORT_JOBS
    cleanup_import_jobs()
    job_id = uuid.uuid4().hex[:18]
    now = time.time()
    with IMPORT_JOBS_LOCK:
        _forget_oldest_finished_jobs(MAX_STORED_IMPORT_JOBS)
        running = [job for job in IMPORT_JOBS.values() if not job.get('done')]
        if kind == 'apply' and any((job.get('kind') == 'apply' for job in running)):
            raise ImportJobLimitError(_('An import is already being applied. Please wait until it has finished.'))
        if len(running) >= MAX_ACTIVE_IMPORT_JOBS:
            raise ImportJobLimitError(_('Werkstatt is already working on {count} imports. Please wait until one of them has finished.').format(count=len(running)))
        IMPORT_JOBS[job_id] = {'id': job_id, 'kind': kind, 'label': label, 'status': 'queued', 'phase': 'queued', 'message': _('Import task created …'), 'current': 0, 'total': 0, 'progress': 0, 'started_at': now, 'updated_at': now, 'done': False, 'ok': None, 'error': '', 'cancel_requested': False}
    return job_id

def forget_import_job(job_id: str) -> None:
    """Give a reserved slot back when its work never got under way."""
    from .bootstrap import IMPORT_JOBS, IMPORT_JOBS_LOCK
    with IMPORT_JOBS_LOCK:
        IMPORT_JOBS.pop(str(job_id or ''), None)

def cleanup_import_jobs() -> None:
    from .bootstrap import IMPORT_JOBS, IMPORT_JOBS_LOCK, IMPORT_JOB_HARD_TTL_SECONDS, IMPORT_JOB_TTL_SECONDS
    now = time.time()
    with IMPORT_JOBS_LOCK:
        for job_id, job in list(IMPORT_JOBS.items()):
            age = now - float(job.get('updated_at') or 0)
            if job.get('done'):
                if age > IMPORT_JOB_TTL_SECONDS:
                    IMPORT_JOBS.pop(job_id, None)
            elif age > IMPORT_JOB_HARD_TTL_SECONDS:
                # Popping a running job freed its slot while the worker thread
                # possibly kept going, and every later update vanished without
                # a trace. Marking it failed frees the slot, keeps the record
                # visible, and lets a zombie worker write into a closed job.
                job.update({'done': True, 'ok': False, 'status': 'error', 'updated_at': now, 'error': _('The import stopped reporting progress and was marked as failed.')})

def update_import_job(job_id: str, **fields) -> None:
    from .bootstrap import IMPORT_JOBS, IMPORT_JOBS_LOCK
    with IMPORT_JOBS_LOCK:
        job = IMPORT_JOBS.get(job_id)
        if not job:
            return
        job.update(fields)
        job['updated_at'] = time.time()
        current = job.get('current')
        total = job.get('total')
        try:
            if total and int(total) > 0 and (current is not None):
                job['progress'] = max(0, min(100, round(int(current) / int(total) * 100)))
        except Exception:
            pass

def import_job_progress(job_id: str):

    def _progress(payload: dict) -> bool:
        from .bootstrap import IMPORT_JOBS, IMPORT_JOBS_LOCK
        phase = str(payload.get('phase') or 'working')
        message = str(payload.get('message') or _('Import running …'))
        current = payload.get('current', None)
        total = payload.get('total', None)
        detail = str(payload.get('detail') or '')
        with IMPORT_JOBS_LOCK:
            cancelled = bool(IMPORT_JOBS.get(job_id, {}).get('cancel_requested'))
        if cancelled:
            update_import_job(job_id, status='cancelling', phase='cancel', message=_('Cancelling import …'), detail=_('Temporary files are being cleaned up.'))
            return False
        update_import_job(job_id, status='running', phase=phase, message=message, current=current or 0, total=total or 0, detail=detail)
        return True
    return _progress

def cancel_import_job(job_id: str) -> dict:
    from .bootstrap import IMPORT_JOBS, IMPORT_JOBS_LOCK
    cleanup_import_jobs()
    with IMPORT_JOBS_LOCK:
        job = IMPORT_JOBS.get(job_id)
        if not job:
            return {'ok': False, 'error': _('Import task not found.')}
        if job.get('done'):
            return {'ok': True, 'job': dict(job)}
        job['cancel_requested'] = True
        job.setdefault('phase_before_cancel', job.get('phase'))
        job['status'] = 'cancelling'
        job['phase'] = 'cancel'
        job['message'] = _('Cancelling import …')
        job['updated_at'] = time.time()
        return {'ok': True, 'job': dict(job)}

def finish_import_job(job_id: str, ok: bool, result: dict | None=None, error: str='') -> None:
    fields = {'status': 'done' if ok else 'error', 'done': True, 'ok': ok, 'phase': 'done' if ok else 'error', 'message': _('Import task finished.') if ok else error or _('Import task failed.'), 'progress': 100 if ok else 0, 'current': 1 if ok else 0, 'total': 1 if ok else 0}
    if result is not None:
        fields['result'] = result
    if error:
        fields['error'] = error
    update_import_job(job_id, **fields)

def finish_import_job_cancelled(job_id: str) -> None:
    from .bootstrap import IMPORT_JOBS, IMPORT_JOBS_LOCK
    with IMPORT_JOBS_LOCK:
        current_job = dict(IMPORT_JOBS.get(job_id) or {})
    phase = str(current_job.get('phase_before_cancel') or current_job.get('phase') or '')
    current = int(current_job.get('current') or 0)
    total = int(current_job.get('total') or 0)
    if phase in {'write', 'tags', 'apply'} or (phase == 'media' and current > 0):
        detail = _('The import was fully rolled back. Project content and media match the state from before the import again; the safety backup is retained.')
    elif phase in {'backup', 'plan', 'media'}:
        detail = _('The import was stopped before any content was written. A safety backup may already have been created.')
    else:
        detail = _('The import was stopped before content was written.')
    count = f' ({current} / {total})' if total else ''
    message = _('Import was cancelled.') + count
    update_import_job(job_id, status='cancelled', done=True, ok=False, phase='cancelled', message=message, error=f'{message} {detail}', detail=detail, progress=0)

def get_import_job(job_id: str) -> dict | None:
    from .bootstrap import IMPORT_JOBS, IMPORT_JOBS_LOCK
    cleanup_import_jobs()
    with IMPORT_JOBS_LOCK:
        job = IMPORT_JOBS.get(job_id)
        return dict(job) if job else None

def run_import_preview_job(job_id: str, body_path: Path, filename: str, kind: str) -> None:
    from .bootstrap import PROJECT
    try:
        update_import_job(job_id, status='running', phase='received', message=_('File transferred. The server is now checking its contents …'))
        preview = prepare_import(PROJECT, body_path, filename, kind, progress=import_job_progress(job_id), consume_source=True)
        finish_import_job(job_id, True, {'preview': preview})
    except ImportCancelled:
        finish_import_job_cancelled(job_id)
    except Exception as exc:
        finish_import_job(job_id, False, error=str(exc))
    finally:
        try:
            Path(body_path).unlink(missing_ok=True)
        except OSError:
            pass

def run_import_apply_job(job_id: str, data: dict) -> None:
    from .bootstrap import PROJECT
    try:
        update_import_job(job_id, status='running', phase='start', message=_('Applying import …'))
        result = import_offering_links(PROJECT, apply_import, data.get('token', ''), data.get('conflict_strategy', 'skip'), data.get('conflict_map', {}), data.get('project_options', {}), progress=import_job_progress(job_id))
        # With the ids of the rows, as every answer with the settings (send_json): the interface drew its
        # rows from this one without them and named them anew.
        payload = with_row_ids({'result': result, **interface_state_payload()})
        finish_import_job(job_id, True, payload)
    except ImportCancelled:
        finish_import_job_cancelled(job_id)
    except Exception as exc:
        finish_import_job(job_id, False, error=str(exc))
