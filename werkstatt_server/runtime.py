# SPDX-License-Identifier: AGPL-3.0-only
# Werkstatt – © 2026 Jools – https://kjojo.de
# GNU AGPL v3 with additional terms under section 7, see LICENSE
"""Single-instance metadata, local process probing, and server creation."""

from __future__ import annotations

from werkstatt_lib.api import _, _lock_error_is_contention, _open_lock_file, APP_VERSION, open_contained_file

import argparse


import ipaddress
import json

import os
import platform
import secrets


import stat


import subprocess

import tempfile

import time


import re
import socket
import webbrowser

from pathlib import Path


from .bootstrap import PROJECT

def runtime_info(port: int) -> dict:
    from .bootstrap import HOST, PROJECT, RUNTIME_FILE, SHUTDOWN_EVENT, STARTED_AT
    from .state import project_key, ui_url
    return {'ok': True, 'app': 'Werkstatt', 'version': APP_VERSION, 'host': HOST, 'port': port, 'url': ui_url(port), 'project_path': str(PROJECT.resolve()), 'project_name': PROJECT.name, 'project_key': project_key(), 'pid': os.getpid(), 'runtime_file': str(RUNTIME_FILE.resolve()), 'python': platform.python_version(), 'system': platform.system() or 'lokal', 'started_at': STARTED_AT, 'shutdown_supported': True, 'shutdown_requested': SHUTDOWN_EVENT.is_set()}

def public_runtime_info(port: int) -> dict:
    """What an unauthenticated caller may learn: enough to find this instance.

    /api/health has to stay open, because a second start looks for a running
    instance before it can know that instance's session key. It therefore says
    only what that search needs. The full picture - project path, process id,
    Python version, operating system - is behind the session, and the key
    itself is never part of either answer.
    """
    from .state import project_key
    return {'ok': True, 'app': 'Werkstatt', 'version': APP_VERSION, 'port': port, 'project_key': project_key()}

def same_project(info: dict | None) -> bool:
    from .state import project_key
    if not info:
        return False
    # The lock file contains a random owner identifier, not a path-derived
    # fingerprint. A second local start can read the same private project file
    # and recognize the owner without publishing where the project lives. Only
    # that key counts: a project path is something any listener on a searched
    # port can claim, and accepting it handed the start to it (SEC-01).
    other_key = str(info.get('project_key') or '')
    return bool(other_key) and other_key == project_key()

def read_runtime_file() -> dict | None:
    from .bootstrap import RUNTIME_FILE, _warn_runtime_metadata_failure
    try:
        if not RUNTIME_FILE.exists():
            return None
        data = json.loads(RUNTIME_FILE.read_text(encoding='utf-8'))
        if not isinstance(data, dict):
            raise ValueError('runtime metadata must be an object')
        return data
    except Exception as exc:
        _warn_runtime_metadata_failure('read', exc)
        try:
            RUNTIME_FILE.unlink(missing_ok=True)
        except Exception as cleanup_exc:
            _warn_runtime_metadata_failure('remove', cleanup_exc)
        return None

def write_runtime_file(port: int) -> None:
    """Record this instance for reuse detection, readable only by its owner.

    The file names the project path, process id and port. That is nothing
    secret, but it is nobody else's business either, and the project folder may
    sit somewhere other local users can read.
    """
    from .bootstrap import RUNTIME_FILE, SESSION_TOKEN, _warn_runtime_metadata_failure
    # The session key travels only in this owner-only file, never in the health
    # answer that any local process can read.
    payload = json.dumps({**runtime_info(port), 'session_token': SESSION_TOKEN}, ensure_ascii=False, indent=2)
    tmp = None
    try:
        fd, tmp_name = tempfile.mkstemp(dir=str(RUNTIME_FILE.parent), prefix='.werkstatt-runtime-', suffix='.tmp')
        tmp = Path(tmp_name)
        with os.fdopen(fd, 'w', encoding='utf-8') as handle:
            handle.write(payload)
        os.chmod(tmp, 0o600)
        os.replace(tmp, RUNTIME_FILE)
        tmp = None
    except Exception as exc:
        _warn_runtime_metadata_failure('written', exc)
    finally:
        if tmp is not None:
            try:
                tmp.unlink(missing_ok=True)
            except OSError:
                pass

