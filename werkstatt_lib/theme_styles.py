# SPDX-License-Identifier: AGPL-3.0-only
# Werkstatt – © 2026 Jools – https://kjojo.de
# GNU AGPL v3 with additional terms under section 7, see LICENSE
"""Theme CSS, palette, custom-style generation, and the custom CSS file."""

from __future__ import annotations


import re


from pathlib import Path
from typing import Any, Callable

from .html_reading import ascii_lower
from .locking import _synchronized

def list_themes(project: Path | str) -> list[str]:
    from .config import list_theme_catalog
    return [item['id'] for item in list_theme_catalog(project)]

def read_custom_css(project: Path | str) -> str:
    return custom_css(project)

@_synchronized
def write_custom_css(project: Path | str, css: str) -> None:
    from .archive_io import atomic_write_text
    from .config import project_path
    from .locking import _build_process_lock
    from .persistence import _recover_project_transactions
    from .taxonomy import ensure_state_files_valid_for_mutation
    project = project_path(project)
    # Same discipline as every other mutating entry point: lock, recover,
    # validate, write. Used directly as a compat API, this writer could
    # otherwise interleave with a build or backup, and a state that merely
    # looks damaged because a transaction was interrupted heals itself here.
    with _build_process_lock(project):
        _recover_project_transactions(project)
        ensure_state_files_valid_for_mutation(project)
        path = project / 'static' / 'custom.css'
        path.parent.mkdir(parents=True, exist_ok=True)
        atomic_write_text(path, validate_custom_css_text(css))


def render_template(project: Path | str, name: str, ctx: dict[str, Any]) -> str:
    from .config import project_path
    from .i18n import _
    project = project_path(project)
    path = project / 'templates' / name
    try:
        text = path.read_text(encoding='utf-8')
    except OSError as exc:
        raise ValueError(_('Build file is not readable: {rel} ({error})').format(rel=f'templates/{name}', error=exc.strerror or exc)) from exc
    # The license notice at the top of a template stays in the source file;
    # every page built from it would otherwise carry it.
    text = re.sub('\\A<!-- SPDX-License-Identifier:.*?-->\r?\n', '', text, count=1, flags=re.S)
    return re.sub('\\{\\{\\s*([a-zA-Z0-9_]+)\\s*\\}\\}', lambda m: str(ctx.get(m.group(1), '')), text)

_WERKSTATT_NOTICE_RE = re.compile('/\\* SPDX-License-Identifier: AGPL-3\\.0-only\\r?\\n \\* Werkstatt – © 2026 Jools – https://kjojo\\.de\\r?\\n \\* GNU AGPL v3 with additional terms under section 7, see LICENSE \\*/(?:\\r?\\n)?')

def theme_css(project: Path | str, config: dict[str, Any]) -> str:
    from .config import _available_theme_name, _theme_directory, project_path
    from .i18n import _
    project = project_path(project)
    theme = _available_theme_name(project, config.get('theme'))
    folder = _theme_directory(project, theme) or project / 'themes' / 'werkstatt'
    path = folder / 'theme.css'
    try:
        if path.stat().st_size > 2 * 1024 * 1024:
            raise ValueError(_('The theme CSS file is too large.'))
        css = path.read_text(encoding='utf-8')
    except OSError as exc:
        raise ValueError(_('Build file is not readable: {rel} ({error})').format(rel=path.name, error=exc.strerror or exc)) from exc
    # Name the file checked: a theme's CSS was reported as custom.css (F-13).
    validate_custom_css_text(css, path.relative_to(project).as_posix() if path.is_relative_to(project) else path.name)
    # The license notice of Werkstatt stays in the theme file; a website built with it never carries it (W108-02).
    # Only that notice, word for word: an own comment naming Werkstatt stays (W109-01).
    return _WERKSTATT_NOTICE_RE.sub('', css)

def _theme_palette_info(project: Path | str | None, theme_name: str) -> dict[str, Any] | None:
    from .config import THEME_MODE_BACKGROUNDS, _theme_manifest, _theme_palette_fallback, project_path
    source = project_path(project) if project is not None else Path(__file__).resolve().parent
    try:
        manifest = _theme_manifest(source, theme_name)
        return {'light': manifest['palette']['light'], 'dark': manifest['palette']['dark'], 'auto_follows_system': bool(manifest.get('auto_follows_system')) and (not bool(manifest.get('always_dark'))), 'always_dark': bool(manifest.get('always_dark'))}
    except (OSError, ValueError, KeyError, TypeError):
        pass
    bundled = THEME_MODE_BACKGROUNDS.get(theme_name)
    if bundled is None:
        return None
    fallback = _theme_palette_fallback()
    light = dict(fallback['light'])
    dark = dict(fallback['dark'])
    light['bg'] = bundled['light']
    dark['bg'] = bundled['dark']
    return {'light': light, 'dark': dark, 'auto_follows_system': bool(bundled.get('auto_follows_system')) and (not bool(bundled.get('always_dark'))), 'always_dark': bool(bundled.get('always_dark'))}

def _compact_share_css(config: dict[str, Any]) -> str:
    """The rules of the compact share box (FK-1), after everything else of the
    shared stylesheet; a website without it keeps its stylesheet as it was."""
    from .config import yes
    from .share_box import COMPACT_SHARE_CSS, is_compact
    return COMPACT_SHARE_CSS if yes(config.get('fediverse_share_enabled')) and is_compact(config) else ''

def _muted_share(text: str, bg: str, panel: str) -> int:
    """Share of the text colour in the muted colour of an own palette: 68 %
    where that can be read on the page and on the surfaces, otherwise as much
    more as it takes. Dates, authors and tags are text as well (FT-43)."""
    from .config import _contrast_ratio, _mix_hex
    share = 68
    try:
        while share < 100 and min((_contrast_ratio(_mix_hex(bg, text, share / 100), surface) for surface in (bg, panel))) < 4.5:
            share += 4
    except Exception:
        return 68
    return share

def _brand_logo_ratio(config: dict[str, Any], project: Path | str | None) -> str:
    """Width of the header logo for a height of one, where the file tells it.
    The title beside the logo keeps the width of its longest word as far as
    there is room; with the shape of the logo known, the room left for it is
    the room the logo really takes, not the most a logo may take (FT-19b)."""
    logo = str(config.get('header_logo') or '').strip()
    if project is None or not logo or not str(config.get('header_branding') or '').startswith('logo'):
        return ''
    from .public_render import image_dimensions
    size = image_dimensions(project, logo)
    if not size or size[0] <= 0 or size[1] <= 0:
        return ''
    return f'{min(size[0] / size[1], 12):.3f}'.rstrip('0').rstrip('.')

