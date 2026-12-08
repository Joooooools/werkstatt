# SPDX-License-Identifier: AGPL-3.0-only
# Werkstatt – © 2026 Jools – https://kjojo.de
# GNU AGPL v3 with additional terms under section 7, see LICENSE
"""First-run project initialization and localized starter content."""

from __future__ import annotations

import contextlib


import threading as _threading


import json

import copy


import os

import shutil



from pathlib import Path
from typing import Any


from .locking import _synchronized

def _sample_menu_item(sample_id: str, label: str, url: str, enabled: str='yes') -> dict[str, Any]:
    return {'werkstatt_sample_id': sample_id, 'label': label, 'url': url, 'enabled': enabled}

def _sample_widget(sample_id: str, typ: str, title: str, enabled: str, count: str='', text: str='') -> dict[str, Any]:
    return {'werkstatt_sample_id': sample_id, 'type': typ, 'title': title, 'enabled': enabled, 'count': count, 'text': text, 'menu_key': 'widget'}
# The legal notice and privacy pages of the sample are drafts and are not built;
# their footer menu entries start switched off so that switching the footer menu
# on does not put two dead links on every page (F-17).
STARTER_LOCALIZED_SITE_DE: dict[str, Any] = {'fediverse_share_style': 'compact', 'title': 'Meine Webseite', 'subtitle': 'Notizen, Projekte und Texte', 'intro_title': 'Willkommen', 'intro_text': 'Hier entsteht eine neue statische Webseite.', 'language': 'de', 'meta_description': '', 'category_slug': 'kategorien', 'category_permalink_fallback': 'allgemein', 'last_updated_text': 'Letztes Update:', 'post_section_slug': 'blog', 'post_section_title': 'Blog', 'post_section_description': 'Alle veröffentlichten Beiträge.', 'archive_slug': 'archiv', 'search_slug': 'suche', 'pagination_slug': 'seite', 'menu': [_sample_menu_item('header_archive', 'Archiv', '/archiv/'), _sample_menu_item('header_rss', 'RSS', '/feed.xml')], 'footer_menu': [_sample_menu_item('footer_legal', 'Impressum', '/impressum/', 'no'), _sample_menu_item('footer_privacy', 'Datenschutz', '/datenschutz/', 'no'), _sample_menu_item('footer_rss', 'RSS', '/feed.xml', 'no')], 'widget_menu': [_sample_menu_item('widget_archive', 'Archiv', '/archiv/'), _sample_menu_item('widget_tags', 'Tags', '/tags/'), _sample_menu_item('widget_rss', 'RSS', '/feed.xml', 'no')], 'widgets': [_sample_widget('latest', 'latest', 'Neueste Beiträge', 'yes', '5'), _sample_widget('tags', 'tags', 'Tags', 'yes', '20'), _sample_widget('categories', 'categories', 'Kategorien', 'no', '20'), _sample_widget('archive', 'archive', 'Archiv', 'no', '12'), _sample_widget('about', 'about', 'Über diese Seite', 'no', text='Ein kleines autarkes Webprojekt.'), _sample_widget('rss', 'rss', 'RSS', 'no'), _sample_widget('last_updated', 'last_updated', 'Letztes Update', 'no'), _sample_widget('menu', 'menu', 'Menü', 'no'), _sample_widget('text', 'text', 'Notiz', 'no', text='Freier Text für die Seitenleiste.'), _sample_widget('html', 'html', 'HTML', 'no')]}
STARTER_LOCALIZED_SITE_EN: dict[str, Any] = {'fediverse_share_style': 'compact', 'title': 'My Website', 'subtitle': 'Notes, projects and texts', 'intro_title': 'Welcome', 'intro_text': 'A new static website starts here.', 'language': 'en', 'meta_description': '', 'category_slug': 'categories', 'category_permalink_fallback': 'general', 'last_updated_text': 'Last update:', 'post_section_slug': 'blog', 'post_section_title': 'Blog', 'post_section_description': 'All published posts.', 'archive_slug': 'archive', 'search_slug': 'search', 'pagination_slug': 'page', 'menu': [_sample_menu_item('header_archive', 'Archive', '/archive/'), _sample_menu_item('header_rss', 'RSS', '/feed.xml')], 'footer_menu': [_sample_menu_item('footer_legal', 'Legal notice', '/legal-notice/', 'no'), _sample_menu_item('footer_privacy', 'Privacy', '/privacy/', 'no'), _sample_menu_item('footer_rss', 'RSS', '/feed.xml', 'no')], 'widget_menu': [_sample_menu_item('widget_archive', 'Archive', '/archive/'), _sample_menu_item('widget_tags', 'Tags', '/tags/'), _sample_menu_item('widget_rss', 'RSS', '/feed.xml', 'no')], 'widgets': [_sample_widget('latest', 'latest', 'Latest posts', 'yes', '5'), _sample_widget('tags', 'tags', 'Tags', 'yes', '20'), _sample_widget('categories', 'categories', 'Categories', 'no', '20'), _sample_widget('archive', 'archive', 'Archive', 'no', '12'), _sample_widget('about', 'about', 'About this site', 'no', text='A small self-contained web project.'), _sample_widget('rss', 'rss', 'RSS', 'no'), _sample_widget('last_updated', 'last_updated', 'Last update', 'no'), _sample_widget('menu', 'menu', 'Menu', 'no'), _sample_widget('text', 'text', 'Note', 'no', text='Free text for the sidebar.'), _sample_widget('html', 'html', 'HTML', 'no')]}

def _sample_meta(sample_id: str, values: dict[str, Any]) -> dict[str, Any]:
    from .domain import STARTER_REVISION
    meta = copy.deepcopy(values)
    meta['werkstatt_sample_id'] = sample_id
    meta['werkstatt_sample_revision'] = STARTER_REVISION
    return meta
