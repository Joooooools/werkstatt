"""WordPress import planning and transactional application."""

from __future__ import annotations


import json


from pathlib import Path
from typing import Any


def analyze_wordpress_import_archive(project: Path | str, archive_path: Path, request: dict[str, str], progress: Any=None) -> dict[str, Any]:
    from .application import unique_slug_for_import
    from .archive_io import import_progress
    from .config import project_path, read_site_config
    from .content import content_slug_set, load_pages, load_posts
    from .domain import slugify
    from .i18n import _
    from .import_storage import count_import_tags
    from .wordpress import wordpress_expected_upload_paths
    from .wordpress_content import build_wordpress_link_map, wordpress_content_to_markdown, wordpress_featured_image_note, wordpress_records_from_archive
    project = project_path(project)
    records, meta = wordpress_records_from_archive(archive_path, progress=progress)
    media_rows: list[dict[str, Any]] = []
    media_map: dict[str, str] = {}
    missing_local_media = 0
    missing_media_refs: list[dict[str, Any]] = []
    link_map = build_wordpress_link_map(records, config=read_site_config(project))
    existing_by_kind = {'posts': {str(p.get('slug') or '') for p in load_posts(project)}, 'pages': {str(p.get('slug') or '') for p in load_pages(project)}}
    existing_all = content_slug_set(project)
    seen_by_kind = {'posts': set(), 'pages': set()}
    seen_all: set[str] = set()
    rows: list[dict[str, Any]] = []
    conflicts: list[dict[str, Any]] = []
    tag_names: dict[str, str] = {}
    categories: set[str] = set()
    shortcodes = 0
    external_media = 0
    missing_media = missing_local_media
    media_affected_items = 0
    local_media_refs = 0
    internal_links = 0
    import_progress(progress, 'preview', _('Building WordPress preview …'), 0, len(records))
    preview_step = max(1, len(records) // 120) if records else 1
    for record_index, record in enumerate(records, 1):
        if record_index == 1 or record_index == len(records) or record_index % preview_step == 0:
            import_progress(progress, 'preview', _('Checking WordPress posts and pages for the preview …'), record_index, len(records), str(record.get('title') or ''))
        item_kind = record['item_kind']
        slug = record['slug']
        reasons: list[str] = []
        if slug in existing_all:
            reasons.append(_('Slug already exists'))
        if slug in seen_all:
            reasons.append(_('Slug appears multiple times in the import'))
        seen_by_kind[item_kind].add(slug)
        seen_all.add(slug)
        conflict = bool(reasons)
        reserved = set(existing_all) | set(seen_all)
        body_html = record.get('content_html') or ''
        body, stats = wordpress_content_to_markdown(body_html, media_map=media_map, link_map=link_map)
        if not body and record.get('excerpt_html'):
            body_html = record.get('excerpt_html') or ''
            body, excerpt_stats = wordpress_content_to_markdown(body_html, media_map=media_map, link_map=link_map)
            stats = {k: stats.get(k, 0) + excerpt_stats.get(k, 0) for k in set(stats) | set(excerpt_stats)}
        wordpress_featured_image_note(record, stats, body_html)
        media_affected_items += 1 if int(stats.get('external_media') or 0) + int(stats.get('missing_media') or 0) else 0
        row = {'file': record['file'], 'item_kind': item_kind, 'item_label': record['item_label'], 'title': record['title'], 'slug': slug, 'status': record['status'], 'conflict': conflict, 'reason': '; '.join(reasons), 'suggested_slug': unique_slug_for_import(reserved, slug) if conflict else '', 'source_format': 'wordpress', 'wp_post_id': record.get('wp_post_id', ''), 'wp_status': record.get('status_raw', ''), 'slug_generated': bool(record.get('slug_generated')), 'title_long': bool(record.get('title_long')), 'wp_post_name': record.get('wp_post_name', ''), 'wp_post_name_decoded': record.get('wp_post_name_decoded', ''), 'title_missing': bool(record.get('title_missing')), 'slug_adjusted': bool(record.get('slug_adjusted')), 'slug_adjusted_from': record.get('slug_adjusted_from', ''), 'slug_adjustment_reason': record.get('slug_adjustment_reason', '')}
        rows.append(row)
        if conflict:
            conflicts.append(row)
        for tag in record.get('tags') or []:
            tag_slug = slugify(tag)
            if tag_slug:
                tag_names[tag_slug] = tag
        for category in record.get('categories') or []:
            if category:
                categories.add(str(category))
        shortcodes += int(stats.get('shortcodes') or 0)
        external_media += int(stats.get('external_media') or 0)
        missing_media += int(stats.get('missing_media') or 0)
        local_media_refs += int(stats.get('local_media') or 0)
        internal_links += int(stats.get('internal_links') or 0)
    tags_new, tags_reuse = count_import_tags(project, ((name, slug) for slug, name in tag_names.items()))
    ignored_types = meta.get('ignored_types') or {}
    ignored_count = len(meta.get('ignored_files') or []) + sum((int(v) for v in ignored_types.values()))
    post_rows = [r for r in rows if r.get('item_kind') == 'posts']
    page_rows = [r for r in rows if r.get('item_kind') == 'pages']
    attachment_media_refs = list(meta.get('wordpress_attachment_media_refs') or [])
    attachment_expected_paths = list(meta.get('wordpress_attachment_expected_media_paths') or wordpress_expected_upload_paths(attachment_media_refs))
    media_only_export = bool(meta.get('wordpress_media_only_export'))
    imported_notes = [_('Imported are posts, pages, titles, slugs, dates, statuses, categories, tags and the readable content.'), _('Internal WordPress links are rewritten to the new Werkstatt URLs where they can be identified unambiguously.')]
    wordpress_notes = [imported_notes[0], _('The regular WordPress WXR/XML file is right for content; media are not imported from it.'), _('Even if a ZIP file contains media folders, the WordPress import never copies files automatically.'), _('Missing WordPress images and external media are not downloaded; they are marked as a note in the content.'), imported_notes[1], _('A WordPress “All content” export is right; Werkstatt filters posts and pages out of it.'), _('WordPress themes, plugins, comments, user accounts, custom fields, database features, attachments and menus are not imported as Werkstatt content.'), _('WordPress shortcodes are not executed; they are marked as shortcodes that were not imported.')]
    if media_only_export:
        wordpress_notes.insert(0, _('This WXR/XML file contains media/attachments but no posts or pages. Werkstatt does not import media from it; for content you need a WordPress export with posts/pages.'))
    from .foreign_forms import address_changes, address_changes_notes, restricted_entries_notes, several_categories_notes, unreadable_dates_note
    from .wordpress_content import wordpress_old_address, wordpress_public_url
    unreadable = [str(record.get('title') or record.get('slug') or '') for record in records if record.get('date_unreadable')]
    site_config = read_site_config(project)
    changed_addresses = address_changes([(wordpress_old_address(record), wordpress_public_url(site_config, record, record['slug']), record.get('status')) for record in records])
    attention_notes = ([unreadable_dates_note(unreadable)] if unreadable else []) + address_changes_notes(changed_addresses) + restricted_entries_notes([str(record.get('title') or record.get('slug') or '') for record in records if record.get('restricted')]) + several_categories_notes(sum(len(record.get('categories') or []) > 1 for record in records))
    wordpress_notes = [*attention_notes, *wordpress_notes]
    return {'address_changes': changed_addresses, 'migration_notes_imported': imported_notes, 'migration_notes_attention': attention_notes, 'kind': 'wordpress', 'requested_kind': request.get('requested', 'wordpress'), 'source': 'wordpress', 'kind_label': request.get('label', 'Import WordPress WXR'), 'manifest_type': 'wordpress-wxr', 'archive_file': archive_path.name, 'wordpress_source_file': meta.get('source_name', archive_path.name), 'items': rows, 'conflicts': conflicts, 'media': media_rows, 'missing_media_refs': missing_media_refs[:1000], 'expected_media_paths': wordpress_expected_upload_paths(missing_media_refs), 'expected_media_paths_text': '\n'.join(wordpress_expected_upload_paths(missing_media_refs)), 'attachment_media_refs': attachment_media_refs[:1000], 'attachment_expected_media_paths': attachment_expected_paths[:2000], 'attachment_expected_media_paths_text': '\n'.join(attachment_expected_paths[:2000]), 'wordpress_media_only_export': media_only_export, 'ignored_files': list(meta.get('ignored_files') or [])[:200], 'ignored_types': ignored_types, 'migration_notes': wordpress_notes, 'summary': {'items': len(rows), 'posts': len(post_rows), 'pages': len(page_rows), 'new': len(rows) - len(conflicts), 'conflicts': len(conflicts), 'media': len(media_rows), 'media_new': len([m for m in media_rows if m['state'] == 'new']), 'media_reuse': len([m for m in media_rows if m['state'] == 'reuse']), 'media_conflicts': len([m for m in media_rows if m['state'] == 'rename']), 'local_media': local_media_refs, 'tags_new': tags_new, 'tags_reuse': tags_reuse, 'categories': len(categories), 'ignored': ignored_count, 'shortcodes': shortcodes, 'external_media': external_media, 'missing_media': missing_media, 'media_affected_items': media_affected_items, 'internal_links': internal_links, 'unsupported_types': sum((int(v) for v in ignored_types.values())), 'wordpress_total_items': int(meta.get('wordpress_total_items') or len(rows)), 'wordpress_supported_items': int(meta.get('wordpress_supported_items') or len(rows)), 'wordpress_ignored_items': int(meta.get('wordpress_ignored_items') or 0), 'wordpress_attachment_items': int(meta.get('wordpress_attachment_items') or 0), 'wordpress_attachment_media_refs': len(attachment_media_refs), 'wordpress_attachment_expected_media_paths': len(attachment_expected_paths), 'wordpress_media_only_export': 1 if media_only_export else 0, 'wordpress_comments': int(meta.get('wordpress_comments') or 0), 'wordpress_custom_fields': int(meta.get('wordpress_custom_fields') or 0), 'wordpress_duplicate_ids': int(meta.get('wordpress_duplicate_ids') or 0), 'wordpress_generated_slugs': int(meta.get('wordpress_generated_slugs') or 0), 'wordpress_empty_slugs': int(meta.get('wordpress_empty_slugs') or 0), 'wordpress_long_titles': int(meta.get('wordpress_long_titles') or 0), 'wordpress_empty_titles': int(meta.get('wordpress_empty_titles') or 0), 'wordpress_slug_adjustments': int(meta.get('wordpress_slug_adjustments') or 0), 'wordpress_missing_uploads': int(missing_local_media or 0), 'wordpress_missing_upload_refs': len(missing_media_refs), 'wordpress_expected_media_paths': len(attachment_expected_paths) if media_only_export else len(wordpress_expected_upload_paths(missing_media_refs)), 'wordpress_unusual_statuses': int(meta.get('wordpress_unusual_statuses_total') or 0)}}

def apply_wordpress_import(project: Path | str, token: str, preview: dict[str, Any], archive_path: Path, conflict_strategy: str, conflict_map: dict[str, Any] | None, progress: Any=None, backup: dict[str, Any] | None=None) -> dict[str, Any]:
    from .application import merge_import_tags, refuse_import_route_conflicts, unique_slug_for_import
    from .archive_io import atomic_write_text, import_progress
    from .archives import create_backup
    from .config import project_path, read_site_config
    from .content import content_slug_set, load_pages, load_posts
    from .diagnostics import security_now, security_stamp, unique_report_path
    from .domain import now_timestamp, serialize_frontmatter, slugify
    from .html_reading import without_unstorable_controls
    from .i18n import _
    from .import_project import validate_project_import_conflict_plan
    from .import_storage import cleanup_import_preview, imports_dir
    from .wordpress_content import build_wordpress_link_map, wordpress_content_to_markdown, wordpress_featured_image_note, wordpress_records_from_archive
    project = project_path(project)
    import_progress(progress, 'validate', _('Checking conflict resolution …'))
    manual_slugs = validate_project_import_conflict_plan(project, preview, conflict_strategy, conflict_map)
    import_progress(progress, 'backup', _('Creating safety backup …'))
    backup = backup or create_backup(project, 'before_wordpress_import')
    records, meta = wordpress_records_from_archive(archive_path, progress=progress)
    records_by_file = {str(record.get('file') or ''): record for record in records}
    rows_by_file = {str(row.get('file') or ''): row for row in preview.get('items') or [] if isinstance(row, dict)}
    existing_by_kind = {'posts': {str(p.get('slug') or '') for p in load_posts(project)}, 'pages': {str(p.get('slug') or '') for p in load_pages(project)}}
    existing_all = content_slug_set(project)
    target_folder_by_kind = {'posts': project / 'content', 'pages': project / 'pages'}
    for folder_path in target_folder_by_kind.values():
        folder_path.mkdir(parents=True, exist_ok=True)
    imported = 0
    posts_imported = 0
    pages_imported = 0
    skipped = 0
    renamed = 0
    auto_renamed = 0
    manual_renamed = 0
    shortcodes = 0
    external_media = 0
    missing_media = 0
    media_affected_items = 0
    local_media_refs = 0
    internal_links = 0
    media_new = 0
    media_reused = 0
    media_renamed = 0
    tag_names: dict[str, str] = {}
    final_slugs: dict[str, str] = {}
    rows_to_import: list[tuple[str, dict[str, Any], dict[str, Any], str]] = []
    skipped_conflicts: list[dict[str, Any]] = []
    renamed_slugs: list[dict[str, Any]] = []
    import_progress(progress, 'plan', _('Preparing import plan …'), 0, len(rows_by_file))
    plan_step = max(1, len(rows_by_file) // 80) if rows_by_file else 1
    for plan_index, (file_key, row) in enumerate(rows_by_file.items(), 1):
        if plan_index == 1 or plan_index == len(rows_by_file) or plan_index % plan_step == 0:
            import_progress(progress, 'plan', _('Preparing conflicts and target slugs …'), plan_index, len(rows_by_file))
        record = records_by_file.get(file_key)
        if not record:
            continue
        item_kind = str(record.get('item_kind') or 'posts')
        slug = str(record.get('slug') or '')
        conflict = bool(row.get('conflict')) or slug in existing_all
        if conflict:
            if conflict_strategy == 'skip':
                skipped += 1
                skipped_conflicts.append({'title': record.get('title') or slug, 'slug': slug, 'file': file_key, 'item_kind': item_kind, 'item_label': row.get('item_label') or record.get('item_label') or 'Content', 'reason': row.get('reason') or _('Slug conflict')})
                final_slugs[file_key] = slug
                continue
            if conflict_strategy == 'manual':
                new_slug = manual_slugs.get(file_key)
                if not new_slug:
                    raise ValueError(_('Manual conflict resolution incomplete.'))
                if new_slug in existing_all:
                    raise ValueError(_('The manual slug “{slug}” is already taken.').format(slug=new_slug))
                old_slug = slug
                slug = new_slug
                renamed += 1
                manual_renamed += 1
                renamed_slugs.append({'title': record.get('title') or old_slug, 'old_slug': old_slug, 'new_slug': slug, 'file': file_key, 'item_kind': item_kind, 'method': 'manual'})
            else:
                old_slug = slug
                slug = unique_slug_for_import(existing_all, slug)
                renamed += 1
                auto_renamed += 1
                renamed_slugs.append({'title': record.get('title') or old_slug, 'old_slug': old_slug, 'new_slug': slug, 'file': file_key, 'item_kind': item_kind, 'method': 'auto'})
        existing_all.add(slug)
        final_slugs[file_key] = slug
        rows_to_import.append((file_key, row, record, slug))
    media_map: dict[str, str] = {}
    link_map = build_wordpress_link_map(records, final_slugs=final_slugs, config=read_site_config(project))
    import_progress(progress, 'write', _('Writing posts and pages …'), 0, len(rows_to_import))
    write_step = max(1, len(rows_to_import) // 80) if rows_to_import else 1
    for write_index, (file_key, row, record, slug) in enumerate(rows_to_import, 1):
        if write_index == 1 or write_index == len(rows_to_import) or write_index % write_step == 0:
            import_progress(progress, 'write', _('Writing posts and pages …'), write_index, len(rows_to_import), str(record.get('title') or slug))
        item_kind = str(record.get('item_kind') or 'posts')
        body_html = record.get('content_html') or ''
        body, stats = wordpress_content_to_markdown(body_html, media_map=media_map, link_map=link_map)
        if not body and record.get('excerpt_html'):
            body_html = record.get('excerpt_html') or ''
            body, excerpt_stats = wordpress_content_to_markdown(body_html, media_map=media_map, link_map=link_map)
            stats = {k: stats.get(k, 0) + excerpt_stats.get(k, 0) for k in set(stats) | set(excerpt_stats)}
        meta_out: dict[str, Any] = {'title': record.get('title') or slug.replace('-', ' ').title(), 'date': record.get('date') or now_timestamp(), 'modified': record.get('modified') or record.get('date') or now_timestamp(), 'status': 'entwurf', 'source_status': record.get('status') or 'entwurf', 'import_source': 'wordpress', 'needs_review': 'yes', 'slug': slug}
        if item_kind == 'posts':
            if record.get('category'):
                meta_out['category'] = record.get('category')
            if record.get('tags'):
                meta_out['tags'] = record.get('tags')
                for tag in record.get('tags') or []:
                    tag_slug = slugify(tag)
                    if tag_slug:
                        tag_names[tag_slug] = str(tag)
        if record.get('summary'):
            meta_out['summary'] = record.get('summary')
        body = str(body or '').strip() or '_' + _('Content imported from WordPress without readable text.') + '_'
        featured_note = wordpress_featured_image_note(record, stats, body_html)
        body = f'{featured_note}\n\n{body}' if featured_note else body
        body = without_unstorable_controls(body)
        media_affected_items += 1 if int(stats.get('external_media') or 0) + int(stats.get('missing_media') or 0) else 0
        target = target_folder_by_kind[item_kind] / f'{slug}.md'
        atomic_write_text(target, serialize_frontmatter(meta_out, body))
        imported += 1
        if item_kind == 'posts':
            posts_imported += 1
        else:
            pages_imported += 1
        shortcodes += int(stats.get('shortcodes') or 0)
        external_media += int(stats.get('external_media') or 0)
        missing_media += int(stats.get('missing_media') or 0)
        local_media_refs += int(stats.get('local_media') or 0)
        internal_links += int(stats.get('internal_links') or 0)
    import_progress(progress, 'tags', _('Merging tags …'))
    tag_payload = [{'name': name, 'slug': slug, 'description': _('Imported from WordPress.')} for slug, name in sorted(tag_names.items())]
    tags_added, tags_reused = merge_import_tags(project, tag_payload)
    ignored_types = meta.get('ignored_types') or {}
    ignored_count = len(meta.get('ignored_files') or []) + sum((int(v) for v in ignored_types.values()))
    refuse_import_route_conflicts(project, backup)
    report = {'ok': True, 'kind': 'wordpress_import', 'import_kind': 'wordpress', 'applied_at': security_now(), 'source': archive_path.name, 'wordpress_source_file': meta.get('source_name', archive_path.name), 'conflict_strategy': conflict_strategy, 'safety_backup': backup.get('file', ''), 'counts': {'imported': imported, 'posts_imported': posts_imported, 'pages_imported': pages_imported, 'skipped': skipped, 'renamed': renamed, 'auto_renamed': auto_renamed, 'manual_renamed': manual_renamed, 'preview_conflicts': len(preview.get('conflicts') or []), 'media_new': media_new, 'media_reused': media_reused, 'media_renamed': media_renamed, 'tags_added': tags_added, 'tags_reused': tags_reused, 'ignored': ignored_count, 'shortcodes': shortcodes, 'external_media': external_media, 'missing_media': missing_media + int(preview.get('summary', {}).get('wordpress_missing_uploads') or 0), 'media_affected_items': media_affected_items, 'local_media': local_media_refs, 'internal_links': internal_links, 'unsupported_types': sum((int(v) for v in ignored_types.values())), 'wordpress_total_items': int(meta.get('wordpress_total_items') or 0), 'wordpress_supported_items': int(meta.get('wordpress_supported_items') or 0), 'wordpress_ignored_items': int(meta.get('wordpress_ignored_items') or 0), 'wordpress_comments': int(meta.get('wordpress_comments') or 0), 'wordpress_custom_fields': int(meta.get('wordpress_custom_fields') or 0), 'wordpress_duplicate_ids': int(meta.get('wordpress_duplicate_ids') or 0), 'wordpress_generated_slugs': int(meta.get('wordpress_generated_slugs') or 0), 'wordpress_empty_slugs': int(meta.get('wordpress_empty_slugs') or 0), 'wordpress_long_titles': int(meta.get('wordpress_long_titles') or 0), 'wordpress_empty_titles': int(meta.get('wordpress_empty_titles') or 0), 'wordpress_slug_adjustments': int(meta.get('wordpress_slug_adjustments') or 0), 'wordpress_missing_uploads': int(preview.get('summary', {}).get('wordpress_missing_uploads') or 0), 'wordpress_unusual_statuses': int(meta.get('wordpress_unusual_statuses_total') or 0)}, 'skipped_conflicts': skipped_conflicts[:500], 'renamed_slugs': renamed_slugs[:500], 'unsupported_types_detail': [{'type': str(key), 'count': int(value)} for key, value in sorted((ignored_types or {}).items(), key=lambda kv: str(kv[0]))], 'missing_media_refs': list(preview.get('missing_media_refs') or [])[:1000], 'wordpress_warnings': {'duplicate_ids': int(meta.get('wordpress_duplicate_ids') or 0), 'generated_slugs': int(meta.get('wordpress_generated_slugs') or 0), 'empty_slugs': int(meta.get('wordpress_empty_slugs') or 0), 'long_titles': int(meta.get('wordpress_long_titles') or 0), 'empty_titles': int(meta.get('wordpress_empty_titles') or 0), 'slug_adjustments': int(meta.get('wordpress_slug_adjustments') or 0), 'missing_uploads': int(preview.get('summary', {}).get('wordpress_missing_uploads') or 0), 'unusual_statuses': dict(meta.get('wordpress_unusual_statuses') or {})}, 'message': _('WordPress import finished. A safety backup was created automatically beforehand. For “All content” WordPress exports, posts and pages were imported; comments, menus, attachments, custom fields and other WordPress specifics stay out by design.'), 'source_format': 'wordpress', 'migration_notes': preview.get('migration_notes') or []}
    report_path = unique_report_path(imports_dir(project), f'werkstatt-wordpress-import-{security_stamp()}')
    atomic_write_text(report_path, json.dumps(report, ensure_ascii=False, indent=2) + '\n')
    report['report'] = str(report_path)
    cleanup_import_preview(project, token)
    return report
