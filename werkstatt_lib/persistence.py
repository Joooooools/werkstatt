# SPDX-License-Identifier: AGPL-3.0-only
# Werkstatt – © 2026 Jools – https://kjojo.de
# GNU AGPL v3 with additional terms under section 7, see LICENSE
"""Settings journals, recovery, uploads, and final persistence APIs."""

from __future__ import annotations


import errno
import json
import os

import re

import shutil

import stat

import tempfile


from pathlib import Path
from typing import Any


from .archives import SAFE_PUBLIC_DOWNLOAD_EXTENSIONS, SAFE_PUBLIC_IMAGE_EXTENSIONS
from .locking import _synchronized

_SETTINGS_JOURNAL_NAME = '.werkstatt-settings-journal.json'
_TRASH_OP_JOURNAL_NAME = '.werkstatt-trash-op-journal.json'

def _settings_journal_path(project: Path) -> Path:
    return project / _SETTINGS_JOURNAL_NAME

def _trash_op_journal_path(project: Path) -> Path:
    return project / _TRASH_OP_JOURNAL_NAME

def _commit_trash_operation(project: Path, site_text: str, trash_items: list[dict[str, Any]]) -> None:
    """Commit site.json and trash.json as one crash-safe unit.

    Writes a WAL journal containing the intended final bytes of both files,
    then applies both writes, then removes the journal. If the process is
    hard-killed between the two writes, recover_trash_op_journal() re-applies
    both from the journal on the next startup/build.
    """
    from .contracts import ProjectStateError
    from .archive_io import _fsync_directory, atomic_write_bytes, atomic_write_text
    from .i18n import _
    from .trash import normalize_trash_metadata_items, trash_metadata_file
    site_path = project / 'site.json'
    trash_path = trash_metadata_file(project)
    old_site = site_path.read_bytes() if site_path.exists() else None
    old_trash = trash_path.read_bytes() if trash_path.exists() else None
    trash_text = json.dumps(normalize_trash_metadata_items(trash_items), ensure_ascii=False, indent=2) + '\n'
    journal = {'version': 1, 'op': 'trash', 'site': site_text, 'trash': trash_text}
    jpath = _trash_op_journal_path(project)
    _durable_write_text(jpath, json.dumps(journal, ensure_ascii=False))
    try:
        atomic_write_text(trash_path, trash_text)
        atomic_write_text(site_path, site_text)
    except BaseException as exc:
        try:
            if old_trash is not None:
                atomic_write_bytes(trash_path, old_trash)
            else:
                trash_path.unlink(missing_ok=True)
                _fsync_directory(trash_path.parent)
            if old_site is not None:
                atomic_write_bytes(site_path, old_site)
            else:
                site_path.unlink(missing_ok=True)
                _fsync_directory(site_path.parent)
        except OSError:
            raise ProjectStateError(_('A trash operation failed and the files could not be rolled back; site.json and trash metadata may be inconsistent.')) from exc
        jpath.unlink(missing_ok=True)
        _fsync_directory(jpath.parent)
        raise
    jpath.unlink(missing_ok=True)
    _fsync_directory(jpath.parent)

def recover_trash_op_journal(project: Path | str) -> bool:
    """Complete an interrupted trash operation (roll forward).

    If a trash-op journal exists, a trash_menu_item/trash_widget_item was
    interrupted by a hard kill between the two file writes. The journal holds
    the intended final bytes; re-applying them is idempotent. Returns True if
    a journal was found and applied.

    Raises RuntimeError if a journal exists but cannot be validated or applied —
    callers must not proceed with a build, save, or mutation in that case. A
    journal that changed while it was being applied fails closed the same way:
    only the unchanged journal is removed, a replaced one is kept and reported.
    """
    from .contracts import ProjectStateError
    from .archive_io import _fsync_directory, atomic_write_text
    from .config import project_path, strict_json_loads
    from .i18n import _
    from .trash import trash_metadata_file
    project = project_path(project)
    jpath = _trash_op_journal_path(project)
    try:
        raw = jpath.read_text(encoding='utf-8')
    except FileNotFoundError:
        _clear_journal_recovery_guard(jpath)
        return False
    except (OSError, UnicodeDecodeError) as exc:
        raise ProjectStateError(_('A trash recovery journal exists but could not be read: {error}. Manual inspection is required: {path}').format(error=exc, path=jpath))
    snapshot = raw
    try:
        parsed = strict_json_loads(raw)
    except Exception:
        raise ProjectStateError(_('A trash recovery journal exists but contains invalid JSON. Manual inspection is required: {path}').format(path=jpath))
    if not isinstance(parsed, dict) or parsed.get('version') != 1 or parsed.get('op') != 'trash':
        raise ProjectStateError(_('A trash recovery journal exists but is not valid. Manual inspection is required: {path}').format(path=jpath))
    site_text = parsed.get('site')
    trash_text = parsed.get('trash')
    if not isinstance(site_text, str) or not isinstance(trash_text, str):
        raise ProjectStateError(_('A trash recovery journal exists but is not valid. Manual inspection is required: {path}').format(path=jpath))
    try:
        site_parsed = strict_json_loads(site_text)
        if not isinstance(site_parsed, dict):
            raise ValueError('site must be a JSON object')
    except Exception:
        raise ProjectStateError(_('A trash recovery journal exists but its site data is not valid JSON. Manual inspection is required: {path}').format(path=jpath))
    try:
        trash_parsed = strict_json_loads(trash_text)
        if not isinstance(trash_parsed, list):
            raise ValueError('not a list')
        if not all((isinstance(item, dict) for item in trash_parsed)):
            raise ValueError('trash items must be objects')
    except Exception:
        raise ProjectStateError(_('A trash recovery journal exists but its trash data is not valid. Manual inspection is required: {path}').format(path=jpath))
    _arm_journal_recovery_guard(jpath, snapshot)
    try:
        trash_path = trash_metadata_file(project)
        atomic_write_text(trash_path, trash_text)
        atomic_write_text(project / 'site.json', site_text)
    except OSError as exc:
        raise ProjectStateError(_('A trash recovery journal exists but could not be applied: {error}. The journal is kept for a later attempt: {path}').format(error=exc, path=jpath))
    try:
        current = jpath.read_text(encoding='utf-8')
    except FileNotFoundError:
        _clear_journal_recovery_guard(jpath)
        return True
    except OSError as exc:
        raise ProjectStateError(_('A trash recovery journal was applied but could not be re-read: {error}. It is still present and would be replayed, so no further changes are possible until it is inspected: {path}').format(error=exc, path=jpath))
    if current == snapshot:
        jpath.unlink(missing_ok=True)
        _fsync_directory(jpath.parent)
        _clear_journal_recovery_guard(jpath)
        return True
    # Under the project lock no legitimate writer can touch this file, so a
    # changed journal means another program is writing it. Reporting success
    # anyway would leave that foreign journal armed for the next locked entry
    # point while this operation claims everything is settled.
    set_aside = _set_aside_replaced_journal(jpath)
    if set_aside is not None:
        raise ProjectStateError(_('A trash recovery journal changed while it was being applied and was set aside as {path}. Another program wrote it; nothing from it was applied, and no later operation will apply it. Inspect that file, then try again.').format(path=set_aside))
    raise ProjectStateError(_('A trash recovery journal changed while it was being applied and could not be moved aside: {path}. The new journal is kept unchanged. Automatic replay is blocked by {guard}; inspect or remove both files before trying again.').format(path=jpath, guard=_journal_recovery_guard_path(jpath)))

