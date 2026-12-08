# SPDX-License-Identifier: AGPL-3.0-only
# Werkstatt – © 2026 Jools – https://kjojo.de
# GNU AGPL v3 with additional terms under section 7, see LICENSE
"""Public application boundary for Werkstatt's local adapters.

CLI, HTTP and build entry points import supported use cases from this module.
Internal core modules never depend on this facade.
"""
from __future__ import annotations

from .application import apply_import, prepare_import, reset_project
from .archive_io import open_contained_file
from .archives import create_backup, create_export
from .checks import check_full_run, check_project, check_stability, write_check_report
from .config import custom_html_problems, list_theme_catalog, list_theme_problems, read_site_config, save_site_form, settings_changed_in_form, strict_json_loads
from .content import (
    delete_post, get_page, get_post, is_future_publication_date,
    is_public_status, load_pages, load_posts, localize_starter_project, require_entry_slug, save_page, save_post,
)
from .contracts import ImportCancelled, ProjectStateError
from .diagnostics import list_security_files, read_security_report
from .domain import _SLUG_TRANSLITERATION as SLUG_LETTERS, today, url_parts
from .i18n import _, get_backend_language, set_backend_language
from .import_storage import cleanup_import_preview, restore_existing_backup
from .limits import MAX_ARCHIVE_MEMBER_BYTES, MAX_ARCHIVE_UPLOAD_BODY_BYTES, MAX_MEDIA_UPLOAD_BODY_BYTES, MAX_PROJECT_FILE_BYTES, MIB
from .locking import _build_process_lock, _lock_error_is_contention, _open_lock_file, _synchronized
from .media import delete_media, list_media
from .moved_links import move_links_to_address
from .structure_links import import_offering_links, reset_offering_links, save_site_offering_links, taxonomy_offering_links
from .page_render import render_design_preview, render_page_preview, render_post_preview
from .persistence import (
    _recover_project_transactions, consume_uploaded_tempfile, save_site_and_css, upload_file,
)
from .restore import restore_backup
from .routing import category_url, post_url, relativize_public_html_urls, reserved_content_paths, structure_summary
from .settings_merge import empty_trash_seen, site_rows_shown, trash_rows_shown, trashed_by
from .site_build import build_site
from .starter import damaged_project_has_content, initialize_project, localize_sample_project, preview_sample_localization
from .taxonomy import (
    edit_category, list_categories, list_tags, merge_categories, merge_tags, read_tag_registry, rename_category,
    save_tag, state_file_validation_errors, taxonomy_name_key, trash_menu_item, trash_widget_item,
)
from .taxonomy_delete import DeletionPreviewOutdated, delete_as_asked, delete_categories, delete_category, delete_preview, delete_tag, delete_tags
from .theme_styles import list_themes, read_custom_css, validate_custom_css_text
from .trash import delete_page, empty_trash, list_trash, purge_trash_item, restore_trash_item, restore_trash_item_naming_media
from .version import APP_VERSION

__all__ = [
    "APP_VERSION", "url_parts", "ImportCancelled", "ProjectStateError", "_",
    "MAX_ARCHIVE_MEMBER_BYTES", "MAX_ARCHIVE_UPLOAD_BODY_BYTES", "MAX_MEDIA_UPLOAD_BODY_BYTES", "MAX_PROJECT_FILE_BYTES", "MIB",
    "_build_process_lock", "_lock_error_is_contention", "_open_lock_file", "_recover_project_transactions", "_synchronized", "apply_import",
    "build_site", "check_full_run", "check_project", "check_stability", "damaged_project_has_content",
    "cleanup_import_preview", "create_backup", "create_export", "delete_media",
    "DeletionPreviewOutdated", "delete_as_asked", "delete_categories", "delete_category", "delete_page", "delete_post", "delete_preview", "delete_tag", "delete_tags", "edit_category", "empty_trash", "empty_trash_seen", "get_backend_language",
    "get_page", "get_post", "initialize_project", "is_future_publication_date",
    "is_public_status", "list_categories", "list_media", "list_security_files",
    "list_tags", "list_theme_catalog", "list_theme_problems", "list_themes", "list_trash", "load_pages",
    "load_posts", "localize_sample_project", "localize_starter_project",
    "merge_categories", "merge_tags", "post_url", "category_url", "SLUG_LETTERS", "site_rows_shown", "trash_rows_shown", "trashed_by", "prepare_import",
    "preview_sample_localization", "purge_trash_item", "read_custom_css",
    "read_security_report", "read_site_config", "read_tag_registry", "rename_category",
    "render_design_preview", "render_page_preview", "render_post_preview",
    "reset_project", "restore_backup", "restore_existing_backup", "restore_trash_item", "restore_trash_item_naming_media",
    "custom_html_problems", "save_page", "save_post", "move_links_to_address", "save_site_offering_links", "reset_offering_links", "import_offering_links", "taxonomy_offering_links", "save_site_and_css", "save_site_form", "save_tag", "settings_changed_in_form", "require_entry_slug",
    "set_backend_language", "state_file_validation_errors", "strict_json_loads", "taxonomy_name_key",
    "open_contained_file", "relativize_public_html_urls", "reserved_content_paths", "structure_summary", "today", "trash_menu_item",
    "trash_widget_item", "consume_uploaded_tempfile", "upload_file", "validate_custom_css_text", "write_check_report",
]
