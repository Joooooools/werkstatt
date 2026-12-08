# SPDX-License-Identifier: AGPL-3.0-only
# Werkstatt – © 2026 Jools – https://kjojo.de
# GNU AGPL v3 with additional terms under section 7, see LICENSE
"""Transactional backup restore and interrupted-restore recovery."""

from __future__ import annotations


import json


import os

import shutil
import stat


import threading

import zipfile


from pathlib import Path
from typing import Any


from .locking import _synchronized

RESTORE_PHASE_ROLLBACK = 'rollback'
RESTORE_PHASE_INSTALL = 'install'
RESTORE_PHASE_DONE = 'done'
RESTORE_PHASE_PRESERVED = 'preserved'
RESTORE_SWAP_PHASES = {RESTORE_PHASE_ROLLBACK, RESTORE_PHASE_INSTALL, RESTORE_PHASE_DONE, RESTORE_PHASE_PRESERVED}
_RESTORE_SWAP_OWNER = threading.local()

def _restore_swap_state_path(project: Path) -> Path:
    return project / '.werkstatt-restore' / 'swap-state.json'

def _write_restore_swap_phase(project: Path, phase: str, rollback_names: 'list[str] | None'=None) -> None:
    """Record the swap phase durably, before the step it describes starts.

    For phase "install" the exact set of paths that phase 1 moved into rollback/
    is recorded too. Recovery deletes the project paths that are NOT in that set,
    so it must know the set instead of inferring it from whatever happens to lie
    in rollback/ at the time - an emptied rollback/ would otherwise mean "delete
    everything".
    """
    from .persistence import _durable_write_text
    path = _restore_swap_state_path(project)
    path.parent.mkdir(parents=True, exist_ok=True)
    state: dict[str, Any] = {'version': 1, 'phase': phase}
    if rollback_names is not None:
        state['rollback'] = list(rollback_names)
    _durable_write_text(path, json.dumps(state, ensure_ascii=False) + '\n')

def _read_restore_swap_state(project: Path) -> 'dict[str, Any] | None':
    """Return the validated swap state, or None when it cannot be trusted.

    Only a fully validated marker may authorize a recovery action. Guessing a
    phase is not a safe fallback: phase "rollback" replaces every active path
    that has a copy in rollback/, which silently undoes an already committed
    restore. Callers must treat None as "we do not know" and stay non-destructive.
    """
    from .config import strict_json_loads
    from .media import DATA_FILES, DATA_ROOTS
    try:
        raw = _restore_swap_state_path(project).read_text(encoding='utf-8')
    except (OSError, UnicodeDecodeError):
        return None
    try:
        parsed = strict_json_loads(raw)
    except Exception:
        return None
    if not isinstance(parsed, dict) or parsed.get('version') != 1:
        return None
    phase = parsed.get('phase')
    if not isinstance(phase, str) or phase not in RESTORE_SWAP_PHASES:
        return None
    names: list[str] = []
    if phase == RESTORE_PHASE_INSTALL:
        recorded = parsed.get('rollback')
        known = {*DATA_ROOTS, *DATA_FILES}
        if not isinstance(recorded, list) or not all((isinstance(n, str) and n in known for n in recorded)):
            return None
        names = list(recorded)
    return {'phase': phase, 'rollback': names}
RESTORE_WORKSPACE_PAYLOAD_DIRS = ('rollback', 'stage', 'upload')
RESTORE_ARCHIVE_RECEIPT_NAME = 'archived-to.txt'

def _leftover_archive_path(restore_dir: Path) -> Path | None:
    """Where a workspace was archived already, or None if it still has to be.

    A workspace that cannot be removed blocks every project operation, and each
    of those operations tries to get rid of it again. Without this receipt every
    one of them copies the whole replaced project into backups/ once more,
    quietly filling the disk while the user is looking at an error message.

    The receipt lives inside the workspace, so a removal attempt destroys it: it
    must be read before that attempt and written back after it.
    """
    try:
        recorded = (restore_dir / RESTORE_ARCHIVE_RECEIPT_NAME).read_text(encoding='utf-8').strip()
    except OSError:
        return None
    if not recorded:
        return None
    archived = Path(recorded)
    return archived if archived.exists() else None