def settings_css(config: dict[str, Any], project: Path | str | None=None) -> str:
    from .config import _clean_hex_color, _contrast_ratio, _guard_public_palette, _readable_accent, _readable_control_line, _string, yes
    from .defaults import ARTICLE_WIDTHS, DEFAULT_SITE, TITLE_SIZES, WIDTHS
    width_key = config.get('width')
    width = WIDTHS.get(width_key, WIDTHS['normal'])
    article_width = ARTICLE_WIDTHS.get(width_key, ARTICLE_WIDTHS['normal'])
    title_size = TITLE_SIZES.get(config.get('post_title_size'), TITLE_SIZES['normal'])
    selected_accent = _clean_hex_color(config.get('accent'), DEFAULT_SITE['accent'])
    theme_name = _string(config.get('theme') or DEFAULT_SITE['theme']).strip().lower()
    theme_info = _theme_palette_info(project, theme_name)
    custom_accent = yes(config.get('custom_accent'))
    custom_palette = yes(config.get('custom_palette'))
    guarded_palette: dict[str, str] | None = None
    if custom_palette:
        bg, panel, text, line, code_bg, _repaired = _guard_public_palette(_clean_hex_color(config.get('background_color'), DEFAULT_SITE['background_color']), _clean_hex_color(config.get('panel_color'), DEFAULT_SITE['panel_color']), _clean_hex_color(config.get('text_color'), DEFAULT_SITE['text_color']), _clean_hex_color(config.get('line_color'), DEFAULT_SITE['line_color']), _clean_hex_color(config.get('code_background_color'), DEFAULT_SITE['code_background_color']))
        guarded_palette = {'bg': bg, 'panel': panel, 'text': text, 'line': line, 'code': code_bg}
        light_palette = {'bg': bg, 'panel': panel, 'text': text, 'line': line}
        dark_palette = dict(light_palette)
    elif theme_info:
        light_palette = dict(theme_info['light'])
        dark_palette = dict(theme_info['dark'])
    else:
        light_palette = {'bg': DEFAULT_SITE['background_color'], 'panel': DEFAULT_SITE['panel_color'], 'text': DEFAULT_SITE['text_color'], 'line': DEFAULT_SITE['line_color']}
        dark_palette = dict(light_palette)
    light_bg = light_palette['bg']
    dark_bg = dark_palette['bg']
    light_control_line = _readable_control_line(light_palette['line'], light_palette['bg'], light_palette['panel'], light_palette['text'])
    dark_control_line = _readable_control_line(dark_palette['line'], dark_palette['bg'], dark_palette['panel'], dark_palette['text'])
    theme_light_accent = theme_info['light'].get('accent', DEFAULT_SITE['accent']) if theme_info else DEFAULT_SITE['accent']
    theme_dark_accent = theme_info['dark'].get('accent', theme_light_accent) if theme_info else theme_light_accent
    if custom_accent:
        light_accent = selected_accent
        dark_accent = selected_accent
    else:
        light_accent = _readable_accent(theme_light_accent, light_bg, panel=light_palette['panel'] if custom_palette else None)
        dark_accent = _readable_accent(theme_dark_accent, dark_bg, panel=dark_palette['panel'] if custom_palette else None)
    always_dark = bool(theme_info and theme_info.get('always_dark'))
    accent = dark_accent if always_dark else light_accent
    accent_ink = '#111111' if _contrast_ratio(accent, '#111111') >= _contrast_ratio(accent, '#ffffff') else '#ffffff'
    dark_accent_ink = '#111111' if _contrast_ratio(dark_accent, '#111111') >= _contrast_ratio(dark_accent, '#ffffff') else '#ffffff'
    accent_dark_rules = ''
    if dark_accent != accent or dark_accent_ink != accent_ink:
        accent_dark_rules = f':root[data-color-mode="dark"]{{--accent:{dark_accent};--accent-ink:{dark_accent_ink};}}\n'
        if theme_info and theme_info.get('auto_follows_system'):
            accent_dark_rules += f'@media (prefers-color-scheme: dark){{:root[data-color-mode="auto"]{{--accent:{dark_accent};--accent-ink:{dark_accent_ink};}}}}\n'
    control_line = dark_control_line if always_dark else light_control_line
    control_dark_rules = ''
    if dark_control_line != control_line:
        control_dark_rules = f':root[data-color-mode="dark"]{{--control-line:{dark_control_line};}}\n'
        if theme_info and theme_info.get('auto_follows_system'):
            control_dark_rules += f'@media (prefers-color-scheme: dark){{:root[data-color-mode="auto"]{{--control-line:{dark_control_line};}}}}\n'
    typography = _string(config.get('typography_style') or DEFAULT_SITE['typography_style'])
    density = _string(config.get('content_density') or DEFAULT_SITE['content_density'])
    block_style = _string(config.get('block_style') or DEFAULT_SITE['block_style'])
    corner_style = _string(config.get('corner_style') or DEFAULT_SITE['corner_style'])
    shadow_style = _string(config.get('shadow_style') or DEFAULT_SITE['shadow_style'])
    font_map = {'system': 'system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif', 'serif': 'Georgia, "Times New Roman", serif', 'mono': 'ui-monospace, SFMono-Regular, Menlo, Consolas, "Liberation Mono", monospace', 'classic': 'Charter, "Bitstream Charter", Georgia, "Times New Roman", serif'}
    density_map = {'compact': {'line': '1.58', 'gap': '.82rem', 'section': '1.75rem', 'block': '.78rem', 'radius': '4px'}, 'normal': {'line': '1.7', 'gap': '1rem', 'section': '2.25rem', 'block': '1rem', 'radius': '8px'}, 'airy': {'line': '1.82', 'gap': '1.22rem', 'section': '2.9rem', 'block': '1.2rem', 'radius': '12px'}}
    density_vars = density_map.get(density, density_map['normal'])
    corner_map = {'eckig': '0px', 'weich': density_vars['radius'], 'rund': '18px'}
    shadow_map = {'none': 'none', 'soft': '0 12px 34px rgba(15, 23, 42, .08)', 'strong': '0 18px 54px rgba(15, 23, 42, .16)'}
    radius_value = corner_map.get(corner_style, density_vars['radius'])
    shadow_value = shadow_map.get(shadow_style, 'none')
    block_border = '1px solid var(--line)' if block_style in {'line', 'soft'} else '0'
    block_bg = 'var(--panel-soft)' if block_style == 'soft' else 'transparent'
    variables = [f'--accent:{accent}', f'--accent-ink:{accent_ink}', f'--control-line:{control_line}', f'--page-width:{width}', f'--article-width:{article_width}', f'--article-title-size:{title_size}', f"--font-main:{font_map.get(typography, font_map['system'])}", f"--reading-line-height:{density_vars['line']}", f"--content-gap:{density_vars['gap']}", f"--section-gap:{density_vars['section']}", f"--block-padding:{density_vars['block']}", f'--radius:{radius_value}', f'--surface-radius:{radius_value}', f'--shadow:{shadow_value}', f'--content-block-border:{block_border}', f'--content-block-bg:{block_bg}']
    logo_ratio = _brand_logo_ratio(config, project)
    if logo_ratio:
        variables.append(f'--brand-logo-ratio:{logo_ratio}')
    css = f":root{{{';'.join(variables)};}}\n"
    css += accent_dark_rules
    css += control_dark_rules
    if guarded_palette is not None:
        bg = guarded_palette['bg']
        panel = guarded_palette['panel']
        text = guarded_palette['text']
        line = guarded_palette['line']
        code_bg = guarded_palette['code']
        palette_vars = ';'.join([f'--bg:{bg}', f'--text:{text}', f'--muted:color-mix(in srgb, {text} {_muted_share(text, bg, panel)}%, {bg})', f'--line:{line}', f'--code-bg:{code_bg}', f'--panel:{panel}', f'--panel-soft:{code_bg}'])
        css += f':root, :root[data-color-mode="light"], :root[data-color-mode="dark"], :root[data-color-mode="auto"]{{{palette_vars};}}\n'
        css += f'@media (prefers-color-scheme: dark){{:root[data-color-mode="auto"]{{{palette_vars};}}}}\n'
    if yes(config.get('title_mark')):
        css += '.hero h1::after,.article h1::after{content:"";display:block;width:2.4rem;height:.16rem;background:var(--accent);margin-top:.36rem;}\n'
    else:
        css += '.brand-title::after,.hero h1::after,.article h1::after{display:none !important;}\n'
    if theme_name == 'terminal':
        css += '.article h1::before{content:"> ";color:var(--accent);font-weight:inherit;}\n'
    else:
        css += '.entry h2{border-inline-start:.18rem solid var(--accent);padding-inline-start:.58rem;}\n'
        if not yes(config.get('title_mark')):
            css += '.article h1{border-inline-start:.2rem solid var(--accent);padding-inline-start:.68rem;}\n'
    if block_style == 'none':
        css += '.hero,.entry,.entry-list--magazine .entry,.article,.widget,.pagination a,.pagination span{background:transparent !important;border-color:transparent !important;box-shadow:none !important;}\n'
        css += '.hero,.entry,.entry-list--magazine .entry,.article,.widget{padding-left:0 !important;padding-right:0 !important;}\n'
        css += '.hero{border-bottom-color:transparent !important;}\n'
    elif block_style in {'line', 'soft', 'plain'}:
        # The choice also applies to the cards of lists and to widgets, not only
        # to quotes (HB-12).
        # Doubled classes: themes set the padding of their cards with !important.
        cards = 'html body[data-theme] .entry.entry,html body[data-theme] .widget.widget'
        surface = {'line': ('transparent', '1px solid var(--line)'), 'soft': ('var(--panel-soft)', '1px solid var(--line)'), 'plain': ('transparent', '0')}[block_style]
        # The chosen shadow belongs to these cards; the intro and the article have no
        # padding of their own, a shadow there drew a box with the text on its edge (WV-4).
        css += f'{cards}{{background:{surface[0]} !important;border:{surface[1]} !important;box-shadow:var(--shadow) !important;padding:var(--block-padding) !important;}}\n'
        css += 'html body[data-theme] .hero,html body[data-theme] .article{box-shadow:none !important;}\n'
    # Every theme sizes its title itself, so the choice scales that size instead
    # of replacing it: "Large" stays larger than "Normal" in a theme with a very
    # large title too (HB-11). "Normal" leaves the theme as it is. Only the title
    # gets the factor; a heading in the text and the title of a page keep theirs.
    title_scale = {'dezent': ('.8', '.85'), 'gross': ('1.2', '1.08'), 'hero': ('1.5', '1.16')}.get(str(config.get('post_title_size') or ''))
    if title_scale:
        css += f'.article:not(.page-article)>h1:first-of-type{{--article-title-scale:{title_scale[0]};overflow-wrap:anywhere;}}\n@media (max-width:700px){{.article:not(.page-article)>h1:first-of-type{{--article-title-scale:{title_scale[1]};}}}}\n'
    css += '.image-zoom-link.image-no-zoom{cursor:auto;}\n'
    # Titles keep the width their theme gives them unless the full width is chosen (JP-6).
    if str(config.get('title_width') or 'theme') == 'full':
        css += 'html body[data-theme] :is(.hero h1,.article h1,.entry h2){max-width:none !important;text-wrap:wrap !important;}\n'
    if str(config.get('mobile_menu') or 'open') == 'button':
        # The menu button of narrow screens (WF-4): three lines drawn with CSS; the menu opens below the header.
        css += ('\n.menu-toggle { display: none; }\n@media (max-width: 820px) {\n'
                '  .has-menu-toggle .site-header .header-inner { display: flex; flex-direction: row; flex-wrap: wrap; align-items: center; justify-content: flex-start; }\n'
                '  .has-menu-toggle .site-header .brand { order: 0; }\n  .has-menu-toggle .site-header .menu-toggle { order: 1; }\n  .has-menu-toggle .site-header .header-actions { order: 2; }\n'
                '  .has-menu-toggle .header--centered .header-inner { flex-direction: column; align-items: center; }\n  .has-menu-toggle .header--centered .menu-toggle { margin-left: 0; }\n'
                '  .has-menu-toggle .menu-toggle { display: inline-flex; align-items: center; gap: .55rem; flex: 0 0 auto; margin-left: auto; padding: .5rem .8rem; border: 1px solid var(--line); border-radius: var(--radius, 8px); background: transparent; color: var(--text); font: inherit; font-weight: 650; line-height: 1.2; cursor: pointer; }\n'
                '  .has-menu-toggle .menu-toggle:focus-visible { outline: 2px solid var(--accent); outline-offset: 2px; }\n'
                '  .has-menu-toggle .menu-toggle[aria-expanded="true"] { border-color: var(--accent); }\n'
                '  .menu-toggle__icon, .menu-toggle__icon::before, .menu-toggle__icon::after { display: block; width: 1.15rem; height: 2px; border-radius: 2px; background: currentColor; }\n'
                '  .menu-toggle__icon { position: relative; }\n'
                '  .menu-toggle__icon::before, .menu-toggle__icon::after { content: ""; position: absolute; left: 0; }\n'
                '  .menu-toggle__icon::before { top: -6px; }\n  .menu-toggle__icon::after { top: 6px; }\n'
                '  .has-menu-toggle .site-header:not(.is-menu-open) .header-actions { display: none !important; }\n'
                '  .has-menu-toggle .site-header.is-menu-open .header-actions { display: flex; flex: 1 0 100%; flex-direction: column; align-items: stretch; width: 100%; margin-left: 0; }\n'
                '  .has-menu-toggle .site-header.is-menu-open .nav { display: flex; flex-direction: column; align-items: stretch; gap: 0; width: 100%; }\n'
                '  .has-menu-toggle .site-header.is-menu-open .nav a { display: block; padding: .7rem .2rem; border-top: 1px solid color-mix(in srgb, var(--line) 70%, transparent); }\n'
                '}\n')
    return css + '\n/* The scrollbar gutter stays permanently reserved: otherwise switching between\n   short pages (no bar) and long pages (with bar) shifts the whole\n   layout by the bar width. Ineffective with overlay bars, where no offset arises. */\nhtml { min-height: 100%; background: var(--bg); scrollbar-gutter: stable; }\nbody { min-height: 100vh; display: flex; flex-direction: column; line-height: var(--reading-line-height, 1.7); }\nbody[data-theme] .header-search input[type="search"],\nbody[data-theme] .search-row input[type="search"],\nbody[data-theme] .fedi-share__input-group input { border-color: var(--control-line); }\n.site-header { flex: 0 0 auto; }\n.main { flex: 1 0 auto; }\n.site-footer { flex: 0 0 auto; margin-top: auto; background: transparent !important; border-top-color: color-mix(in srgb, var(--line) 62%, transparent); }\n.footer-inner { padding-top: clamp(1.15rem, 2vw, 1.5rem); padding-bottom: clamp(1.35rem, 2.4vw, 2rem); }\n/* A word longer than the screen breaks in the footer too: the copyright line with a very long title made the page wider than a phone (FT-37). */\n.footer-inner > * { min-width: 0; max-width: 100%; overflow-wrap: anywhere; }\n.entry, .widget, .hero, .article, .pagination a, .pagination span, pre, code, .article table, .article img, .featured-image img, .entry-image { border-radius: var(--radius, 8px); }\n.entry-list--magazine .entry, .widget, .hero, .article { box-shadow: var(--shadow, none); }\n.main { padding-top: calc(var(--section-gap, 2.25rem) * 1.25); padding-bottom: calc(var(--section-gap, 2.25rem) * 1.55); }\n.hero { gap: var(--content-gap, 1rem); margin-bottom: var(--section-gap, 2.25rem); padding-bottom: calc(var(--section-gap, 2.25rem) * .8); }\n.article { line-height: var(--reading-line-height, 1.7); }\n.entry h2 a, .article h1 { color: var(--text); }\n/* Articles use the full content width (like the overview cards). settings.css is\n   loaded after theme.css and thereby overrides the narrower .article reading width\n   (max-width: var(--article-width)) uniformly across all themes - with and without sidebar. */\n.article { max-width: 100%; }\n.article > * + * { margin-top: var(--content-gap, 1rem); }\n.article h1 + .entry-meta, .article h1 + .summary { margin-top: .55rem; }\n.article h2, .article h3, .article h4 { line-height: calc(1.2em + 3px); scroll-margin-top: 6rem; }\n.article h2 { margin-top: calc(var(--section-gap, 2.25rem) * 1.05); }\n.article h3 { margin-top: calc(var(--section-gap, 2.25rem) * .82); }\n.article p, .article li { max-width: 100%; }\n/* Blocks follow the text: code, quotes, lists, tables and headings as wide as paragraphs (JP-6). Images keep their own sizes. */\n.article > :is(ul, ol, blockquote, pre, table, h2, h3, h4, hr), .article > :is(.entry-meta, .summary, .tags) { max-width: 100%; }\n.article ul, .article ol { padding-left: 1.35rem; }\n.article li + li { margin-top: .28rem; }\n.article table { width: 100%; border-collapse: collapse; margin: calc(var(--content-gap, 1rem) * 1.25) 0; font-size: .96em; }\n.article th, .article td { border: 1px solid var(--line); padding: .55rem .65rem; vertical-align: top; text-align: left; }\n.article th { background: var(--panel-soft); color: var(--text); font-weight: 750; }\n.article tbody tr:nth-child(even) { background: color-mix(in srgb, var(--panel-soft) 54%, transparent); }\n.article blockquote { background: var(--content-block-bg, transparent); border: var(--content-block-border, 1px solid var(--line)); border-left: .24rem solid var(--accent); margin: calc(var(--content-gap, 1rem) * 1.25) 0; padding: calc(var(--block-padding, 1rem) * .78) var(--block-padding, 1rem); color: var(--muted); }\n.article blockquote p { margin: 0; }\n.article pre { margin: calc(var(--content-gap, 1rem) * 1.25) 0; padding: var(--block-padding, 1rem); border-radius: var(--radius, 8px); line-height: 1.55; }\n.article code { border: 1px solid color-mix(in srgb, var(--line) 72%, transparent); }\n.article pre code { border: 0; }\n.article hr { margin: calc(var(--section-gap, 2.25rem) * .75) 0; }\n.fedi-share { width: min(100%, 44rem); box-sizing: border-box; margin: calc(var(--section-gap, 2.25rem) * .72) auto 0; padding: clamp(.72rem, 1.45vw, .95rem); border: 1px solid color-mix(in srgb, var(--line) 88%, transparent); border-radius: var(--radius, 16px); background: color-mix(in srgb, var(--panel) 90%, var(--bg)); box-shadow: var(--shadow, none); text-align: center; overflow: hidden; }\n.fedi-share__title { margin: 0; font-size: clamp(1rem, 1.35vw, 1.12rem); line-height: calc(1.2em + 3px); }\n.fedi-share__description, .fedi-share__subtext, .fedi-share__privacy { color: color-mix(in srgb, var(--muted) 72%, var(--text)); }\n.fedi-share__description { margin: .25rem auto .58rem; max-width: 40rem; font-size: .91rem; }\n.fedi-share__form, .fedi-share__copy-section { margin: 0; }\n.fedi-share__input-group { display: grid; grid-template-columns: minmax(0, 1fr) auto; align-items: stretch; width: 100%; max-width: 40rem; margin-inline: auto; }\n.fedi-share__input-group input { min-width: 0; width: 100%; box-sizing: border-box; padding: .56rem .7rem; border: 1px solid var(--line); border-right: 0; border-radius: var(--radius, 8px) 0 0 var(--radius, 8px); background: color-mix(in srgb, var(--panel) 96%, var(--bg)); color: var(--text); font: inherit; font-size: .91rem; }\n.fedi-share__link { font-family: ui-monospace, SFMono-Regular, Consolas, "Liberation Mono", monospace !important; font-size: .79rem !important; color: var(--muted) !important; }\n.fedi-share__input-group button { min-width: 5.9rem; padding: .56rem .74rem; border: 1px solid var(--accent); border-radius: 0 var(--radius, 8px) var(--radius, 8px) 0; background: var(--accent); color: var(--accent-ink); font: inherit; font-size: .82rem; font-weight: 800; cursor: pointer; white-space: nowrap; }\n.fedi-share__input-group button:hover { filter: brightness(.96); }\n.fedi-share__input-group button:disabled { opacity: .65; cursor: wait; }\n.fedi-share__input-group input:focus { position: relative; z-index: 1; outline: 2px solid var(--accent); outline-offset: 1px; }\n.fedi-share__input-group button:focus { position: relative; z-index: 1; outline: 2px solid var(--text); outline-offset: 2px; }\n.fedi-share__divider { margin: .64rem 0; border: 0; border-top: 1px solid var(--line); }\n.fedi-share__subtext { margin: 0 0 .38rem; text-align: left; font-size: .87rem; }\n.fedi-share__privacy { margin: .52rem auto 0; max-width: 40rem; font-size: .7rem; line-height: 1.38; }\n.fedi-share__status { min-height: 1.2em; margin: .28rem 0 0; color: color-mix(in srgb, var(--muted) 72%, var(--text)); font-size: .8rem; }\n.fedi-share__status:empty { display: none; }\n.fedi-share__status.is-error { color: color-mix(in srgb, #d33f49 72%, var(--text)); }\n@media (max-width: 620px) {\n  .fedi-share { width: 100%; padding: .68rem; text-align: left; }\n  .fedi-share__input-group { grid-template-columns: 1fr; gap: .42rem; }\n  .fedi-share__input-group input, .fedi-share__input-group button { border: 1px solid var(--line); border-radius: var(--radius, 8px); }\n  .fedi-share__input-group button { width: 100%; border-color: var(--accent); }\n}\n/* Where to read on at the end of a post (FD-1). */\n.post-end { display: grid; gap: var(--content-gap, 1rem); margin-top: calc(var(--section-gap, 2.25rem) * .9); padding-top: var(--content-gap, 1rem); border-top: 1px solid color-mix(in srgb, var(--line) 80%, transparent); }\n.post-end__neighbours { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: .8rem; }\n.post-end__neighbours a { display: grid; align-content: start; gap: .2rem; padding: .75rem .9rem; border: 1px solid var(--line); border-radius: var(--radius, 8px); background: color-mix(in srgb, var(--panel) 90%, var(--bg)); color: var(--text); text-decoration: none; }\n.post-end__neighbours a:hover { border-color: var(--accent); }\n.post-end__next { grid-column: 2; text-align: right; }\n.post-end__label { color: var(--muted); font-size: .82rem; }\n.post-end__title { font-weight: 700; overflow-wrap: anywhere; }\n/* Theme font and style, but a calm size and no line above: themes set .article h2 up to 2.8rem, Rohbau with a line (FT-45). */\nbody[data-theme] .article .post-end__heading, .article .post-end__heading { margin: 0 0 .5rem; padding-top: 0; border-top: 0; font-size: 1.1rem; line-height: calc(1.2em + 3px); letter-spacing: normal; }\n.post-end__related ul { margin: 0; padding-left: 1.2rem; }\n.post-end a:focus-visible { outline: 2px solid var(--accent); outline-offset: 2px; }\n@media (max-width: 620px) {\n  .post-end__neighbours { grid-template-columns: 1fr; }\n  .post-end__next { grid-column: auto; text-align: left; }\n}\n.archive-month + .archive-month { margin-top: calc(var(--section-gap, 2.25rem) * .9); }\n.archive-month-heading { scroll-margin-top: 6rem; margin-bottom: var(--content-gap, 1rem); }\n.featured-image { margin: 1.2rem 0 1rem; }\n.featured-image img { display: block; width: 100%; max-height: 560px; object-fit: cover; border-radius: var(--radius, 16px); }\n.entry-image { display: block; margin: 0 0 .8rem; overflow: hidden; border-radius: var(--radius, 16px); }\n.entry-image img { display: block; width: 100%; aspect-ratio: 16 / 9; object-fit: cover; transition: transform .18s ease; }\n.entry-image:hover img { transform: scale(1.015); }\n@media (prefers-reduced-motion: reduce) {\n  html { scroll-behavior: auto !important; }\n  .nav a::after, .entry-image img { transition: none !important; }\n  .entry-image img, .entry-image:hover img { transform: none !important; }\n}\n.image-align-left { margin-left: 0; margin-right: auto; }\n.image-align-center { margin-left: auto; margin-right: auto; }\n.image-align-right { margin-left: auto; margin-right: 0; }\n.image-align-right figcaption { text-align: right; }\n.image-align-center figcaption { text-align: center; }\n/* The box of an aligned image can be wider than the image: the image takes the side of its box (JP-8). */\n.image-block.image-align-left { text-align: left; }\n.image-block.image-align-center { text-align: center; }\n.image-block.image-align-right { text-align: right; }\n/* A linked image is drawn at most as large as it is, like an image without a size (JP-9). */\n.image-block > a:not(.image-zoom-link) { display: inline-block; max-width: 100%; }\n.image-block > a:not(.image-zoom-link) > img { display: block; }\n.article a:not(.image-zoom-link):not(.entry-image) > img { width: auto; max-width: 100%; height: auto; }\n/* The numbers of a picture only hold its place (FD-2b): without weight of their own, every rule of a theme or the own CSS stands, and it is drawn as large as without them. */\n:where(.article img[width][height]) { width: auto; height: auto; }\n/* contain-intrinsic-size came later than contain: a browser without it (Safari 15.4-16) drew such a picture without any size (SAF-1). */\n@supports not (contain-intrinsic-size: 1px 1px) { img[width][height] { contain: none !important; } }\n.image-zoom-link { display: inline-block; cursor: zoom-in; }\n.image-zoom-link img { display: block; }\n.ws-lightbox[hidden] { display: none !important; }\n.ws-lightbox { position: fixed; inset: 0; z-index: 9999; background: rgba(8, 10, 18, .88); display: flex; align-items: center; justify-content: center; padding: 1.2rem; }\n.ws-lightbox__inner { position: relative; max-width: min(96vw, 1400px); max-height: 92vh; display: grid; gap: .7rem; }\n.ws-lightbox__media-wrap { display: flex; align-items: center; justify-content: center; }\n.ws-lightbox__img { max-width: min(96vw, 1400px); max-height: 80vh; width: auto; height: auto; border: 0; background: transparent; box-shadow: 0 12px 42px rgba(0,0,0,.35); }\n.ws-lightbox__caption { color: #eef0f7; text-align: center; font-size: .96rem; }\n.ws-lightbox__close { position: absolute; top: -.25rem; right: -.25rem; width: 2.4rem; height: 2.4rem; border-radius: 999px; border: 1px solid rgba(255,255,255,.24); background: rgba(0,0,0,.46); color: #fff; font-size: 1.3rem; line-height: 1; cursor: pointer; }\nbody.ws-lightbox-open { overflow: hidden; }\n.brand { display: inline-flex; align-items: center; gap: .75rem; }\n.brand-text { display: grid; gap: .08rem; min-width: 0; max-width: 100%; }\n.brand-title, .brand-subtitle { overflow-wrap: anywhere; word-break: break-word; }\n.brand-logo { display: block; width: auto; max-width: min(220px, 38vw); max-height: 3.2rem; object-fit: contain; }\n.header--compact .brand-text { display: flex; align-items: baseline; gap: .65rem; }\n/* Title and slogan stand side by side only where both fit: on a phone the slogan pressed the title into single letters (FT-19). */\n.header--compact .brand-text { flex-wrap: wrap; row-gap: .1rem; }\n/* In a narrow column a word longer than a line is hyphenated instead of cut where the line ends (FT-20). Only a\n   word of fourteen letters or more, with seven on either side: a line of a heading holds twelve at least, and\n   with any word hyphenated the browser divided words that fit as a whole, "Werk-statt", to fill the line before\n   (KJ-1). A browser that knows no such limit leaves headings whole. */\n@container (max-width: 620px) { :root body[data-theme] :is(.hero h1, .article h1, .entry h2, .article h2, .article h3, .article h4) { hyphens: manual; } }\n@supports (hyphenate-limit-chars: 14 7 7) or (-webkit-hyphenate-limit-before: 7) {\n  @container (max-width: 620px) { :root body[data-theme] :is(.hero h1, .article h1, .entry h2, .article h2, .article h3, .article h4) { hyphens: auto; hyphenate-limit-chars: 14 7 7; -webkit-hyphenate-limit-before: 7; -webkit-hyphenate-limit-after: 7; } }\n}\n.header--centered .brand { justify-content: center; }\n.header--minimal .brand-logo { max-height: 2.5rem; }\n.header-search { display: flex; align-items: center; gap: .45rem; flex: 0 1 auto; min-width: 0; }\n/* Navigation and search form one deliberate right-hand action group. This avoids\n   the search field falling into an accidental left-aligned flex row. */\n.header-inner { flex-wrap: nowrap; row-gap: .6rem; }\n.header-actions { display: flex; flex-wrap: wrap; align-items: center; justify-content: flex-end; gap: clamp(.65rem, 1.4vw, 1.2rem); min-width: 0; margin-left: auto; }\n.header-actions .nav { justify-content: flex-end; margin-left: 0; }\n.header--centered .header-actions { width: 100%; margin-left: 0; flex-direction: column; justify-content: center; }\n.header--centered .header-search { justify-content: center; width: 100%; }\n/* A centred header centres all it holds: every line of the menu, the search and the colour switch.\n   The menu took the right edge from the rule above, the switch the edge its theme gave the row (FT-34). */\n.site-header.header--centered .header-actions { align-items: center; justify-content: center; justify-items: center; }\n.site-header.header--centered .header-actions .nav { justify-content: center; }\n/* In a centred header the logo and the text beside it are words of a centred line. As a row the text took all the\n   width beside the logo once a line of it wrapped, and logo and text together stood left of the middle. Text that\n   does not fit beside the logo now goes below it, and every line stands in the middle (FT-55). */\n.site-header.header--centered .brand { display: block; text-align: center; }\n.site-header.header--centered .brand-logo { display: inline-block; vertical-align: middle; }\n.site-header.header--centered .brand-text { display: inline-grid; justify-items: center; vertical-align: middle; }\n/* The room between logo and text, half of it on either side so that a line of its own stays in the middle. */\n.site-header.header--centered .brand-logo:where(:not(:only-child)), .site-header.header--centered .brand-text:where(.brand-logo + *) { margin-inline: .375rem; }\n.brand { flex-shrink: 1; min-width: 0; max-width: 100%; }\n/* Beside a long menu the title keeps the width of its longest word: it broke inside the word, letter by letter (FT-19).\n   The word gets what is left beside the logo (its shape is known from the file: --brand-logo-ratio) and the least\n   a menu needs; a longer word breaks as before, so nothing\n   gets wider than the screen. Only where the menu stands beside the title; on narrower screens the old rule stays. */\n@media (min-width: 821px) {\n  .brand, .brand-text { min-width: min-content; }\n  .brand-title { --brand-room: calc(min(100vw - 7rem, var(--page-width)) - 16rem); --brand-logo-room: calc(min(240px, 3.8rem * var(--brand-logo-ratio, 4)) + 1rem); overflow-wrap: break-word; word-break: normal; max-width: var(--brand-room); }\n  .header--centered .brand-title { --brand-room: min(100vw - 7rem, var(--page-width)); }\n  :where(.brand:has(.brand-logo)) .brand-title { max-width: calc(var(--brand-room) - var(--brand-logo-room)); }\n}\n.search-bar { border-bottom: 1px solid color-mix(in srgb, var(--line) 62%, transparent); }\n.search-bar .wrap { padding: .55rem 0; }\n.search-bar .header-search { width: 100%; }\n.search-bar .header-search input[type="search"] { flex: 1 1 auto; width: auto; }\n.header-search input[type="search"] { width: clamp(7rem, 10.5vw, 10rem); min-width: 0; padding: .4rem .65rem; border: 1px solid var(--line); border-radius: var(--radius, 8px); background: var(--panel); color: var(--text); font: inherit; font-size: .92rem; }\n.header-search button { white-space: nowrap; padding: .4rem .75rem; border: 1px solid var(--accent); background: var(--accent); color: var(--accent-ink); border-radius: var(--radius, 8px); font: inherit; font-size: .92rem; font-weight: 650; cursor: pointer; }\n.header-search input[type="search"]:focus { outline: 2px solid var(--accent); outline-offset: 1px; }\n@media (max-width: 1120px) {\n  .header-inner { flex-wrap: wrap; }\n  .site-header:not(.header--centered) .header-actions { flex: 1 0 100%; width: 100%; margin-left: 0; justify-content: flex-end; }\n}\n@media (max-width: 820px) {\n  .site-header:not(.header--centered) .header-actions { align-items: stretch; flex-direction: column; }\n  .header-actions .nav { justify-content: flex-start; }\n  .header-search { width: 100%; }\n  .header-search input[type="search"] { flex: 1 1 auto; width: auto; }\n}\n.back-to-top {\n  position: fixed;\n  right: clamp(.75rem, 2.4vw, 1.5rem);\n  bottom: clamp(.75rem, 2.4vw, 1.5rem);\n  z-index: 120;\n  display: inline-flex;\n  align-items: center;\n  gap: .42rem;\n  max-width: calc(100vw - 1.5rem);\n  padding: .62rem .82rem;\n  border: 1px solid var(--accent);\n  border-radius: 999px;\n  background: var(--accent);\n  color: var(--accent-ink);\n  box-shadow: 0 10px 28px rgba(0,0,0,.2);\n  font: inherit;\n  font-weight: 750;\n  line-height: 1;\n  cursor: pointer;\n}\n.back-to-top[hidden] { display: none !important; }\n.back-to-top:hover { filter: brightness(.96); }\n.back-to-top:focus-visible { outline: 3px solid var(--text); outline-offset: 3px; }\n.back-to-top__icon { font-size: 1.15em; line-height: 1; }\n@media (max-width: 480px) {\n  .back-to-top { width: 2.8rem; height: 2.8rem; justify-content: center; padding: 0; }\n  .back-to-top__label { position: absolute; width: 1px; height: 1px; padding: 0; margin: -1px; overflow: hidden; clip: rect(0,0,0,0); white-space: nowrap; border: 0; }\n}\n@media print { .back-to-top { display: none !important; } }\n.search-form { margin-bottom: .5rem; }\n.search-label { display: block; margin-bottom: .4rem; color: var(--muted); font-size: .92rem; }\n.search-row { display: flex; gap: .6rem; flex-wrap: wrap; }\n.search-row input[type="search"] { flex: 1 1 16rem; min-width: 0; padding: .62rem .8rem; border: 1px solid var(--line); border-radius: var(--radius, 8px); background: var(--panel); color: var(--text); font: inherit; }\n.search-row input[type="search"]:focus { outline: 2px solid var(--accent); outline-offset: 1px; }\n.search-row button { padding: .62rem 1.1rem; border: 1px solid var(--accent); background: var(--accent); color: var(--accent-ink); border-radius: var(--radius, 8px); font: inherit; font-weight: 650; cursor: pointer; }\n.search-status { color: var(--muted); margin: .5rem 0 1rem; }\n.search-more { display: block; margin: 1.2rem auto 0; padding: .55rem 1.1rem; border: 1px solid var(--accent); border-radius: var(--radius, 8px); background: transparent; color: var(--text); font: inherit; font-weight: 650; cursor: pointer; }\n.search-more:focus-visible { outline: 2px solid var(--accent); outline-offset: 2px; }\n.color-toggle { display: inline-flex; align-items: center; justify-content: center; flex: 0 0 auto; box-sizing: border-box; width: 2.75rem; padding: .4rem 0; border: 1px solid var(--line); border-radius: var(--radius, 8px); background: transparent; color: var(--text); font: inherit; font-size: .92rem; line-height: 1.2; cursor: pointer; }\n.color-toggle[hidden] { display: none !important; }\n.site-header.header--centered .color-toggle { align-self: center; }\n.color-toggle[aria-pressed=\"true\"] { border-color: var(--accent); }\n.color-toggle:focus-visible { outline: 2px solid var(--accent); outline-offset: 2px; }\n.color-toggle__icon { display: block; width: 1.26em; height: 1.26em; fill: none; stroke: currentColor; stroke-width: 1.8; stroke-linecap: round; stroke-linejoin: round; }\n.color-toggle[aria-pressed=\"true\"] .color-toggle__icon--moon, .color-toggle:not([aria-pressed=\"true\"]) .color-toggle__icon--sun { display: none; }\n.search-results .search-hit h2 { font-size: 1.15rem; }\n/* A search word in the text under a hit (FI-2): a light tint of the accent and the full text colour; measured in every theme, light and dark, at least 7:1. */\n.search-hit mark { padding: 0 .08em; border-radius: .2em; background: color-mix(in srgb, var(--accent) 22%, transparent); color: var(--text); }\n@media (max-width: 720px) {\n  .wrap, .wrap--full { width: min(100% - 1.15rem, var(--page-width)); }\n  .main { padding-top: 2rem; }\n  .article h1 { letter-spacing: -.04em; }\n  .article table { display: block; overflow-x: auto; white-space: nowrap; }\n}\n' + _compact_share_css(config)

