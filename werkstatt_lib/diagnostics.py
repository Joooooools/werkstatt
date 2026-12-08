# SPDX-License-Identifier: AGPL-3.0-only
# Werkstatt – © 2026 Jools – https://kjojo.de
# GNU AGPL v3 with additional terms under section 7, see LICENSE
"""Security reports, archive inventory, and user-facing diagnostics."""

from __future__ import annotations


import datetime as _dt


import hashlib
import json


import zipfile


from pathlib import Path
from typing import Any


def security_dir(project: Path | str, name: str) -> Path:
    from .config import project_path
    d = project_path(project) / name
    d.mkdir(parents=True, exist_ok=True)
    return d

def security_stamp() -> str:
    return _dt.datetime.now().strftime('%Y%m%d-%H%M%S')

def unique_report_path(folder: Path, stem: str, suffix: str='.report.json') -> Path:
    """A report path that no earlier report holds: the second report of the
    same second gets -2, -3 ... Two imports in one second named the same file,
    and the first report was gone (N9-7)."""
    path = folder / f'{stem}{suffix}'
    counter = 2
    while path.exists():
        path = folder / f'{stem}-{counter}{suffix}'
        counter += 1
    return path

def security_now() -> str:
    return _dt.datetime.now().isoformat(timespec='seconds')
SECURITY_KIND_LABELS = {'backup': 'Backup', 'project': 'Project export', 'posts': 'Posts export', 'pages': 'Pages export', 'restore': 'Restore', 'import': 'Import', 'project_import': 'Project import', 'wordpress_import': 'WordPress import', 'ghost_import': 'Ghost import', 'project_check': 'Publish check', 'stability_check': 'Stability report', 'full_run': 'Full run'}

def security_kind_label(kind: str) -> str:
    from .i18n import _
    return _(SECURITY_KIND_LABELS.get(str(kind or ''), str(kind or 'File').replace('_', ' ').strip().title() or 'File'))

def security_report_group(kind: str, path: Path | None=None) -> str:
    kind = str(kind or '').strip().lower()
    if kind == 'backup':
        return 'backup'
    if kind in {'project', 'posts', 'pages'}:
        return 'export'
    if kind == 'restore':
        return 'restore'
    if kind.endswith('_import') or kind in {'import', 'wordpress', 'ghost'}:
        return 'import'
    if kind.endswith('_check') or kind in {'check', 'full_run', 'stability'}:
        return 'check'
    if path is not None:
        parent = path.parent.name.lower()
        if parent == 'exports':
            return 'export'
        if parent == 'imports':
            return 'import'
        if parent == 'checks':
            return 'check'
        if parent == 'backups':
            return 'backup'
    return 'other'