_TAXONOMY_JOURNAL_NAME = '.werkstatt-taxonomy-journal.json'
# Only the files a tag or category move may touch, site.json for its settings
# and menu links (D2, D4). Anything else means the journal is not ours.
_TAXONOMY_JOURNAL_MEMBER_RE = re.compile('^(?:site\\.json|tags\\.json|trash/trash\\.json|(?:content|pages|trash/posts|trash/pages)/[^/\\\\]+\\.md)$')
# A renamed post or page (U-05) writes its new file, site.json and trash.json with menu links and trash
# references moved along (F02), removes its old file. One back from the trash writes its file and site.json,
# removes the trash file (F05). A deleted post writes its trash file, site.json and trash.json (UFG01).
_RESTORE_JOURNAL_REMOVE_RE = re.compile('^trash/(?:posts|pages)/[^/\\\\]+\\.md$')
_RENAME_JOURNAL_MEMBER_RE = re.compile('^(?:site\\.json|trash/trash\\.json|(?:content|pages)/[^/\\\\]+\\.md)$')
_RENAME_JOURNAL_REMOVE_RE = re.compile('^(?:content|pages)/[^/\\\\]+\\.md$')
_DELETE_JOURNAL_MEMBER_RE = re.compile('^(?:site\\.json|trash/trash\\.json|trash/(?:posts|pages)/[^/\\\\]+\\.md)$')
_JOURNAL_MEMBER_RES = {'settings': (re.compile('^(?:site\\.json|static/custom\\.css|trash/trash\\.json|trash/(?:posts|pages)/[^/\\\\]+\\.md)$'), None), 'taxonomy': (_TAXONOMY_JOURNAL_MEMBER_RE, None), 'rename': (_RENAME_JOURNAL_MEMBER_RE, _RENAME_JOURNAL_REMOVE_RE), 'restore': (_RENAME_JOURNAL_MEMBER_RE, _RESTORE_JOURNAL_REMOVE_RE), 'delete': (_DELETE_JOURNAL_MEMBER_RE, re.compile('^(?:content|pages)/[^/\\\\]+\\.md$'))}

def _journal_member_allowed(op: str, name: str, files: dict[str, Any], removed: list[Any]) -> bool:
    member_re, remove_re = _JOURNAL_MEMBER_RES[op]
    pattern = (member_re if name not in removed else None) if name in files else remove_re
    return pattern is not None and bool(pattern.match(name))

def _taxonomy_journal_path(project: Path) -> Path:
    return project / _TAXONOMY_JOURNAL_NAME

def _commit_taxonomy_operation(project: Path, files: dict[str, str], remove: Any=(), *, op: str='taxonomy', dates: Any=None) -> None:
    """Commit a multi-file mutation as one crash-safe unit (the WAL pattern of _commit_trash_operation).

    The journal holds the intended final bytes of every file - tags.json, the trash metadata, each post whose
    head changes, a renamed or restored entry (``op``, each with its own allow-list) - and the files in
    ``remove``, which go after all writes (U-05). ``dates`` holds the time a file that keeps its date gets (a
    page moved into the trash or back), set before the unit counts as done (AP-62). A hard kill between two
    writes is rolled forward by recover_taxonomy_journal() on the next locked entry point, times included.
    """
    from .archive_io import _fsync_directory, atomic_write_text, journal_file_dates, set_file_dates, write_dated, write_with_date
    from .contracts import ProjectStateError
    from .domain import parse_frontmatter, require_contained_project_file
    from .i18n import _
    removed = list(remove or ())
    targets: dict[str, Path] = {}
    for name in [*files, *removed]:
        if not _journal_member_allowed(op, name, files, removed):
            raise ValueError(f'invalid taxonomy journal member: {name}')
        targets[name] = require_contained_project_file(project, name)
    # A post whose head cannot take the date it shows keeps the time of its file, the date it shows (WA-05).
    kept = {name: targets[name].stat().st_mtime for name in files if op == 'taxonomy' and name.endswith('.md') and targets[name].is_file() and not parse_frontmatter(files[name])[0].get('date')}
    if (dates := journal_file_dates({**kept, **dates} if isinstance(dates, dict) else dates or kept, {name: files[name] for name in files if name not in removed})) is None:
        raise ValueError('invalid taxonomy journal dates')
    old: dict[str, Any] = {name: (path.read_bytes(), path.stat().st_mtime) if path.exists() else None for name, path in targets.items()}
    journal = {'version': 1, 'op': op, 'files': dict(files), **({'remove': removed} if removed else {}), **({'dates': dates} if dates else {})}
    jpath = _taxonomy_journal_path(project)
    _durable_write_text(jpath, json.dumps(journal, ensure_ascii=False))
    try:
        for name in files:
            path = targets[name]
            path.parent.mkdir(parents=True, exist_ok=True)
            write_dated(path, files[name], dates[name]) if name in dates else atomic_write_text(path, files[name])  # the time before the file (AP-95)
        set_file_dates(targets, dates)
        for name in removed:
            targets[name].unlink(missing_ok=True)
            _fsync_directory(targets[name].parent)
    except BaseException as exc:
        try:
            for name, path in targets.items():
                if old[name] is not None and (not path.exists() or path.read_bytes() != old[name][0]):  # a file never written keeps its time (AP-95)
                    write_with_date(path, *old[name], strict=name in dates or name.endswith('.md'))  # a page without a date shows its file's (AP-102)
                elif old[name] is None:
                    path.unlink(missing_ok=True)
                    _fsync_directory(path.parent)
        except OSError:
            raise ProjectStateError(_('A change of several files failed and the files could not be rolled back; site.json, tags.json, the trash and post files may be inconsistent until the next start completes the change from its journal.')) from exc
        jpath.unlink(missing_ok=True)
        _fsync_directory(jpath.parent)
        raise
    jpath.unlink(missing_ok=True)
    _fsync_directory(jpath.parent)