def custom_css(project: Path | str) -> str:
    """Return the user stylesheet, or "" when there is none to read.

    Tolerant like the other state readers so the interface opens even when the
    file is unreadable or holds a broken byte, which shows as a replacement
    character; build_input_validation_errors() is what refuses to publish a site
    from such a file.
    """
    from .config import project_path
    path = project_path(project) / 'static' / 'custom.css'
    if not path.exists():
        return ''
    try:
        return path.read_bytes().decode('utf-8', errors='replace')
    except OSError:
        return ''

_CSS_IDENT_CHARS = frozenset('abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-')
_CSS_HEX_DIGITS = frozenset('0123456789abcdefABCDEF')
_CSS_SPACE = ' \t\n\r\f'
CSS_IMAGE_FUNCTIONS = frozenset({'image-set', '-webkit-image-set'})
# The media types a data: address in a stylesheet may carry: images and fonts.
CSS_SAFE_DATA_TYPES = re.compile('(?:image/(?:png|jpeg|gif|webp|avif|svg\\+xml)|font/(?:woff2?|ttf|otf|sfnt)|application/(?:font-woff2?|x-font-woff|x-font-ttf|x-font-otf|font-sfnt))', re.I)

def _css_escape(css: str, index: int) -> tuple[int, str]:
    """Index after the escape whose backslash is at ``index`` and the character it stands for.

    ``\\72`` with an optional single space after it is ``r``; any other
    character after the backslash stands for itself; a backslash before a
    line break or at the end stands for nothing.
    """
    start = index + 1
    if start >= len(css):
        return (start, '')
    if css[start] in '\n\r\f':
        if css[start] == '\r' and css.startswith('\r\n', start):
            return (start + 2, '')
        return (start + 1, '')
    stop = start
    while stop < len(css) and stop - start < 6 and css[stop] in _CSS_HEX_DIGITS:
        stop += 1
    if stop == start:
        return (start + 1, css[start])
    code = int(css[start:stop], 16)
    if stop < len(css) and css[stop] in _CSS_SPACE:
        stop += 1
    return (stop, chr(code) if 0 < code <= 1114111 else '�')