SECURITY_COUNT_LABELS = {'imported': 'Imported', 'posts_imported': 'Posts imported', 'pages_imported': 'Pages imported', 'skipped': 'Skipped', 'renamed': 'Renamed', 'posts': 'Posts', 'pages': 'Pages', 'media': 'Media', 'files': 'Files', 'media_new': 'New media', 'media_reused': 'Media reused', 'media_renamed': 'Media renamed', 'imported_media_used': 'Import media used', 'imported_media_unused': 'Import media unused', 'unused_media_original': 'Unused originals', 'unused_media_thumbnails': 'Unused thumbnails', 'unused_media_intermediate': 'Unused intermediate sizes', 'unused_media_downloads': 'Unused downloads', 'cleanup_preview_candidates': 'Cleanup candidates', 'cleanup_preview_thumbnails': 'Thumbnail candidates', 'cleanup_preview_intermediate': 'Intermediate-size candidates', 'cleanup_preview_review_required': 'Manual review', 'tags_added': 'New tags', 'tags_reused': 'Tags reused', 'ignored': 'Ignored', 'external_media': 'External media', 'shortcodes': 'Shortcodes', 'unsupported_types': 'Unsupported types', 'posts_public': 'Public posts', 'pages_public': 'Public pages', 'posts_draft': 'Post drafts', 'pages_draft': 'Page drafts', 'posts_scheduled': 'Scheduled posts', 'needs_review': 'Needs review', 'public_files': 'Files in public/', 'html_files': 'HTML files', 'errors': 'Errors', 'warnings': 'Warnings', 'info': 'Notes', 'ok': 'OK', 'steps': 'Steps', 'backups': 'Backups', 'exports': 'Exports', 'reports': 'Reports', 'backup_created': 'Backup created', 'export_created': 'Export created', 'report_backups': 'Backup reports', 'report_checks': 'Check reports', 'report_exports': 'Export reports', 'report_imports': 'Import reports', 'report_restores': 'Restore reports', 'categories': 'Categories', 'tags': 'Tags', 'open_import_media_notes': 'Open import media', 'scheduled_missing_media': 'Scheduled posts with missing media', 'external_assets': 'External assets', 'external_links': 'External links', 'missing_local_assets': 'Missing local files', 'slug_conflicts': 'Slug conflicts', 'cross_slug_conflicts': 'Slug conflicts across posts and pages', 'preview_conflicts': 'Conflicts in the preview', 'auto_renamed': 'Renamed automatically', 'manual_renamed': 'Renamed by hand', 'links_rewritten': 'Links rewritten', 'internal_links': 'Internal links', 'local_media': 'Local media paths', 'media_marked': 'Media marked', 'missing_media': 'Missing local media', 'media_affected_items': 'Entries with missing media', 'unsupported_cards': 'Cards not imported', 'settings_applied': 'Settings applied', 'structure_applied': 'Structure applied', 'menus_widgets_applied': 'Menus/widgets applied', 'custom_css_applied': 'Custom CSS applied', 'themes_imported': 'Themes imported', 'themes_reused': 'Themes reused', 'themes_renamed': 'Themes renamed', 'wordpress_comments': 'WP comments in export', 'wordpress_custom_fields': 'Custom fields in export', 'wordpress_duplicate_ids': 'Duplicate WP IDs', 'wordpress_empty_slugs': 'WP entries without slug', 'wordpress_empty_titles': 'WP entries without title', 'wordpress_generated_slugs': 'Generated slugs', 'wordpress_ignored_items': 'WP entries not imported', 'wordpress_long_titles': 'Very long WP titles', 'wordpress_missing_uploads': 'Missing upload files', 'wordpress_slug_adjustments': 'Slugs adjusted', 'wordpress_supported_items': 'WP posts and pages', 'wordpress_total_items': 'WordPress WXR entries', 'wordpress_unusual_statuses': 'Unusual WP statuses', 'wordpress_attachment_items': 'Attachment entries', 'wordpress_attachment_media_refs': 'Attachment files named', 'wordpress_attachment_expected_media_paths': 'Expected attachment paths', 'wordpress_missing_upload_refs': 'Missing upload references'}

def security_count_label(key: str) -> str:
    from .i18n import _
    key = str(key or '')
    return _(SECURITY_COUNT_LABELS.get(key, key.replace('_', ' ')))

def compact_counts(counts: dict[str, Any] | None, limit: int=5) -> list[dict[str, Any]]:
    if not isinstance(counts, dict):
        return []
    preferred = ['imported', 'posts_imported', 'pages_imported', 'skipped', 'renamed', 'posts', 'pages', 'media', 'files', 'media_new', 'media_reused', 'media_renamed', 'imported_media_used', 'imported_media_unused', 'unused_media_original', 'unused_media_thumbnails', 'unused_media_intermediate', 'unused_media_downloads', 'cleanup_preview_candidates', 'cleanup_preview_thumbnails', 'cleanup_preview_intermediate', 'cleanup_preview_review_required', 'tags_added', 'tags_reused', 'ignored', 'external_media', 'shortcodes', 'unsupported_types']
    result: list[dict[str, Any]] = []
    seen: set[str] = set()
    for key in preferred + sorted(counts):
        if key in seen or key not in counts:
            continue
        seen.add(key)
        value = counts.get(key)
        if isinstance(value, (int, float, str)) and value not in ('', None):
            result.append({'key': key, 'label': security_count_label(key), 'value': value})
        if len(result) >= limit:
            break
    return result

def _manifest_text(value: Any) -> str:
    """A manifest comes from an archive; what it says is shown, not trusted to be short."""
    return str(value or '')[:1000]

def read_archive_manifest_summary(path: Path) -> dict[str, Any]:
    from .archive_io import _safe_zip, _zip_text_member_size_ok
    from .config import strict_json_loads
    try:
        with _safe_zip(path) as zf:
            if 'manifest.json' not in zf.namelist():
                return {}
            _zip_text_member_size_ok(zf, 'manifest.json')
            manifest = strict_json_loads(zf.read('manifest.json').decode('utf-8'))
            if not isinstance(manifest, dict):
                return {}
            archive_type = _manifest_text(manifest.get('type'))
            counts = manifest.get('counts') if isinstance(manifest.get('counts'), dict) else {}
            return {'archive_kind': archive_type, 'archive_label': security_kind_label(archive_type), 'created_at': _manifest_text(manifest.get('created_at')), 'description': _manifest_text(manifest.get('description')), 'project_title': _manifest_text(manifest.get('project_title')), 'counts': {str(key)[:80]: number for key, number in list(counts.items())[:50] if isinstance(number, int)}}
    except Exception:
        return {}