def recover_taxonomy_journal(project: Path | str) -> bool:
    """Complete an interrupted tag/category operation (roll forward).

    If a taxonomy journal exists, a trash_tag/trash_category or a metadata
    restore was interrupted by a hard kill between its file writes. The journal
    holds the intended final bytes; re-applying them is idempotent. Returns
    True if a journal was found and applied.

    Raises a ProjectStateError if a journal exists but cannot be validated or
    applied — callers must not proceed with a build, save, or mutation then. A
    journal that changed while it was being applied fails closed the same way:
    only the unchanged journal is removed, a replaced one is kept and reported.
    """
    from .archive_io import _fsync_directory, atomic_write_text, journal_bytes, journal_file_dates, set_file_dates, write_dated
    from .config import project_path, strict_json_loads
    from .contracts import ProjectStateError
    from .domain import require_contained_project_file
    from .i18n import _
    from .taxonomy import _state_text_shape_ok
    project = project_path(project)
    jpath = _taxonomy_journal_path(project)
    try:
        raw = jpath.read_text(encoding='utf-8')
    except FileNotFoundError:
        _clear_journal_recovery_guard(jpath)
        return False
    except (OSError, UnicodeDecodeError) as exc:
        raise ProjectStateError(_('A taxonomy recovery journal exists but could not be read: {error}. Manual inspection is required: {path}').format(error=exc, path=jpath))
    snapshot = raw
    try:
        parsed = strict_json_loads(raw)
    except Exception:
        raise ProjectStateError(_('A taxonomy recovery journal exists but is not valid. Manual inspection is required: {path}').format(path=jpath))
    files = parsed.get('files') if isinstance(parsed, dict) else None
    removed = parsed.get('remove', []) if isinstance(parsed, dict) else None
    if not isinstance(parsed, dict) or parsed.get('version') != 1 or parsed.get('op') not in _JOURNAL_MEMBER_RES or not isinstance(files, dict) or not isinstance(removed, list) or (dates := journal_file_dates(parsed.get('dates', {}), {name: text for name, text in files.items() if name not in removed})) is None or (data := journal_bytes(parsed, files)) is None:
        raise ProjectStateError(_('A taxonomy recovery journal exists but is not valid. Manual inspection is required: {path}').format(path=jpath))
    for name in [*files, *removed]:
        if not isinstance(name, str) or not isinstance(files.get(name, ''), str) or not _journal_member_allowed(parsed['op'], name, files, removed) or not _state_text_shape_ok(name, files.get(name, '')):
            raise ProjectStateError(_('A taxonomy recovery journal exists but is not valid. Manual inspection is required: {path}').format(path=jpath))
    # All targets are checked before the first write, not half-way through.
    targets = {name: require_contained_project_file(project, name) for name in [*files, *removed]}
    _arm_journal_recovery_guard(jpath, snapshot)
    try:
        for name, text in files.items():
            target = targets[name]
            target.parent.mkdir(parents=True, exist_ok=True)
            write_dated(target, data[name], dates[name]) if name in dates else atomic_write_text(target, text, encoding='latin-1' if name in parsed.get('latin1', []) else 'utf-8')  # Latin-1 as it was (AP-111)
        set_file_dates(targets, dates)
        for name in removed:
            targets[name].unlink(missing_ok=True)
            _fsync_directory(targets[name].parent)
    except OSError as exc:
        raise ProjectStateError(_('A taxonomy recovery journal exists but could not be applied: {error}. The journal is kept for a later attempt: {path}').format(error=exc, path=jpath))
    try:
        current = jpath.read_text(encoding='utf-8')
    except FileNotFoundError:
        _clear_journal_recovery_guard(jpath)
        return True
    except OSError as exc:
        raise ProjectStateError(_('A taxonomy recovery journal was applied but could not be re-read: {error}. It is still present and would be replayed, so no further changes are possible until it is inspected: {path}').format(error=exc, path=jpath))
    if current == snapshot:
        jpath.unlink(missing_ok=True)
        _fsync_directory(jpath.parent)
        _clear_journal_recovery_guard(jpath)
        return True
    # Same fail-closed rule as the trash journal: under the project lock only
    # a foreign writer can change this file, and success must not be reported
    # while that writer's journal stays armed for the next locked entry point.
    set_aside = _set_aside_replaced_journal(jpath)
    if set_aside is not None:
        raise ProjectStateError(_('A taxonomy recovery journal changed while it was being applied and was set aside as {path}. Another program wrote it; nothing from it was applied, and no later operation will apply it. Inspect that file, then try again.').format(path=set_aside))
    raise ProjectStateError(_('A taxonomy recovery journal changed while it was being applied and could not be moved aside: {path}. The new journal is kept unchanged. Automatic replay is blocked by {guard}; inspect or remove both files before trying again.').format(path=jpath, guard=_journal_recovery_guard_path(jpath)))

def _recover_all_journals(project: Path) -> None:
    """Recover all pending journals in the correct order (fail-closed).

    Must be called immediately after acquiring _build_process_lock, before
    any state reads or mutations. Raises RuntimeError if any journal is
    present but cannot be applied.
    """
    from .starter import recover_starter_journal
    recover_trash_op_journal(project)
    recover_taxonomy_journal(project)
    recover_settings_journal(project)
    recover_starter_journal(project)