STARTER_CONTENT_DE: dict[str, tuple[str, dict[str, Any], str]] = {'welcome': ('content/willkommen.md', _sample_meta('welcome_post', {'title': 'Willkommen bei Werkstatt', 'date': '2026-01-15T10:00', 'modified': '2026-01-15T10:30', 'category': 'Allgemein', 'tags': 'start, werkstatt', 'status': 'veröffentlicht', 'summary': 'Ein kurzer Beispielbeitrag mit den wichtigsten Möglichkeiten.', 'image': '', 'slug': 'willkommen', 'seo_title': '', 'meta_description': '', 'canonical': '', 'robots': 'inherit', 'author': ''}), 'Dies ist ein Beispielbeitrag. Du kannst ihn bearbeiten, als Vorlage behalten oder in den Papierkorb legen.\n\n## Was ist ein Beitrag?\n\nBeiträge eignen sich für Neuigkeiten, Notizen, Artikel oder Projektberichte. Sie besitzen ein Veröffentlichungsdatum und können mit Tags und Kategorien geordnet werden.\n\n## Einige Beispiele\n\n- **Fetter Text** und *kursiver Text*\n- Aufzählungen\n- Links, Bilder und Downloads\n- kleine Code- oder Textbeispiele\n\n```txt\necho "Hallo Welt!"\n```\n\nWenn du deine Webseite veröffentlichen möchtest, klicke oben auf **Webseite bauen** und lade anschließend den Inhalt des Ordners `public/` auf deinen Webspace.'), 'legal': ('pages/impressum.md', _sample_meta('legal_page', {'title': 'Impressum', 'date': '2026-01-15T10:05', 'modified': '2026-01-15T10:05', 'slug': 'impressum', 'status': 'entwurf', 'summary': 'Platzhalter für deine Anbieterangaben.', 'image': '', 'seo_title': '', 'meta_description': '', 'canonical': '', 'robots': 'inherit', 'show_in_menu': 'no', 'menu_label': 'Impressum', 'sort_order': '100'}), 'Dies ist ein Platzhalter. Ersetze diesen Text durch deine eigenen Anbieterangaben.\n\nTypische Angaben können Name, Anschrift und eine Kontaktmöglichkeit umfassen. Welche Angaben du benötigst, hängt von deiner Webseite und deinem Land ab.'), 'privacy': ('pages/datenschutz.md', _sample_meta('privacy_page', {'title': 'Datenschutz', 'date': '2026-01-15T10:10', 'modified': '2026-01-15T10:10', 'slug': 'datenschutz', 'status': 'entwurf', 'summary': 'Platzhalter für deine Datenschutzhinweise.', 'image': '', 'seo_title': '', 'meta_description': '', 'canonical': '', 'robots': 'inherit', 'show_in_menu': 'no', 'menu_label': 'Datenschutz', 'sort_order': '110'}), 'Dies ist ein Platzhalter. Ersetze diesen Text durch deine tatsächlichen Datenschutzhinweise.\n\nWerkstatt erzeugt statische Webseiten und bindet standardmäßig keine externen Dienste, Tracker oder Cookies ein. Prüfe trotzdem, welche Inhalte du selbst ergänzt, zum Beispiel Bilder, Formulare, Karten oder eingebettete Medien.'), 'terms': ('pages/nutzungsbedingungen.md', _sample_meta('terms_page', {'title': 'Nutzungsbedingungen', 'date': '2026-01-15T10:15', 'modified': '2026-01-15T10:15', 'slug': 'nutzungsbedingungen', 'status': 'entwurf', 'summary': 'Optionaler Platzhalter für Bedingungen oder Hinweise.', 'image': '', 'seo_title': '', 'meta_description': '', 'canonical': '', 'robots': 'inherit', 'show_in_menu': 'no', 'menu_label': 'Nutzungsbedingungen', 'sort_order': '120'}), 'Diese Seite ist optional. Viele kleine Webseiten benötigen keine eigenen Nutzungsbedingungen.\n\nDu kannst sie löschen, in den Papierkorb legen oder für eigene Hinweise verwenden, zum Beispiel für Projektregeln, Lizenzhinweise oder Bedingungen für Downloads.')}
STARTER_CONTENT_EN: dict[str, tuple[str, dict[str, Any], str]] = {'welcome': ('content/welcome.md', _sample_meta('welcome_post', {'title': 'Welcome to Werkstatt', 'date': '2026-01-15T10:00', 'modified': '2026-01-15T10:30', 'category': 'General', 'tags': 'start, werkstatt', 'status': 'published', 'summary': 'A short sample post showing the most important options.', 'image': '', 'slug': 'welcome', 'seo_title': '', 'meta_description': '', 'canonical': '', 'robots': 'inherit', 'author': ''}), 'This is a sample post. You can edit it, keep it as a template, or move it to the trash.\n\n## What is a post?\n\nPosts are useful for news, notes, articles, or project reports. They have a publication date and can be organized with tags and categories.\n\n## A few examples\n\n- **Bold text** and *italic text*\n- Bullet points\n- Links, images, and downloads\n- small code or text examples\n\n```txt\necho "Hello world!"\n```\n\nWhen you want to publish your website, click **Build website** at the top and then upload the contents of the `public/` folder to your web space.'), 'legal': ('pages/legal-notice.md', _sample_meta('legal_page', {'title': 'Legal notice', 'date': '2026-01-15T10:05', 'modified': '2026-01-15T10:05', 'slug': 'legal-notice', 'status': 'draft', 'summary': 'Placeholder for your legal provider information.', 'image': '', 'seo_title': '', 'meta_description': '', 'canonical': '', 'robots': 'inherit', 'show_in_menu': 'no', 'menu_label': 'Legal notice', 'sort_order': '100'}), 'This is a placeholder. Replace this text with your own provider information.\n\nTypical information can include a name, address, and contact option. Which details you need depends on your website and your country.'), 'privacy': ('pages/privacy.md', _sample_meta('privacy_page', {'title': 'Privacy', 'date': '2026-01-15T10:10', 'modified': '2026-01-15T10:10', 'slug': 'privacy', 'status': 'draft', 'summary': 'Placeholder for your privacy notes.', 'image': '', 'seo_title': '', 'meta_description': '', 'canonical': '', 'robots': 'inherit', 'show_in_menu': 'no', 'menu_label': 'Privacy', 'sort_order': '110'}), 'This is a placeholder. Replace this text with your real privacy information.\n\nWerkstatt generates static websites and does not include external services, trackers, or cookies by default. Still check which content you add yourself, for example images, forms, maps, or embedded media.'), 'terms': ('pages/terms.md', _sample_meta('terms_page', {'title': 'Terms', 'date': '2026-01-15T10:15', 'modified': '2026-01-15T10:15', 'slug': 'terms', 'status': 'draft', 'summary': 'Optional placeholder for terms or notes.', 'image': '', 'seo_title': '', 'meta_description': '', 'canonical': '', 'robots': 'inherit', 'show_in_menu': 'no', 'menu_label': 'Terms', 'sort_order': '120'}), 'This page is optional. Many small websites do not need their own terms.\n\nYou can delete it, move it to the trash, or use it for your own notes, for example project rules, license notes, or terms for downloads.')}
STARTER_TAGS_DE: list[dict[str, Any]] = [{'werkstatt_sample_id': 'tag_start', 'name': 'start', 'slug': 'start', 'description': 'Beispieltag für erste Inhalte.'}, {'werkstatt_sample_id': 'tag_werkstatt', 'name': 'werkstatt', 'slug': 'werkstatt', 'description': 'Beispieltag für Notizen zu diesem Projekt.'}]
STARTER_TAGS_EN: list[dict[str, Any]] = [{'werkstatt_sample_id': 'tag_start', 'name': 'start', 'slug': 'start', 'description': 'Sample tag for first content.'}, {'werkstatt_sample_id': 'tag_werkstatt', 'name': 'werkstatt', 'slug': 'werkstatt', 'description': 'Sample tag for notes about this project.'}]