def archive_display(path: Path) -> dict[str, Any]:
    from .media import _format_size
    try:
        size = path.stat().st_size
    except OSError:
        size = 0
    summary = read_archive_manifest_summary(path) if path.suffix.lower() == '.zip' else {}
    modified = _dt.datetime.fromtimestamp(path.stat().st_mtime).isoformat(timespec='seconds') if path.exists() else ''
    archive_kind = str(summary.get('archive_kind') or ('backup' if path.parent.name == 'backups' else 'export'))
    label = str(summary.get('archive_label') or security_kind_label(archive_kind))
    counts = summary.get('counts') if isinstance(summary.get('counts'), dict) else {}
    search_text = ' '.join([path.name, label, archive_kind, str(summary.get('description') or ''), str(summary.get('project_title') or '')]).lower()
    return {'name': path.name, 'path': str(path), 'size': size, 'display_size': _format_size(size), 'modified': modified, 'archive_kind': archive_kind, 'archive_label': label, 'created_at': summary.get('created_at', ''), 'description': summary.get('description', ''), 'counts': counts, 'counts_compact': compact_counts(counts), 'search_text': search_text}

def report_display(path: Path) -> dict[str, Any]:
    from .config import strict_json_loads
    from .media import _format_size
    try:
        raw = strict_json_loads(path.read_text(encoding='utf-8'))
        if not isinstance(raw, dict):
            raw = {}
    except Exception:
        raw = {}
    kind = str(raw.get('kind') or '')
    group = security_report_group(kind, path)
    label = security_kind_label(kind) if kind else security_kind_label(group)
    created = str(raw.get('created_at') or raw.get('applied_at') or raw.get('restored_at') or raw.get('finished_at') or '')
    modified = _dt.datetime.fromtimestamp(path.stat().st_mtime).isoformat(timespec='seconds') if path.exists() else ''
    counts = raw.get('counts') if isinstance(raw.get('counts'), dict) else {}
    message = str(raw.get('message') or raw.get('description') or '')
    source = str(raw.get('source') or raw.get('file') or '')
    search_parts = [path.name, kind, group, label, message, source, str(raw.get('source_format') or ''), str(raw.get('conflict_strategy') or '')]
    return {'name': path.name, 'path': str(path), 'size': path.stat().st_size if path.exists() else 0, 'display_size': _format_size(path.stat().st_size if path.exists() else 0), 'modified': modified, 'created_at': created, 'report_kind': kind or group, 'report_group': group, 'report_label': label, 'message': message, 'source': source, 'counts': counts, 'counts_compact': compact_counts(counts), 'search_text': ' '.join(search_parts).lower()}

def _finished_archives(folder: Path) -> list[Path]:
    """All archives in a folder that actually carry content.

    A name claimed by a running archive operation is not one of them. The claim
    used to be an empty file, and emptiness was the whole test; it now carries a
    marker and a token, so it is recognised by what it contains and still never
    offered as a backup that could be restored.
    """
    from .archive_io import read_archive_reservation_token
    result: list[Path] = []
    try:
        entries = [entry for entry in folder.iterdir() if entry.suffix.lower() == '.zip' and not entry.name.startswith('.')]
    except OSError:
        return result
    for entry in entries:
        try:
            if entry.is_file() and entry.stat().st_size > 0 and read_archive_reservation_token(entry) is None:
                result.append(entry)
        except OSError:
            continue
    return result

def list_security_files(project: Path | str) -> dict[str, list[dict[str, Any]]]:
    from .config import project_path
    project = project_path(project)
    backups = sorted(_finished_archives(security_dir(project, 'backups')), key=lambda p: p.stat().st_mtime, reverse=True)
    exports = sorted(_finished_archives(security_dir(project, 'exports')), key=lambda p: p.stat().st_mtime, reverse=True)
    reports = sorted(list(security_dir(project, 'backups').glob('*.json')) + list(security_dir(project, 'exports').glob('*.json')) + list(security_dir(project, 'imports').glob('*.json')) + list(security_dir(project, 'checks').glob('*.json')), key=lambda p: p.stat().st_mtime, reverse=True)
    return {'backups': [archive_display(p) for p in backups], 'exports': [archive_display(p) for p in exports], 'reports': [report_display(p) for p in reports]}