def css_address_value(address: str) -> str:
    """What an address written in CSS names: its escapes read, ``/images/\\62 ild.png`` is ``/images/bild.png``.

    The check and the media list took the escapes of an address as part of
    the file name: an image that was there counted as missing and as unused
    at once, and a masked ``\\68ttps://`` as a local file (GPR-03).
    """
    text = str(address or '')
    if '\\' not in text:
        return text
    out: list[str] = []
    index = 0
    while index < len(text):
        if text[index] == '\\':
            index, char = _css_escape(text, index)
            out.append(char)
        else:
            out.append(text[index])
            index += 1
    return ''.join(out)

def _css_identifier(css: str, index: int) -> tuple[int, str]:
    """Index after the identifier at ``index`` and its decoded name.

    Read once as a whole: a pattern tried at every character of a long
    identifier ran to its end each time, and a 256 KB custom property made
    the build take 81 seconds (GPA-R4). Escapes count the way the browser
    reads them, so ``u\\72l(`` is ``url(`` (GPA-R3). A run that begins with
    a digit is no identifier: its end comes back with an empty name, so that
    the caller steps over it as a whole; given back its start, 16000 digits
    were read again from every one of them (GPR-01).
    """
    end = index
    name: list[str] = []
    if end < len(css) and css[end] == '-':
        name.append('-')
        end += 1
    while end < len(css):
        char = css[end]
        if char == '\\' and end + 1 < len(css) and css[end + 1] not in '\n\r\f':
            end, decoded = _css_escape(css, end)
            name.append(decoded)
        elif char in _CSS_IDENT_CHARS or ord(char) >= 128:
            name.append(char)
            end += 1
        else:
            break
    body = name[1:] if css[index:index + 1] == '-' else name
    if not body or '0' <= body[0] <= '9':
        return (end, '')
    return (end, ''.join(name))