def _remember_leftover_archive(restore_dir: Path, archived: Path) -> None:
    """Note where this workspace was archived, for whoever cleans up next."""
    try:
        (restore_dir / RESTORE_ARCHIVE_RECEIPT_NAME).write_text(str(archived), encoding='utf-8')
    except OSError:
        pass

def _restore_workspace_holds_data(temp_dir: Path) -> bool:
    """Whether a restore workspace holds anything that may exist nowhere else.

    All three payload folders can be the last copy of something: ``rollback/``
    the previous project, ``stage/`` data unpacked from a backup that is not
    installed yet, ``upload/`` the uploaded archive itself. Looking at
    ``rollback/`` alone is what let staged data be deleted silently.

    Only one situation proves a payload path holds nothing: it is a plain
    directory that could be read and turned out to be empty. Everything else
    counts as data.

    That includes a node of an unexpected type. A regular file or a symlink
    where a folder belongs means the workspace is damaged - which is exactly
    when guessing "empty" is least affordable, and the file still holds bytes
    that may exist nowhere else. Read errors count for the same reason: a
    single transient OSError once destroyed the only surviving copy.
    """
    for name in RESTORE_WORKSPACE_PAYLOAD_DIRS:
        child = temp_dir / name
        try:
            info = child.lstat()
        except FileNotFoundError:
            continue
        except OSError:
            return True
        if not stat.S_ISDIR(info.st_mode):
            return True
        try:
            if any(child.iterdir()):
                return True
        except OSError:
            return True
    return False

def _archive_restore_workspace(project: Path, temp_dir: Path, label: str) -> Path | None:
    """Move a whole restore workspace into backups/, so nothing stays hidden.

    The complete workspace is archived, not just rollback/: everything in it may
    be irreplaceable. Returns the destination, or None if it could not be
    preserved anywhere - then the caller must not delete it.
    """
    from .archive_io import atomic_write_text
    from .archives import _preserve_damaged_rollback
    from .diagnostics import security_dir, security_now, security_stamp
    from .i18n import _
    try:
        backups_dir = security_dir(project, 'backups')
        dest = backups_dir / f'werkstatt-{label}-{security_stamp()}'
        counter = 2
        while dest.exists():
            dest = backups_dir / f'werkstatt-{label}-{security_stamp()}-{counter}'
            counter += 1
        final = _preserve_damaged_rollback(temp_dir, backups_dir, dest)
    except Exception:
        return None
    if final is None:
        return None
    try:
        atomic_write_text(final.with_suffix('.report.json'), json.dumps({'kind': 'restore', 'created_at': security_now(), 'file': final.name, 'message': _('A leftover restore workspace was archived here because it could not be removed safely. It may contain the previous state of this project.')}, ensure_ascii=False, indent=2) + '\n')
    except Exception:
        pass
    if temp_dir.exists():
        _remember_leftover_archive(temp_dir, final)
    return final

def _return_left_out_files_after_restore(project: Path, temp_dir: Path) -> bool:
    """Finish what a restore stopped hard after its phase "done" left undone:
    the files the backups leave out (notes, own CSS sources) go back from
    rollback/ first. The next entry discarded the workspace, and with it the
    only copy of them (PN-1). What cannot go back keeps the workspace in
    backups/ as the restore itself does. True when the workspace was kept so
    and must not be discarded."""
    from .import_storage import return_files_backups_leave_out
    rollback = temp_dir / 'rollback'
    if not rollback.is_dir() or rollback.is_symlink() or not return_files_backups_leave_out(project, rollback):
        return False
    if _archive_restore_workspace(project, temp_dir, 'restore-kept-files') is None:
        # Kept untouched until the next restore archives it.
        try:
            _write_restore_swap_phase(project, RESTORE_PHASE_PRESERVED)
        except OSError:
            pass
    return True