def _recover_project_transactions(project: Path, *, for_change: bool=True) -> None:
    """Recover every pending project transaction (fail-closed).

    Must be called immediately after acquiring _build_process_lock and before any
    state read, validation or mutation. Journals come first (they only roll a
    two-file write forward), then an interrupted restore swap. Skipping the swap
    here is not merely incomplete: an unrelated operation that recreates a missing
    path - a backup syncing tags.json, a startup creating content/ - makes the
    interrupted restore undetectable for good, stranding the old state in
    .werkstatt-restore/rollback forever.

    Raises RuntimeError if anything is pending that cannot be recovered. A change
    first refuses linked data folders (require_real_project_folders); readers
    pass for_change=False, so the interface still opens to say what is wrong.
    """
    from .domain import require_real_project_folders
    from .import_rollback import finish_import_rollback, undo_unfinished_change
    from .site_build import _recover_interrupted_restore_swap
    # First: the journals left then belong to the import the rollback undoes (ST-05),
    # and so do those of an import or reset a hard stop ended (NP-01, NP-02).
    finish_import_rollback(project)
    undo_unfinished_change(project)
    if for_change:
        require_real_project_folders(project)
    _recover_all_journals(project)
    _recover_interrupted_restore_swap(project)

def _journal_recovery_guard_path(jpath: Path) -> Path:
    """Persistent evidence of the journal snapshot a recovery started from."""
    return jpath.with_name(f'{jpath.stem}.recovery-guard.json')


def _clear_journal_recovery_guard(jpath: Path) -> None:
    """Best-effort cleanup after the guarded journal no longer exists."""
    from .archive_io import _fsync_directory
    guard = _journal_recovery_guard_path(jpath)
    try:
        guard.unlink(missing_ok=True)
    except OSError:
        return
    _fsync_directory(jpath.parent)


def _arm_journal_recovery_guard(jpath: Path, snapshot: str) -> Path:
    """Persist and verify the exact journal snapshot being recovered.

    The guard is written before project files change. A killed recovery may
    safely replay the same snapshot, while a replaced journal has a different
    digest and is blocked before any later retry can apply it. This remains
    effective even when the replaced journal itself cannot be renamed because
    another process holds it open.
    """
    import hashlib
    from .contracts import ProjectStateError
    from .i18n import _
    guard = _journal_recovery_guard_path(jpath)
    digest = hashlib.sha256(snapshot.encode('utf-8')).hexdigest()
    payload = {'version': 1, 'journal': jpath.name, 'sha256': digest}
    try:
        raw = guard.read_text(encoding='utf-8')
    except FileNotFoundError:
        try:
            _durable_write_text(guard, json.dumps(payload, ensure_ascii=False))
        except OSError as exc:
            raise ProjectStateError(_('Automatic journal recovery could not create its recovery guard: {error}. Nothing was applied. Inspect the journal and try again: {path}').format(error=exc, path=jpath)) from exc
        return guard
    except (OSError, UnicodeDecodeError) as exc:
        raise ProjectStateError(_('Automatic journal recovery is blocked because its recovery guard cannot be read: {error}. Inspect or remove the journal and guard before trying again. Journal: {path}. Guard: {guard}').format(error=exc, path=jpath, guard=guard)) from exc
    try:
        recorded = json.loads(raw)
    except (json.JSONDecodeError, ValueError, TypeError, RecursionError) as exc:
        raise ProjectStateError(_('Automatic journal recovery is blocked because its recovery guard is invalid. Inspect or remove the journal and guard before trying again. Journal: {path}. Guard: {guard}').format(path=jpath, guard=guard)) from exc
    if recorded != payload:
        raise ProjectStateError(_('Automatic journal recovery is blocked because the active journal is not the snapshot recorded by the previous recovery attempt. Nothing from it was applied. Inspect or remove the journal and guard before trying again. Journal: {path}. Guard: {guard}').format(path=jpath, guard=guard))
    return guard


def _set_aside_replaced_journal(jpath: Path) -> 'Path | None':
    """Move a journal that changed mid-recovery to a quarantine name.

    A recovery guard was written before any project file changed. If the
    rename succeeds, the foreign journal is inert under its quarantine name and
    the guard is removed. If the rename fails, the guard deliberately remains:
    its digest differs from the foreign journal, so every later retry stops
    before applying that journal.
    """
    import time as _time
    from .archive_io import _fsync_directory, replace_path
    stamp = _time.strftime('%Y%m%d-%H%M%S')
    for counter in range(1, 1000):
        suffix = '' if counter == 1 else f'-{counter}'
        target = jpath.with_name(f'{jpath.stem}.rejected-{stamp}{suffix}.json')
        if target.exists():
            continue
        try:
            replace_path(jpath, target)
        except OSError:
            return None
        _fsync_directory(jpath.parent)
        _clear_journal_recovery_guard(jpath)
        return target
    return None

def _durable_write_text(path: Path, text: str) -> None:
    """Write text atomically and durably (temp -> fsync -> rename -> dir fsync)."""
    from .archive_io import _fsync_directory, replace_path
    path = Path(path)
    data = text.encode('utf-8')
    fd, tmp_name = tempfile.mkstemp(dir=str(path.parent), prefix='.' + path.name + '.', suffix='.tmp')
    tmp = Path(tmp_name)
    try:
        with os.fdopen(fd, 'wb') as handle:
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
        replace_path(tmp, path)
        _fsync_directory(path.parent)
    except BaseException:
        tmp.unlink(missing_ok=True)
        raise