def _starter_language(lang: Any) -> str:
    return 'de' if str(lang or '').strip().lower().startswith('de') else 'en'

def _public_language_from_config(config: dict[str, Any] | None) -> str:
    """Return the public website language independently of the UI language."""
    return 'de' if str((config or {}).get('language') or '').strip().lower().startswith('de') else 'en'

def _starter_site_overrides(lang: str) -> dict[str, Any]:
    return copy.deepcopy(STARTER_LOCALIZED_SITE_DE if _starter_language(lang) == 'de' else STARTER_LOCALIZED_SITE_EN)

def _starter_content(lang: str) -> dict[str, tuple[str, dict[str, Any], str]]:
    return copy.deepcopy(STARTER_CONTENT_DE if _starter_language(lang) == 'de' else STARTER_CONTENT_EN)

def _starter_tags(lang: str) -> list[dict[str, Any]]:
    return copy.deepcopy(STARTER_TAGS_DE if _starter_language(lang) == 'de' else STARTER_TAGS_EN)

def localized_sample_site(lang: str='en', studio_language: str | None=None) -> dict[str, Any]:
    from .defaults import DEFAULT_SITE
    language = _starter_language(lang)
    data = copy.deepcopy(DEFAULT_SITE)
    data.update(_starter_site_overrides(language))
    data['sidebar_enabled'] = 'yes'
    data['language'] = language
    data['studio_language'] = _starter_language(studio_language or language)
    data['setup_completed'] = 'yes'
    data['starter_profile'] = 'sample'
    data['starter_language'] = language
    return data

def localized_empty_site(lang: str='en', studio_language: str | None=None, *, setup_completed: bool=True) -> dict[str, Any]:
    language = _starter_language(lang)
    data = localized_sample_site(language, studio_language or language)
    data['menu'] = []
    data['footer_menu'] = []
    data['widget_menu'] = []
    data['widgets'] = []
    data['footer_menu_enabled'] = 'no'
    data['sidebar_enabled'] = 'no'
    data['setup_completed'] = 'yes' if setup_completed else 'no'
    data['starter_profile'] = 'empty' if setup_completed else 'uninitialized'
    data['starter_language'] = language if setup_completed else ''
    if not setup_completed:
        data['studio_language'] = ''
    return data

def localized_default_site(lang: str='en', studio_language: str | None=None) -> dict[str, Any]:
    """Return localized general defaults without sample-only presentation choices."""
    from .defaults import DEFAULT_SITE
    data = localized_sample_site(lang, studio_language)
    data['sidebar_enabled'] = copy.deepcopy(DEFAULT_SITE['sidebar_enabled'])
    return data

def _starter_document_text(meta: dict[str, Any], body: str) -> str:
    from .domain import serialize_frontmatter
    return serialize_frontmatter(copy.deepcopy(meta), body)

def _starter_documents(lang: str) -> dict[str, str]:
    return {rel: _starter_document_text(meta, body) for rel, meta, body in _starter_content(lang).values()}

def _replace_tree_with_files(project: Path, folder_name: str, files: dict[str, str]) -> None:
    from .archive_io import atomic_write_text
    folder = project / folder_name
    if folder.exists() or folder.is_symlink():
        if folder.is_dir() and (not folder.is_symlink()):
            shutil.rmtree(folder)
        else:
            folder.unlink(missing_ok=True)
    folder.mkdir(parents=True, exist_ok=True)
    prefix = folder_name.rstrip('/') + '/'
    for rel, value in files.items():
        if not rel.startswith(prefix):
            continue
        target = project / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        atomic_write_text(target, value)

STARTER_WORKSPACE_NAME = '.werkstatt-starter'
STARTER_JOURNAL_NAME = '.werkstatt-starter-journal.json'
STARTER_TRACKED_PATHS = ('site.json', 'tags.json', 'content', 'pages')
# The journal says which of its two phases the run reached. Without that the
# snapshot alone had to answer a question it cannot: a cleanup interrupted
# halfway looks exactly like a snapshot that is still needed, and rolling such a
# half-deleted snapshot back deletes current files it no longer holds.
STARTER_PHASE_SNAPSHOT = 'snapshot'
STARTER_PHASE_COMMITTED = 'committed'
STARTER_JOURNAL_VERSION = 2


def _fsync_path(path: Path) -> None:
    """Best-effort fsync of one file, so a snapshot survives a power loss."""
    try:
        fd = os.open(str(path), os.O_RDONLY | getattr(os, 'O_NOFOLLOW', 0))
    except OSError:
        return
    try:
        os.fsync(fd)
    except OSError:
        pass
    finally:
        os.close(fd)


