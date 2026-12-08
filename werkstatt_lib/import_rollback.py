# SPDX-License-Identifier: AGPL-3.0-only
# Werkstatt – © 2026 Jools – https://kjojo.de
# GNU AGPL v3 with additional terms under section 7, see LICENSE
"""Putting the project back from the safety backup of a failed import or reset.

The rollback first unpacks the backup completely, then writes down what it is
going to install, and only then exchanges the data folders. What it wrote down
lets every later entry finish an exchange a hard stop interrupted: a killed
process left site.json and the posts in a hidden folder, and the next start
showed an empty project without a word about it (ST-05).
"""
from __future__ import annotations

import json
import os
import shutil
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator


ROLLBACK_FOLDER = '.werkstatt-import-rollback'
_PLAN_NAME = 'plan.json'
# An import or reset between its safety backup and its end. A hard stop runs
# no exception handler: the half done change stayed, posts gone or half
# imported (NP-01, NP-02). The mark stays then, and the next entry puts the
# project back from that backup. A change of this process under way is not
# undone by the entries it makes itself (the lock lets its own thread in).
PENDING_CHANGE_FILE = '.werkstatt-change-pending.json'
_CHANGES_UNDER_WAY: set[str] = set()
# The website a reset replaces, kept until the reset is done (set_public_aside).
PUBLIC_SET_ASIDE = '.werkstatt-reset-public'
# An applied import's preview, kept until the import is done (record_import).
PREVIEW_SET_ASIDE = '.werkstatt-applied-'


@contextmanager
def undone_unless_finished(project: Path, backup_file: str, **beside: Any) -> Iterator[None]:
    """beside: what the change touches beside the project data, for its undoing
    (_undo_beside_data): public - whether a website was there; preview - the
    token of the import; report - the report it writes (note_pending_change)."""
    key = str(project.resolve())
    note_pending_change(project, {'version': 1, 'backup': backup_file, **beside}, fresh=True)
    _CHANGES_UNDER_WAY.add(key)
    try:
        yield
        _forget_pending_change(project)
    finally:
        _CHANGES_UNDER_WAY.discard(key)


def note_pending_change(project: Path, fields: dict[str, Any], fresh: bool = False) -> None:
    from .persistence import _durable_write_text
    _durable_write_text(project / PENDING_CHANGE_FILE, json.dumps({**({} if fresh else _pending_change(project)), **fields}, ensure_ascii=False) + '\n')


