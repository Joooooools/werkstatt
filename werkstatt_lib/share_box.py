# SPDX-License-Identifier: AGPL-3.0-only
# Werkstatt – © 2026 Jools – https://kjojo.de
# GNU AGPL v3 with additional terms under section 7, see LICENSE
"""The compact Fediverse share box (FK-1).

One line under the post - "Did you like this post?" - with two buttons: one
opens the field for the instance, the other copies the link at once. It is a
choice beside the detailed box, which stays exactly as it was: its markup, its
script and the stylesheet of a website that keeps it do not change by a byte.

Everything in it works only with JavaScript, so without it the box stays
hidden; the script shows it. The stylesheet below is written only for a
website that chose the compact box, after the theme, so that each theme gives
it its own colours, fonts and corners.
"""
from __future__ import annotations

import html
from typing import Any

# Three dots joined by two lines: the common sign for sharing, drawn in the
# colour of the button's text.
_SHARE_ICON = ('<svg class="fedi-share__icon" aria-hidden="true" focusable="false" width="16" height="16" viewBox="0 0 24 24">'
               '<g fill="currentColor"><circle cx="18" cy="5" r="3"/><circle cx="6" cy="12" r="3"/><circle cx="18" cy="19" r="3"/></g>'
               '<path d="M8.6 13.4l6.8 4.1M15.4 6.5l-6.8 4.1" stroke="currentColor" stroke-width="2" fill="none"/></svg>')

COMPACT_SHARE_CSS = '''
/* The compact Fediverse share box (FK-1): one line with two buttons; the field for the instance opens on demand. Written only when chosen. */
.fedi-share--compact[hidden], .fedi-share__panel[hidden], .fedi-share__fallback[hidden] { display: none !important; }
section.fedi-share.fedi-share--compact.fedi-share--compact { width: min(100%, var(--article-width, 44rem)); max-width: none; box-sizing: border-box; margin: calc(var(--section-gap, 2.25rem) * 1.05) auto 0; padding: 1.1rem 0 0; border: 0; border-top: 1px dashed var(--line); border-radius: 0; background: none; box-shadow: none; text-align: left; overflow: visible; }
.fedi-share__row { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: .8rem 1.2rem; }
.fedi-share__intro { min-width: 0; }
.fedi-share__heading { margin: 0 !important; padding: 0 !important; border: 0 !important; font-size: 1.05rem !important; line-height: calc(1.2em + 3px); }
.fedi-share__heading::before, .fedi-share__heading::after { content: none !important; }
.fedi-share__lead { margin: .15rem 0 0 !important; color: var(--muted); font-family: var(--font-mono); font-size: .82rem; }
.fedi-share__actions { display: flex; flex-wrap: wrap; gap: .6rem; }
.fedi-share__button { display: inline-flex; align-items: center; justify-content: center; gap: .45rem; min-height: 2.5rem; box-sizing: border-box; padding: .5rem 1rem; border: 1px solid var(--accent); border-radius: var(--radius, 0); font: inherit; font-size: .9rem; font-weight: 700; line-height: 1.2; cursor: pointer; }
.fedi-share__button--primary { background: var(--accent); color: var(--accent-ink); }
.fedi-share__button--secondary { background: transparent; color: var(--text); border-color: var(--line); }
.fedi-share__button:hover { filter: brightness(.96); }
.fedi-share__button:disabled { opacity: .65; cursor: wait; }
.fedi-share__button:focus-visible { outline: 2px solid var(--text); outline-offset: 2px; }
.fedi-share__toggle[aria-expanded="true"] { box-shadow: 0 0 0 3px var(--bg), 0 0 0 5px var(--accent); }
.fedi-share__icon { flex: 0 0 auto; }
.fedi-share__panel { margin-top: .9rem; padding: .9rem 1rem; border: 1px solid var(--line); border-radius: var(--radius, 0); background: color-mix(in srgb, var(--accent) 6%, var(--panel)); }
.fedi-share__label { display: block; margin: 0 0 .55rem !important; font-weight: 700; font-size: .92rem; }
.fedi-share__field { display: grid; grid-template-columns: minmax(0, 1fr) auto; gap: .6rem; }
.fedi-share__field input, .fedi-share__fallback input { min-width: 0; width: 100%; box-sizing: border-box; padding: .55rem .7rem; border: 1px solid var(--control-line, var(--line)); border-radius: var(--radius, 0); background: var(--bg); color: var(--text); font: inherit; font-size: .92rem; }
.fedi-share__field input::placeholder { color: var(--muted); opacity: 1; }
.fedi-share__field input:focus, .fedi-share__fallback input:focus { outline: 2px solid var(--accent); outline-offset: 1px; }
.fedi-share__note { margin: .6rem 0 0 !important; color: var(--muted); font-size: .75rem; line-height: 1.45; }
.fedi-share__fallback { margin-top: .9rem; }
.fedi-share--compact .fedi-share__status { margin: .6rem 0 0; }
@media (max-width: 600px) {
  .fedi-share__actions { width: 100%; }
  .fedi-share__actions .fedi-share__button { flex: 1 1 auto; }
  .fedi-share__field { grid-template-columns: 1fr; }
}
@media (max-width: 440px) {
  .fedi-share__actions { flex-direction: column; }
}
'''