def _starter_snapshot_into(project: Path, backup: Path) -> list[dict[str, Any]]:
    """Copy the paths a starter run replaces, links included, into ``backup``.

    Returns a manifest describing what was saved - one entry per tracked path,
    including the ones that did not exist. Recovery needs that list to tell a
    complete snapshot from a half-deleted one, and to know which paths a
    rollback has to remove rather than restore.

    Everything is flushed to disk before the caller records the journal, because
    the journal is written durably: without this the journal could reach the
    platter while the snapshot it describes had not, and a power loss would
    leave exactly the incomplete snapshot this manifest exists to detect.
    """
    from .archive_io import _fsync_directory
    manifest: list[dict[str, Any]] = []
    for rel in STARTER_TRACKED_PATHS:
        source = project / rel
        target = backup / rel
        if source.is_symlink():
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(os.readlink(source), encoding='utf-8')
            target.with_suffix(target.suffix + '.symlink').touch()
            manifest.append({'path': rel, 'kind': 'symlink'})
        elif source.is_dir():
            shutil.copytree(source, target)
            files = sorted((entry.relative_to(source).as_posix() for entry in source.rglob('*') if entry.is_file() or entry.is_symlink()))
            manifest.append({'path': rel, 'kind': 'dir', 'files': files})
        elif source.exists():
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, target)
            manifest.append({'path': rel, 'kind': 'file'})
        else:
            manifest.append({'path': rel, 'kind': 'absent'})
    for entry in backup.rglob('*'):
        if entry.is_file() and (not entry.is_symlink()):
            _fsync_path(entry)
        elif entry.is_dir() and (not entry.is_symlink()):
            _fsync_directory(entry)
    _fsync_directory(backup)
    return manifest


def _starter_snapshot_gaps(backup: Path, manifest: list[dict[str, Any]]) -> list[str]:
    """Name every manifest entry the snapshot no longer holds.

    A snapshot that is gone entirely is the most incomplete one there is, so it
    is reported here rather than read as "nothing to roll back".
    """
    missing: list[str] = []
    if not backup.is_dir() or backup.is_symlink():
        return [entry.get('path') or '?' for entry in manifest if entry.get('kind') != 'absent'] or ['?']
    for entry in manifest:
        rel = str(entry.get('path') or '')
        kind = str(entry.get('kind') or '')
        saved = backup / rel
        if kind == 'absent':
            continue
        if kind == 'symlink':
            # Both halves are needed: the marker says it was a link, the file
            # beside it holds the target the link has to be recreated from.
            if not saved.with_suffix(saved.suffix + '.symlink').exists() or not saved.is_file():
                missing.append(rel)
            continue
        if kind == 'file':
            if not saved.is_file():
                missing.append(rel)
            continue
        if kind == 'dir':
            if not saved.is_dir():
                missing.append(rel)
                continue
            for name in entry.get('files') or []:
                inner = saved / Path(str(name))
                if not (inner.exists() or inner.is_symlink()):
                    missing.append(f'{rel}/{name}')
    return missing


def _starter_restore_from(project: Path, backup: Path, manifest: list[dict[str, Any]] | None=None) -> None:
    """Put every tracked path back exactly as the snapshot found it.

    With a manifest each path is restored to the recorded state, including the
    ones that were absent before the run and therefore have to go again. Without
    one - a journal written by an older version - nothing is deleted that the
    snapshot cannot put back, because deleting first and finding no replacement
    is how a current file used to disappear for good.
    """
    entries = manifest if manifest is not None else [{'path': rel, 'kind': ''} for rel in STARTER_TRACKED_PATHS]
    for entry in entries:
        rel = str(entry.get('path') or '')
        kind = str(entry.get('kind') or '')
        if not rel:
            continue
        current = project / rel
        saved = backup / rel
        symlink_marker = saved.with_suffix(saved.suffix + '.symlink')
        if not kind and not (saved.exists() or symlink_marker.exists()):
            continue
        # Everything the replacement needs is read before the current path is
        # removed. Reading afterwards meant a snapshot half of which had gone
        # missing took the current file with it and then failed.
        link_target = saved.read_text(encoding='utf-8') if symlink_marker.exists() else None
        if current.is_dir() and (not current.is_symlink()):
            shutil.rmtree(current)
        else:
            current.unlink(missing_ok=True)
        if kind == 'absent':
            continue
        if link_target is not None:
            current.parent.mkdir(parents=True, exist_ok=True)
            current.symlink_to(link_target)
        elif saved.is_dir():
            shutil.copytree(saved, current)
        elif saved.exists():
            current.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(saved, current)


def _read_starter_journal(journal: Path) -> dict[str, Any] | None:
    """Return the parsed journal, or ``None`` when there is none to act on."""
    from .config import strict_json_loads
    from .contracts import ProjectStateError
    from .i18n import _
    try:
        raw = journal.read_text(encoding='utf-8')
    except FileNotFoundError:
        return None
    except (OSError, UnicodeDecodeError) as exc:
        raise ProjectStateError(_('An interrupted first-run setup left a journal that could not be read: {error}. Manual inspection is required: {path}').format(error=exc, path=journal))
    try:
        parsed = strict_json_loads(raw)
    except Exception:
        raise ProjectStateError(_('An interrupted first-run setup left a journal that is not valid. Manual inspection is required: {path}').format(path=journal))
    if not isinstance(parsed, dict) or parsed.get('op') != 'starter':
        raise ProjectStateError(_('An interrupted first-run setup left a journal that is not valid. Manual inspection is required: {path}').format(path=journal))
    version = parsed.get('version')
    if version not in {1, STARTER_JOURNAL_VERSION}:
        raise ProjectStateError(_('An interrupted first-run setup left a journal that is not valid. Manual inspection is required: {path}').format(path=journal))
    return parsed


def _starter_journal_manifest(parsed: dict[str, Any], journal: Path) -> list[dict[str, Any]] | None:
    """Validate the recorded manifest, or ``None`` for a version-1 journal."""
    from .contracts import ProjectStateError
    from .i18n import _
    if parsed.get('version') != STARTER_JOURNAL_VERSION:
        return None
    entries = parsed.get('entries')
    known = {rel for rel in STARTER_TRACKED_PATHS}
    if not isinstance(entries, list) or not entries:
        raise ProjectStateError(_('An interrupted first-run setup left a journal that is not valid. Manual inspection is required: {path}').format(path=journal))
    for entry in entries:
        if not isinstance(entry, dict) or entry.get('path') not in known or entry.get('kind') not in {'file', 'dir', 'symlink', 'absent'}:
            raise ProjectStateError(_('An interrupted first-run setup left a journal that is not valid. Manual inspection is required: {path}').format(path=journal))
        files = entry.get('files')
        if entry.get('kind') == 'dir' and (not isinstance(files, list) or any((not isinstance(name, str) or name.startswith('/') or '..' in Path(name).parts for name in files))):
            raise ProjectStateError(_('An interrupted first-run setup left a journal that is not valid. Manual inspection is required: {path}').format(path=journal))
    return entries