def _css_string_end(css: str, start: int) -> int:
    """Index after the CSS string opened at ``start``; a newline ends it too."""
    quote = css[start]
    index = start + 1
    while index < len(css):
        char = css[index]
        if char == '\\':
            index += 2
            continue
        if char == quote:
            return index + 1
        if char == '\n':
            return index
        index += 1
    return len(css)

def _css_root_to_relative(address: str, root: str='../') -> str:
    """``/images/a.png`` becomes ``../images/a.png``; ``//host/…`` and the rest stay.

    The slash may be written as an escape: ``\\2f images/a.png`` names the
    host root as well and stayed there (GPR-03). Only that first character
    is replaced; the rest keeps its spelling.
    """
    value = css_address_value(address)
    if not value.startswith('/') or value.startswith('//'):
        return address
    first = _css_escape(address, 0)[0] if address.startswith('\\') else 1
    return root + address[first:]

def css_moved_address(raw: str, moved: Callable[[str], str | None]) -> str:
    """What a stylesheet writes for its address ``raw`` that ``moved`` gives a new place: ``raw`` where it stays.
    Read for its escapes, /images/\\62 ild.png is /images/bild.png and moves as well (NE-09); then each character
    that could read as something else is escaped, so quotes, blanks or brackets in it end nothing."""
    target = moved(css_address_value(raw))
    if target is None or css_address_value(raw) == raw:
        return raw if target is None else target
    return re.sub('[^\\w/.~:%?#&=+@!$,;*-]', lambda char: '\\%x ' % ord(char.group()), target)