def clear_runtime_file(port: int | None=None) -> None:
    from .bootstrap import RUNTIME_FILE, _warn_runtime_metadata_failure
    try:
        data = read_runtime_file() or {}
        if port is None or int(data.get('port', -1)) == int(port):
            RUNTIME_FILE.unlink(missing_ok=True)
    except Exception as exc:
        _warn_runtime_metadata_failure('removed', exc)

# A health answer is a few hundred bytes; anything far larger is not Werkstatt.
_PROBE_ANSWER_LIMIT = 16384

def probe_instance(port: int, timeout: float=0.35, host: str | None=None) -> dict | None:
    """Ask whether a Werkstatt instance answers on this local port.

    Only the health endpoint is asked. It is the one address that answers
    without a session, and a probing second start cannot know any session key
    yet. The state endpoint that used to be asked as a fallback has refused
    every sessionless request since the session key exists, so asking it only
    spent probe time on an answer that always said no.

    The question goes straight over a socket with one deadline for the whole
    exchange and a small size limit, and only a plain 200 answer counts. A
    listener on a searched port that trickled its answer, sent megabytes or
    redirected elsewhere held up the start or sent it to another address,
    because the socket timeout only bounded each pause (SEC-02).
    """
    from .bootstrap import HOST as DEFAULT_PROBE_HOST
    from .state import ui_url
    # The address the instance itself was started on, when the caller knows it (N9-6).
    HOST = host or DEFAULT_PROBE_HOST
    deadline = time.monotonic() + max(0.01, float(timeout))
    host = f'[{HOST}]' if ':' in HOST else HOST
    raw = bytearray()
    end = -1
    try:
        with socket.create_connection((HOST, int(port)), timeout=max(0.01, deadline - time.monotonic())) as sock:
            sock.sendall(f'GET /api/health HTTP/1.1\r\nHost: {host}:{int(port)}\r\nAccept: application/json\r\nConnection: close\r\n\r\n'.encode('ascii'))
            while True:
                if len(raw) > _PROBE_ANSWER_LIMIT:
                    return None
                end = raw.find(b'\r\n\r\n') if end < 0 else end
                head = bytes(raw[:end]) if end >= 0 else b''
                # Every length field counts, whatever its value: a second one
                # that was no short number went unseen (N3-04).
                lengths = [value.strip(b' \t') for name, sep, value in (line.partition(b':') for line in head.split(b'\r\n')[1:]) if name.strip().lower() == b'content-length']
                if end >= 0:
                    if len(lengths) != 1 or not re.fullmatch(rb'\d{1,6}', lengths[0]):
                        return None
                    if len(raw) - end - 4 >= int(lengths[0]):
                        break
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    return None
                sock.settimeout(remaining)
                # At most one byte past the limit, so the check above decides
                # before a complete answer is taken (N3-04).
                chunk = sock.recv(_PROBE_ANSWER_LIMIT + 1 - len(raw))
                if not chunk:
                    return None
                raw += chunk
        status = head.split(b'\r\n', 1)[0]
        if not re.fullmatch(rb'HTTP/1\.[01] 200 [^\r\n]*', status) or re.search(rb'(?im)^transfer-encoding:', head):
            return None
        data = json.loads(bytes(raw[end + 4:end + 4 + int(lengths[0])]).decode('utf-8'))
        if isinstance(data, dict) and data.get('ok') and (data.get('app') == 'Werkstatt' or data.get('project_key')):
            data.setdefault('port', port)
            data.setdefault('url', ui_url(port))
            return data
    except (OSError, ValueError):
        return None
    return None