_STARTER_OWNER = _threading.local()


def recover_starter_journal(project: Path | str) -> bool:
    """Roll an interrupted first-run setup or sample localization back.

    The starter writes several files, and the settings - including the flag that
    says setup is finished - are among the first. A hard kill in the middle used
    to leave a project marked as set up but without the content that belongs to
    it, and the setup refused to run again because the flag was already there.
    The snapshot now lives beside the project instead of in a temporary folder,
    so the next locked entry point can put the previous state back.

    Returns True if a snapshot was found and rolled back.
    """
    from .archive_io import _fsync_directory
    from .config import project_path
    from .contracts import ProjectStateError
    from .i18n import _
    # The starter takes the project lock and then writes through entry points
    # that run recovery themselves. Without this guard the run would roll its own
    # snapshot back mid-transaction and delete the journal that describes it.
    if getattr(_STARTER_OWNER, 'active', False):
        return False
    project = project_path(project)
    journal = project / STARTER_JOURNAL_NAME
    workspace = project / STARTER_WORKSPACE_NAME
    parsed = _read_starter_journal(journal)
    if parsed is None:
        if workspace.exists():
            shutil.rmtree(workspace, ignore_errors=True)
        return False
    manifest = _starter_journal_manifest(parsed, journal)
    # A committed run is finished; its snapshot is bookkeeping the cleanup did
    # not get to delete. Rolling it back here would undo a setup that succeeded.
    if parsed.get('phase') == STARTER_PHASE_COMMITTED:
        _discard_starter_workspace(project, workspace, journal)
        return False
    if manifest is not None:
        missing = _starter_snapshot_gaps(workspace, manifest)
        if missing:
            # Fail closed: an incomplete snapshot cannot describe the previous
            # state, and restoring from it would delete current files it has no
            # replacement for. A snapshot that is gone entirely lands here too -
            # reading that as "nothing to roll back" left the project marked as
            # set up, without the content that belongs to it and with no way to
            # set it up again. Nothing is touched, and the user is told where
            # both halves are.
            raise ProjectStateError(_('An interrupted first-run setup left an incomplete snapshot ({detail}). Werkstatt changed nothing, because rolling it back would delete current project files it cannot put back. The snapshot is kept in {path}. Please restore a backup or move that folder aside, then start Werkstatt again.').format(detail=', '.join(missing[:3]), path=workspace))
    try:
        if workspace.is_dir():
            _starter_restore_from(project, workspace, manifest)
    except OSError as exc:
        raise ProjectStateError(_('An interrupted first-run setup could not be rolled back: {error}. The previous state is kept in {path}. Please recover it manually before working with this project again.').format(error=exc, path=workspace))
    _discard_starter_workspace(project, workspace, journal)
    return True


def _mark_starter_journal_committed(journal: Path, parsed: dict[str, Any]) -> None:
    """Record durably that the snapshot is no longer needed, before deleting it.

    Deleting a snapshot takes several file operations, and a hard kill inside
    them used to leave a journal pointing at a half-deleted snapshot - which the
    next start read as "roll this back" and answered by deleting current files.
    """
    from .persistence import _durable_write_text
    _durable_write_text(journal, json.dumps({**parsed, 'phase': STARTER_PHASE_COMMITTED}, ensure_ascii=False))


def _discard_starter_workspace(project: Path, workspace: Path, journal: Path) -> None:
    """Remove a snapshot that is no longer needed, then its journal."""
    from .archive_io import _fsync_directory
    shutil.rmtree(workspace, ignore_errors=True)
    journal.unlink(missing_ok=True)
    _fsync_directory(project)


@contextlib.contextmanager
def _starter_transaction(project: Path):
    """Roll site/tags/content/pages back if onboarding or localization fails.

    The snapshot is written into the project and announced by a durable journal
    before anything changes, so a hard kill is recoverable too - a temporary
    folder disappears with the process, and what stayed behind was a half
    initialized project that refused to be set up again.

    The journal carries the phase and the snapshot's contents, and it is marked
    committed before the snapshot is deleted. Recovery therefore never has to
    guess whether a surviving snapshot is still authoritative, and it refuses an
    incomplete one instead of restoring from it.
    """
    from .persistence import _durable_write_text
    workspace = project / STARTER_WORKSPACE_NAME
    journal = project / STARTER_JOURNAL_NAME
    shutil.rmtree(workspace, ignore_errors=True)
    workspace.mkdir(parents=True, exist_ok=True)
    manifest = _starter_snapshot_into(project, workspace)
    record = {'version': STARTER_JOURNAL_VERSION, 'op': 'starter', 'phase': STARTER_PHASE_SNAPSHOT, 'entries': manifest}
    _durable_write_text(journal, json.dumps(record, ensure_ascii=False))
    owner_before = getattr(_STARTER_OWNER, 'active', False)
    _STARTER_OWNER.active = True
    try:
        yield
    except BaseException:
        _starter_restore_from(project, workspace, manifest)
        _mark_starter_journal_committed(journal, record)
        _discard_starter_workspace(project, workspace, journal)
        raise
    finally:
        _STARTER_OWNER.active = owner_before
    _mark_starter_journal_committed(journal, record)
    _discard_starter_workspace(project, workspace, journal)

def _uninitialized_project_is_empty(project: Path) -> bool:
    from .media import list_media
    from .taxonomy import read_tag_registry
    from .trash import list_trash
    for folder_name in ('content', 'pages'):
        folder = project / folder_name
        if folder.exists() and any((path.is_file() for path in folder.rglob('*'))):
            return False
    if read_tag_registry(project):
        return False
    if list_media(project):
        return False
    if list_trash(project):
        return False
    return True

