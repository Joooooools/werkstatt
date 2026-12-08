# SPDX-License-Identifier: AGPL-3.0-only
# Werkstatt – © 2026 Jools – https://kjojo.de
# GNU AGPL v3 with additional terms under section 7, see LICENSE
"""Project configuration, themes, palettes, and settings validation."""

from __future__ import annotations

import copy


import html

import json
import math


import re


import threading
import unicodedata


from pathlib import Path
from typing import Any


from .locking import _synchronized

def project_path(project: Path | str) -> Path:
    return Path(project).resolve()

def _string(value: Any) -> str:
    return str(value if value is not None else '')

def clean_category_sort(value: Any) -> dict[str, str]:
    """The order of the posts per category, keyed like the category itself
    (case does not count). Unknown orders and the default 'newest' are left out."""
    from .defaults import CATEGORY_SORT_MAX, CATEGORY_SORT_MODES
    from .taxonomy import taxonomy_name_key
    if not isinstance(value, dict):
        return {}
    clean: dict[str, str] = {}
    for name, mode in value.items():
        key = taxonomy_name_key(name) if isinstance(name, str) else ''
        if key and len(key) <= 160 and mode in CATEGORY_SORT_MODES and mode != 'newest':
            clean[key] = mode
        if len(clean) >= CATEGORY_SORT_MAX:
            break
    return dict(sorted(clean.items()))

def clean_category_descriptions(value: Any) -> dict[str, str]:
    """The descriptions of the categories, keyed like clean_category_sort;
    plain text of one paragraph, empty ones left out."""
    from .defaults import CATEGORY_DESCRIPTION_MAX, CATEGORY_SORT_MAX
    from .taxonomy import taxonomy_name_key
    if not isinstance(value, dict):
        return {}
    clean: dict[str, str] = {}
    for name, text in value.items():
        key = taxonomy_name_key(name) if isinstance(name, str) else ''
        text = ' '.join(text.split())[:CATEGORY_DESCRIPTION_MAX] if isinstance(text, str) else ''
        if key and len(key) <= 160 and text:
            clean[key] = text
        if len(clean) >= CATEGORY_SORT_MAX:
            break
    return dict(sorted(clean.items()))
def clean_category_flags(value: Any) -> dict[str, str]:
    """Categories kept off the start page or out of the feed (JP-7), keyed like
    clean_category_sort; only a chosen 'yes' is kept."""
    from .defaults import CATEGORY_SORT_MAX
    from .taxonomy import taxonomy_name_key
    if not isinstance(value, dict):
        return {}
    clean = {taxonomy_name_key(name): 'yes' for name, flag in value.items() if isinstance(name, str) and flag == 'yes' and 0 < len(taxonomy_name_key(name)) <= 160}
    return dict(sorted(clean.items())[:CATEGORY_SORT_MAX])
_JSON_MAX_DEPTH = 128
_JSON_MAX_NODES = 250000
_JSON_FORBIDDEN_CONTROL_RE = re.compile('[\\x00-\\x08\\x0b\\x0c\\x0e-\\x1f]')

def _strict_json_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f'Doppelter JSON-Schlüssel: {key}')
        result[key] = value
    return result

def _reject_json_constant(value: str) -> None:
    raise ValueError(f'Nicht standardkonformer JSON-Zahlenwert: {value}')

def _validate_strict_json_tree(value: Any) -> None:
    stack: list[tuple[Any, int]] = [(value, 0)]
    seen = 0
    while stack:
        current, depth = stack.pop()
        seen += 1
        if seen > _JSON_MAX_NODES:
            raise ValueError('JSON enthält zu viele Werte.')
        if depth > _JSON_MAX_DEPTH:
            raise ValueError('JSON ist zu tief verschachtelt.')
        if isinstance(current, str):
            if _JSON_FORBIDDEN_CONTROL_RE.search(current) or any((55296 <= ord(char) <= 57343 for char in current)):
                raise ValueError('JSON enthält ein ungültiges Steuer- oder Unicode-Zeichen.')
            continue
        if isinstance(current, dict):
            for key, child in current.items():
                if _JSON_FORBIDDEN_CONTROL_RE.search(key) or any((55296 <= ord(char) <= 57343 for char in key)):
                    raise ValueError('JSON enthält einen ungültigen Schlüssel.')
                stack.append((child, depth + 1))
            continue
        if isinstance(current, list):
            stack.extend(((child, depth + 1) for child in current))
            continue
        if isinstance(current, float) and (not math.isfinite(current)):
            raise ValueError('JSON enthält einen nicht endlichen Zahlenwert.')

def tags_document_ok(value: Any) -> bool:
    """Whether tags.json holds what Werkstatt reads: a list of tag objects, or
    an object whose optional "tags" is such a list. Only the outer type was
    checked; {"tags": null} broke the tag list, build and check with a
    TypeError, and a single object instead of the list was rewritten by the
    next build and lost its description (N9-4)."""
    items = value if isinstance(value, list) else value.get('tags', []) if isinstance(value, dict) else None
    return isinstance(items, list) and all((isinstance(item, dict) for item in items))

def strict_json_loads(raw: str | bytes | bytearray) -> Any:
    try:
        value = json.loads(raw, parse_constant=_reject_json_constant, object_pairs_hook=_strict_json_object)
    except (json.JSONDecodeError, UnicodeDecodeError, RecursionError, ValueError) as exc:
        raise ValueError('Ungültiges oder mehrdeutiges JSON.') from exc
    _validate_strict_json_tree(value)
    return value

def yes(value: Any) -> bool:
    return _string(value).strip().lower() not in {'no', 'nein', 'false', '0', 'aus'}

def explicit_yes(value: Any) -> bool:
    """True only for explicitly affirmative persisted flags.

    Some older settings intentionally treat an empty value as yes. Import-review
    metadata is different: a missing needs_review field must mean “not flagged”.
    """
    return _string(value).strip().lower() in {'yes', 'ja', 'true', '1', 'an', 'on'}

def _is_hex_color(value: Any) -> bool:
    return bool(re.match('^#[0-9a-fA-F]{6}$', _string(value).strip()))

def _clean_hex_color(value: Any, default: str) -> str:
    value = _string(value).strip()
    return value if _is_hex_color(value) else default

def _hex_rgb(value: str) -> tuple[int, int, int]:
    value = value.lstrip('#')
    return (int(value[0:2], 16), int(value[2:4], 16), int(value[4:6], 16))

def _relative_luminance(hex_color: str) -> float:

    def channel(c: int) -> float:
        v = c / 255
        return v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4
    r, g, b = _hex_rgb(hex_color)
    return 0.2126 * channel(r) + 0.7152 * channel(g) + 0.0722 * channel(b)