def _pending_change(project: Path) -> dict[str, Any]:
    try:
        data = json.loads((project / PENDING_CHANGE_FILE).read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def _forget_pending_change(project: Path) -> None:
    from .archive_io import _fsync_directory
    mark = project / PENDING_CHANGE_FILE
    if _present(mark):
        mark.unlink(missing_ok=True)
        _fsync_directory(project)


def set_public_aside(project: Path) -> None:
    """Move the website a reset rebuilds out of the way, by name only."""
    from .archive_io import _fsync_directory, replace_path
    drop_public_set_aside(project)
    if _present(project / 'public'):
        replace_path(project / 'public', project / PUBLIC_SET_ASIDE)
        _fsync_directory(project)


def drop_public_set_aside(project: Path) -> None:
    kept = project / PUBLIC_SET_ASIDE
    if kept.is_symlink():
        kept.unlink(missing_ok=True)
    elif kept.exists():
        shutil.rmtree(kept, ignore_errors=True)


def _undo_beside_data(project: Path) -> None:
    """What a change that is undone did beside the project data, as its mark
    says: the website a reset set aside takes its place again, and with none
    there before, none stays (V-03); an import's report goes and its preview
    comes back. Each step can be run again after a stop."""
    from .archive_io import _fsync_directory, replace_path
    from .domain import sanitize_filename
    beside, public, imports = _pending_change(project), project / 'public', project / 'imports'
    if 'public' in beside and (_present(project / PUBLIC_SET_ASIDE) or beside['public'] is False):
        if public.is_symlink():
            public.unlink()
        elif _present(public):
            shutil.rmtree(public)
        if _present(project / PUBLIC_SET_ASIDE):
            replace_path(project / PUBLIC_SET_ASIDE, public)
    report, token = str(beside.get('report') or ''), str(beside.get('preview') or '')
    if report and report == sanitize_filename(report) and report.endswith('.report.json'):
        (imports / report).unlink(missing_ok=True)
    if token and token == sanitize_filename(token) and _present(imports / (PREVIEW_SET_ASIDE + token)) and not _present(imports / token):
        replace_path(imports / (PREVIEW_SET_ASIDE + token), imports / token)
    _fsync_directory(project)


def drop_previews_set_aside(project: Path) -> None:
    """The previews of imports that are done."""
    try:
        entries = list((project / 'imports').iterdir())
    except OSError:
        return
    for entry in entries:
        if entry.name.startswith(PREVIEW_SET_ASIDE) and not entry.is_symlink():
            shutil.rmtree(entry, ignore_errors=True)


def undo_unfinished_change(project: Path) -> None:
    """Put the project back from the safety backup of a change a hard stop
    ended - and a website a reset had already rebuilt; the rollback is the one
    a failing change runs, and it forgets the mark when it is done. What a
    change that was done set aside is no longer needed."""
    from .contracts import ProjectStateError
    from .i18n import _
    mark = project / PENDING_CHANGE_FILE
    if str(project.resolve()) in _CHANGES_UNDER_WAY:
        return
    if not _present(mark):
        drop_public_set_aside(project)
        drop_previews_set_aside(project)
        return
    try:
        backup = json.loads(mark.read_text(encoding='utf-8')).get('backup')
    except (OSError, ValueError, AttributeError):
        backup = None
    if not isinstance(backup, str) or not backup:
        raise ProjectStateError(_('An interrupted import or reset could not be undone: {file} names no safety backup.').format(file=mark))
    _rollback_import_from_backup(project, backup)


def _discard_pending_journals(project: Path) -> list[str]:
    """Forget every roll-forward journal after the project data was restored
    from a backup: the backup is the truth then, and a journal of the failed
    operation would replay that operation at the next recovery (W02)."""
    from .persistence import _TAXONOMY_JOURNAL_NAME, _settings_journal_path, _trash_op_journal_path
    removed: list[str] = []
    for path in (_settings_journal_path(project), _trash_op_journal_path(project), project / _TAXONOMY_JOURNAL_NAME):
        if path.exists() or path.is_symlink():
            path.unlink(missing_ok=True)
            removed.append(path.name)
    return removed


def _present(path: Path) -> bool:
    return path.exists() or path.is_symlink()


def _rollback_import_from_backup(project: Path | str, backup_file: str) -> None:
    """Restore mutable project data from an import safety backup without a second backup.

    Imports do not rebuild ``public/`` automatically, so rollback leaves the last
    public build untouched; what the change did beside the data (its mark) is undone
    first. The safety backup itself and the import preview remain available for
    inspection or retry.
    """
    from .archive_io import _atomic_copy_zip_member, _fsync_directory_tree, _safe_zip, keeps_file_date
    from .archives import validate_archive_member, validate_restore_archive
    from .config import project_path
    from .contracts import ProjectStateError
    from .domain import sanitize_filename
    from .i18n import _
    from .import_storage import set_aside_rollback_leftover
    from .media import DATA_FILES, DATA_ROOTS
    from .persistence import _durable_write_text
    project = project_path(project)
    # Beside the data first: the rollback forgets the mark when it is done.
    _undo_beside_data(project)
    safe = sanitize_filename(backup_file or '')
    source = project / 'backups' / safe
    if not safe.endswith('.zip') or not source.is_file():
        raise ProjectStateError(_('The safety backup for the import rollback was not found.'))
    validate_restore_archive(source)
    temp = project / ROLLBACK_FOLDER
    # An exchange an earlier rollback began is finished first; what is left
    # of one goes to backups/, never away (N9-2).
    finish_import_rollback(project)
    if temp.exists():
        set_aside_rollback_leftover(project, temp)
    stage = temp / 'stage'
    stage.mkdir(parents=True, exist_ok=True)
    (temp / 'previous').mkdir(parents=True, exist_ok=True)
    with _safe_zip(source) as zf:
        for info in zf.infolist():
            rel = validate_archive_member(info.filename, backup=True)
            if rel.as_posix() == 'manifest.json':
                continue
            target = stage / rel
            target.resolve().relative_to(stage.resolve())
            if info.is_dir():
                target.mkdir(parents=True, exist_ok=True)
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            _atomic_copy_zip_member(zf, info.filename, target, keep_date=keeps_file_date(rel))
    # Durable before the plan that relies on it, the plan before the first move.
    _fsync_directory_tree(stage)
    install = [rel for rel in [*DATA_ROOTS, *DATA_FILES] if _present(stage / rel)]
    _durable_write_text(temp / _PLAN_NAME, json.dumps({'version': 1, 'backup': safe, 'install': install}, ensure_ascii=False) + '\n')
    finish_import_rollback(project)
    _forget_pending_change(project)


def _backup_roots(project: Path, backup: str) -> 'dict[str, dict[str, Any]] | None':
    """The data folders and files of the safety backup a plan names, each with
    the size and checksum of the files in it, or None when it cannot be read."""
    from .archive_io import _safe_zip
    from .archives import validate_archive_member
    from .domain import sanitize_filename
    from .media import DATA_FILES, DATA_ROOTS
    if not isinstance(backup, str) or not backup.endswith('.zip') or sanitize_filename(backup) != backup:
        return None
    roots: dict[str, dict[str, Any]] = {}
    try:
        with _safe_zip(project / 'backups' / backup) as zf:
            for info in zf.infolist():
                rel = validate_archive_member(info.filename, backup=True)
                if rel.parts and rel.parts[0] in {*DATA_ROOTS, *DATA_FILES}:
                    files = roots.setdefault(rel.parts[0], {})
                    if not info.is_dir():
                        files[rel.as_posix()] = (info.file_size, info.CRC)
    except Exception:
        return None
    return roots


def _read_plan(project: Path, path: Path) -> 'dict[str, Any] | None':
    """The plan of a rollback, or None when it cannot be trusted. What it is
    going to install must be what its safety backup holds: a plan with an
    emptied list was taken, and the next entry put the data folders away
    with nothing in their place (PN-8)."""
    from .config import strict_json_loads
    from .media import DATA_FILES, DATA_ROOTS
    try:
        plan = strict_json_loads(path.read_text(encoding='utf-8'))
    except (OSError, UnicodeDecodeError, ValueError):
        return None
    install = plan.get('install') if isinstance(plan, dict) and plan.get('version') == 1 else None
    if not isinstance(install, list) or not all(isinstance(rel, str) and rel in {*DATA_ROOTS, *DATA_FILES} for rel in install):
        return None
    if not isinstance(plan.get('returning', False), bool):
        return None
    roots = _backup_roots(project, plan.get('backup'))
    if roots is None or set(roots) != set(install) or len(install) != len(set(install)):
        return None
    return {'install': install, 'returning': plan.get('returning', False), 'roots': roots}


def _is_backup_copy(project: Path, rel: str, files: dict[str, Any]) -> bool:
    """Whether the active data folder or file is the copy from the backup:
    the files a backup takes, each the same size with the same checksum."""
    import zlib
    from .import_storage import backup_takes
    current = project / rel
    found: list[Path] = []
    if current.is_file() and not current.is_symlink():
        found = [current]
    elif current.is_dir() and not current.is_symlink():
        for folder, _dirs, names in os.walk(current):
            found.extend(Path(folder) / name for name in names)
    else:
        return False
    found = [path for path in found if backup_takes(path.relative_to(project), path)]
    if {path.relative_to(project).as_posix() for path in found} != set(files):
        return False
    for path in found:
        crc = 0
        with path.open('rb') as handle:
            for block in iter(lambda: handle.read(1 << 20), b''):
                crc = zlib.crc32(block, crc)
        if (path.stat().st_size, crc) != tuple(files[path.relative_to(project).as_posix()]):
            return False
    return True


def finish_import_rollback(project: Path) -> None:
    """Finish an exchange of the data folders a rollback wrote its plan for.

    Each data folder and file goes to previous/ and its copy from the backup
    takes its place; what was exchanged already is not touched again, so a
    stop at any point, here too, is finished by the next call. Then the plan
    says so, and the files the backup leaves out on purpose come back from
    previous/ (N9-1) in a step of their own: a stop while they came back left
    a folder the exchange took for a second one, and every entry stopped at
    "pages twice" (PN-3). The workspace goes last. What cannot be done stops
    every caller with the folder that holds the data (fail-closed), as an
    interrupted restore does."""
    from .archive_io import _fsync_directory, replace_path
    from .contracts import ProjectStateError
    from .i18n import _
    from .import_storage import return_files_backups_leave_out, set_aside_rollback_leftover
    from .media import DATA_FILES, DATA_ROOTS
    from .persistence import _durable_write_text
    from .restore import _holds_entries
    temp = project / ROLLBACK_FOLDER
    plan_path = temp / _PLAN_NAME
    if not _present(plan_path):
        # Stopped while unpacking: nothing was exchanged, and the unpacked copy
        # of the backup is all there is. Anything in previous/ stays (N9-2).
        if not temp.is_dir() or temp.is_symlink():
            return
        held = temp / 'previous'
        if not _holds_entries(held):
            shutil.rmtree(temp, ignore_errors=True)
            return
        # Held data without a plan: what the project lacks of it is a person's
        # to look at, before an empty project is shown (PN-9); the rest stays
        # visible in backups/.
        lacking = [rel for rel in [*DATA_ROOTS, *DATA_FILES] if _present(held / rel) and not _present(project / rel)]
        if lacking:
            raise ProjectStateError(_('The import could not be rolled back completely: {error}. The previous project data is kept in {folder}.').format(error=', '.join(f'missing {rel}' for rel in lacking), folder=temp))
        set_aside_rollback_leftover(project, temp)
        return
    plan = _read_plan(project, plan_path)
    if plan is None:
        raise ProjectStateError(_('The import could not be rolled back completely: {error}. The previous project data is kept in {folder}.').format(error=_PLAN_NAME, folder=temp))
    install = plan['install']
    stage, previous = temp / 'stage', temp / 'previous'
    errors: list[str] = []
    for rel in [] if plan['returning'] else [*DATA_ROOTS, *DATA_FILES]:
        current, held, staged = project / rel, previous / rel, stage / rel
        to_install = rel in install and _present(staged)
        if rel in install and not to_install:
            # Exchanged before the stop - if what stands there is the copy from
            # the backup. A copy gone from stage/ took the data of the failed
            # import for it, and the workspace went (PN-10).
            if not _present(current):
                errors.append(f'missing {rel}')
            elif not _is_backup_copy(project, rel, plan['roots'][rel]):
                errors.append(f'missing {rel} in {stage.name}')
            continue
        try:
            if _present(current):
                if _present(held):
                    # Made again after the stop: an empty folder can go, anything else is for a person to look at.
                    if not (current.is_dir() and not current.is_symlink() and not any(current.iterdir())):
                        errors.append(f'{rel} twice')
                        continue
                    current.rmdir()
                else:
                    held.parent.mkdir(parents=True, exist_ok=True)
                    replace_path(current, held)
            if to_install:
                current.parent.mkdir(parents=True, exist_ok=True)
                replace_path(staged, current)
        except OSError as exc:
            errors.append(f'{rel}: {exc}')
    if errors:
        raise ProjectStateError(_('The import could not be rolled back completely: {error}. The previous project data is kept in {folder}.').format(error='; '.join(errors), folder=temp))
    if not plan['returning']:
        _fsync_directory(project)
        _discard_pending_journals(project)
        raw = json.loads(plan_path.read_text(encoding='utf-8'))
        _durable_write_text(plan_path, json.dumps({**raw, 'returning': True}, ensure_ascii=False) + '\n')
    # Last, so no later failure undoes the folders they were put back into.
    left = return_files_backups_leave_out(project, previous)
    if left:
        kept = set_aside_rollback_leftover(project, temp)
        raise ProjectStateError(_('The import was rolled back, but files the backup does not hold could not be put back: {files}. They are kept in {folder}.').format(files=', '.join(left[:5]), folder=kept))
    shutil.rmtree(temp, ignore_errors=True)