def damaged_project_has_content(project: Path | str) -> bool:
    """True when the state files are damaged and the project already has content.

    initialize_project refuses such a project, so the interface must show the
    recovery notice and its backups instead of the first-run setup. A damaged
    but empty project can still be set up; the setup repairs it.
    """
    from .config import project_path
    from .taxonomy import state_file_validation_errors
    project = project_path(project)
    return bool(state_file_validation_errors(project)) and not _uninitialized_project_is_empty(project)

@_synchronized
def initialize_project(project: Path | str, language: str, profile: str='empty') -> dict[str, Any]:
    """Finish first-run setup without ever overwriting an existing project."""
    from .config import project_path, read_site_config, write_site_config
    from .content import load_pages, load_posts
    from .i18n import _
    from .locking import _allow_state_repair, _build_process_lock
    from .media import list_media
    from .routing import structure_summary
    from .taxonomy import list_categories, list_tags, state_file_validation_errors, write_tag_registry
    from .persistence import _recover_project_transactions
    project = project_path(project)
    language = _starter_language(language)
    profile = str(profile or 'empty').strip().lower()
    if profile not in {'empty', 'sample'}:
        raise ValueError(_('Unknown project type.'))
    # The lock and the recovery come before the first read. Reading the settings
    # first meant an interrupted setup was judged by the half-written state it
    # had left behind: the completion flag was already there, the content was
    # not, and the setup refused to run again with no way forward.
    with _build_process_lock(project):
        _recover_project_transactions(project)
        return _initialize_project_locked(project, language, profile)


def _initialize_project_locked(project: Path, language: str, profile: str) -> dict[str, Any]:
    from .config import read_site_config, write_site_config
    from .content import load_pages, load_posts
    from .i18n import _
    from .locking import _allow_state_repair
    from .media import list_media
    from .routing import structure_summary
    from .taxonomy import list_categories, list_tags, state_file_validation_errors, write_tag_registry
    current = read_site_config(project)
    damaged = state_file_validation_errors(project)
    if current.get('setup_completed') == 'yes':
        raise ValueError(_('First-run setup has already been completed.'))
    for rel in ('site.json', 'tags.json'):
        path = project / rel
        if not path.exists():
            continue
        try:
            with path.open('rb'):
                pass
        except OSError as exc:
            raise ValueError(_('The project settings could not be read: {rel} ({error}). Werkstatt does not set up a new project over a file it cannot read. Please check the file permissions and start again.').format(rel=rel, error=exc.strerror or exc)) from exc
    if not _uninitialized_project_is_empty(project):
        if damaged:
            raise ValueError(_('The project settings are damaged ({detail}), and the project already contains content, so Werkstatt will not overwrite it with a starter project. Restore a backup from the backups folder, or move site.json aside and start Werkstatt again to set the project up anew.').format(detail=' '.join(damaged[:3])))
        raise ValueError(_('The project already contains content and will not be overwritten automatically.'))
    with _allow_state_repair(), _starter_transaction(project):
        config = localized_sample_site(language, language) if profile == 'sample' else localized_empty_site(language, language)
        from .settings_merge import site_rows_replaced
        write_site_config(project, site_rows_replaced(project, config))
        documents = _starter_documents(language) if profile == 'sample' else {}
        _replace_tree_with_files(project, 'content', documents)
        _replace_tree_with_files(project, 'pages', documents)
        write_tag_registry(project, _starter_tags(language) if profile == 'sample' else [])
    fresh = read_site_config(project)
    return {'initialized': True, 'profile': profile, 'language': language, 'site': fresh, 'posts': load_posts(project), 'pages': load_pages(project), 'tags': list_tags(project), 'categories': list_categories(project), 'media': list_media(project), 'structure': structure_summary(fresh)}
SAMPLE_SCALAR_KEYS = ('title', 'subtitle', 'intro_title', 'intro_text', 'language', 'meta_description', 'category_slug', 'category_permalink_fallback', 'last_updated_text', 'post_section_slug', 'post_section_title', 'post_section_description', 'archive_slug', 'search_slug', 'pagination_slug')
SAMPLE_SCALAR_ALIASES: dict[str, dict[str, set[str]]] = {'en': {'post_section_description': {'All published posts.', 'All public posts.'}}, 'de': {'post_section_description': {'Alle veröffentlichten Beiträge.', 'Alle öffentlichen Einträge.'}}}

def _sample_scalar_values(key: str) -> set[Any]:
    values: set[Any] = set()
    for language in ('de', 'en'):
        sample = localized_sample_site(language, language)
        values.add(sample.get(key))
        values.update(SAMPLE_SCALAR_ALIASES.get(language, {}).get(key, set()))
    return values

def _sample_document_matches(path: Path, language: str, sample_id: str) -> bool:
    from .domain import parse_frontmatter
    if not path.is_file():
        return False
    sample = _starter_content(language).get(sample_id)
    if not sample:
        return False
    _rel, expected_meta, expected_body = sample
    try:
        actual_meta, actual_body = parse_frontmatter(path.read_text(encoding='utf-8'))
    except (OSError, UnicodeError):
        return False
    expected = {str(key).lower(): str(value) for key, value in expected_meta.items()}
    actual_without_marker = dict(actual_meta)
    expected_without_marker = dict(expected)
    for marker_key in ('werkstatt_sample_id', 'werkstatt_sample_revision'):
        actual_marker = str(actual_meta.get(marker_key) or '')
        expected_marker = str(expected_meta.get(marker_key) or '')
        if actual_marker and actual_marker != expected_marker:
            return False
        actual_without_marker.pop(marker_key, None)
        expected_without_marker.pop(marker_key, None)
    # Up to 1.0.1 a sample page began with its title as a heading too, and the page showed it twice (W-01): such a
    # page is still the untouched sample.
    bodies = {expected_body.strip('\n')}
    if _rel.startswith('pages/'):
        bodies.add(f"# {expected_meta.get('title')}\n\n{expected_body}".strip('\n'))
    return actual_without_marker == expected_without_marker and actual_body in bodies

def _sample_item_sources(kind: str) -> dict[str, list[dict[str, Any]]]:
    result: dict[str, list[dict[str, Any]]] = {}
    for language in ('de', 'en'):
        site = localized_sample_site(language, language)
        for item in site.get(kind, []):
            if not isinstance(item, dict):
                continue
            sample_id = str(item.get('werkstatt_sample_id') or '')
            if sample_id:
                result.setdefault(sample_id, []).append(item)
    return result