def read_security_report(project: Path | str, report_name: str) -> dict[str, Any]:
    from .config import project_path, strict_json_loads
    from .domain import sanitize_filename
    from .i18n import _
    project = project_path(project)
    safe = sanitize_filename(report_name or '')
    if not safe.endswith('.json'):
        raise ValueError(_('Please select a report.'))
    candidates = [security_dir(project, name) / safe for name in ('backups', 'exports', 'imports', 'checks')]
    path = next((p for p in candidates if p.exists() and p.is_file()), None)
    if path is None:
        raise ValueError(_('Report was not found.'))
    try:
        data = strict_json_loads(path.read_text(encoding='utf-8'))
        if not isinstance(data, dict):
            raise ValueError
    except Exception as exc:
        raise ValueError(_('This report could not be read.')) from exc
    meta = report_display(path)
    counts = data.get('counts') if isinstance(data.get('counts'), dict) else {}
    return {'meta': meta, 'report': data, 'count_labels': {str(key): security_count_label(key) for key in counts}}

def used_media_urls_for(project: Path | str, posts: list[dict[str, Any]] | None=None, pages: list[dict[str, Any]] | None=None) -> set[str]:
    from .config import read_site_config
    from .media import markdown_media_urls
    urls: set[str] = set()
    base_url = str(read_site_config(project).get('base_url') or '')

    def add(url: Any) -> None:
        from .media import _normal_media_usage_url
        # A field holds an address, read as the build reads it: as HTML,
        # "/images/f&copy;.png" exported "f©.png" in its place (WS-11).
        clean = _normal_media_usage_url(url, base_url, decoded=True)
        if clean:
            urls.add(clean)
    for item in posts or []:
        add(item.get('featured_image', ''))
        add(item.get('image', ''))
        # File paths already, decoded once; read again, a%20b.png became "a b.png" (PN-5).
        urls.update([*markdown_media_urls(item.get('body') or '', base_url), *markdown_media_urls(item.get('featured_image_caption') or '', base_url)])
    for item in pages or []:
        add(item.get('image', ''))
        urls.update(markdown_media_urls(item.get('body') or '', base_url))
    return urls

def embedded_media_urls_for(project: Path | str, items: list[dict[str, Any]]) -> set[str]:
    """The media a page really shows or links, read from what the website gets.

    A path in code, in an alt text or in running text is a word, not a file the
    page needs (HB-7). used_media_urls_for counts it, to be on the safe side:
    what is mentioned stays when media are cleaned up and goes along on export.
    """
    from .config import read_site_config
    from .media import _normal_media_usage_url, rendered_media_refs
    from .rendered_text import caption_refs
    base_url = str(read_site_config(project).get('base_url') or '')
    urls: set[str] = set()
    for item in items:
        refs = [item.get('featured_image', ''), item.get('image', ''), *rendered_media_refs(str(item.get('body') or '')), *caption_refs(str(item.get('featured_image_caption') or ''))]
        urls.update(url for url in (_normal_media_usage_url(str(ref), base_url, decoded=True) for ref in refs) if url)
    return urls

def _safe_project_regular_file(project: Path, path: Path) -> bool:
    """Archive only real files that lie inside the project.

    Symlinks are deliberately never dereferenced. Otherwise a link in a
    media folder could pull private files from outside the project into backup/export.
    """
    try:
        if path.is_symlink() or not path.is_file():
            return False
        path.resolve().relative_to(project.resolve())
        return True
    except (OSError, ValueError):
        return False