def _contrast_ratio(a: str, b: str) -> float:
    la = _relative_luminance(a)
    lb = _relative_luminance(b)
    light, dark = (max(la, lb), min(la, lb))
    return (light + 0.05) / (dark + 0.05)

def _mix_hex(color: str, other: str, amount: float) -> str:
    r1, g1, b1 = _hex_rgb(color)
    r2, g2, b2 = _hex_rgb(other)
    r = round(r1 + (r2 - r1) * amount)
    g = round(g1 + (g2 - g1) * amount)
    b = round(b1 + (b2 - b1) * amount)
    return f'#{r:02x}{g:02x}{b:02x}'

def _readable_accent(accent: str, bg: str, minimum: float=4.5, panel: str | None=None) -> str:
    """Adjust an accent color so that links/markers are readable on the background,
    while staying as close as possible to the chosen hue.

    Both directions are tried (toward black = darken, toward white = lighten).
    The one that reaches the minimum contrast with the smallest change is chosen;
    if neither direction reaches the minimum contrast, the variant with the
    highest contrast is taken. The earlier version chose the direction only by the
    background lightness and, on mid-light colors (e.g. green), went toward white,
    which never reached the contrast - the accent then became almost white and invisible.

    With ``panel`` given the accent has to be readable on that surface as well:
    in an own palette links and markers stand on surfaces as much as on the page (FT-41).
    """
    try:
        surfaces = (bg, panel) if panel else (bg,)
        score = lambda color: min((_contrast_ratio(color, surface) for surface in surfaces))
        if score(accent) >= minimum:
            return accent
        best_candidate = accent
        best_ratio = score(accent)
        best_steps = 999
        for target in ('#000000', '#ffffff'):
            for step in range(1, 21):
                candidate = _mix_hex(accent, target, step / 20)
                ratio = score(candidate)
                if ratio >= minimum:
                    if step < best_steps:
                        best_steps, best_candidate = (step, candidate)
                    break
                if best_steps == 999 and ratio > best_ratio:
                    best_ratio, best_candidate = (ratio, candidate)
        return best_candidate
    except Exception:
        return accent

def _readable_control_line(line: str, bg: str, panel: str, text: str, minimum: float=3.0) -> str:
    """Return a control outline that remains visible on page and panel surfaces.

    Decorative separators may intentionally be subtle. Form fields are interactive
    controls and need a stronger boundary. The original palette line remains untouched;
    this derived color is exposed separately as ``--control-line``.
    """
    try:
        surfaces = (bg, panel)
        score = lambda color: min((_contrast_ratio(color, surface) for surface in surfaces))
        if score(line) >= minimum:
            return line
        best_candidate = line
        best_ratio = score(line)
        best_steps = 999
        for target in (text, '#000000', '#ffffff'):
            for step in range(1, 21):
                candidate = _mix_hex(line, target, step / 20)
                ratio = score(candidate)
                if ratio >= minimum:
                    if step < best_steps or (step == best_steps and ratio > best_ratio):
                        best_steps, best_ratio, best_candidate = (step, ratio, candidate)
                    break
                if best_steps == 999 and ratio > best_ratio:
                    best_ratio, best_candidate = (ratio, candidate)
        return best_candidate
    except Exception:
        return text
THEME_MODE_BACKGROUNDS = {'werkstatt': {'light': '#fbf7f1', 'dark': '#18131a', 'auto_follows_system': True}, 'journal': {'light': '#f7f6f2', 'dark': '#11131c', 'auto_follows_system': True}, 'notizbuch': {'light': '#f4ead7', 'dark': '#221b16', 'auto_follows_system': True}, 'atelier': {'light': '#f4f6f8', 'dark': '#0b1020', 'auto_follows_system': True}, 'klar': {'light': '#f5f9f8', 'dark': '#071517', 'auto_follows_system': True}, 'terminal': {'light': '#061009', 'dark': '#061009', 'auto_follows_system': False}, 'plakat': {'light': '#fff7e6', 'dark': '#17120d', 'auto_follows_system': True}, 'rohbau': {'light': '#f2f1e8', 'dark': '#111111', 'auto_follows_system': True}, 'hypertext': {'light': '#f7f8ff', 'dark': '#090b12', 'auto_follows_system': True}, 'zine': {'light': '#fffdf5', 'dark': '#211225', 'auto_follows_system': True}, 'katalog': {'light': '#f4f1ea', 'dark': '#141310', 'auto_follows_system': True}}

def _guard_public_palette(bg: str, panel: str, text: str, line: str, code_bg: str) -> tuple[str, str, str, str, str, bool]:
    """Prevent unreadable mixes like dark background + dark text + light cards.

    Werkstatt allows custom colors, but a published page must never be built almost
    unreadable. If background/surface/text share no common
    contrast, a coherent light or dark palette is used
    as a fallback.
    """
    from .defaults import DEFAULT_SITE
    repaired = False
    try:
        readable = min(_contrast_ratio(bg, text), _contrast_ratio(panel, text)) >= 4.5
        if readable:
            return (bg, panel, text, line, code_bg, repaired)
        bg_is_dark = _relative_luminance(bg) < 0.38
        if bg_is_dark:
            bg = bg if _relative_luminance(bg) < 0.38 else '#18131a'
            panel = '#211a23'
            text = '#f9f1ea'
            line = '#493d49'
            code_bg = '#130f15'
        else:
            bg = bg if _relative_luminance(bg) >= 0.38 else '#fbf7f1'
            panel = '#fffaf5'
            text = '#312837'
            line = '#e3d4ca'
            code_bg = '#f0e7df'
        repaired = True
    except Exception:
        bg, panel, text, line, code_bg = (DEFAULT_SITE['background_color'], DEFAULT_SITE['panel_color'], DEFAULT_SITE['text_color'], DEFAULT_SITE['line_color'], DEFAULT_SITE['code_background_color'])
        repaired = True
    return (bg, panel, text, line, code_bg, repaired)
MENU_LABEL_MAX = 80
MENU_URL_MAX = 2048  # as any other address (domain._parsed_http_url): a map link over 250 was refused (W110-04)
MENU_ITEMS_MAX = 250
ROBOTS_TXT_MAX = 20000
WIDGET_ITEMS_MAX = 100

def _yes_no_string(value: Any, default: str) -> str:
    """Normalize historical bool/int/German yes-no values without guessing others."""
    if isinstance(value, bool):
        return 'yes' if value else 'no'
    if isinstance(value, int) and value in {0, 1}:
        return 'yes' if value else 'no'
    text = _string(value).strip().lower()
    if text in {'yes', 'ja', 'true', '1', 'on', 'an'}:
        return 'yes'
    if text in {'no', 'nein', 'false', '0', 'off', 'aus'}:
        return 'no'
    return default