def _validate_settings_journal(journal: Any) -> dict[str, str]:
    """Validate a parsed journal and return a clean {site?, css?} dict, or raise."""
    from .config import strict_json_loads
    from .theme_styles import validate_custom_css_text
    if not isinstance(journal, dict):
        raise ValueError('Settings journal is not a JSON object')
    if journal.get('version') != 1:
        raise ValueError('Settings journal has unsupported version')
    has_site = 'site' in journal
    has_css = 'css' in journal
    if not has_site and (not has_css):
        raise ValueError('Settings journal contains neither site nor css')
    clean: dict[str, str] = {}
    if has_site:
        val = journal['site']
        if not isinstance(val, str):
            raise ValueError("Settings journal 'site' field is not a string")
        if len(val) > 16 * 1024 * 1024:
            raise ValueError("Settings journal 'site' field exceeds size limit")
        try:
            parsed = strict_json_loads(val)
        except Exception:
            raise ValueError("Settings journal 'site' field is not valid JSON")
        if not isinstance(parsed, dict):
            raise ValueError("Settings journal 'site' field is not a JSON object")
        clean['site'] = val
    if has_css:
        val = journal['css']
        if not isinstance(val, str):
            raise ValueError("Settings journal 'css' field is not a string")
        if len(val) > 16 * 1024 * 1024:
            raise ValueError("Settings journal 'css' field exceeds size limit")
        validate_custom_css_text(val)
        clean['css'] = val
    return clean

def _apply_settings_journal(project: Path, journal: dict[str, str]) -> None:
    """Apply the recorded new bytes to custom.css and/or site.json (idempotent)."""
    from .archive_io import atomic_write_text
    if 'css' in journal:
        css_path = project / 'static' / 'custom.css'
        css_path.parent.mkdir(parents=True, exist_ok=True)
        atomic_write_text(css_path, journal['css'])
    if 'site' in journal:
        atomic_write_text(project / 'site.json', journal['site'])

def recover_settings_journal(project: Path | str) -> bool:
    """Complete an interrupted settings transaction (roll forward).

    If a settings journal exists, a save_site_and_css()/reset was interrupted (e.g.
    a hard process kill) between the two file writes. The journal holds the intended
    final bytes; re-applying them is idempotent and makes site.json and custom.css
    consistent again. Returns True if a journal was found and applied.

    Raises RuntimeError if a journal exists but cannot be validated or applied —
    callers must not proceed with a build, save, or reset in that case. A
    journal that changed while it was being applied fails closed the same way:
    only the unchanged journal is removed, a replaced one is kept and reported.
    """
    from .contracts import ProjectStateError
    from .archive_io import _fsync_directory
    from .config import project_path, strict_json_loads
    from .domain import require_contained_project_file
    from .i18n import _
    project = project_path(project)
    jpath = _settings_journal_path(project)
    try:
        raw = jpath.read_text(encoding='utf-8')
    except FileNotFoundError:
        _clear_journal_recovery_guard(jpath)
        return False
    except (OSError, UnicodeDecodeError) as exc:
        raise ProjectStateError(_('A settings recovery journal exists but could not be read: {error}. Manual inspection is required: {path}').format(error=exc, path=jpath))
    snapshot = raw
    try:
        parsed = strict_json_loads(raw)
    except Exception:
        raise ProjectStateError(_('A settings recovery journal exists but contains invalid JSON. Manual inspection is required: {path}').format(path=jpath))
    try:
        clean = _validate_settings_journal(parsed)
    except ValueError as ve:
        raise ProjectStateError(_('A settings recovery journal exists but is not valid: {detail}. Manual inspection is required: {path}').format(detail=ve, path=jpath))
    # Through a linked static/ the replay wrote another folder's custom.css (WGP-04).
    require_contained_project_file(project, 'static/custom.css')
    _arm_journal_recovery_guard(jpath, snapshot)
    try:
        _apply_settings_journal(project, clean)
    except OSError as exc:
        raise ProjectStateError(_('A settings recovery journal exists but could not be applied: {error}. The journal is kept for a later attempt: {path}').format(error=exc, path=jpath))
    try:
        current = jpath.read_text(encoding='utf-8')
    except FileNotFoundError:
        _clear_journal_recovery_guard(jpath)
        return True
    except OSError as exc:
        raise ProjectStateError(_('A settings recovery journal was applied but could not be re-read: {error}. It is still present and would be replayed, so no further changes are possible until it is inspected: {path}').format(error=exc, path=jpath))
    if current == snapshot:
        jpath.unlink(missing_ok=True)
        _fsync_directory(jpath.parent)
        _clear_journal_recovery_guard(jpath)
        return True
    # Same fail-closed rule as the other journals: under the project lock only
    # a foreign writer can change this file, and success must not be reported
    # while that writer's journal stays armed for the next locked entry point.
    set_aside = _set_aside_replaced_journal(jpath)
    if set_aside is not None:
        raise ProjectStateError(_('A settings recovery journal changed while it was being applied and was set aside as {path}. Another program wrote it; nothing from it was applied, and no later operation will apply it. Inspect that file, then try again.').format(path=set_aside))
    raise ProjectStateError(_('A settings recovery journal changed while it was being applied and could not be moved aside: {path}. The new journal is kept unchanged. Automatic replay is blocked by {guard}; inspect or remove both files before trying again.').format(path=jpath, guard=_journal_recovery_guard_path(jpath)))

def _commit_settings_pair(project: Path, site_text: str | None, css_text: str | None) -> None:
    """Commit site.json and/or custom.css as one crash-safe transaction.

    A roll-forward journal records the intended final bytes and is written durably
    before either file changes. If the process is hard-killed between the two writes,
    recover_settings_journal() re-applies both from the journal, so the pair is never
    left mixed (BUG-002 crash safety). On an in-process error the files are rolled
    back to their previous bytes and the journal is dropped; if that rollback also
    fails, the journal is kept (recovery will roll forward) and an explicit
    inconsistency error is raised.
    """
    from .contracts import ProjectStateError
    from .archive_io import _fsync_directory, atomic_write_bytes
    from .i18n import _
    site_path = project / 'site.json'
    css_path = project / 'static' / 'custom.css'
    old_site = site_path.read_bytes() if site_path.exists() else None
    old_css = css_path.read_bytes() if css_path.exists() else None
    journal: dict[str, Any] = {'version': 1}
    if site_text is not None:
        journal['site'] = site_text
    if css_text is not None:
        journal['css'] = css_text
    jpath = _settings_journal_path(project)
    _durable_write_text(jpath, json.dumps(journal, ensure_ascii=False))
    try:
        _apply_settings_journal(project, journal)
    except BaseException as exc:
        try:
            if css_text is not None:
                if old_css is not None:
                    atomic_write_bytes(css_path, old_css)
                else:
                    css_path.unlink(missing_ok=True)
                    _fsync_directory(css_path.parent)
            if site_text is not None:
                if old_site is not None:
                    atomic_write_bytes(site_path, old_site)
                else:
                    site_path.unlink(missing_ok=True)
                    _fsync_directory(site_path.parent)
        except OSError as rollback_exc:
            raise ProjectStateError(_('Saving the settings failed and the files could not be rolled back; custom.css and site.json may be inconsistent. Original error: {error}').format(error=exc)) from rollback_exc
        jpath.unlink(missing_ok=True)
        _fsync_directory(jpath.parent)
        raise
    jpath.unlink(missing_ok=True)
    _fsync_directory(jpath.parent)