def _infer_sample_item_id(item: dict[str, Any], kind: str) -> str:
    explicit = str(item.get('werkstatt_sample_id') or '')
    sources = _sample_item_sources(kind)
    if explicit in sources:
        return explicit
    # The on/off switch is the user's choice, not part of what identifies a
    # sample entry; older samples had the legal footer entries switched on (F-17).
    candidate = {key: value for key, value in item.items() if key not in {'werkstatt_sample_id', 'enabled'}}
    for sample_id, variants in sources.items():
        for source in variants:
            source_plain = {key: value for key, value in source.items() if key not in {'werkstatt_sample_id', 'enabled'}}
            if candidate == source_plain:
                return sample_id
    return ''

def _sample_menu_candidates(items: list[dict[str, Any]], kind: str, target_items: list[dict[str, Any]], apply: bool, blocked_ids: set[str] | None=None) -> int:
    sources = _sample_item_sources(kind)
    target_by_id = {str(item.get('werkstatt_sample_id') or ''): item for item in target_items}
    changed = 0
    blocked_ids = blocked_ids or set()
    for item in items:
        if not isinstance(item, dict):
            continue
        sample_id = _infer_sample_item_id(item, kind)
        if not sample_id or sample_id in blocked_ids:
            continue
        target = target_by_id.get(sample_id)
        variants = sources.get(sample_id, [])
        if not target or not variants:
            continue
        item_changed = False
        for key in ('label', 'url', 'title', 'text'):
            if key not in target:
                continue
            known_values = {source.get(key) for source in variants if key in source}
            if item.get(key) in known_values and item.get(key) != target.get(key):
                item_changed = True
                if apply:
                    item[key] = copy.deepcopy(target.get(key))
        if item_changed:
            changed += 1
            if apply and (not item.get('werkstatt_sample_id')):
                item['werkstatt_sample_id'] = sample_id
    return changed

def _legacy_sample_evidence(project: Path, config: dict[str, Any]) -> tuple[bool, str]:
    scalar_matches = sum((1 for key in SAMPLE_SCALAR_KEYS if config.get(key) in _sample_scalar_values(key)))
    document_matches = 0
    language_scores = {'de': 0, 'en': 0}
    for language in ('de', 'en'):
        for sample_id, (rel, _meta, _body) in _starter_content(language).items():
            if _sample_document_matches(project / rel, language, sample_id):
                document_matches += 1
                language_scores[language] += 3
        sample_site = localized_sample_site(language, language)
        for key in SAMPLE_SCALAR_KEYS:
            aliases = set(SAMPLE_SCALAR_ALIASES.get(language, {}).get(key, set()))
            aliases.add(sample_site.get(key))
            if config.get(key) in aliases:
                language_scores[language] += 1
    inferred_items = 0
    for kind in ('menu', 'footer_menu', 'widget_menu', 'widgets'):
        for item in config.get(kind, []) if isinstance(config.get(kind), list) else []:
            if isinstance(item, dict) and _infer_sample_item_id(item, kind):
                inferred_items += 1
    recognized = document_matches >= 2 and scalar_matches >= 6 and (inferred_items >= 2)
    dominant = 'de' if language_scores['de'] > language_scores['en'] else 'en'
    return (recognized, dominant)

def _sample_tag_sources() -> dict[str, list[dict[str, Any]]]:
    result: dict[str, list[dict[str, Any]]] = {}
    for language in ('de', 'en'):
        for item in _starter_tags(language):
            sample_id = str(item.get('werkstatt_sample_id') or '')
            if sample_id:
                result.setdefault(sample_id, []).append(item)
    return result

def _infer_sample_tag_id(item: dict[str, Any]) -> str:
    sources = _sample_tag_sources()
    explicit = str(item.get('werkstatt_sample_id') or '')
    if explicit in sources:
        return explicit
    candidate = {key: value for key, value in item.items() if key != 'werkstatt_sample_id'}
    for sample_id, variants in sources.items():
        for source in variants:
            source_plain = {key: value for key, value in source.items() if key != 'werkstatt_sample_id'}
            if candidate == source_plain:
                return sample_id
    return ''