def settings_changed_in_form(site: Any, base: Any) -> Any:
    """The settings a form changed: the fields sent unchanged against the
    settings the form was drawn from (``base``) are left out, so they keep
    what is saved by now. A window opened before another one saved wrote its
    older title, menus or stylesheet back over the newer ones (F01). Without
    a base everything sent counts, as before."""
    from .i18n import _
    if base is None:
        return site
    if not isinstance(base, dict) or not isinstance(site, dict):
        raise ValueError(_('The settings the form was drawn from must be an object.'))

    def same(a: Any, b: Any) -> bool:
        return json.dumps(a, sort_keys=True, ensure_ascii=False) == json.dumps(b, sort_keys=True, ensure_ascii=False)
    return {key: value for key, value in site.items() if key not in base or not same(value, base[key])}

def save_site_form(project: Path | str, data: Any) -> None:
    """Save the settings form of the interface: the settings and custom.css,
    each only where the form changed it against ``base`` (F01); of a list
    or a mapping only the entries it changed (AP-1)."""
    from .i18n import _
    from .persistence import save_site_and_css
    from .theme_styles import validate_custom_css_text
    base = data.get('base') if isinstance(data, dict) else None
    if base is not None and (not isinstance(base, dict)):
        raise ValueError(_('The settings the form was drawn from must be an object.'))
    css_to_write = None
    if isinstance(data, dict) and 'custom_css' in data:
        css = data.get('custom_css')
        css = '' if css is None else css
        if not isinstance(css, str):
            raise ValueError(_('custom_css must be a text.'))
        css_to_write = validate_custom_css_text(css)
        if base is not None and 'custom_css' in base and css == base.get('custom_css'):
            css_to_write = None
    site = data.get('site', {}) if isinstance(data, dict) else {}
    drawn_from = base.get('site') if base is not None else None
    changed = settings_changed_in_form(site, drawn_from)
    # With the trash in one journal commit: all files saved, or each as it was (AP-92, AP-95).
    save_site_and_css(project, changed, css_to_write, {key: drawn_from[key] for key in changed if key in drawn_from} if isinstance(drawn_from, dict) and isinstance(changed, dict) else None)

def clean_robots_txt(value: Any) -> str:
    """An own robots.txt from the settings, empty for the default one: plain
    text with line breaks and tabs, at most ROBOTS_TXT_MAX characters. A CR
    alone ends a line in a robots.txt too, so it becomes a line break instead
    of joining two rules (G1); no control character of any kind, C1 included,
    gets in (G3)."""
    from .i18n import _
    if value is not None and (not isinstance(value, str)):
        raise ValueError(_('The own robots.txt must be a text.'))
    text = _string(value).replace('\r\n', '\n').replace('\r', '\n')
    # Checked before the outer whitespace goes: strip() would drop some
    # control characters at the ends silently (U+001C-U+001F, U+0085).
    if any((unicodedata.category(char) == 'Cc' and char not in '\n\t' for char in text)):
        raise ValueError(_('The own robots.txt may not contain control characters.'))
    text = text.strip()
    if len(text) > ROBOTS_TXT_MAX:
        raise ValueError(_('The own robots.txt may be at most {count} characters long.').format(count=ROBOTS_TXT_MAX))
    return text

# What a menu item may carry in rel, as the link dialog offers it.
MENU_REL_VALUES = ('nofollow', 'sponsored', 'ugc', 'noopener', 'noreferrer')

def _clean_menu(value: Any) -> list[dict[str, Any]]:
    from .defaults import DEFAULT_MENU
    if not isinstance(value, list):
        value = DEFAULT_MENU
        allow_empty = False
    else:
        allow_empty = True
    clean: list[dict[str, str]] = []
    for item in value:
        if not isinstance(item, dict):
            continue
        label = _string(item.get('label') or '').strip()
        url = _string(item.get('url') or '').strip()
        enabled = _yes_no_string(item.get('enabled'), 'yes')
        if not label or not url:
            continue
        row = {key: copy.deepcopy(val) for key, val in item.items() if key not in {'label', 'url', 'enabled', 'new_window', 'rel'}}
        row.update({'label': label[:80], 'url': url[:MENU_URL_MAX], 'enabled': enabled})
        # Offers only, chosen per item: a new window and the rel values a link may carry.
        if _yes_no_string(item.get('new_window'), 'no') == 'yes':
            row['new_window'] = 'yes'
        # In one order, the one the interface sends: read in another, a row counted as changed in every form (AP-29).
        given = _string(item.get('rel') or '').lower().split()
        rel = ' '.join((token for token in MENU_REL_VALUES if token in given))
        if rel:
            row['rel'] = rel
        clean.append(row)
    return clean if allow_empty else clean or copy.deepcopy(DEFAULT_MENU)

def _clean_widgets(value: Any, lang: str='de') -> list[dict[str, Any]]:
    from .defaults import DEFAULT_WIDGETS, WIDGET_ALLOWED_TYPES, WIDGET_COUNT_MAX_DIGITS, WIDGET_COUNT_TYPES, WIDGET_DEFAULT_COUNTS, WIDGET_DEFAULT_TITLES_DE, WIDGET_DEFAULT_TITLES_EN, WIDGET_TEXT_MAX, WIDGET_TITLE_MAX
    from .markdown import sanitize_widget_html
    if not isinstance(value, list):
        value = copy.deepcopy(DEFAULT_WIDGETS)
        allow_empty = False
    else:
        allow_empty = True
    default_titles = WIDGET_DEFAULT_TITLES_EN if lang == 'en' else WIDGET_DEFAULT_TITLES_DE
    clean: list[dict[str, str]] = []
    for item in value:
        if not isinstance(item, dict):
            continue
        typ = _string(item.get('type') or 'text').strip().lower()
        if typ not in WIDGET_ALLOWED_TYPES:
            typ = 'text'
        title = _string(item.get('title') or '').strip()[:WIDGET_TITLE_MAX]
        if not title:
            title = default_titles.get(typ, typ)
        enabled = _yes_no_string(item.get('enabled'), 'no')
        count = _string(item.get('count') or '').strip()[:WIDGET_COUNT_MAX_DIGITS]
        if typ in WIDGET_COUNT_TYPES:
            if not count.isdecimal() or int(count) < 1:
                count = WIDGET_DEFAULT_COUNTS.get(typ, '5')
        else:
            count = ''
        text = _string(item.get('text') or '').replace('\r', '').strip()[:WIDGET_TEXT_MAX]
        if typ == 'html' and text:
            try:
                text = sanitize_widget_html(text, strict=False)
            except Exception:
                text = html.escape(text, quote=False)
        menu_key = _string(item.get('menu_key') or 'widget').strip().lower()
        if menu_key not in {'header', 'footer', 'widget'}:
            menu_key = 'widget'
        row = {key: copy.deepcopy(val) for key, val in item.items() if key not in {'type', 'title', 'enabled', 'count', 'text', 'menu_key'}}
        row.update({'type': typ, 'title': title, 'enabled': enabled, 'count': count, 'text': text, 'menu_key': menu_key})
        clean.append(row)
    return clean if allow_empty else clean or copy.deepcopy(DEFAULT_WIDGETS)