# Two additions to the script of the detailed box, which stays as it is:
# the compact box shows itself and opens and closes its field, and a link
# that cannot be copied is shown to be copied by hand.
_JS_BOX_FOUND = '    if(!form || !instance || !go || !copy || !link || !status) return;\n'
_JS_COMPACT_OPEN = (
    "    var toggle = box.querySelector('.fedi-share__toggle');\n"
    "    var panel = box.querySelector('.fedi-share__panel');\n"
    "    if(toggle && panel){\n"
    "      box.hidden = false;\n"
    "      var setOpen = function(open){ panel.hidden = !open; toggle.setAttribute('aria-expanded', open ? 'true' : 'false'); };\n"
    "      toggle.addEventListener('click', function(){ var open = panel.hidden; setOpen(open); if(open) instance.focus(); });\n"
    "      box.addEventListener('keydown', function(ev){ if(ev.key === 'Escape' && !panel.hidden){ setOpen(false); toggle.focus(); } });\n"
    "    }\n")
_JS_COPY_FAILED = '        message(box.dataset.copyError, true);\n        link.focus();\n'
_JS_COMPACT_FALLBACK = "        var fallback = box.querySelector('.fedi-share__fallback');\n        if(fallback) fallback.hidden = false;\n"


def compact_share_js(script: str) -> str:
    """The script of the share box with the two additions of the compact one."""
    if script.count(_JS_BOX_FOUND) != 1 or script.count(_JS_COPY_FAILED) != 1:
        raise RuntimeError('fediverse share script changed; compact additions do not fit')
    script = script.replace(_JS_BOX_FOUND, _JS_BOX_FOUND + _JS_COMPACT_OPEN)
    return script.replace(_JS_COPY_FAILED, _JS_COPY_FAILED.replace('        link.focus();\n', _JS_COMPACT_FALLBACK + '        link.focus();\n'))


def is_compact(config: dict[str, Any]) -> bool:
    return str(config.get('fediverse_share_style') or '') == 'compact'


def compact_share_html(config: dict[str, Any], title: str, url: str) -> str:
    """The compact box; title and url come escaped for an attribute."""
    from .i18n import pt
    t = lambda text: html.escape(pt(config, text), quote=True)
    return f'''\n    <section class="fedi-share fedi-share--compact" data-fedi-share data-title="{title}" data-url="{url}" aria-labelledby="fedi-share-heading" hidden
      data-empty-error="{t('Please enter the domain of your instance.')}"
      data-invalid-error="{t('Enter a valid public instance domain without a path.')}"
      data-popup-error="{t('The sharing window could not be opened. Allow pop-ups for this site and try again.')}"
      data-copy-error="{t('The URL could not be copied. Select and copy it manually.')}"
      data-copied-label="{t('Copied!')}">
      <div class="fedi-share__row">
        <div class="fedi-share__intro">
          <h2 class="fedi-share__heading" id="fedi-share-heading">{t('Did you like this post?')}</h2>
          <p class="fedi-share__lead">{t('Share it on your instance.')}</p>
        </div>
        <div class="fedi-share__actions">
          <button class="fedi-share__button fedi-share__button--primary fedi-share__toggle" type="button" aria-expanded="false" aria-controls="fedi-share-panel">{_SHARE_ICON}<span>{t('Share in the Fediverse')}</span></button>
          <button class="fedi-share__button fedi-share__button--secondary fedi-share__copy" type="button">{t('Copy link')}</button>
        </div>
      </div>
      <div class="fedi-share__panel" id="fedi-share-panel" hidden>
        <form class="fedi-share__form" novalidate>
          <label class="fedi-share__label" for="fedi-share-instance">{t('Enter the domain of your instance to share this article.')}</label>
          <div class="fedi-share__field">
            <input class="fedi-share__instance" id="fedi-share-instance" type="text" inputmode="url" autocomplete="url" autocapitalize="none" spellcheck="false"
              placeholder="{t('e.g. mastodon.social or lemmy.world')}">
            <button class="fedi-share__button fedi-share__button--primary fedi-share__go" type="submit">{t('Go!')}</button>
          </div>
        </form>
        <p class="fedi-share__note"><strong>{t('Privacy:')}</strong> {t('No third-party scripts and no tracking. During detection, your browser connects directly to the Fediverse instance you entered.')}</p>
      </div>
      <div class="fedi-share__fallback" hidden>
        <input class="fedi-share__link" type="url" readonly aria-label="{t('Article URL')}" value="{url}">
      </div>
      <p class="fedi-share__status" role="status" aria-live="polite"></p>
    </section>
    '''
