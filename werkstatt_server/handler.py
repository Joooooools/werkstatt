# SPDX-License-Identifier: AGPL-3.0-only
# Werkstatt – © 2026 Jools – https://kjojo.de
# GNU AGPL v3 with additional terms under section 7, see LICENSE
"""Loopback-only HTTP request adapter and route dispatch."""

from __future__ import annotations
from werkstatt_lib.api import (
    url_parts,
    apply_import,
    open_contained_file,
    prepare_import,
    reset_offering_links,
    ProjectStateError,
    create_export,
    create_backup,
    check_project,
    check_stability,
    check_full_run,
    write_check_report,
    read_site_config,
    strict_json_loads,
    delete_page,
    delete_post,
    get_page,
    get_post,
    localize_starter_project,
    save_page,
    save_post,
    move_links_to_address,
    list_security_files,
    read_security_report,
    today,
    set_backend_language,
    _,
    restore_existing_backup,
    cleanup_import_preview,
    consume_uploaded_tempfile,
    delete_media,
    list_media,
    render_page_preview,
    render_post_preview,
    render_design_preview,
    save_site_offering_links,
    taxonomy_offering_links,
    import_offering_links,
    custom_html_problems,
    require_entry_slug,
    restore_backup,
    structure_summary,
    build_site,
    initialize_project,
    preview_sample_localization,
    localize_sample_project,
    delete_as_asked,
    delete_preview,
    list_categories,
    list_tags,
    save_tag,
    merge_tags,
    edit_category,
    merge_categories,
    trash_menu_item,
    trash_widget_item,
    empty_trash_seen,
    list_trash, trashed_by,
    purge_trash_item,
    restore_trash_item_naming_media,
    APP_VERSION,
)


import json
import os
import sys
import traceback

from html import escape
from http.server import BaseHTTPRequestHandler
from pathlib import Path
from urllib.parse import parse_qs


class RequestBodyTimeout(Exception):
    """The client stopped sending in the middle of a request body.

    A plain TimeoutError cannot say whether reading or writing ran out of time.
    Reading is an ordinary interrupted upload and deserves 408; a timeout while
    writing means the client is gone, which is handled like a broken pipe.
    """


def _unwritable_path(exc: OSError, fallback: Path) -> Path:
    """Name the folder a permission error is really about.

    OSError reports the file it tried to create, which for an atomic write is a
    temp name the user will never see again. The folder is what they have to fix.
    """
    named = Path(getattr(exc, 'filename', '') or fallback)
    return named if named.is_dir() else named.parent


def json_text(data: Any) -> str:
    """JSON for the browser. A file name in an old encoding reaches Python as lone surrogates, which UTF-8
    cannot carry: written as \\udcfc it stays valid JSON and names the same file when the browser sends it back."""
    return json.dumps(data, ensure_ascii=False).encode('utf-8', 'backslashreplace').decode('utf-8')

