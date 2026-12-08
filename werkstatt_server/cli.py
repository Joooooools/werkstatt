# SPDX-License-Identifier: AGPL-3.0-only
# Werkstatt – © 2026 Jools – https://kjojo.de
# GNU AGPL v3 with additional terms under section 7, see LICENSE
"""Command-line parsing, status output, and application lifecycle orchestration."""

from __future__ import annotations

from werkstatt_lib.api import _, _build_process_lock, _recover_project_transactions, _synchronized, APP_VERSION


import atexit


import shutil


import sys


import threading


import time

# How long a start may look like it is doing nothing before it says why. Short
# enough that a real wait is never silent, long enough that the ordinary start -
# where the lock is free immediately - prints nothing extra.
LOCK_WAIT_NOTICE_SECONDS = 1.5


@_synchronized
def recover_project_with_wait_notice(project) -> None:
    """Run startup recovery under the project lock, and say so while waiting.

    Werkstatt takes the project lock before it looks for a running instance, so
    a build, import or restore that is already under way holds up the next start
    for as long as it runs - up to the lock deadline. Without this the window
    stayed completely empty for those minutes, which reads as a start that
    failed rather than one that is queued behind another operation. The notice
    is printed from a timer, so the normal case prints nothing at all.
    """
    notice = _('Another Werkstatt operation (build, import or restore) is running in this project folder. Werkstatt is waiting for it to finish …')
    timer = threading.Timer(LOCK_WAIT_NOTICE_SECONDS, lambda: print(notice, flush=True))
    timer.daemon = True
    timer.start()
    try:
        with _build_process_lock(project):
            _recover_project_transactions(project, for_change=False)
    finally:
        timer.cancel()


def print_status() -> int:
    from .bootstrap import PORT, PORT_RANGE, PROJECT
    from .runtime import find_existing_instance, read_runtime_file
    from .state import session_url, ui_url
    existing = find_existing_instance(PORT, PORT_RANGE)
    if existing:
        port = int(existing.get('port', PORT))
        # An address without the session key would not open anything, so it is
        # read back from the runtime file this account owns.
        saved = read_runtime_file() or {}
        token = str(saved.get('session_token') or '') if int(saved.get('port', 0) or 0) == port else ''
        print(_('Werkstatt is already running.'))
        print(_('Address:') + f" {session_url(port, token, existing.get('host')) if token else existing.get('url') or ui_url(port, existing.get('host'))}")
        # Path and process id come from the owner-readable runtime file; the
        # open health answer deliberately no longer publishes them.
        print(_('Project:') + f" {saved.get('project_path') or existing.get('project_path') or PROJECT}")
        print(_('Version:') + f" {existing.get('version') or _('unknown')}")
        print(_('Process:') + f" {saved.get('pid') or existing.get('pid') or _('unknown')}")
        return 0
    print(_('No Werkstatt instance is currently running for this project folder.'))
    return 1