@_synchronized
def save_site_and_css(project: Path | str, config: dict[str, Any], css_to_write: str | None, drawn_from: dict[str, Any] | None=None) -> None:
    """Save site settings and custom.css as one crash-safe, all-or-nothing unit.

    Both files must agree (a build reads both). They are committed through a
    roll-forward settings journal so that even a hard process kill between the two
    writes cannot leave a mixed pair (BUG-002); recover_settings_journal() completes
    an interrupted commit on the next start/build/save. The commit runs under the
    cross-process build lock so a concurrent CLI build never captures a mixed
    snapshot (CONC-001). ``css_to_write`` is ``None`` when the caller sent no
    stylesheet, leaving custom.css untouched.
    """
    from .config import _compute_site_document, project_path
    from .locking import _build_process_lock
    from .theme_styles import validate_custom_css_text
    project = project_path(project)
    with _build_process_lock(project):
        _recover_project_transactions(project)
        site_text = _compute_site_document(project, config, drawn_from=drawn_from)
        _refuse_new_route_conflicts(project, json.loads(site_text))
        css_text = validate_custom_css_text(css_to_write) if css_to_write is not None else None
        from .settings_merge import trash_settlement
        trash, dates = trash_settlement(project, json.loads(site_text))  # the trash forgets the items back in their menu, saved with them (AP-92)
        _commit_taxonomy_operation(project, {'site.json': site_text, **({} if css_text is None else {'static/custom.css': css_text}), **trash}, op='settings', dates=dates) if trash else _commit_settings_pair(project, site_text, css_text)

def _refuse_new_route_conflicts(project: Path, new_config: dict[str, Any]) -> None:
    """Refuse new URL collisions (F-11) and posts on reserved system paths (ES-6).

    The build refuses the first anyway; saving it first said "saved" and left
    the website unbuildable until the folders were changed back. Only conflicts
    the save adds count: one that already existed (saved before this check, or
    caused by a post) must not block unrelated settings."""
    from .config import read_site_config
    from .content import load_pages, load_posts, public_pages, public_posts
    from .i18n import _
    from .routing import posts_on_system_paths
    from .site_build import route_collisions
    from .taxonomy import config_with_tag_registry
    posts = load_posts(project)
    due_posts = public_posts(posts, later=True)  # scheduled posts as they will be on their day (AP-50, AP-52)
    pages = public_pages(load_pages(project))

    def conflicts(cfg: dict[str, Any]) -> list[str]:
        return route_collisions(config_with_tag_registry(cfg, project), due_posts, pages) + posts_on_system_paths(cfg, posts)
    before = set(conflicts(read_site_config(project)))
    added = [item for item in conflicts(new_config) if item not in before]
    if added:
        raise ValueError(_('Not saved: the structure would create URL conflicts.') + ' ' + ' '.join(added[:5]))
ALLOWED_UPLOAD_IMAGE_EXTENSIONS = SAFE_PUBLIC_IMAGE_EXTENSIONS
ALLOWED_UPLOAD_DOWNLOAD_EXTENSIONS = SAFE_PUBLIC_DOWNLOAD_EXTENSIONS

def _looks_like_allowed_image(suffix: str, data: Any) -> bool:
    """Bytes, a binary file or a descriptor (read through a copy of it) that hold a picture of their kind."""
    from .image_sizes import plausible_image
    if not isinstance(data, (int, Path)):
        return plausible_image(suffix, data)
    with (data.open('rb') if isinstance(data, Path) else os.fdopen(os.dup(data), 'rb')) as handle:
        return plausible_image(suffix, handle)

class _UploadSource:
    """A path upload, held open from its check until it is stored.

    Checking a path and then opening it again by name are two different files
    as soon as something replaces it in between - a download finishing, an
    export being rewritten, another program swapping the name. One descriptor
    makes the bytes that were checked the bytes that get stored.
    """

    def __init__(self, path: Path) -> None:
        from .i18n import _
        self.path = Path(path)
        self.fd: int | None = None
        # O_NOFOLLOW refuses a symlink in the same call that opens the file, so
        # there is no window between asking and opening. Windows has no such
        # flag; the is_symlink() check before this stays the guard there.
        flags = os.O_RDONLY | getattr(os, 'O_NOFOLLOW', 0) | getattr(os, 'O_BINARY', 0)
        try:
            fd = os.open(str(self.path), flags)
        except OSError as exc:
            if exc.errno in {errno.ELOOP, getattr(errno, 'EMLINK', errno.ELOOP)}:
                raise ValueError(_('Upload source file must not be a symlink.')) from exc
            raise
        try:
            info = os.fstat(fd)
            if not stat.S_ISREG(info.st_mode):
                raise ValueError(_('Upload data must be transferred in binary form.'))
        except BaseException:
            os.close(fd)
            raise
        self.fd = fd
        self.size = info.st_size

    def head(self, count: int = 64) -> bytes:
        os.lseek(self.fd, 0, os.SEEK_SET)
        return os.read(self.fd, count)

    def rewind(self) -> None:
        os.lseek(self.fd, 0, os.SEEK_SET)

    def read(self, count: int) -> bytes:
        return os.read(self.fd, count)

    def close(self) -> None:
        """Close once; callers release in a finally block and may repeat it."""
        if self.fd is not None:
            os.close(self.fd)
            self.fd = None