def validate_widget_items(value: Any) -> None:
    from .defaults import WIDGET_ALLOWED_TYPES, WIDGET_COUNT_MAX_DIGITS, WIDGET_COUNT_TYPES, WIDGET_DEFAULT_COUNTS, WIDGET_TEXT_MAX, WIDGET_TITLE_MAX
    from .i18n import _
    from .markdown import sanitize_widget_html
    if not isinstance(value, list):
        raise ValueError(_('Widgets must be a list.'))
    for idx, item in enumerate(value, start=1):
        if not isinstance(item, dict):
            raise ValueError(_('Widget {index} must be an object.').format(index=idx))
        typ_raw = item.get('type') or 'text'
        if not isinstance(typ_raw, str):
            raise ValueError(_('Widget {index} type must be text.').format(index=idx))
        typ = typ_raw.strip().lower()
        if typ not in WIDGET_ALLOWED_TYPES:
            raise ValueError(_('Widget {index} uses an unknown type.').format(index=idx))
        item['type'] = typ
        title = item.get('title')
        if title is not None and (not isinstance(title, str)):
            raise ValueError(_('Widget {index} title must be text.').format(index=idx))
        if len(str(title or '').strip()) > WIDGET_TITLE_MAX:
            raise ValueError(_('Widget {index} title may be at most {count} characters long.').format(index=idx, count=WIDGET_TITLE_MAX))
        text = item.get('text')
        if text is not None and (not isinstance(text, str)):
            raise ValueError(_('Widget {index} text must be text.').format(index=idx))
        raw_text = str(text or '').replace('\r', '').strip()
        if len(raw_text) > WIDGET_TEXT_MAX:
            raise ValueError(_('Widget {index} text may be at most {count} characters long.').format(index=idx, count=WIDGET_TEXT_MAX))
        if typ == 'html' and raw_text:
            item['text'] = sanitize_widget_html(raw_text, strict=True)
            # The limit holds for the HTML as saved: cleaning can lengthen it ("&" is "&amp;", alt is alt=""), and reading cut the rest away unseen (WKA-03).
            if len(item['text']) > WIDGET_TEXT_MAX:
                raise ValueError(_('Once cleaned up, the HTML of widget {index} is {length} characters long (for example, & becomes &amp;). The limit is {count}.').format(index=idx, length=len(item['text']), count=WIDGET_TEXT_MAX))
        if typ in WIDGET_COUNT_TYPES:
            raw_count = str(item.get('count') or WIDGET_DEFAULT_COUNTS.get(typ, '5')).strip()
            if not re.fullmatch(f'[0-9]{{1,{WIDGET_COUNT_MAX_DIGITS}}}', raw_count) or int(raw_count) < 1:
                raise ValueError(_('Widget {index} count must be a positive integer with at most {digits} digits.').format(index=idx, digits=WIDGET_COUNT_MAX_DIGITS))
            item['count'] = raw_count
        menu_key = str(item.get('menu_key') or 'widget').strip().lower()
        if menu_key not in {'header', 'footer', 'widget'}:
            raise ValueError(_('Widget {index} menu selection is invalid.').format(index=idx))
        item['menu_key'] = menu_key
        enabled = str(item.get('enabled') or 'no').strip().lower()
        if enabled not in {'yes', 'no'}:
            raise ValueError(_('Widget {index} enabled state is invalid.').format(index=idx))
        item['enabled'] = enabled
THEME_ORDER = ['werkstatt', 'journal', 'notizbuch', 'atelier', 'klar', 'terminal', 'plakat', 'rohbau', 'hypertext', 'zine', 'katalog']
THEME_MANIFEST_FORMAT = 'werkstatt-theme-v1'
THEME_PALETTE_KEYS = ('bg', 'panel', 'text', 'muted', 'line', 'code', 'accent')

def _theme_directory(project: Path, name: str) -> Path | None:
    from .domain import sanitize_filename
    clean = sanitize_filename(name or '')
    if not clean:
        return None
    roots = [project / 'themes'] if clean in THEME_ORDER else [project / 'themes-local', project / 'themes']
    for root in roots:
        if root.is_symlink():
            continue
        candidate = root / clean
        css = candidate / 'theme.css'
        try:
            candidate.resolve().relative_to(root.resolve())
            if candidate.is_dir() and (not candidate.is_symlink()) and css.is_file() and (not css.is_symlink()):
                return candidate
        except (OSError, ValueError):
            continue
    return None

def _available_theme_name(project: Path, value: Any) -> str:
    from .defaults import DEFAULT_SITE
    from .domain import sanitize_filename
    name = sanitize_filename(value or DEFAULT_SITE['theme']) or DEFAULT_SITE['theme']
    return name if _theme_directory(project, name) is not None else DEFAULT_SITE['theme']

def _theme_palette_fallback() -> dict[str, dict[str, str]]:
    from .defaults import DEFAULT_SITE
    palette = {'bg': DEFAULT_SITE['background_color'], 'panel': DEFAULT_SITE['panel_color'], 'text': DEFAULT_SITE['text_color'], 'muted': _mix_hex(DEFAULT_SITE['text_color'], DEFAULT_SITE['background_color'], 0.34), 'line': DEFAULT_SITE['line_color'], 'code': DEFAULT_SITE['code_background_color'], 'accent': DEFAULT_SITE['accent']}
    return {'light': dict(palette), 'dark': dict(palette)}

def _clean_theme_palette(value: Any, fallback: dict[str, str]) -> dict[str, str]:
    source = value if isinstance(value, dict) else {}
    return {key: _clean_hex_color(source.get(key), fallback[key]) for key in THEME_PALETTE_KEYS}