def find_existing_instance(start_port: int, span: int) -> dict | None:
    from .bootstrap import HOST
    saved = read_runtime_file()
    if saved:
        if same_project(saved):
            try:
                port = int(saved.get('port', 0))
            except Exception:
                port = 0
            # Asked on the address the instance runs on, not on the one of this
            # call: --status --host 127.0.0.2 found nobody there and removed the
            # runtime file of a running instance with its key (N9-6).
            try:
                saved_host = validate_loopback_host(str(saved.get('host') or HOST))
            except ValueError:
                saved_host = HOST
            live = probe_instance(port, host=saved_host) if 1 <= port <= 65535 else None
            if same_project(live):
                return {**live, 'host': saved_host}
            clear_runtime_file(port or None)
        else:
            clear_runtime_file()
    end_port = min(65535, int(start_port) + max(0, int(span)) - 1)
    for port in range(int(start_port), end_port + 1):
        live = probe_instance(port, timeout=0.08)
        if same_project(live):
            return live
    return None

# Whether a file can be created through an opened folder without following a link.
_STAGING_BY_DESCRIPTOR = bool(getattr(os, 'O_NOFOLLOW', 0)) and os.open in os.supports_dir_fd

def open_upload_staging_file() -> tuple[int, Path]:
    """Create the file an upload streams into, inside the real staging folder.

    The folder is created when an upload needs it. A link there was followed,
    and the upload was written outside the project while it was being sent
    (SEC-03). Checking the folder by name and creating the file by name
    afterwards still let a link swapped in between receive it, so the folder is
    opened once without following a link and the file is created through that
    descriptor (N3-05). Windows has neither; the name check is all there is there.
    """
    from .bootstrap import UPLOAD_TMP_DIR
    refused = _('The project folder contains a link where Werkstatt expects a real folder: {path}. Werkstatt only writes inside its own project folder; replace the link with a real folder and try again.').format(path=UPLOAD_TMP_DIR.name)
    try:
        UPLOAD_TMP_DIR.mkdir()
    except FileExistsError:
        pass
    nofollow = getattr(os, 'O_NOFOLLOW', 0)
    if not _STAGING_BY_DESCRIPTOR:
        if not stat.S_ISDIR(os.lstat(UPLOAD_TMP_DIR).st_mode):
            raise ValueError(refused)
        fd, name = tempfile.mkstemp(dir=str(UPLOAD_TMP_DIR), prefix='upload-', suffix='.tmp')
        return (fd, Path(name))
    try:
        folder = os.open(UPLOAD_TMP_DIR, os.O_RDONLY | getattr(os, 'O_DIRECTORY', 0) | nofollow | getattr(os, 'O_CLOEXEC', 0))
    except OSError:
        if not stat.S_ISDIR(os.lstat(UPLOAD_TMP_DIR).st_mode):
            raise ValueError(refused) from None
        raise
    try:
        while True:
            name = f'upload-{secrets.token_hex(8)}.tmp'
            try:
                fd = os.open(name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | nofollow | getattr(os, 'O_CLOEXEC', 0) | getattr(os, 'O_BINARY', 0), 0o600, dir_fd=folder)
            except FileExistsError:
                continue
            return (fd, UPLOAD_TMP_DIR / name)
    finally:
        os.close(folder)