@_synchronized
def _validated_upload(project: Path, kind: str, filename: str, data: 'bytes | bytearray | str | os.PathLike') -> tuple[Path, str, '_UploadSource | None', bytes]:
    """Check one upload and answer with project, folder, source file and payload.

    Shared by the copying and the consuming entry point so both apply exactly
    the same rules: a file accepted through one route must be accepted through
    the other, and the size limit is the one a backup member may reach, so
    nothing enters a project that would make its backups fail.

    The payload comes back as immutable bytes. A caller-owned bytearray could
    otherwise still grow between this check and the write, and the project
    would end up holding more than was ever measured. A path comes back as an
    open _UploadSource for the same reason: what was checked is what is stored.

    The caller owns that source and has to close() it.
    """
    from .config import project_path
    from .domain import sanitize_filename
    from .i18n import _
    from .limits import MAX_PROJECT_FILE_BYTES, MIB
    project = project_path(project)
    kind = 'downloads' if kind == 'download' else 'images'
    safe = sanitize_filename(filename)
    suffix = Path(safe).suffix.lower()
    source: _UploadSource | None = None
    payload = b''
    if isinstance(data, (bytes, bytearray)):
        payload = bytes(data)
        size = len(payload)
        head = payload[:64]
    elif isinstance(data, (str, os.PathLike)) and Path(data).is_file():
        if Path(data).is_symlink():
            raise ValueError(_('Upload source file must not be a symlink.'))
        source = _UploadSource(Path(data))
        size = source.size
        head = b''
    else:
        raise ValueError(_('Upload data must be transferred in binary form.'))
    try:
        # Reading the header is itself an I/O operation and can fail; before it
        # sat outside this guard, and every failed read leaked its descriptor.
        if source is not None:
            head = source.head()
        if not size:
            raise ValueError(_('The file is empty.'))
        if size > MAX_PROJECT_FILE_BYTES:
            raise OverflowError(_('The file is too large. Maximum allowed: {mb} MB per file.').format(mb=MAX_PROJECT_FILE_BYTES // MIB))
        if kind == 'images':
            if suffix not in ALLOWED_UPLOAD_IMAGE_EXTENSIONS:
                raise ValueError(_('Image upload only allows JPG, PNG, GIF, WebP or AVIF.'))
            if not _looks_like_allowed_image(suffix, source.fd if source is not None else payload):
                raise ValueError(_('The file does not match the allowed image format.'))
        elif suffix not in ALLOWED_UPLOAD_DOWNLOAD_EXTENSIONS:
            raise ValueError(_('Download file type not allowed. Allowed: {types}.').format(types=', '.join(sorted(s[1:].upper() for s in ALLOWED_UPLOAD_DOWNLOAD_EXTENSIONS))))
    except BaseException:
        if source is not None:
            source.close()
        raise
    return (project, kind, source, payload)

@_synchronized
def _store_upload(project: Path, kind: str, filename: str, data: bytes, source: '_UploadSource | None', *, consume_source: bool) -> str:
    from .application import unique_media_target
    from .archive_io import atomic_write_bytes
    from .archives import require_backup_room
    from .config import _portable_note_created
    from .domain import require_contained_path, sanitize_filename
    from .locking import _build_process_lock
    from .taxonomy import ensure_state_files_valid_for_mutation
    safe = sanitize_filename(filename)
    with _build_process_lock(project):
        _recover_project_transactions(project)
        ensure_state_files_valid_for_mutation(project)
        target_dir = project / 'static' / kind
        require_contained_path(project, target_dir, target_dir)
        target_dir.mkdir(parents=True, exist_ok=True)
        target = unique_media_target(project, target_dir / safe)
        require_contained_path(project, target_dir, target)
        require_backup_room(project, {target.relative_to(project).as_posix(): len(data) if source is None else source.size})
        if source is None:
            atomic_write_bytes(target, data)
        elif consume_source:
            _consume_into_place(source, target, kind, Path(safe).suffix.lower())
        else:
            _copy_upload_into_place(source, target, kind, Path(safe).suffix.lower())
        _portable_note_created(target)
        return f'/{kind}/{target.name}'


def _discard_arrival(target: Path) -> None:
    """Remove whatever arrived under the target name, folder or not.

    unlink() raises on a directory, and that refusal used to escape as an
    unexpected error while the directory stayed behind under a media name."""
    try:
        if target.is_dir() and (not target.is_symlink()):
            shutil.rmtree(target, ignore_errors=True)
        else:
            target.unlink(missing_ok=True)
    except OSError:
        pass


def _require_unchanged_target(target: Path, fd: int) -> None:
    """Refuse unless the target name still leads to the checked descriptor.

    Both sides are looked at after the move and inside the media folder, so
    this says nothing about how the file got there - an upload that crossed a
    filesystem boundary and was copied passes just as a renamed one does."""
    from .i18n import _
    try:
        named = os.lstat(target)
    except OSError as exc:
        raise ValueError(_('Only a temporary upload file of this project can be taken over.')) from exc
    checked = os.fstat(fd)
    if (named.st_dev, named.st_ino) != (checked.st_dev, checked.st_ino):
        raise ValueError(_('Only a temporary upload file of this project can be taken over.'))


def _consume_into_place(source: '_UploadSource', target: Path, kind: str, suffix: str) -> None:
    """Take over the staged file, then check what actually arrived.

    The move goes by name, so a swap between check and move would hand the
    project something nobody validated. Asking afterwards whether the same
    inode arrived answers the wrong question twice over: it says yes to a file
    rewritten in place under that inode, and no to an ordinary upload that
    crossed a filesystem boundary, where a move is a copy with a new inode.

    So the arrival is judged the way the copying path judges its copy - on what
    it contains. It is opened once, without following a link, and type, size,
    emptiness and image header are read from that descriptor; the private mode
    is set through it as well, so no swap in the last moment can redirect the
    change to a file outside the project.
    """
    from .archive_io import _fsync_directory
    from .i18n import _
    from .limits import MAX_PROJECT_FILE_BYTES, MIB
    # Windows refuses to rename an open file, and the arrival is checked on its
    # own merits now, so nothing is lost by releasing the source first.
    source.close()
    # Within one filesystem a move is a rename and either happens or does not.
    # Across a boundary it copies, and a copy can die halfway - a full volume,
    # a disconnected drive - which used to leave the fragment in the project as
    # a media file that gets listed, published and backed up.
    try:
        shutil.move(str(source.path), str(target))
    except BaseException:
        _discard_arrival(target)
        raise
    flags = os.O_RDWR | getattr(os, 'O_NOFOLLOW', 0) | getattr(os, 'O_BINARY', 0)
    try:
        fd = os.open(str(target), flags)
    except OSError as exc:
        _discard_arrival(target)
        raise ValueError(_('Only a temporary upload file of this project can be taken over.')) from exc
    try:
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode):
            raise ValueError(_('Upload data must be transferred in binary form.'))
        if not info.st_size:
            raise ValueError(_('The file is empty.'))
        if info.st_size > MAX_PROJECT_FILE_BYTES:
            raise OverflowError(_('The file is too large. Maximum allowed: {mb} MB per file.').format(mb=MAX_PROJECT_FILE_BYTES // MIB))
        if kind == 'images' and (not _looks_like_allowed_image(suffix, fd)):
            raise ValueError(_('The file does not match the allowed image format.'))
        # Uploaded media is user data like everything else in the project; the
        # published copy under public/ is what gets the readable mode.
        try:
            if hasattr(os, 'fchmod'):
                os.fchmod(fd, 0o600)
            else:
                os.chmod(target, 0o600)
        except OSError:
            pass
        # Across a boundary the arrival is fresh data and needs its own sync
        # before the upload is confirmed. Windows flushes only a descriptor
        # with write access, hence O_RDWR above (HB-52).
        os.fsync(fd)
        # Same durability as the copying path: the directory entry has to reach
        # the disk too, or an abrupt power loss can drop an upload already
        # confirmed.
        _fsync_directory(target.parent)
        # The last word before success is reported: the name still has to lead
        # to the file that was checked. Nothing can make the window disappear -
        # a swap can always follow the last look - so this stands as late as it
        # can, and success is at least never reported for a name that by then
        # points somewhere else entirely.
        _require_unchanged_target(target, fd)
    except BaseException:
        os.close(fd)
        _discard_arrival(target)
        raise
    os.close(fd)


def _copy_upload_into_place(source: '_UploadSource', target: Path, kind: str, suffix: str) -> None:
    """Copy the checked file in chunks, then put it in place atomically.

    Reading from the descriptor the check was made on, rather than opening the
    path again, means a source that gets replaced or relinked in the meantime
    cannot substitute a different file. What a descriptor cannot prevent is the
    same file being rewritten in place, so every rule is applied a second time
    to the bytes that really arrived: the size is counted while copying, and
    the header of the copy has to match the file type again. Whatever ends up
    in the project has passed the checks - a source that is still being written
    or was emptied meanwhile is refused rather than half-stored.
    """
    from .archive_io import _durable_replace
    from .i18n import _
    from .limits import MAX_PROJECT_FILE_BYTES, MIB
    fd, tmp_name = tempfile.mkstemp(dir=str(target.parent), prefix='.werkstatt-upload-', suffix='.tmp')
    tmp = Path(tmp_name)
    try:
        copied = 0
        source.rewind()
        with os.fdopen(fd, 'wb') as out:
            while True:
                chunk = source.read(1024 * 1024)
                if not chunk:
                    break
                copied += len(chunk)
                if copied > MAX_PROJECT_FILE_BYTES:
                    raise OverflowError(_('The file is too large. Maximum allowed: {mb} MB per file.').format(mb=MAX_PROJECT_FILE_BYTES // MIB))
                out.write(chunk)
            if not copied:
                raise ValueError(_('The file is empty.'))
            out.flush()
            if kind == 'images' and (not _looks_like_allowed_image(suffix, tmp)):
                raise ValueError(_('The file does not match the allowed image format.'))
            os.fsync(out.fileno())
        # Same durability as every other atomic write in the project: the file
        # data alone is not enough, the directory entry has to reach the disk
        # too, or an abrupt power loss can drop a confirmed upload.
        _durable_replace(tmp, target)
    except BaseException:
        tmp.unlink(missing_ok=True)
        raise


def _require_own_staged_upload(project: Path, source: Path) -> None:
    """Refuse anything that is not a plain file directly in .werkstatt-tmp."""
    from .i18n import _
    staging = project / '.werkstatt-tmp'
    if source.is_symlink() or staging.is_symlink():  # a linked staging folder is outside (SEC-03)
        raise ValueError(_('Upload source file must not be a symlink.'))
    try:
        resolved = source.resolve(strict=True)
        home = staging.resolve(strict=True)
    except OSError as exc:
        raise ValueError(_('Only a temporary upload file of this project can be taken over.')) from exc
    if resolved.parent != home or not resolved.is_file():
        raise ValueError(_('Only a temporary upload file of this project can be taken over.'))


def upload_file(project: Path | str, kind: str, filename: str, data: 'bytes | bytearray | str | os.PathLike') -> str:
    """Store upload data in the project without consuming a caller's file.

    A path used to be moved, so uploading a picture from a folder of one's own
    made it disappear from there. Callers keep what they own; Werkstatt takes
    ownership only of files it created itself, through
    consume_uploaded_tempfile().
    """
    project, kind, source, payload = _validated_upload(Path(project) if not isinstance(project, Path) else project, kind, filename, data)
    try:
        return _store_upload(project, kind, filename, payload, source, consume_source=False)
    finally:
        if source is not None:
            source.close()


def consume_uploaded_tempfile(project: Path | str, kind: str, filename: str, temp_path: Path | str) -> str:
    """Take over a temporary upload file Werkstatt itself wrote.

    The HTTP layer streams a request body into .werkstatt-tmp inside the
    project, so the temporary file and its destination share a filesystem and
    the handover is a rename instead of a second copy of up to 500 MB.

    Only a file lying directly in that folder is accepted. This function moves
    what it is given, so anything else would be a caller's own file vanishing
    from where it belongs - the very thing upload_file() was fixed to stop.
    """
    from .config import project_path
    from .i18n import _
    staged = Path(temp_path)
    _require_own_staged_upload(project_path(project), staged)
    project, kind, source, _payload = _validated_upload(Path(project) if not isinstance(project, Path) else project, kind, filename, staged)
    if source is None:
        raise ValueError(_('Upload data must be transferred in binary form.'))
    try:
        return _store_upload(project, kind, filename, b'', source, consume_source=True)
    finally:
        source.close()