def _css_walk(css: str, handle: Callable[[str, str], str]) -> tuple[str, list[tuple[str, str]]]:
    """Walk a stylesheet once; ``handle(kind, address)`` returns what to write for each address.

    An address is the argument of url(), a string inside image-set() or
    -webkit-image-set(), and the string after @import. Text in other strings,
    in comments and in escapes is written as it is; a pattern over the whole
    text changed ``content: "url(/x)"`` too (GP-A02). The build, the media
    list and the publication check read the same addresses from here; each
    had its own pattern before, and image-set() was unknown to two of them
    (GPA-R1, GPA-R2). Returns the rewritten text and every (kind, address).
    """
    css = str(css or '')
    size = len(css)
    out: list[str] = []
    found: list[tuple[str, str]] = []
    functions: list[str] = []
    after_import = False
    index = 0

    def address(kind: str, raw: str) -> str:
        found.append((kind, raw))
        return handle(kind, raw)

    def string(kind: str | None, start: int) -> int:
        """Append the string at ``start``, its content as an address when ``kind`` says so."""
        end = _css_string_end(css, start)
        quote = css[start]
        closed = end - start >= 2 and css[end - 1] == quote
        body = css[start + 1:end - 1] if closed else css[start + 1:end]
        if kind:
            body = address(kind, body)
        out.append(quote + body + (quote if closed else ''))
        return end
    while index < size:
        char = css[index]
        if css.startswith('/*', index):
            close = css.find('*/', index + 2)
            end = size if close < 0 else close + 2
            out.append(css[index:end])
            index = end
            continue
        if char in '"\'':
            kind = '@import' if after_import else ('image-set' if functions and functions[-1] == 'image-set' else None)
            index = string(kind, index)
            after_import = False
            continue
        importing = after_import
        if char not in _CSS_SPACE:
            after_import = False
        if char == '@':
            end, name = _css_identifier(css, index + 1)
            out.append(css[index:end])
            index = end
            after_import = ascii_lower(name) == 'import'
            continue
        end, name = _css_identifier(css, index)
        if end > index:
            if name and end < size and css[end] == '(':
                # CSS compares names in A to Z alone: "-web" + Kelvin sign + "it-image-set" is no function it knows (PF-3b).
                name = ascii_lower(name)
                out.append(css[index:end + 1])
                index = end + 1
                if name == 'url':
                    kind = '@import' if importing else 'url'
                    while index < size and css[index] in _CSS_SPACE:
                        out.append(css[index])
                        index += 1
                    if index < size and css[index] in '"\'':
                        index = string(kind, index)
                    else:
                        end = index
                        while end < size and css[end] != ')':
                            end += 2 if css[end] == '\\' else 1
                        out.append(address(kind, css[index:end]))
                        index = end
                functions.append('image-set' if name in CSS_IMAGE_FUNCTIONS else name)
            else:
                out.append(css[index:end])
                index = end
            continue
        if char == '(':
            functions.append('')
        elif char == ')' and functions:
            functions.pop()
        out.append(char)
        index += 1
    return (''.join(out), found)