def prepare_project_workspace(project: Path=PROJECT) -> None:
    """Create and verify every directory that must be writable at runtime.

    A readable project is not enough: settings, content, media, builds, backups and
    the runtime marker all use atomic writes in these directories.  Probing each
    mutable parent at startup turns Linux permission errors into one concise,
    actionable message instead of a later Python traceback or partial workflow.
    """
    project = Path(project)
    mutable_dirs = (project, project / 'content', project / 'pages', project / 'static', project / 'static' / 'images', project / 'static' / 'downloads', project / 'public', project / 'themes-local')
    # The upload staging folder is made only when an upload needs it, so it is
    # only checked here: as a link it carried uploads out of the project (SEC-03).
    staging = project / '.werkstatt-tmp'
    for directory in (*mutable_dirs, staging):
        # The project folder itself may legitimately be reached through a link;
        # a linked folder inside it would send writes out of the project.
        if directory != project and directory.is_symlink():
            raise RuntimeError(_('The project folder contains a link where Werkstatt expects a real folder: {path}. Werkstatt only writes inside its own project folder; replace the link with a real folder and try again.').format(path=directory.relative_to(project)))
        if directory == staging:
            continue
        try:
            directory.mkdir(parents=True, exist_ok=True)
            fd, probe_name = tempfile.mkstemp(prefix='.werkstatt-write-probe-', suffix='.tmp', dir=str(directory))
            os.close(fd)
            Path(probe_name).unlink()
        except OSError as exc:
            raise RuntimeError(_('Project path is not writable: {path}').format(path=directory)) from exc

# The three files that arrive with the release and then become this project's own
# data. Everything Werkstatt writes is made owner-only while it is written, but
# these start out with the package mode and would keep it until their first
# rewrite - which for tags.json in a project that never gets a tag is never.
PACKAGED_PROJECT_DATA_FILES = ('site.json', 'tags.json', 'static/custom.css')


def secure_packaged_project_files(project: Path=PROJECT) -> None:
    """Give packaged project data the same owner-only mode every write uses.

    Only the sharing bits are dropped, exactly as _apply_private_file_mode()
    does on every write, so a deliberate 0700 survives. Best effort and
    idempotent: a file that cannot be changed - a read-only medium, a foreign
    owner - is left as it is rather than turned into a failed start, because the
    project is still perfectly usable then.

    The file is opened once without following a link and judged and changed
    through that descriptor. Asking about a name and then changing that name is
    two different files as soon as something swaps it in between, and the change
    would land on whatever the name points at by then - outside the project as
    easily as inside it. The way in is walked the same way (open_contained_file):
    behind a linked static/ the custom.css of another folder was changed before
    the start refused the link (WGP2-03).
    """
    nofollow = getattr(os, 'O_NOFOLLOW', 0)
    for rel in PACKAGED_PROJECT_DATA_FILES:
        path = Path(project) / Path(rel)
        if not nofollow or not hasattr(os, 'fchmod'):
            # Windows has neither flag; the name check is all there is there.
            try:
                if path.is_symlink() or not path.is_file():
                    continue
                mode = path.stat().st_mode & 0o777
                if mode & 0o077:
                    os.chmod(path, mode & ~0o077)
            except OSError:
                continue
            continue
        handle = open_contained_file(Path(project), Path(rel))
        if handle is None:
            continue
        fd = handle.fileno()
        try:
            info = os.fstat(fd)
            # A hard link is an ordinary file to fstat, and changing the mode
            # through one would change a file that only shares this inode.
            if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
                continue
            mode = info.st_mode & 0o777
            if mode & 0o077:
                os.fchmod(fd, mode & ~0o077)
        except OSError:
            continue
        finally:
            handle.close()

STUDIO_REQUIRED_FILES = ('werkstatt-ui/index.html', 'werkstatt-ui/app.js', 'werkstatt-ui/i18n.js', 'werkstatt-ui/werkstatt.css', 'templates/base.html')
# A few small, stable structural markers per required file - all of them must
# be present. A full hash binding would reject deliberate local edits of a
# portable app, while one short marker let a file consisting of exactly that
# marker pass as a healthy studio. The sets describe what any functioning
# variant of the file must contain: document skeleton, script and stylesheet
# references, and core language constructs.
STUDIO_CONTENT_MARKERS = {'werkstatt-ui/index.html': (b'<html', b'app.js', b'i18n.js', b'werkstatt.css'), 'werkstatt-ui/app.js': (b'function', b'addEventListener'), 'werkstatt-ui/i18n.js': (b'var EN', b'Object.assign'), 'werkstatt-ui/werkstatt.css': (b'{', b'body'), 'templates/base.html': (b'<html', b'</html>')}
# Generous ceiling: the largest shipped studio file is ~365 KiB, so anything
# beyond this is damage, and the preflight never reads more than this much.
STUDIO_FILE_MAX_BYTES = 16 * 1024 * 1024