class Handler(BaseHTTPRequestHandler):
    server_version = f'Werkstatt/{APP_VERSION}'
    # The timeout design below needs keep-alive; the stdlib default HTTP/1.0
    # closed after every answer. Belongs with the per-request reset in
    # parse_request and the leftover-body handling after handle_one_request.
    protocol_version = 'HTTP/1.1'

    def setup(self) -> None:
        from .bootstrap import GoneOnMacWriter
        super().setup()
        self.wfile = GoneOnMacWriter(self.wfile)

    def handle_one_request(self):
        """Short inactivity deadline for an unopened request, an absolute one for its headers (state.start_header_deadline), the long one once it runs."""
        from .state import REQUEST_HEADER_TIMEOUT_SECONDS, start_header_deadline
        if getattr(self, '_werkstatt_awaiting_first_request', True):
            try:
                self.connection.settimeout(REQUEST_HEADER_TIMEOUT_SECONDS)
            except OSError:
                pass
        if (deadline := start_header_deadline(self)) is None:
            return
        try:
            super().handle_one_request()
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            # BaseHTTPRequestHandler catches timeouts here, but not disconnects.
            self.close_connection = True
            return
        finally:
            deadline.cancel()
        self._discard_unread_request_body()

    def parse_request(self):
        from .state import REQUEST_IDLE_TIMEOUT_SECONDS, cancel_header_deadline
        parsed = super().parse_request()
        cancel_header_deadline(self)
        self._werkstatt_awaiting_first_request = False
        # The handler object lives per connection: without this reset a stale
        # cached JSON body would silently replay the previous mutation.
        self._werkstatt_json_body = None
        self._werkstatt_body_consumed = 0
        self._werkstatt_body_broken = False
        try:
            self.connection.settimeout(REQUEST_IDLE_TIMEOUT_SECONDS)
        except OSError:
            pass
        return parsed

    def _discard_unread_request_body(self) -> None:
        """Leave the connection at a request boundary before reusing it.

        With keep-alive, unread body bytes would be parsed as the next request
        line. A small leftover (a guard answering before reading) is read away
        so the client can still collect the answer; anything beyond the bound,
        and any failed transfer, closes the connection instead.
        """
        from .state import REQUEST_BODY_DISCARD_LIMIT_BYTES, discard_body_within_deadline
        if self.close_connection or getattr(self, 'headers', None) is None:
            return
        try:
            leftover = self._declared_content_length() - int(getattr(self, '_werkstatt_body_consumed', 0))
        except ValueError:
            leftover = -1
        if getattr(self, '_werkstatt_body_broken', False) or leftover > REQUEST_BODY_DISCARD_LIMIT_BYTES or leftover < 0:
            self.close_connection = True
            return
        if leftover == 0:
            return
        # Within an absolute deadline: a trickling leftover held the handler (G3-7a).
        if discard_body_within_deadline(self, leftover) != 0:
            self.close_connection = True

    def log_message(self, fmt, *args):
        """Optionally log a redacted local request summary to stderr.

        Request logging stays disabled by default. Setting
        ``WERKSTATT_HTTP_LOG=1`` logs only method, URL path and status; query
        strings, bodies and local filesystem paths are never included.
        """
        from .bootstrap import _enabled_environment_flag
        if not _enabled_environment_flag('WERKSTATT_HTTP_LOG'):
            return
        path = url_parts(getattr(self, 'path', '')).path or '/'
        status = str(args[1]) if len(args) > 1 else '-'
        print(f"Werkstatt HTTP: {getattr(self, 'command', '-')} {path[:500]} -> {status}", file=sys.stderr)

    def send_response_headers(self, status: int, content_type: str, content_length: int, *, attachment_name: str='', content_security_policy: str='', extra_headers: dict[str, str] | None=None) -> None:
        self.send_response(status)
        self.send_header('Content-Type', content_type)
        self.send_header('Content-Length', str(content_length))
        self.send_header('Cache-Control', 'no-store')
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.send_header('Referrer-Policy', 'no-referrer')
        self.send_header('X-Frame-Options', 'DENY')
        self.send_header('Cross-Origin-Resource-Policy', 'same-origin')
        self.send_header('Permissions-Policy', 'camera=(), microphone=(), geolocation=(), payment=(), usb=()')
        self.send_header('Content-Security-Policy', content_security_policy or "default-src 'self'; base-uri 'none'; object-src 'none'; frame-ancestors 'none'; form-action 'self'; connect-src 'self'; img-src 'self' data:; media-src 'self'; font-src 'self' data:; style-src 'self' 'unsafe-inline'; script-src 'self'")
        if attachment_name:
            from .static_files import content_disposition
            self.send_header('Content-Disposition', content_disposition(attachment_name))
        for name, value in (extra_headers or {}).items():
            self.send_header(str(name), str(value))
        self.end_headers()

    def send_bytes(self, data: bytes, status: int=200, content_type: str='application/octet-stream', *, attachment_name: str='', content_security_policy: str='') -> None:
        self.send_response_headers(status, content_type, len(data), attachment_name=attachment_name, content_security_policy=content_security_policy)
        self.wfile.write(data)

    def send_open_file(self, handle, content_type: str, *, attachment_name: str='', content_security_policy: str='') -> None:
        """Stream from a handle that is already open, never from a name again.

        Reopening by name after a path was checked is the whole window: between
        the answer and the open, anything in the project folder can be replaced -
        a sync client, a restore, another program - and the reply would carry
        whatever the name points at by then. Streaming the descriptor that was
        checked closes that window; the length comes from the same descriptor, so
        size and content always belong to the same file. Exactly that length is
        sent, never more: a file that grows while it is being served would
        otherwise push its extra bytes into the connection, where a keep-alive
        client reads them as the beginning of the next answer.
        """
        from .static_files import copy_exactly
        size = os.fstat(handle.fileno()).st_size
        self.send_response_headers(200, content_type, size, attachment_name=attachment_name, content_security_policy=content_security_policy)
        if not copy_exactly(handle, self.wfile, size):
            self.close_connection = True

    def send_text(self, text: str, status: int=200, content_type: str='text/plain; charset=utf-8') -> None:
        self.send_bytes(text.encode('utf-8'), status, content_type)

    def send_json(self, data: dict, status: int=200) -> None:
        from .state import with_row_ids
        self.send_text(json_text(with_row_ids(data)), status, 'application/json; charset=utf-8')

    def send_redirect(self, location: str, status: int=301) -> None:
        """Local redirect, e.g. from /site/suche to /site/suche/.

        Without the trailing slash, all relative asset paths of the served page
        (../assets/…) would resolve one level too high and the page would appear
        without CSS. Real web servers redirect directory URLs the same way; the local
        preview thus behaves identically.
        """
        self.send_response(status)
        self.send_header('Location', location)
        self.send_header('Content-Length', '0')
        self.send_header('Cache-Control', 'no-store')
        self.end_headers()

    def _declared_content_length(self) -> int:
        if self.headers.get_all('Transfer-Encoding'):
            raise ValueError(_('Transfer-Encoding is not supported; please use Content-Length.'))
        values = self.headers.get_all('Content-Length') or []
        if len(values) > 1:
            raise ValueError(_('Invalid Content-Length.'))
        raw = (values[0] if values else '0').strip()
        try:
            length = int(raw)
        except (TypeError, ValueError) as exc:
            raise ValueError(_('Invalid Content-Length.')) from exc
        if length < 0:
            raise ValueError(_('Invalid Content-Length.'))
        return length

    def _body_limit_for(self, path: str) -> int:
        from .bootstrap import BINARY_POST_ENDPOINTS, CONTENT_JSON_POST_ENDPOINTS, JSON_POST_ENDPOINTS, MAX_ARCHIVE_BODY_BYTES, MAX_CONTENT_JSON_BODY_BYTES, MAX_JSON_BODY_BYTES, MAX_UPLOAD_BODY_BYTES
        if path in CONTENT_JSON_POST_ENDPOINTS:
            return MAX_CONTENT_JSON_BODY_BYTES
        if path in JSON_POST_ENDPOINTS:
            return MAX_JSON_BODY_BYTES
        if path == '/api/upload':
            return MAX_UPLOAD_BODY_BYTES
        if path in BINARY_POST_ENDPOINTS:
            return MAX_ARCHIVE_BODY_BYTES
        return MAX_JSON_BODY_BYTES

    def read_body(self, max_bytes: int | None=None) -> bytes:
        from .bootstrap import MAX_ARCHIVE_BODY_BYTES
        length = self._declared_content_length()
        limit = MAX_ARCHIVE_BODY_BYTES if max_bytes is None else int(max_bytes)
        if length > limit:
            raise OverflowError(_('Request is too large. Maximum allowed: {mb} MB.').format(mb=limit // (1024 * 1024)))
        if not length:
            return b''
        try:
            body = self.rfile.read(length)
        except TimeoutError as exc:
            self._werkstatt_body_broken = True
            raise RequestBodyTimeout() from exc
        if len(body) != length:
            self._werkstatt_body_broken = True
            raise ValueError(_('The transfer ended prematurely.'))
        self._werkstatt_body_consumed = int(getattr(self, '_werkstatt_body_consumed', 0)) + length
        return body

    def read_body_to_tempfile(self, max_bytes: int) -> Path:
        """Read the request body in chunks into a temp file in the project folder.

        Large transfers (media uploads, backups, import archives up to 512 MB) are
        thereby never held fully in RAM but written to disk in 1 MB chunks. The temp
        file lives in the project so the backend can afterwards move it atomically to
        its destination.
        The caller is responsible for cleanup (unlink in finally); after a successful
        move this is a no-op.
        """
        from .runtime import open_upload_staging_file
        length = self._declared_content_length()
        limit = int(max_bytes)
        if length > limit:
            raise OverflowError(_('Request is too large. Maximum allowed: {mb} MB.').format(mb=limit // (1024 * 1024)))
        fd, tmp_path = open_upload_staging_file()
        try:
            with os.fdopen(fd, 'wb') as fh:
                remaining = length
                while remaining > 0:
                    chunk = self.rfile.read(min(1024 * 1024, remaining))
                    if not chunk:
                        raise ValueError(_('The transfer ended prematurely.'))
                    fh.write(chunk)
                    remaining -= len(chunk)
                fh.flush()
                os.fsync(fh.fileno())
        except TimeoutError as exc:
            tmp_path.unlink(missing_ok=True)
            self._werkstatt_body_broken = True
            raise RequestBodyTimeout() from exc
        except BaseException:
            tmp_path.unlink(missing_ok=True)
            self._werkstatt_body_broken = True
            raise
        self._werkstatt_body_consumed = int(getattr(self, '_werkstatt_body_consumed', 0)) + length
        return tmp_path

    def read_json(self) -> dict:
        cached = getattr(self, '_werkstatt_json_body', None)
        if cached is not None:
            return cached
        raw = self.read_body(self._body_limit_for(url_parts(self.path).path))
        if not raw:
            data: dict = {}
        else:
            try:
                parsed = strict_json_loads(raw.decode('utf-8'))
            except (UnicodeDecodeError, json.JSONDecodeError, ValueError, RecursionError) as exc:
                raise ValueError(_('Invalid JSON.')) from exc
            if not isinstance(parsed, dict):
                raise ValueError(_('JSON requests must contain an object.'))
            data = parsed
        self._werkstatt_json_body = data
        return data

    def _content_type_main(self) -> str:
        values = self.headers.get_all('Content-Type') or []
        if len(values) > 1:
            return '<multiple>'
        return ((values[0] if values else '').split(';', 1)[0] or '').strip().lower()

    def _request_host_ok(self) -> bool:
        from .bootstrap import HOST, LOCAL_HOSTNAMES
        values = self.headers.get_all('Host') or []
        if len(values) > 1:
            return False
        host_header = (values[0] if values else '').strip()
        if not host_header:
            # HTTP/1.1 requires the header, so a request without one comes from
            # something that is not a browser talking to this instance. Only
            # HTTP/1.0 may legitimately omit it.
            return self.request_version == 'HTTP/1.0'
        try:
            parsed = url_parts('//' + host_header)
            host = (parsed.hostname or '').lower()
            port = parsed.port or self.server.server_port
        except Exception:
            return False
        allowed = set(LOCAL_HOSTNAMES)
        if HOST not in {'0.0.0.0', '::'}:
            allowed.add(HOST.lower())
        return host in allowed and int(port) == int(self.server.server_port)

    def _origin_ok(self) -> bool:
        from .bootstrap import HOST, LOCAL_HOSTNAMES
        values = self.headers.get_all('Origin') or []
        if len(values) > 1:
            return False
        origin = (values[0] if values else '').strip()
        if not origin:
            return True
        if origin == 'null':
            return False
        try:
            parsed = url_parts(origin)
            host = (parsed.hostname or '').lower()
            port = parsed.port or (443 if parsed.scheme == 'https' else 80)
        except Exception:
            return False
        allowed = set(LOCAL_HOSTNAMES)
        if HOST not in {'0.0.0.0', '::'}:
            allowed.add(HOST.lower())
        return parsed.scheme in {'http', 'https'} and host in allowed and int(port) == int(self.server.server_port)

    def _session_ok(self) -> bool:
        """Does this request come from the browser Werkstatt handed the key to?

        Loopback says nothing about who is calling: any process, and on a shared
        computer any other user account, can reach this port. The cookie answers
        this for the interface page and the media files only (W-01).
        """
        from .bootstrap import session_cookie_ok
        return session_cookie_ok(self.headers.get('Cookie') or '', self.server.server_port)

    def _session_key_ok(self) -> bool:
        """Does this API request carry the key of this session in its header?"""
        from .bootstrap import SESSION_KEY_HEADER, session_key_ok
        return session_key_ok(self.headers.get(SESSION_KEY_HEADER) or '')

    def send_session_cookie(self) -> None:
        """Open the session from the start address and drop the key from the URL.

        The key goes on in the fragment, which the browser sends to no server."""
        from .bootstrap import SESSION_COOKIE_VALUE, SESSION_TOKEN, session_cookie_name
        self.send_response(303)
        self.send_header('Location', f'/#werkstatt-key={SESSION_TOKEN}')
        self.send_header('Set-Cookie', f'{session_cookie_name(self.server.server_port)}={SESSION_COOKIE_VALUE}; Path=/; HttpOnly; SameSite=Strict')
        self.send_header('Content-Length', '0')
        self.send_header('Cache-Control', 'no-store')
        self.end_headers()

    def send_session_notice(self) -> None:
        """Explain how to open Werkstatt instead of showing an interface that cannot work."""
        from .bootstrap import get_backend_language
        title = _('Werkstatt cannot open this session.')
        advice = _('Open Werkstatt using the address shown in the Werkstatt window. That address carries the key for this session, so nobody else on this computer can use the interface.')
        page = f'<!doctype html><html lang="{escape(get_backend_language())}"><head><meta charset="utf-8"><title>{escape(title)}</title></head><body><h1>{escape(title)}</h1><p>{escape(advice)}</p></body></html>'
        self.send_bytes(page.encode('utf-8'), 403, 'text/html; charset=utf-8')

    def guard_post_request(self, path: str) -> bool:
        from .bootstrap import BINARY_POST_ENDPOINTS, JSON_POST_ENDPOINTS
        if not path.startswith('/api/'):
            self.send_json({'ok': False, 'error': _('Not found.')}, 404)
            return False
        if not self._request_host_ok():
            self.send_json({'ok': False, 'error': _('Host not allowed.')}, 403)
            return False
        if not self._origin_ok():
            self.send_json({'ok': False, 'error': _('Origin not allowed.')}, 403)
            return False
        if not self._session_key_ok():
            self.send_json({'ok': False, 'error': _('This Werkstatt session is not valid. Open Werkstatt again using the address from the Werkstatt window.')}, 403)
            return False
        try:
            length = self._declared_content_length()
        except ValueError as exc:
            self.send_error_json(str(exc), 400)
            return False
        limit = self._body_limit_for(path)
        if length > limit:
            self.send_error_json(self._too_large_message(path, limit), 413)
            return False
        ctype = self._content_type_main()
        if path in JSON_POST_ENDPOINTS:
            if ctype != 'application/json':
                self.send_json({'ok': False, 'error': _('Content-Type application/json required.')}, 415)
                return False
            try:
                self.read_json()
            except OverflowError as exc:
                self.send_error_json(str(exc), 413)
                return False
            except ValueError as exc:
                self.send_error_json(str(exc), 400)
                return False
        elif path in BINARY_POST_ENDPOINTS:
            allowed = self._allowed_binary_content_types(path)
            if ctype not in allowed:
                self.send_json({'ok': False, 'error': _('Content-Type not allowed for this file transfer.')}, 415)
                return False
        return True

    def _allowed_binary_content_types(self, path: str) -> set[str]:
        """Content types this endpoint can actually parse.

        A WordPress import reads XML and a Ghost import reads JSON, but a
        restore only ever reads a ZIP. One shared set let a document arrive at
        an endpoint that cannot read it, and the failure then looked like a
        damaged file rather than an unsupported transfer.
        """
        from .bootstrap import IMPORT_KIND_CONTENT_TYPES, UPLOAD_CONTENT_TYPES, ZIP_CONTENT_TYPES
        if path == '/api/upload':
            return UPLOAD_CONTENT_TYPES
        kind = parse_qs(url_parts(self.path).query).get('kind', [''])[0]
        return IMPORT_KIND_CONTENT_TYPES.get(kind, ZIP_CONTENT_TYPES)

    def _too_large_message(self, path: str, limit: int) -> str:
        """Say what to do, not only that it did not fit.

        A backup larger than one transfer is not a dead end: Werkstatt writes
        its own backups into the backups folder and restores them from there
        without any upload at all. Naming that route turns a refusal into an
        instruction.
        """
        from .bootstrap import BINARY_POST_ENDPOINTS
        megabytes = limit // (1024 * 1024)
        if path == '/api/restore-backup':
            return _('This backup is too large for a direct upload (maximum {mb} MB). Put the ZIP file into the "backups" folder in the project; it then appears in the list of backups, choose "Restore" there.').format(mb=megabytes)
        if path in BINARY_POST_ENDPOINTS:
            return _('This file is too large for a direct transfer. Maximum allowed: {mb} MB.').format(mb=megabytes)
        return _('Request is too large. Maximum allowed: {mb} MB.').format(mb=megabytes)

    def safe_send_json(self, data: dict, status: int=200) -> None:
        """Answer even when the client has already hung up.

        send_json() raising inside an except block was not caught by the
        sibling handler for connection errors, so a cancelled upload ended in a
        full traceback about a broken pipe. Answers written from an except
        block go through here; an unexpected server fault still gets its
        traceback, only the dead socket no longer produces one.
        """
        try:
            self.send_json(data, status)
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError, TimeoutError):
            self.close_connection = True

    def send_error_json(self, error: str, status: int) -> None:
        self.safe_send_json({'ok': False, 'error': error}, status)

    def send_method_not_allowed(self, *, head_only: bool=False) -> None:
        payload = json.dumps({'ok': False, 'error': _('Method not allowed.')}, ensure_ascii=False).encode('utf-8')
        self.send_response_headers(405, 'application/json; charset=utf-8', 0 if head_only else len(payload), extra_headers={'Allow': 'GET, POST'})
        if not head_only:
            self.wfile.write(payload)

    def do_HEAD(self):
        self.send_method_not_allowed(head_only=True)

    def do_OPTIONS(self):
        self.send_method_not_allowed()

    def do_PUT(self):
        self.send_method_not_allowed()

    def do_DELETE(self):
        self.send_method_not_allowed()

    def do_PATCH(self):
        self.send_method_not_allowed()

    def do_TRACE(self):
        self.send_method_not_allowed()

    def do_CONNECT(self):
        self.send_method_not_allowed()

    def do_GET(self):
        from .bootstrap import PROJECT, refresh_backend_language, session_key_ok, unexpected_error_answer
        from .runtime import public_runtime_info, runtime_info
        from .state import about_info, get_import_job, interface_state_payload, page_summaries, post_summaries, state_payload
        try:
            refresh_backend_language()
            parsed = url_parts(self.path)
            path = parsed.path
            if not self._request_host_ok():
                return self.send_json({'ok': False, 'error': _('Host not allowed.')}, 403)
            if path.startswith('/api/') and (not self._origin_ok()):
                return self.send_json({'ok': False, 'error': _('Origin not allowed.')}, 403)
            if path == '/':
                token = parse_qs(parsed.query).get('token', [''])[0]
                if token:
                    if not session_key_ok(token):
                        return self.send_session_notice()
                    return self.send_session_cookie()
                if not self._session_ok():
                    return self.send_session_notice()
                return self.serve_file_from(PROJECT / 'werkstatt-ui', 'index.html')
            # The health answer stays open: a second start uses it to find this
            # instance before it can know any key.
            if path.startswith('/api/') and path != '/api/health' and (not self._session_key_ok()):
                return self.send_json({'ok': False, 'error': _('This Werkstatt session is not valid. Open Werkstatt again using the address from the Werkstatt window.')}, 403)
            if path.startswith('/werkstatt/') or path.startswith('/studio/'):
                rel = path.removeprefix('/werkstatt/') if path.startswith('/werkstatt/') else path.removeprefix('/studio/')
                return self.serve_file_from(PROJECT / 'werkstatt-ui', rel)
            if path.startswith(('/images/', '/downloads/')) and (not self._session_ok()):
                return self.send_session_notice()
            if path.startswith('/images/'):
                rel = path.removeprefix('/images/')
                return self.serve_file_from(PROJECT / 'static' / 'images', rel, allowed_suffixes={'.jpg', '.jpeg', '.png', '.gif', '.webp', '.avif', '.svg'})
            if path.startswith('/downloads/'):
                rel = path.removeprefix('/downloads/')
                return self.serve_file_from(PROJECT / 'static' / 'downloads', rel, force_download=True)
            if path == '/api/health':
                return self.send_json(public_runtime_info(self.server.server_port))
            if path == '/api/import-job':
                job_id = parse_qs(parsed.query).get('id', [''])[0]
                job = get_import_job(job_id)
                if not job:
                    return self.send_json({'ok': False, 'error': _('Import task not found.')}, 404)
                return self.send_json({'ok': True, 'job': job})
            if path == '/api/state':
                # One consistent snapshot, not a second copy of the same reads:
                # rebuilding it here is what let the answer mix two moments, and
                # the themes are part of that window rather than read after it.
                return self.send_json({'ok': True, **interface_state_payload(), 'today': today(), 'port': self.server.server_port, 'version': APP_VERSION, 'project_path': str(PROJECT), 'startup': runtime_info(self.server.server_port), 'about': about_info()})
            if path == '/api/post':
                slug = parse_qs(parsed.query).get('slug', [''])[0]
                post = get_post(PROJECT, slug)
                if not post:
                    return self.send_json({'ok': False, 'error': _('Post not found.')}, 404)
                post = dict(post)
                post.pop('sort_date', None)
                return self.send_json({'ok': True, 'post': post})
            if path == '/api/page':
                slug = parse_qs(parsed.query).get('slug', [''])[0]
                page = get_page(PROJECT, slug)
                if not page:
                    return self.send_json({'ok': False, 'error': _('Page not found.')}, 404)
                return self.send_json({'ok': True, 'page': page})
            if path == '/site':
                query = '?' + parsed.query if parsed.query else ''
                return self.send_redirect('/site/' + query)
            if path == '/site/':
                return self.serve_file_from(PROJECT / 'public', 'index.html', public_site=True)
            if path.startswith('/site/'):
                rel = path.removeprefix('/site/') or 'index.html'
                if rel.endswith('/'):
                    rel += 'index.html'
                elif '.' not in rel.split('/')[-1]:
                    query = '?' + parsed.query if parsed.query else ''
                    return self.send_redirect(path + '/' + query)
                return self.send_not_found(True) if rel == '404.html' else self.serve_file_from(PROJECT / 'public', rel, public_site=True)
            return self.send_json({'ok': False, 'error': _('Not found.')}, 404)
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError, TimeoutError):
            self.close_connection = True
            return
        except ValueError as exc:
            # A refusal with a reason, like a slug in two files (N3B-02).
            return self.send_error_json(str(exc), 400)
        except Exception as exc:
            traceback.print_exc()
            return self.send_error_json(*unexpected_error_answer(exc, _('Internal server error.')))

    def do_POST(self):
        from .bootstrap import HOST, MAX_ARCHIVE_BODY_BYTES, MAX_UPLOAD_BODY_BYTES, PROJECT, _localized_thread, refresh_backend_language, unexpected_error_answer
        from .runtime import folder_opened, site_opened
        from .state import ImportJobLimitError, _consistent_settings_snapshot, cancel_import_job, forget_import_job, get_import_job, new_import_job, page_summaries, post_summaries, request_server_shutdown, run_import_apply_job, run_import_preview_job, interface_state_payload, safe_index, state_payload, update_import_job
        try:
            refresh_backend_language()
            parsed = url_parts(self.path)
            path = parsed.path
            if not self.guard_post_request(path):
                return
            if path == '/api/save-post':
                post = save_post(PROJECT, self.read_json())
                post.pop('sort_date', None)
                return self.send_json({'ok': True, 'post': post, 'tags': list_tags(PROJECT), 'posts': post_summaries(), 'site': read_site_config(PROJECT)})
            if path == '/api/delete-post':
                ok, made = trashed_by(PROJECT, delete_post, require_entry_slug(self.read_json().get('slug'), 'posts'))
                payload = {'ok': ok, 'posts': post_summaries(), 'trash': list_trash(PROJECT), 'trashed': made}
                if not ok:
                    payload['error'] = _('Post not found.')
                    return self.send_json(payload, 404)
                return self.send_json(payload)
            if path == '/api/save-page':
                page = save_page(PROJECT, self.read_json())
                return self.send_json({'ok': True, 'page': page, 'pages': page_summaries(), 'site': read_site_config(PROJECT)})
            if path == '/api/move-links':
                data = self.read_json()
                return self.send_json({'ok': True, 'moved': move_links_to_address(PROJECT, data.get('old'), data.get('new'), data.get('pairs'), data.get('relative'), data.get('skip'), data.get('site', True), data.get('draft')), 'posts': post_summaries(), 'pages': page_summaries(), 'site': read_site_config(PROJECT)})
            if path == '/api/delete-page':
                ok, made = trashed_by(PROJECT, delete_page, require_entry_slug(self.read_json().get('slug'), 'pages'))
                payload = {'ok': ok, 'pages': page_summaries(), 'trash': list_trash(PROJECT), 'trashed': made}
                if not ok:
                    payload['error'] = _('Page not found.')
                    return self.send_json(payload, 404)
                return self.send_json(payload)
            if path == '/api/trash':
                return self.send_json({'ok': True, 'trash': list_trash(PROJECT)})
            if path == '/api/restore-trash':
                data = self.read_json()
                # A post or page also names its files still in the trash (W109-05).
                item = restore_trash_item_naming_media(PROJECT, data.get('kind', ''), data.get('trash_file', ''))
                item.pop('sort_date', None)
                return self.send_json({'ok': True, 'item': item, 'site': read_site_config(PROJECT), 'tags': list_tags(PROJECT), 'categories': list_categories(PROJECT), 'media': list_media(PROJECT), 'posts': post_summaries(), 'pages': page_summaries(), 'trash': list_trash(PROJECT)})
            if path == '/api/purge-trash':
                data = self.read_json()
                ok = purge_trash_item(PROJECT, data.get('kind', ''), data.get('trash_file', ''))
                return self.send_json({'ok': ok, 'trash': list_trash(PROJECT)})
            if path == '/api/empty-trash':
                data = self.read_json()
                done = empty_trash_seen(PROJECT, data.get('kind', 'all'), data.get('seen'))
                return self.send_json({'ok': True, **(done or {'count': 0, 'purged': []}), 'refused': done is None, 'trash': list_trash(PROJECT)})
            if path == '/api/setup-project':
                data = self.read_json()
                result = initialize_project(PROJECT, data.get('language', 'en'), data.get('profile', 'empty'))
                set_backend_language(result.get('language'))
                return self.send_json({'ok': True, 'initialized': bool(result.get('initialized')), 'profile': result.get('profile'), 'language': result.get('language'), **state_payload()})
            if path == '/api/sample-localization':
                data = self.read_json()
                target = data.get('language', 'en')
                if data.get('apply') is True:
                    result = localize_sample_project(PROJECT, target)
                    metadata = {key: value for key, value in result.items() if key not in {'site', 'posts', 'pages', 'tags_data', 'categories', 'structure'}}
                    return self.send_json({'ok': True, **metadata, **state_payload()})
                return self.send_json({'ok': True, **preview_sample_localization(PROJECT, target)})
            if path == '/api/localize-starter':
                data = self.read_json()
                result = localize_starter_project(PROJECT, data.get('language', 'en'))
                return self.send_json({'ok': True, **result, 'site': read_site_config(PROJECT), 'structure': structure_summary(read_site_config(PROJECT)), 'posts': post_summaries(), 'pages': page_summaries(), 'tags': list_tags(PROJECT), 'categories': list_categories(PROJECT), 'media': list_media(PROJECT)})
            if path == '/api/save-site':
                data = self.read_json()
                try:
                    moved = save_site_offering_links(PROJECT, data)
                finally:
                    refresh_backend_language()
                config, css = _consistent_settings_snapshot()
                return self.send_json({'ok': True, 'site': config, 'structure': structure_summary(config), 'custom_css': css, 'custom_html_warnings': custom_html_problems(config), 'moved_links': moved})
            if path == '/api/save-tag':
                tags, moved = taxonomy_offering_links(PROJECT, save_tag, self.read_json())
                return self.send_json({'ok': True, 'tags': tags, 'categories': list_categories(PROJECT), 'posts': post_summaries(), 'site': read_site_config(PROJECT), 'moved_links': moved})
            if path == '/api/build':
                result = build_site(PROJECT)
                return self.send_json({'ok': True, 'result': result})
            if path == '/api/project-check':
                result = check_project(PROJECT)
                result = write_check_report(PROJECT, 'project_check', result)
                return self.send_json({'ok': True, 'check': result, 'safety': list_security_files(PROJECT)})
            if path == '/api/stability-check':
                result = check_stability(PROJECT)
                result = write_check_report(PROJECT, 'stability_check', result)
                return self.send_json({'ok': True, 'stability': result, 'safety': list_security_files(PROJECT)})
            if path == '/api/full-run-check':
                result = check_full_run(PROJECT)
                result = write_check_report(PROJECT, 'full_run', result)
                return self.send_json({'ok': True, 'full_run': result, 'safety': list_security_files(PROJECT)})
            if path == '/api/design-preview':
                data = self.read_json()
                rendered = render_design_preview(PROJECT, data.get('config') if isinstance(data, dict) else {}, data.get('custom_css') if isinstance(data, dict) else None)
                return self.send_json({'ok': True, 'html': rendered})
            if path == '/api/preview':
                data = self.read_json()
                render = render_page_preview if data.get('type') == 'page' else render_post_preview
                return self.send_json({'ok': True, 'html': render(PROJECT, read_site_config(PROJECT), data)})
            if path == '/api/upload':
                qs = parse_qs(parsed.query)
                kind = qs.get('kind', ['image'])[0]
                filename = qs.get('filename', ['datei'])[0]
                body_path = self.read_body_to_tempfile(MAX_UPLOAD_BODY_BYTES)
                try:
                    url = consume_uploaded_tempfile(PROJECT, kind, filename, body_path)
                finally:
                    body_path.unlink(missing_ok=True)
                return self.send_json({'ok': True, 'url': url})
            if path == '/api/media':
                return self.send_json({'ok': True, 'media': list_media(PROJECT)})
            if path == '/api/delete-media':
                data = self.read_json()
                # Only a JSON true forces it: the string "false" counted as true and moved a used file (WS-03).
                result = delete_media(PROJECT, data.get('url', ''), data.get('force') is True)
                return self.send_json({'ok': True, **result, 'trash': list_trash(PROJECT)})
            if path in ('/api/delete-tags', '/api/delete-categories', '/api/delete-preview'):  # for good, all in one step or none (24.11.2026)
                data = self.read_json()
                keys = data.get('keys') if isinstance(data.get('keys'), list) else []
                if path == '/api/delete-preview':
                    return self.send_json({'ok': True, **delete_preview(PROJECT, 'tag' if data.get('kind') == 'tag' else 'category', keys, data.get('names'))})
                outdated = delete_as_asked(PROJECT, 'tag' if path == '/api/delete-tags' else 'category', keys, str(data.get('stamp') or '') or None)
                if outdated is not None:  # changed since the question (AP-123): nothing went, the new question comes back
                    return self.send_json({'ok': True, 'outdated': outdated})
                return self.send_json({'ok': True, 'tags': list_tags(PROJECT), 'categories': list_categories(PROJECT), 'posts': post_summaries(), 'trash': list_trash(PROJECT), 'site': read_site_config(PROJECT)})
            if path == '/api/merge-tags':
                data = self.read_json()
                tags, moved = taxonomy_offering_links(PROJECT, merge_tags, data.get('source_slugs') or [], data.get('target_name', ''), data.get('target_slug', ''), data.get('source_names'))
                return self.send_json({'ok': True, 'tags': tags, 'categories': list_categories(PROJECT), 'posts': post_summaries(), 'trash': list_trash(PROJECT), 'site': read_site_config(PROJECT), 'moved_links': moved})
            if path == '/api/rename-category':
                data = self.read_json()
                categories, moved = taxonomy_offering_links(PROJECT, edit_category, data.get('old_name', ''), data.get('new_name', ''), data.get('sort'), data.get('description'), data.get('hide_home'), data.get('hide_feed'))
                return self.send_json({'ok': True, 'categories': categories, 'posts': post_summaries(), 'trash': list_trash(PROJECT), 'site': read_site_config(PROJECT), 'moved_links': moved})
            if path == '/api/merge-categories':
                data = self.read_json()
                categories, moved = taxonomy_offering_links(PROJECT, merge_categories, data.get('names') or [], data.get('target_name', ''))
                return self.send_json({'ok': True, 'categories': categories, 'posts': post_summaries(), 'trash': list_trash(PROJECT), 'site': read_site_config(PROJECT), 'moved_links': moved})
            if path == '/api/trash-menu-item':
                data = self.read_json()
                trash_menu_item(PROJECT, data.get('menu_key', 'header'), safe_index(data.get('index', 0)), data.get('item', {}))
                return self.send_json({'ok': True, 'site': read_site_config(PROJECT), 'trash': list_trash(PROJECT)})
            if path == '/api/trash-widget':
                data = self.read_json()
                trash_widget_item(PROJECT, safe_index(data.get('index', 0)), data.get('item', {}))
                return self.send_json({'ok': True, 'site': read_site_config(PROJECT), 'trash': list_trash(PROJECT)})
            if path == '/api/safety':
                return self.send_json({'ok': True, 'safety': list_security_files(PROJECT)})
            if path == '/api/create-backup':
                result = create_backup(PROJECT, 'manual')
                return self.send_json({'ok': True, 'result': result, 'safety': list_security_files(PROJECT)})
            if path == '/api/create-export':
                data = self.read_json()
                result = create_export(PROJECT, data.get('kind', 'project'))
                return self.send_json({'ok': True, 'result': result, 'safety': list_security_files(PROJECT)})
            if path == '/api/report-detail':
                data = self.read_json()
                detail = read_security_report(PROJECT, data.get('name', ''))
                return self.send_json({'ok': True, 'detail': detail})
            if path == '/api/restore-backup':
                qs = parse_qs(parsed.query)
                filename = qs.get('filename', ['backup.zip'])[0]
                body_path = self.read_body_to_tempfile(MAX_ARCHIVE_BODY_BYTES)
                try:
                    result = restore_backup(PROJECT, body_path, filename)
                finally:
                    body_path.unlink(missing_ok=True)
                return self.send_restore_result(result)
            if path == '/api/restore-existing-backup':
                data = self.read_json()
                result = restore_existing_backup(PROJECT, data.get('name') or data.get('filename') or '')
                return self.send_restore_result(result)
            if path == '/api/import-preview-job':
                qs = parse_qs(parsed.query)
                kind = qs.get('kind', ['posts'])[0]
                filename = qs.get('filename', ['import.zip'])[0]
                # The slot is taken before the transfer, not after it. Reading
                # first meant a refused import had already written up to 512 MB
                # into the project and synced it to disk before saying no.
                try:
                    job_id = new_import_job(kind, _('Import preview: {name}').format(name=filename))
                except ImportJobLimitError as exc:
                    self.close_connection = True
                    return self.send_error_json(str(exc), 429)
                body_path = None
                try:
                    update_import_job(job_id, status='running', phase='receiving', message=_('Receiving import file …'), file_name=filename)
                    body_path = self.read_body_to_tempfile(MAX_ARCHIVE_BODY_BYTES)
                    update_import_job(job_id, file_size=body_path.stat().st_size)
                    _localized_thread(run_import_preview_job, job_id, body_path, filename, kind).start()
                except BaseException:
                    # The worker owns the transferred file and the slot once it
                    # runs. If it never started - a failed transfer, or an
                    # operating system that refuses another thread - nobody
                    # would ever hand either back, and three such failures would
                    # block every further import.
                    forget_import_job(job_id)
                    if body_path is not None:
                        body_path.unlink(missing_ok=True)
                    raise
                return self.send_json({'ok': True, 'job_id': job_id, 'job': get_import_job(job_id)})
            if path == '/api/import-apply-job':
                data = self.read_json()
                try:
                    job_id = new_import_job('apply', _('Apply import'))
                except ImportJobLimitError as exc:
                    return self.send_error_json(str(exc), 429)
                try:
                    _localized_thread(run_import_apply_job, job_id, data).start()
                except BaseException:
                    forget_import_job(job_id)
                    raise
                return self.send_json({'ok': True, 'job_id': job_id, 'job': get_import_job(job_id)})
            if path == '/api/import-cancel-job':
                data = self.read_json()
                result = cancel_import_job(str(data.get('id') or ''))
                return self.send_json(result, 200 if result.get('ok') else 404)
            if path == '/api/import-preview':
                qs = parse_qs(parsed.query)
                kind = qs.get('kind', ['posts'])[0]
                filename = qs.get('filename', ['import.zip'])[0]
                body_path = self.read_body_to_tempfile(MAX_ARCHIVE_BODY_BYTES)
                try:
                    preview = prepare_import(PROJECT, body_path, filename, kind, consume_source=True)
                finally:
                    body_path.unlink(missing_ok=True)
                return self.send_json({'ok': True, 'preview': preview})
            if path == '/api/import-apply':
                data = self.read_json()
                result = import_offering_links(PROJECT, apply_import, data.get('token', ''), data.get('conflict_strategy', 'skip'), data.get('conflict_map', {}), data.get('project_options', {}))
                return self.send_json({'ok': True, 'result': result, **interface_state_payload()})
            if path == '/api/import-discard':
                data = self.read_json()
                removed = cleanup_import_preview(PROJECT, data.get('token', ''))
                if not removed:
                    return self.send_json({'ok': False, 'removed': False, 'error': _('Import preview not found.'), 'safety': list_security_files(PROJECT)}, 404)
                return self.send_json({'ok': True, 'removed': True, 'safety': list_security_files(PROJECT)})
            if path == '/api/open-backups':
                backups = PROJECT / 'backups'
                backups.mkdir(exist_ok=True)
                return self.send_json(folder_opened(backups))
            if path == '/api/open-exports':
                exports = PROJECT / 'exports'
                exports.mkdir(exist_ok=True)
                return self.send_json(folder_opened(exports))
            if path == '/api/reset':
                data = self.read_json()
                result = reset_offering_links(PROJECT, data.get('mode', ''))
                return self.send_json({'ok': True, **result, **interface_state_payload()})
            if path == '/api/open-public':
                public = PROJECT / 'public'
                public.mkdir(exist_ok=True)
                return self.send_json(folder_opened(public))
            if path == '/api/open-site':
                return self.send_json(site_opened(f'http://{HOST}:{self.server.server_port}/site/'))
            if path == '/api/shutdown':
                try:
                    self.send_json({'ok': True, 'shutdown': 'requested'})
                    self.wfile.flush()
                finally:
                    request_server_shutdown(self.server, 'Interface')
                return
            return self.send_json({'ok': False, 'error': _('Not found.')}, 404)
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError, TimeoutError):
            self.close_connection = True
            return
        except RequestBodyTimeout:
            # An upload the user paused or a connection that went quiet: expected
            # local behaviour, not a server fault, so it gets 408 and no traceback.
            self.close_connection = True
            return self.send_error_json(_('The request was stopped because no more data arrived.'), 408)
        except OverflowError as exc:
            return self.send_error_json(str(exc), 413)
        except ValueError as exc:
            return self.send_error_json(str(exc), 400)
        except ProjectStateError as exc:
            print(str(exc))
            return self.send_error_json(str(exc), 400)
        except PermissionError as exc:
            # An expected local condition with an obvious remedy, worded as at startup.
            return self.send_error_json(_('Project path is not writable: {path}').format(path=_unwritable_path(exc, PROJECT)), 403)
        except Exception as exc:
            traceback.print_exc()
            return self.send_error_json(*unexpected_error_answer(exc, _('Internal server error.')))

    def send_restore_result(self, result: dict):
        """Answer a finished restore, even when the project is blocked afterwards.

        Reading the project back runs recovery again, and a restore that had to
        leave a workspace behind deliberately blocks exactly there. Letting that
        replace the answer would report a bare failure for an operation that in
        fact committed, and would discard the restore report - which holds the
        only description of what is left over and how to clear it. So the result
        is sent either way; the next operation is where the block belongs.
        """
        from .state import interface_state_payload
        try:
            state = interface_state_payload()
        except ProjectStateError as exc:
            print(str(exc))
            return self.safe_send_json({'ok': True, 'result': result, 'blocked': str(exc)})
        return self.send_json({'ok': True, 'result': result, **state})

    def send_not_found(self, public_site: bool) -> None:
        """A missing file; under /site/ the website's own 404 page (B-4), also when that page itself is asked for (FT-8)."""
        from .bootstrap import PROJECT
        from .static_files import local_not_found_page
        page = local_not_found_page(PROJECT) if public_site else None
        if page is None:
            return self.send_json({'ok': False, 'error': _('File not found.')}, 404)
        return self.send_bytes(page[0], 404, 'text/html; charset=utf-8', content_security_policy=page[1])

    def serve_file_from(self, base: Path, rel: str, *, allowed_suffixes: set[str] | None=None, force_download: bool=False, public_site: bool=False):
        from .bootstrap import PROJECT
        from .static_files import content_type_and_policy, safe_relative_path
        base_argument = base
        base = base.resolve()
        try:
            safe_rel = safe_relative_path(rel)
        except ValueError as exc:
            return self.send_error_json(str(exc), 403)
        path = (base / safe_rel).resolve()
        try:
            path.relative_to(base)
        except ValueError:
            return self.send_error_json(_('Path not allowed.'), 403)
        if path.is_dir():
            safe_rel = safe_rel / 'index.html'
            path = (base / safe_rel).resolve()
            try:
                path.relative_to(base)
            except ValueError:
                return self.send_error_json(_('Path not allowed.'), 403)
        if allowed_suffixes is not None and path.suffix.lower() not in allowed_suffixes:
            return self.send_json({'ok': False, 'error': _('File type not allowed.')}, 403)
        if not path.exists() or not path.is_file():
            return self.send_not_found(public_site)
        site = read_site_config(PROJECT) if public_site else {}
        fediverse = site.get('fediverse_share_enabled') == 'yes'
        own_html = bool(str(site.get('custom_head_html') or '').strip() or str(site.get('custom_body_html') or '').strip())
        ctype, csp = content_type_and_policy(path, public_site=public_site, fediverse_enabled=fediverse, custom_html=own_html)
        # Everything above judged a name; from here the answer comes out of one
        # descriptor that was opened without following a link, so a file swapped
        # in after those checks cannot become the reply.
        # The walk starts at the project folder, the only one that may be a link
        # itself; static/, images/ and public/ have to be real directories.
        try:
            walk_root, walk_rel = PROJECT, Path(base_argument).relative_to(PROJECT) / safe_rel
        except ValueError:
            walk_root, walk_rel = base, safe_rel
        handle = open_contained_file(walk_root, walk_rel)
        if handle is None:
            return self.send_not_found(public_site)
        with handle:
            if force_download:
                return self.send_open_file(handle, 'application/octet-stream', attachment_name=path.name)
            return self.send_open_file(handle, ctype, content_security_policy=csp)