def _theme_manifest(project: Path, name: str) -> dict[str, Any]:
    from .i18n import _
    folder = _theme_directory(project, name)
    if folder is None:
        raise ValueError(_('Theme not found.'))
    fallback = _theme_palette_fallback()
    manifest_path = folder / 'theme.json'
    raw: dict[str, Any] = {}
    if manifest_path.is_file() and (not manifest_path.is_symlink()):
        if manifest_path.stat().st_size > 128 * 1024:
            raise ValueError(_('The theme description is too large.'))
        try:
            loaded = strict_json_loads(manifest_path.read_text(encoding='utf-8'))
        except (OSError, UnicodeError, json.JSONDecodeError, ValueError, RecursionError) as exc:
            raise ValueError(_('The theme description is not valid JSON.')) from exc
        if not isinstance(loaded, dict):
            raise ValueError(_('The theme description is invalid.'))
        if loaded.get('format') != THEME_MANIFEST_FORMAT:
            raise ValueError(_('The theme description needs "format": "werkstatt-theme-v1".'))
        raw = loaded
    labels = raw.get('name') if isinstance(raw.get('name'), dict) else {}
    descriptions = raw.get('description') if isinstance(raw.get('description'), dict) else {}
    label_de = str(labels.get('de') or name).strip()[:80]
    label_en = str(labels.get('en') or label_de or name).strip()[:80]
    description_de = str(descriptions.get('de') or '').strip()[:240]
    description_en = str(descriptions.get('en') or description_de).strip()[:240]
    palettes = raw.get('palette') if isinstance(raw.get('palette'), dict) else {}
    light = _clean_theme_palette(palettes.get('light'), fallback['light'])
    dark = _clean_theme_palette(palettes.get('dark'), light)
    preview_style = str(raw.get('preview_style') or 'system').strip().lower()
    if preview_style not in {'system', 'serif', 'mono'}:
        preview_style = 'system'
    return {'id': name, 'name': {'de': label_de, 'en': label_en}, 'description': {'de': description_de, 'en': description_en}, 'palette': {'light': light, 'dark': dark}, 'always_dark': raw.get('always_dark') if isinstance(raw.get('always_dark'), bool) else False, 'auto_follows_system': raw.get('auto_follows_system') if isinstance(raw.get('auto_follows_system'), bool) else True, 'preview_style': preview_style, 'source': 'local' if folder.parent.name == 'themes-local' else 'bundled'}