def _verify_studio_path_components(project: Path, rel: str) -> None:
    """Reject a symlink in any component between project root and the file.

    Checking only the leaf let a symlinked werkstatt-ui/ folder pass, although
    these release paths are never shipped as links; the project root itself may
    legitimately be reached through symlinks and is not checked.
    """
    current = Path(project)
    for part in Path(rel).parts:
        current = current / part
        if current.is_symlink():
            raise OSError(f'path component is a symlink: {part}')

def verify_studio_resources(project: Path=PROJECT) -> None:
    """Refuse startup when a required immutable studio file is unusable.

    The workspace probe covers mutable project folders, but an installation
    missing werkstatt-ui/index.html still reported a healthy start while the
    browser only received 404. Checking the small fixed set of release files
    the studio cannot run without turns that into one actionable startup error
    before any port is bound or a runtime marker is written. Empty or filler
    content is just as unusable as a missing file, and these release paths are
    never shipped as symlinks, so a link means a damaged or tampered install.
    """
    project = Path(project)
    for rel in STUDIO_REQUIRED_FILES:
        path = project / rel
        try:
            _verify_studio_path_components(project, rel)
            if not path.is_file():
                raise OSError('missing or not a regular file')
            if path.stat().st_size > STUDIO_FILE_MAX_BYTES:
                raise OSError('file is implausibly large')
            content = path.read_bytes()
            if any(marker not in content for marker in STUDIO_CONTENT_MARKERS[rel]):
                raise OSError('required content markers missing')
        except OSError as exc:
            raise RuntimeError(_('Required Werkstatt studio file is missing, empty, or not usable: {rel}. The installation is incomplete. Restore this file from the Werkstatt release archive, then start Werkstatt again.').format(rel=rel)) from exc

def open_browser(url: str) -> bool:
    try:
        opened = webbrowser.open(url, new=2)
        if not opened:
            print(_('Note: the browser could not be opened automatically.'))
            print(_('Open this address manually:') + f' {url}')
        return bool(opened)
    except Exception as exc:
        print(_('Note: the browser could not be opened automatically.') + f' ({exc})')
        print(_('Open this address manually:') + f' {url}')
        return False

def site_opened(url: str) -> dict:
    """The answer to "Open website": a browser that did not open is said so, with the address to open by hand.
    It said the website was open before, though no window had come (V102-05)."""
    try:
        opened = webbrowser.open(url)
    except Exception:
        opened = False
    return {'ok': True} if opened else {'ok': False, 'error': _('No browser could be opened. Open this address yourself: {url}').format(url=url)}

def open_folder(path: Path) -> None:
    system = platform.system().lower()
    if system == 'windows':
        os.startfile(str(path))
        return
    # open and xdg-open hand the folder on and end; one that ends with an error opened nothing. One still
    # running after a few seconds is taken as opening it (W107-03).
    process = subprocess.Popen(['open' if system == 'darwin' else 'xdg-open', str(path)])
    try:
        code = process.wait(timeout=3)
    except subprocess.TimeoutExpired:
        return
    if code != 0:
        raise OSError(code, 'the file manager did not open the folder')

def folder_opened(path: Path) -> dict:
    """The answer to opening a folder: a folder that did not open is said so, with its path to open by hand, as
    site_opened does for the website (V102-05). It said the folder was open before, though nothing had opened
    (W107-03)."""
    try:
        open_folder(path)
    except Exception:
        return {'ok': False, 'error': _('The folder could not be opened. Open it yourself: {path}').format(path=str(path))}
    return {'ok': True}

def describe_port_owner(info: dict | None, port: int) -> str:
    if not info:
        return _('Port {port} is occupied, but no recognizable Werkstatt instance responds there.').format(port=port)
    if same_project(info):
        return _('Port {port} already belongs to this Werkstatt project.').format(port=port)
    # The other project's folder is deliberately not named: the answer that
    # identifies it comes from an endpoint every local process can read.
    return _('Port {port} is used by another Werkstatt project.').format(port=port)