def _rescue_leftover_rollback(project: Path, temp_dir: Path) -> bool:
    """Salvage whatever a previous restore left behind, before it gets wiped.

    Returns ``True`` only when the workspace provably holds nothing, or when the
    whole workspace was archived successfully. ``False`` means the caller must
    not delete it. Never raises.
    """
    if not _restore_workspace_holds_data(temp_dir):
        return True
    return _archive_restore_workspace(project, temp_dir, 'restore-leftover') is not None

def _remove_tree_with_repair(path: Path) -> None:
    """Remove ``path`` and set permissions on what refuses, one more try each.
    rmtree hands its handler os.open, os.scandir, os.rmdir or os.unlink;
    called with the path alone, os.open lacked its flags (N4-1), and a
    second unreadable folder below the first failed halfway (N5-1): the
    handler removes the path itself, with the same handler again."""

    def repair(_function: Any, failed: Any, _exc: BaseException) -> None:
        target = Path(failed)
        for item in (target.parent, target):
            try:
                os.chmod(item, os.stat(item).st_mode | stat.S_IRWXU)
            except OSError:
                pass
        if target.is_dir() and not target.is_symlink():
            shutil.rmtree(target, onexc=repair)
        elif target.exists() or target.is_symlink():
            target.unlink()
    if path.is_symlink() or path.is_file():
        path.unlink()
    elif path.exists():
        shutil.rmtree(path, onexc=repair)

def _holds_entries(folder: Path) -> bool:
    """Whether a folder holds anything; one that cannot be read does."""
    try:
        return folder.exists() and any(folder.iterdir())
    except OSError:
        return True

def _set_aside_public_output(project: Path, temp_dir: Path) -> Path | None:
    """Move the website of the state about to be replaced into the restore
    workspace, one rename. The build after the swap writes the new one; a
    process killed before that build kept serving the old website (N2-4).
    Deleted instead, a refused restore had already lost it in part or whole
    (N5-1): moved, it comes back when the swap does not happen and goes only
    after the swap is committed. What cannot even be moved stops the restore
    here, with everything in place."""
    from .archive_io import replace_path
    from .i18n import _
    public = project / 'public'
    if not public.exists() and not public.is_symlink():
        return None
    aside = temp_dir / 'public-old'
    try:
        replace_path(public, aside)
    except OSError as exc:
        raise ValueError(_('The public output could not be set aside before the restore: {error}. Please check the permissions of the project folder and try again.').format(error=exc)) from exc
    return aside