def _sample_localization_plan(project: Path, target_language: str, *, apply: bool=False) -> dict[str, Any]:
    from .archive_io import atomic_write_text
    from .config import read_site_config, write_site_config
    from .content import load_pages, load_posts, public_pages, public_posts
    from .i18n import _
    from .site_build import route_collisions
    from .taxonomy import read_tag_registry, write_tag_registry
    config = read_site_config(project)
    target_language = _starter_language(target_language)
    marked_sample = config.get('starter_profile') == 'sample'
    legacy_sample, detected_language = _legacy_sample_evidence(project, config)
    if not marked_sample and (not legacy_sample):
        source_language = str(config.get('starter_language') or '').strip().lower()
        return {'available': False, 'changed': 0, 'source_language': source_language, 'target_language': target_language}
    source_language = str(config.get('starter_language') or '').strip().lower()
    if source_language not in {'de', 'en'}:
        source_language = detected_language
    target_site = localized_sample_site(target_language, target_language)
    changed = 0
    for key in SAMPLE_SCALAR_KEYS:
        current = config.get(key)
        target = target_site.get(key)
        if current in _sample_scalar_values(key) and current != target:
            changed += 1
            if apply:
                config[key] = copy.deepcopy(target)
    document_changes: list[tuple[Path, Path, str]] = []
    skipped_collisions: list[str] = []
    target_docs = _starter_content(target_language)
    for sample_id, (target_rel, target_meta, target_body) in target_docs.items():
        matched_path: Path | None = None
        for language in ('de', 'en'):
            source_rel = _starter_content(language)[sample_id][0]
            candidate = project / source_rel
            if _sample_document_matches(candidate, language, sample_id):
                matched_path = candidate
                break
        if matched_path is None:
            continue
        target_path = project / target_rel
        target_text = _starter_document_text(target_meta, target_body)
        if matched_path == target_path and matched_path.read_text(encoding='utf-8') == target_text:
            continue
        if target_path != matched_path and target_path.exists():
            skipped_collisions.append(target_rel)
            continue
        document_changes.append((matched_path, target_path, target_text))
    changed += len(document_changes)
    blocked_menu_ids: set[str] = set()
    collision_to_menu = {'legal': 'footer_legal', 'privacy': 'footer_privacy'}
    for sample_id, (target_rel, _target_meta, _target_body) in target_docs.items():
        if target_rel in skipped_collisions and sample_id in collision_to_menu:
            blocked_menu_ids.add(collision_to_menu[sample_id])
    for kind in ('menu', 'footer_menu', 'widget_menu', 'widgets'):
        changed += _sample_menu_candidates(config.get(kind) if isinstance(config.get(kind), list) else [], kind, target_site.get(kind) if isinstance(target_site.get(kind), list) else [], apply, blocked_menu_ids)
    tags = read_tag_registry(project)
    tag_sources = _sample_tag_sources()
    target_tags = {str(item.get('werkstatt_sample_id') or ''): item for item in _starter_tags(target_language)}
    tag_changed = 0
    for item in tags:
        if not isinstance(item, dict):
            continue
        sample_id = _infer_sample_tag_id(item)
        target = target_tags.get(sample_id)
        variants = tag_sources.get(sample_id, [])
        if not sample_id or not target:
            continue
        item_changed = False
        for key in ('name', 'slug', 'description'):
            known_values = {source.get(key) for source in variants}
            if item.get(key) in known_values and item.get(key) != target.get(key):
                item_changed = True
                if apply:
                    item[key] = copy.deepcopy(target.get(key))
        if item_changed:
            tag_changed += 1
            if apply and (not item.get('werkstatt_sample_id')):
                item['werkstatt_sample_id'] = sample_id
    changed += tag_changed
    if apply and changed:
        config['starter_profile'] = 'sample'
        config['starter_language'] = target_language
        config['studio_language'] = target_language
        from .settings_merge import site_rows_in_place
        write_site_config(project, site_rows_in_place(project, config), migrate_menu_links=False)
        for source_path, target_path, target_text in document_changes:
            target_path.parent.mkdir(parents=True, exist_ok=True)
            atomic_write_text(target_path, target_text)
            if source_path != target_path:
                source_path.unlink(missing_ok=True)
        write_tag_registry(project, tags)
        conflicts = route_collisions(config, public_posts(load_posts(project)), public_pages(load_pages(project)))
        if conflicts:
            raise ValueError(_('Build aborted: please fix the URL conflicts in the structure first.') + ' ' + ' '.join(conflicts[:5]))
    return {'available': changed > 0, 'changed': changed, 'documents': len(document_changes), 'tags': tag_changed, 'skipped_collisions': skipped_collisions, 'source_language': source_language, 'target_language': target_language, 'legacy_sample': legacy_sample and (not marked_sample)}

@_synchronized
def preview_sample_localization(project: Path | str, target_language: str) -> dict[str, Any]:
    from .config import project_path
    from .locking import _build_process_lock
    from .persistence import _recover_project_transactions
    project = project_path(project)
    with _build_process_lock(project):
        # Preview reads several related files. Apply an interrupted transaction
        # first and keep the aggregate read under one project lock, otherwise a
        # concurrent local process can make the preview describe a mixed state.
        _recover_project_transactions(project, for_change=False)
        return _sample_localization_plan(project, target_language, apply=False)

@_synchronized
def localize_sample_project(project: Path | str, target_language: str) -> dict[str, Any]:
    from .config import project_path, read_site_config
    from .content import load_pages, load_posts
    from .locking import _build_process_lock
    from .persistence import _recover_project_transactions
    from .routing import structure_summary
    from .taxonomy import list_categories, list_tags
    project = project_path(project)
    with _build_process_lock(project):
        # A previous starter run owns the durable snapshot until recovery has
        # applied it. Entering a new starter transaction first would delete that
        # workspace and its journal, permanently discarding the only copy of the
        # pre-crash state. Recover under the project lock before creating any new
        # transaction, just like every other mutating entry point.
        _recover_project_transactions(project)
        with _starter_transaction(project):
            result = _sample_localization_plan(project, target_language, apply=True)
        # Return one coherent post-commit view while the same project lock is
        # still held; another local process cannot interleave a write between the
        # localization result and the state sent back to the interface.
        result['site'] = read_site_config(project)
        result['posts'] = load_posts(project)
        result['pages'] = load_pages(project)
        result['tags_data'] = list_tags(project)
        result['categories'] = list_categories(project)
        result['structure'] = structure_summary(result['site'])
        return result

def write_demo_content_for_language(project: Path | str, lang: str) -> None:
    """Add the localized sample post back, without touching existing content.

    This is offered as "restore the sample post", so it must add exactly that one
    post. It used to delete the whole content/ folder and replace the tag registry
    first, which silently destroyed every post and every tag the user had written -
    an outcome nothing in the button or its confirmation dialog announced. The
    sample post now takes a free slug beside the existing content, and the starter
    tags are merged into the registry instead of replacing it.
    """
    from .application import unique_slug_for_import
    from .archive_io import atomic_write_text
    from .config import project_path
    from .content import content_slug_set
    from .domain import serialize_frontmatter
    from .taxonomy import read_tag_registry, taxonomy_name_key, write_tag_registry
    project = project_path(project)
    language = _starter_language(lang)
    sample = _starter_content(language)['welcome']
    rel, meta, body = sample
    used_slugs = {slug for slug in content_slug_set(project) if slug}
    demo_slug = unique_slug_for_import(used_slugs, str(meta.get('slug') or ('willkommen' if language == 'de' else 'welcome')))
    meta = copy.deepcopy(meta)
    meta['slug'] = demo_slug
    content_dir = project / 'content'
    content_dir.mkdir(parents=True, exist_ok=True)
    atomic_write_text(content_dir / f'{demo_slug}.md', serialize_frontmatter(meta, body))
    registry = read_tag_registry(project)
    known_names = {taxonomy_name_key(item.get('name')) for item in registry}
    known_slugs = {str(item.get('slug') or '') for item in registry}
    for starter_tag in _starter_tags(language):
        name_key = taxonomy_name_key(starter_tag.get('name'))
        if name_key in known_names or str(starter_tag.get('slug') or '') in known_slugs:
            continue
        registry.append(copy.deepcopy(starter_tag))
        known_names.add(name_key)
        known_slugs.add(str(starter_tag.get('slug') or ''))
    write_tag_registry(project, registry)