class NoFreePortError(RuntimeError):
    """Every port of the range is taken; another port can help here."""


class InstanceLockError(RuntimeError):
    """The instance lock file itself is unusable.

    This is a file or permission problem, not a second running instance: the
    generic "close other windows or change the port" advice does not apply, so
    startup needs to tell this apart from ownership and port conflicts.
    """

def acquire_instance_ownership(project: Path | None=None) -> bool:
    """Claim this project for exactly one writable server process.

    Probing for a running instance and then binding a port is two steps, and
    between them a second process saw "nothing running" as well: the first had
    bound the base port but did not answer yet, so the second read that port as
    foreign and took the next one. Two studios then edited the same files, each
    from its own stale view, and whoever saved last silently won.

    The claim is one atomic operation, taken before any probing and held for the
    whole server lifetime, so no window remains. The lock lives in the operating
    system, not in a file's content: a killed or crashed owner releases it
    immediately, and no stale marker can lock a project out. Returns False when
    another live process already owns the project, and refuses the start when
    the lock file itself cannot be opened: success without a held lock would
    silently disable the single-instance guarantee.
    """
    from . import bootstrap
    requested = str(Path(project or bootstrap.PROJECT).resolve())
    if bootstrap.INSTANCE_LOCK_HANDLE is not None:
        if bootstrap.INSTANCE_LOCK_PROJECT == requested:
            return True
        raise InstanceLockError(_('This process already owns the instance lock of another project: {owned}. Werkstatt manages one project per process; release that ownership before acquiring {requested}.').format(owned=bootstrap.INSTANCE_LOCK_PROJECT, requested=requested))
    path = Path(project or bootstrap.PROJECT) / bootstrap.INSTANCE_LOCK_FILE.name
    try:
        handle = _open_lock_file(path, InstanceLockError)
    except InstanceLockError:
        raise
    except OSError as exc:
        raise InstanceLockError(_('The instance lock file could not be opened: {path} ({error}). Without this lock, two Werkstatt instances could edit the same project at the same time. Fix the file permissions or remove the lock file, then start Werkstatt again.').format(path=path, error=exc)) from exc
    try:
        if os.name == 'nt':
            import msvcrt
            handle.seek(0, os.SEEK_END)
            if handle.tell() == 0:
                handle.write(b'\x00')
                handle.flush()
            handle.seek(0)
            msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError as exc:
        handle.close()
        if _lock_error_is_contention(exc):
            return False
        raise InstanceLockError(_('The instance lock file could not be locked: {path} ({error}). This is a file or file system problem, not a second Werkstatt instance. Check the project folder and its file system, then start Werkstatt again.').format(path=path, error=exc)) from exc
    instance_key = secrets.token_urlsafe(24)
    try:
        # Write behind the locked byte and leave that byte untouched, so the
        # Windows lock range is never rewritten or truncated away.
        handle.seek(bootstrap.INSTANCE_LOCK_KEY_OFFSET)
        handle.write((instance_key + "\n").encode("ascii"))
        handle.truncate()
        handle.flush()
        os.fsync(handle.fileno())
    except OSError as exc:
        handle.close()
        raise InstanceLockError(_('The instance lock file could not be updated: {path} ({error}). Without a private instance identifier, another start could not safely recognize this running project. Fix the project folder or file system, then start Werkstatt again.').format(path=path, error=exc)) from exc
    bootstrap.INSTANCE_LOCK_HANDLE = handle
    bootstrap.INSTANCE_LOCK_PROJECT = requested
    bootstrap.INSTANCE_LOCK_KEY = instance_key
    return True