def main(argv: list[str] | None=None) -> None:
    from . import bootstrap
    from .bootstrap import DEFAULT_HOST, PROJECT, _localized_thread, refresh_backend_language
    from .runtime import InstanceLockError, NoFreePortError, clear_runtime_file, make_server, open_browser, parse_args, prepare_project_workspace, secure_packaged_project_files, validate_loopback_host, verify_studio_resources, write_runtime_file
    from .state import close_server, install_exit_handlers, install_project_watchdog, mark_shutdown, session_url, ui_url
    args = parse_args(sys.argv[1:] if argv is None else argv)
    try:
        bootstrap.HOST = validate_loopback_host(args.host or DEFAULT_HOST)
    except ValueError as exc:
        print(_('Werkstatt could not be started:') + f' {exc}')
        raise SystemExit(2)
    bootstrap.PORT = int(args.port)
    if not 1 <= bootstrap.PORT <= 65535:
        print(_('Werkstatt could not be started: the port must be between 1 and 65535.'))
        raise SystemExit(2)
    refresh_backend_language()
    if args.status:
        raise SystemExit(print_status())
    try:
        recover_project_with_wait_notice(PROJECT)
    except RuntimeError as exc:
        print(_('Werkstatt could not be started.'))
        print(str(exc))
        raise SystemExit(2)
    except OSError as exc:
        print(_('Werkstatt could not be started.'))
        print(str(exc))
        print(_('Check the project folder permissions and start Werkstatt again.'))
        raise SystemExit(2)
    # Packaged project data still carries the release mode until its first
    # rewrite; the promise that project files are readable by their owner only
    # has to hold from the first start, not from the first save.
    secure_packaged_project_files(PROJECT)
    try:
        prepare_project_workspace(PROJECT)
    except RuntimeError as exc:
        print(_('Werkstatt could not be started.'))
        print(str(exc))
        print(_('Check the project folder permissions and start Werkstatt again.'))
        raise SystemExit(2)
    try:
        # A missing or damaged studio file is an incomplete installation, not a
        # permission problem. Adding the permission advice here sent users to
        # check file modes while the message right above already told them to
        # restore the file from the release archive.
        verify_studio_resources(PROJECT)
    except RuntimeError as exc:
        print(_('Werkstatt could not be started.'))
        print(str(exc))
        raise SystemExit(2)
    try:
        httpd, port, reused_existing, existing, notes = make_server(reuse_existing=not args.no_reuse)
    except InstanceLockError as exc:
        # A broken lock file is a permission problem; the port/window advice
        # below would send users chasing a second instance that does not exist.
        print(_('Werkstatt could not be started.'))
        print(str(exc))
        raise SystemExit(2)
    except NoFreePortError as exc:
        print(_('Werkstatt could not be started.'))
        print(str(exc))
        print(_('Close other local Werkstatt windows or start with a different port, e.g.:'))
        print(_('python3 -u werkstatt.py --port 7080'))
        raise SystemExit(2)
    except RuntimeError as exc:
        # One instance per project holds on every port, and a missing folder or
        # file does not depend on the port: the advice would not help (HB-23).
        print(_('Werkstatt could not be started.'))
        print(str(exc))
        raise SystemExit(2)
    if reused_existing:
        # The running instance keeps its own key; it is readable for the person
        # who started it and nobody else.
        from .runtime import read_runtime_file
        saved = read_runtime_file() or {}
        saved_token = str(saved.get('session_token') or '') if int(saved.get('port', 0) or 0) == int(port) else ''
        host = (existing or {}).get('host')
        url = session_url(port, saved_token, host) if saved_token else ui_url(port, host)
        print(_('Werkstatt is already running. Opening the existing interface:'))
        print(url)
        if not saved_token:
            print(_('The key of the running instance could not be read. Use the address shown in the open Werkstatt window.'))
        print(_('Project folder:') + f" {saved.get('project_path') or (existing or {}).get('project_path') or PROJECT}")
        if not args.no_browser:
            open_browser(url)
        return
    # Stale upload temp files are cleared only by the instance that now owns
    # the project. Clearing before the ownership check deleted the running
    # instance's in-flight uploads on a harmless second start.
    if bootstrap.UPLOAD_TMP_DIR.exists():
        shutil.rmtree(bootstrap.UPLOAD_TMP_DIR, ignore_errors=True)
    url = session_url(port)
    for note in notes:
        print(_('Note:') + f' {note}')
    write_runtime_file(port)
    atexit.register(clear_runtime_file, port)
    install_exit_handlers(httpd, port)
    install_project_watchdog(httpd)
    print(_('Werkstatt is running locally.'))
    print(_('Interface:') + f' {url}')
    print(_('Project folder:') + f' {PROJECT}')
    print(_('Version:') + f' {APP_VERSION}')
    if port != bootstrap.PORT:
        print(_('Note: port {old} was taken, so port {new} is used instead.').format(old=bootstrap.PORT, new=port))
    print(_('Keep this window open while you work with Werkstatt.'))
    print(_("Quit Werkstatt via the 'Quit' button. Ctrl+C also works in the terminal."))
    if not args.no_browser:

        def later_open():
            from .runtime import open_browser
            time.sleep(0.7)
            open_browser(url)
        _localized_thread(later_open).start()
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        mark_shutdown('Ctrl+C')
    finally:
        close_server(httpd, port)
        reason = bootstrap.SHUTDOWN_REASON if bootstrap.SHUTDOWN_EVENT.is_set() else 'normal'
        # The terminal ends in the language it started in. Whoever stops Werkstatt names the reason untranslated and
        # the whole line is put into words here: translated where it arose, the reason came in the language of the
        # interface (FT-31), and a language read again at the end was not the one of the lines before (HB-44).
        print('\n' + _('Werkstatt shut down cleanly. Reason: {reason}.').format(reason=_(reason)))