def css_addresses(css: str) -> list[tuple[str, str]]:
    """Every (kind, address) a stylesheet loads: ``url``, ``image-set``, ``@import``."""
    return _css_walk(css, lambda _kind, raw: raw)[1]

def relativize_css_root_urls(css: str, root: str='../') -> str:
    """Write ``url(/images/a.png)`` of a stylesheet in assets/ as ``url(../images/a.png)``.

    Pages get the same treatment from relativize_public_html_urls. Left as it
    was, the address led to the host root, so below a website address such as
    https://host/blog the image was missing while the check said ready (A-04).
    Only addresses change, see _css_walk.
    """
    return _css_walk(css, lambda _kind, raw: _css_root_to_relative(raw, root))[0]

def validate_custom_css_text(css: Any, file_name: str='custom.css') -> str:
    """Reject URL schemes that must never be loaded from user CSS.

    Normal local URLs and explicit http(s) references remain inspectable by the
    publication check. Script, data and local-file schemes are rejected both for
    new saves/imports and again at build time for legacy/restored projects.
    """
    from .i18n import _
    text = str(css or '')
    if '\x00' in text:
        raise ValueError(_('{file} contains an invalid null character.').format(file=file_name))
    normalized = css_address_value(re.sub('/\\*.*?\\*/', '', text, flags=re.S))
    for found in re.finditer('(url\\s*\\(\\s*[\'\\"]?|@import\\s+(?:url\\s*\\(\\s*)?[\'\\"]?)(javascript|data|file|vbscript)\\s*:([^,;)\'\\"\\s]*)', normalized, flags=re.I):
        # An image or a font written into the stylesheet as data: is loaded
        # as an image or a font: an SVG there runs no script. Everything else,
        # and anything after @import, stays refused.
        if found.group(2).lower() == 'data' and not found.group(1).lower().startswith('@import') and CSS_SAFE_DATA_TYPES.fullmatch(found.group(3)):
            continue
        raise ValueError(_('{file} must not use javascript: or file: URLs; data: is allowed only for images and fonts.').format(file=file_name))
    # The same reader as the build: it also finds the strings in image-set()
    # and -webkit-image-set(), which the pattern above never saw (HT-01). An
    # address is read like a browser reads it: escapes decoded, tabs and line
    # breaks dropped, leading spaces and control characters ignored.
    for kind, raw in css_addresses(text):
        value = re.sub('^[\\x00-\\x20]+', '', re.sub('[\\t\\n\\r]', '', css_address_value(raw)))
        scheme = re.match('([a-zA-Z][a-zA-Z0-9+.-]*):', value)
        if not scheme or scheme.group(1).lower() not in {'javascript', 'vbscript', 'file', 'data'}:
            continue
        media = re.match('data:([^,;]*)', value, flags=re.I)
        if kind != '@import' and media and CSS_SAFE_DATA_TYPES.fullmatch(media.group(1).strip()):
            continue
        raise ValueError(_('{file} must not use javascript: or file: URLs; data: is allowed only for images and fonts.').format(file=file_name))
    return text