def release_instance_ownership() -> None:
    """Give the project back, so another process may take it."""
    from . import bootstrap
    handle = bootstrap.INSTANCE_LOCK_HANDLE
    if handle is None:
        return
    bootstrap.INSTANCE_LOCK_HANDLE = None
    bootstrap.INSTANCE_LOCK_PROJECT = None
    bootstrap.INSTANCE_LOCK_KEY = None
    try:
        if os.name == 'nt':
            import msvcrt
            handle.seek(0)
            msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)
        else:
            import fcntl
            fcntl.flock(handle.fileno(), fcntl.LOCK_UN)
    except OSError:
        pass
    finally:
        try:
            handle.close()
        except OSError:
            pass

def make_server(reuse_existing: bool=True):
    from .bootstrap import HOST, PORT, PORT_RANGE, PROJECT
    from .handler import Handler
    from .state import ReusableHTTPServer
    notes: list[str] = []
    if not acquire_instance_ownership(PROJECT):
        existing = find_existing_instance(PORT, PORT_RANGE)
        if reuse_existing and existing is None:
            # The owner holds the lock but has not finished binding yet, which is
            # exactly the case a double-click produces. Reporting "close the
            # running instance" here would name a window the user cannot see, so
            # wait briefly for it to answer and then open it.
            deadline = time.monotonic() + 5.0
            while existing is None and time.monotonic() < deadline:
                time.sleep(0.1)
                existing = find_existing_instance(PORT, PORT_RANGE)
        if reuse_existing and existing:
            return (None, int(existing.get('port', PORT)), True, existing, notes)
        raise RuntimeError(_('A second writable Werkstatt instance for the same project is not allowed. Close the running instance or work in a copy of the project folder.'))
    try:
        existing = find_existing_instance(PORT, PORT_RANGE)
        if existing:
            if reuse_existing:
                release_instance_ownership()
                return (None, int(existing.get('port', PORT)), True, existing, notes)
            raise RuntimeError(_('A second writable Werkstatt instance for the same project is not allowed. Close the running instance or work in a copy of the project folder.'))
        end_port = min(65535, PORT + PORT_RANGE - 1)
        for port in range(PORT, end_port + 1):
            try:
                return (ReusableHTTPServer((HOST, port), Handler), port, False, None, notes)
            except OSError:
                info = probe_instance(port, timeout=0.08)
                if reuse_existing and same_project(info):
                    release_instance_ownership()
                    return (None, port, True, info, notes)
                notes.append(describe_port_owner(info, port))
                continue
        detail = '\n'.join((f'- {note}' for note in notes)) or '- ' + _('No further details available.')
        message = _('No free local port found between {start} and {end}.').format(start=PORT, end=end_port)
        raise NoFreePortError(f'{message}\n{detail}')
    except BaseException:
        release_instance_ownership()
        raise

def validate_loopback_host(value: str) -> str:
    from .bootstrap import DEFAULT_HOST
    host = str(value or DEFAULT_HOST).strip().lower()
    if host == 'localhost':
        return host
    try:
        if ipaddress.ip_address(host).is_loopback and ':' not in host:
            return host
    except ValueError:
        pass
    raise ValueError(_('Werkstatt may only be bound to localhost or a local IPv4 loopback address (for example 127.0.0.1).'))

def parse_args(argv: list[str]) -> argparse.Namespace:
    from .bootstrap import DEFAULT_HOST, DEFAULT_PORT
    parser = argparse.ArgumentParser(prog='werkstatt.py', description=_('Start Werkstatt locally or check its current running status.'))
    parser.add_argument('--host', default=DEFAULT_HOST, help=_('Local loopback host, default: 127.0.0.1'))
    parser.add_argument('--port', type=int, default=DEFAULT_PORT, help=_('Starting port, default: 7070'))
    parser.add_argument('--no-browser', action='store_true', help=_('Do not open the browser automatically'))
    parser.add_argument('--no-reuse', action='store_true', help=_('Do not reuse an existing instance; stop instead of starting a second one'))
    parser.add_argument('--status', action='store_true', help=_('Only check whether this Werkstatt instance is already running'))
    return parser.parse_args(argv)