@_synchronized
def restore_backup(project: Path | str, data: 'bytes | bytearray | str | os.PathLike', filename: str='backup.zip') -> dict[str, Any]:
    from .contracts import ProjectStateError
    from .archive_io import _atomic_copy_zip_member, _fsync_directory, keeps_file_date, _fsync_directory_tree, _safe_zip, atomic_write_bytes, atomic_write_text, replace_path
    from .archives import _preserve_damaged_rollback, _validate_restore_archive_zip, create_backup, validate_archive_member
    from .config import project_path
    from .diagnostics import security_dir, security_now, security_stamp, unique_report_path
    from .domain import sanitize_filename
    from .i18n import _
    from .import_storage import return_files_backups_leave_out
    from .locking import _build_process_lock
    from .media import DATA_FILES, DATA_ROOTS
    from .persistence import _recover_project_transactions
    from .site_build import _discard_restore_workspace, build_site
    from .taxonomy import state_file_validation_errors
    project = project_path(project)
    safe_name = sanitize_filename(filename or 'backup.zip')
    source_path: Path | None = None
    if isinstance(data, (bytes, bytearray)):
        source_path = None
    elif isinstance(data, (str, os.PathLike)) and Path(data).is_file():
        source_path = Path(data)
    else:
        raise ValueError(_('Backup data must be transferred in binary form.'))
    with _build_process_lock(project):
        _recover_project_transactions(project)
        temp_dir = project / '.werkstatt-restore'
        if temp_dir.exists():
            if not _rescue_leftover_rollback(project, temp_dir):
                raise ValueError(_('A previous restore left a damaged project state under .werkstatt-restore/rollback that could not be archived automatically. Please move or remove it manually before restoring again so it is not lost.'))
            shutil.rmtree(temp_dir, ignore_errors=True)
            if temp_dir.exists():
                raise ValueError(_('A previous restore workspace is still present in {path} and could not be removed. Restoring on top of it could mix leftover files into your project, so Werkstatt stops here. A copy has been placed in the backups/ folder. Please remove that folder manually, then restore again.').format(path=temp_dir))
        upload_dir = temp_dir / 'upload'
        stage = temp_dir / 'stage'
        rollback = temp_dir / 'rollback'
        upload_dir.mkdir(parents=True, exist_ok=True)
        stage.mkdir(parents=True, exist_ok=True)
        rollback.mkdir(parents=True, exist_ok=True)
        if source_path is None:
            upload = upload_dir / safe_name
            atomic_write_bytes(upload, bytes(data))
        else:
            upload = source_path
        moved_old: list[tuple[Path, Path]] = []
        installed_new: list[Path] = []
        quarantine: Path | None = None
        quarantine_saved = False
        rollback_incomplete = False
        report: dict[str, Any] | None = None
        public_aside: Path | None = None
        committed = False
        kept_files: list[str] = []
        report_path: Path | None = None
        swap_owner_before = getattr(_RESTORE_SWAP_OWNER, 'active', False)
        _RESTORE_SWAP_OWNER.active = True
        try:
            # Validation and extraction share one open handle: re-opening by
            # name would let another local process swap the file in between,
            # and the extraction would read content the validation never saw.
            try:
                opened = _safe_zip(upload)
            except zipfile.BadZipFile as exc:
                raise ValueError(_('This file is not a valid Werkstatt archive. Please choose a backup ZIP file created by Werkstatt.')) from exc
            with opened as zf:
                manifest = _validate_restore_archive_zip(zf)
                for root in DATA_ROOTS:
                    (stage / root).mkdir(parents=True, exist_ok=True)
                for member in zf.namelist():
                    rel = validate_archive_member(member, backup=True)
                    if rel.as_posix() == 'manifest.json':
                        continue
                    target = stage / rel
                    target.resolve().relative_to(stage.resolve())
                    if member.endswith('/'):
                        target.mkdir(parents=True, exist_ok=True)
                        continue
                    target.parent.mkdir(parents=True, exist_ok=True)
                    _atomic_copy_zip_member(zf, member, target, keep_date=keeps_file_date(rel))
            # Persist every name in the staged tree before any old project data
            # is moved away. This includes intermediate and empty directories,
            # which a per-file fsync cannot cover on its own.
            _fsync_directory_tree(stage)
            damaged_state = state_file_validation_errors(project)
            if damaged_state:
                backups_dir = security_dir(project, 'backups')
                quarantine = backups_dir / f'werkstatt-damaged-state-{security_stamp()}'
                counter = 2
                while quarantine.exists():
                    quarantine = backups_dir / f'werkstatt-damaged-state-{security_stamp()}-{counter}'
                    counter += 1
                safety = {'file': quarantine.name}
            else:
                safety = create_backup(project, 'before_restore')
            try:
                # Last before the journalled swap: the safety backup and the staged
                # archive are done, nothing else can refuse the restore now (N4-1).
                public_aside = _set_aside_public_output(project, temp_dir)
                _write_restore_swap_phase(project, RESTORE_PHASE_ROLLBACK)
                for rel_name in [*DATA_ROOTS, *DATA_FILES]:
                    current = project / rel_name
                    if current.exists() or current.is_symlink():
                        backup_target = rollback / rel_name
                        backup_target.parent.mkdir(parents=True, exist_ok=True)
                        replace_path(current, backup_target)
                        moved_old.append((current, backup_target))
                # The renames must be durable before the marker that describes
                # them: on a non-journalling file system a power cut could
                # otherwise persist a later phase marker while the moves it
                # reports are lost, and recovery would clean up the wrong state.
                _fsync_directory(project)
                _fsync_directory(rollback)
                _write_restore_swap_phase(project, RESTORE_PHASE_INSTALL, [current.name for current, _backup_target in moved_old])
                for rel_name in [*DATA_ROOTS, *DATA_FILES]:
                    staged = stage / rel_name
                    if staged.exists() or staged.is_symlink():
                        target = project / rel_name
                        target.parent.mkdir(parents=True, exist_ok=True)
                        replace_path(staged, target)
                        installed_new.append(target)
                _fsync_directory(project)
                _fsync_directory(stage)
                _write_restore_swap_phase(project, RESTORE_PHASE_PRESERVED if quarantine is not None else RESTORE_PHASE_DONE)
                committed = True
            # Any exception, KeyboardInterrupt too: the old state is put back
            # before it goes on, and what cannot go back stays (ST-04).
            except BaseException as swap_exc:
                rollback_errors: list[str] = []
                for target in reversed(installed_new):
                    try:
                        if target.is_dir() and (not target.is_symlink()):
                            shutil.rmtree(target)
                        else:
                            target.unlink(missing_ok=True)
                    except OSError as exc:
                        rollback_errors.append(f'remove {target.name}: {exc}')
                for current, backup_target in reversed(moved_old):
                    try:
                        current.parent.mkdir(parents=True, exist_ok=True)
                        if backup_target.exists() or backup_target.is_symlink():
                            if current.exists() or current.is_symlink():
                                if current.is_dir() and (not current.is_symlink()):
                                    shutil.rmtree(current)
                                else:
                                    current.unlink(missing_ok=True)
                            replace_path(backup_target, current)
                    except OSError as exc:
                        rollback_errors.append(f'restore {current.name}: {exc}')
                unrestored = [current.name for current, backup_target in moved_old if backup_target.exists() or backup_target.is_symlink()]
                if rollback_errors or unrestored:
                    rollback_incomplete = True
                    try:
                        _write_restore_swap_phase(project, RESTORE_PHASE_ROLLBACK)
                    except OSError:
                        pass
                    detail = '; '.join([*rollback_errors, *(f'missing {name}' for name in unrestored)])
                    raise ProjectStateError(_('The backup could not be restored and the previous state could not be fully put back: {detail}. It is kept unchanged in {path}. Please recover it manually before working with this project again.').format(detail=detail, path=temp_dir)) from swap_exc
                raise
            # Notes, own CSS files, sources of an own theme: the backups leave
            # them out, so neither the restored one nor the safety backup had
            # them, and they went with the replaced folders (ST-03).
            kept_files = return_files_backups_leave_out(project, rollback)
            public_status = {'rebuilt': False, 'error': ''}
            try:
                build_site(project)
                public_status['rebuilt'] = True
            except Exception as exc:
                public_status['error'] = str(exc)
                public_dir = project / 'public'
                if public_dir.exists():
                    shutil.rmtree(public_dir, ignore_errors=True)
            damaged_message = None
            if quarantine is not None:
                preserved = _preserve_damaged_rollback(rollback, security_dir(project, 'backups'), quarantine)
                if preserved is not None:
                    quarantine_saved = True
                    safety = {'file': preserved.name}
                    damaged_message = _('Backup restored. The damaged previous state was kept unchanged in the backups/ folder.')
                else:
                    quarantine_saved = False
                    safety = {'file': ''}
                    damaged_message = _('Backup restored, but the damaged previous state could not be archived automatically and was kept in the restore workspace for manual recovery.')
            report = {'ok': True, 'kind': 'restore', 'file': str(filename or safe_name), 'restored_at': security_now(), 'safety_backup': safety.get('file', ''), 'message': damaged_message if damaged_state else _('Backup restored. A safety backup was created automatically beforehand.'), 'public_rebuilt': public_status['rebuilt'], 'public_error': public_status['error'], 'counts': manifest.get('counts', {})}
            if damaged_state:
                report['damaged_state_preserved'] = bool(quarantine_saved)
                if not quarantine_saved:
                    report['damaged_state_warning'] = damaged_message
            if kept_files:
                report['kept_files_warning'] = _('The backup was restored, but files the backups do not hold could not be put back: {files}. They are kept in the backups/ folder.').format(files=', '.join(kept_files[:5]))
            if public_status['rebuilt']:
                report['public_message'] = _('The public output was rebuilt after restore.')
            else:
                report['public_message'] = _('The public output could not be rebuilt after restore: {error}').format(error=public_status['error'] or _('unknown error'))
            report_path = unique_report_path(security_dir(project, 'backups'), f'werkstatt-restore-{security_stamp()}')
            try:
                atomic_write_text(report_path, json.dumps(report, ensure_ascii=False, indent=2) + '\n')
                report['report'] = str(report_path)
            except Exception as exc:
                report['report'] = ''
                report['report_error'] = str(exc)
                report['report_warning'] = _('Restore completed, but the restore report could not be saved.')
            return report
        finally:
            _RESTORE_SWAP_OWNER.active = swap_owner_before
            if public_aside is not None and (public_aside.exists() or public_aside.is_symlink()):
                # Set aside before the swap: back where it was if the swap did not happen, kept in
                # backups/ if it cannot go back (N6-2), gone if the swap was committed (N5-1).
                from .site_build import _settle_set_aside_website
                try:
                    if committed:
                        _remove_tree_with_repair(public_aside)
                    else:
                        _settle_set_aside_website(project, temp_dir, back=True)
                except Exception:
                    pass
            if temp_dir.exists():
                keep_rollback = quarantine is not None and (not quarantine_saved) and rollback.exists() and any(rollback.iterdir())
                if rollback_incomplete or (not committed and _holds_entries(rollback)):
                    # Not committed and not all back: the next entry finishes it.
                    pass
                elif kept_files:
                    if _archive_restore_workspace(project, temp_dir, 'restore-kept-files') is None:
                        # Kept untouched until the next restore archives it.
                        try:
                            _write_restore_swap_phase(project, RESTORE_PHASE_PRESERVED)
                        except OSError:
                            pass
                elif keep_rollback:
                    for child in list(temp_dir.iterdir()):
                        if child == rollback:
                            continue
                        try:
                            if child.is_dir() and (not child.is_symlink()):
                                shutil.rmtree(child, ignore_errors=True)
                            else:
                                child.unlink(missing_ok=True)
                        except OSError:
                            pass
                    try:
                        _write_restore_swap_phase(project, RESTORE_PHASE_PRESERVED)
                    except OSError:
                        pass
                elif not _discard_restore_workspace(project, temp_dir) and report is not None:
                    leftover_warning = _('The backup was restored, but a copy of the replaced project could not be removed from {path}. The next project operation will stop until that folder has been moved or deleted.').format(path=temp_dir)
                    report['leftover_workspace_warning'] = leftover_warning
                    if report_path is not None:
                        try:
                            atomic_write_text(report_path, json.dumps(report, ensure_ascii=False, indent=2) + '\n')
                        except Exception:
                            pass
IMPORT_PREVIEW_TTL_SECONDS = 7 * 24 * 3600