def stored_theme_name(project: Path | str) -> str:
    """The theme named in site.json as written, before the fallback to the
    Werkstatt theme that read_site_config applies when its folder is missing."""
    from .domain import sanitize_filename
    path = project_path(project) / 'site.json'
    try:
        raw = strict_json_loads(path.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return ''
    if not isinstance(raw, dict):
        return ''
    return sanitize_filename(_string(raw.get('theme')).strip()) if isinstance(raw.get('theme'), str) else ''

def missing_theme_name(project: Path | str) -> str:
    """The chosen theme's name when its folder is not there (TH-3); '' otherwise."""
    project = project_path(project)
    name = stored_theme_name(project)
    if not name or _theme_directory(project, name) is not None:
        return ''
    return name

def list_theme_problems(project: Path | str) -> list[dict[str, str]]:
    """Own theme folders that cannot be offered, each with the file at fault (F-13),
    and whatever else Werkstatt would otherwise pass over in silence (TH-3): a
    symbolic link, files besides theme.css and theme.json, a chosen theme
    whose folder is gone.

    The catalogue leaves such folders out; without this list a broken
    theme.json made a theme vanish without a word.
    """
    from .i18n import _
    from .defaults import IGNORED_IMPORT_FILES
    from .media import is_apple_double
    from .theme_styles import validate_custom_css_text
    project = project_path(project)
    root = project / 'themes-local'
    problems: list[dict[str, str]] = []
    if root.is_symlink():
        problems.append({'path': 'themes-local', 'message': _('themes-local is a symbolic link and is ignored; use a real folder.')})
    elif root.is_dir():
        for child in sorted(root.iterdir(), key=lambda item: item.name):
            rel = f'themes-local/{child.name}'
            if child.is_symlink():
                problems.append({'path': rel, 'message': _('A symbolic link is not accepted as a theme; copy the folder instead.')})
                continue
            if not child.is_dir():
                continue
            css = child / 'theme.css'
            if child.name in THEME_ORDER:
                problems.append({'path': rel, 'message': _('The folder name is already used by a bundled theme; rename the folder.')})
                continue
            if css.is_symlink() or not css.is_file():
                problems.append({'path': f'{rel}/theme.css', 'message': _('theme.css is missing.')})
                continue
            try:
                _theme_manifest(project, child.name)
            except ValueError as exc:
                problems.append({'path': f'{rel}/theme.json', 'message': str(exc)})
                continue
            try:
                if css.stat().st_size > 2 * 1024 * 1024:
                    raise ValueError(_('The theme CSS file is too large.'))
                validate_custom_css_text(css.read_text(encoding='utf-8'), f'{rel}/theme.css')
            except (OSError, ValueError) as exc:
                problems.append({'path': f'{rel}/theme.css', 'message': str(exc)})
                continue
            try:
                extras = sorted(item.name for item in child.iterdir() if item.name not in {'theme.css', 'theme.json', *IGNORED_IMPORT_FILES} and not is_apple_double(item))
            except OSError:
                extras = []
            if extras:
                names = ', '.join(extras[:5]) + (' …' if len(extras) > 5 else '')
                problems.append({'path': rel, 'message': _('Besides theme.css and theme.json the folder contains {names}; these files are ignored and not included in backups.').format(names=names)})
    missing = missing_theme_name(project)
    if missing:
        problems.append({'path': f'themes-local/{missing}', 'message': _('The chosen theme "{name}" is missing. Werkstatt builds with the Werkstatt theme until the folder is back.').format(name=missing)})
    return problems

def list_theme_catalog(project: Path | str) -> list[dict[str, Any]]:
    project = project_path(project)
    names: list[str] = []
    for root_name in ('themes', 'themes-local'):
        root = project / root_name
        if not root.exists() or root.is_symlink():
            continue
        for child in root.iterdir():
            if not child.is_dir() or child.is_symlink() or (child / 'theme.css').is_symlink() or (not (child / 'theme.css').is_file()):
                continue
            if root_name == 'themes-local' and child.name in THEME_ORDER:
                continue
            if child.name not in names:
                names.append(child.name)
    ordered = [name for name in THEME_ORDER if name in names]
    ordered.extend(sorted((name for name in names if name not in ordered)))
    catalog: list[dict[str, Any]] = []
    for name in ordered:
        try:
            catalog.append(_theme_manifest(project, name))
        except ValueError:
            continue
    if catalog:
        return catalog
    fallback = _theme_palette_fallback()
    return [{'id': 'werkstatt', 'name': {'de': 'Werkstatt', 'en': 'Werkstatt'}, 'description': {'de': '', 'en': ''}, 'palette': fallback, 'always_dark': False, 'auto_follows_system': True, 'preview_style': 'system', 'source': 'bundled'}]

def read_site_config(project: Path | str) -> dict[str, Any]:
    project = project_path(project)
    cfg_path = project / 'site.json'
    data = None
    if cfg_path.exists():
        try:
            data = strict_json_loads(cfg_path.read_text(encoding='utf-8'))
        except (json.JSONDecodeError, ValueError, RecursionError, OSError):
            pass
    return site_config_from_data(project, data)

def site_config_from_data(project: Path, data: Any) -> dict[str, Any]:
    """What Werkstatt reads from the content of a site.json: every setting, also one the file does not name yet."""
    from .content import STRUCTURE_PATH_DEFAULTS
    from .defaults import ALLOWED, DEFAULT_SITE, RETIRED_META_DESCRIPTIONS
    from .domain import _is_public_asset_url, clean_bing_robots, clean_optional_robots, clean_robots
    from .routing import clean_path
    from .starter import _public_language_from_config
    config = copy.deepcopy(DEFAULT_SITE)
    raw_has_setup_completed = False
    raw_has_starter_profile = False
    raw_has_starter_language = False
    raw_has_custom_accent = False
    raw_studio_language = ''
    if data is not None:
        try:
            if isinstance(data, dict):
                raw_has_setup_completed = 'setup_completed' in data
                raw_has_starter_profile = 'starter_profile' in data
                raw_has_starter_language = 'starter_language' in data
                raw_has_custom_accent = 'custom_accent' in data
                raw_studio_language = str(data.get('studio_language') or '').strip().lower()
                for key, value in data.items():
                    # Damaged own code stays off the website, not as the text of a dict.
                    if key in {'custom_head_html', 'custom_body_html'} and not isinstance(value, str):
                        continue
                    # One damaged value keeps its default: it ended the reading, and every setting after it - the
                    # widgets among them - went back to its default, stored so with the next save (WK-004).
                    try:
                        if key == 'menu':
                            config['menu'] = _clean_menu(value)
                        elif key == 'footer_menu':
                            config['footer_menu'] = _clean_menu(value)
                        elif key == 'widget_menu':
                            config['widget_menu'] = _clean_menu(value)
                        elif key == 'widgets':
                            config['widgets'] = _clean_widgets(value, _public_language_from_config(data))
                        elif key == 'category_sort':
                            config['category_sort'] = clean_category_sort(value)
                        elif key == 'category_descriptions':
                            config['category_descriptions'] = clean_category_descriptions(value)
                        elif key in ('category_hide_home', 'category_hide_feed'):
                            config[key] = clean_category_flags(value)
                        elif key in DEFAULT_SITE:
                            config[key] = value
                    except (ValueError, RecursionError):
                        continue
        except (json.JSONDecodeError, ValueError, RecursionError, OSError):
            pass
    if not raw_has_setup_completed:
        config['setup_completed'] = 'yes' if raw_studio_language in {'de', 'en'} else 'no'
    if not raw_has_starter_profile and config.get('setup_completed') == 'yes':
        config['starter_profile'] = 'legacy'
    if not raw_has_starter_language and config.get('setup_completed') == 'yes':
        public_language = str(config.get('language') or '').strip().lower()
        config['starter_language'] = 'de' if public_language.startswith('de') else 'en'
    if not raw_has_custom_accent:
        legacy_accent = _clean_hex_color(config.get('accent'), DEFAULT_SITE['accent'])
        config['custom_accent'] = 'yes' if legacy_accent.lower() != DEFAULT_SITE['accent'].lower() else 'no'
    config['theme'] = _available_theme_name(project, config.get('theme'))
    if str(config.get('meta_description') or '').strip() in RETIRED_META_DESCRIPTIONS:
        config['meta_description'] = ''
    for key, allowed in ALLOWED.items():
        if allowed == {'yes', 'no'}:
            config[key] = _yes_no_string(config.get(key), DEFAULT_SITE[key])
        elif _string(config.get(key)) not in allowed:
            config[key] = DEFAULT_SITE[key]
    try:
        config['index_robots'] = clean_robots(config.get('index_robots'))
    except ValueError:
        config['index_robots'] = DEFAULT_SITE['index_robots']
    for key in ('index_googlebot_robots', 'index_googlebot_news_robots'):
        try:
            config[key] = clean_optional_robots(config.get(key))
        except ValueError:
            config[key] = DEFAULT_SITE[key]
    try:
        config['index_bing_robots'] = clean_bing_robots(config.get('index_bing_robots'))
    except ValueError:
        config['index_bing_robots'] = DEFAULT_SITE['index_bing_robots']
    for key, fallback in STRUCTURE_PATH_DEFAULTS.items():
        config[key] = clean_path(config.get(key), fallback)
    if config.get('layout') == 'cards':
        config['layout'] = 'list'
    for color_key in ['accent', 'background_color', 'panel_color', 'text_color', 'line_color', 'code_background_color']:
        config[color_key] = _clean_hex_color(config.get(color_key), DEFAULT_SITE[color_key])
    # The SEO title of the start page: one line, as long as that of a post (ZF-8).
    config['home_seo_title'] = ' '.join(_string(config.get('home_seo_title')).split())[:300]
    # The separator between title and website name: a few visible characters, else the middle dot (FI-1).
    separator = _string(config.get('title_separator')).strip()
    config['title_separator'] = separator if 0 < len(separator) <= 5 and separator.isprintable() else DEFAULT_SITE['title_separator']
    for numkey, default, lo, hi in [('posts_per_page', '10', 1, 99), ('reading_wpm', '200', 80, 500), ('feed_count', '20', 1, 100), ('related_count', '3', 1, 10)]:
        try:
            n = int(_string(config.get(numkey) or default))
            if n < lo or n > hi:
                raise ValueError
            config[numkey] = str(n)
        except Exception:
            config[numkey] = default
    config['menu'] = _clean_menu(config.get('menu'))
    config['footer_menu'] = _clean_menu(config.get('footer_menu'))
    config['widget_menu'] = _clean_menu(config.get('widget_menu'))
    config['widgets'] = _clean_widgets(config.get('widgets'), _public_language_from_config(config))
    for key, value in list(config.items()):
        if key not in {'menu', 'footer_menu', 'widget_menu', 'widgets', 'category_sort', 'category_descriptions', 'category_hide_home', 'category_hide_feed'}:
            config[key] = _string(value)
    for media_key in ['social_image', 'favicon', 'header_logo']:
        if config.get(media_key) and (not _is_public_asset_url(config.get(media_key))):
            config[media_key] = ''
    return config

CUSTOM_HTML_MAX = 20000

def _check_custom_html(config: dict[str, Any]) -> None:
    """Own code goes onto the website unchecked; only what cannot be code is refused."""
    from .i18n import _
    # Whether the settings are a mapping at all is asked by the caller.
    for key in ('custom_head_html', 'custom_body_html') if isinstance(config, dict) else ():
        value = config.get(key, '')
        if not isinstance(value, str):
            raise ValueError(_('Custom HTML must be text.'))
        if len(value) > CUSTOM_HTML_MAX:
            raise ValueError(_('Custom HTML may be at most {count} characters long.').format(count=CUSTOM_HTML_MAX))
        if '\x00' in value:
            raise ValueError(_('Custom HTML contains an invalid null byte.'))

def custom_html_problems(config: dict[str, Any]) -> list[str]:
    """Slips in own code that make every page look broken. Named, never refused: it is the author's code."""
    from .i18n import _
    problems: list[str] = []
    for key, field in (('custom_head_html', _('in the head')), ('custom_body_html', _('at the end'))):
        code = str(config.get(key) or '')
        # What stands inside a closed script, style or comment is not markup.
        rest = re.sub('<script\\b[^>]*>.*?</script\\s*>|<style\\b[^>]*>.*?</style\\s*>|<!--.*?-->', '', code, flags=re.I | re.S)
        for tag, opening, closing in (('<script>', '<script\\b', ''), ('<style>', '<style\\b', ''), ('<!--', '<!--', ''), ('<iframe>', '<iframe\\b', '</iframe\\s*>'), ('<textarea>', '<textarea\\b', '</textarea\\s*>')):
            if len(re.findall(opening, rest, re.I)) > (len(re.findall(closing, rest, re.I)) if closing else 0):
                problems.append(_('Custom HTML {field}: {tag} is not closed, so it can hide the rest of every page.').format(field=field, tag=tag))
        for found in dict.fromkeys(match.lower() for match in re.findall('</?(?:html|head|body)\\b|<!doctype\\b', rest, re.I)):
            problems.append(_('Custom HTML {field}: {tag} does not belong here, Werkstatt writes the frame of the page itself.').format(field=field, tag=f'{found}>'))
    return problems

def _compute_site_document(project: Path | str, config: dict[str, Any], *, migrate_menu_links: bool=True, drawn_from: dict[str, Any] | None=None) -> str:
    """Validate and normalize site settings and return the final site.json text.

    This is the whole body of write_site_config except the final on-disk write, so
    the resulting bytes can also be committed transactionally together with
    custom.css (settings journal). May perform menu-link migration as a side effect.
    """
    _check_custom_html(config)
    from .content import STRUCTURE_PATH_DEFAULTS
    from .defaults import ALLOWED, DEFAULT_SITE
    from .domain import clean_bing_robots, clean_optional_robots, clean_robots, require_base_url_or_empty, require_mapping, require_public_asset_url_or_empty, require_public_link_url_or_empty
    from .i18n import _
    from .routing import clean_path, validate_structure_settings
    from .structure_links import migrate_structure_menu_links
    from .starter import _public_language_from_config
    from .settings_merge import ROW_FIELDS, ROW_LISTS, content_trash_rows, merged_collection, note_rows, rows_known, rows_with_ids, saved_row_ids, site_row_order
    from .taxonomy import ensure_state_files_valid_for_mutation
    config = require_mapping(config, _('Site settings'))
    for media_key, label in [('social_image', _('Social image')), ('favicon', 'Favicon'), ('header_logo', _('Header logo'))]:
        if media_key in config:
            config[media_key] = require_public_asset_url_or_empty(config.get(media_key), label)
    for menu_key, label in [('menu', 'Header menu'), ('footer_menu', 'Footer menu'), ('widget_menu', 'Widget menu')]:
        if menu_key in config and isinstance(config.get(menu_key), list):
            if len(config.get(menu_key) or []) > MENU_ITEMS_MAX:
                raise ValueError(_('{label} may contain at most {count} entries.').format(label=_(label), count=MENU_ITEMS_MAX))
            for idx, item in enumerate(config.get(menu_key) or [], start=1):
                if not isinstance(item, dict):
                    continue
                raw_label = item.get('label')
                raw_url = item.get('url')
                text_label = _('{menu} entry {index} text').format(menu=_(label), index=idx)
                link_label = _('{menu} entry {index} link').format(menu=_(label), index=idx)
                if raw_label is not None and (not isinstance(raw_label, str)):
                    raise ValueError(_('{label} must be a link text.').format(label=text_label))
                if raw_url is not None and (not isinstance(raw_url, str)):
                    raise ValueError(_('{label} must be a link text.').format(label=link_label))
                if len(str(raw_label or '').strip()) > MENU_LABEL_MAX:
                    raise ValueError(_('{label} may be at most {count} characters long.').format(label=text_label, count=MENU_LABEL_MAX))
                if len(str(raw_url or '').strip()) > MENU_URL_MAX:
                    raise ValueError(_('{label} may be at most {count} characters long.').format(label=link_label, count=MENU_URL_MAX))
                if str(raw_url or '').strip():
                    item['url'] = require_public_link_url_or_empty(raw_url, link_label)
    if 'widgets' in config:
        if isinstance(config.get('widgets'), list) and len(config.get('widgets') or []) > WIDGET_ITEMS_MAX:
            raise ValueError(_('Widgets may contain at most {count} entries.').format(count=WIDGET_ITEMS_MAX))
        validate_widget_items(config.get('widgets'))
    project = project_path(project)
    ensure_state_files_valid_for_mutation(project)
    raw_document: dict[str, Any] = {}
    try:
        candidate = strict_json_loads((project / 'site.json').read_text(encoding='utf-8'))
        if isinstance(candidate, dict):
            raw_document = candidate
    except Exception:
        raw_document = {}
    old_config = read_site_config(project)
    merged = copy.deepcopy(old_config)
    # The lists as saved until now, each row with its id.
    old_rows = {key: rows_with_ids(old_config.get(key), saved_row_ids(raw_document).get(key)) for key in ROW_LISTS}
    shapes = {'menu': _clean_menu, 'footer_menu': _clean_menu, 'widget_menu': _clean_menu, 'widgets': lambda rows: _clean_widgets(rows, _public_language_from_config(old_config))}
    for key, value in config.items():
        if key in DEFAULT_SITE:
            # ``drawn_from``: what the form showed of this setting before it was changed (AP-1).
            if drawn_from and key in drawn_from:
                # Both in the form they are saved in, so that a row reads the same in all three.
                shape = shapes.get(key) if isinstance(value, list) and isinstance(drawn_from[key], list) else None
                value = merged_collection(shape(drawn_from[key]) if shape else drawn_from[key], old_rows[key] if shape else old_config.get(key), shape(value) if shape else value, ROW_FIELDS['widgets' if key == 'widgets' else 'menu'] if shape else (), (lambda key=key: content_trash_rows(project).get(key, {})) if shape and key != 'widgets' else None, lambda key=key: site_row_order(project).get(key))
            merged[key] = value
    for menu_key, label in [('menu', 'Header menu'), ('footer_menu', 'Footer menu'), ('widget_menu', 'Widget menu')]:
        if drawn_from and isinstance(merged.get(menu_key), list) and len(merged[menu_key]) > MENU_ITEMS_MAX:
            raise ValueError(_('{label} may contain at most {count} entries.').format(label=_(label), count=MENU_ITEMS_MAX))
    if drawn_from and isinstance(merged.get('widgets'), list) and len(merged['widgets']) > WIDGET_ITEMS_MAX:
        raise ValueError(_('Widgets may contain at most {count} entries.').format(count=WIDGET_ITEMS_MAX))
    clean: dict[str, Any] = {}
    for key, default in DEFAULT_SITE.items():
        if key == 'menu':
            clean[key] = _clean_menu(merged.get(key))
        elif key == 'footer_menu':
            clean[key] = _clean_menu(merged.get(key))
        elif key == 'widget_menu':
            clean[key] = _clean_menu(merged.get(key))
        elif key == 'widgets':
            clean[key] = _clean_widgets(merged.get(key), _public_language_from_config(merged))
        elif key == 'category_sort':
            clean[key] = clean_category_sort(merged.get(key))
        elif key == 'category_descriptions':
            clean[key] = clean_category_descriptions(merged.get(key))
        elif key in ('category_hide_home', 'category_hide_feed'):
            clean[key] = clean_category_flags(merged.get(key))
        elif key == 'robots_txt':
            clean[key] = clean_robots_txt(merged.get(key))
        else:
            clean[key] = _string(merged.get(key, default)).replace('\r', '')
    clean['theme'] = _available_theme_name(project, clean.get('theme'))
    for key, allowed in ALLOWED.items():
        if allowed == {'yes', 'no'}:
            clean[key] = _yes_no_string(clean.get(key), DEFAULT_SITE[key])
        elif clean.get(key) not in allowed:
            clean[key] = DEFAULT_SITE[key]
    clean['index_robots'] = clean_robots(clean.get('index_robots'))
    clean['index_googlebot_robots'] = clean_optional_robots(clean.get('index_googlebot_robots'))
    clean['index_googlebot_news_robots'] = clean_optional_robots(clean.get('index_googlebot_news_robots'))
    clean['index_bing_robots'] = clean_bing_robots(clean.get('index_bing_robots'))
    for key, fallback in STRUCTURE_PATH_DEFAULTS.items():
        clean[key] = clean_path(clean.get(key), fallback)
    validate_structure_settings(clean)
    # Each row with its id (settings_merge.rows_known), before a link moves with its page.
    for key in ROW_LISTS:
        clean[key] = rows_known(clean[key], old_rows[key])
    if migrate_menu_links:
        migrate_structure_menu_links(project, old_config, clean)
    for color_key in ['accent', 'background_color', 'panel_color', 'text_color', 'line_color', 'code_background_color']:
        clean[color_key] = _clean_hex_color(clean.get(color_key), DEFAULT_SITE[color_key])
    clean['base_url'] = require_base_url_or_empty(clean.get('base_url'), _('Base URL'))
    for media_key, label in [('social_image', _('Social image')), ('favicon', 'Favicon'), ('header_logo', _('Header logo'))]:
        clean[media_key] = require_public_asset_url_or_empty(clean.get(media_key), label)
    output = {key: copy.deepcopy(value) for key, value in raw_document.items() if key not in DEFAULT_SITE}
    output.update(clean)
    # The ids of the rows stand beside them, and the order of those that left (settings_merge.note_rows).
    note_rows(project, output, clean, raw_document, old_rows)
    return json.dumps(output, ensure_ascii=False, indent=2) + '\n'

@_synchronized
def write_site_config(project: Path | str, config: dict[str, Any], *, migrate_menu_links: bool=True) -> None:
    from .archive_io import atomic_write_text
    from .locking import _build_process_lock
    from .persistence import _recover_project_transactions
    project = project_path(project)
    # Lock and recovery like every other mutating entry point: without them a
    # direct caller could write site.json while a pending journal was about to
    # replace it on the next recovery, silently undoing this write. Callers
    # inside application flows already hold the same project's lock, which is
    # reentrant.
    with _build_process_lock(project):
        _recover_project_transactions(project)
        text = _compute_site_document(project, config, migrate_menu_links=migrate_menu_links)
        atomic_write_text(project / 'site.json', text)

def _portable_path_key(value: Any) -> str:
    """Case- and normalization-insensitive key used by macOS/Windows filesystems."""
    return unicodedata.normalize('NFC', str(value or '')).casefold()
_PORTABLE_DIRECTORY_CACHE: dict[str, tuple[tuple[int, int, int, int], dict[str, Path]]] = {}
_PORTABLE_DIRECTORY_CACHE_LOCK = threading.RLock()

def _portable_directory_signature(folder: Path) -> tuple[int, int, int, int] | None:
    try:
        info = folder.stat()
    except OSError:
        return None
    return (int(info.st_dev), int(info.st_ino), int(info.st_mtime_ns), int(info.st_ctime_ns))

def _portable_directory_index(folder: Path) -> dict[str, Path]:
    """Return a cached NFC+casefold index for one directory.

    Import previews can inspect thousands of media names. Re-scanning the whole
    directory for every candidate would turn the portability guard into quadratic
    work, so the cache is keyed by the directory's metadata signature. External
    changes invalidate it automatically; Werkstatt-created files refresh it below.
    """
    folder = Path(folder)
    signature = _portable_directory_signature(folder)
    if signature is None:
        return {}
    cache_key = str(folder.absolute())
    with _PORTABLE_DIRECTORY_CACHE_LOCK:
        cached = _PORTABLE_DIRECTORY_CACHE.get(cache_key)
        if cached is not None and cached[0] == signature:
            return cached[1]
        try:
            index = {_portable_path_key(child.name): child for child in folder.iterdir()}
        except OSError:
            return {}
        _PORTABLE_DIRECTORY_CACHE[cache_key] = (signature, index)
        return index

def _portable_note_created(path: Path) -> None:
    """Drop the cached index after an atomic create/move.

    Carrying the old index forward and adding just the new name stored it under
    the *current* directory signature. Anything created externally in between was
    therefore missing from an index that counted as up to date, and a colliding
    name such as ``Logo.png`` beside ``logo.PNG`` could slip past the portability
    guard - only to make the project unarchivable later. Invalidating costs one
    rescan on next use and cannot be wrong.
    """
    folder = Path(path).parent
    cache_key = str(folder.absolute())
    with _PORTABLE_DIRECTORY_CACHE_LOCK:
        _PORTABLE_DIRECTORY_CACHE.pop(cache_key, None)

def _portable_existing_sibling(target: Path) -> Path | None:
    """Return an existing sibling whose name collides portably with ``target``.

    Linux and case-sensitive APFS can otherwise create files such as ``Logo.PNG``
    and ``logo.png`` side by side. Werkstatt archives intentionally reject that
    pair because it cannot be restored safely on default macOS or Windows volumes.
    Creation paths therefore use the same NFC+casefold identity proactively.
    """
    target = Path(target)
    return _portable_directory_index(target.parent).get(_portable_path_key(target.name))

def _portable_target_exists(target: Path) -> bool:
    return _portable_existing_sibling(target) is not None