def collect_archive_files(project: Path | str, mode: str) -> list[Path]:
    from .archive_io import _portable_archive_member_name
    from .archives import _safe_static_project_file, archive_leaves_out
    from .config import _portable_path_key, project_path
    from .content import load_pages, load_posts
    from .media import markdown_files
    from .i18n import _
    from .media import DATA_FILES, DATA_ROOTS
    project = project_path(project)
    files: list[Path] = []
    mode = str(mode or 'backup')
    if mode in {'backup', 'project'}:
        for file_name in DATA_FILES:
            path = project / file_name
            if _safe_project_regular_file(project, path) and _safe_static_project_file(project, path, backup=(mode == 'backup')):
                files.append(path)
        for root_name in DATA_ROOTS:
            if mode == 'project' and root_name == 'trash':
                continue
            root = project / root_name
            if not root.exists():
                continue
            for path in sorted(root.rglob('*')):
                if root_name in {'content', 'pages'} and path.is_file() and (path.suffix.lower() != '.md'):
                    continue
                if path.is_file() and archive_leaves_out(path.relative_to(project), path):
                    continue
                if '__pycache__' not in path.parts and _safe_project_regular_file(project, path) and _safe_static_project_file(project, path, backup=(mode == 'backup')):
                    files.append(path)
    elif mode == 'posts':
        files.extend((path for path in sorted(markdown_files(project / 'content')) if _safe_project_regular_file(project, path)))
        tags = project / 'tags.json'
        if _safe_project_regular_file(project, tags):
            files.append(tags)
        urls = used_media_urls_for(project, posts=load_posts(project))
        for url in sorted(urls):
            path = project / 'static' / url.lstrip('/')
            if _safe_project_regular_file(project, path) and _safe_static_project_file(project, path) and not archive_leaves_out(path.relative_to(project), path):
                files.append(path)
    elif mode == 'pages':
        files.extend((path for path in sorted(markdown_files(project / 'pages')) if _safe_project_regular_file(project, path)))
        urls = used_media_urls_for(project, pages=load_pages(project))
        for url in sorted(urls):
            path = project / 'static' / url.lstrip('/')
            if _safe_project_regular_file(project, path) and _safe_static_project_file(project, path) and not archive_leaves_out(path.relative_to(project), path):
                files.append(path)
    else:
        raise ValueError(_('Unknown export type.'))
    seen: set[str] = set()
    unique: list[Path] = []
    portable_seen: dict[str, str] = {}
    for path in files:
        rel = path.relative_to(project).as_posix()
        if rel in seen:
            continue
        portable = _portable_archive_member_name(rel)
        portable_key = _portable_path_key(portable.rstrip('/'))
        previous = portable_seen.get(portable_key)
        if previous is not None:
            raise ValueError(_('The project contains file paths that collide on macOS or Windows: {first} / {second}. Rename one of the two files or move it out of the project folder: until then neither a backup nor an export can be made.').format(first=previous, second=rel))
        seen.add(rel)
        portable_seen[portable_key] = rel
        unique.append(path)
    return unique

def archive_counts(project: Path | str, mode: str, files: list[Path]) -> dict[str, int]:
    from .config import project_path
    project = project_path(project)

    # A media file as the media library counts one: a name starting with "." is none, .keep and the .DS_Store
    # of the Finder too, which the backup keeps but counted as media (W112-04).
    def is_media(p: Path) -> bool:
        try:
            rel = p.relative_to(project).parts
        except ValueError:
            return False
        return len(rel) >= 3 and rel[0] == 'static' and (rel[1] in {'images', 'downloads'})
    return {'posts': len([p for p in files if p.parent == project / 'content' and p.suffix == '.md']), 'pages': len([p for p in files if p.parent == project / 'pages' and p.suffix == '.md']), 'media': len([p for p in files if is_media(p) and not p.name.startswith('.')]), 'files': len(files)}

def write_report(path: Path, report: dict[str, Any]) -> str:
    from .archive_io import atomic_write_text
    report_path = path.with_suffix('.report.json')
    atomic_write_text(report_path, json.dumps(report, ensure_ascii=False, indent=2) + '\n')
    return str(report_path)

def _write_archive_file(zf: zipfile.ZipFile, path: Path, rel: str, project: Path | None=None) -> str:
    """Add one project file to an archive, whatever timestamp it carries.

    ZIP cannot represent a modification time before 1980, and the strict default
    raises for one. A file can easily acquire such a timestamp - restored from an
    old archive, copied by a sync tool, touched by hand - and refusing there would
    mean the user can no longer back up or export their project at all, which is
    exactly when they need to. The file is stored with the earliest timestamp the
    format can hold instead.

    The bytes come from a descriptor opened without following a link, walked down
    from the project folder. Collecting a path and opening that name again later
    are two different files as soon as something replaces it in between - a sync
    client, an editor, a restore - and the archive would then carry a file from
    outside the project under a project name.
    """
    from .archive_io import open_contained_file, zip_time_field
    from .i18n import _
    info = zipfile.ZipInfo.from_file(path, arcname=rel, strict_timestamps=False)
    # The exact date as well, in every time zone and before 1980 (PD-9).
    info.extra = zip_time_field(path.stat().st_mtime)
    info.compress_type = zf.compression
    digest = hashlib.sha256()
    source = open_contained_file(project, path.relative_to(project)) if project is not None else None
    if source is None and project is not None:
        raise ValueError(_('A file changed while the archive was being written and was not archived: {rel}. Please create the archive again.').format(rel=rel))
    if source is None:
        source = path.open('rb')
    with source, zf.open(info, 'w', force_zip64=True) as dest:
        for chunk in iter(lambda: source.read(1024 * 1024), b''):
            digest.update(chunk)
            dest.write(chunk)
    return digest.hexdigest()
