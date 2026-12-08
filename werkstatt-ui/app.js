/* SPDX-License-Identifier: AGPL-3.0-only
 * Werkstatt – © 2026 Jools – https://kjojo.de
 * GNU AGPL v3 with additional terms under section 7, see LICENSE */
const $ = (sel) => document.querySelector(sel);
const $$ = (sel) => Array.from(document.querySelectorAll(sel));
const THEME_ORDER = ['werkstatt', 'journal', 'notizbuch', 'atelier', 'klar', 'terminal', 'plakat', 'rohbau', 'hypertext', 'zine', 'katalog'];
const THEME_FALLBACK = {
  id: 'werkstatt',
  name: {de: 'Werkstatt', en: 'Werkstatt'},
  description: {de: 'light, warm, like the Werkstatt interface', en: 'bright, warm, close to the Werkstatt interface'},
  palette: {
    light: {bg:'#fbf7f1', panel:'#fffaf5', text:'#312837', muted:'#706775', line:'#e3d4ca', code:'#f0e7df', accent:'#5b3f59'},
    dark: {bg:'#18131a', panel:'#211a23', text:'#f9f1ea', muted:'#cdbfc9', line:'#493d49', code:'#130f15', accent:'#d7b6d1'}
  },
  always_dark: false,
  auto_follows_system: true,
  preview_style: 'system',
  source: 'bundled'
};
function labelLang() {
  return (window.WerkstattI18n && window.WerkstattI18n.getLang && window.WerkstattI18n.getLang()) || 'en';
}
function localizedValue(value, fallback = '') {
  if (value && typeof value === 'object') {
    const lang = labelLang();
    return value[lang] || value.en || value.de || fallback;
  }
  return value || fallback;
}
function themeInfo(name) {
  const catalog = Array.isArray(state.themeCatalog) ? state.themeCatalog : [];
  return catalog.find(item => item && item.id === name) || {...THEME_FALLBACK, id: name || 'werkstatt', name: {de: name || 'Werkstatt', en: name || 'Werkstatt'}, description: {de: '', en: ''}};
}
function themeLabel(name) { return localizedValue(themeInfo(name).name, name); }
function themeDescription(name) { return localizedValue(themeInfo(name).description, ''); }


const state = { themeCatalog: [], posts: [], pages: [], tags: [], categories: [], media: [], trash: [], site: {}, themes: [], structure: [], currentSlug: null, originalSlug: null, editorRevision: '', currentType: 'post', dirty: false, contentDirty: false, settingsDirty: false, version: '', about: {}, startup: {}, selectedMediaUrl: null, mediaView: 'grid', currentPanel: 'posts', overviewPage: {posts: 1, pages: 1}, overviewSearch: {posts: '', pages: ''}, overviewStatus: {posts: 'all', pages: 'all'}, overviewCategory: {posts: 'all', pages: 'all'}, overviewTag: {posts: 'all', pages: 'all'}, overviewPerPage: 10, overviewSort: {posts:{key:'date', dir:'desc'}, pages:{key:'title', dir:'asc'}}, overviewSelection: {posts: [], pages: []}, trashSelection: [], taxonomySelection: {categories: [], tags: []}, taxonomyView: 'categories', taxonomySearch: '', taxonomySort: {key:'name', dir:'asc'}, safety: {backups: [], exports: [], reports: []}, safetySearch: {backups: '', exports: '', reports: ''}, safetyFilter: {backups: 'all', exports: 'all', reports: 'all'}, reportDetail: null, reportDetailSearch: '', projectCheck: null, stabilityCheck: null, fullRunCheck: null, importPreview: null, importKind: 'posts', importConflictPage: 1, importConflictStrategy: 'skip', importConflictManual: {}, importProjectOptions: {settings:false, structure:false, menus_widgets:false, custom_css:false}, importResult: null, importProgress: null, importProgressTimer: null, operationProgress: null, operationProgressTimer: null, operationProgressShowTimer: null, operationProgressSequence: 0, importDetailPage: {items: 1, media: 1, ignored: 1, ignoredTypes: 1, missingMedia: 1}, importDetailSearch: '', importDetailFilter: 'all', safetyPage: {backups: 1, exports: 1, reports: 1}, safetyPerPage: 8, trashSearch: '', trashType: 'all', trashSort: {key:'deleted_at', dir:'desc'}, lastAutoSlug: '', lastAutoPageMenuLabel: '', editorPreviewVisible: false, editorDetailsExpanded: false, previewBeforeZen: false, previewTimer: null, editorEntry: 0, previewRequest: 0, previewAnswer: 0, previewPendingScroll: null, previewFocusCarry: null, saveQueue: Promise.resolve(), savesPending: 0, settingsQueue: Promise.resolve(), settingsSavesPending: 0, buildInFlight: false, bulkContentInFlight: false, projectVersion: 0 };

const el = {
  stateText: $('#stateText'), versionBadge: $('#versionBadge'), saveBtn: $('#saveBtn'), editorDetailsBtn: $('#editorDetailsBtn'), editorDetailsPanel: $('#editorDetailsPanel'), previewBtn: $('#previewBtn'), statusHelp: $('#statusHelp'), buildBtn: $('#buildBtn'), openSiteBtn: $('#openSiteBtn'), openFolderBtn: $('#openFolderBtn'), zenBtn: $('#zenBtn'), quitBtn: $('#quitBtn'),
  postsTab: $('#postsTab'), pagesTab: $('#pagesTab'), structureTab: $('#structureTab'), designTab: $('#designTab'), tagsTab: $('#tagsTab'), menuTab: $('#menuTab'), widgetsTab: $('#widgetsTab'), mediaTab: $('#mediaTab'), importTab: $('#importTab'), safetyTab: $('#safetyTab'), trashTab: $('#trashTab'), resetTab: $('#resetTab'), helpTab: $('#helpTab'), aboutTab: $('#aboutTab'),
  postsPanel: $('#postsPanel'), pagesPanel: $('#pagesPanel'), structurePanel: $('#structurePanel'), designPanel: $('#designPanel'), tagsPanel: $('#tagsPanel'), menuPanel: $('#menuPanel'), widgetsPanel: $('#widgetsPanel'), mediaPanel: $('#mediaPanel'), importPanel: $('#importPanel'), safetyPanel: $('#safetyPanel'), trashPanel: $('#trashPanel'), resetPanel: $('#resetPanel'), helpPanel: $('#helpPanel'), aboutPanel: $('#aboutPanel'),
  sidebar: $('.sidebar'), browserPane: $('#browserPane'), workspacePane: $('#workspacePane'), editorPane: $('.editor-pane'), previewPane: $('.preview-pane'),
  postSearch: $('#postSearch'), postList: $('#postList'), pageList: $('#pageList'), newPageBtn: $('#newPageBtn'), refreshMediaBtn: $('#refreshMediaBtn'), mediaWorkspace: $('#mediaWorkspace'), mediaGrid: $('#mediaGrid'), mediaDetail: $('#mediaDetail'), mediaSearch: $('#mediaSearch'), mediaFilter: $('#mediaFilter'), mediaSort: $('#mediaSort'), mediaViewGrid: $('#mediaViewGrid'), mediaViewList: $('#mediaViewList'), mediaUploadImageBtn: $('#mediaUploadImageBtn'), mediaUploadFileBtn: $('#mediaUploadFileBtn'), mediaUploadImageBtn2: $('#mediaUploadImageBtn2'), mediaUploadFileBtn2: $('#mediaUploadFileBtn2'), deleteUnusedMediaBtn: $('#deleteUnusedMediaBtn'), deleteUnusedMediaBtn2: $('#deleteUnusedMediaBtn2'), mediaImageInput: $('#mediaImageInput'), mediaFileInput: $('#mediaFileInput'),
  editorTypeLabel: $('#editorTypeLabel'), title: $('#title'), slug: $('#slug'), date: $('#date'), modified: $('#modified'), modifiedDisplay: $('#modifiedDisplay'), status: $('#status'), category: $('#category'), tags: $('#tags'), summary: $('#summary'), featuredImage: $('#featuredImage'), featuredImageCaption: $('#featuredImageCaption'), postImage: $('#postImage'), postImageAlt: $('#postImageAlt'), postSortOrder: $('#postSortOrder'), homePageSelect: $('#homePageSelect'),
  seoTitle: $('#seoTitle'), postMetaDescription: $('#postMetaDescription'), canonical: $('#canonical'), robots: $('#robots'), googlebotRobots: $('#googlebotRobots'), googlebotNewsRobots: $('#googlebotNewsRobots'), bingRobots: $('#bingRobots'), pageMenuLabel: $('#pageMenuLabel'), pageSortOrder: $('#pageSortOrder'), pageShowInMenu: $('#pageShowInMenu'), seoDetailsSummary: $('#seoDetailsSummary'),
  body: $('#body'), previewFrame: $('#previewFrame'), imageInput: $('#imageInput'), downloadInput: $('#downloadInput'), featuredImageInput: $('#featuredImageInput'), postImageInput: $('#postImageInput'), socialImageInput: $('#socialImageInput'), featuredImageBtn: $('#featuredImageBtn'), postImageBtn: $('#postImageBtn'), socialImageBtn: $('#socialImageBtn'), toast: $('#toast'), operationProgress: $('#operationProgress'), operationProgressTitle: $('#operationProgressTitle'), operationProgressValue: $('#operationProgressValue'), operationProgressBar: $('#operationProgressBar'), operationProgressFill: $('#operationProgressFill'), operationProgressMessage: $('#operationProgressMessage'), operationProgressDetail: $('#operationProgressDetail'), operationProgressMeta: $('#operationProgressMeta'),
  studioLanguage: $('#studioLanguage'), langSetup: $('#langSetup'), setupLanguageStep: $('#setupLanguageStep'), setupProjectStep: $('#setupProjectStep'), setupBackBtn: $('#setupBackBtn'), setupCreateBtn: $('#setupCreateBtn'), setupProjectTitle: $('#setupProjectTitle'), setupProjectIntro: $('#setupProjectIntro'), setupEmptyTitle: $('#setupEmptyTitle'), setupEmptyText: $('#setupEmptyText'), setupSampleTitle: $('#setupSampleTitle'), setupSampleText: $('#setupSampleText'), setupProjectNote: $('#setupProjectNote'), studioMode: $('#studioMode'), zenWidth: $('#zenWidth'), zenFontSize: $('#zenFontSize'), siteTitle: $('#siteTitle'), siteSubtitle: $('#siteSubtitle'), showSubtitle: $('#showSubtitle'), siteAuthor: $('#siteAuthor'), siteBaseUrl: $('#siteBaseUrl'), siteLanguage: $('#siteLanguage'),
  introEnabled: $('#introEnabled'), introTitle: $('#introTitle'), introText: $('#introText'), metaDescription: $('#metaDescription'), metaDescriptionCount: $('#metaDescriptionCount'), socialImage: $('#socialImage'), socialImageAlt: $('#socialImageAlt'), siteFavicon: $('#siteFavicon'), siteFaviconBtn: $('#siteFaviconBtn'), siteFaviconInput: $('#siteFaviconInput'), siteLogo: $('#siteLogo'), siteLogoBtn: $('#siteLogoBtn'), siteLogoInput: $('#siteLogoInput'), headerBranding: $('#headerBranding'), indexRobots: $('#indexRobots'), indexGooglebotRobots: $('#indexGooglebotRobots'), indexGooglebotNewsRobots: $('#indexGooglebotNewsRobots'), indexBingRobots: $('#indexBingRobots'), rssEnabled: $('#rssEnabled'),
  siteTheme: $('#siteTheme'), themePreviewCards: $('#themePreviewCards'), designLivePreview: $('#designLivePreview'), designOpenPreviewBtn: $('#designOpenPreviewBtn'), customAccent: $('#customAccent'), siteAccent: $('#siteAccent'), titleMark: $('#titleMark'), customPalette: $('#customPalette'), backgroundColor: $('#backgroundColor'), panelColor: $('#panelColor'), textColor: $('#textColor'), lineColor: $('#lineColor'), codeBackgroundColor: $('#codeBackgroundColor'), siteWidth: $('#siteWidth'), siteColorMode: $('#siteColorMode'), siteLayout: $('#siteLayout'), siteListLayout: $('#siteListLayout'), postTitleSize: $('#postTitleSize'), typographyStyle: $('#typographyStyle'), contentDensity: $('#contentDensity'), blockStyle: $('#blockStyle'), cornerStyle: $('#cornerStyle'), shadowStyle: $('#shadowStyle'), designContrastNote: $('#designContrastNote'), headerStyle: $('#headerStyle'), imageLightbox: $('#imageLightbox'), showFeaturedImagePost: $('#showFeaturedImagePost'), showFeaturedImageList: $('#showFeaturedImageList'), showPostSummaryDetail: $('#showPostSummaryDetail'), fediverseShareEnabled: $('#fediverseShareEnabled'), backToTopEnabled: $('#backToTopEnabled'), showPageSummaryDetail: $('#showPageSummaryDetail'),
  showDate: $('#showDate'), showDateTime: $('#showDateTime'), showTags: $('#showTags'), showCategory: $('#showCategory'), showReadingTime: $('#showReadingTime'), showAuthorPublic: $('#showAuthorPublic'), showModifiedDate: $('#showModifiedDate'), showModifiedTime: $('#showModifiedTime'), showPageDate: $('#showPageDate'), showPageDateTime: $('#showPageDateTime'), showPageModifiedDate: $('#showPageModifiedDate'), showPageModifiedTime: $('#showPageModifiedTime'), showStatus: $('#showStatus'), readingWpm: $('#readingWpm'),
  paginationEnabled: $('#paginationEnabled'), postsPerPage: $('#postsPerPage'), sidebarEnabled: $('#sidebarEnabled'), sidebarPosition: $('#sidebarPosition'), sidebarMobile: $('#sidebarMobile'),
  customHeadHtml: $('#customHeadHtml'), customBodyHtml: $('#customBodyHtml'), footerText: $('#footerText'), footerAlign: $('#footerAlign'), showLastUpdated: $('#showLastUpdated'), lastUpdatedPosition: $('#lastUpdatedPosition'), lastUpdatedText: $('#lastUpdatedText'), customCss: $('#customCss'), saveSiteBtn: $('#saveSiteBtn'),
  newTagName: $('#newTagName'), addTagBtn: $('#addTagBtn'), tagList: $('#tagList'), menuList: $('#menuList'), addMenuBtn: $('#addMenuBtn'), footerMenuEnabled: $('#footerMenuEnabled'), footerMenuList: $('#footerMenuList'), addFooterMenuBtn: $('#addFooterMenuBtn'), widgetMenuList: $('#widgetMenuList'), addWidgetMenuBtn: $('#addWidgetMenuBtn'), saveMenuBtn: $('#saveMenuBtn'), widgetList: $('#widgetList'), addWidgetBtn: $('#addWidgetBtn'), saveWidgetsBtn: $('#saveWidgetsBtn'),
  postMetaDescriptionCount: $('#postMetaDescriptionCount'),
  postUrlMode: $('#postUrlMode'), postSectionSlug: $('#postSectionSlug'), postSectionTitle: $('#postSectionTitle'), postSectionDescription: $('#postSectionDescription'), postIndexEnabled: $('#postIndexEnabled'), categoryEnabled: $('#categoryEnabled'), categorySlug: $('#categorySlug'), categoryFallback: $('#categoryFallback'), tagsEnabled: $('#tagsEnabled'), tagsSlug: $('#tagsSlug'), archiveEnabled: $('#archiveEnabled'), archiveSlug: $('#archiveSlug'), searchEnabled: $('#searchEnabled'), searchSlug: $('#searchSlug'), searchHeaderPosition: $('#searchHeaderPosition'), structurePreview: $('#structurePreview'), saveStructureBtn: $('#saveStructureBtn'),
  emojiPanel: $('#emojiPanel'), emojiGrid: $('#emojiGrid'), emojiSearch: $('#emojiSearch'), emojiClose: $('#emojiClose'), modal: $('#modal'), modalTitle: $('#modalTitle'), modalText: $('#modalText'), modalFields: $('#modalFields'), modalCancel: $('#modalCancel'), modalOk: $('#modalOk')
};

// The key of this session (W-01). The start address hands it over in its
// fragment, which the browser sends to no server. It is kept for this address
// only and travels in a header: every port of 127.0.0.1 receives the cookies of
// that address, so a cookie reached any other service the browser visited there.
const SESSION_KEY_HEADER = 'X-Werkstatt-Key';
const sessionKey = (() => {
  const handed = /^#werkstatt-key=([A-Za-z0-9_-]+)$/.exec(window.location.hash || '');
  if (handed) {
    try { window.localStorage.setItem('werkstatt-key', handed[1]); } catch (_) { /* storage blocked: the key lives in this page only */ }
    window.history.replaceState(null, '', window.location.pathname + window.location.search);
    return handed[1];
  }
  try { return window.localStorage.getItem('werkstatt-key') || ''; } catch (_) { return ''; }
})();

async function api(path, options = {}) {
  // An answer to a request sent before a restore, reset or import describes the
  // project from before. Drawn or saved, it would bring that project back over
  // the replaced one, so it is never handed on (N01-R4).
  const version = state.projectVersion;
  const isBinary = options.body instanceof ArrayBuffer;
  const res = await fetch(path, { headers: {'Content-Type': isBinary ? 'application/octet-stream' : 'application/json', [SESSION_KEY_HEADER]: sessionKey}, ...options });
  const type = res.headers.get('Content-Type') || '';
  const data = type.includes('application/json') ? await res.json() : await res.text();
  if (version !== state.projectVersion) throw new Error('The project was replaced meanwhile, so this result is no longer applied.');
  if (!res.ok || data.ok === false) throw new Error(data.error || res.statusText || 'Unknown error');
  if (data?.reserved_paths) state.reserved_paths = data.reserved_paths;
  return data;
}

function tr(message) {
  const text = String(message ?? '');
  return (window.WerkstattI18n && window.WerkstattI18n.t) ? window.WerkstattI18n.t(text) : text;
}
function trf(template, params) {
  if (window.WerkstattI18n && window.WerkstattI18n.tf) return window.WerkstattI18n.tf(template, params);
  var text = String(template || '');
  if (!params) return text;
  return text.replace(/\{(\w+)\}/g, (match, key) => Object.prototype.hasOwnProperty.call(params, key) ? String(params[key]) : match);
}
function robotsEditor(scope) {
  return document.querySelector(`[data-robots-editor="${scope}"]`);
}
function robotsField(root, name) {
  return root?.querySelector(`[data-robots-field="${name}"]`) || null;
}
function parseRobotsUiValue(value) {
  const result = {
    index: 'index', follow: 'follow', snippetMode: 'default', maxSnippet: '120',
    imagePreview: 'default', videoMode: 'default', maxVideo: '15', imageIndex: true,
    translate: true, indexifembedded: false, unavailableAfter: '', legacyBing: ''
  };
  // Only the rule names are matched case-insensitively; the expiration date
  // keeps its letters, the server accepts only an upper-case T and Z.
  const raw = String(value || 'index,follow').trim();
  if (raw.toLowerCase() === 'inherit') return result;
  for (const partRaw of raw.split(',')) {
    const original = partRaw.trim();
    const part = original.toLowerCase();
    if (!part || part === 'all') continue;
    if (part === 'none') { result.index = 'noindex'; result.follow = 'nofollow'; continue; }
    if (part === 'index' || part === 'noindex') { result.index = part; continue; }
    if (part === 'follow' || part === 'nofollow') { result.follow = part; continue; }
    if (part === 'nosnippet') { result.snippetMode = 'none'; continue; }
    if (part.startsWith('max-snippet:')) {
      const number = part.split(':', 2)[1].trim();
      if (number === '0') result.snippetMode = 'none';
      else if (number === '-1') result.snippetMode = 'unlimited';
      else { result.snippetMode = 'max'; result.maxSnippet = number || '120'; }
      continue;
    }
    if (part.startsWith('max-image-preview:')) {
      const setting = part.split(':', 2)[1].trim();
      if (['none','standard','large'].includes(setting)) result.imagePreview = setting;
      continue;
    }
    if (part.startsWith('max-video-preview:')) {
      const number = part.split(':', 2)[1].trim();
      if (number === '0') result.videoMode = 'none';
      else if (number === '-1') result.videoMode = 'unlimited';
      else { result.videoMode = 'max'; result.maxVideo = number || '15'; }
      continue;
    }
    if (part === 'noimageindex') { result.imageIndex = false; continue; }
    if (part === 'notranslate') { result.translate = false; continue; }
    if (part === 'indexifembedded') { result.indexifembedded = true; continue; }
    if (part === 'noarchive' || part === 'nocache') { result.legacyBing = part; continue; }
    if (part.startsWith('unavailable_after:')) {
      result.unavailableAfter = original.substring(original.indexOf(':') + 1).trim();
    }
  }
  return result;
}
function robotsNumericValue(field, fallback) {
  const raw = String(field?.value || '').trim();
  if (!/^\d{1,10}$/.test(raw)) return String(fallback);
  const number = Math.min(2147483647, Math.max(0, Number(raw)));
  return String(Number.isFinite(number) ? Math.trunc(number) : fallback);
}
function composeRobotsUiValue(root) {
  const tokens = [robotsField(root, 'index')?.value || 'index', robotsField(root, 'follow')?.value || 'follow'];
  const snippetMode = robotsField(root, 'snippet-mode')?.value || 'default';
  if (snippetMode === 'none') tokens.push('nosnippet');
  else if (snippetMode === 'max') tokens.push(`max-snippet:${robotsNumericValue(robotsField(root, 'max-snippet'), 120)}`);
  else if (snippetMode === 'unlimited') tokens.push('max-snippet:-1');
  const imagePreview = robotsField(root, 'image-preview')?.value || 'default';
  if (imagePreview !== 'default') tokens.push(`max-image-preview:${imagePreview}`);
  const videoMode = robotsField(root, 'video-mode')?.value || 'default';
  if (videoMode === 'none') tokens.push('max-video-preview:0');
  else if (videoMode === 'max') tokens.push(`max-video-preview:${robotsNumericValue(robotsField(root, 'max-video'), 15)}`);
  else if (videoMode === 'unlimited') tokens.push('max-video-preview:-1');
  if (!robotsField(root, 'image-index')?.checked) tokens.push('noimageindex');
  if (!robotsField(root, 'translate')?.checked) tokens.push('notranslate');
  if ((robotsField(root, 'index')?.value || 'index') === 'noindex' && robotsField(root, 'indexifembedded')?.checked) tokens.push('indexifembedded');
  const unavailable = String(robotsField(root, 'unavailable-after')?.value || '').trim();
  if (unavailable) tokens.push(`unavailable_after: ${unavailable}`);
  return tokens.join(',');
}
// The line the build will write: like domain.parse_robots, with index and follow
// spelled out and the rules in a fixed order. What it cannot read stays as typed;
// saving then says what is wrong (HB-13).
function robotsAsBuilt(value) {
  const rules = String(value || '').split(',').map(part => part.trim()).filter(Boolean);
  const named = rules.map(rule => rule.toLowerCase());
  const known = /^(index|noindex|follow|nofollow|all|none|nosnippet|noimageindex|notranslate|indexifembedded|noarchive|nocache|max-snippet:.+|max-image-preview:.+|max-video-preview:.+|unavailable_after:.+)$/;
  if (!named.every(rule => known.test(rule))) return value;
  const order = ['nosnippet', 'max-snippet', 'max-image-preview', 'max-video-preview', 'noimageindex', 'notranslate', 'indexifembedded', 'noarchive', 'nocache', 'unavailable_after'];
  const place = rule => order.indexOf(rule.toLowerCase().split(':')[0]);
  const none = named.includes('none');
  const spelled = rule => rule.toLowerCase().startsWith('unavailable_after:') ? `unavailable_after: ${rule.slice(rule.indexOf(':') + 1).trim()}` : rule.toLowerCase();
  const others = rules.filter(rule => place(rule) >= 0).sort((a, b) => place(a) - place(b)).map(spelled);
  return [none || named.includes('noindex') ? 'noindex' : 'index', none || named.includes('nofollow') ? 'nofollow' : 'follow', ...others].join(',');
}
function robotsBingUiValue(root) {
  const values = [];
  if (robotsField(root, 'bing-noarchive')?.checked) values.push('noarchive');
  if (robotsField(root, 'bing-nocache')?.checked) values.push('nocache');
  return values.join(',');
}
function robotsSpecificUiValue(root, name) {
  return String(robotsField(root, name)?.value || '').trim();
}
function setRobotsEditor(scope, value, googlebotValue = '', googlebotNewsValue = '', bingValue = '') {
  const root = robotsEditor(scope);
  if (!root) return;
  const mode = robotsField(root, 'mode');
  const inherited = scope === 'content' && String(value || '').trim().toLowerCase() === 'inherit';
  if (mode) mode.value = inherited ? 'inherit' : 'custom';
  const effectiveValue = inherited ? (state.site?.index_robots || 'index,follow') : (value || 'index,follow');
  const parsed = parseRobotsUiValue(effectiveValue);
  robotsField(root, 'index').value = parsed.index;
  robotsField(root, 'follow').value = parsed.follow;
  robotsField(root, 'snippet-mode').value = parsed.snippetMode;
  robotsField(root, 'max-snippet').value = parsed.maxSnippet;
  robotsField(root, 'image-preview').value = parsed.imagePreview;
  robotsField(root, 'video-mode').value = parsed.videoMode;
  robotsField(root, 'max-video').value = parsed.maxVideo;
  robotsField(root, 'image-index').checked = parsed.imageIndex;
  robotsField(root, 'translate').checked = parsed.translate;
  robotsField(root, 'indexifembedded').checked = parsed.indexifembedded;
  robotsField(root, 'unavailable-after').value = parsed.unavailableAfter;
  const effectiveGooglebot = inherited ? (state.site?.index_googlebot_robots || '') : (googlebotValue === 'inherit' ? (state.site?.index_googlebot_robots || '') : (googlebotValue === 'off' ? '' : (googlebotValue || '')));
  const effectiveGooglebotNews = inherited ? (state.site?.index_googlebot_news_robots || '') : (googlebotNewsValue === 'inherit' ? (state.site?.index_googlebot_news_robots || '') : (googlebotNewsValue === 'off' ? '' : (googlebotNewsValue || '')));
  robotsField(root, 'googlebot').value = effectiveGooglebot;
  robotsField(root, 'googlebot-news').value = effectiveGooglebotNews;
  const effectiveBingRaw = inherited ? (state.site?.index_bing_robots || '') : (bingValue === 'inherit' ? (state.site?.index_bing_robots || '') : (bingValue || parsed.legacyBing || 'none'));
  const effectiveBing = effectiveBingRaw === 'none' ? '' : effectiveBingRaw;
  const bingParts = new Set(effectiveBing.split(',').map(part => part.trim()).filter(Boolean));
  robotsField(root, 'bing-noarchive').checked = bingParts.has('noarchive');
  robotsField(root, 'bing-nocache').checked = bingParts.has('nocache');
  updateRobotsEditor(scope, false);
}
function updateRobotsEditor(scope, markDirty = true) {
  const root = robotsEditor(scope);
  if (!root) return;
  const mode = robotsField(root, 'mode');
  const inherited = scope === 'content' && mode?.value === 'inherit';
  root.classList.toggle('is-inherited', inherited);
  root.querySelectorAll('[data-robots-field]').forEach(field => {
    if (field === mode) return;
    field.disabled = inherited;
  });
  const indexField = robotsField(root, 'index');
  const embedded = robotsField(root, 'indexifembedded');
  if (!inherited && indexField?.value !== 'noindex') {
    embedded.checked = false;
    embedded.disabled = true;
  } else if (!inherited && embedded) {
    embedded.disabled = false;
  }
  const snippetLimit = root.querySelector('[data-robots-limit="snippet"]');
  const videoLimit = root.querySelector('[data-robots-limit="video"]');
  if (snippetLimit) snippetLimit.hidden = robotsField(root, 'snippet-mode')?.value !== 'max';
  if (videoLimit) videoLimit.hidden = robotsField(root, 'video-mode')?.value !== 'max';

  let general;
  let googlebot;
  let googlebotNews;
  let bing;
  if (inherited) {
    general = state.site?.index_robots || 'index,follow';
    googlebot = state.site?.index_googlebot_robots || '';
    googlebotNews = state.site?.index_googlebot_news_robots || '';
    bing = state.site?.index_bing_robots || '';
    if (el.robots) el.robots.value = 'inherit';
    if (el.googlebotRobots) el.googlebotRobots.value = 'inherit';
    if (el.googlebotNewsRobots) el.googlebotNewsRobots.value = 'inherit';
    if (el.bingRobots) el.bingRobots.value = 'inherit';
  } else {
    general = composeRobotsUiValue(root);
    googlebot = robotsSpecificUiValue(root, 'googlebot');
    googlebotNews = robotsSpecificUiValue(root, 'googlebot-news');
    bing = robotsBingUiValue(root);
    if (scope === 'site') {
      if (el.indexRobots) el.indexRobots.value = general;
      if (el.indexGooglebotRobots) el.indexGooglebotRobots.value = googlebot;
      if (el.indexGooglebotNewsRobots) el.indexGooglebotNewsRobots.value = googlebotNews;
      if (el.indexBingRobots) el.indexBingRobots.value = bing;
    } else {
      if (el.robots) el.robots.value = general;
      if (el.googlebotRobots) el.googlebotRobots.value = googlebot || 'off';
      if (el.googlebotNewsRobots) el.googlebotNewsRobots.value = googlebotNews || 'off';
      if (el.bingRobots) el.bingRobots.value = bing || 'none';
    }
  }
  const preview = root.querySelector('[data-robots-preview]');
  if (preview) {
    const lines = [`<meta name="robots" content="${general}">`];
    if (googlebot) lines.push(`<meta name="googlebot" content="${robotsAsBuilt(googlebot)}">`);
    if (googlebotNews) lines.push(`<meta name="googlebot-news" content="${robotsAsBuilt(googlebotNews)}">`);
    if (bing) lines.push(`<meta name="bingbot" content="${bing}">`);
    preview.textContent = lines.join('\n');
  }
  if (markDirty) {
    setDirty(true, scope === 'site' ? 'settings' : 'content');
    if (scope === 'site' && robotsField(robotsEditor('content'), 'mode')?.value === 'inherit') {
      setRobotsEditor('content', 'inherit', 'inherit', 'inherit', 'inherit');
    }
  }
}
function bindRobotsEditors() {
  for (const scope of ['site', 'content']) {
    const root = robotsEditor(scope);
    if (!root) continue;
    root.querySelectorAll('[data-robots-field]').forEach(field => {
      const event = field.matches('input[type="text"], input[type="number"]') ? 'input' : 'change';
      field.addEventListener(event, () => updateRobotsEditor(scope, true));
    });
  }
}

// Menu items a save left out because what they led to lies in the trash of this window
// (dropRowsGoneWithTheirTarget): the form showed them until the click, and they were gone without a word (ES-4).
// The next message names them, whatever it says - the save that took them out may show none of its own, or
// two in a row.
const leftOutWithTarget = [];
function toast(message, error = false) {
  const leftOut = leftOutWithTarget.slice();
  if (leftOut.length) queueMicrotask(() => leftOutWithTarget.splice(0, leftOut.length));
  const shown = leftOut.length ? `${tr(message)} ${trf('Menu items left out, their target is in the trash ({count}): {names}. They come back with it.', {count: leftOut.length, names: leftOut.join(', ')})}` : tr(message);
  el.toast.textContent = shown;
  el.toast.classList.toggle('error', error);
  el.toast.classList.add('show');
  announceStatus(shown, error);
  clearTimeout(toast.timer);
  toast.timer = setTimeout(() => el.toast.classList.remove('show'), error || leftOut.length ? 5200 : 3600);
}
function announceStatus(message, error = false, ttl = 2800) {
  if (!el.stateText) return;
  clearTimeout(announceStatus.timer);
  el.stateText.textContent = tr(message || 'lokal');
  el.stateText.classList.toggle('status-error', !!error);
  announceStatus.timer = setTimeout(() => {
    el.stateText.classList.remove('status-error');
    updateDirtyText();
  }, ttl);
}
function emptyState(title, text, actionHtml = '') {
  const actions = actionHtml ? `<div class="empty-state-actions">${actionHtml}</div>` : '';
  return `<div class="empty-state"><strong>${escapeHtml(title)}</strong><p>${escapeHtml(text)}</p>${actions}</div>`;
}
// An error said already with a toast; withButtonBusy does not say it a second time (W107-02).
function shownError(err) {
  if (err && typeof err === 'object') err.werkstattShown = true;
  return err;
}
function withButtonBusy(button, label, fn) {
  if (!button) return fn();
  const oldText = button.textContent;
  const oldDisabled = button.disabled;
  const oldStyle = button.getAttribute('style');
  const oldName = button.getAttribute('aria-label');
  const box = button.getBoundingClientRect();
  button.disabled = true;
  button.dataset.busy = 'yes';
  const busyText = tr(label || 'Please wait …');
  // The button keeps its size, so the buttons beside it stay where a click is
  // aimed. Where text and spinner do not fit, the text stays alone; a text that
  // needs more room than the button has gives way to the spinner.
  if (box.width) {
    Object.assign(button.style, {width: `${box.width}px`, height: `${box.height}px`, whiteSpace: 'nowrap'});
  }
  button.textContent = busyText;
  if (box.width && button.scrollWidth > button.clientWidth) button.dataset.busyCompact = 'text';
  if (box.width && button.scrollWidth > button.clientWidth) {
    button.textContent = '';
    button.dataset.busyCompact = 'spinner';
    if (oldName === null) button.setAttribute('aria-label', busyText);
  }
  announceStatus(busyText || 'Werkstatt is working …', false, 120000);
  return Promise.resolve()
    .then(fn)
    // An error no one has said yet is said here: before, the publish check, for one, ended without a word (W107-02).
    .catch(err => { console.warn(err); if (!err?.werkstattShown) toast(err?.message || String(err), true); })
    .finally(() => {
      button.disabled = oldDisabled;
      button.textContent = oldText;
      delete button.dataset.busy;
      delete button.dataset.busyCompact;
      if (oldStyle === null) button.removeAttribute('style'); else button.setAttribute('style', oldStyle);
      if (oldName === null) button.removeAttribute('aria-label');
      updateDirtyText();
    });
}

function operationElapsedLabel(seconds) {
  const value = Math.max(0, Number(seconds || 0));
  if (value < 60) return trf('For {seconds} s', {seconds: String(value)});
  const minutes = Math.floor(value / 60);
  const rest = value % 60;
  return trf('For {minutes}:{seconds} min', {minutes: String(minutes), seconds: String(rest).padStart(2, '0')});
}

function setOperationInterfaceBusy(active) {
  document.body.classList.toggle('operation-running', !!active);
  if (active) document.body.setAttribute('aria-busy', 'true');
  else document.body.removeAttribute('aria-busy');
  syncInterfaceInert();
}

// The interface stays out of reach while an operation runs or while the
// first-run setup covers it: Tab would otherwise move to controls hidden
// behind the setup (WV-3). Whichever ends first leaves the lock to the other.
function syncInterfaceInert() {
  const setup = document.getElementById('langSetup');
  const locked = document.body.classList.contains('operation-running') || (!!setup && !setup.hidden);
  document.querySelectorAll('.topbar, .app-shell').forEach(node => {
    try { node.inert = locked; } catch (_) {}
  });
}

function renderOperationProgress() {
  const p = state.operationProgress;
  if (!el.operationProgress) return;
  if (!p?.active || !p.visible) { el.operationProgress.hidden = true; return; }
  el.operationProgress.hidden = false;
  const elapsed = Math.max(0, Math.floor((Date.now() - Number(p.startedAt || Date.now())) / 1000));
  const determinate = p.mode === 'determinate';
  let percent = (p.percent === null || p.percent === undefined || p.percent === '') ? Number.NaN : Number(p.percent);
  if (!Number.isFinite(percent) && Number(p.total) > 0) percent = (Number(p.current || 0) / Number(p.total)) * 100;
  percent = Math.max(0, Math.min(100, Number.isFinite(percent) ? Math.round(percent) : 0));
  el.operationProgressTitle.textContent = tr(p.title || 'Werkstatt is working');
  el.operationProgressMessage.textContent = tr(p.message || 'Preparing the operation …');
  el.operationProgressDetail.textContent = p.detail ? tr(p.detail) : '';
  el.operationProgressDetail.hidden = !p.detail;
  const localLabel = tr('Fully local');
  const countLabel = determinate && Number(p.total) > 0 ? `${Number(p.current || 0)} / ${Number(p.total)}` : '';
  el.operationProgressMeta.textContent = [localLabel, countLabel, operationElapsedLabel(elapsed)].filter(Boolean).join(' · ');
  el.operationProgressBar.classList.toggle('is-indeterminate', !determinate);
  el.operationProgressBar.classList.toggle('is-determinate', determinate);
  if (determinate) {
    el.operationProgressValue.textContent = `${percent} %`;
    el.operationProgressFill.style.width = `${percent}%`;
    el.operationProgressBar.setAttribute('aria-valuenow', String(percent));
    el.operationProgressBar.setAttribute('aria-valuetext', `${percent} %`);
  } else {
    el.operationProgressValue.textContent = tr('running');
    el.operationProgressFill.style.width = '';
    el.operationProgressBar.removeAttribute('aria-valuenow');
    el.operationProgressBar.setAttribute('aria-valuetext', tr('Progress is not yet measurable'));
  }
}

function startOperationProgress({title='Werkstatt is working', message='Preparing the operation …', detail='', mode='indeterminate', current=0, total=0, percent=null, delay=220} = {}) {
  if (state.operationProgress?.active) return state.operationProgress.token;
  const token = ++state.operationProgressSequence;
  state.operationProgress = {active:true, visible:delay <= 0, token, title, message, detail, mode, current, total, percent, startedAt:Date.now(), shownAt:delay <= 0 ? Date.now() : 0};
  setOperationInterfaceBusy(true);
  if (state.operationProgress.visible) renderOperationProgress();
  else state.operationProgressShowTimer = setTimeout(() => {
    if (!state.operationProgress?.active || state.operationProgress.token !== token) return;
    state.operationProgress.visible = true;
    state.operationProgress.shownAt = Date.now();
    renderOperationProgress();
  }, Math.max(0, Number(delay || 0)));
  state.operationProgressTimer = setInterval(renderOperationProgress, 1000);
  return token;
}

function updateOperationProgress(token, patch = {}) {
  if (!state.operationProgress?.active || state.operationProgress.token !== token) return;
  Object.assign(state.operationProgress, patch || {});
  renderOperationProgress();
}

async function stopOperationProgress(token) {
  const p = state.operationProgress;
  if (!p?.active || p.token !== token) return;
  if (state.operationProgressShowTimer) clearTimeout(state.operationProgressShowTimer);
  if (state.operationProgressTimer) clearInterval(state.operationProgressTimer);
  state.operationProgressShowTimer = null;
  state.operationProgressTimer = null;
  const wait = p.visible ? Math.max(0, 450 - (Date.now() - Number(p.shownAt || Date.now()))) : 0;
  if (wait) await sleep(wait);
  if (!state.operationProgress || state.operationProgress.token !== token) return;
  state.operationProgress = null;
  if (el.operationProgress) el.operationProgress.hidden = true;
  setOperationInterfaceBusy(false);
}

async function runOperationProgress(options, fn) {
  const ownsProgress = !state.operationProgress?.active;
  const token = ownsProgress ? startOperationProgress(options || {}) : state.operationProgress.token;
  const update = patch => updateOperationProgress(token, patch);
  try { return await fn(update, token); }
  finally { if (ownsProgress) await stopOperationProgress(token); }
}

// altText adds a third choice between cancel and OK; choosing it resolves to
// MODAL_ALT.
const MODAL_ALT = Symbol('modal-alt');
function modalDialog({title='Note', text='', fields=[], okText='OK', cancelText='Cancel', altText=''} = {}) {
  return new Promise(resolve => {
    const previousFocus = document.activeElement;
    // In the preview the focus sits on an element of the frame's own document.
    // Given back to the frame alone, it went to the frame's body, and the
    // keyboard lost its place (A-03).
    let previousInner = null;
    try { previousInner = previousFocus?.tagName === 'IFRAME' ? previousFocus.contentDocument?.activeElement : null; } catch { previousInner = null; }
    // A preview drawn anew while the dialog is open replaces that element: the
    // image at the same place takes the focus then.
    const previewImage = previousFocus === el.previewFrame ? previewKeyboardImageIndex(el.previewFrame.contentDocument) : null;
    if (previewImage !== null) state.previewFocusCarry = previewImage;
    el.modalTitle.textContent = tr(title);
    el.modalText.textContent = text ? tr(text) : '';
    el.modalText.hidden = !text;
    el.modalOk.textContent = tr(okText);
    el.modalCancel.textContent = tr(cancelText);
    let altButton = null;
    if (altText) {
      altButton = document.createElement('button');
      altButton.type = 'button';
      altButton.id = 'modalAlt';
      altButton.textContent = tr(altText);
      el.modalOk.before(altButton);
    }
    el.modal.classList.toggle('modal-three-actions', Boolean(altButton));
    el.modalFields.innerHTML = '';
    const controls = {};
    for (const field of fields) {
      const label = document.createElement('label');
      label.textContent = tr(field.label || field.name || '');
      let input;
      if (field.type === 'select') {
        input = document.createElement('select');
        for (const opt of (field.options || [])) {
          const option = document.createElement('option');
          option.value = opt.value;
          option.textContent = tr(opt.label);
          input.appendChild(option);
        }
        input.value = field.value || '';
      } else if (field.type === 'textarea') {
        input = document.createElement('textarea');
        input.rows = field.rows || 3;
        input.value = field.value || '';
      } else {
        input = document.createElement('input');
        input.type = field.type || 'text';
        if (field.type === 'checkbox') {
          input.checked = !!field.checked || field.value === true || field.value === 'yes';
          label.className = 'modal-checkline';
        } else {
          input.value = field.value || '';
        }
      }
      input.placeholder = field.placeholder ? tr(field.placeholder) : '';
      if (field.type === 'checkbox') label.prepend(input);
      else label.appendChild(input);
      if (field.help) {
        const small = document.createElement('small');
        small.className = 'field-help';
        small.textContent = tr(field.help);
        label.appendChild(small);
      }
      el.modalFields.appendChild(label);
      controls[field.name] = input;
    }
    const close = (value) => {
      el.modal.hidden = true;
      el.modalOk.onclick = null;
      el.modalCancel.onclick = null;
      if (altButton) altButton.remove();
      el.modal.classList.remove('modal-three-actions');
      document.removeEventListener('keydown', onKey);
      if (previousFocus && typeof previousFocus.focus === 'function') setTimeout(() => {
        previousFocus.focus();
        // An element of a replaced document still counts as connected there.
        let shown = null;
        try { shown = previousFocus.contentDocument; } catch { shown = null; }
        if (previousInner?.isConnected && previousInner.ownerDocument === shown && previousInner !== shown.body && typeof previousInner.focus === 'function') previousInner.focus();
        else if (previewImage !== null) focusCarriedPreviewImage();
      }, 0);
      resolve(value);
    };
    const collect = () => {
      const out = {};
      for (const [name, input] of Object.entries(controls)) out[name] = input.type === 'checkbox' ? input.checked : input.value;
      return out;
    };
    const onKey = (ev) => {
      if (ev.key === 'Escape') { ev.preventDefault(); close(null); return; }
      if (ev.key === 'Enter' && (ev.ctrlKey || ev.metaKey)) { ev.preventDefault(); close(collect()); return; }
      if (ev.key === 'Tab') {
        const focusable = Array.from(el.modal.querySelectorAll('button:not([disabled]), input:not([disabled]), textarea:not([disabled]), select:not([disabled]), [href], [tabindex]:not([tabindex="-1"])'))
          .filter(node => !node.hidden && node.getClientRects().length > 0);
        if (!focusable.length) { ev.preventDefault(); el.modalOk.focus(); return; }
        const firstFocusable = focusable[0];
        const lastFocusable = focusable[focusable.length - 1];
        if (ev.shiftKey && document.activeElement === firstFocusable) { ev.preventDefault(); lastFocusable.focus(); }
        else if (!ev.shiftKey && document.activeElement === lastFocusable) { ev.preventDefault(); firstFocusable.focus(); }
      }
    };
    el.modalCancel.onclick = () => close(null);
    el.modalOk.onclick = () => close(collect());
    if (altButton) altButton.onclick = () => close(MODAL_ALT);
    document.addEventListener('keydown', onKey);
    el.modal.hidden = false;
    const first = el.modalFields.querySelector('input, textarea, select') || el.modalOk;
    setTimeout(() => first.focus(), 0);
  });
}
async function confirmDialog(title, text, okText='OK') {
  const result = await modalDialog({title, text, fields: [], okText, cancelText: 'Cancel'});
  return result !== null;
}
function escapeHtml(text) { return String(text === 0 ? '0' : text || '').replace(/[&<>"']/g, ch => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[ch])); }
function userHtml(text, tag = 'span') { return `<${tag} data-i18n-skip>${escapeHtml(text)}</${tag}>`; }
function mediaUseHtml(use) {
  const text = String(use || '');
  const match = text.match(/^([^:]+):\s*(.*)$/);
  if (match) {
    const prefix = escapeHtml(match[1]);
    const value = escapeHtml(match[2]);
    const userValue = ['Post', 'Page', 'Widget'].includes(match[1]);
    return `<li><span>${prefix}</span>: <span${userValue ? ' data-i18n-skip' : ''}>${value}</span></li>`;
  }
  return `<li data-i18n-skip>${escapeHtml(text)}</li>`;
}

function formatFileSize(bytes) {
  const n = Number(bytes || 0);
  if (!Number.isFinite(n) || n <= 0) return '0 B';
  const units = ['B', 'KB', 'MB', 'GB'];
  let value = n;
  let idx = 0;
  while (value >= 1024 && idx < units.length - 1) { value /= 1024; idx += 1; }
  const digits = value >= 10 || idx === 0 ? 0 : 1;
  return `${value.toFixed(digits)} ${units[idx]}`;
}

function importKindLabel(kind) {
  const labels = {
    project: 'Werkstatt project', wordpress: 'WordPress-WXR', ghost: 'Ghost-JSON',
    posts: 'Werkstatt posts', pages: 'Werkstatt pages',
    markdown_posts: 'Markdown folder as posts', markdown_pages: 'Markdown folder as pages'
  };
  return labels[kind] || 'Import';
}

function importProgressMessages(phase, kind) {
  if (phase === 'apply') return [
    'Preparing safety backup …',
    'Resolving conflicts according to your rule …',
    'Writing content as Werkstatt files …',
    'Merging tags …',
    'Creating import report …'
  ];
  if (kind === 'wordpress') return [
    'Handing the file to the local Werkstatt …',
    'Reading the WordPress WXR/XML file …',
    'Filtering posts and pages out of “All content” …',
    'Comments, menus, attachments and custom fields are counted but not imported as content …',
    'Checking slugs, categories, tags and content references …',
    'Preparing preview and conflict list …'
  ];
  if (kind === 'ghost') return [
    'Handing the file to the local Werkstatt …',
    'Reading Ghost JSON …',
    'Checking posts, pages, tags and content references …',
    'Preparing preview and conflict list …'
  ];
  if (String(kind || '').startsWith('markdown')) return [
    'Handing the Markdown ZIP to the local Werkstatt …',
    'Looking for Markdown files …',
    'Checking titles and slugs …',
    'Preparing preview and conflict list …'
  ];
  return [
    'Handing the file to the local Werkstatt …',
    'Checking the archive …',
    'Evaluating content, media and slugs …',
    'Preparing preview and conflict list …'
  ];
}

function startImportProgress({phase='preview', kind='posts', file=null, label=''}) {
  stopImportProgress(false);
  state.importProgress = {
    active: true,
    phase,
    kind,
    label: label || importKindLabel(kind),
    fileName: file?.name || '',
    fileSize: file?.size || 0,
    uploadPercent: 0,
    startedAt: Date.now(),
    messageIndex: 0,
    messages: importProgressMessages(phase, kind)
  };
  state.importProgressTimer = setInterval(() => {
    if (!state.importProgress?.active) return;
    const elapsed = Math.floor((Date.now() - state.importProgress.startedAt) / 1000);
    state.importProgress.messageIndex = Math.min(state.importProgress.messages.length - 1, Math.floor(elapsed / 3));
    refreshImportProgress();
  }, 1000);
  if (state.currentPanel === 'import') {
    renderImport();
    // "Run import" sits below a long preview, the status at the top of the
    // panel: without this the status, and its cancel button, stayed out of view (IS-1).
    bringIntoView(el.importPanel?.querySelector('.import-progress'));
  }
}

// Scrolls element into view unless it is already shown in full below the
// top bar. The bar is sticky and grows when its buttons wrap; up to 800 px it
// scrolls away with the page, so its lower edge can lie above the window (IS-N1).
function bringIntoView(element) {
  if (!element) return;
  const covered = Math.max(0, document.querySelector('.topbar')?.getBoundingClientRect().bottom || 0);
  const box = element.getBoundingClientRect();
  if (box.top >= covered && box.bottom <= window.innerHeight) return;
  element.scrollIntoView({block: 'center'});
}

function updateImportUploadProgress(percent) {
  if (!state.importProgress?.active) return;
  state.importProgress.uploadPercent = Math.max(0, Math.min(100, Math.round(Number(percent) || 0)));
  if (state.currentPanel === 'import') renderImport();
}

function stopImportProgress(clear = true) {
  if (state.importProgressTimer) clearInterval(state.importProgressTimer);
  state.importProgressTimer = null;
  if (clear) state.importProgress = null;
}

// The translated name of a phase the server reports, or '' for an unknown one.
function importPhaseLabel(value) {
  const labels = {
    queued: 'Waiting',
    start: 'Start',
    analyze: 'Checking file',
    receiving: 'Receiving file',
    received: 'Receiving file',
    store: 'Saving file',
    read: 'Reading file',
    parse: 'Analyze format',
    items: 'Analyze entries',
    media_preview: 'Check media',
    preview: 'Building preview',
    validate: 'Check conflicts',
    backup: 'Safety backup',
    plan: 'Import plan',
    media: 'Copy media',
    write: 'Write content',
    tags: 'Merge tags',
    apply: 'Apply import',
    done: 'Done',
    cancel: 'Cancelling',
    cancelling: 'Cancelling',
    cancelled: 'Cancelled',
    error: 'Errors'
  };
  return Object.prototype.hasOwnProperty.call(labels, value) ? tr(labels[value]) : '';
}

function renderImportProgressStatus() {
  const p = state.importProgress;
  const elapsed = Math.max(0, Math.floor((Date.now() - Number(p.startedAt || Date.now())) / 1000));
  const upload = Number(p.uploadPercent || 0);
  const serverProgress = Number(p.serverProgress || 0);
  const value = p.phase === 'apply' || p.jobId ? Math.max(upload, serverProgress, p.serverTotal ? Math.round((Number(p.serverCurrent || 0) / Number(p.serverTotal || 1)) * 100) : 0) : upload;
  // Parts joined into one line are translated one by one: the catalog only
  // knows whole texts, so a joined line stayed in English (IS-2).
  const msg = tr(p.serverMessage || p.messages?.[p.messageIndex || 0] || 'Preparing import …');
  const phase = `${tr(p.phase === 'apply' ? 'Import running' : 'Checking import')}: ${tr(p.label || 'Import')}`;
  const serverPhase = importPhaseLabel(p.serverPhase);
  const uploadText = p.jobId
    ? (serverPhase ? trf('Server: {phase}', {phase: serverPhase}) : tr('Server is working'))
    : tr(p.phase === 'apply' ? 'Applying locally' : (upload >= 100 ? 'File transferred · the server is now checking the contents' : trf('File transfer {n}%', {n: upload})));
  const countText = p.serverTotal ? `${Number(p.serverCurrent || 0)} / ${Number(p.serverTotal || 0)}` : '';
  const meta = [p.fileName ? escapeHtml(p.fileName) : '', p.fileSize ? escapeHtml(formatFileSize(p.fileSize)) : '', countText, `${elapsed}s`].filter(Boolean).join(' · ');
  return `<div class="import-progress-head"><strong>${escapeHtml(phase)}</strong><span>${escapeHtml(uploadText)}</span></div>
    <div class="import-progress-bar"><span style="width:${Math.max(8, Math.min(100, value || upload || serverProgress || 8))}%"></span></div>
    <p>${escapeHtml(msg)}</p>
    ${p.serverDetail ? `<small>${escapeHtml(p.serverDetail)}</small>` : ''}
    ${meta ? `<small>${meta}</small>` : ''}
    ${p.cancelRequested ? '<small><strong>' + tr('Cancellation requested.') + '</strong> ' + tr('Werkstatt will stop the import at the next safe point.') + '</small>' : ''}`;
}

function renderImportProgressBox() {
  const p = state.importProgress;
  if (!p?.active) return '';
  const cancelClass = p.cancelRequested ? ' import-progress-cancelling' : '';
  return `<div class="import-progress${cancelClass}" role="status" aria-live="polite">
    <div class="import-progress-status">${renderImportProgressStatus()}</div>
    ${p.jobId && !p.cancelRequested ? '<button type="button" class="danger subtle" data-import-cancel-job="' + escapeHtml(p.jobId) + '">' + escapeHtml(tr('Cancel import')) + '</button>' : ''}
  </div>`;
}

// A running import reports several times a second. Only the status is written
// anew: a cancel button drawn anew each time lost clicks and the keyboard (IS-N2).
function refreshImportProgress() {
  if (state.currentPanel !== 'import') return;
  const p = state.importProgress;
  const box = el.importPanel?.querySelector('.import-progress');
  const status = box?.querySelector('.import-progress-status');
  const shownJob = box?.querySelector('[data-import-cancel-job]')?.dataset.importCancelJob || '';
  const wantedJob = p.jobId && !p.cancelRequested ? p.jobId : '';
  if (!status || shownJob !== wantedJob) renderImport();
  else status.innerHTML = renderImportProgressStatus();
}

function updateImportJobProgress(job) {
  if (!state.importProgress?.active || !job) return;
  state.importProgress.jobId = job.id || state.importProgress.jobId || '';
  state.importProgress.serverPhase = job.phase || '';
  state.importProgress.serverMessage = job.message || '';
  state.importProgress.serverCurrent = Number(job.current || 0);
  state.importProgress.serverTotal = Number(job.total || 0);
  state.importProgress.serverProgress = Number(job.progress || 0);
  state.importProgress.serverDetail = job.detail || '';
  if (job.file_name && !state.importProgress.fileName) state.importProgress.fileName = job.file_name;
  if (job.file_size && !state.importProgress.fileSize) state.importProgress.fileSize = job.file_size;
  refreshImportProgress();
}

function sleep(ms) { return new Promise(resolve => setTimeout(resolve, ms)); }

async function waitForImportJob(jobId) {
  if (!jobId) throw new Error('Import task was not started.');
  let unanswered = 0;
  while (true) {
    let data;
    try {
      data = await api(`/api/import-job?id=${encodeURIComponent(jobId)}`, {method:'GET'});
    } catch (err) {
      // A request that got no answer says nothing about the import, which runs on
      // the server: one gap must not end its display (UX-02). fetch() fails with a
      // TypeError; a server that answered with an error has said what it knows.
      if (!(err instanceof TypeError)) throw err;
      unanswered += 1;
      if (unanswered >= 10) throw new Error('Werkstatt could not be reached. The import may still be running. Reload the page in a moment to see the current state.');
      await sleep(650);
      continue;
    }
    unanswered = 0;
    const job = data.job || {};
    updateImportJobProgress(job);
    if (job.done) {
      if (job.status === 'cancelled') {
        // Told by the job's state, not by its words: the message follows the language (IS-N4).
        const cancelled = new Error(job.error || job.message || 'Import was cancelled.');
        cancelled.importCancelled = true;
        throw cancelled;
      }
      if (job.ok === false || job.status === 'error') throw new Error(job.error || job.message || 'Import task failed.');
      return job.result || {};
    }
    await sleep(650);
  }
}

async function cancelImportJob(jobId) {
  if (!jobId) return;
  try {
    await api('/api/import-cancel-job', {method:'POST', body: JSON.stringify({id: jobId})});
  } catch (err) {
    // Not taken, so nothing is being cancelled: the button stays for another try (UX-01).
    toast(err instanceof TypeError ? 'Werkstatt could not be reached, so the import was not cancelled. Please try again.' : err.message, true);
    return;
  }
  if (state.importProgress?.jobId === jobId) state.importProgress.cancelRequested = true;
  toast('Import cancellation requested.');
  if (state.currentPanel === 'import') renderImport();
}

function uploadJsonWithProgress(path, file, contentType, onProgress) {
  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    xhr.open('POST', path, true);
    xhr.setRequestHeader('Content-Type', contentType || 'application/octet-stream');
    xhr.setRequestHeader(SESSION_KEY_HEADER, sessionKey);
    xhr.upload.onprogress = ev => {
      if (ev.lengthComputable && typeof onProgress === 'function') onProgress((ev.loaded / ev.total) * 100);
    };
    xhr.onerror = () => reject(new Error('The import file could not be handed to Werkstatt.'));
    xhr.onload = () => {
      let data = null;
      try { data = JSON.parse(xhr.responseText || '{}'); }
      catch (_) { data = {ok: false, error: xhr.responseText || 'Invalid server response.'}; }
      if (xhr.status < 200 || xhr.status >= 300 || data.ok === false) reject(new Error(data.error || xhr.statusText || 'The import could not be checked.'));
      else resolve(data);
    };
    xhr.send(file);
  });
}
function uploadOperationRequest(path, file, {contentType='application/octet-stream', onProgress=null, onUploadComplete=null, errorText='The file could not be transferred.'} = {}) {
  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    xhr.open('POST', path, true);
    xhr.setRequestHeader('Content-Type', contentType);
    xhr.setRequestHeader(SESSION_KEY_HEADER, sessionKey);
    xhr.upload.onprogress = ev => {
      if (ev.lengthComputable && typeof onProgress === 'function') onProgress(ev.loaded, ev.total);
    };
    xhr.upload.onload = () => { if (typeof onUploadComplete === 'function') onUploadComplete(); };
    xhr.onerror = () => reject(new Error(errorText));
    xhr.onload = () => {
      let data = null;
      try { data = JSON.parse(xhr.responseText || '{}'); }
      catch (_) { data = {ok:false, error:xhr.responseText || 'Invalid server response.'}; }
      if (xhr.status < 200 || xhr.status >= 300 || data.ok === false) reject(new Error(data.error || xhr.statusText || errorText));
      else resolve(data);
    };
    xhr.send(file);
  });
}
function yn(v) { return (v || 'no') !== 'no'; }
function hexValue(v, fallback) { return /^#[0-9a-fA-F]{6}$/.test(String(v || '')) ? v : fallback; }
// The look of the sharing box only counts while the box is shown (FK-1).
function updateShareStyleField() {
  const field = $('#fediverseShareStyle');
  if (field) field.disabled = !el.fediverseShareEnabled?.checked;
}
function updatePaletteFields() {
  const paletteActive = !!(el.customPalette && el.customPalette.checked);
  const accentActive = !!(el.customAccent && el.customAccent.checked);
  if (el.siteAccent) el.siteAccent.disabled = !accentActive;
  [el.backgroundColor, el.panelColor, el.textColor, el.lineColor, el.codeBackgroundColor].forEach(field => { if (field) field.disabled = !paletteActive; });
  updateDesignPreview();
}
function currentDesignValues() {
  const custom = !!(el.customPalette && el.customPalette.checked);
  const colorMode = el.siteColorMode?.value || 'light';
  const theme = el.siteTheme?.value || 'werkstatt';
  const info = themeInfo(theme);
  const themePalette = info.palette || THEME_FALLBACK.palette;
  const systemDark = colorMode === 'auto' && info.auto_follows_system && !!window.matchMedia?.('(prefers-color-scheme: dark)').matches;
  const dark = info.always_dark || colorMode === 'dark' || systemDark;
  const pal = dark ? (themePalette.dark || themePalette.light) : themePalette.light;
  const customAccent = !!(el.customAccent && el.customAccent.checked);
  const selectedAccent = hexValue(el.siteAccent?.value, '#5b3f59');
  const background = custom ? hexValue(el.backgroundColor?.value, '#fbf7f1') : pal.bg;
  const panel = custom ? hexValue(el.panelColor?.value, '#fffaf5') : pal.panel;
  const themeAccent = hexValue(pal.accent, '#5b3f59');
  const previewAccent = customAccent ? selectedAccent : readableAccent(themeAccent, background, 4.5, custom ? panel : null);
  const text = custom ? hexValue(el.textColor?.value, '#312837') : pal.text;
  return {
    theme,
    accent: previewAccent,
    selected_accent: selectedAccent,
    theme_accent: themeAccent,
    custom_accent: customAccent ? 'yes' : 'no',
    custom_palette: custom ? 'yes' : 'no',
    background_color: background,
    panel_color: panel,
    text_color: text,
    muted_color: custom ? mixHex(text, background, 0.34) : hexValue(pal.muted, mixHex(text, background, 0.34)),
    line_color: custom ? hexValue(el.lineColor?.value, '#e3d4ca') : pal.line,
    code_background_color: custom ? hexValue(el.codeBackgroundColor?.value, '#f0e7df') : pal.code,
    title_mark: el.titleMark?.checked ? 'yes' : 'no',
    layout: el.siteLayout?.value || 'list',
    width: el.siteWidth?.value || 'normal',
    header_style: el.headerStyle?.value || 'split',
    post_title_size: el.postTitleSize?.value || 'normal',
    typography_style: el.typographyStyle?.value || 'system',
    content_density: el.contentDensity?.value || 'normal',
    block_style: el.blockStyle?.value || 'none',
    corner_style: el.cornerStyle?.value || 'weich',
    shadow_style: el.shadowStyle?.value || 'none',
    show_post_summary_detail: el.showPostSummaryDetail?.checked ? 'yes' : 'no',
    show_page_summary_detail: el.showPageSummaryDetail?.checked ? 'yes' : 'no',
    color_mode: colorMode,
    preview_style: info.preview_style || 'system'
  };
}
function hexToRgb(hex) {
  const clean = String(hex || '').replace('#', '');
  if (!/^[0-9a-fA-F]{6}$/.test(clean)) return null;
  return [0, 2, 4].map(i => parseInt(clean.slice(i, i + 2), 16));
}
function relativeLuminance(hex) {
  const rgb = hexToRgb(hex);
  if (!rgb) return 0;
  const linear = rgb.map(v => {
    const c = v / 255;
    return c <= 0.03928 ? c / 12.92 : Math.pow((c + 0.055) / 1.055, 2.4);
  });
  return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2];
}
function contrastRatio(a, b) {
  const l1 = relativeLuminance(a), l2 = relativeLuminance(b);
  const high = Math.max(l1, l2), low = Math.min(l1, l2);
  return (high + 0.05) / (low + 0.05);
}
function mixHex(color, other, amount) {
  const a = hexToRgb(color), b = hexToRgb(other);
  if (!a || !b) return color;
  const mixed = a.map((v, i) => Math.round(v + (b[i] - v) * amount));
  return `#${mixed.map(v => v.toString(16).padStart(2, '0')).join('')}`;
}
// Spiegelt die Akzent-Absicherung aus dem Build (werkstatt_core.settings_css):
// Farbton bleibt, wird aber auf dem Hintergrund lesbar aufgehellt bzw. abgedunkelt.
function readableAccent(accent, bg, minimum = 4.5, panel = null) {
  // Check both directions (darken/lighten) and take the one that reaches the minimum contrast
  // with the smallest change – otherwise the one with the highest contrast. Prevents an accent
  // on mid-light colors (e.g. green) from becoming almost white and invisible.
  // With a panel given (own palette) the accent has to be readable on that surface as well.
  const score = color => Math.min(contrastRatio(color, bg), panel ? contrastRatio(color, panel) : Infinity);
  if (score(accent) >= minimum) return accent;
  let best = accent, bestRatio = score(accent), bestSteps = 999;
  for (const target of ['#000000', '#ffffff']) {
    for (let step = 1; step <= 20; step++) {
      const candidate = mixHex(accent, target, step / 20);
      const ratio = score(candidate);
      if (ratio >= minimum) { if (step < bestSteps) { bestSteps = step; best = candidate; } break; }
      if (bestSteps === 999 && ratio > bestRatio) { bestRatio = ratio; best = candidate; }
    }
  }
  return best;
}
function repairPreviewPalette(d) {
  const out = {...d, palette_repaired: false};
  if (out.custom_palette !== 'yes') return out;
  const bg = out.background_color;
  const panel = out.panel_color || bg;
  const text = out.text_color;
  if (Math.min(contrastRatio(bg, text), contrastRatio(panel, text)) >= 4.5) return out;
  const darkBg = relativeLuminance(bg) < 0.38;
  out.palette_repaired = true;
  if (darkBg) {
    out.panel_color = '#211a23';
    out.text_color = '#f9f1ea';
    out.line_color = '#493d49';
    out.code_background_color = '#130f15';
  } else {
    out.panel_color = '#fffaf5';
    out.text_color = '#312837';
    out.line_color = '#e3d4ca';
    out.code_background_color = '#f0e7df';
  }
  return out;
}
function updateContrastNote(d) {
  if (!el.designContrastNote) return;
  const notes = [];
  if (d.custom_palette === 'yes') {
    const textRatio = contrastRatio(d.background_color, d.text_color);
    const panelRatio = contrastRatio(d.panel_color || d.background_color, d.text_color);
    if (textRatio < 4.5 || panelRatio < 4.5) notes.push(tr('Text and background/surfaces have too little contrast. So that the website stays readable, it is built with a readable replacement for surfaces, text, lines and code background instead of your colors – adjust text, background or surface colors to use your own.'));
  }
  // Check the accent against the backgrounds it actually lands on:
  // a custom palette, otherwise the theme palette in the selected color mode.
  const surfaces = [];
  if (d.custom_palette === 'yes') {
    surfaces.push(d.background_color);
  } else {
    const info = themeInfo(d.theme);
    const themePalette = info.palette || THEME_FALLBACK.palette;
    if (info.always_dark || d.color_mode === 'dark') surfaces.push((themePalette.dark || themePalette.light).bg);
    else {
      surfaces.push(themePalette.light.bg);
      if (d.color_mode === 'auto' && info.auto_follows_system) surfaces.push((themePalette.dark || themePalette.light).bg);
    }
  }
  const selectedAccent = d.custom_accent === 'yes' ? d.selected_accent : d.theme_accent;
  if (surfaces.some(bg => contrastRatio(bg, selectedAccent) < 4.5)) {
    notes.push(d.custom_accent === 'yes'
      ? tr('The custom accent has low contrast with the background and may be hard to see. It is still used exactly as chosen.')
      : tr('The theme accent is automatically adjusted for readability on the selected background.'));
  }
  el.designContrastNote.textContent = notes.length ? `${tr('Readability:')} ${notes.join(' ')}` : tr('Contrast is generally sufficient for normal text.');
  el.designContrastNote.classList.toggle('warning', notes.length > 0);
}
let designPreviewTimer = null;
let designPreviewSequence = 0;
let designPreviewController = null;
function ensureDesignPreviewFrame() {
  if (!el.designLivePreview) return null;
  let frame = el.designLivePreview.querySelector('iframe');
  if (frame) return frame;
  el.designLivePreview.innerHTML = `<div class="design-preview-status" role="status" aria-live="polite">${escapeHtml(tr('Rendering the preview locally …'))}</div><iframe title="${escapeHtml(tr('Design preview with sample content'))}" sandbox="allow-scripts" scrolling="no" tabindex="-1"></iframe>`;
  frame = el.designLivePreview.querySelector('iframe');
  return frame;
}
function updateDesignPreview() {
  if (!el.designLivePreview) return;
  const d = currentDesignValues();
  updateContrastNote(d);
  const alwaysDarkNote = document.getElementById('alwaysDarkNote');
  if (alwaysDarkNote) alwaysDarkNote.hidden = !themeInfo(d.theme).always_dark;
  renderThemeCards();
  const frame = ensureDesignPreviewFrame();
  const status = el.designLivePreview.querySelector('.design-preview-status');
  if (!frame) return;
  clearTimeout(designPreviewTimer);
  if (designPreviewController) {
    designPreviewController.abort();
    designPreviewController = null;
  }
  const sequence = ++designPreviewSequence;
  el.designLivePreview.classList.add('is-loading');
  if (status) status.textContent = tr('Rendering the preview locally …');
  const config = {
    ...collectSettings(),
    ...d,
    accent: d.selected_accent,
    // An empty title gets the website's default on the server, as on the website (F-04).
    title: el.siteTitle?.value || '',
    subtitle: el.siteSubtitle?.value || ''
  };
  delete config.selected_accent;
  delete config.theme_accent;
  delete config.muted_color;
  delete config.preview_style;
  designPreviewTimer = setTimeout(async () => {
    const controller = new AbortController();
    designPreviewController = controller;
    try {
      const response = await api('/api/design-preview', {method:'POST', signal:controller.signal, body:JSON.stringify({config, custom_css: el.customCss?.value || ''})});
      if (sequence !== designPreviewSequence) return;
      frame.srcdoc = response.html || '';
      if (status) status.textContent = tr('Design preview (sample content)');
      el.designLivePreview.classList.remove('is-error');
    } catch (error) {
      if (error && error.name === 'AbortError') return;
      if (sequence !== designPreviewSequence) return;
      frame.srcdoc = '';
      if (status) status.textContent = `${tr('The preview could not be rendered:')} ${error.message || error}`;
      el.designLivePreview.classList.add('is-error');
    } finally {
      if (designPreviewController === controller) designPreviewController = null;
      if (sequence === designPreviewSequence) el.designLivePreview.classList.remove('is-loading');
    }
  }, 140);
}

function renderThemeCards() {
  if (!el.themePreviewCards) return;
  const selected = el.siteTheme?.value || 'werkstatt';
  const available = state.themes && state.themes.length ? state.themes : ['werkstatt'];
  const themes = THEME_ORDER.filter(name => available.includes(name)).concat(available.filter(name => !THEME_ORDER.includes(name)).sort());
  el.themePreviewCards.innerHTML = themes.map(name => {
    const info = themeInfo(name);
    const label = themeLabel(name);
    const description = themeDescription(name) || tr('custom website style');
    const palette = info.always_dark ? (info.palette?.dark || info.palette?.light) : info.palette?.light;
    const mini = palette || THEME_FALLBACK.palette.light;
    const customAccent = !!(el.customAccent && el.customAccent.checked);
    const style = `--mini-bg:${escapeHtml(mini.bg)};--mini-panel:${escapeHtml(mini.panel)};--mini-text:${escapeHtml(mini.text)};--mini-muted:${escapeHtml(mini.muted || mixHex(mini.text, mini.bg, .34))};--mini-accent:${escapeHtml(mini.accent || '#5b3f59')};--mini-custom-accent:${escapeHtml(el.siteAccent?.value || '#5b3f59')}`;
    return `<button type="button" data-theme="${escapeHtml(name)}" class="${name === selected ? 'active' : ''}">
      <span class="theme-mini theme-mini-${escapeHtml(name)} preview-${escapeHtml(info.preview_style || 'system')} ${customAccent ? 'has-custom-accent' : ''}" style="${style}" aria-hidden="true"><i></i><b></b><em></em><small></small>${customAccent ? '<span class="theme-mini-custom"></span>' : ''}</span>
      <strong>${escapeHtml(label)}</strong>
      <span>${escapeHtml(description)}</span>
    </button>`;
  }).join('');
}
function updateDirtyText() {
  state.dirty = !!(state.contentDirty || state.settingsDirty);
  document.body.classList.toggle('is-dirty', state.dirty);
  if (el.saveBtn) el.saveBtn.classList.toggle('needs-save', !!state.contentDirty);
  // Visibly highlight the settings save buttons (including Design) while there are
  // unsaved settings – making it clearly recognizable that a save is needed.
  [el.saveSiteBtn, el.saveStructureBtn, el.saveMenuBtn, el.saveWidgetsBtn].forEach(btn => btn && btn.classList.toggle('needs-save', !!state.settingsDirty));
  if (!el.stateText) return;
  if (!state.dirty) el.stateText.textContent = 'local · all saved';
  else if (state.contentDirty && state.settingsDirty) el.stateText.textContent = 'unsaved content and settings';
  else if (state.settingsDirty) el.stateText.textContent = 'unsaved settings';
  else el.stateText.textContent = 'unsaved content';
}
function setDirty(dirty = true, kind = 'content') {
  if (kind === 'settings') state.settingsDirty = dirty;
  else if (kind === 'both') { state.contentDirty = dirty; state.settingsDirty = dirty; }
  else state.contentDirty = dirty;
  updateDirtyText();
}
function setClean(kind = 'content') {
  if (kind === 'settings') state.settingsDirty = false;
  else if (kind === 'both') { state.contentDirty = false; state.settingsDirty = false; }
  else state.contentDirty = false;
  updateDirtyText();
}
// An address made from a name, as the server makes it: with its letters (state.slugLetters) - "Łódź" is
// "lodz", not "odz" - and without what is left outside ASCII (AP-2).
function slugSegment(text) {
  let value = String(text || '').trim().toLowerCase();
  for (const [letter, written] of Object.entries(state.slugLetters || {'ä':'ae', 'ö':'oe', 'ü':'ue', 'ß':'ss'})) value = value.replaceAll(letter, written);
  return value.normalize('NFKD').replace(/[^\x00-\x7f]/g, '').replace(/[^a-z0-9]+/g, '-').replace(/^-+|-+$/g, '').slice(0, 150).replace(/-+$/, '');
}
// SHA-256 of a text, as hexadecimal digits.
function sha256Hex(text) {
  const bytes = Array.from(new TextEncoder().encode(text)), bits = bytes.length * 8, K = [], H = [];
  const fraction = x => ((x - Math.floor(x)) * 4294967296) | 0, rotr = (x, n) => (x >>> n) | (x << (32 - n));
  for (let n = 2, count = 0; count < 64; n += 1) {
    let prime = true;
    for (let d = 2; d * d <= n; d += 1) if (n % d === 0) { prime = false; break; }
    if (prime) { if (count < 8) H[count] = fraction(Math.sqrt(n)); K[count] = fraction(Math.cbrt(n)); count += 1; }
  }
  bytes.push(0x80);
  while (bytes.length % 64 !== 56) bytes.push(0);
  for (let shift = 56; shift >= 0; shift -= 8) bytes.push(Math.floor(bits / 2 ** shift) & 255);
  for (let at = 0; at < bytes.length; at += 64) {
    const w = [];
    for (let i = 0; i < 64; i += 1) w[i] = i < 16 ? (bytes[at + 4 * i] << 24) | (bytes[at + 4 * i + 1] << 16) | (bytes[at + 4 * i + 2] << 8) | bytes[at + 4 * i + 3]
      : (w[i - 16] + (rotr(w[i - 15], 7) ^ rotr(w[i - 15], 18) ^ (w[i - 15] >>> 3)) + w[i - 7] + (rotr(w[i - 2], 17) ^ rotr(w[i - 2], 19) ^ (w[i - 2] >>> 10))) | 0;
    let [a, b, c, d, e, f, g, h] = H;
    for (let i = 0; i < 64; i += 1) {
      const t1 = (h + (rotr(e, 6) ^ rotr(e, 11) ^ rotr(e, 25)) + ((e & f) ^ (~e & g)) + K[i] + w[i]) | 0;
      const t2 = ((rotr(a, 2) ^ rotr(a, 13) ^ rotr(a, 22)) + ((a & b) ^ (a & c) ^ (b & c))) | 0;
      h = g; g = f; f = e; e = (d + t1) | 0; d = c; c = b; b = a; a = (t1 + t2) | 0;
    }
    [a, b, c, d, e, f, g, h].forEach((value, i) => { H[i] = (H[i] + value) | 0; });
  }
  return H.map(value => (value >>> 0).toString(16).padStart(8, '0')).join('');
}
// The address made from a title. One without a letter an address can hold - "日本語" - gets the address the
// server gives it, a short digest of the title: "eintrag" was offered here and "beitrag-77710aed" made there (AP-8).
function slugFromTitle(text) {
  const made = slugSegment(text), raw = String(text || '').normalize('NFC').trim();
  return made || (raw ? 'beitrag-' + sha256Hex(raw).slice(0, 8) : tr('entry'));
}
function slugPathFromTitle(text, fallback = 'bereich') {
  const parts = String(text || '').trim().replaceAll('\\', '/').split('/').map(part => part.trim()).filter(part => part && part !== '.' && part !== '..').map(slugSegment).filter(Boolean);
  return (parts.join('/').slice(0, 240).replace(/^\/+|\/+$/g, '')) || slugSegment(fallback) || 'bereich';
}


function enhancePanelTabs(panel, defaultIndex = 0) {
  if (!panel || panel.dataset.tabsEnhanced === 'yes') return;
  const isTabHeading = node => node.tagName === 'H3' || Boolean(node.classList?.contains('panel-tab-head'));
  const headings = Array.from(panel.children).filter(isTabHeading);
  if (headings.length < 2) return;
  panel.dataset.tabsEnhanced = 'yes';

  const nodes = Array.from(panel.childNodes);
  const firstHeading = headings[0];
  const firstIndex = nodes.indexOf(firstHeading);
  const intro = document.createElement('div');
  intro.className = 'panel-tab-intro';

  for (const node of nodes.slice(0, firstIndex)) {
    intro.appendChild(node);
  }

  const tabbar = document.createElement('div');
  tabbar.className = 'panel-tabs';
  tabbar.setAttribute('role', 'tablist');

  const pages = [];
  let current = null;
  for (const node of Array.from(panel.childNodes)) {
    if (isTabHeading(node)) {
      current = document.createElement('section');
      current.className = 'panel-tab-page';
      current.dataset.tabTitle = (node.tagName === 'H3' ? node : node.querySelector('h3') || node).textContent.trim();
      pages.push(current);
      current.appendChild(node);
      continue;
    }
    if (current) current.appendChild(node);
  }

  panel.innerHTML = '';
  if (intro.childNodes.length) panel.appendChild(intro);
  panel.appendChild(tabbar);
  for (const page of pages) panel.appendChild(page);

  const baseId = panel.id || `panel-${Math.random().toString(36).slice(2)}`;
  if (!panel.id) panel.id = baseId;
  pages.forEach((page, index) => {
    const button = document.createElement('button');
    const tabId = `${baseId}-tab-${index}`;
    const pageId = `${baseId}-page-${index}`;
    button.type = 'button';
    button.id = tabId;
    button.className = 'panel-tab-button';
    button.textContent = page.dataset.tabTitle || `Bereich ${index + 1}`;
    button.setAttribute('role', 'tab');
    button.setAttribute('aria-controls', pageId);
    button.addEventListener('keydown', ev => handlePanelTabKeydown(panel, index, ev));
    page.id = pageId;
    page.setAttribute('role', 'tabpanel');
    page.setAttribute('aria-labelledby', tabId);
    button.addEventListener('click', () => activatePanelTab(panel, index));
    tabbar.appendChild(button);
  });

  activatePanelTab(panel, defaultIndex);
}


function handlePanelTabKeydown(panel, index, ev) {
  const keys = ['ArrowRight', 'ArrowDown', 'ArrowLeft', 'ArrowUp', 'Home', 'End'];
  if (!keys.includes(ev.key)) return;
  const buttons = Array.from(panel.querySelectorAll(':scope > .panel-tabs > .panel-tab-button'));
  if (!buttons.length) return;
  ev.preventDefault();
  let next = index;
  if (ev.key === 'ArrowRight' || ev.key === 'ArrowDown') next = (index + 1) % buttons.length;
  if (ev.key === 'ArrowLeft' || ev.key === 'ArrowUp') next = (index - 1 + buttons.length) % buttons.length;
  if (ev.key === 'Home') next = 0;
  if (ev.key === 'End') next = buttons.length - 1;
  activatePanelTab(panel, next);
  buttons[next]?.focus();
}

function activatePanelTab(panel, index) {
  const pages = Array.from(panel.querySelectorAll(':scope > .panel-tab-page'));
  const buttons = Array.from(panel.querySelectorAll(':scope > .panel-tabs > .panel-tab-button'));
  pages.forEach((page, i) => {
    const active = i === index;
    page.classList.toggle('active', active);
    page.hidden = !active;
  });
  buttons.forEach((button, i) => {
    const active = i === index;
    button.classList.toggle('active', active);
    button.setAttribute('aria-selected', active ? 'true' : 'false');
    button.tabIndex = active ? 0 : -1;
  });
}

function setupPanelSaveBars() {
  const entries = [
    {
      panel: el.designPanel,
      title: 'Design',
      description: 'Manage the appearance of the website and the Werkstatt interface',
      button: el.saveSiteBtn,
      buttonLabel: 'Save design'
    },
    {
      panel: el.structurePanel,
      title: 'Structure',
      description: 'Manage URLs, index pages, archive and feed',
      button: el.saveStructureBtn,
      buttonLabel: 'Save structure'
    },
    {
      panel: el.menuPanel,
      title: 'Menus',
      description: 'Manage header, footer and widget menu',
      button: el.saveMenuBtn,
      buttonLabel: 'Save menus'
    },
    {
      panel: el.widgetsPanel,
      title: 'Widgets',
      description: 'Manage sidebar modules and widget content',
      button: el.saveWidgetsBtn,
      buttonLabel: 'Save widgets'
    },
    {
      panel: el.resetPanel,
      title: 'Reset',
      description: 'Reset Werkstatt settings and the sample post in a controlled way'
    },
    {
      panel: el.helpPanel,
      title: 'Help',
      description: 'Look up starting, publishing, backups, imports and troubleshooting'
    },
    {
      panel: el.aboutPanel,
      title: 'About',
      description: 'Information about Werkstatt, version, license and local mode'
    }
  ];
  for (const entry of entries) {
    const panel = entry.panel;
    if (!panel) continue;

    panel.querySelectorAll(':scope > .panel-savebar').forEach(node => node.remove());
    panel.querySelectorAll(':scope > .panel-tab-intro').forEach(node => node.remove());

    let head = panel.querySelector(':scope > .panel-workspace-head');
    if (!head) {
      head = document.createElement('div');
      head.className = 'panel-workspace-head';
      panel.prepend(head);
    }

    const actions = entry.button
      ? `<div class="workspace-actions"></div>`
      : `<div class="workspace-actions" hidden></div>`;

    head.innerHTML = `<div class="workspace-title"><strong>${entry.title}</strong><span>${entry.description}</span></div>${actions}`;

    if (entry.button) {
      entry.button.classList.add('panel-head-button');
      entry.button.textContent = entry.buttonLabel || entry.button.textContent;
      head.querySelector('.workspace-actions').appendChild(entry.button);
    }
  }
}



function wrapPlainPanelContent(panel) {
  if (!panel || panel.dataset.contentWrapped === 'yes') return;
  if (panel.dataset.tabsEnhanced === 'yes') return;
  const head = panel.querySelector(':scope > .panel-workspace-head');
  if (!head) return;
  const wrap = document.createElement('div');
  wrap.className = 'panel-plain-content';
  for (const node of Array.from(panel.childNodes)) {
    if (node === head) continue;
    wrap.appendChild(node);
  }
  panel.appendChild(wrap);
  panel.dataset.contentWrapped = 'yes';
}

function setupWorkspaceLayout() {
  if (!el.workspacePane) return;
  if (!$('#overviewHost')) {
    const host = document.createElement('div');
    host.id = 'overviewHost';
    el.workspacePane.appendChild(host);
  }
  for (const panel of [el.structurePanel, el.designPanel, el.tagsPanel, el.menuPanel, el.widgetsPanel, el.importPanel, el.safetyPanel, el.trashPanel, el.resetPanel, el.helpPanel, el.aboutPanel]) {
    if (panel && panel.parentElement !== el.workspacePane) el.workspacePane.appendChild(panel);
  }
  enhancePanelTabs(el.designPanel);
  enhancePanelTabs(el.structurePanel);
  enhancePanelTabs(el.menuPanel);
  setupPanelSaveBars();
  for (const panel of [el.widgetsPanel, el.resetPanel, el.helpPanel, el.aboutPanel]) wrapPlainPanelContent(panel);
}

function overviewHost() {
  let host = $('#overviewHost');
  if (!host && el.workspacePane) {
    host = document.createElement('div');
    host.id = 'overviewHost';
    el.workspacePane.prepend(host);
  }
  return host;
}

// Leaving the editor ends this opening of it: answers still on their way to
// it (opening, saving, preview) no longer fill the editor.
function closeEditorState() {
  state.editorEntry += 1;
  state.currentSlug = null;
  state.originalSlug = null;
}

async function navigateToPanel(name) {
  if (document.body.classList.contains('editor-mode') && state.contentDirty) {
    const leave = await confirmDialog('Unsaved changes', 'The open entry has unsaved changes. They will be lost if you leave.', 'Leave');
    if (!leave) return;
    setClean('content');
  }
  closeEditorState();
  switchPanel(name);
}

function setEditorDetailsExpanded(expanded) {
  const active = !!expanded && document.body.classList.contains('editor-mode');
  state.editorDetailsExpanded = active;
  if (el.editorDetailsPanel) el.editorDetailsPanel.hidden = !active;
  if (el.editorDetailsBtn) {
    el.editorDetailsBtn.setAttribute('aria-expanded', active ? 'true' : 'false');
    el.editorDetailsBtn.textContent = active ? 'Close details' : 'Details';
  }
}

function toggleEditorDetails() {
  if (!document.body.classList.contains('editor-mode')) return;
  setEditorDetailsExpanded(!state.editorDetailsExpanded);
}

function setEditorActionsEnabled(enabled) {
  if (el.editorDetailsBtn) el.editorDetailsBtn.disabled = !enabled;
  if (!enabled) setEditorDetailsExpanded(false);
  if (el.previewBtn) el.previewBtn.disabled = !enabled;
  if (el.zenBtn) el.zenBtn.disabled = !enabled;
  if (el.previewBtn) {
    el.previewBtn.title = enabled ? 'Show or hide the editor preview' : 'Preview is only available in the editor';
    el.previewBtn.textContent = enabled ? (state.editorPreviewVisible ? 'Preview off' : 'Preview on') : 'Preview';
  }
  if (el.zenBtn) el.zenBtn.title = enabled ? 'Enable distraction-free writing mode' : 'Zen mode is only available in the editor';
}

function applyEditorPreviewPreference() {
  const enabled = !!state.editorPreviewVisible;
  document.body.classList.toggle('preview-disabled', !enabled);
  if (el.previewPane) el.previewPane.hidden = !enabled || !document.body.classList.contains('editor-mode');
  setEditorActionsEnabled(document.body.classList.contains('editor-mode'));
}

function toggleEditorPreview() {
  if (!document.body.classList.contains('editor-mode')) {
    toast('Preview is only available in the editor.', true);
    return;
  }
  state.editorPreviewVisible = !state.editorPreviewVisible;
  applyEditorPreviewPreference();
  if (state.editorPreviewVisible) previewCurrent(false);
}

function scheduleEditorPreview() {
  if (!document.body.classList.contains('editor-mode') || !state.editorPreviewVisible) return;
  clearTimeout(state.previewTimer);
  state.previewTimer = setTimeout(() => previewCurrent(false), 450);
}

function switchPanel(name) {
  state.currentPanel = name;
  const workspaceTabs = ['structure', 'design', 'tags', 'menu', 'widgets', 'import', 'safety', 'trash', 'reset', 'help', 'about'];
  for (const p of ['posts','pages','structure','design','tags','menu','widgets','media','import','safety','trash','reset','help','about']) {
    const tab = el[p + 'Tab'];
    const active = name === p;
    tab.classList.toggle('active', active);
    if (active) tab.setAttribute('aria-current', 'page'); else tab.removeAttribute('aria-current');
    if (el[p + 'Panel']) el[p + 'Panel'].classList.remove('active');
  }
  const contentOverview = ['posts', 'pages'].includes(name);
  const workspaceMode = workspaceTabs.includes(name) || contentOverview;
  const mediaMode = name === 'media';
  document.body.classList.toggle('workspace-mode', workspaceMode);
  document.body.classList.toggle('media-mode', mediaMode);
  document.body.classList.remove('editor-mode', 'content-mode', 'preview-disabled');
  if (document.body.classList.contains('zen')) toggleZen(true);
  if (el.browserPane) el.browserPane.hidden = true;
  if (el.workspacePane) el.workspacePane.hidden = !workspaceMode;
  if (el.mediaWorkspace) el.mediaWorkspace.hidden = !mediaMode;
  if (el.editorPane) el.editorPane.hidden = true;
  if (el.previewPane) el.previewPane.hidden = true;
  const host = overviewHost();
  if (host) host.hidden = !contentOverview;
  if (contentOverview) renderContentOverview(name);
  if (workspaceTabs.includes(name) && el[name + 'Panel']) {
    if (host) host.hidden = true;
    el[name + 'Panel'].classList.add('active');
  }
  if (name === 'import') renderImport();
  if (name === 'safety') renderSafety();
  if (name === 'trash') renderTrash();
  // Drawn when opened, like the trash: deleting a post left its category in the list (W110-02).
  if (name === 'tags') renderTags();
  if (mediaMode) renderMedia();
  if (el.workspacePane) el.workspacePane.scrollTop = 0;
  if (el.mediaWorkspace) el.mediaWorkspace.scrollTop = 0;
  window.scrollTo({top: 0, left: 0, behavior: 'auto'});
  setEditorActionsEnabled(false);
}

function showEditor(type) {
  state.editorPreviewVisible = false;
  const name = type === 'page' ? 'pages' : 'posts';
  state.currentPanel = name;
  for (const p of ['posts','pages','structure','design','tags','menu','widgets','media','import','safety','trash','reset','help','about']) {
    const tab = el[p + 'Tab'];
    const active = p === name;
    tab.classList.toggle('active', active);
    if (active) tab.setAttribute('aria-current', 'page'); else tab.removeAttribute('aria-current');
    if (el[p + 'Panel']) el[p + 'Panel'].classList.remove('active');
  }
  const host = overviewHost();
  if (host) host.hidden = true;
  document.body.classList.remove('workspace-mode', 'media-mode', 'content-mode');
  document.body.classList.add('editor-mode');
  if (el.browserPane) el.browserPane.hidden = true;
  if (el.workspacePane) el.workspacePane.hidden = true;
  if (el.mediaWorkspace) el.mediaWorkspace.hidden = true;
  if (el.editorPane) el.editorPane.hidden = false;
  setEditorDetailsExpanded(false);
  setEditorActionsEnabled(true);
  // The date field lies under Details, and with an unreadable date it is the one to fill in.
  // With Details open the page is long enough to stay scrolled like the list it came from.
  if (state.editorDateUnreadable && !el.date.value) { setEditorDetailsExpanded(true); window.scrollTo(0, 0); }
  applyEditorPreviewPreference();
}

// "System" follows the system's light or dark setting (F-02). The stylesheet
// knows light and dark; the choice is resolved here and kept up to date.
const studioDarkQuery = window.matchMedia ? window.matchMedia('(prefers-color-scheme: dark)') : null;
let studioModeChoice = 'dark';
function applyStudioMode(mode) {
  studioModeChoice = mode || 'dark';
  document.body.dataset.studioMode = studioModeChoice === 'auto' ? (studioDarkQuery?.matches ? 'dark' : 'light') : studioModeChoice;
}
studioDarkQuery?.addEventListener('change', () => { if (studioModeChoice === 'auto') applyStudioMode('auto'); });
function refreshThemeSelectOptions() {
  if (!el.siteTheme) return;
  const selected = el.siteTheme.value || (state.site && state.site.theme) || 'werkstatt';
  const available = state.themes && state.themes.length ? state.themes : ['werkstatt'];
  const themesForSelect = THEME_ORDER.filter(name => available.includes(name)).concat(available.filter(name => !THEME_ORDER.includes(name)).sort());
  el.siteTheme.innerHTML = '';
  for (const theme of themesForSelect) {
    const opt = document.createElement('option');
    opt.value = theme;
    opt.textContent = themeLabel(theme);
    el.siteTheme.appendChild(opt);
  }
  el.siteTheme.value = selected;
}
function invalidateDerivedChecks(renderNow = false) {
  state.projectCheck = null;
  state.stabilityCheck = null;
  state.fullRunCheck = null;
  if (renderNow && state.currentPanel === 'safety' && typeof renderSafety === 'function') renderSafety();
}
function clearProjectReplacementUiState() {
  state.projectVersion += 1;
  invalidateDerivedChecks(false);
  state.overviewPage = {posts: 1, pages: 1};
  state.overviewSearch = {posts: '', pages: ''};
  state.overviewStatus = {posts: 'all', pages: 'all'};
  state.overviewSelection = {posts: [], pages: []};
  state.trashSelection = [];
  state.trashSearch = '';
  state.trashType = 'all';
  state.taxonomySelection = {categories: [], tags: []};
  state.taxonomySearch = '';
  state.selectedMediaUrl = null;
  state.reportDetail = null;
  state.reportDetailSearch = '';
  state.importPreview = null;
  state.importResult = null;
  state.importConflictManual = {};
  state.importConflictPage = 1;
  state.importDetailPage = {items: 1, media: 1, ignored: 1, ignoredTypes: 1, missingMedia: 1};
  state.importDetailSearch = '';
  state.importDetailFilter = 'all';
  if (el.postSearch) el.postSearch.value = '';
  if (el.mediaSearch) el.mediaSearch.value = '';
  if (el.mediaFilter) el.mediaFilter.value = 'all';
  if (el.mediaDetail?.open) el.mediaDetail.close();
  closeEditorState();
  clearEditorAfterProjectReset();
  setClean('content');
  setClean('settings');
}

function applyStudioLanguage(langValue) {
  // '' = never selected / old projects. The default display language is English.
  const lang = langValue === 'de' ? 'de' : 'en';
  if (window.WerkstattI18n) window.WerkstattI18n.setLang(lang);
  invalidateDerivedChecks(false);
  refreshLanguageSensitiveViews();
}

function refreshLanguageSensitiveViews() {
  // The language switch must not overwrite unsaved form values in Design,
  // Menus or Widgets. Only display and date areas are re-rendered, so open
  // input fields are preserved.
  if (typeof refreshThemeSelectOptions === 'function') refreshThemeSelectOptions();
  if (typeof renderThemeCards === 'function') renderThemeCards();
  if (typeof updateDesignPreview === 'function') updateDesignPreview();
  if (typeof renderAboutInfo === 'function') renderAboutInfo();
  if (typeof renderPosts === 'function') renderPosts();
  if (typeof renderPages === 'function') renderPages();
  if (state.currentPanel === 'posts' || state.currentPanel === 'pages') renderContentOverview(state.currentPanel);
  if (state.currentPanel === 'media') renderMedia();
  if (state.currentPanel === 'trash') renderTrash();
  if (state.currentPanel === 'safety') renderSafety();
  if (state.currentPanel === 'import') renderImport();
  if (state.currentPanel === 'tags') renderTags();
  if (state.currentPanel === 'structure') renderStructurePreview();
}
async function saveStudioLanguage(langValue) {
  try {
    await api('/api/save-site', { method: 'POST', body: JSON.stringify({ site: { studio_language: langValue } }) });
    if (state.site) state.site.studio_language = langValue;
  } catch (err) { toast(err.message, true); }
}
const SETUP_TEXTS = {
  de: {
    back: '← Zurück', title: 'Projekt anlegen', intro: 'Wie möchtest du beginnen?',
    emptyTitle: 'Leeres Projekt',
    emptyText: 'Empfohlen. Keine Beiträge, Seiten, Kategorien, Tags, Menüpunkte oder Widgets.',
    sampleTitle: 'Beispielprojekt',
    sampleText: 'Enthält einen Beispielbeitrag, drei Entwurfsseiten, Beispiel-Tags, Menüs und eine sichtbare Seitenleiste mit zwei Widgets.',
    note: 'Die gewählte Sprache bestimmt Oberfläche, Website-Standardwerte und – beim Beispielprojekt – alle Beispieldaten.',
    create: 'Projekt anlegen', busy: 'Projekt wird angelegt …'
  },
  en: {
    back: '← Back', title: 'Create project', intro: 'How would you like to start?',
    emptyTitle: 'Empty project',
    emptyText: 'Recommended. No posts, pages, categories, tags, menu items or widgets.',
    sampleTitle: 'Sample project',
    sampleText: 'Includes one sample post, three draft pages, sample tags, menus and a visible sidebar with two widgets.',
    note: 'The selected language controls the interface, website defaults and – for the sample project – all sample data.',
    create: 'Create project', busy: 'Creating project …'
  }
};

function updateProjectSetupLanguage(langValue) {
  const lang = langValue === 'de' ? 'de' : 'en';
  const text = SETUP_TEXTS[lang];
  el.setupBackBtn.textContent = text.back;
  el.setupProjectTitle.textContent = text.title;
  el.setupProjectIntro.textContent = text.intro;
  el.setupEmptyTitle.textContent = text.emptyTitle;
  el.setupEmptyText.textContent = text.emptyText;
  el.setupSampleTitle.textContent = text.sampleTitle;
  el.setupSampleText.textContent = text.sampleText;
  el.setupProjectNote.textContent = text.note;
  el.setupCreateBtn.textContent = text.create;
}

async function initializeFirstProject(langValue, profileValue) {
  const lang = langValue === 'de' ? 'de' : 'en';
  const profile = profileValue === 'sample' ? 'sample' : 'empty';
  return api('/api/setup-project', {
    method: 'POST',
    body: JSON.stringify({language: lang, profile})
  });
}

function maybeShowLanguageSetup() {
  // A damaged project with content cannot be set up again; the recovery notice
  // and the backups must stay reachable instead of a dialog that cannot close.
  if (!el.langSetup || state.site?.setup_completed === 'yes' || state.setupBlocked) return;
  el.langSetup.hidden = false;
  syncInterfaceInert();
  el.setupLanguageStep.hidden = false;
  el.setupProjectStep.hidden = true;
  setTimeout(() => el.setupLanguageStep.querySelector('[data-lang-choice="en"]')?.focus(), 0);
  if (el.langSetup.dataset.bound === 'yes') return;
  el.langSetup.dataset.bound = 'yes';
  let selectedLanguage = 'en';

  el.langSetup.querySelectorAll('[data-lang-choice]').forEach(btn => {
    btn.addEventListener('click', () => {
      selectedLanguage = btn.getAttribute('data-lang-choice') === 'de' ? 'de' : 'en';
      applyStudioLanguage(selectedLanguage);
      updateProjectSetupLanguage(selectedLanguage);
      el.setupLanguageStep.hidden = true;
      el.setupProjectStep.hidden = false;
      el.setupProjectStep.querySelector('input[name="setupProfile"][value="empty"]').checked = true;
      setTimeout(() => el.setupProjectStep.querySelector('input[name="setupProfile"]')?.focus(), 0);
    });
  });

  el.setupBackBtn.addEventListener('click', () => {
    el.setupProjectStep.hidden = true;
    el.setupLanguageStep.hidden = false;
    applyStudioLanguage('en');
    setTimeout(() => el.setupLanguageStep.querySelector('[data-lang-choice="en"]')?.focus(), 0);
  });

  el.setupCreateBtn.addEventListener('click', async () => {
    const profile = el.setupProjectStep.querySelector('input[name="setupProfile"]:checked')?.value || 'empty';
    const text = SETUP_TEXTS[selectedLanguage];
    const controls = Array.from(el.langSetup.querySelectorAll('button, input'));
    controls.forEach(node => { node.disabled = true; });
    el.setupCreateBtn.textContent = text.busy;
    try {
      await initializeFirstProject(selectedLanguage, profile);
      await loadState();
      el.langSetup.hidden = true;
      syncInterfaceInert();
      switchPanel('posts');
      toast(profile === 'sample' ? 'Sample project created.' : 'Empty project created.');
    } catch (err) {
      toast(err.message, true);
      el.setupCreateBtn.textContent = text.create;
      controls.forEach(node => { node.disabled = false; });
    }
  });
}

async function changeStudioLanguage(langValue) {
  const target = langValue === 'de' ? 'de' : 'en';
  const previous = state.site?.studio_language === 'de' ? 'de' : 'en';
  if (target === previous) {
    applyStudioLanguage(target);
    return;
  }
  applyStudioLanguage(target);
  // In the settings queue: a settings save sent before must not bring the old
  // language back after this one (N-03).
  await runInSettingsQueue(() => saveStudioLanguage(target));

  // Nach dem Sprachwechsel servererzeugte Texte frisch in der neuen
  // Fetch the backend language. Client-side language-dependent views have
  // already been re-rendered by applyStudioLanguage() via
  // refreshLanguageSensitiveViews(). With unsaved settings changes the fetch
  // is skipped so fillSettings() does not overwrite open form values.
  if (!state.settingsDirty) {
    try { await loadState(); } catch (err) { toast(err.message, true); }
  }

  let preview = null;
  try {
    preview = await api('/api/sample-localization', {
      method: 'POST',
      body: JSON.stringify({language: target, apply: false})
    });
  } catch (err) {
    toast(err.message, true);
    return;
  }
  if (!preview.available) return;

  // Only exactly known, unchanged Werkstatt sample values can follow the interface
  // language, and only after an explicit question, as Help and README promise.
  // Own and edited content is already excluded on the server side.
  const switchSample = await confirmDialog(
    'Switch the sample content too?',
    'This project still contains unchanged Werkstatt sample content. Should it follow the new interface language? This changes the unchanged sample texts and their addresses, tags, menus, widgets, the website title and the website language. Your own and edited content stays as it is.',
    'Switch sample content'
  );
  const settled = switchSample && await settleUnsavedChanges('Switch sample content with unsaved changes?', 'Switching loads the project anew. Save the unsaved changes first, or discard them?');
  if (!settled) {
    toast('Only the interface language was changed.');
    return;
  }
  const settledNow = await settleBeforeReplacing(settled, 'Switch sample content with unsaved changes?', 'Switching loads the project anew. Save the unsaved changes first, or discard them?');
  if (!settledNow) {
    toast('Only the interface language was changed.');
    return;
  }
  try {
    // Also in the settings queue: a settings save still waiting would otherwise
    // set the switched title, menus and website language back (N-03).
    await runInSettingsQueue(async () => {
      const data = await api('/api/sample-localization', {
        method: 'POST',
        body: JSON.stringify({language: target, apply: true})
      });
      await loadState();
      if (settledNow === 'discard') setClean('both');
      if (el.studioLanguage) el.studioLanguage.value = target;
      if (Array.isArray(data.skipped_collisions) && data.skipped_collisions.length) {
        toast('Some sample paths could not be switched because user data already exists.', true);
      } else {
        toast(data.changed ? 'Unchanged sample content was switched.' : 'No unchanged sample content was found.');
      }
    });
  } catch (err) {
    toast(err.message, true);
  }
}

function applyZenSettings() { document.body.dataset.zenWidth = el.zenWidth?.value || state.site.zen_width || 'normal'; document.body.dataset.zenFont = el.zenFontSize?.value || state.site.zen_font_size || 'normal'; }

function localDateTimeValue(date = new Date()) {
  const local = new Date(date.getTime() - date.getTimezoneOffset() * 60000);
  return local.toISOString().slice(0, 16);
}
function normalizeDateTimeInput(value) {
  let raw = String(value || '').trim();
  if (!raw) return '';
  raw = raw.replace(' ', 'T');
  if (/^\d{4}-\d{2}-\d{2}$/.test(raw)) raw += 'T00:00';
  return raw.slice(0, 16);
}
function uiLanguage() {
  return (window.WerkstattI18n && window.WerkstattI18n.getLang && window.WerkstattI18n.getLang()) || ((state.site && state.site.studio_language === 'de') ? 'de' : 'en');
}
function displayDateTimeForUi(value) {
  const normalized = normalizeDateTimeInput(value);
  if (!normalized) return 'Not saved yet';
  const [datePart, timePart = '00:00'] = normalized.split('T');
  const [y, m, d] = datePart.split('-');
  return uiLanguage() === 'en' ? `${y}-${m}-${d}, ${timePart}` : `${d}.${m}.${y}, ${timePart} Uhr`;
}
function updateModifiedDisplay(value) {
  if (el.modifiedDisplay) el.modifiedDisplay.textContent = value ? displayDateTimeForUi(value) : 'Not saved yet';
}

function updateTypeUi() {
  const isPage = state.currentType === 'page';
  el.editorTypeLabel.textContent = isPage ? 'Page' : 'Post';
  document.body.classList.toggle('editing-page', isPage);
  document.body.classList.toggle('editing-post', !isPage);
  if (el.seoDetailsSummary) el.seoDetailsSummary.textContent = isPage ? 'SEO and page options' : 'SEO';
  if (el.editorDetailsPanel) el.editorDetailsPanel.setAttribute('aria-label', isPage ? 'Page details' : 'Post details');
  if (el.editorDetailsBtn) el.editorDetailsBtn.title = isPage ? 'Show or hide page details' : 'Show or hide post details';
}


function renderAboutInfo() {
  const info = state.about || {};
  const startup = state.startup || {};
  const setText = (id, value) => {
    const node = document.getElementById(id);
    if (node) node.textContent = value || '—';
  };
  const localUrl = startup.url || (info.host ? `http://${info.host}:${startup.port || info.preferred_port || 7070}` : '');
  setText('aboutVersionValue', info.version || state.version || '');
  setText('aboutHostValue', localUrl || info.host || '127.0.0.1');
  setText('aboutLicenseValue', info.license || 'GNU Affero General Public License v3.0');
  setText('aboutLicenseFile', info.license_file || 'LICENSE');
  setText('aboutCopyrightValue', info.copyright || '© 2026 Jools');
  setText('aboutProjectName', info.project_name || startup.project_name || '');
  setText('aboutProjectPath', info.project_path || startup.project_path || '');
  setText('aboutProgramPath', info.program_path || '');
  setText('aboutContentPath', info.content_path || '');
  setText('aboutPagesPath', info.pages_path || '');
  setText('aboutMediaPath', info.media_path || '');
  setText('aboutImagesPath', info.images_path || '');
  setText('aboutDownloadsPath', info.downloads_path || '');
  setText('aboutOutputPath', info.output_path || '');
  setText('aboutBackupsPath', info.backups_path || '');
  setText('aboutTrashPath', info.trash_path || '');
  const packageFiles = Number(info.package_files || 0);
  setText('aboutPackageFiles', packageFiles ? trf(packageFiles === 1 ? '1 file' : '{n} files', {n: packageFiles}) : '');
  setText('aboutPythonValue', info.python ? `Python ${info.python}` : '');
  setText('aboutPythonRequirementValue', info.python_requirement || 'Python 3.12 or newer');
  setText('aboutDependenciesValue', info.dependencies || 'No pip or npm packages; Python standard library and bundled local web files.');
  setText('aboutOnlineAssetsValue', info.online_assets || 'No automatically loaded online assets.');
  setText('aboutReadmeFile', info.readme_file || 'README.md');
  setText('aboutOutputValue', info.output || 'static website');
  setText('aboutTargetValue', info.target || 'Linux, macOS and Windows');
  setText('aboutSystemValue', info.system || startup.system || '');
  setText('aboutArchitectureValue', info.architecture || '');
  setText('aboutLocalUrlValue', localUrl);
  setText('aboutPortValue', startup.port || info.preferred_port || '');
  setText('aboutStartedAtValue', startup.started_at || '');
  setText('helpLocalAddress', localUrl || 'http://127.0.0.1:7070');
  setText('aboutModeValue', info.mode || 'lokal');
  const localLink = document.getElementById('aboutLocalUrlValue');
  if (localLink) {
    localLink.href = localUrl || '#';
    localLink.target = '_blank';
    localLink.rel = 'noopener';
  }
  const website = document.getElementById('aboutWebsiteValue');
  if (website) {
    website.textContent = info.website || 'kjojo.de';
    website.href = info.website_url || 'https://kjojo.de';
    website.target = '_blank';
    website.rel = 'nofollow noopener noreferrer';
  }
}

async function copyAboutValue(button) {
  const target = document.getElementById(button?.dataset?.copyAbout || '');
  const value = (target?.textContent || '').trim();
  if (!value || value === '—') {
    toast('No value to copy.', true);
    return;
  }
  try {
    if (!navigator.clipboard?.writeText) throw new Error('clipboard unavailable');
    await navigator.clipboard.writeText(value);
  } catch {
    const helper = document.createElement('textarea');
    helper.value = value;
    helper.setAttribute('readonly', '');
    helper.style.position = 'fixed';
    helper.style.opacity = '0';
    document.body.appendChild(helper);
    helper.select();
    const copied = document.execCommand('copy');
    helper.remove();
    if (!copied) {
      toast('The value could not be copied.', true);
      return;
    }
  }
  toast('Value copied.');
}

async function loadState() {
  const data = await api('/api/state');
  state.site = data.site || {}; state.slugLetters = data.slug_letters || state.slugLetters; state.themeCatalog = data.theme_catalog || []; state.themeProblems = data.theme_problems || []; state.version = data.version || ''; state.about = data.about || {}; state.startup = data.startup || {}; if (el.versionBadge && data.version) el.versionBadge.textContent = data.version; state.structure = data.structure || []; state.themes = data.themes || []; state.posts = data.posts || []; state.pages = data.pages || []; state.tags = data.tags || []; state.categories = data.categories || []; state.media = data.media || []; state.trash = data.trash || []; state.safety = data.safety || state.safety;
  el.customCss.value = data.custom_css || '';
  state.stateErrors = Array.isArray(data.state_errors) ? data.state_errors : [];
  state.setupBlocked = data.setup_blocked === true;
  renderStateWarning();
  fillSettings(); renderStructurePreview(); renderPosts(); renderPages(); renderTags(); renderMenuEditor(); renderWidgetEditor(); renderMedia(); renderSafety(); renderAboutInfo(); updateCounters();
  rememberSettingsBase();
  state.lastBuild = typeof data.last_build === 'string' ? data.last_build : '';
  noteDueScheduledPosts();
}
// The settings as this window drew them from the server. A save sends them
// along, and the server writes only the fields changed since: a window opened
// before another one saved wrote its older settings and stylesheet back over
// the newer ones (F01).
function rememberSettingsBase(site = collectSettings(), customCss = el.customCss.value) {
  state.settingsBase = {site: JSON.parse(JSON.stringify(site)), custom_css: customCss};
}
// The base a save sends. For a menu and the widgets it is what their rows were drawn from, without the rows
// this window moved to the trash since: the rows follow the server when a link moves with its page, and the
// base remembered before named rows the server no longer had - the server then took this window's own
// save as the save of a second window working against the first (AP-7). Never more than the rows show:
// taken from the server's answer to the trash button, the base held a row another window had added
// meanwhile and this one never showed, and the next save here removed it (AP-13).
function settingsBaseToSend() {
  const site = {...state.settingsBase.site};
  for (const [listEl, key] of [[el.menuList, 'menu'], [el.footerMenuList, 'footer_menu'], [el.widgetMenuList, 'widget_menu'], [el.widgetList, 'widgets']]) {
    const drawn = shownListItems.get(listEl), gone = trashedSources.get(listEl);
    if (Array.isArray(drawn)) site[key] = gone ? drawn.filter((item, index) => !gone.has(index)) : drawn;
  }
  return {...state.settingsBase, site};
}

function renderStateWarning() {
  const banner = document.getElementById('stateWarning');
  if (!banner) return;
  const errors = state.stateErrors || [];
  const list = document.getElementById('stateWarningList');
  if (list) list.innerHTML = errors.map(msg => `<li>${escapeHtml(String(msg))}</li>`).join('');
  banner.hidden = errors.length === 0;
}

function renderPosts() {
  const term = el.postSearch.value.trim().toLowerCase(); el.postList.innerHTML = '';
  const posts = state.posts.filter(post => !term || `${post.title} ${post.summary} ${(post.tags || []).join(' ')} ${post.status} ${contentSearchStatusTerms(post)}`.toLowerCase().includes(term));
  if (!posts.length) {
    el.postList.innerHTML = term
      ? emptyState('No results', 'No posts matched your search.')
      : emptyState('No posts yet', 'Create your first post or import content via Import & migration.', '<button type="button" data-empty-new-post>Create new post</button>');
    el.postList.querySelector('[data-empty-new-post]')?.addEventListener('click', newPost);
    return;
  }
  for (const post of posts) {
    const btn = document.createElement('button'); btn.type = 'button'; btn.className = 'post-item' + (state.currentType === 'post' && post.slug === state.currentSlug ? ' active' : '');
    const dateText = post.date ? displayDateTimeLabel(post.date) : serverDisplayLabel(post.display_datetime || post.display_date || '');
    btn.innerHTML = `${userHtml(post.title, 'strong')}<span>${userHtml(dateText)} · ${escapeHtml(displayItemStatusLabel(post))} · ${userHtml((post.tags || []).join(', '))}</span>`;
    btn.addEventListener('click', () => openPost(post.slug)); el.postList.appendChild(btn);
  }
}
function renderPages() {
  el.pageList.innerHTML = '';
  if (!state.pages.length) {
    el.pageList.innerHTML = emptyState('No pages yet', 'Create fixed pages such as legal notices, privacy policy or about pages here.', '<button type="button" data-empty-new-page>Create new page</button>');
    el.pageList.querySelector('[data-empty-new-page]')?.addEventListener('click', newPage);
    return;
  }
  for (const page of state.pages) {
    const btn = document.createElement('button'); btn.type = 'button'; btn.className = 'post-item' + (state.currentType === 'page' && page.slug === state.currentSlug ? ' active' : '');
    const changedValue = (page.modified || page.date) ? displayDateTimeLabel(page.modified || page.date) : serverDisplayLabel(page.display_modified_datetime || page.display_modified || '');
    const changedText = changedValue ? ` · <span>modified</span> <span data-i18n-skip>${escapeHtml(changedValue)}</span>` : '';
    btn.innerHTML = `${userHtml(page.title, 'strong')}<span><span data-i18n-skip>/${userHtml(page.slug)}/</span> · <span>${escapeHtml(displayStatusLabel(page.status))}</span>${changedText}</span>`;
    btn.addEventListener('click', () => openPage(page.slug)); el.pageList.appendChild(btn);
  }
}

function sortItems(items, sort) {
  const key = sort?.key || 'title';
  const dir = sort?.dir === 'desc' ? -1 : 1;
  const locale = uiLanguage() === 'en' ? 'en' : 'de';
  return [...items].sort((a, b) => {
    let av = key === 'status' ? tr(displayItemStatusLabel(a)) : (a[key] ?? '');
    let bv = key === 'status' ? tr(displayItemStatusLabel(b)) : (b[key] ?? '');
    if (key === 'count') {
      const delta = (Number(av) || 0) - (Number(bv) || 0);
      if (delta) return delta * dir;
      av = a.name ?? a.title ?? '';
      bv = b.name ?? b.title ?? '';
    }
    if (Array.isArray(av)) av = av.join(', ');
    if (Array.isArray(bv)) bv = bv.join(', ');
    av = String(av).toLowerCase();
    bv = String(bv).toLowerCase();
    if (key === 'date' || key === 'modified') {
      av = av || '0000-00-00';
      bv = bv || '0000-00-00';
      // Dates have minute precision; within one minute the entry saved last
      // comes first when sorting downwards, so a new post stands on top.
      if (av === bv) return ((Number(a.saved_ms) || 0) - (Number(b.saved_ms) || 0)) * dir;
    }
    return av.localeCompare(bv, locale) * dir;
  });
}
function sortButton(type, key, label) {
  const sort = state.overviewSort[type] || {key:'title', dir:'asc'};
  const active = sort.key === key;
  const arrow = active ? (sort.dir === 'asc' ? ' ↑' : ' ↓') : '';
  return `<button type="button" class="sort-button ${active ? 'active' : ''}" data-sort="${key}">${label}${arrow}</button>`;
}

function itemHasMissingMedia(item) {
  // The server counts the notes, and a note shown as code is none (HB-20).
  return item?.missing_media === true || Number(item?.missing_media_count || 0) > 0;
}
function normalizedContentStatus(status) {
  const value = String(status || '').trim().toLowerCase();
  if (['veröffentlicht', 'veroeffentlicht', 'published', 'publish'].includes(value)) return 'veröffentlicht';
  if (['entwurf', 'draft', 'privat', 'private'].includes(value)) return 'entwurf';
  if (['experimentell', 'experimental'].includes(value)) return 'experimentell';
  if (['stabil', 'stable'].includes(value)) return 'stabil';
  if (['archiviert', 'archived'].includes(value)) return 'archiviert';
  return value;
}
function itemNeedsReview(item) {
  const status = normalizedContentStatus(item?.status);
  if (item?.needs_review === true || String(item?.needs_review || '').toLowerCase() === 'yes') return status !== 'veröffentlicht';
  return status === 'entwurf' && Boolean(item?.source_status || item?.import_source || itemHasMissingMedia(item));
}
function selectedSlugs(type) {
  if (!state.overviewSelection) state.overviewSelection = {posts: [], pages: []};
  if (!Array.isArray(state.overviewSelection[type])) state.overviewSelection[type] = [];
  return state.overviewSelection[type];
}
function setSelectedSlugs(type, slugs) {
  if (!state.overviewSelection) state.overviewSelection = {posts: [], pages: []};
  state.overviewSelection[type] = Array.from(new Set((slugs || []).map(String).filter(Boolean)));
}
function selectionCount(type) { return selectedSlugs(type).length; }
function rowSelectionCell(type, slugRaw) {
  const slug = String(slugRaw || '');
  const checked = selectedSlugs(type).includes(slug) ? ' checked' : '';
  return `<label class="row-select" title="Choose"><input type="checkbox" data-select-row="${escapeHtml(slug)}"${checked}><span class="sr-only">Select entry</span></label>`;
}

async function loadFullContentPayload(type, slug, updates = {}) {
  const isPage = type === 'pages';
  const endpoint = isPage ? `/api/page?slug=${encodeURIComponent(slug)}` : `/api/post?slug=${encodeURIComponent(slug)}`;
  const data = await api(endpoint);
  const item = isPage ? data.page : data.post;
  if (!item) throw new Error(isPage ? 'The page could not be loaded completely.' : 'The post could not be loaded completely.');
  const payload = {...item, ...updates};
  payload.original_slug = item.slug || slug;
  payload.editing_existing = 'yes';
  // The revision just loaded: text saved elsewhere in between is refused, not overwritten (N8-1).
  payload.base_revision = item.revision || '';
  if (typeof payload.body !== 'string') payload.body = item.body || '';
  if (isPage) {
    if (!payload.title) payload.title = item.title || 'Untitled page';
    if (!payload.slug) payload.slug = item.slug || slug;
    if (!payload.date) payload.date = item.date || localDateTimeValue();
    payload.modified = localDateTimeValue();
    if (payload.show_in_menu === undefined) payload.show_in_menu = item.show_in_menu || 'no';
    if (payload.menu_label === undefined) payload.menu_label = item.menu_label || item.title || '';
    if (payload.sort_order === undefined) payload.sort_order = item.sort_order || '100';
  } else {
    if (!payload.title) payload.title = item.title || 'Untitled post';
    if (!payload.slug) payload.slug = item.slug || slug;
    if (!payload.date) payload.date = item.date || localDateTimeValue();
    payload.modified = localDateTimeValue();
    if (Array.isArray(payload.tags)) payload.tags = joinTagValues(payload.tags);
    // The summary written, not the one the lists make of the text (W-03).
    if (updates.summary === undefined) payload.summary = item.own_summary || '';
  }
  return payload;
}

function contentPayloadFromItem(type, item, updates = {}) {
  const isPage = type === 'pages';
  if (isPage) {
    return {
      original_slug: item.slug || '',
      editing_existing: 'yes',
      title: item.title || 'Untitled page',
      slug: item.slug || '',
      date: item.date || localDateTimeValue(),
      modified: localDateTimeValue(),
      status: item.status || 'entwurf',
      summary: item.summary || '',
      image: item.image || '',
      seo_title: item.seo_title || '',
      meta_description: item.meta_description || '',
      canonical: item.canonical || '',
      robots: item.robots || 'index,follow',
      show_in_menu: item.show_in_menu || 'no',
      menu_label: item.menu_label || item.title || '',
      sort_order: item.sort_order || '100',
      body: item.body || '',
      ...updates
    };
  }
  return {
    original_slug: item.slug || '',
    editing_existing: 'yes',
    title: item.title || 'Untitled post',
    slug: item.slug || '',
    date: item.date || localDateTimeValue(),
    modified: localDateTimeValue(),
    status: item.status || 'entwurf',
    category: item.category || '',
    tags: Array.isArray(item.tags) ? joinTagValues(item.tags) : (item.tags || ''),
    summary: item.own_summary || '',
    featured_image: item.featured_image || '',
    image: item.image || '',
    seo_title: item.seo_title || '',
    meta_description: item.meta_description || '',
    canonical: item.canonical || '',
    robots: item.robots || 'index,follow',
    body: item.body || '',
    ...updates
  };
}
function filesUploadedLabel(count) {
  return count === 1 ? trf('1 file uploaded.') : trf('{n} files uploaded.', {n: count});
}
function entriesCountLabel(count) {
  return count === 1 ? trf('1 entry') : trf('{n} entries', {n: count});
}
function contentCountLabel(type, count) {
  const isPage = type === 'pages';
  if (count === 1) return trf(isPage ? '1 page' : '1 post');
  return trf(isPage ? '{n} pages' : '{n} posts', {n: count});
}
function contentSearchStatusTerms(item) {
  if (item?.scheduled) return 'geplant scheduled';
  if (item?.held_back) return 'datum unlesbar date unreadable';
  const status = normalizedContentStatus(item?.status);
  const visible = tr(displayStatusLabel(status)).toLowerCase();
  if (status === 'entwurf') return `entwurf draft private privat ${visible}`;
  if (status === 'veröffentlicht') return `veröffentlicht veroeffentlicht published publish ${visible}`;
  if (status === 'experimentell') return `experimentell experimental ${visible}`;
  if (status === 'stabil') return `stabil stable ${visible}`;
  if (status === 'archiviert') return `archiviert archived ${visible}`;
  return `${status} ${visible}`.trim();
}
// A search finds the words its list shows, not only those the data keeps (W101-01, W101-02): a use as mediaUseHtml
// shows it, "Prefix: value", with the value of the user untranslated (W101-02a).
function mediaUseSearchText(use) {
  const text = String(use || '');
  const match = text.match(/^([^:]+):\s*(.*)$/);
  if (!match) return text;
  const userValue = ['Post', 'Page', 'Widget'].includes(match[1]);
  return `${text} ${tr(match[1])}: ${userValue ? match[2] : tr(match[2])}`;
}
function mediaSearchText(item) {
  return `${item.name || ''} ${item.url || ''} ${(item.used_by || []).map(mediaUseSearchText).join(' ')}`.toLowerCase();
}
function trashSearchText(item) {
  const status = item.status ? contentSearchStatusTerms({status: item.status}) : '';
  return `${item.kind_label || ''} ${tr(item.kind_label || '')} ${item.kind || ''} ${item.title || ''} ${item.slug || ''} ${item.status || ''} ${status} ${trashDeletedAtLabel(item)} ${item.display_deleted_at || ''}`.toLowerCase();
}

// Whether the entry saved now is no longer the one a refused save loaded.
async function changedSinceLoaded(type, slug, payload) {
  if (!payload?.base_revision) return false;
  try { return (await loadFullContentPayload(type, slug)).base_revision !== payload.base_revision; }
  catch { return false; }
}
async function bulkSetStatus(type, status) {
  if (state.bulkContentInFlight) return;
  const slugs = [...selectedSlugs(type)];
  if (!slugs.length) return;
  const countLabel = contentCountLabel(type, slugs.length);
  const statusLabel = displayStatusLabel(status);
  if (!(await confirmDialog(trf('Set {label} to “{status}”?', {label: countLabel, status: tr(statusLabel)}), 'The selected entries are loaded completely and then only their status is changed. Content is preserved.', 'Set status'))) return;
  state.bulkContentInFlight = true;
  renderContentOverview(type);
  const endpoint = type === 'pages' ? '/api/save-page' : '/api/save-post';
  const failures = [];
  const skipped = [];
  let completed = 0;
  const progressToken = startOperationProgress({title:'Updating content', message:'Loading and saving the selected items in full …', detail:slugs[0] || '', mode:'determinate', current:0, total:slugs.length});
  for (const slug of slugs) {
    updateOperationProgress(progressToken, {current:completed, total:slugs.length, detail:slug});
    let payload = null;
    try {
      payload = await loadFullContentPayload(type, slug, {status});
      // Saving would replace the written date with the time the field shows.
      if (payload.date_unreadable) { skipped.push({slug, title: payload.title || slug}); continue; }
      await api(endpoint, {method:'POST', body: JSON.stringify(payload)});
      completed += 1;
      updateOperationProgress(progressToken, {current:completed, total:slugs.length});
    } catch (err) {
      failures.push({slug, message: (await changedSinceLoaded(type, slug, payload)) ? tr('Changed elsewhere in the meantime; its status was left as it is.') : (err?.message || 'Unknown error')});
    }
  }
  updateOperationProgress(progressToken, {mode:'indeterminate', message:'Updating content overview …', detail:'Reloading status, navigation and check state.'});
  try { await refreshContentState(); }
  catch (err) { failures.push({slug:'', message: err?.message || 'Refresh failed'}); }
  invalidateDerivedChecks(false);
  await stopOperationProgress(progressToken);
  state.bulkContentInFlight = false;
  setSelectedSlugs(type, [...failures, ...skipped].map(item => item.slug).filter(Boolean));
  renderPosts(); renderPages(); renderContentOverview(type); renderTrash(); renderMenuEditor(true); renderWidgetEditor(true); renderStructurePreview();
  if (failures.length) {
    const detail = failures[0]?.message ? ` ${failures[0].message}` : '';
    toast(trf('{done} of {total} entries updated; {failed} failed.{detail}', {done: completed, total: slugs.length, failed: failures.length, detail}), true);
  } else if (skipped.length) {
    toast(trf('{done} of {total} entries updated. Skipped, the date cannot be read ({count}): {names}. Correct it in the editor first.', {done: completed, total: slugs.length, count: skipped.length, names: skipped.slice(0, 5).map(item => item.title).join(', ') + (skipped.length > 5 ? ' …' : '')}), true);
  } else {
    toast(trf('{label} updated.', {label: contentCountLabel(type, completed)}));
  }
}
async function bulkTrashContent(type) {
  if (state.bulkContentInFlight) return;
  const slugs = [...selectedSlugs(type)];
  if (!slugs.length) return;
  const countLabel = contentCountLabel(type, slugs.length);
  if (!(await confirmDialog(trf('Move {label} to trash?', {label: countLabel}), 'The selected entries can be restored from the trash.', 'Move to trash'))) return;
  state.bulkContentInFlight = true;
  renderContentOverview(type);
  const endpoint = type === 'pages' ? '/api/delete-page' : '/api/delete-post';
  const failures = [];
  const moved = [];
  let completed = 0;
  const progressToken = startOperationProgress({title:'Moving content to the trash', message:'Moving the selected items one by one …', detail:slugs[0] || '', mode:'determinate', current:0, total:slugs.length});
  for (const slug of slugs) {
    updateOperationProgress(progressToken, {current:completed, total:slugs.length, detail:slug});
    try {
      const result = await api(endpoint, {method:'POST', body: JSON.stringify({slug})});
      if (result?.deleted === false) throw new Error(type === 'pages' ? 'Page not found.' : 'Post not found.');
      noteTrashedHere(result?.trashed);
      completed += 1;
      moved.push(slug);
      updateOperationProgress(progressToken, {current:completed, total:slugs.length});
    } catch (err) {
      failures.push({slug, message: err?.message || 'Unknown error'});
    }
  }
  updateOperationProgress(progressToken, {mode:'indeterminate', message:'Updating trash and overviews …', detail:'Reloading navigation and check state.'});
  try { await refreshContentState(); }
  catch (err) { failures.push({slug:'', message: err?.message || 'Refresh failed'}); }
  invalidateDerivedChecks(false);
  await stopOperationProgress(progressToken);
  state.bulkContentInFlight = false;
  setSelectedSlugs(type, failures.map(item => item.slug).filter(Boolean));
  closeEditorState(); renderPosts(); renderPages(); renderContentOverview(type); renderTrash(); renderTags(); renderMenuEditor(true); renderWidgetEditor(true); renderStructurePreview();
  if (failures.length) {
    const detail = failures[0]?.message ? ` ${failures[0].message}` : '';
    toast(trf('{done} of {total} entries moved to trash; {failed} failed.{detail}', {done: completed, total: slugs.length, failed: failures.length, detail}), true);
  } else {
    toast(trf('{label} moved to trash.', {label: contentCountLabel(type, completed)}));
  }
}

// A category or tag as the website counts it: "News" and "news" are one.
// The server sends this identity with each post (category_key, tag_keys),
// the same the website uses, "Straße" and "STRASSE" one as well; the
// browser's lower case knows no such rule (PD-10). This is for a post
// without it.
function overviewTaxonomyKey(value) {
  return String(value || '').normalize('NFKC').trim().toLocaleLowerCase();
}
function overviewPostTaxonomy(post) {
  const category = String(post?.category || '').trim();
  const tagNames = (post?.tags || []).map(name => String(name || '').trim()).filter(Boolean);
  const categoryKey = typeof post?.category_key === 'string' ? post.category_key : overviewTaxonomyKey(category);
  const tagKeys = Array.isArray(post?.tag_keys) ? post.tag_keys : tagNames.map(overviewTaxonomyKey);
  const tagLabels = Array.isArray(post?.tag_labels) ? post.tag_labels : tagNames;
  return {category: category ? [categoryKey, String(post?.category_label || category)] : null, tags: tagKeys.map((key, index) => [key, String(tagLabels[index] || key)])};
}
// The value of a choice: "all" and "none" are the two fixed ones, a category
// or tag is "term:" and its identity, so one named "All" or "__none__" is
// that one and not every post or those without (PD-10).
const OVERVIEW_TERM = 'term:';
// The categories and tags the posts use, each once under the name
// "Categories & tags" shows for it (else the spelling a post has first), and
// whether some post has none: the choices of the overview (WF-2). Each is
// [value, name]; the value is OVERVIEW_TERM and its identity.
function overviewTaxonomyChoices() {
  const categories = new Map(), tags = new Map();
  let withoutCategory = false, withoutTag = false;
  for (const post of state.posts || []) {
    const taxonomy = overviewPostTaxonomy(post);
    if (taxonomy.category) { if (!categories.has(taxonomy.category[0])) categories.set(taxonomy.category[0], taxonomy.category[1]); }
    else withoutCategory = true;
    if (!taxonomy.tags.length) withoutTag = true;
    for (const [key, name] of taxonomy.tags) if (!tags.has(key)) tags.set(key, name);
  }
  const locale = uiLanguage() === 'en' ? 'en' : 'de';
  const sorted = map => [...map.entries()].map(([key, name]) => [OVERVIEW_TERM + key, name]).sort((a, b) => a[1].localeCompare(b[1], locale) || a[0].localeCompare(b[0]));
  return {categories: sorted(categories), tags: sorted(tags), withoutCategory, withoutTag};
}
// The category and tag filter of the posts, each a value the overview
// offers: one whose category or tag no post has any more, or "none" when
// every post has one, is "all" again; a filter the list no longer shows
// filtered on unseen (PD-10).
function overviewFilterValues(type) {
  if (type === 'pages') return {categoryValue: 'all', tagValue: 'all', choices: null};
  const choices = overviewTaxonomyChoices();
  const offered = (value, terms, without) => value === 'all' || (value === 'none' ? without : terms.some(([term]) => term === value));
  if (!offered(state.overviewCategory[type] || 'all', choices.categories, choices.withoutCategory)) state.overviewCategory[type] = 'all';
  if (!offered(state.overviewTag[type] || 'all', choices.tags, choices.withoutTag)) state.overviewTag[type] = 'all';
  return {categoryValue: state.overviewCategory[type] || 'all', tagValue: state.overviewTag[type] || 'all', choices};
}
// The entries the overview shows: search, status, and for posts category and tag, sorted.
function overviewItems(type) {
  const isPage = type === 'pages';
  const itemsAll = (isPage ? state.pages : state.posts) || [];
  const searchValue = state.overviewSearch[type] || '';
  const statusValue = state.overviewStatus[type] || 'all';
  const {categoryValue, tagValue} = overviewFilterValues(type);
  const items = itemsAll.filter(item => {
    const taxonomy = isPage ? {category: null, tags: []} : overviewPostTaxonomy(item);
    const categoryOk = categoryValue === 'all' || (categoryValue === 'none' ? !taxonomy.category : !!taxonomy.category && OVERVIEW_TERM + taxonomy.category[0] === categoryValue);
    const tagOk = tagValue === 'all' || (tagValue === 'none' ? !taxonomy.tags.length : taxonomy.tags.some(([key]) => OVERVIEW_TERM + key === tagValue));
    if (!categoryOk || !tagOk) return false;
    const hay = `${item.title || ''} ${item.summary || ''} ${item.status || ''} ${contentSearchStatusTerms(item)} ${item.source_status || ''} ${item.import_source || ''} ${(item.tags || []).join(' ')} ${item.category || ''} ${item.slug || ''} ${item.menu_label || ''} ${item.body || ''}`.toLowerCase();
    const searchOk = !searchValue.trim() || hay.replace(/\s+/g, ' ').includes(searchValue.trim().replace(/\s+/g, ' ').toLowerCase());
    const missing = itemHasMissingMedia(item);
    const needsReview = itemNeedsReview(item);
    const statusOk = statusValue === 'all'
      || (statusValue === 'missing_media' ? missing : false)
      || (statusValue === 'needs_review' ? needsReview : false)
      || (statusValue === 'geplant' ? !!item.scheduled : (normalizedContentStatus(item.status) === statusValue && !item.scheduled && !item.held_back));
    return searchOk && statusOk;
  });
  return sortItems(items, state.overviewSort[type]);
}
function renderContentOverview(type) {
  const isPage = type === 'pages';
  const itemsAll = isPage ? state.pages : state.posts;
  const title = isPage ? 'Seiten' : 'Beiträge';
  const searchValue = state.overviewSearch[type] || '';
  const statusValue = state.overviewStatus[type] || 'all';
  const perPage = state.overviewPerPage || 10;
  const {categoryValue, tagValue, choices} = overviewFilterValues(type);
  const items = overviewItems(type);
  const filteredSlugs = items.map(item => String(item.slug || '')).filter(Boolean);
  const currentSelected = selectedSlugs(type).filter(slug => (itemsAll || []).some(item => String(item.slug || '') === slug));
  setSelectedSlugs(type, currentSelected);
  const selected = selectedSlugs(type);
  const visibleSelectedCount = selected.filter(slug => filteredSlugs.includes(slug)).length;
  const allFilteredSelected = filteredSlugs.length > 0 && filteredSlugs.every(slug => selected.includes(slug));
  const totalPages = Math.max(1, Math.ceil(items.length / perPage));
  state.overviewPage[type] = Math.min(Math.max(1, state.overviewPage[type] || 1), totalPages);
  const page = state.overviewPage[type];
  const shown = items.slice((page - 1) * perPage, page * perPage);
  const shownSlugs = shown.map(item => String(item.slug || '')).filter(Boolean);
  const allShownSelected = shownSlugs.length > 0 && shownSlugs.every(slug => selected.includes(slug));
  const missingCount = itemsAll.filter(itemHasMissingMedia).length;
  const reviewCount = itemsAll.filter(itemNeedsReview).length;
  const host = overviewHost();
  if (!host) return;
  const selectionHead = `<label class="row-select row-select-head" title="Select all visible"><input id="overviewSelectPage" type="checkbox"${allShownSelected ? ' checked' : ''}${shownSlugs.length ? '' : ' disabled'}><span class="sr-only">Select all visible entries</span></label>`;
  const header = isPage
    ? `<div class="overview-header overview-header-pages">
        ${selectionHead}
        ${sortButton(type, 'title', 'Title')}
        ${sortButton(type, 'slug', 'URL')}
        ${sortButton(type, 'status', 'Status')}
        <span>Linked in</span>
        ${sortButton(type, 'modified', 'Modified')}
        <span class="actions-heading">⋯</span>
      </div>`
    : `<div class="overview-header overview-header-posts">
        ${selectionHead}
        ${sortButton(type, 'title', 'Title')}
        ${sortButton(type, 'slug', 'URL')}
        ${sortButton(type, 'status', 'Status')}
        ${sortButton(type, 'category', 'Kategorie')}
        ${sortButton(type, 'tags', 'Tags')}
        ${sortButton(type, 'date', 'Date')}
        <span class="actions-heading">⋯</span>
      </div>`;
  const bulkDisabled = state.bulkContentInFlight ? ' disabled' : '';
  const bulkBar = selected.length ? `<div class="bulk-actions" role="region" aria-label="Bulk actions" aria-busy="${state.bulkContentInFlight ? 'true' : 'false'}">
    <strong>${trf('{n} selected', {n: selected.length})}</strong>
    ${state.bulkContentInFlight ? '<span class="hint">Action in progress …</span>' : ''}
    ${visibleSelectedCount < filteredSlugs.length ? `<button type="button" data-select-filtered${bulkDisabled}>${trf('Select all {n} results', {n: filteredSlugs.length})}</button>` : ''}
    ${filteredSlugs.length && allFilteredSelected ? '<span class="hint">All results selected</span>' : ''}
    <button type="button" data-bulk-status="veröffentlicht"${bulkDisabled}>Publish</button>
    <button type="button" data-bulk-status="entwurf"${bulkDisabled}>Set as draft</button>
    <button type="button" class="danger" data-bulk-trash${bulkDisabled}>Move to trash</button>
    <button type="button" data-clear-selection${bulkDisabled}>Clear selection</button>
  </div>` : '';
  host.innerHTML = `
    <section class="content-overview">
      <div class="workspace-head">
        <div>
          <strong>${title}</strong>
          <span>${[
            trf(isPage ? 'Manage pages' : 'Manage posts'),
            items.length === 1 ? trf('1 entry') : trf('{n} entries', {n: items.length}),
            ...(reviewCount ? [trf('{n} need review', {n: reviewCount})] : []),
            ...(missingCount ? [trf('{n} with missing imported media', {n: missingCount})] : []),
          ].join(' · ')}</span>
        </div>
        <div class="workspace-actions">
          <button id="overviewNew" type="button" class="primary">${isPage ? 'New page' : 'New post'}</button>
        </div>
      </div>
      ${reviewCount ? `<div class="review-banner"><strong>Follow-up needed:</strong> ${reviewCount === 1 ? trf('1 imported draft waits for review.') : trf('{n} imported drafts wait for review.', {n: reviewCount})}${missingCount ? ' ' + (missingCount === 1 ? trf('1 entry contains missing image placeholders; these notes are only visible in Werkstatt and are hidden publicly.') : trf('{n} entries contain missing image placeholders; these notes are only visible in Werkstatt and are hidden publicly.', {n: missingCount})) : ''}</div>` : ''}
      <div class="overview-toolbar">
        <input id="overviewSearch" type="search" placeholder="${escapeHtml(trf('{title} suchen', {title: tr(title)}))}" value="${escapeHtml(searchValue)}">
        <select id="overviewStatus" aria-label="${escapeHtml(trf('Filter by status'))}">
          <option value="all"${statusValue === 'all' ? ' selected' : ''}>All statuses</option>
          <option value="entwurf"${statusValue === 'entwurf' ? ' selected' : ''}>Draft</option>
          <option value="veröffentlicht"${statusValue === 'veröffentlicht' ? ' selected' : ''}>Published</option>
          <option value="experimentell"${statusValue === 'experimentell' ? ' selected' : ''}>Experimental</option>
          <option value="stabil"${statusValue === 'stabil' ? ' selected' : ''}>Stable</option>
          <option value="archiviert"${statusValue === 'archiviert' ? ' selected' : ''}>Archived</option>
          <option value="needs_review"${statusValue === 'needs_review' ? ' selected' : ''}>Needs review</option>
          <option value="missing_media"${statusValue === 'missing_media' ? ' selected' : ''}>With missing imported media</option>
          ${isPage ? '' : `<option value="geplant"${statusValue === 'geplant' ? ' selected' : ''}>Scheduled</option>`}
        </select>
        ${choices ? `<select id="overviewCategory" aria-label="${escapeHtml(trf('Filter by category'))}">
          <option value="all"${categoryValue === 'all' ? ' selected' : ''}>All categories</option>
          ${choices.withoutCategory ? `<option value="none"${categoryValue === 'none' ? ' selected' : ''}>Without category</option>` : ''}
          ${choices.categories.map(([key, name]) => `<option value="${escapeHtml(key)}" data-i18n-skip${categoryValue === key ? ' selected' : ''}>${escapeHtml(name)}</option>`).join('')}
        </select>
        <select id="overviewTag" aria-label="${escapeHtml(trf('Filter by tag'))}">
          <option value="all"${tagValue === 'all' ? ' selected' : ''}>All tags</option>
          ${choices.withoutTag ? `<option value="none"${tagValue === 'none' ? ' selected' : ''}>Without tags</option>` : ''}
          ${choices.tags.map(([key, name]) => `<option value="${escapeHtml(key)}" data-i18n-skip${tagValue === key ? ' selected' : ''}>${escapeHtml(name)}</option>`).join('')}
        </select>` : ''}
        <select id="overviewPerPage" aria-label="${escapeHtml(trf('Entries per page'))}">
          <option value="10"${perPage === 10 ? ' selected' : ''}>${trf('{n} per page', {n: 10})}</option>
          <option value="25"${perPage === 25 ? ' selected' : ''}>${trf('{n} per page', {n: 25})}</option>
          <option value="50"${perPage === 50 ? ' selected' : ''}>${trf('{n} per page', {n: 50})}</option>
          <option value="100"${perPage === 100 ? ' selected' : ''}>${trf('{n} per page', {n: 100})}</option>
        </select>
        <span class="hint">${trf('Page {page} of {total}', {page, total: totalPages})}</span>
      </div>
      ${bulkBar}
      ${header}
      <div class="overview-list">
        ${shown.length ? shown.map(item => overviewRow(type, item)).join('') : emptyState(itemsAll.length ? 'No results' : `Noch keine ${title}`, itemsAll.length ? 'Adjust search or status filter.' : (isPage ? 'Create a fixed page or import pages.' : 'Create a post or import content.'), `<button type="button" data-overview-empty-new>${isPage ? 'New page' : 'New post'}</button>`)}
      </div>
      <div class="pager">${pagerButtons(type, page, totalPages)}</div>
    </section>`;
  const pageSelector = host.querySelector('#overviewSelectPage');
  if (pageSelector) pageSelector.indeterminate = shownSlugs.some(slug => selected.includes(slug)) && !allShownSelected;
  host.querySelector('#overviewNew').addEventListener('click', () => isPage ? newPage() : newPost());
  host.querySelector('[data-overview-empty-new]')?.addEventListener('click', () => isPage ? newPage() : newPost());
  host.querySelector('#overviewSearch').addEventListener('input', ev => {
    const caret = ev.target.selectionStart ?? ev.target.value.length;
    state.overviewSearch[type] = ev.target.value;
    setSelectedSlugs(type, []);
    state.overviewPage[type] = 1;
    renderContentOverview(type);
    const search = overviewHost()?.querySelector('#overviewSearch');
    if (search) {
      search.focus();
      try { search.setSelectionRange(caret, caret); } catch {}
    }
  });
  host.querySelector('#overviewStatus').addEventListener('input', ev => { state.overviewStatus[type] = ev.target.value; setSelectedSlugs(type, []); state.overviewPage[type] = 1; renderContentOverview(type); });
  host.querySelector('#overviewCategory')?.addEventListener('input', ev => { state.overviewCategory[type] = ev.target.value; setSelectedSlugs(type, []); state.overviewPage[type] = 1; renderContentOverview(type); });
  host.querySelector('#overviewTag')?.addEventListener('input', ev => { state.overviewTag[type] = ev.target.value; setSelectedSlugs(type, []); state.overviewPage[type] = 1; renderContentOverview(type); });
  host.querySelector('#overviewPerPage').addEventListener('input', ev => { state.overviewPerPage = parseInt(ev.target.value, 10) || 10; state.overviewPage[type] = 1; renderContentOverview(type); });
  host.querySelector('#overviewSelectPage')?.addEventListener('change', ev => {
    const set = new Set(selectedSlugs(type));
    shownSlugs.forEach(slug => ev.target.checked ? set.add(slug) : set.delete(slug));
    setSelectedSlugs(type, Array.from(set));
    renderContentOverview(type);
  });
  host.querySelectorAll('[data-select-row]').forEach(input => input.addEventListener('change', ev => {
    const set = new Set(selectedSlugs(type));
    const slug = ev.target.dataset.selectRow || '';
    ev.target.checked ? set.add(slug) : set.delete(slug);
    setSelectedSlugs(type, Array.from(set));
    renderContentOverview(type);
  }));
  host.querySelector('[data-select-filtered]')?.addEventListener('click', () => { setSelectedSlugs(type, filteredSlugs); renderContentOverview(type); });
  host.querySelector('[data-clear-selection]')?.addEventListener('click', () => { setSelectedSlugs(type, []); renderContentOverview(type); });
  host.querySelectorAll('[data-bulk-status]').forEach(btn => btn.addEventListener('click', () => bulkSetStatus(type, btn.dataset.bulkStatus || 'entwurf')));
  host.querySelector('[data-bulk-trash]')?.addEventListener('click', () => bulkTrashContent(type));
  Array.from(host.querySelectorAll('[data-sort]')).forEach(btn => btn.addEventListener('click', () => {
    const current = state.overviewSort[type] || {key:'title', dir:'asc'};
    const key = btn.dataset.sort;
    state.overviewSort[type] = {key, dir: current.key === key && current.dir === 'asc' ? 'desc' : 'asc'};
    renderContentOverview(type);
  }));
  Array.from(host.querySelectorAll('.overview-row [data-open]')).forEach(btn => btn.addEventListener('click', () => isPage ? openPage(btn.dataset.open) : openPost(btn.dataset.open)));
  Array.from(host.querySelectorAll('.overview-row [data-delete]')).forEach(btn => btn.addEventListener('click', () => deleteContentItem(type, btn.dataset.delete)));
  Array.from(host.querySelectorAll('.pager [data-page]')).forEach(btn => btn.addEventListener('click', () => { state.overviewPage[type] = parseInt(btn.dataset.page, 10); renderContentOverview(type); }));
  setupActionMenus(host);
}


function displayStatusLabel(status) {
  const value = normalizedContentStatus(status);
  if (value === 'entwurf') return 'Draft';
  if (value === 'veröffentlicht') return 'Published';
  if (value === 'experimentell') return 'Experimental';
  if (value === 'stabil') return 'Stable';
  if (value === 'archiviert') return 'Archived';
  return status ? value.charAt(0).toUpperCase() + value.slice(1) : '';
}
function displayItemStatusLabel(item) {
  // Published posts with a future date count as scheduled:
  // visible in Werkstatt, but not yet on the public website.
  if (item && item.scheduled) return 'Scheduled';
  // Meant for the website, but its date cannot be read, so the build leaves it out.
  if (item && item.held_back) return 'Date unreadable';
  return displayStatusLabel(item?.status || '');
}
function publicUrlForItem(item) {
  const raw = String(item?.public_url || item?.url || '').trim();
  if (raw) return raw.startsWith('/') ? raw : `/${raw}`;
  const slug = String(item?.slug || '').replace(/^\/+|\/+$/g, '');
  return slug ? `/${slug}/` : '/';
}

function normalizeContentPath(value) {
  let raw = String(value || '').trim();
  if (!raw) return '';
  try { raw = new URL(raw, window.location.origin).pathname || raw; } catch {}
  raw = raw.split('#')[0].split('?')[0];
  if (!raw.startsWith('/')) raw = `/${raw}`;
  if (raw !== '/' && !raw.endsWith('/') && !raw.includes('.')) raw += '/';
  return raw;
}
function lastSlugFromPath(value) {
  const path = normalizeContentPath(value).replace(/^\/+|\/+$/g, '');
  if (!path) return '';
  return path.split('/').filter(Boolean).pop() || '';
}
function resolveContentSlug(type, value) {
  const items = type === 'pages' ? (state.pages || []) : (state.posts || []);
  const raw = String(value || '').trim();
  if (!raw) return '';
  const plain = raw.replace(/^\/+|\/+$/g, '');
  const bySlug = items.find(item => String(item.slug || '') === raw || String(item.slug || '') === plain);
  if (bySlug) return String(bySlug.slug || plain);
  const wantedPath = normalizeContentPath(raw);
  const byUrl = wantedPath ? items.find(item => normalizeContentPath(item.public_url || item.url || publicUrlForItem(item)) === wantedPath) : null;
  if (byUrl) return String(byUrl.slug || plain);
  const last = lastSlugFromPath(raw);
  const byLast = last ? items.find(item => String(item.slug || '') === last) : null;
  return String((byLast && byLast.slug) || last || plain);
}
async function refreshContentState() {
  const data = await api('/api/state');
  state.site = data.site || state.site;
  state.structure = data.structure || state.structure;
  state.posts = data.posts || state.posts;
  state.pages = data.pages || state.pages;
  state.tags = data.tags || state.tags;
  state.categories = data.categories || state.categories;
  state.media = data.media || state.media;
  state.trash = data.trash || state.trash;
  return data;
}
function normalizeMenuUrl(url) {
  let value = String(url || '').trim();
  if (!value) return '/';
  if (/^[a-z][a-z0-9+.-]*:/i.test(value)) return value;
  if (!value.startsWith('/')) value = `/${value}`;
  if (value !== '/' && !value.endsWith('/') && !value.includes('.')) value += '/';
  return value;
}
function isPublicContentItem(item) {
  const status = normalizedContentStatus(item?.status);
  if (status === 'entwurf') return false;
  if (item?.scheduled) return false;
  if (item?.held_back) return false;
  return true;
}
function linkedMenuLabelsForUrl(url) {
  const wanted = normalizeMenuUrl(url);
  const site = state.site || {};
  const menus = [
    ['Header', Array.isArray(site.menu) ? site.menu : []],
    ['Footer', (site.footer_menu_enabled || 'no') !== 'no' && Array.isArray(site.footer_menu) ? site.footer_menu : []],
    ['Widget menu', Array.isArray(site.widget_menu) ? site.widget_menu : []]
  ];
  const found = [];
  for (const [label, items] of menus) {
    if (items.some(item => (item.enabled || 'yes') !== 'no' && normalizeMenuUrl(item.url) === wanted)) found.push(label);
  }
  const autoPage = (state.pages || []).find(page => isPublicContentItem(page) && (page.show_in_menu || 'no') !== 'no' && normalizeMenuUrl(publicUrlForItem(page)) === wanted);
  if (autoPage && !found.includes('Header')) found.push('Header');
  return found;
}
function displayDateLabel(value) {
  if (!value) return '';
  const normalized = normalizeDateTimeInput(value);
  if (!normalized) return String(value || '');
  const [datePart] = normalized.split('T');
  const [y, m, d] = datePart.split('-');
  return uiLanguage() === 'en' ? `${y}-${m}-${d}` : `${d}.${m}.${y}`;
}
function displayDateTimeLabel(value) {
  if (!value) return '';
  return displayDateTimeForUi(value);
}
// Server display fields (display_*) arrive German-formatted; convert them to the
// interface language at render time instead of replacing finished sentences in the DOM.
function serverDisplayLabel(value) {
  const text = String(value || '');
  if (!text || uiLanguage() !== 'en') return text;
  const m = text.match(/^(\d{2})\.(\d{2})\.(\d{4}), (\d{2}:\d{2}) Uhr$/);
  if (m) return `${m[3]}-${m[2]}-${m[1]}, ${m[4]}`;
  const d = text.match(/^(\d{2})\.(\d{2})\.(\d{4})$/);
  if (d) return `${d[3]}-${d[2]}-${d[1]}`;
  return tr(text);
}



function closeActionMenus(except = null) {
  document.querySelectorAll('.action-menu[open]').forEach(menu => {
    if (menu !== except) menu.removeAttribute('open');
  });
}
// A menu opens below its button unless the list ends there and would cut it off
// (HB-8); it then opens above, and where that is too tight as well, the list scrolls.
function placeActionMenu(menu) {
  const popover = menu.querySelector('.action-menu-popover');
  if (!popover) return;
  menu.classList.remove('opens-up', 'opens-right');
  let bottom = window.innerHeight;
  let top = Math.max(0, document.querySelector('.topbar')?.getBoundingClientRect().bottom || 0);
  let left = 0;
  for (let box = menu.parentElement; box && box !== document.body; box = box.parentElement) {
    if (getComputedStyle(box).overflowY === 'visible') continue;
    const area = box.getBoundingClientRect();
    bottom = Math.min(bottom, area.bottom);
    top = Math.max(top, area.top);
    left = Math.max(left, area.left);
  }
  const shown = popover.getBoundingClientRect();
  if (shown.left < left) menu.classList.add('opens-right');
  if (shown.bottom <= bottom) return;
  menu.classList.add('opens-up');
  const above = popover.getBoundingClientRect();
  if (above.top >= top) return;
  menu.classList.remove('opens-up');
  popover.scrollIntoView({block: 'nearest'});
}
function setupActionMenus(root = document) {
  root.querySelectorAll('.action-menu').forEach(menu => {
    if (menu.dataset.actionMenuReady === 'yes') return;
    menu.dataset.actionMenuReady = 'yes';
    menu.addEventListener('toggle', () => {
      if (menu.open) { closeActionMenus(menu); placeActionMenu(menu); }
    });
    menu.querySelectorAll('.action-menu-popover button').forEach(button => {
      button.addEventListener('click', () => menu.removeAttribute('open'));
    });
  });
}

function rowActionMenu(kind, slug) {
  const safeSlug = escapeHtml(slug || '');
  const isTax = kind === 'taxonomy-tag' || kind === 'taxonomy-category';
  const label = isTax ? 'Delete' : 'Move to trash';
  const editAttr = isTax ? `data-tax-edit="${safeSlug}"` : `data-open="${safeSlug}"`;
  const deleteAttr = isTax ? `data-tax-delete="${safeSlug}"` : `data-delete="${safeSlug}"`;
  return `<details class="action-menu">
    <summary aria-label="Actions">⋯</summary>
    <div class="action-menu-popover">
      <button type="button" ${editAttr}>Edit</button>
      <button type="button" class="danger" ${deleteAttr}>${label}</button>
    </div>
  </details>`;
}

function overviewRow(type, item) {
  const isPage = type === 'pages';
  const slugRaw = String(item.slug || '');
  const slug = escapeHtml(slugRaw);
  const status = escapeHtml(displayItemStatusLabel(item));
  const url = publicUrlForItem(item);
  const urlHtml = escapeHtml(url);
  const reviewBadge = itemNeedsReview(item) ? '<span class="pill warning">Needs review</span>' : '';
  const missingBadge = itemHasMissingMedia(item) ? '<span class="pill warning">Missing media</span>' : '';
  const badges = reviewBadge + missingBadge;
  if (isPage) {
    const summary = String(item.summary || '').trim();
    const linkedMenus = linkedMenuLabelsForUrl(url);
    const menuText = linkedMenus.length
      ? linkedMenus.map(label => `<span class="pill">${escapeHtml(label)}</span>`).join(' ')
      : '<span class="muted">Not linked</span>';
    const changed = escapeHtml(item.modified || item.date ? displayDateTimeLabel(item.modified || item.date) : serverDisplayLabel(item.display_modified_datetime || item.display_modified || ''));
    return `<div class="overview-row overview-row-pages">
      ${rowSelectionCell(type, slugRaw)}
      <div><button type="button" class="overview-title" data-open="${slug}">${userHtml(item.title || '(untitled)', 'strong')}${summary ? userHtml(summary) : ''}${badges}</button></div>
      <div><code data-i18n-skip>${urlHtml}</code></div>
      <div><span>${status}</span></div>
      <div>${menuText}</div>
      <div><span data-i18n-skip>${changed}</span></div>
      <div class="overview-actions compact-actions">${rowActionMenu(isPage ? "page" : "post", slugRaw)}</div>
    </div>`;
  }
  const tags = (item.tags || []).length ? (item.tags || []).map(tag => `<span class="pill" data-i18n-skip>${escapeHtml(tag)}</span>`).join(' ') : '<span class="muted">No tags</span>';
  const category = item.category ? `<span class="pill" data-i18n-skip>${escapeHtml(item.category)}</span>` : '<span class="muted">No category</span>';
  const date = escapeHtml(item.date ? displayDateTimeLabel(item.date) : serverDisplayLabel(item.display_datetime || item.display_date || ''));
  return `<div class="overview-row overview-row-posts">
    ${rowSelectionCell(type, slugRaw)}
    <div><button type="button" class="overview-title" data-open="${slug}">${userHtml(item.title || '(untitled)', 'strong')}${userHtml(item.summary || '')}${badges}</button></div>
    <div><code data-i18n-skip>${urlHtml}</code></div>
    <div><span>${status}</span></div>
    <div>${category}</div>
    <div>${tags}</div>
    <div><span data-i18n-skip>${date}</span></div>
    <div class="overview-actions compact-actions">${rowActionMenu(isPage ? "page" : "post", slugRaw)}</div>
  </div>`;
}


async function deleteContentItem(type, slug) {
  const isPage = type === 'pages';
  const label = isPage ? 'Page' : 'Post';
  if (!(await confirmDialog(trf('Move {label} to trash?', {label: tr(label)}), trf('“{name}” is moved to trash and can be restored there.', {name: slug}), 'Move to trash'))) return;
  try {
    const endpoint = isPage ? '/api/delete-page' : '/api/delete-post';
    noteTrashedHere((await api(endpoint, {method:'POST', body: JSON.stringify({slug})}))?.trashed);
    await refreshContentState();
    invalidateDerivedChecks(false);
    if (state.currentSlug === slug) closeEditorState();
    renderPosts(); renderPages(); renderContentOverview(type); renderTrash(); renderTags(); renderMenuEditor(true); renderWidgetEditor(true); renderStructurePreview();
    toast(trf('{label} moved to trash.', {label: tr(label)}));
  } catch (err) { toast(err.message, true); }
}

function pagerButtons(type, page, total) {
  if (total <= 1) return '';
  let out = '';
  for (let i = 1; i <= total; i++) {
    out += `<button type="button" data-page="${i}" class="${i === page ? 'active' : ''}" aria-label="${trf('Page {n}', {n: i})}"${i === page ? ' aria-current="page"' : ''}>${i}</button>`;
  }
  return out;
}

function fillSettings() {
  const s = state.site || {};
  if (el.studioLanguage) el.studioLanguage.value = (s.studio_language === 'de') ? 'de' : 'en'; applyStudioLanguage(s.studio_language); el.studioMode.value = s.studio_mode || 'dark'; applyStudioMode(el.studioMode.value); if (el.zenWidth) el.zenWidth.value = s.zen_width || 'normal'; if (el.zenFontSize) el.zenFontSize.value = s.zen_font_size || 'normal'; applyZenSettings(); applyEditorPreviewPreference();
  el.siteTitle.value = s.title || ''; el.siteSubtitle.value = s.subtitle || ''; el.showSubtitle.checked = yn(s.show_subtitle);
  el.siteAuthor.value = s.author || ''; el.siteBaseUrl.value = s.base_url || ''; el.siteLanguage.value = String(s.language || 'en').toLowerCase().startsWith('de') ? 'de' : 'en';
  el.introEnabled.checked = yn(s.intro_enabled); el.introTitle.value = s.intro_title || ''; el.introText.value = s.intro_text || s.intro || '';
  el.metaDescription.value = s.meta_description || ''; el.socialImage.value = s.social_image || ''; el.socialImageAlt.value = s.social_image_alt || ''; el.siteFavicon.value = s.favicon || ''; el.siteLogo.value = s.header_logo || ''; el.headerBranding.value = s.header_branding || 'title_slogan'; setRobotsEditor('site', s.index_robots || 'index,follow', s.index_googlebot_robots || '', s.index_googlebot_news_robots || '', s.index_bing_robots || ''); el.rssEnabled.checked = yn(s.rss_enabled);
  el.postUrlMode.value = s.post_url_mode || 'root'; el.postSectionSlug.value = s.post_section_slug || 'blog'; el.postSectionTitle.value = s.post_section_title || 'Blog'; el.postSectionDescription.value = s.post_section_description || (String(s.language || 'de').toLowerCase().startsWith('en') ? 'All public entries.' : 'Alle öffentlichen Einträge.'); el.postIndexEnabled.checked = yn(s.post_index_enabled); el.categoryEnabled.checked = yn(s.category_enabled); el.categorySlug.value = s.category_slug || 'kategorien'; el.categoryFallback.value = s.category_permalink_fallback || 'allgemein'; el.tagsEnabled.checked = yn(s.tags_enabled); el.tagsSlug.value = s.tags_slug || 'tags'; el.archiveEnabled.checked = yn(s.archive_enabled); el.archiveSlug.value = s.archive_slug || 'archiv'; el.searchEnabled.checked = (s.search_enabled || 'no') === 'yes'; el.searchSlug.value = s.search_slug || 'suche'; if (el.searchHeaderPosition) el.searchHeaderPosition.value = s.search_header_position || 'header';
  el.siteAccent.value = hexValue(s.accent, '#5b3f59'); if (el.customAccent) el.customAccent.checked = yn(s.custom_accent); if (el.titleMark) el.titleMark.checked = yn(s.title_mark); if (el.customPalette) el.customPalette.checked = yn(s.custom_palette); if (el.backgroundColor) el.backgroundColor.value = hexValue(s.background_color, '#fbf7f1'); if (el.panelColor) el.panelColor.value = hexValue(s.panel_color, '#fffaf5'); if (el.textColor) el.textColor.value = hexValue(s.text_color, '#312837'); if (el.lineColor) el.lineColor.value = hexValue(s.line_color, '#e3d4ca'); if (el.codeBackgroundColor) el.codeBackgroundColor.value = hexValue(s.code_background_color, '#f0e7df'); updatePaletteFields(); el.siteWidth.value = s.width || 'normal'; el.siteColorMode.value = s.color_mode || 'auto'; el.siteLayout.value = s.layout || 'list'; if (el.siteListLayout) el.siteListLayout.value = s.list_layout || 'same'; el.postTitleSize.value = s.post_title_size || 'normal'; if (el.typographyStyle) el.typographyStyle.value = s.typography_style || 'system'; if (el.contentDensity) el.contentDensity.value = s.content_density || 'normal'; if (el.blockStyle) el.blockStyle.value = s.block_style || 'none'; if (el.cornerStyle) el.cornerStyle.value = s.corner_style || 'weich'; if (el.shadowStyle) el.shadowStyle.value = s.shadow_style || 'none'; el.headerStyle.value = s.header_style || 'split'; el.imageLightbox.value = s.image_lightbox || 'yes'; el.showFeaturedImagePost.checked = yn(s.show_featured_image_post); el.showFeaturedImageList.checked = yn(s.show_featured_image_list); if (el.showPostSummaryDetail) el.showPostSummaryDetail.checked = yn(s.show_post_summary_detail); if (el.fediverseShareEnabled) el.fediverseShareEnabled.checked = yn(s.fediverse_share_enabled); if (el.backToTopEnabled) el.backToTopEnabled.checked = yn(s.back_to_top_enabled); if (el.showPageSummaryDetail) el.showPageSummaryDetail.checked = yn(s.show_page_summary_detail);
  el.showDate.checked = yn(s.show_date); el.showDateTime.checked = yn(s.show_date_time); el.showTags.checked = yn(s.show_tags); el.showCategory.checked = yn(s.show_category); el.showReadingTime.checked = yn(s.show_reading_time); el.showAuthorPublic.checked = yn(s.show_author_public); el.showModifiedDate.checked = yn(s.show_modified_date); el.showModifiedTime.checked = yn(s.show_modified_time); el.showPageDate.checked = yn(s.show_page_date); el.showPageDateTime.checked = yn(s.show_page_date_time); el.showPageModifiedDate.checked = yn(s.show_page_modified_date); el.showPageModifiedTime.checked = yn(s.show_page_modified_time); el.showStatus.checked = yn(s.show_status); el.readingWpm.value = s.reading_wpm || '200';
  el.paginationEnabled.checked = yn(s.pagination_enabled); el.postsPerPage.value = s.posts_per_page || '10'; el.sidebarEnabled.checked = yn(s.sidebar_enabled); el.sidebarPosition.value = s.sidebar_position || 'right'; el.sidebarMobile.value = s.sidebar_mobile || 'below';
  el.customHeadHtml.value = s.custom_head_html || ''; el.customBodyHtml.value = s.custom_body_html || '';
  el.footerText.value = s.footer_text || ''; el.footerAlign.value = s.footer_align || 'split'; el.footerMenuEnabled.checked = yn(s.footer_menu_enabled); el.showLastUpdated.checked = yn(s.show_last_updated); el.lastUpdatedPosition.value = s.last_updated_position || 'footer'; el.lastUpdatedText.value = s.last_updated_text || 'Letztes Update:';
  el.siteTheme.innerHTML = '';
  const themesForSelect = THEME_ORDER.filter(name => state.themes.includes(name)).concat(state.themes.filter(name => !THEME_ORDER.includes(name)).sort());
  for (const theme of themesForSelect) { const opt = document.createElement('option'); opt.value = theme; opt.textContent = themeLabel(theme); el.siteTheme.appendChild(opt); }
  fillHomePageOptions(s.home_page || '');
  $$('[data-site-key]').forEach(field => { const key = field.dataset.siteKey; if (field.type === 'checkbox') field.checked = yn(s[key]); else field.value = s[key] ?? (key === 'tag_prefix' ? '#' : ''); });
  updateShareStyleField();
  el.siteTheme.value = s.theme || 'werkstatt'; renderThemeCards(); renderThemeProblems(); updateDesignPreview(); updateCounters();
}
// Problems of own themes, each with the file at fault (F-13): themes left out
// of the selection and themes whose CSS the build refuses (LOW-02).
function renderThemeProblems() {
  const host = document.getElementById('themeProblems');
  if (!host) return;
  const problems = state.themeProblems || [];
  host.hidden = !problems.length;
  host.innerHTML = problems.length ? `<p>Problems with own themes:</p><ul>${problems.map(item => `<li><code data-i18n-skip>${escapeHtml(item.path)}</code>: <span data-i18n-skip>${escapeHtml(item.message)}</span></li>`).join('')}</ul>` : '';
}
function collectMenu(listEl = el.menuList) {
  return Array.from(listEl.querySelectorAll('.menu-row')).map(menuItemFromRow).filter(item => item.label && item.url);
}
// Offers for a menu link, each chosen per item; none is set on its own (round M).
const MENU_REL_VALUES = ['nofollow', 'sponsored', 'ugc', 'noopener', 'noreferrer'];
const MENU_REL_LABELS = {nofollow: 'nofollow – do not endorse the link', sponsored: 'sponsored – advertisement or paid link', ugc: 'ugc – link from user-generated content', noopener: 'noopener – prevent access to the originating window', noreferrer: 'noreferrer – do not send the referring address'};
function menuRowOptions(row) {
  const rel = MENU_REL_VALUES.filter(value => row.querySelector(`[data-field="rel_${value}"]`)?.checked).join(' ');
  return {...(row.querySelector('[data-field="new_window"]')?.checked ? {new_window: 'yes'} : {}), ...(rel ? {rel} : {})};
}
function menuOptionsShown(item) {
  const rel = String(item?.rel || '').split(/\s+/);
  return {new_window: item?.new_window === 'yes', ...Object.fromEntries(MENU_REL_VALUES.map(value => [`rel_${value}`, rel.includes(value)]))};
}
function collectWidgets() {
  return $$('#widgetList .widget-row').map(widgetItemFromRow).filter(item => item.title || item.type);
}
// The pages to choose from for the home page; a chosen page that no longer
// exists stays selectable, so saving does not silently change the setting.
function fillHomePageOptions(selected = el.homePageSelect?.value || '') {
  const select = el.homePageSelect;
  if (!select) return;
  const pages = [...(state.pages || [])].sort((a, b) => String(a.title || '').localeCompare(String(b.title || '')));
  const options = [{value: '', label: tr('— choose a page —')}].concat(pages.map(page => ({value: page.slug, label: `${page.title || page.slug} (/${page.slug}/)`})));
  if (selected && !options.some(option => option.value === selected)) options.push({value: selected, label: `/${selected}/`});
  select.innerHTML = options.map(option => `<option value="${escapeHtml(option.value)}" data-i18n-skip>${escapeHtml(option.label)}</option>`).join('');
  select.value = selected;
}
// Settings fields named only by data-site-key="…" (the texts of the list
// pages): filled in by fillSettings, sent by collectSettings.
function siteKeyValues() {
  return Object.fromEntries($$('[data-site-key]').map(field => [field.dataset.siteKey, field.type === 'checkbox' ? (field.checked ? 'yes' : 'no') : field.value.trim()]));
}
function collectSettings() {
  return {
    ...siteKeyValues(),
    title: el.siteTitle.value.trim(), subtitle: el.siteSubtitle.value.trim(), show_subtitle: el.showSubtitle.checked ? 'yes' : 'no', author: el.siteAuthor.value.trim(), base_url: el.siteBaseUrl.value.trim(), language: el.siteLanguage.value.trim() || 'en',
    intro_enabled: el.introEnabled.checked ? 'yes' : 'no', intro_title: el.introTitle.value.trim(), intro_text: el.introText.value.trim(), meta_description: el.metaDescription.value.trim(), social_image: el.socialImage.value.trim(), social_image_alt: el.socialImageAlt.value.trim(), favicon: el.siteFavicon.value.trim(), header_logo: el.siteLogo.value.trim(), header_branding: el.headerBranding.value, index_robots: el.indexRobots.value, index_googlebot_robots: el.indexGooglebotRobots.value, index_googlebot_news_robots: el.indexGooglebotNewsRobots.value, index_bing_robots: el.indexBingRobots.value, rss_enabled: el.rssEnabled.checked ? 'yes' : 'no',
    post_url_mode: el.postUrlMode.value, post_section_slug: el.postSectionSlug.value.trim(), post_section_title: el.postSectionTitle.value.trim(), post_section_description: el.postSectionDescription.value.trim(), post_index_enabled: el.postIndexEnabled.checked ? 'yes' : 'no', category_enabled: el.categoryEnabled.checked ? 'yes' : 'no', category_slug: el.categorySlug.value.trim(), category_permalink_fallback: el.categoryFallback.value.trim(), tags_enabled: el.tagsEnabled.checked ? 'yes' : 'no', tags_slug: el.tagsSlug.value.trim(), archive_enabled: el.archiveEnabled.checked ? 'yes' : 'no', archive_slug: el.archiveSlug.value.trim(), search_enabled: el.searchEnabled.checked ? 'yes' : 'no', search_slug: el.searchSlug.value.trim(), search_header_position: el.searchHeaderPosition ? el.searchHeaderPosition.value : 'header',
    theme: el.siteTheme.value, accent: el.siteAccent.value, custom_accent: el.customAccent?.checked ? 'yes' : 'no', title_mark: el.titleMark?.checked ? 'yes' : 'no', custom_palette: el.customPalette?.checked ? 'yes' : 'no', background_color: el.backgroundColor?.value || '#fbf7f1', panel_color: el.panelColor?.value || '#fffaf5', text_color: el.textColor?.value || '#312837', line_color: el.lineColor?.value || '#e3d4ca', code_background_color: el.codeBackgroundColor?.value || '#f0e7df', width: el.siteWidth.value, color_mode: el.siteColorMode.value, layout: el.siteLayout.value, list_layout: el.siteListLayout?.value || 'same', post_title_size: el.postTitleSize.value, typography_style: el.typographyStyle?.value || 'system', content_density: el.contentDensity?.value || 'normal', block_style: el.blockStyle?.value || 'none', corner_style: el.cornerStyle?.value || 'weich', shadow_style: el.shadowStyle?.value || 'none', header_style: el.headerStyle.value, image_lightbox: el.imageLightbox.value, show_featured_image_post: el.showFeaturedImagePost.checked ? 'yes' : 'no', show_featured_image_list: el.showFeaturedImageList.checked ? 'yes' : 'no', show_post_summary_detail: el.showPostSummaryDetail?.checked ? 'yes' : 'no', fediverse_share_enabled: el.fediverseShareEnabled?.checked ? 'yes' : 'no', back_to_top_enabled: el.backToTopEnabled?.checked ? 'yes' : 'no', show_page_summary_detail: el.showPageSummaryDetail?.checked ? 'yes' : 'no',
    show_date: el.showDate.checked ? 'yes' : 'no', show_date_time: el.showDateTime.checked ? 'yes' : 'no', show_tags: el.showTags.checked ? 'yes' : 'no', show_category: el.showCategory.checked ? 'yes' : 'no', show_reading_time: el.showReadingTime.checked ? 'yes' : 'no', show_author_public: el.showAuthorPublic.checked ? 'yes' : 'no', show_modified_date: el.showModifiedDate.checked ? 'yes' : 'no', show_modified_time: el.showModifiedTime.checked ? 'yes' : 'no', show_page_date: el.showPageDate.checked ? 'yes' : 'no', show_page_date_time: el.showPageDateTime.checked ? 'yes' : 'no', show_page_modified_date: el.showPageModifiedDate.checked ? 'yes' : 'no', show_page_modified_time: el.showPageModifiedTime.checked ? 'yes' : 'no', show_status: el.showStatus.checked ? 'yes' : 'no', reading_wpm: el.readingWpm.value || '200',
    pagination_enabled: el.paginationEnabled.checked ? 'yes' : 'no', posts_per_page: el.postsPerPage.value || '10', sidebar_enabled: el.sidebarEnabled.checked ? 'yes' : 'no', sidebar_position: el.sidebarPosition.value, sidebar_mobile: el.sidebarMobile.value,
    custom_head_html: el.customHeadHtml.value, custom_body_html: el.customBodyHtml.value, footer_text: el.footerText.value.trim(), footer_align: el.footerAlign.value, zen_width: el.zenWidth?.value || 'normal', zen_font_size: el.zenFontSize?.value || 'normal', show_last_updated: el.showLastUpdated.checked ? 'yes' : 'no', last_updated_position: el.lastUpdatedPosition.value, last_updated_text: el.lastUpdatedText.value.trim(), studio_mode: el.studioMode.value, studio_language: el.studioLanguage ? el.studioLanguage.value : (state.site?.studio_language || 'en'), menu: collectMenu(el.menuList), footer_menu_enabled: el.footerMenuEnabled.checked ? 'yes' : 'no', footer_menu: collectMenu(el.footerMenuList), widget_menu: collectMenu(el.widgetMenuList), widgets: collectWidgets()
  };
}
// Settings saves run one at a time, like entry saves. Each sends the settings
// as they are when it starts. When some changed meanwhile, the form keeps them:
// fields, custom CSS and menu and widget rows are not filled in again, and the
// settings stay unsaved. Every field counts as typed, not as collectSettings
// cleans it up: a space or line break at the end, and a row begun but not
// complete. All settings fields, custom CSS included, are in these panels.
// skipLanguage leaves out the interface language: it is saved on its own at
// once (N-03), so a change of it during a settings save is not unsaved.
function settingsSnapshot(skipLanguage = false) {
  return JSON.stringify(['#designPanel', '#structurePanel', '#menuPanel', '#widgetsPanel'].map(panel => $$(`${panel} input, ${panel} select, ${panel} textarea`).filter(field => !(skipLanguage && field === el.studioLanguage)).map(editorFieldValue)));
}
// The trash buttons of menu and widget rows run in the same queue. A job in
// the queue saves with saveSettingsNow: saveSettings would wait for the job.
function runInSettingsQueue(job) {
  state.settingsSavesPending += 1;
  const run = state.settingsQueue.then(job);
  state.settingsQueue = run.catch(() => {}).finally(() => { state.settingsSavesPending -= 1; });
  return run;
}
// A restore, reset or import replaces the project. It waits until every entry
// and settings save already sent is answered, so none of them can write the
// project from before over the replaced one. Saves asked for meanwhile wait in
// turn and send the replaced project (N01-R1).
function replaceProjectAfterSaves(job) {
  const entrySaves = state.saveQueue;
  const run = runInSettingsQueue(async () => { await entrySaves; return job(); });
  state.saveQueue = run.catch(() => {});
  return run;
}
async function saveSettings(showToast = true) {
  const behindAnother = state.settingsSavesPending > 0;
  return runInSettingsQueue(() => saveSettingsNow(showToast, behindAnother));
}
// A menu row needs a text and a link. A row with neither holds nothing and is
// left out; a row with only one of them stops the save and stays, so its text
// is not lost without a word.
function checkMenuRowsComplete() {
  for (const row of $$('#menuList .menu-row, #footerMenuList .menu-row, #widgetMenuList .menu-row')) {
    const item = menuItemFromRow(row);
    if (!item.label === !item.url) continue;
    row.querySelector(item.label ? '[data-field="url"]' : '[data-field="label"]').focus();
    throw new Error(item.label ? trf('The menu item “{label}” needs a link.', {label: item.label}) : trf('The menu item with the link “{url}” needs a text.', {url: item.url}));
  }
}
async function saveSettingsNow(showToast, behindAnother) {
  if (behindAnother && !state.settingsDirty) return;
  try {
    dropRowsGoneWithTheirTarget();
    checkMenuRowsComplete();
    const site = collectSettings();
    const customCss = el.customCss.value;
    const sent = settingsSnapshot();
    const sentWithoutLanguage = settingsSnapshot(true);
    const sentRows = sentSettingsRows();
    const saved = await api('/api/save-site', {method:'POST', body: JSON.stringify({site, custom_css: customCss, ...(state.settingsBase ? {base: settingsBaseToSend()} : {})})});
    await refreshContentState();
    invalidateDerivedChecks(false);
    const newer = settingsSnapshot() !== sent;
    if (newer) rememberSavedRows(sentRows, site);
    if (!newer) fillSettings();
    // The stylesheet another window saved meanwhile stays on the server; the
    // form shows it, as it shows the other settings saved there.
    if (!newer && typeof saved?.custom_css === 'string') el.customCss.value = saved.custom_css;
    renderStructurePreview(); renderPosts(); renderPages(); renderTags();
    if (!newer) { renderMenuEditor(); renderWidgetEditor(); }
    // Drawn again, the form shows what is saved now; with input typed meanwhile
    // it still shows what was sent, and that is what the server holds.
    if (!newer) rememberSettingsBase(); else rememberSettingsBase(site, customCss);
    renderMedia(); renderTrash(); updateDesignPreview();
    if (state.currentPanel === 'posts' || state.currentPanel === 'pages') renderContentOverview(state.currentPanel);
    // A changed interface language alone keeps the form as it is (it is
    // being switched), but leaves nothing unsaved: before, it asked to save
    // again before sample content could follow the language.
    if (newer && settingsSnapshot(true) !== sentWithoutLanguage) setDirty(true, 'settings'); else setClean('settings');
    if (showToast) toast('Settings saved.');
    const slips = saved?.custom_html_warnings || [];
    if (showToast && slips.length) toast(`${tr('Settings saved.')} ${slips.join(' ')}`, true);
    followMovedLinks(saved?.moved_links);
    await previewCurrent(false);
  } catch (err) { toast(err.message, true); throw shownError(err); }
}
async function askToEnableSidebar() {
  const widgets = collectWidgets();
  const hasActive = widgets.some(w => w.enabled !== 'no');
  if (hasActive && !el.sidebarEnabled.checked) {
    if (await confirmDialog('Enable sidebar?', 'Widgets only appear when the sidebar is enabled. Enable the sidebar now?', 'Enable')) {
      el.sidebarEnabled.checked = true;
    }
  }
}
async function saveWidgetsSettings(showToast = true) {
  await askToEnableSidebar();
  await saveSettings(showToast);
}

async function newPost() {
  // Only the entry in the editor is replaced; unsaved settings stay as typed and stay marked (F-14).
  if (state.contentDirty && !(await confirmDialog('Unsaved changes', 'There are unsaved changes. Start a new post?', 'Start new'))) return;
  state.editorEntry += 1;
  const d = localDateTimeValue(); state.currentType = 'post'; state.currentSlug = null; state.originalSlug = null; state.lastAutoSlug = ''; state.lastAutoPageMenuLabel = ''; updateTypeUi(); showEditor('post');
  el.title.value = ''; el.slug.value = ''; state.editorDateUnreadable = false; el.date.value = d; el.modified.value = ''; updateModifiedDisplay(''); el.status.value = 'entwurf'; el.category.value = ''; el.tags.value = ''; el.summary.value = ''; el.featuredImage.value = ''; el.featuredImageCaption.value = ''; el.postImage.value = ''; el.postImageAlt.value = ''; el.postSortOrder.value = ''; el.seoTitle.value = ''; el.postMetaDescription.value = ''; el.canonical.value = ''; setRobotsEditor('content', 'inherit', 'inherit', 'inherit', 'inherit'); el.pageMenuLabel.value = ''; el.pageSortOrder.value = '100'; el.pageShowInMenu.checked = false;
  // An untouched new entry holds nothing to lose; the first input marks it.
  loadEditorBody(''); setDirty(false); renderPosts(); renderPages(); el.title.focus(); applyEditorPreviewPreference(); updateCounters(); updateStatusHelp(); rememberUntouchedEntry();
}
async function newPage() {
  if (state.contentDirty && !(await confirmDialog('Unsaved changes', 'There are unsaved changes. Start a new page?', 'New page'))) return;
  state.editorEntry += 1;
  state.currentType = 'page'; state.currentSlug = null; state.originalSlug = null; state.lastAutoSlug = ''; state.lastAutoPageMenuLabel = ''; updateTypeUi(); showEditor('page');
  el.title.value = ''; el.slug.value = ''; state.editorDateUnreadable = false; el.date.value = localDateTimeValue(); el.modified.value = ''; updateModifiedDisplay(''); el.status.value = 'entwurf'; el.category.value = ''; el.tags.value = ''; el.summary.value = ''; el.featuredImage.value = ''; el.featuredImageCaption.value = ''; el.postImage.value = ''; el.postImageAlt.value = ''; el.seoTitle.value = ''; el.postMetaDescription.value = ''; el.canonical.value = ''; setRobotsEditor('content', 'inherit', 'inherit', 'inherit', 'inherit'); el.pageMenuLabel.value = ''; el.pageSortOrder.value = '100'; el.pageShowInMenu.checked = false;
  // An untouched new entry holds nothing to lose; the first input marks it.
  loadEditorBody(''); setDirty(false); renderPosts(); renderPages(); el.title.focus(); applyEditorPreviewPreference(); updateCounters(); updateStatusHelp(); rememberUntouchedEntry();
}
async function openPost(slug) {
  if (state.contentDirty && !(await confirmDialog('Unsaved changes', 'There are unsaved changes. Switch post anyway?', 'Switch'))) return;
  state.editorEntry += 1;
  // Only the newest opening may fill the editor: an answer, error or retry for
  // an earlier one arrives for an entry that is no longer wanted.
  const entry = state.editorEntry;
  const outdated = () => entry !== state.editorEntry;
  let wanted = resolveContentSlug('posts', slug);
  try {
    const data = await api(`/api/post?slug=${encodeURIComponent(wanted)}`);
    if (outdated()) return;
    fillPost(data.post); showEditor('post'); setDirty(false); renderPosts(); renderPages(); await previewCurrent(false);
  } catch (err) {
    if (outdated()) return;
    try {
      await refreshContentState();
      if (outdated()) return;
      const retry = resolveContentSlug('posts', slug);
      if (retry && retry !== wanted) {
        const data = await api(`/api/post?slug=${encodeURIComponent(retry)}`);
        if (outdated()) return;
        fillPost(data.post); showEditor('post'); setDirty(false); renderPosts(); renderPages(); await previewCurrent(false);
        return;
      }
    } catch {}
    if (outdated()) return;
    renderPosts(); renderPages(); if (state.currentPanel === 'posts') renderContentOverview('posts');
    toast(err.message, true);
  }
}
async function openPage(slug) {
  if (state.contentDirty && !(await confirmDialog('Unsaved changes', 'There are unsaved changes. Switch page anyway?', 'Switch'))) return;
  state.editorEntry += 1;
  // Only the newest opening may fill the editor: an answer, error or retry for
  // an earlier one arrives for an entry that is no longer wanted.
  const entry = state.editorEntry;
  const outdated = () => entry !== state.editorEntry;
  let wanted = resolveContentSlug('pages', slug);
  try {
    const data = await api(`/api/page?slug=${encodeURIComponent(wanted)}`);
    if (outdated()) return;
    fillPage(data.page); showEditor('page'); setDirty(false); renderPosts(); renderPages(); await previewCurrent(false);
  } catch (err) {
    if (outdated()) return;
    try {
      await refreshContentState();
      if (outdated()) return;
      const retry = resolveContentSlug('pages', slug);
      if (retry && retry !== wanted) {
        const data = await api(`/api/page?slug=${encodeURIComponent(retry)}`);
        if (outdated()) return;
        fillPage(data.page); showEditor('page'); setDirty(false); renderPosts(); renderPages(); await previewCurrent(false);
        return;
      }
    } catch {}
    if (outdated()) return;
    renderPosts(); renderPages(); if (state.currentPanel === 'pages') renderContentOverview('pages');
    toast(err.message, true);
  }
}
// The tag field is one comma line, so a tag holding a separator itself, such
// as "Berlin, Germany", came back from the editor as two tags (A-02). Same rule
// as join_tag_values on the server: only such a tag is written in quotes.
function joinTagValues(tags) {
  const parts = [];
  for (const raw of Array.isArray(tags) ? tags : []) {
    const tag = String(raw ?? '').replace(/[\r\n]+/g, ' ').trim();
    if (!tag) continue;
    parts.push(/[,;]/.test(tag) || '"\'['.includes(tag[0]) ? `"${tag.replace(/\\/g, '\\\\').replace(/"/g, '\\"')}"` : tag);
  }
  return parts.join(', ');
}
function warnUnreadableDate(entry, isPost = false) {
  // Told once, when the entry is opened; its save fills the form again.
  if (state.fillingFromSave) return;
  const notes = [];
  if (entry.date_unreadable) notes.push(trf(isPost && normalizedContentStatus(entry.status) !== 'entwurf' ? 'The date in this file cannot be read: {value}. The post stays off the website until you enter a date under Details. Saving without one leaves the value in the file.' : 'The date in this file cannot be read: {value}. Enter a date under Details to replace it. Saving without one leaves the value in the file.', {value: entry.date_unreadable}));
  if (entry.modified_unreadable) notes.push(trf('The modified date in this file cannot be read: {value}. The field shows the date of the entry, and saving sets a new modified date.', {value: entry.modified_unreadable}));
  if (notes.length) toast(notes.join(' '), true);
}
function fillPost(post) {
  warnUnreadableDate(post, true);
  state.currentType = 'post'; state.currentSlug = post.slug; state.originalSlug = post.slug; state.editorRevision = post.revision || ''; state.lastAutoSlug = ''; state.lastAutoPageMenuLabel = ''; updateTypeUi();
  el.title.value = post.title || ''; el.slug.value = post.slug || ''; state.editorDateUnreadable = !!post.date_unreadable; el.date.value = post.date_unreadable ? '' : normalizeDateTimeInput(post.date || ''); el.modified.value = normalizeDateTimeInput(post.modified || post.date || ''); updateModifiedDisplay(el.modified.value); el.status.value = normalizedContentStatus(post.status) || 'entwurf'; el.category.value = post.category || ''; el.tags.value = joinTagValues(post.tags); el.summary.value = post.own_summary || ''; el.featuredImage.value = post.featured_image || ''; el.featuredImageCaption.value = post.featured_image_caption || ''; el.postImage.value = post.image || ''; el.postImageAlt.value = post.image_alt || ''; el.postSortOrder.value = post.sort_order || ''; el.seoTitle.value = post.seo_title || ''; el.postMetaDescription.value = post.meta_description || ''; el.canonical.value = post.canonical || ''; setRobotsEditor('content', post.robots || 'index,follow', post.googlebot_robots || '', post.googlebot_news_robots || '', post.bing_robots || ''); loadEditorBody(post.body || ''); updateCounters(); updateStatusHelp();
}
function fillPage(page) {
  warnUnreadableDate(page);
  state.currentType = 'page'; state.currentSlug = page.slug; state.originalSlug = page.slug; state.editorRevision = page.revision || ''; state.lastAutoSlug = ''; const shownMenuLabel = page.menu_label || pageMenuLabelFrom(page.title); state.lastAutoPageMenuLabel = [page.title || '', pageMenuLabelFrom(page.title)].includes(shownMenuLabel) ? shownMenuLabel : ''; updateTypeUi();
  el.title.value = page.title || ''; el.slug.value = page.slug || ''; state.editorDateUnreadable = !!page.date_unreadable; el.date.value = page.date_unreadable ? '' : normalizeDateTimeInput(page.date || ''); el.modified.value = normalizeDateTimeInput(page.modified || page.date || ''); updateModifiedDisplay(el.modified.value); el.status.value = normalizedContentStatus(page.status) || 'entwurf'; el.category.value = ''; el.tags.value = ''; el.summary.value = page.summary || ''; el.featuredImage.value = ''; el.featuredImageCaption.value = ''; el.postImage.value = page.image || ''; el.postImageAlt.value = page.image_alt || ''; el.seoTitle.value = page.seo_title || ''; el.postMetaDescription.value = page.meta_description || ''; el.canonical.value = page.canonical || ''; setRobotsEditor('content', page.robots || 'index,follow', page.googlebot_robots || '', page.googlebot_news_robots || '', page.bing_robots || ''); el.pageMenuLabel.value = shownMenuLabel; el.pageSortOrder.value = page.sort_order || '100'; el.pageShowInMenu.checked = (page.show_in_menu || 'no') !== 'no'; loadEditorBody(page.body || ''); updateCounters(); updateStatusHelp();
}
// base_revision is the saved state the editor opened. Werkstatt refuses the
// save when the entry was saved elsewhere since (U-04).
function collectPost() {
  return { original_slug: state.originalSlug || '', editing_existing: state.originalSlug ? 'yes' : 'no', base_revision: state.originalSlug ? state.editorRevision : '', title: el.title.value.trim() || tr('Untitled post'), slug: el.slug.value.trim(), date: el.date.value || (state.editorDateUnreadable ? '' : localDateTimeValue()), modified: el.modified.value || localDateTimeValue(), status: el.status.value, category: el.category.value.trim(), tags: el.tags.value, summary: el.summary.value.trim(), featured_image: el.featuredImage.value.trim(), featured_image_caption: el.featuredImageCaption.value.trim(), image: el.postImage.value.trim(), image_alt: el.postImageAlt.value.trim(), sort_order: el.postSortOrder.value.trim(), seo_title: el.seoTitle.value.trim(), meta_description: el.postMetaDescription.value.trim(), canonical: el.canonical.value.trim(), robots: el.robots.value, googlebot_robots: el.googlebotRobots.value, googlebot_news_robots: el.googlebotNewsRobots.value, bing_robots: el.bingRobots.value, body: el.body.value };
}
function collectPage() {
  return { original_slug: state.originalSlug || '', editing_existing: state.originalSlug ? 'yes' : 'no', base_revision: state.originalSlug ? state.editorRevision : '', title: el.title.value.trim() || tr('Untitled page'), slug: el.slug.value.trim(), date: el.date.value || (state.editorDateUnreadable ? '' : localDateTimeValue()), modified: el.modified.value || localDateTimeValue(), status: el.status.value, summary: el.summary.value.trim(), image: el.postImage.value.trim(), image_alt: el.postImageAlt.value.trim(), seo_title: el.seoTitle.value.trim(), meta_description: el.postMetaDescription.value.trim(), canonical: el.canonical.value.trim(), robots: el.robots.value, googlebot_robots: el.googlebotRobots.value, googlebot_news_robots: el.googlebotNewsRobots.value, bing_robots: el.bingRobots.value, show_in_menu: el.pageShowInMenu.checked ? 'yes' : 'no', menu_label: el.pageMenuLabel.value.trim(), sort_order: el.pageSortOrder.value || '100', body: el.body.value };
}
// Saves run one at a time, in the order they were asked for: an older text can
// never arrive after a newer one, and a new entry is created only once. Each
// save sends the form as it is when that save starts. Input made while it runs
// stays in the form and keeps the entry unsaved; an answer for an entry that
// is no longer open only updates the lists.
async function saveCurrent(showToast = true) {
  const entry = state.editorEntry;
  const behindAnother = state.savesPending > 0;
  state.savesPending += 1;
  const run = state.saveQueue.then(() => saveEntryNow(entry, behindAnother, showToast));
  state.saveQueue = run.catch(() => {}).finally(() => { state.savesPending -= 1; });
  return run;
}
function editorFields() { return [...el.editorPane.querySelectorAll('input, select, textarea')]; }
// A new entry as it was opened: nothing typed into it is worth saving, and
// saving it would only ask for a title (quitting asked for one, 31.10.2026).
function rememberUntouchedEntry() { state.untouchedEntry = {entry: state.editorEntry, values: editorFields().map(editorFieldValue)}; }
function editorHoldsUntouchedNewEntry() {
  const untouched = state.untouchedEntry;
  if (!untouched || untouched.entry !== state.editorEntry || state.currentSlug) return false;
  // An address or menu label Werkstatt filled in from the title is not input.
  const automatic = field => (field === el.slug && field.value === state.lastAutoSlug) || (field === el.pageMenuLabel && field.value === state.lastAutoPageMenuLabel);
  const values = editorFields().map((field, index) => automatic(field) ? untouched.values[index] : editorFieldValue(field));
  return values.length === untouched.values.length && values.every((value, index) => value === untouched.values[index]);
}
function editorFieldValue(field) { return field.type === 'checkbox' || field.type === 'radio' ? field.checked : field.value; }
// Fills the form from the saved entry, but keeps every field changed after the
// save was sent, and the cursor where it was. Returns whether such newer input
// exists.
function takeOverSavedEntry(item, isPage, sent) {
  const fields = editorFields();
  const current = fields.map(editorFieldValue);
  const active = document.activeElement;
  let selection = null;
  try { if (fields.includes(active) && active.selectionStart !== null) selection = [active.selectionStart, active.selectionEnd, active.selectionDirection]; } catch (err) { selection = null; }
  state.fillingFromSave = true;
  try { if (isPage) fillPage(item); else fillPost(item); } finally { state.fillingFromSave = false; }
  let newer = false;
  fields.forEach((field, index) => {
    if (current[index] === sent[index]) return;
    newer = true;
    if (field.type === 'checkbox' || field.type === 'radio') field.checked = current[index];
    else field.value = current[index];
  });
  // The help explains the status and date now visible, kept input included.
  if (newer) { updateCounters(); updateStatusHelp(); }
  if (selection && editorFieldValue(active) === current[fields.indexOf(active)]) {
    try { active.setSelectionRange(...selection); } catch (err) { /* field without a cursor */ }
  }
  return newer;
}
async function saveEntryNow(entry, behindAnother, showToast) {
  // A save asked for while another one ran has nothing left to do when that one
  // already saved everything, or when another entry is open by now.
  if (entry !== state.editorEntry || (behindAnother && !state.contentDirty)) return null;
  try {
    if (!el.title.value.trim()) {
      const message = state.currentType === 'page' ? 'Please enter a page title.' : 'Please enter a post title.';
      // The entry that needs the title is shown, not asked for out of sight.
      if (!document.body.classList.contains('editor-mode')) showEditor(state.currentType === 'page' ? 'page' : 'post');
      el.title.focus();
      throw new Error(tr(message));
    }
    const isPage = state.currentType === 'page';
    const endpoint = isPage ? '/api/save-page' : '/api/save-post';
    if (!state.currentSlug && state.lastAutoSlug && el.slug.value === state.lastAutoSlug) updateSlugFromTitle();
    const payload = isPage ? collectPage() : collectPost();
    const sent = editorFields().map(editorFieldValue);
    const data = await api(endpoint, {method:'POST', body: JSON.stringify(payload)});
    // A renamed entry takes its menu links along on the server; the menu
    // editor has to show them, or the next settings save writes the old
    // address back (U-03).
    state.site = data.site || state.site;
    state.trash = data.trash || state.trash;
    if (isPage) state.pages = data.pages || state.pages;
    else { state.posts = data.posts || state.posts; state.tags = data.tags || state.tags; renderTags(); }
    const stillOpen = entry === state.editorEntry;
    if (stillOpen) {
      if (takeOverSavedEntry(isPage ? data.page : data.post, isPage, sent)) setDirty(true);
      else setClean('content');
    }
    invalidateDerivedChecks(false);
    renderPosts();
    renderPages();
    renderContentOverview(isPage ? 'pages' : 'posts');
    renderMenuEditor(true); renderWidgetEditor(true); renderStructurePreview();
    await refreshMedia(false);
    if (showToast) toast('Saved.');
    if (stillOpen) await previewCurrent(false);
    followMovedLinks((isPage ? data.page : data.post)?.moved_links);
    return data;
  } catch (err) {
    if (showToast) { toast(err.message, true); shownError(err); }
    throw err;
  }
}
// A post or page was saved with a new address. Its menu link moved along on the
// server; the texts of other posts and pages that still link to the old address
// are named here, and Werkstatt offers to move their links. Nothing happens on
// its own, and the question never lands on another dialog or a running
// operation: it waits until the interface is quiet (TP-4).
// Saves made on the way to a build may move addresses: their offers are collected, answered, and only then
// is the website built, so that what is built holds what was chosen (N03).
// The footer text and widget texts of the form, as moved_links.moved_draft gave them back: only the links differ.
function takeMovedDraft(moved) {
  if (typeof moved.footer_text === 'string' && moved.footer_text !== el.footerText.value) el.footerText.value = moved.footer_text;
  const rows = $$('#widgetList .widget-row').filter(row => { const item = widgetItemFromRow(row); return item.title || item.type; });
  (Array.isArray(moved.widgets) ? moved.widgets : []).forEach((widget, index) => {
    const field = rows[index]?.querySelector('[data-field="text"]');
    if (field && typeof widget?.text === 'string' && widget.text !== field.value.trim()) field.value = widget.text;
  });
}
function followMovedLinks(moved) {
  if (Array.isArray(state.collectedMovedLinks)) { if (moved) state.collectedMovedLinks.push(moved); return; }
  offerMovedLinks(moved).catch(() => {});
}
// One save after the other, each offer answered before the next save: a second change that moves an address the
// first one just moved links to finds those links then (T03). The open entry goes first, so that links moved by the
// change of the structure do not meet it unsaved; it is read again if its file changes.
async function saveSettlingMovedLinks() {
  if (!state.settingsDirty && !state.contentDirty) return;
  const steps = [
    async () => { if (state.contentDirty && editorHoldsUntouchedNewEntry()) setClean('content'); if (state.contentDirty) await saveCurrent(false); },
    async () => { if (state.settingsDirty) await saveSettings(false); },
  ];
  for (const step of steps) {
    state.collectedMovedLinks = [];
    let offers = [];
    // The entry is saved without its own message on the way to a build or a check; a refused save (a post
    // without a title) only put the cursor into the field and said nothing (W110-01). An error not yet shown
    // is said here, once, for every caller.
    try { await step(); }
    catch (err) { if (!err?.werkstattShown) { toast(err?.message || String(err), true); shownError(err); } throw err; }
    finally { offers = state.collectedMovedLinks || []; state.collectedMovedLinks = null; }
    for (const moved of offers) await offerMovedLinks(moved);
  }
}
// True when links were moved.
async function offerMovedLinks(moved) {
  const own = Number(moved?.own_html_links || 0);
  // Links in the own HTML of head and body are named, not changed: that HTML is code of its own (V102-01).
  const ownNote = own ? ' ' + trf('Your custom HTML in the head or at the end still links to old addresses ({count}). Please change these links there yourself.', {count: String(own)}) : '';
  if (!moved || (!moved.entries && !(moved.kept || []).length && !own)) return false;
  const busy = () => !el.modal.hidden || (el.operationProgress && !el.operationProgress.hidden);
  for (let waited = 0; busy() && waited < 900; waited += 1) await new Promise(resolve => setTimeout(resolve, 200));
  if (busy()) return false;
  const quote = uiLanguage() === 'en' ? ['“', '”'] : ['„', '“'];
  // Only pages whose head has no place for the date they show link there: nothing to offer, but they are named (AP-78).
  if (!moved.entries) {
    if ((moved.kept || []).length) toast(trf('Still linking to the old address {old}: {titles}. Werkstatt leaves it as it is, so that the date it shows stays. Please change the link there yourself.',
      {old: moved.old, titles: moved.kept.map(row => quote[0] + row.title + quote[1]).join(', ')}) + ownNote);
    else toast(ownNote.trim());
    return false;
  }
  const titles = (moved.titles || []).map(title => quote[0] + title + quote[1]).join(', ') + (moved.entries > (moved.titles || []).length ? ', …' : '');
  // After a change of the structure the links lead to several old addresses, each with its new one (V102-01).
  const several = Array.isArray(moved.pairs);
  const text = trf(several
    ? (moved.entries === 1
      ? 'One post or page still links to old addresses of the website, e.g. {old}: {titles}. Werkstatt can point the links at the new addresses. Nothing else is changed.'
      : '{count} posts and pages still link to old addresses of the website, e.g. {old}: {titles}. Werkstatt can point the links at the new addresses. Nothing else is changed.')
    : (moved.entries === 1
      ? 'One post or page still links to the old address {old}: {titles}. Werkstatt can point the links at {new}. Nothing else is changed.'
      : '{count} posts and pages still link to the old address {old}: {titles}. Werkstatt can point the links at {new}. Nothing else is changed.'), {count: String(moved.entries), old: moved.old, new: moved.new, titles});
  if ((await modalDialog({title: several ? 'Links to old addresses' : 'Links to the old address', text, okText: 'Update links', cancelText: 'Leave as they are'})) === null) { if (ownNote) toast(ownNote.trim()); return false; }
  try {
    // What the offer named comes back as it was: references relative to their page and what an import brought (WS-103-03, T02).
    const scope = {relative: moved.relative, skip: moved.skip, site: moved.site === true ? undefined : moved.site};
    // Settings not saved yet bring their footer text and widgets along: they come back with the same links moved, or
    // saving them afterwards wrote the old links back over the ones just moved (U03).
    const draft = state.settingsDirty ? {footer_text: el.footerText.value, widgets: collectWidgets()} : undefined;
    if (draft) scope.draft = draft;
    const data = await api('/api/move-links', {method:'POST', body: JSON.stringify(several ? {pairs: moved.pairs, ...scope} : {old: moved.old, new: moved.new, ...scope})});
    state.posts = data.posts || state.posts;
    state.pages = data.pages || state.pages;
    // The footer text and the widgets may have followed too: the form shows them as saved, unless it holds changes.
    if (data.site && !state.settingsDirty) { state.site = data.site; fillSettings(); rememberSettingsBase(); renderMenuEditor(); renderWidgetEditor(); }
    else if (draft && data.moved?.draft) takeMovedDraft(data.moved.draft);
    invalidateDerivedChecks(false);
    renderPosts(); renderPages();
    if (state.currentPanel === 'posts' || state.currentPanel === 'pages') renderContentOverview(state.currentPanel);
    // The open entry may be one of them: it is read again, so that the next save does not meet a text changed elsewhere.
    const open = (data.moved?.changed || []).some(row => row.slug === state.originalSlug && row.kind === (state.currentType === 'page' ? 'pages' : 'posts'));
    if (open && !state.contentDirty && document.body.classList.contains('editor-mode')) await (state.currentType === 'page' ? openPage(state.originalSlug) : openPost(state.originalSlug));
    // A page whose head has no place for the date it shows stays as it is, or that date had changed (AP-75).
    const kept = (data.moved?.kept || []).map(row => quote[0] + row.title + quote[1]).join(', ');
    toast(trf(data.moved?.links === 1 ? 'One link updated.' : '{count} links updated.', {count: String(data.moved?.links || 0)})
      + (kept ? ' ' + trf('Not updated, so that the date it shows stays: {titles}. Please change the link there yourself.', {titles: kept}) : '') + ownNote);
    return true;
  } catch (err) { toast(err.message, true); return false; }
}
// Until a preview document has loaded, previewPendingScroll holds the place it
// is to get, because the document itself still reads 0. Once the reader
// scrolls it, their position becomes that place, even if it is 0. The new
// document appears a moment after srcdoc is set, so it is looked for once per
// frame until it is found or a newer answer takes over. Before it has loaded
// only the reader scrolls it, so a position other than 0 found then is theirs.
function followReaderWhileLoading(answer, previousDocument) {
  if (answer !== state.previewAnswer || !el.previewFrame.isConnected) return;
  let doc = null;
  try { doc = el.previewFrame.contentDocument; } catch (err) { return; }
  if (!doc || doc === previousDocument || doc.URL !== 'about:srcdoc') {
    requestAnimationFrame(() => followReaderWhileLoading(answer, previousDocument));
    return;
  }
  const view = doc.defaultView;
  if (!view) return;
  // The images are bound once the document is read. Its load waits for every
  // picture, and in Chromium a document replaced quickly could wait on them
  // without end: no load came, and its images were not editable (A-03).
  if (doc.readyState === 'loading') doc.addEventListener('DOMContentLoaded', () => bindPreviewImageEditing(), {once: true});
  else bindPreviewImageEditing();
  // The listener belongs to this document: once a newer one replaces it, it
  // no longer scrolls and is discarded together with the listener.
  const follow = () => {
    if (state.previewPendingScroll !== null) state.previewPendingScroll = view.scrollY;
  };
  if (view.scrollY) follow();
  view.addEventListener('scroll', follow, {passive: true});
  if (previewDeliversEvents(doc)) return;
  // Safari hands no event of this frame on (L-06): its place is read once a
  // frame while it loads. Only a change is the reader's; the new document
  // starts at the top, and that 0 must not replace the place it is to get.
  // Its images are bound as soon as it is read, as DOMContentLoaded would.
  let seen = view.scrollY;
  const look = () => {
    let current = null;
    try { current = el.previewFrame.contentDocument; } catch { return; }
    if (answer !== state.previewAnswer || current !== doc) return;
    if (doc.readyState !== 'loading') bindPreviewImageEditing();
    if (state.previewPendingScroll === null) return;
    if (view.scrollY !== seen) {
      seen = view.scrollY;
      state.previewPendingScroll = seen;
    }
    requestAnimationFrame(look);
  };
  requestAnimationFrame(look);
}
// L-06, L-07: the preview is a frame without scripts. Safari hands none of its
// events - no scroll, no click, no key - to the listeners Werkstatt gives it;
// Chrome and Firefox do. Asked once per document by an event of its own.
const previewEventsAsked = new WeakMap();
function previewDeliversEvents(doc) {
  if (!doc) return false;
  if (previewEventsAsked.has(doc)) return previewEventsAsked.get(doc);
  let delivered = false;
  try {
    const heard = () => { delivered = true; };
    doc.addEventListener('werkstatt-probe', heard);
    doc.dispatchEvent(new Event('werkstatt-probe'));
    doc.removeEventListener('werkstatt-probe', heard);
  } catch { delivered = false; }
  previewEventsAsked.set(doc, delivered);
  return delivered;
}
async function previewCurrent(showToast = true) {
  if (!document.body.classList.contains('editor-mode') && showToast) {
    toast('Preview is only available in the editor.', true);
    return;
  }
  // An answer can arrive after a newer request was sent or another entry was
  // opened. It then belongs to an older state and is dropped, errors included.
  const entry = state.editorEntry;
  const request = ++state.previewRequest;
  const outdated = () => entry !== state.editorEntry || request !== state.previewRequest;
  try {
    const payload = state.currentType === 'page' ? {...collectPage(), type:'page'} : {...collectPost(), type:'post'};
    const data = await api('/api/preview', {method:'POST', body: JSON.stringify(payload)});
    if (outdated()) return;
    // A fresh preview document starts at the top. While the same entry is being
    // edited, keep the reader where they were instead of jumping back up. The
    // slug cannot tell entries apart: it is empty until the first save and
    // changes on renaming, so every opening of the editor counts as its own.
    const previewKey = entry;
    // A document that has not finished loading is not scrolled back yet; its
    // position then reads 0, so the target it was given still applies.
    let keepScroll = 0;
    if (state.previewScrollKey === previewKey) {
      if (state.previewPendingScroll !== null) keepScroll = state.previewPendingScroll;
      else { try { keepScroll = el.previewFrame.contentWindow?.scrollY || 0; } catch (err) { keepScroll = 0; } }
    }
    state.previewScrollKey = previewKey;
    state.previewPendingScroll = keepScroll;
    const answer = ++state.previewAnswer;
    let previousDocument = null;
    try { previousDocument = el.previewFrame.contentDocument; } catch (err) { previousDocument = null; }
    // The place is read on loading, as the reader may have chosen another one
    // meanwhile. The previous document can still finish loading before the
    // new one replaces it; its load event leaves the place to the new one.
    el.previewFrame.onload = () => {
      let doc = null;
      try { doc = el.previewFrame.contentDocument; } catch (err) { doc = null; }
      if (doc === previousDocument) return;
      const place = state.previewPendingScroll;
      state.previewPendingScroll = null;
      bindPreviewImageEditing();
      if (place) { try { el.previewFrame.contentWindow.scrollTo(0, place); } catch (err) { /* preview not scrollable */ } }
    };
    // The keyboard's place is read from the document shown. One not bound yet
    // had no focus of its own, so the place found before stays (A-03).
    // While a dialog is open the place is the one it was opened from.
    const carry = previewKeyboardImageIndex(previousDocument);
    if (el.modal.hidden && (carry !== null || !previousDocument || boundPreviewDocuments.has(previousDocument))) state.previewFocusCarry = carry;
    el.previewFrame.srcdoc = data.html;
    followReaderWhileLoading(answer, previousDocument);
    if (showToast) toast('Preview updated.');
  } catch (err) { if (!outdated()) toast(err.message, true); }
}
async function buildSite(showToast = true, showProgress = true) {
  // Only one build at a time: fast double-clicks (e.g. on "Open website") would otherwise stack multiple builds. The server serializes additionally.
  if (state.buildInFlight) { toast('The website is currently being built — please wait …'); return null; }
  try { await saveSettlingMovedLinks(); } catch (err) { return null; }
  state.buildInFlight = true;
  document.body.classList.add('is-building');
  const run = async update => {
    update({message:'Saving pending changes …', detail:'Werkstatt will then generate the static files in public/.'});
    await saveIfDirty();
    update({message:'Building the website …', detail:'Processing posts, pages, navigation and local media.'});
    const data = await api('/api/build', {method:'POST', body: '{}'});
    state.lastBuild = localDateTimeValue(); state.dueNoticeShown = true;
    update({message:'Applying the result …', detail:'Updating structure and check status.'});
    if (data.result.structure) { state.structure = data.result.structure; renderStructurePreview(); }
    invalidateDerivedChecks(state.currentPanel === 'safety');
    await followDueScheduledPosts();
    const warn = (data.result.warnings || []).length ? ' ' + tr('Warning: URL conflicts in the structure.') : '';
    const heldBack = data.result.held_back || [];
    const held = heldBack.length ? ' ' + trf('Held back, the date cannot be read ({count}): {names}.', {count: heldBack.length, names: heldBack.slice(0, 5).join(', ') + (heldBack.length > 5 ? ' …' : '')}) : '';
    const leftOut = data.result.menu_left_out || [];
    const menu = leftOut.length ? ' ' + trf('Menu items left out, their target is not online ({count}): {names}.', {count: leftOut.length, names: leftOut.slice(0, 5).join(', ') + (leftOut.length > 5 ? ' …' : '')}) : '';
    const themeMissing = data.result.theme_missing ? ' ' + trf('Built with the Werkstatt theme because the chosen theme "{name}" is missing.', {name: data.result.theme_missing}) : '';
    if (showToast) toast(trf('Website built: {posts}, {pages}.{suffix}', {posts: contentCountLabel('posts', data.result.count), pages: contentCountLabel('pages', data.result.pages || 0), suffix: warn + held + menu + themeMissing}) + openEntryPublicationNote() + nextScheduledNote(), !!heldBack.length || !!themeMissing);
    return data;
  };
  try {
    return showProgress
      ? await runOperationProgress({title:'Building website', message:'Preparing the build …', detail:'The output remains fully local.'}, run)
      : await run(() => {});
  } catch (err) { toast(err.message, true); throw shownError(err); }
  finally { state.buildInFlight = false; document.body.classList.remove('is-building'); }
}
// A scheduled post whose time has come is on the website after a build. The
// lists, the status filter and the choice of link targets still had it as
// scheduled until Werkstatt was loaded anew (WN-03). The publish check, the
// stability report and the full run build as well. Only the posts are read
// again, and only while one is scheduled: settings and editor stay as they
// are. The overview shown is drawn anew with its filters, page and selection.
// The note under the status of an open post is read again after every build,
// from the editor's own fields: it still said "Scheduled: not on the website
// yet" (WN-03 C). Settings saved before the build read the posts already, and
// then no post was left scheduled to bring the note along (WN-03 D).
async function followDueScheduledPosts() {
  if (document.body.classList.contains('editor-mode')) updateStatusHelp();
  if (!(state.posts || []).some(item => item?.scheduled)) return;
  try {
    const data = await api('/api/state');
    if (Array.isArray(data.posts)) state.posts = data.posts;
    renderPosts();
    if (state.currentPanel === 'posts') renderContentOverview('posts');
  } catch { /* they follow with the next load */ }
}
async function saveIfDirty() {
  if (state.settingsDirty) await saveSettings(false);
  if (state.contentDirty && editorHoldsUntouchedNewEntry()) setClean('content');
  if (state.contentDirty) await saveCurrent(false);
}
async function openSite() {
  const btn = el.designOpenPreviewBtn;
  const prevLabel = btn ? btn.textContent : '';
  // Make explicit saving visible: the public preview is built from the saved
  // state, so open changes are saved beforehand.
  const hadUnsaved = state.settingsDirty || state.contentDirty;
  if (btn) { btn.disabled = true; btn.textContent = tr('Building …'); }
  try {
    await saveSettlingMovedLinks();
    await runOperationProgress({title:'Preparing website', message:'Saving pending changes …', detail:'The local website will then be rebuilt and opened.'}, async update => {
      const data = await buildSite(false, false);
      if (!data) return;
      update({message:'Opening the website …', detail:'The local browser receives the newly generated output.'});
      await api('/api/open-site', {method:'POST', body:'{}'});
      toast(tr(hadUnsaved ? 'Changes saved · website built and opened in the browser.' : 'Website freshly built and opened in the browser.') + openEntryPublicationNote() + nextScheduledNote());
    });
  } catch (err) { toast(err.message, true); }
  finally { if (btn) { btn.disabled = false; btn.textContent = prevLabel; } }
}
async function openPublicFolder() {
  try {
    await saveSettlingMovedLinks();
    await runOperationProgress({title:'Preparing upload folder', message:'Rebuilding the website …', detail:'Werkstatt will then open the local public/ folder.'}, async update => {
      const data = await buildSite(false, false);
      if (!data) return;
      update({message:'Opening upload folder …', detail:'The contents of public/ are now ready to upload.'});
      await api('/api/open-public', {method:'POST', body:'{}'});
      toast(tr('Upload folder freshly built and opened. Upload the contents of public/.') + openEntryPublicationNote() + nextScheduledNote());
    });
  } catch (err) { toast(err.message, true); }
}
async function waitForServerShutdown(timeoutMs = 5000) { const start = Date.now(); while (Date.now() - start < timeoutMs) { await new Promise(resolve => setTimeout(resolve, 250)); try { await fetch('/api/health', {cache:'no-store'}); } catch (err) { return true; } } return false; }
// Quitting replaces the interface and stops the server, so unsaved content and
// settings are decided on first: save them, discard them, or stay.
async function confirmQuit() {
  await Promise.all([state.saveQueue, state.settingsQueue]);
  if (!state.dirty) return confirmDialog('Quit Werkstatt?', 'Werkstatt will quit. You can open it again later using the start file.', 'Quit');
  const choice = await modalDialog({title: 'Quit with unsaved changes?', text: 'There are unsaved changes. Save them before quitting, or discard them?', okText: 'Save and quit', altText: 'Discard and quit', cancelText: 'Cancel'});
  if (choice === null) return false;
  if (choice === MODAL_ALT) { setClean('both'); return true; }
  // An offer to move links that this save brings is answered first: after it the project is replaced or Werkstatt is gone.
  try { await saveSettlingMovedLinks(); } catch (err) { toast(err.message, true); return false; }
  if (state.dirty) { toast('Werkstatt stays open: something changed while saving. Save again or quit.'); return false; }
  return true;
}
// Before something fills the open forms and the editor anew from the saved
// project (an import, sample content following the language), unsaved
// changes get the same choice as when quitting; filled anew without it they
// were gone without a word (F01, F03). False when the user cancels,
// 'discard' when the changes may go: the caller drops them only once its
// own step really starts, so a later cancel keeps them unsaved (UF05).
async function settleUnsavedChanges(title, text) {
  // Changes a save already sent is carrying are not open: the step that
  // replaces the project waits for that save (N01-R1). Waiting for it here
  // instead held the question back until the save was answered.
  const contentOpen = state.contentDirty && !(state.savesPending > 0);
  const settingsOpen = state.settingsDirty && !(state.settingsSavesPending > 0);
  if (!contentOpen && !settingsOpen) return true;
  const choice = await modalDialog({title, text, okText: 'Save and continue', altText: 'Discard and continue', cancelText: 'Cancel'});
  if (choice === null) return false;
  if (choice === MODAL_ALT) return 'discard';
  // An offer to move links that this save brings is answered first: after it the project is replaced or Werkstatt is gone.
  try { await saveSettlingMovedLinks(); } catch (err) { toast(err.message, true); return false; }
  if (state.contentDirty || state.settingsDirty) { toast('Something changed while saving. Please try again.', true); return false; }
  return true;
}
// The confirmation comes at once, also while a save is running (N01-R1). The
// project is replaced only once that save is answered and nothing is left
// unsaved: input made after it was sent, or a save that failed, gets the same
// choice again (UFG02). Discarded changes are not asked for again. The caller
// marks them saved only once its step has worked (UFG04).
async function settleBeforeReplacing(settled, title, text) {
  if (settled === 'discard') return 'discard';
  // A queue settles only after its count went down; one that is settled and
  // the same as before has nothing more to wait for.
  while (state.savesPending > 0 || state.settingsSavesPending > 0) {
    const queues = [state.saveQueue, state.settingsQueue];
    await Promise.all(queues);
    if (queues[0] === state.saveQueue && queues[1] === state.settingsQueue) break;
  }
  return settleUnsavedChanges(title, text);
}
async function shutdownStudio() { if (!(await confirmQuit())) return; try { await api('/api/shutdown', {method:'POST', body:'{}'}); const stopped = await waitForServerShutdown(); document.body.innerHTML = stopped ? '<main class="shutdown-screen"><h1>Werkstatt has quit.</h1><p>The local server is closed. You can close this browser window now.</p></main>' : '<main class="shutdown-screen"><h1>Werkstatt is quitting …</h1><p>If this message stays visible, close the window and start Werkstatt later using the start file.</p></main>'; } catch (err) { toast(err.message, true); } }

// What the status of the open entry means for the website. Saving keeps an
// entry locally; the status and, for posts, a future date decide whether the
// next build puts it on the website.
function editorEntryIsScheduled() {
  if (state.currentType === 'page' || normalizedContentStatus(el.status.value) === 'entwurf' || !el.date.value) return false;
  const date = new Date(el.date.value);
  return !Number.isNaN(date.getTime()) && date > new Date();
}
function editorDateLabel() {
  const date = new Date(el.date.value);
  return Number.isNaN(date.getTime()) ? el.date.value : date.toLocaleString(labelLang() === 'de' ? 'de-DE' : 'en-GB', {dateStyle: 'medium', timeStyle: 'short'});
}
function updateStatusHelp() {
  if (!el.statusHelp) return;
  const status = normalizedContentStatus(el.status.value);
  if (status === 'entwurf') el.statusHelp.textContent = tr('Draft: saved locally in Werkstatt, not part of the built website.');
  else if (editorEntryIsScheduled()) el.statusHelp.textContent = trf('Scheduled: not on the website yet. It comes in with the first build after {date}; upload the website again after that build.', {date: editorDateLabel()});
  else if (state.currentType !== 'page' && state.editorDateUnreadable && !el.date.value) el.statusHelp.textContent = tr('Stays off the website until you enter a date.');
  else if (status === 'archiviert') el.statusHelp.textContent = tr('Archived: stays public on the website the next time it is built.');
  else el.statusHelp.textContent = tr('Appears on the website the next time it is built.');
}
// Why the saved entry open in the editor is not on the website just built.
function openEntryPublicationNote() {
  if (!document.body.classList.contains('editor-mode') || !state.currentSlug) return '';
  const title = el.title.value.trim() || state.currentSlug;
  if (normalizedContentStatus(el.status.value) === 'entwurf') return ' ' + trf('“{title}” is a draft and is not on the website.', {title});
  if (editorEntryIsScheduled()) return ' ' + trf('“{title}” is scheduled for {date}: it comes in with the first build after that; then upload the website again.', {title, date: editorDateLabel()});
  return '';
}
// A scheduled post never appears by itself: the website is files the user
// uploads, and the post comes in with the first build after its time (GZ-1).
// Due: its time has come since the last build, so the built website lacks it.
function scheduledPostDate(item) {
  const status = normalizedContentStatus(item?.status);
  return status === 'entwurf' || item?.held_back ? '' : normalizeDateTimeInput(item?.date || '');
}
// Due is what was still scheduled when it was last saved (every save sets
// "modified") and became due since the last build; a post written with the
// current date was never scheduled (GZ-3).
function scheduledPostsDue() {
  if (!state.lastBuild) return [];
  const now = localDateTimeValue();
  return (state.posts || []).filter(item => {
    const date = scheduledPostDate(item);
    return date && date > state.lastBuild && date <= now && normalizeDateTimeInput(item.modified) < date;
  });
}
function nextScheduledPost() {
  const now = localDateTimeValue();
  return (state.posts || []).filter(item => scheduledPostDate(item) > now).sort((a, b) => scheduledPostDate(a).localeCompare(scheduledPostDate(b)))[0] || null;
}
function noteDueScheduledPosts() {
  if (state.dueNoticeShown) return;
  const due = scheduledPostsDue();
  if (!due.length) return;
  state.dueNoticeShown = true;
  toast(trf('Scheduled posts are due but not on the built website yet ({count}): {names}. Build the website, then upload it again.', {count: due.length, names: due.slice(0, 5).map(item => trf('“{title}”', {title: item.title || item.slug})).join(', ') + (due.length > 5 ? ' …' : '')}), true);
}
// After a build: when the next scheduled post comes, unless the open entry already said so.
function nextScheduledNote() {
  const next = nextScheduledPost();
  if (!next || (state.currentType === 'post' && next.slug === state.currentSlug)) return '';
  return ' ' + trf('Next scheduled post: “{title}” on {date}. It comes in with the first build after that; then upload the website again.', {title: next.title || next.slug, date: serverDisplayLabel(next.display_datetime || '') || next.date});
}
function editorBodyChanged() { setDirty(true); updateCounters(); scheduleEditorPreview(); }
// The toolbar and the dialogs write into the text the way typing does, through
// the browser's own editing: Ctrl+Z, Ctrl+Shift+Z and the undo/redo buttons then
// take a change back like a typed one. setRangeText and value= left no step to
// undo, and Chrome's redo then put old text in twice (RZ-1). Loading an entry
// still sets the value, which starts a fresh history for it.
function replaceBodyRange(text, start, end, mode = 'end') {
  const area = el.body;
  const original = area.value;
  const expected = original.slice(0, start) + text + original.slice(end);
  if (expected !== original) {
    try {
      area.focus();
      area.setSelectionRange(start, end);
      // Only into the text itself: a hidden editor takes no focus, and the browser would write into another field.
      if (document.activeElement === area) document.execCommand(text ? 'insertText' : 'delete', false, text);
    } catch (_err) { /* the fallback below writes it */ }
    if (area.value !== expected) {
      if (area.value === original) area.setRangeText(text, start, end);
      else area.value = expected;
    }
  }
  area.focus();
  if (mode === 'select') area.setSelectionRange(start, start + text.length);
  else area.setSelectionRange(start + text.length, start + text.length);
  editorBodyChanged();
}
function editorHistory(command) {
  el.body.focus();
  if (document.activeElement !== el.body) return;
  try { document.execCommand(command); } catch (_err) { /* nothing to take back */ }
}
// The format buttons switch: on marked text that already has the format they
// take it off again, as other editors do; pressing B on bold text wrapped it in
// a second pair of stars (PE-7). Whether text has a format is read the way the
// website reads it (inlineMarkdownReading): marks the website shows as
// characters are text and stay; "__Text___" lost four of them and "\__Text__"
// its underscores (PF-1). A change is made only when the website then shows
// the same characters with only that format changed, and only on the marked
// text; parts of a bold text and several bold words in one selection switch
// as well. Where the text cannot be read so (an HTML link, code, several
// blocks), nothing changes: marks set there blindly made bold text italic
// as well (PG-1). Blanks at the ends of a selection stay outside the marks.
const FORMAT_MARKS = {'**': 'strong', '*': 'em', '~~': 's', '++': 'u', '`': 'code'};
let lastCodeBlock = null;
// Every text the editor loads counts: a post, a page, a new entry, the same
// one again. The code block button takes back its last insertion only in the
// text it made it in; another post with the same text lost its code (PH-3).
let editorBodyLoads = 0;
function loadEditorBody(text) {
  el.body.value = text;
  editorBodyLoads++;
  lastCodeBlock = null;
}
// The part of the text a change replaces: [new text, from, to] for replaceBodyRange.
function bodyDiff(value, text) {
  let from = 0, oldEnd = value.length, newEnd = text.length;
  while (from < oldEnd && from < newEnd && value[from] === text[from]) from++;
  while (oldEnd > from && newEnd > from && value[oldEnd - 1] === text[newEnd - 1]) { oldEnd--; newEnd--; }
  return [text.slice(from, newEnd), from, oldEnd];
}
function wrapSelection(before, after, placeholder) {
  const area = el.body; const value = area.value;
  let start = area.selectionStart, end = area.selectionEnd;
  if (before.includes('\n')) return codeBlockButton(value, start, end, before, after, placeholder);
  while (start < end && /\s/.test(value[start])) start++; while (end > start && /\s/.test(value[end - 1])) end--;
  const format = FORMAT_MARKS[before];
  const change = !format ? null : start < end ? formatSwitch(value, start, end, format, before) : formatNewWord(value, start, tr(placeholder), format, before);
  if (change && change.text !== value) {
    replaceBodyRange(...bodyDiff(value, change.text), 'select');
    area.setSelectionRange(change.selection[0], change.selection[1]);
    return;
  }
  area.focus();
  area.setSelectionRange(start, end);
}
// A new formatted word at the cursor: the word with its marks, checked like
// a change; writing the word itself changes nothing else the website shows.
function formatNewWord(value, at, word, format, mark) {
  const text = value.slice(0, at) + word + value.slice(at);
  const change = formatSwitch(text, at, at + word.length, format, mark);
  if (!change || change.text === text) return null;
  const was = markdownInlineUnitAt(value, at, at), is = markdownInlineUnitAt(text, at, at + word.length);
  const seen = (unit, skip) => { const reading = unit && inlineMarkdownReading(unit.text); return reading && reading.seq.filter(item => !skip(unit.abs[item.at]) && !PY_SPACE_RE.test(item.ch)).map(item => item.ch + [...item.fmt].sort().join()); };
  const after = seen(is, position => position >= at && position < at + word.length);
  if (!after) return null;
  if (was) {
    const before = seen(was, () => false);
    if (!before || before.join('\u0000') !== after.join('\u0000')) return null;
  } else {
    const lines = value.split('\n'), line = value.slice(0, at).split('\n').length - 1;
    if (lines[line] || lines[line - 1] || lines[line + 1] || after.length) return null;
  }
  return change;
}
// The code block button puts its fences on lines of their own, so no word
// beside it becomes the language of a block; a second press right after takes
// back exactly what the first one did. It wrapped its own fences again and
// "nach" in "vor Text nach" vanished as a language name (PG-2).
function codeBlockButton(value, start, end, before, after, placeholder) {
  const last = lastCodeBlock;
  lastCodeBlock = null;
  if (last && last.load === editorBodyLoads && last.value === value && start >= last.from && end <= last.to) {
    replaceBodyRange(...bodyDiff(value, value.slice(0, last.from) + last.original + value.slice(last.to)), 'select');
    el.body.setSelectionRange(last.from, last.from + last.original.length);
    return;
  }
  const off = start < end ? codeBlockAround(value, start, end) : null;
  if (off) return replaceBodyRange(off.text, off.start, off.end, 'select');
  const lead = start > 0 && value[start - 1] !== '\n' ? '\n' : '';
  const tail = end < value.length && value[end] !== '\n' ? '\n' : '';
  const insert = lead + before + (value.slice(start, end) || tr(placeholder)) + after + tail;
  replaceBodyRange(insert, start, end, 'select');
  lastCodeBlock = {value: el.body.value, load: editorBodyLoads, from: start, to: start + insert.length, original: value.slice(start, end)};
}
const markdownBlockShape = text => { const units = []; markdownWithoutCode(text, 0, null, false, units); return units.map(found => `${found.kind}:${found.first}:${found.count}:${found.cols || ''}`).join('|'); };
// A code block the button made: its fences stand alone on their lines and
// the marked lines are its code. "x```" before or a fence of another block
// is text and stays (PF-1).
function codeBlockAround(text, start, end) {
  const lines = text.split('\n'); const units = [];
  markdownWithoutCode(text, 0, null, false, units);
  const kindOf = line => { const unit = units.find(found => found.first <= line && line < found.first + found.count && !found.cols); return unit ? unit.kind : ''; };
  const lineOf = position => text.slice(0, position).split('\n').length - 1;
  const codeLines = (from, to) => { for (let line = from; line <= to; line++) if (kindOf(line) !== 'code') return false; return true; };
  const outside = start >= 4 && text.slice(start - 4, start) === '```\n' && text.slice(end, end + 4) === '\n```';
  const first = lineOf(start), last = lineOf(end);
  if (outside && lines[first - 1] === '```' && lines[last + 1] === '```' && kindOf(first - 1) === 'fence-open' && kindOf(last + 1) === 'fence-close' && codeLines(first, last)) return {text: text.slice(start, end), start: start - 4, end: end + 4};
  const selected = text.slice(start, end);
  if (selected.length > 8 && selected.startsWith('```\n') && selected.endsWith('\n```') && (start === 0 || text[start - 1] === '\n') && (end === text.length || text[end] === '\n')
    && kindOf(first) === 'fence-open' && kindOf(last) === 'fence-close' && lines[first] === '```' && lines[last] === '```' && codeLines(first + 1, last - 1)) return {text: selected.slice(4, -4), start, end};
  return null;
}
// White space and word characters as the website's Python reads them.
const PY_SPACE = '\\p{White_Space}\\x1c-\\x1f';
const PY_SPACE_RE = new RegExp(`[${PY_SPACE}]`, 'u');
const PY_STRIP_RE = new RegExp(`^[${PY_SPACE}]+|[${PY_SPACE}]+$`, 'gu');
const INLINE_FORMATS = ['strong', 'em', 's', 'u', 'code'];
// The marks of werkstatt_lib/markdown.py inline_markdown, in its order.
const INLINE_MARK_RULES = (() => {
  const S = `[^${PY_SPACE}]`, W = '[\\p{L}\\p{N}_]', NW = '[\\p{L}\\p{N}_+]';
  return [
    [`\\*\\*\\*(?=${S})((?:[^*]|\\*(?!\\*))+?)(?<=${S})\\*\\*\\*`, ['em', 'strong']],
    [`\\*\\*(?=${S})((?:[^*]|\\*(?!\\*))+?)(?<=${S})\\*\\*`, ['strong']],
    [`(?<!${W})___(?=${S})((?:[^_]|_(?!_))+?)(?<=${S})___(?!${W})`, ['em', 'strong']],
    [`(?<!${W})__(?=${S})((?:[^_]|_(?!_))+?)(?<=${S})__(?!${W})`, ['strong']],
    [`~~(?=${S})((?:[^~]|~(?!~))+?)(?<=${S})~~`, ['s']],
    [`(?<!${NW})\\+\\+(?=[^${PY_SPACE}+])((?:[^+]|\\+(?!\\+))+?)(?<=[^${PY_SPACE}+])\\+\\+(?!${NW})`, ['u']],
    [`(?<!\\*)\\*(?=[^${PY_SPACE}*])([^*]+?)(?<=[^${PY_SPACE}*])\\*(?!\\*)`, ['em']],
    [`(?<!${W})_(?=[^${PY_SPACE}_])([^_]+?)(?<=[^${PY_SPACE}_])_(?!${W})`, ['em']],
  ].map(([source, formats]) => [new RegExp(source, 'gu'), formats]);
})();
const INLINE_TAG = String.fromCharCode(0xE010), INLINE_CODE = String.fromCharCode(0xE012), INLINE_ESCAPE = String.fromCharCode(0xE013), INLINE_BREAK = String.fromCharCode(0xE014);
// The run of text the website renders as one piece of inline Markdown around
// text[start, end]: the lines of a paragraph, list item or quote without their
// marks, a heading's text or a table cell. Null where the website shows the
// text as it stands (code) or where this reading is not sure.
function markdownInlineUnitAt(text, start, end) {
  const layout = markdownLineLayout(text);
  const first = layout.lineOf(start), last = layout.lineOf(Math.max(start, end - 1));
  const unit = layout.units.find(found => found.first <= first && first < found.first + found.count);
  if (!unit || last >= unit.first + unit.count) return null;
  const runs = markdownInlineRuns(text, first, first, layout);
  const run = runs.find(found => found.unit === unit && (unit.kind !== 'table' || (start >= found.cell[0] && end <= found.cell[1])));
  return run && !run.unsure ? run : null;
}
function markdownLineLayout(text) {
  const lines = text.split('\n');
  const lineStarts = []; let position = 0;
  for (const line of lines) { lineStarts.push(position); position += line.length + 1; }
  const units = [];
  markdownWithoutCode(text, 0, null, false, units);
  const lineOf = at => { let low = 0, high = lines.length - 1; while (low < high) { const mid = (low + high + 1) >> 1; if (lineStarts[mid] <= at) low = mid; else high = mid - 1; } return low; };
  return {lines, lineStarts, units, lineOf};
}
// Every run of inline text in the blocks that touch lines firstLine to
// lastLine: each table cell is one; unsure marks one this reading leaves alone.
function markdownInlineRuns(text, firstLine, lastLine, layout = markdownLineLayout(text)) {
  const {lines, lineStarts, units} = layout;
  const strip = (line, from, to) => { while (from < to && PY_SPACE_RE.test(line[from])) from++; while (to > from && PY_SPACE_RE.test(line[to - 1])) to--; return [from, to]; };
  const runs = [];
  for (const unit of units) {
    if (unit.first > lastLine || unit.first + unit.count <= firstLine || !['paragraph', 'item', 'heading', 'table'].includes(unit.kind)) continue;
    const pieces = [[]];
    let unsure = false;
    for (let k = 0; k < unit.count; k++) {
      const index = unit.first + k, col = unit.cols ? unit.cols[k] : 0, line = lines[index];
      // A tab is a blank like any other here (PG-1); these few controls the two readers trim apart.
      if (/[\x1c-\x1f]/.test(line) || line.includes(String.fromCharCode(0xFEFF))) unsure = true;
      let [from, to] = strip(line, col, line.length);
      if (unit.kind === 'item' && k === 0) {
        // The website reads the item with its tabs expanded; its text begins after the marker and its blanks.
        const item = new RegExp(`^[ \\t]*(?:[-*+]|\\d{1,9}[.)])[${PY_SPACE}]+`, 'u').exec(line.slice(col));
        if (item) from = col + item[0].length;
      } else if (unit.kind === 'heading') {
        const heading = new RegExp(`^(#{1,6})[${PY_SPACE}]+(.+)$`, 'u').exec(line.slice(from, to));
        if (!heading) { unsure = true; continue; }
        from = to - heading[2].length;
        const id = new RegExp('^(.*?[^' + PY_SPACE + '])[ \\t]+\\{#([\\p{L}\\p{N}_][\\p{L}\\p{N}_.:-]{0,199})\\}$', 'u').exec(line.slice(from, to));
        if (id) to = from + id[1].length;
      } else if (unit.kind === 'table') {
        // The cells of a table line, as werkstatt_lib/markdown.py _table_cells splits them.
        const cells = []; let cell = from;
        for (let at = from; at <= to; at++) if (at === to || (line[at] === '|' && line[at - 1] !== '\\')) { cells.push([cell, at]); cell = at + 1; }
        if (cells.length > 1 && !line.slice(...cells[0]).trim()) cells.shift();
        if (cells.length > 1 && !line.slice(...cells[cells.length - 1]).trim()) cells.pop();
        for (const [a, b] of cells) {
          // A cell's "\|" is a "|" of its text: the backslash is no character the website reads (PG-1).
          const [cellFrom, cellTo] = strip(line, a, b);
          const cellParts = []; let begin = cellFrom;
          for (let at = cellFrom; at < cellTo - 1; at++) if (line[at] === '\\' && line[at + 1] === '|') { cellParts.push([lineStarts[index] + begin, lineStarts[index] + at, [lineStarts[index] + a, lineStarts[index] + b], cellParts.length ? '' : null]); begin = at + 1; }
          cellParts.push([lineStarts[index] + begin, lineStarts[index] + cellTo, [lineStarts[index] + a, lineStarts[index] + b], cellParts.length ? '' : null]);
          pieces.push(cellParts);
        }
        continue;
      }
      pieces[0].push([lineStarts[index] + from, lineStarts[index] + to, null, null]);
    }
    for (const parts of pieces) {
      if (!parts.length) continue;
      const abs = []; let joined = '';
      parts.forEach(([from, to, _cell, glue], k) => { if (k && glue === null) { joined += '\n'; abs.push(-1); } joined += text.slice(from, to); for (let at = from; at < to; at++) abs.push(at); });
      const toAbs = at => at < abs.length && abs[at] >= 0 ? abs[at] : (at > 0 ? (abs[at - 1] >= 0 ? abs[at - 1] + 1 : abs[at - 2] + 1) : parts[0][0]);
      runs.push({text: joined, abs, toAbs, unit, kind: unit.kind, first: unit.first, count: unit.count, cell: parts[0][2], unsure,
        from: lineStarts[unit.first], to: lineStarts[unit.first + unit.count - 1] + lines[unit.first + unit.count - 1].length});
    }
  }
  return runs;
}
// What the website shows of a run of inline Markdown: each visible character
// with where it stands and its formats, and each pair of marks it read.
function inlineMarkdownReading(source) {
  // An HTML link becomes a Markdown link first on the website; this reading leaves it alone.
  if (/<a\b/i.test(source)) return null;
  // Each item stands for the source characters [s, e); at is the character a reader sees.
  let items = [];
  for (let at = 0; at < source.length; at++) {
    const char = source[at];
    if (char === '\n') items.push({c: INLINE_BREAK, out: '\n', at, s: at, e: at + 1});
    else if (char === '&' || char === '<' || char === '>') {
      const word = char === '&' ? '&amp;' : char === '<' ? '&lt;' : '&gt;';
      [...word].forEach((part, k) => items.push({c: part, out: k ? '' : char, at: k ? -1 : at, s: at, e: at + 1}));
    } else items.push({c: char, out: char, at, s: at, e: at + 1});
  }
  const pairs = [];
  const rewrite = (pattern, build) => {
    const value = items.map(item => item.c).join('');
    const next = []; let done = 0;
    // One by one: spread into push, a long text passed more arguments than a call takes (NG-06).
    const add = part => { for (const item of part) next.push(item); };
    pattern.lastIndex = 0;
    for (let match; (match = pattern.exec(value));) { add(items.slice(done, match.index)); add(build(match, items.slice(match.index, match.index + match[0].length))); done = match.index + match[0].length; }
    add(items.slice(done));
    items = next;
  };
  rewrite(/(?<![`\\])(`+)(?!`)(.+?)(?<!`)\1(?!`)/gsu, (match, found) => {
    const marks = match[1].length; let content = found.slice(marks, found.length - marks).map(item => ({...item, out: item.c === INLINE_BREAK ? ' ' : item.out}));
    const code = content.map(item => item.c === INLINE_BREAK ? ' ' : item.c).join('');
    if (code.length > 2 && code[0] === ' ' && code[code.length - 1] === ' ' && code.replace(PY_STRIP_RE, '')) content = content.map((item, k) => k === 0 || k === content.length - 1 ? {...item, out: ''} : item);
    pairs.push({formats: ['code'], mark: '`', delim: match[1], open: [found[0].s, found[marks - 1].e], close: [found[found.length - marks].s, found[found.length - 1].e]});
    return [{c: INLINE_CODE, code: content, out: '', at: -1, s: found[0].s, e: found[found.length - 1].e}];
  });
  rewrite(/\\(&lt;|&gt;|&amp;|[!-/:-@\[-`{-~])/gu, (match, found) => [{c: INLINE_ESCAPE, out: found[1].out, at: found[1].at, s: found[0].s, e: found[found.length - 1].e}]);
  for (;;) {
    const value = items.map(item => item.c).join('');
    const from = value.indexOf('&lt;!--'), close = from >= 0 ? value.indexOf('--&gt;', from + 7) : -1;
    if (close < 0) break;
    // Links are read after comments are gone; around both this reading is not sure.
    if (source.includes('[')) return null;
    items.splice(from, close + 6 - from);
  }
  // Links keep their text; their brackets and targets, and whole images, are
  // tags. The website finds them in the run of text alone, without blocks.
  const spans = [], alone = 'x' + source.replace(/\n/g, ' ');
  const shifted = found => ({...found, start: found.start - 1, end: found.end - 1});
  for (const image of markdownImages(alone).map(shifted)) {
    if (/[*_~+`]/.test(image.caption || '')) return null;
    spans.push([image.start, image.end]);
  }
  for (const link of markdownLinks(alone).map(shifted)) {
    if (spans.some(([a, b]) => link.start >= a && link.start < b)) continue;
    spans.push([link.start, link.start + 1], [link.start + 1 + link.label.length, link.end]);
  }
  for (const [a, b] of spans) {
    if (items.some(item => item.s < b && item.e > a && !(item.s >= a && item.e <= b))) return null;
    const first = items.findIndex(item => item.s >= a && item.e <= b);
    if (first < 0) continue;
    let last = first;
    while (last + 1 < items.length && items[last + 1].s >= a && items[last + 1].e <= b) last++;
    items.splice(first, last - first + 1, {c: INLINE_TAG, out: '', at: -1, s: a, e: b});
  }
  INLINE_MARK_RULES.forEach(([pattern, formats]) => rewrite(pattern, (match, found) => {
    const marks = (match[0].length - match[1].length) / 2;
    const pair = {formats, mark: match[0][0], delim: match[0].slice(0, marks), open: [found[0].s, found[marks - 1].e], close: [found[found.length - marks].s, found[found.length - 1].e]};
    pairs.push(pair);
    return [{c: INLINE_TAG, opens: pair, out: '', at: -1}, ...found.slice(marks, found.length - marks), {c: INLINE_TAG, closes: pair, out: '', at: -1}];
  }));
  // Marks that cross ("**a ~~b** c~~") give tags the browser rebuilds: not sure.
  const seq = []; const open = []; let crossing = false;
  const visit = (item, extra) => { if (item.out) seq.push({at: item.at, ch: item.out, fmt: new Set([...open.flatMap(pair => pair.formats), ...extra])}); };
  for (const item of items) {
    if (item.opens) open.push(item.opens);
    else if (item.closes) { crossing = crossing || open[open.length - 1] !== item.closes; open.splice(open.lastIndexOf(item.closes), 1); }
    else if (item.code) item.code.forEach(inner => visit(inner, ['code']));
    else visit(item, []);
  }
  for (const pair of pairs) pair.content = [pair.open[1], pair.close[0]];
  return {seq, pairs, crossing};
}
function inlineDelim(formats, mark, pair) {
  if (formats.includes('code')) return pair.delim;
  if (formats.includes('s')) return '~~';
  if (formats.includes('u')) return '++';
  return mark.repeat((formats.includes('em') ? 1 : 0) + (formats.includes('strong') ? 2 : 0));
}
function applyEdits(text, edits) {
  const sorted = edits.map((edit, k) => ({...edit, k})).sort((x, y) => x.from - y.from || x.to - y.to || x.k - y.k);
  let out = '', done = 0;
  for (const edit of sorted) { if (edit.from < done) return null; out += text.slice(done, edit.from) + edit.text; done = edit.to; }
  return out + text.slice(done);
}
// The change one format button makes on text[start, end], checked against
// the website's reading; null when the old way (marks around it) is all.
function formatSwitch(text, start, end, format, mark) {
  const unit = markdownInlineUnitAt(text, start, end);
  if (!unit || start < unit.from || end > unit.to) return null;
  const reading = inlineMarkdownReading(unit.text);
  if (!reading || reading.crossing) return null;
  let ua = unit.abs.findIndex(at => at >= start), ub = unit.abs.length;
  while (ub > 0 && !(unit.abs[ub - 1] >= 0 && unit.abs[ub - 1] < end)) ub--;
  if (ua < 0 || ub <= ua) return null;
  const inside = item => item.at >= ua && item.at < ub;
  const core = reading.seq.map((item, k) => k).filter(k => inside(reading.seq[k]) && !PY_SPACE_RE.test(reading.seq[k].ch));
  if (!core.length) return null;
  const off = core.every(k => reading.seq[k].fmt.has(format));
  const expected = reading.seq.map(item => ({ch: item.ch, fmt: new Set(item.fmt)}));
  reading.seq.forEach((item, k) => { if (inside(item)) { if (off) expected[k].fmt.delete(format); else expected[k].fmt.add(format); } });
  const hit = reading.pairs.filter(pair => pair.formats.includes(format) && pair.content[0] < ub && pair.content[1] > ua);
  const nested = hit.some(pair => hit.some(other => other !== pair && other.open[0] <= pair.open[0] && pair.close[1] <= other.close[1]));
  const coreOf = (from, to) => { while (from < to && (unit.text[from] === '\n' || PY_SPACE_RE.test(unit.text[from]))) from++; while (to > from && (unit.text[to - 1] === '\n' || PY_SPACE_RE.test(unit.text[to - 1]))) to--; return [from, to]; };
  const candidates = [];
  if (off && !nested) {
    for (const choice of ['own', '*']) {
      const edits = [];
      for (const pair of hit) {
        const markOf = pair.mark === '_' && choice === '*' ? '*' : pair.mark;
        const a = Math.max(pair.content[0], ua), b = Math.min(pair.content[1], ub);
        const rest = pair.formats.filter(name => name !== format);
        edits.push({from: unit.toAbs(pair.open[0]), to: unit.toAbs(pair.open[1]), text: ''}, {from: unit.toAbs(pair.close[0]), to: unit.toAbs(pair.close[1]), text: ''});
        for (const [from, to, formats] of [[pair.content[0], a, pair.formats], [a, b, rest], [b, pair.content[1], pair.formats]]) {
          const [coreFrom, coreTo] = coreOf(from, to);
          const delim = inlineDelim(formats, markOf, pair);
          if (coreFrom < coreTo && delim) edits.push({from: unit.toAbs(coreFrom), to: unit.toAbs(coreFrom), text: delim}, {from: unit.toAbs(coreTo), to: unit.toAbs(coreTo), text: delim});
        }
      }
      candidates.push({edits});
    }
  }
  if (!off) {
    candidates.push({edits: [{from: start, to: start, text: mark}, {from: end, to: end, text: mark}], plain: mark.length});
    if (hit.length && !nested) {
      const from = Math.min(ua, ...hit.map(pair => pair.content[0])), to = Math.max(ub, ...hit.map(pair => pair.content[1]));
      const edits = [];
      for (const pair of hit) {
        const rest = inlineDelim(pair.formats.filter(name => name !== format), pair.mark, pair);
        edits.push({from: unit.toAbs(pair.open[0]), to: unit.toAbs(pair.open[1]), text: rest}, {from: unit.toAbs(pair.close[0]), to: unit.toAbs(pair.close[1]), text: rest});
      }
      edits.push({from: unit.toAbs(from), to: unit.toAbs(from), text: mark}, {from: unit.toAbs(to), to: unit.toAbs(to), text: mark});
      candidates.push({edits});
    }
    const other = {'**': '__', '*': '_'}[mark];
    if (other) candidates.push({edits: [{from: start, to: start, text: other}, {from: end, to: end, text: other}], plain: other.length});
  }
  for (const candidate of candidates) {
    const changed = applyEdits(text, candidate.edits);
    if (changed === null || changed === text) continue;
    const shift = position => position + candidate.edits.filter(edit => edit.to <= position && !(edit.from === edit.to && edit.from === position)).reduce((sum, edit) => sum + edit.text.length - (edit.to - edit.from), 0);
    const newStart = shift(start);
    const again = markdownInlineUnitAt(changed, newStart, Math.min(newStart + 1, changed.length));
    if (!again || again.kind !== unit.kind || again.first !== unit.first || markdownBlockShape(changed) !== markdownBlockShape(text)) continue;
    const read = inlineMarkdownReading(again.text);
    if (!read || read.crossing || read.seq.length !== expected.length) continue;
    // Bold or italic blanks look like any other; struck, underlined and code blanks show.
    const same = expected.every((item, k) => item.ch === read.seq[k].ch && INLINE_FORMATS.every(name => ((name === format || name === 'strong' || name === 'em') && PY_SPACE_RE.test(item.ch)) || item.fmt.has(name) === read.seq[k].fmt.has(name)));
    if (!same) continue;
    if (candidate.plain) return {text: changed, selection: [start, end + 2 * candidate.plain]};
    const first = again.abs[read.seq[core[0]].at], last = again.abs[read.seq[core[core.length - 1]].at] + 1;
    if (off) return {text: changed, selection: [first, last]};
    const around = position => read.pairs.find(pair => pair.formats.includes(format) && pair.content[0] <= position && position < pair.content[1]);
    const left = around(read.seq[core[0]].at), right = around(read.seq[core[core.length - 1]].at);
    return {text: changed, selection: [left ? again.toAbs(left.open[0]) : first, right ? again.toAbs(right.close[1] - 1) + 1 : last]};
  }
  // Rather no change than marks that change more than the one format of the marked text.
  return null;
}
// A line button switches too: on lines that all have its mark already, it
// takes the mark off (PE-7). A mark after blanks at the start of a line is
// one as well, and a selection that ends at the start of a line leaves that
// line alone, as the website and other editors read them (PF-1).
function prefixLines(prefix) { const area = el.body; const value = area.value; const start = area.selectionStart; let end = area.selectionEnd; if (end > start && value[end - 1] === '\n') end--; const lineStart = value.lastIndexOf('\n', start - 1) + 1; const lineEnd = value.indexOf('\n', end); const actualEnd = lineEnd === -1 ? value.length : lineEnd; const block = value.slice(lineStart, actualEnd); const prefixFor = typeof prefix === 'function' ? prefix : () => prefix; const own = typeof prefix === 'function' ? /^([ \t]*)\d+[.)][ \t]+/ : prefix === '- ' ? /^([ \t]*)[-*+][ \t]+/ : prefix === '> ' ? /^([ \t]*)>[ \t]?/ : new RegExp('^([ \\t]*)' + prefix.trim() + '[ \\t]+'); const lines = block.split('\n'); const filled = lines.filter(line => line.trim()); if (filled.length && filled.every(line => own.test(line))) { replaceBodyRange(lines.map(line => line.replace(own, '$1')).join('\n'), lineStart, actualEnd, 'select'); return; } let counter = 0; const replaced = lines.map(line => line.trim() ? line.replace(/^([ \t]*)(?:#{1,6}[ \t]+|[-*+][ \t]+|\d+[.)][ \t]+|>[ \t]?)?/, (_m, indent) => indent + prefixFor(++counter)) : line).join('\n'); replaceBodyRange(replaced, lineStart, actualEnd, 'select'); }
function insertTable() { const area = el.body; const before = area.value.slice(0, area.selectionStart); const lead = !before ? '' : (before.endsWith('\n\n') ? '' : (before.endsWith('\n') ? '\n' : '\n\n')); const head = `| ${tr('Column 1')} | ${tr('Column 2')} |`; const row = `| ${tr('Content')} | ${tr('Content')} |`; insertText(`${lead}${head}\n|---|---|\n${row}\n${row}\n`); }
function insertText(text) { const area = el.body; replaceBodyRange(text, area.selectionStart, area.selectionEnd, 'end'); }
function editorShortcutTargetAllowed(ev) {
  if (!document.body.classList.contains('editor-mode')) return false;
  if (el.modal && !el.modal.hidden) return false;
  const target = ev && ev.target;
  // Ctrl/Cmd+B/I should insert Markdown only in the actual writing field.
  // In title, slug, SEO fields, search or dialogs they must keep the normal
  // browser/system function and must not secretly change the post text.
  return target === el.body;
}
function editorSaveShortcutAllowed() {
  return document.body.classList.contains('editor-mode') && (!el.modal || el.modal.hidden);
}
function handleFormat(action) {
  switch (action) {
    case 'undo': return editorHistory('undo'); case 'redo': return editorHistory('redo');
    case 'bold': return wrapSelection('**','**','bold text'); case 'italic': return wrapSelection('*','*','italic text'); case 'strike': return wrapSelection('~~','~~','durchgestrichen'); case 'underline': return wrapSelection('++','++','unterstrichen');
    case 'h1': return prefixLines('# '); case 'h2': return prefixLines('## '); case 'h3': return prefixLines('### '); case 'ul': return prefixLines('- '); case 'ol': return prefixLines(n => `${n}. `); case 'table': return insertTable(); case 'inlinecode': return wrapSelection('`','`','code'); case 'codeblock': return wrapSelection('```\n','\n```','code'); case 'quote': return prefixLines('> '); case 'hr': return insertText('\n---\n'); case 'link': return insertLink(); case 'image': return editorMediaAction('image'); case 'download': return editorMediaAction('download'); case 'emoji': return insertEmoji();
  }
}
// The link dialog offers what the website build publishes, by the same rule
// as the menu: archived content stays public, drafts and scheduled posts do not.
function isLinkablePublicContent(item) {
  return isPublicContentItem(item);
}
function contentLinkOptions() {
  const options = [{value:'', label:'— enter freely —'}];
  const locale = labelLang() === 'de' ? 'de' : 'en';
  const pages = [...(state.pages || [])].filter(isLinkablePublicContent).sort((a,b) => String(a.title || '').localeCompare(String(b.title || ''), locale));
  const posts = [...(state.posts || [])].filter(isLinkablePublicContent).sort((a,b) => String(a.title || '').localeCompare(String(b.title || ''), locale));
  if (pages.length) options.push({value:'', label:'— Pages —'});
  for (const page of pages) options.push({value:`/${page.slug}/`, label: trf('Page: {title}', {title: page.title || page.slug})});
  if (posts.length) options.push({value:'', label:'— Posts —'});
  for (const post of posts) options.push({value:post.public_url || `/${post.slug}/`, label: trf('Post: {title}', {title: post.title || post.slug})});
  return options;
}
const LINK_REL_OPTIONS = ['nofollow', 'sponsored', 'ugc', 'noopener', 'noreferrer'];
// A title or caption in a Markdown target: quotes and backslashes masked as
// the website reads them back. Turning " into ' changed what the user wrote (LK-3).
function markdownTitlePart(text) {
  const value = String(text || '').trim();
  return value ? ` "${value.replaceAll('\\', '\\\\').replaceAll('"', '\\"')}"` : '';
}
// An address typed into the link dialog, written so that the target reads it back as typed: a backslash
// stays one, a backtick opens no code, and a parenthesis without its partner does not end the address -
// "https://example.org/plan)a" ended at "/plan" (AP-4). The first way that is read back is taken.
function markdownTargetText(url) {
  const typed = String(url || '');
  const marked = typed.replace(/\\/g, '\\\\').replace(/[`|>]/g, '\\$&');
  const reads = written => { const found = markdownLinks(`[x](${written})`); return found.length === 1 && found[0].start === 0 && found[0].end === written.length + 5 && found[0].url === typed; };
  const ways = [marked, marked.replace(/[()]/g, '\\$&'), marked.replace(/[()"'*{}\[\]#+\-.!_~]/g, '\\$&')];
  return ways.find(reads) ?? ways[1];
}
// The text of a link typed into the dialog: a bracket without its partner is written with a backslash,
// or only the part behind it was the link - of "Anhang [alt" only "alt" (AP-4).
function markdownLabelText(text) {
  const typed = String(text || '');
  const reads = written => { const found = markdownLinks(`[${written}](/x/)`); return found.length === 1 && found[0].start === 0 && found[0].label === written; };
  if (reads(typed)) return typed;
  const masked = typed.replace(/\\[\s\S]|[\[\]]/g, match => match.length === 2 ? match : '\\' + match);
  return /(?:^|[^\\])(?:\\\\)*\\$/.test(masked) ? masked + '\\' : masked;
}
// The text of an image or a link a media dialog writes: it describes a file
// and is read back as written. A file name like "bracket]test.png" broke the
// image, "a*b*c.txt" came out in italics (WS-06), "++Titel++" underlined and
// "<!--x-->" vanished (WS-14). An underscore is masked only where it could
// start or end emphasis, a plus only beside another: "mein_bild", "a+b" stay.
function markdownPlainText(text) {
  const masked = String(text || '').replace(/[\\`*~\[\]<]/g, '\\$&');
  const word = /[\p{L}\p{N}]/u;
  return masked
    .replace(/_/g, (mark, at, all) => word.test(all[at - 1] || '') && word.test(all[at + 1] || '') ? mark : '\\_')
    .replace(/\+/g, (mark, at, all) => all[at - 1] === '+' || all[at + 1] === '+' ? '\\+' : mark);
}
function buildLinkMarkup(text, url, opts = {}) {
  const label = text || url;
  // Only what was ticked: a new window adds nothing of its own (round M).
  const rel = LINK_REL_OPTIONS.filter(name => opts[name]);
  // A rel value the dialog does not offer, a title and any other attribute stay as written (LK-1).
  rel.push(...(opts.extraRel || []));
  const uniqueRel = [...new Set(rel)];
  const attrs = [];
  // One target only: the box sets _blank, another target the link had stays when the box is off (LK-2).
  if (opts.new_window) attrs.push('target=_blank');
  // A named window with a blank or a quote keeps its quotes, or the next reading takes only its first word (LK-4).
  else if (opts.otherTarget) attrs.push(/[\s"'{}]/.test(opts.otherTarget) ? (opts.otherTarget.includes('"') ? `target='${opts.otherTarget}'` : `target="${opts.otherTarget}"`) : `target=${opts.otherTarget}`);
  if (uniqueRel.length) attrs.push(`rel="${uniqueRel.join(' ')}"`);
  attrs.push(...(opts.extraAttrs || []));
  // A title the dialog did not change goes back exactly as it was written (LK-3).
  const titlePart = opts.rawTitlePart !== undefined ? opts.rawTitlePart : markdownTitlePart(opts.title);
  return `[${label}](${url}${titlePart})${attrs.length ? `{${attrs.join(' ')}}` : ''}`;
}
// The Markdown links of a text with where they stand, read the way
// markdownImages reads images: code is no link, a link stays inside one block,
// and an image in a link text belongs to the link (LK-1).
function markdownLinks(text) {
  const raw = String(text || '');
  const blockStarts = new Set();
  const source = markdownWithoutCode(raw, 0, blockStarts);
  // A target read without the quote marks of its lines; what is written back stays as written (PC-7).
  const view = markdownWithoutCode(raw, 0, null, true);
  const links = [];
  let index = 0;
  while (index < source.length) {
    if (source[index] !== '[' || (index > 0 && source[index - 1] === '!') || markdownCharacterIsEscaped(source, index)) { index++; continue; }
    const labelStart = index + 1;
    const close = markdownLinkLabelEnd(source, labelStart, blockStarts);
    if (close <= labelStart || !markdownBracketsBalance(source, labelStart, close)) { index++; continue; }
    let crossesBlock = false;
    for (let at = source.indexOf('\n', labelStart); at >= 0 && at < close; at = source.indexOf('\n', at + 1)) crossesBlock = crossesBlock || blockStarts.has(at + 1);
    const targetEnd = crossesBlock ? -1 : markdownTargetEnd(source, close + 2);
    if (targetEnd <= close + 2) { index++; continue; }
    let end = targetEnd + 1;
    let attrs = '';
    const shut = markdownBracesEnd(source, end, blockStarts);
    if (shut >= 0) { attrs = raw.slice(end + 1, shut); end = shut + 1; }
    const seen = view.slice(close + 2, targetEnd);
    const lead = seen.length - seen.trimStart().length;
    const rawTarget = seen.trim();
    const target = parseMarkdownTarget(rawTarget);
    // The title as written, blank, quote marks and quotes included: after the address in the target.
    const rawTitlePart = target.caption ? raw.slice(close + 2 + lead + splitMarkdownTarget(rawTarget).destination.length, close + 2 + lead + rawTarget.length) : '';
    links.push({start: index, end, label: raw.slice(labelStart, close), url: target.url, rawUrl: target.rawUrl, title: target.caption, rawTitlePart, attrs});
    index = end;
  }
  return links;
}
// target, the rel values and every other attribute of {…} after a link. The
// first target counts, as for the browser; a second one is dropped (LK-2).
function parseLinkAttrs(text) {
  const out = {new_window: false, target: '', rel: [], other: []};
  for (const match of String(text || '').matchAll(/([^\s=]+)(?:=("[^"]*"|'[^']*'|\S*))?/g)) {
    const name = match[1].toLowerCase();
    const value = String(match[2] || '').replace(/^(["'])(.*)\1$/, '$2');
    if (name === 'target') {
      if (!out.target) { out.target = value; out.new_window = value.toLowerCase() === '_blank'; }
    } else if (name === 'rel') out.rel.push(...value.split(/\s+/).filter(Boolean).map(item => item.toLowerCase()));
    else out.other.push(match[0]);
  }
  return out;
}
// The link the cursor stands in, or the one link a selection lies in or covers (blanks around it allowed).
function linkAtSelection(value, start, end) {
  return markdownLinks(value).find(link => start === end
    ? link.start < start && start < link.end
    : (link.start <= start && end <= link.end) || (start <= link.start && link.end <= end && !value.slice(start, link.start).trim() && !value.slice(link.end, end).trim())) || null;
}
async function insertLink() {
  const area = el.body;
  const start = area.selectionStart, end = area.selectionEnd;
  // Standing in a link or selecting it opens that link with all it has, and
  // applying replaces it: before, its Markdown became the text of a new link
  // inside it, and every ticked option was lost (LK-1).
  const existing = linkAtSelection(area.value, start, end);
  const attrs = parseLinkAttrs(existing ? existing.attrs : '');
  const selected = existing ? existing.label : (area.value.slice(start, end) || 'Linktext');
  const options = contentLinkOptions();
  const internal = existing && options.some(option => option.value && option.value === existing.url) ? existing.url : '';
  const ticked = name => attrs.rel.includes(name);
  const result = await modalDialog({title: existing ? 'Edit link' : 'Insert link', fields:[
    ...(existing ? [{name:'action', label:'Aktion', type:'select', value:'update', options:[{value:'update', label:'Update link'}, {value:'remove', label:'Remove link, keep the text'}]}] : []),
    {name:'text', label:'Linktext', value:selected},
    {name:'internal', label:'Existing content', type:'select', value:internal, options},
    {name:'url', label:'Adresse', value: existing && !internal ? existing.url : '', placeholder:'/impressum/ oder https://...'},
    {name:'new_window', label:'Open in a new window', type:'checkbox', value: attrs.new_window, help:'Adds target=_blank. noopener and noreferrer can be chosen below.'},
    {name:'nofollow', label:'nofollow – do not endorse the link', type:'checkbox', value: ticked('nofollow'), help:'Marks a link that search engines should not treat like a normal endorsement.'},
    {name:'sponsored', label:'sponsored – advertisement or paid link', type:'checkbox', value: ticked('sponsored')},
    {name:'ugc', label:'ugc – link from user-generated content', type:'checkbox', value: ticked('ugc')},
    {name:'noopener', label:'noopener – prevent access to the originating window', type:'checkbox', value: ticked('noopener')},
    {name:'noreferrer', label:'noreferrer – do not send the referring address', type:'checkbox', value: ticked('noreferrer')}
  ], okText: existing ? 'Apply' : 'Insert'});
  if (!result) return;
  if (existing && result.action === 'remove') {
    replaceBodyRange(existing.label, existing.start, existing.end, 'end');
    focusBodyAfterDialog();
    return;
  }
  const url = (result.internal || result.url || '').trim();
  if (!url) return;
  // An address left as it was is written back as it was written (e.g. <…> or escapes).
  // A link confirmed as it was stays as it was written: written anew, its attributes changed their order (AP-9).
  if (existing && (result.text || selected) === existing.label && url === existing.url && !!result.new_window === !!attrs.new_window && LINK_REL_OPTIONS.every(name => !!result[name] === ticked(name))) return focusBodyAfterDialog();
  const written = existing && url === existing.url ? (existing.rawUrl || url) : markdownTargetText(url);
  // A text left as it was stays as it was written too.
  const label = existing && (result.text || selected) === existing.label ? existing.label : markdownLabelText(result.text || selected);
  const markup = buildLinkMarkup(label, written, {...result, rawTitlePart: existing ? existing.rawTitlePart : '', otherTarget: attrs.new_window ? '' : attrs.target, extraRel: attrs.rel.filter(name => !LINK_REL_OPTIONS.includes(name)), extraAttrs: attrs.other});
  if (existing) replaceBodyRange(markup, existing.start, existing.end, 'end');
  else replaceBodyRange(markup, start, end, 'end');
  focusBodyAfterDialog();
}
// A dialog hands the focus back to the button that opened it, a moment after
// it closes. Writing went nowhere then, and the space bar opened the dialog
// again (FT-30): after an insertion the text field takes the focus last.
function focusBodyAfterDialog() { setTimeout(() => el.body.focus(), 0); }
async function chooseImageForField(target, input) {
  const result = await mediaPickerDialog('image', true);
  if (!result) return;
  if (result.action === 'upload') {
    input.click();
    return;
  }
  target.value = result.url;
  target.dispatchEvent(new Event('input', {bubbles:true}));
  setDirty(true, target === el.socialImage || target === el.siteFavicon || target === el.siteLogo ? 'settings' : 'content');
  if (target !== el.socialImage && target !== el.siteFavicon && target !== el.siteLogo) await previewCurrent(false);
}

const EMOJIS = [
  ['😀','grinsen lachen smile fröhlich grin laugh happy'],
  ['😃','lachen fröhlich laugh happy'],
  ['😄','lachen glücklich laugh happy'],
  ['😁','grinsen zähne grin teeth'],
  ['😆','lachen stark laugh'],
  ['😅','lachen schweiß nervös laugh sweat nervous'],
  ['😂','tränen lachen lol tears laugh'],
  ['🤣','rofl lachen laugh'],
  ['🙂','lächeln smile smiling'],
  ['🙃','kopf über smile head upside'],
  ['😉','zwinkern wink'],
  ['😊','zufrieden lächeln content smiling'],
  ['😇','engel lieb angel innocent halo'],
  ['🥰','herzen liebe love hearts smiling'],
  ['😍','herz augen liebe heart love'],
  ['🤩','stern augen begeistert star'],
  ['😘','kuss kiss'],
  ['😗','kuss kiss kissing'],
  ['😚','kuss kiss kissing'],
  ['😋','lecker yummy tasty delicious'],
  ['😛','zunge tongue'],
  ['😜','zunge zwinkern tongue'],
  ['🤪','verrückt crazy'],
  ['😝','zunge spaß tongue fun'],
  ['🤑','geld money'],
  ['🤗','umarmung hug hugging'],
  ['🤭','oops hand mund mouth giggle'],
  ['🫢','überrascht hand mund surprised mouth'],
  ['🫣','gucken verstecken peek hide'],
  ['🤫','psst ruhig shush quiet silence'],
  ['🤔','denken frage thinking question'],
  ['🫡','salut ok salute'],
  ['🤐','zip mund mouth'],
  ['🤨','skeptisch skeptical eyebrow raised'],
  ['😐','neutral'],
  ['😑','ausdruckslos expressionless blank'],
  ['😶','kein mund mouth'],
  ['🫥','unsichtbar invisible dotted'],
  ['😏','smirk'],
  ['😒','genervt annoyed unamused'],
  ['🙄','augen rollen eyeroll roll eyes'],
  ['😬','angespannt grimace awkward'],
  ['😮‍💨','seufz sigh exhale relief'],
  ['🤥','lüge lie'],
  ['😌','erleichtert relieved calm'],
  ['😔','traurig sad'],
  ['😪','müde tired'],
  ['🤤','sabbern drool drooling'],
  ['😴','schlafen sleep'],
  ['😷','maske mask'],
  ['🤒','krank fieber ill'],
  ['🤕','verband krank ill'],
  ['🤢','übel sick'],
  ['🤮','erbrechen vomit puke'],
  ['🤧','niesen sneeze sneezing'],
  ['🥵','heiß hot'],
  ['🥶','kalt cold freezing frozen'],
  ['🥴','benommen woozy groggy'],
  ['😵','schwindelig dizzy knocked out'],
  ['🤯','kopf explodiert head exploding mind blown'],
  ['🤠','cowboy'],
  ['🥳','party feiern'],
  ['🥸','verkleidet disguise glasses'],
  ['😎','cool sonnenbrille sunglasses'],
  ['🤓','nerd'],
  ['🧐','monokel monocle inspect'],
  ['😕','verwirrt confused'],
  ['🫤','unsicher unsure meh diagonal'],
  ['😟','besorgt worried'],
  ['🙁','traurig sad'],
  ['☹️','traurig sad'],
  ['😮','oh gasp surprised'],
  ['😯','überrascht surprised'],
  ['😲','erstaunt astonished amazed'],
  ['😳','rot peinlich flushed embarrassed blush'],
  ['🥺','bitte puppy pleading beg'],
  ['🥹','gerührt moved tears holding grateful'],
  ['😦','sorge frown concerned'],
  ['😧','angst fear'],
  ['😨','schock fearful shocked scared'],
  ['😰','schweiß angst sweat fear'],
  ['😥','traurig schweiß sad sweat'],
  ['😢','weinen cry crying tear'],
  ['😭','heulen sob crying loudly'],
  ['😱','schrei scream screaming horror'],
  ['😖','leid confounded upset'],
  ['😣','angestrengt persevere struggling'],
  ['😞','enttäuscht disappointed'],
  ['😓','schweiß sweat'],
  ['😩','erschöpft exhausted'],
  ['😫','müde tired'],
  ['🥱','gähnen yawn'],
  ['😤','wütend dampf angry steam'],
  ['😡','wütend angry'],
  ['😠','ärger anger'],
  ['🤬','fluchen curse swearing symbols'],
  ['😈','teufel devil'],
  ['👿','teufel wütend devil angry'],
  ['💀','tot skull'],
  ['☠️','gift skull poison crossbones'],
  ['💩','poop'],
  ['🤡','clown'],
  ['👻','geist ghost boo'],
  ['👽','alien'],
  ['🤖','roboter bot robot'],
  ['👋','winken hallo wave'],
  ['🤚','hand'],
  ['🖐️','hand fünf five'],
  ['✋','stopp hand'],
  ['🖖','vulkan vulcan spock salute'],
  ['🫱','hand rechts right'],
  ['🫲','hand links left'],
  ['👌','ok'],
  ['🤌','pinched fingers italian'],
  ['🤏','klein small tiny pinch'],
  ['✌️','peace'],
  ['🤞','daumen drücken thumbs crossed'],
  ['🫰','finger herz heart'],
  ['🤟','ich liebe dich love you gesture'],
  ['🤘','rock'],
  ['🤙','call me'],
  ['👈','links left'],
  ['👉','rechts right'],
  ['👆','hoch up point finger'],
  ['👇','runter down point finger'],
  ['☝️','hinweis hoch up index point'],
  ['👍','daumen hoch ja thumbs up yes like approve'],
  ['👎','daumen runter nein thumbs down no dislike'],
  ['✊','faust fist raised'],
  ['👊','faust bump fist punch'],
  ['🤛','faust links left'],
  ['🤜','faust rechts right'],
  ['👏','applaus clap applause'],
  ['🙌','hurra hooray hands raised celebrate'],
  ['🫶','herz hände heart hands'],
  ['🤲','hände hands'],
  ['🙏','danke bitte thanks please pray'],
  ['✍️','schreiben writing'],
  ['💅','nagel nail polish'],
  ['💪','stark muskel muscle'],
  ['🦾','roboter arm'],
  ['🧠','gehirn denken thinking brain'],
  ['🫀','herz organ heart'],
  ['👀','augen eyes look'],
  ['👁️','auge eye'],
  ['🗣️','sprechen speak talking'],
  ['👤','person'],
  ['👥','gruppe group people'],
  ['❤️','herz rot liebe heart love red'],
  ['🧡','herz orange heart'],
  ['💛','herz gelb heart'],
  ['💚','herz grün heart green'],
  ['💙','herz blau heart'],
  ['💜','herz lila heart'],
  ['🖤','herz schwarz heart'],
  ['🤍','herz weiß heart white'],
  ['🤎','herz braun heart'],
  ['💔','gebrochen herz heart broken heartbreak'],
  ['❣️','herz ausruf heart'],
  ['💕','zwei herzen two hearts'],
  ['💞','herzen hearts revolving'],
  ['💓','puls herz heart'],
  ['💗','wachsend herz heart'],
  ['💖','funkel herz heart'],
  ['💘','pfeil herz arrow heart'],
  ['💝','geschenk herz gift heart'],
  ['💟','herz symbol heart'],
  ['☮️','peace'],
  ['✝️','kreuz cross'],
  ['☪️','halbmond crescent moon'],
  ['☸️','rad wheel dharma'],
  ['✡️','stern david star'],
  ['🔯','stern star'],
  ['🕉️','om'],
  ['☯️','yin yang'],
  ['✅','haken erledigt ok check'],
  ['☑️','checkbox haken check'],
  ['✔️','haken check'],
  ['❌','kreuz falsch cross'],
  ['❎','kreuz button cross'],
  ['➕','plus'],
  ['➖','minus'],
  ['➗','teilen divide division'],
  ['✖️','mal multiply times'],
  ['⚠️','warnung achtung warning'],
  ['🚨','alarm siren emergency light'],
  ['⛔','verbot stop'],
  ['🚫','verbot forbidden prohibited no entry'],
  ['💯','hundert hundred percent points'],
  ['🔴','rot punkt dot red circle'],
  ['🟠','orange punkt dot circle'],
  ['🟡','gelb punkt dot yellow circle'],
  ['🟢','grün punkt green dot circle'],
  ['🔵','blau punkt dot blue circle'],
  ['🟣','lila punkt dot purple circle'],
  ['⚫','schwarz punkt dot black circle'],
  ['⚪','weiß punkt white dot circle'],
  ['⬆️','pfeil hoch arrow'],
  ['↗️','pfeil rechts hoch arrow right'],
  ['➡️','pfeil rechts arrow right'],
  ['↘️','pfeil rechts runter arrow right'],
  ['⬇️','pfeil runter arrow'],
  ['↙️','pfeil links runter arrow left'],
  ['⬅️','pfeil links arrow left'],
  ['↖️','pfeil links hoch arrow left'],
  ['↔️','links rechts left right'],
  ['↕️','hoch runter up down arrow'],
  ['🔄','neu laden sync refresh reload'],
  ['🔁','wiederholen repeat loop'],
  ['🔀','shuffle'],
  ['🔗','link'],
  ['⛓️','kette chains chain'],
  ['📎','büroklammer paperclip'],
  ['✂️','schere scissors'],
  ['📌','pin'],
  ['📍','pin ort'],
  ['💡','idee licht idea'],
  ['🔦','taschenlampe flashlight torch'],
  ['🕯️','kerze candle'],
  ['🧯','löscher extinguisher'],
  ['🔧','werkzeug schraubenschlüssel tool wrench'],
  ['🔨','hammer'],
  ['⚒️','hammer werkzeug tool'],
  ['🛠️','werkstatt tool workshop'],
  ['⛏️','picke pick pickaxe mining'],
  ['🪛','schraubendreher screwdriver'],
  ['🔩','mutter schraube nut bolt screw'],
  ['⚙️','zahnrad einstellung gear'],
  ['🗜️','klemme clamp compress'],
  ['⚖️','waage scale balance justice'],
  ['🔬','mikroskop microscope science'],
  ['🔭','teleskop telescope astronomy'],
  ['📡','antenne antenna dish signal'],
  ['💉','spritze syringe injection'],
  ['🩹','pflaster bandage patch'],
  ['🧰','werkzeugkasten toolbox tools'],
  ['🧲','magnet'],
  ['🪜','leiter ladder'],
  ['🧪','chemie chemistry lab test tube'],
  ['🧫','petri dish lab'],
  ['🧬','dna'],
  ['🪫','akku leer battery low empty'],
  ['🔋','akku batterie battery'],
  ['🔌','stecker plug'],
  ['💻','laptop computer'],
  ['🖥️','desktop computer'],
  ['🖨️','drucker printer print'],
  ['⌨️','tastatur keyboard'],
  ['🖱️','maus mouse'],
  ['💽','disk'],
  ['💾','speichern floppy save disk'],
  ['💿','cd'],
  ['📀','dvd'],
  ['📱','handy phone mobile smartphone'],
  ['☎️','telefon phone'],
  ['📷','kamera camera'],
  ['📹','video'],
  ['🎧','kopfhörer headphones'],
  ['🎙️','mikrofon microphone'],
  ['📺','tv'],
  ['📻','radio'],
  ['⏱️','stoppuhr stopwatch'],
  ['⏲️','timer'],
  ['⏰','wecker alarm clock'],
  ['🕰️','uhr clock'],
  ['📁','ordner folder'],
  ['📂','offener ordner folder'],
  ['🗂️','kartei index cards organizer'],
  ['📅','kalender calendar'],
  ['🗓️','kalender calendar'],
  ['📝','notiz schreiben note writing'],
  ['📄','datei seite file'],
  ['📃','seite page curl'],
  ['📑','tabs dokument document divider'],
  ['📊','diagramm chart bar statistics'],
  ['📈','chart auf up trending rising'],
  ['📉','chart runter down falling'],
  ['📋','clipboard'],
  ['📚','bücher books'],
  ['📖','buch lesen book'],
  ['🔖','lesezeichen bookmark'],
  ['🏷️','tag label'],
  ['📦','paket box'],
  ['📤','upload ausgang outbox tray'],
  ['📥','download eingang inbox tray'],
  ['📨','mail'],
  ['✉️','brief mail letter'],
  ['📧','email'],
  ['📬','briefkasten mailbox mail'],
  ['🗳️','wahl box ballot vote'],
  ['🖊️','stift pen'],
  ['✏️','bleistift pencil'],
  ['🔍','suche lupe search magnifier'],
  ['🔎','lupe magnifier'],
  ['🔐','schloss schlüssel lock key'],
  ['🔒','schloss lock'],
  ['🔓','offen schloss lock'],
  ['🔑','schlüssel key'],
  ['🛡️','schild sicherheit shield'],
  ['🚀','rakete start rocket'],
  ['🛰️','satellit satellite space'],
  ['✈️','flugzeug plane'],
  ['🚗','auto car'],
  ['🚲','fahrrad bike'],
  ['🛴','roller scooter kick'],
  ['🚂','zug train'],
  ['🚢','schiff ship'],
  ['⚓','anker anchor'],
  ['🗺️','karte map'],
  ['🧭','kompass compass navigation'],
  ['🏠','haus house'],
  ['🏡','haus garten house'],
  ['🏢','büro office'],
  ['🏭','fabrik factory industry'],
  ['🏗️','baustelle construction crane'],
  ['🧱','ziegel brick bricks wall'],
  ['🌍','erde europa earth'],
  ['🌎','erde amerika earth'],
  ['🌏','erde asien earth'],
  ['🌐','web globe'],
  ['🪐','planet'],
  ['⭐','stern star'],
  ['🌟','stern leuchten star'],
  ['✨','glitzer sparkles glitter shine'],
  ['⚡','blitz lightning'],
  ['🔥','feuer fire'],
  ['💧','wasser water'],
  ['🌊','welle wave ocean sea'],
  ['☀️','sonne sun'],
  ['🌤️','sonne wolke sun cloud'],
  ['⛅','wolkig cloudy partly cloud'],
  ['☁️','wolke cloud'],
  ['🌧️','regen rain'],
  ['⛈️','gewitter storm thunder'],
  ['❄️','schnee snow'],
  ['🌙','mond moon'],
  ['🌈','regenbogen rainbow'],
  ['🍀','klee glück luck clover'],
  ['🌱','pflanze plant'],
  ['🌿','kraut herb leaves'],
  ['🌳','baum tree'],
  ['🌵','kaktus cactus desert'],
  ['☕','kaffee coffee'],
  ['🍵','tee tea'],
  ['🥤','becher cup drink straw'],
  ['🧃','saft juice box drink'],
  ['🍪','cookie'],
  ['🍰','kuchen cake'],
  ['🍕','pizza'],
  ['🍔','burger'],
  ['🍟','pommes fries chips'],
  ['🍎','apfel apple'],
  ['🍌','banane banana'],
  ['🍓','erdbeere strawberry berry'],
  ['🥨','brezel pretzel'],
  ['🥐','croissant'],
  ['🍫','schokolade chocolate sweet'],
  ['🐧','linux pinguin penguin'],
  ['🐍','python schlange snake'],
  ['🦊','fuchs gitlab fox'],
  ['🐙','octopus github'],
  ['🐳','docker wal whale'],
  ['🦀','rust krabbe crab'],
  ['🦄','einhorn unicorn magic'],
  ['🐝','biene bee'],
  ['🦋','schmetterling butterfly'],
  ['🐞','käfer bug'],
  ['🪲','käfer bug'],
  ['🕷️','spinne spider web'],
  ['🐢','schildkröte langsam turtle'],
  ['🐇','hase schnell rabbit bunny fast'],
  ['🐈','katze cat'],
  ['🐕','hund dog'],
  ['🎉','party konfetti confetti celebration tada'],
  ['🎊','konfetti confetti ball celebration'],
  ['🎁','geschenk gift'],
  ['🏆','pokal trophy winner cup'],
  ['🥇','gold medal first place winner'],
  ['🥈','silber silver medal second'],
  ['🥉','bronze medal third'],
  ['🎯','ziel target'],
  ['🎮','spiel game'],
  ['🧩','puzzle'],
  ['🎨','kunst palette art paint'],
  ['🎬','film movie cinema clapper'],
  ['🎵','musik music'],
  ['🎶','musik noten music'],
  ['🔔','glocke bell'],
  ['🔕','glocke aus mute bell off silent']
];
function renderEmojiGrid() {
  const term = (el.emojiSearch.value || '').trim().toLowerCase();
  const items = EMOJIS.filter(([emoji, words]) => !term || words.includes(term) || emoji.includes(term));
  el.emojiGrid.innerHTML = items.map(([emoji, words]) => `<button type="button" data-emoji="${emoji}" title="${escapeHtml(words)}">${emoji}</button>`).join('');
  $$('#emojiGrid button').forEach(btn => btn.addEventListener('click', () => { insertText(btn.dataset.emoji); closeEmojiPanel(); }));
}
// The field is emptied before the list is built: otherwise the last search still filtered it (JP-10).
function openEmojiPanel() { el.emojiSearch.value = ''; renderEmojiGrid(); el.emojiPanel.hidden = false; setTimeout(() => el.emojiSearch.focus(), 0); }
function closeEmojiPanel() { el.emojiPanel.hidden = true; el.body.focus(); }
function insertEmoji() { openEmojiPanel(); }

async function editorMediaAction(kind) {
  // An image whose Markdown holds the cursor is edited, as a click on it in the preview does (V102-08).
  const under = kind === 'image' ? imageUnderCursor() : null;
  if (under) { await editImageBySrc(under.src, under.occurrence, true); return; }
  // The picker first loads the media list; by then the editor may show another entry (N8-5).
  const entry = state.editorEntry;
  const result = await mediaPickerDialog(kind);
  if (!result) return;
  if (entry !== state.editorEntry) { toast('The editor now shows another entry; nothing was inserted.', true); return; }
  if (result.action === 'upload') {
    if (kind === 'image') el.imageInput.click();
    else el.downloadInput.click();
    return;
  }
  if (kind === 'download') {
    insertText(`[${markdownPlainText(result.label || result.name || 'Download')}](${result.url})`);
    focusBodyAfterDialog();
    return;
  }
  insertImageMarkdown(result.url, result);
  focusBodyAfterDialog();
}

async function mediaPickerDialog(kind, forField = false) {
  await refreshMedia(false);
  const allItems = (state.media || []).filter(item => item.kind === kind).sort((a, b) => String(a.name || '').localeCompare(String(b.name || '')));
  if (!allItems.length) {
    const upload = await confirmDialog(kind === 'image' ? 'No image available' : 'No file available', 'There is no matching file in the media library yet. Do you want to upload a file now?', 'Upload');
    return upload ? {action:'upload'} : null;
  }
  return new Promise(resolve => {
    const previousFocus = document.activeElement;
    let selected = allItems[0]?.url || '';
    let term = '';
    el.modal.classList.add('media-picker-open');
    el.modalTitle.textContent = kind === 'image' ? 'Choose image from media library' : 'Choose file from media library';
    el.modalText.textContent = 'Search, check the preview and select the file.';
    el.modalText.hidden = false;
    el.modalOk.textContent = forField ? 'Apply' : 'Insert';
    el.modalCancel.textContent = 'Cancel';
    el.modalFields.innerHTML = `
      <div class="media-picker">
        <div class="media-picker-toolbar">
          <input id="pickerSearch" type="search" placeholder="${kind === 'image' ? 'Bilder suchen' : 'Dateien suchen'}">
          <button id="pickerUpload" type="button">Upload new file</button>
        </div>
        <div class="media-picker-layout">
          <div id="pickerGrid" class="media-picker-grid"></div>
          <aside id="pickerDetails" class="media-picker-details"></aside>
        </div>
        <div id="pickerOptions" class="media-picker-options"></div>
      </div>`;
    const search = el.modalFields.querySelector('#pickerSearch');
    const grid = el.modalFields.querySelector('#pickerGrid');
    const details = el.modalFields.querySelector('#pickerDetails');
    const options = el.modalFields.querySelector('#pickerOptions');
    const filtered = () => allItems.filter(item => {
      return !term || mediaSearchText(item).includes(term.toLowerCase());
    });
    // Only what the list shows can be chosen: with no results there is no choice,
    // and the file chosen before was inserted unseen (WS-08).
    const selectedItem = () => { const items = filtered(); return items.find(item => item.url === selected) || items[0] || null; };
    const render = () => {
      const items = filtered();
      if (!items.some(item => item.url === selected) && items[0]) selected = items[0].url;
      grid.innerHTML = items.length ? items.map(item => {
        const active = item.url === selected ? ' active' : '';
        const preview = item.kind === 'image' ? `<img src="${escapeHtml(mediaHref(item))}" alt="">` : '<span class="media-file-icon">File</span>';
        return `<button type="button" class="media-picker-card${active}" data-url="${escapeHtml(item.url)}">
          <span class="media-card-preview">${preview}</span>
          <strong>${escapeHtml(item.name)}</strong>
          <small>${escapeHtml(item.display_size || '')} · ${escapeHtml(tr(item.used ? 'verwendet' : 'unbenutzt'))}</small>
        </button>`;
      }).join('') : '<p class="hint">No results.</p>';
      Array.from(grid.querySelectorAll('[data-url]')).forEach(btn => btn.addEventListener('click', () => { selected = btn.dataset.url; render(); }));
      const item = selectedItem();
      el.modalOk.disabled = !item;
      if (!item) { details.innerHTML = '<p class="hint">No file selected.</p>'; options.innerHTML = ''; return; }
      const preview = item.kind === 'image' ? `<img class="detail-preview-img" src="${escapeHtml(mediaHref(item))}" alt="">` : '<div class="detail-file-icon">Download file</div>';
      const uses = item.used ? `<ul>${(item.used_by || []).map(mediaUseHtml).join('')}</ul>` : '<p class="ok-text">Currently unused.</p>';
      details.innerHTML = `<div class="detail-preview">${preview}</div>${userHtml(item.name, 'h3')}<code data-i18n-skip>${escapeHtml(mediaHref(item))}</code><dl><dt>Type</dt><dd>${item.kind === 'image' ? 'Image' : 'File'}</dd><dt>Size</dt><dd data-i18n-skip>${escapeHtml(item.display_size || '')}</dd></dl><h4>Usage</h4>${uses}`;
      if (forField) {
        // A field takes the address alone: alt text, size and alignment belong to an image in the text (FT-9).
        options.innerHTML = '';
      } else if (kind === 'download') {
        options.innerHTML = `<label>Link text <input id="pickerLabel" value="${escapeHtml(item.name)}"></label>`;
      } else {
        const defaultAlt = item.name.replace(/\.[^.]+$/, '').replace(/[-_]+/g, ' ');
        options.innerHTML = `<div class="picker-option-grid">
          <label>Alt text <input id="pickerAlt" value="${escapeHtml(defaultAlt)}"></label>
          <label>Caption optional <input id="pickerCaption" value=""></label>
          ${imageOptionFields(NEW_IMAGE_OPTIONS).map(imageOptionSelectHtml).join('')}
        </div>`;
      }
    };
    const close = (value) => {
      el.modal.classList.remove('media-picker-open');
      el.modal.hidden = true;
      el.modalOk.onclick = null;
      el.modalOk.disabled = false;
      el.modalCancel.onclick = null;
      document.removeEventListener('keydown', onKey);
      if (previousFocus && typeof previousFocus.focus === 'function') setTimeout(() => previousFocus.focus(), 0);
      resolve(value);
    };
    const collect = () => {
      const item = selectedItem();
      if (!item) return null;
      if (kind === 'download') {
        return {action:'select', url:mediaHref(item), name:item.name, label: el.modalFields.querySelector('#pickerLabel')?.value || item.name};
      }
      return {
        action:'select',
        url:mediaHref(item),
        name:item.name,
        alt: el.modalFields.querySelector('#pickerAlt')?.value || '',
        caption: el.modalFields.querySelector('#pickerCaption')?.value || '',
        size: el.modalFields.querySelector('#pickerSize')?.value || NEW_IMAGE_OPTIONS.size,
        align: el.modalFields.querySelector('#pickerAlign')?.value || NEW_IMAGE_OPTIONS.align,
        zoom: el.modalFields.querySelector('#pickerZoom')?.value || NEW_IMAGE_OPTIONS.zoom
      };
    };
    const onKey = ev => {
      if (ev.key === 'Escape') { ev.preventDefault(); close(null); return; }
      if (ev.key === 'Enter' && (ev.ctrlKey || ev.metaKey)) { ev.preventDefault(); const value = collect(); if (value) close(value); return; }
      if (ev.key === 'Tab') {
        const focusable = Array.from(el.modal.querySelectorAll('button:not([disabled]), input:not([disabled]), textarea:not([disabled]), select:not([disabled]), [href], [tabindex]:not([tabindex="-1"])'))
          .filter(node => !node.hidden && node.getClientRects().length > 0);
        if (!focusable.length) { ev.preventDefault(); el.modalOk.focus(); return; }
        const firstFocusable = focusable[0];
        const lastFocusable = focusable[focusable.length - 1];
        if (ev.shiftKey && document.activeElement === firstFocusable) { ev.preventDefault(); lastFocusable.focus(); }
        else if (!ev.shiftKey && document.activeElement === lastFocusable) { ev.preventDefault(); firstFocusable.focus(); }
      }
    };
    search.addEventListener('input', ev => { term = ev.target.value; render(); });
    el.modalFields.querySelector('#pickerUpload').addEventListener('click', () => close({action:'upload'}));
    el.modalCancel.onclick = () => close(null);
    el.modalOk.onclick = () => { const value = collect(); if (value) close(value); };
    document.addEventListener('keydown', onKey);
    el.modal.hidden = false;
    render();
    setTimeout(() => search.focus(), 0);
  });
}

async function uploadBinary(input, kind, file = input.files && input.files[0], detail = '') {
  if (!file) return null;
  const progressTitle = kind === 'image' ? 'Uploading image' : 'Uploading file';
  return runOperationProgress({title:progressTitle, message:'Handing the local file to Werkstatt …', detail:detail || file.name, mode:'determinate', current:0, total:file.size || 1}, async update => {
    const data = await uploadOperationRequest(`/api/upload?kind=${encodeURIComponent(kind)}&filename=${encodeURIComponent(file.name)}`, file, {
      errorText:'Upload failed',
      onProgress:(loaded, total) => update({mode:'determinate', current:loaded, total:total || file.size || 1, percent:null}),
      onUploadComplete:() => update({mode:'indeterminate', percent:null, message:'Saving the file locally …', detail:file.name})
    });
    return {file, url:data.url};
  });
}
async function uploadSelectedFile(input, kind) {
  const entry = state.editorEntry;
  try { const result = await uploadBinary(input, kind); if (!result) return; const {file, url} = result;
    if (entry !== state.editorEntry) { await refreshMedia(); toast(trf('{name} is in the media library; the editor now shows another entry, so it was not inserted.', {name: file.name}), true); return; }
    if (kind === 'image') {
      const defaultAlt = file.name.replace(/\.[^.]+$/, '').replace(/[-_]+/g, ' ');
      const data = await modalDialog({title:'Insert image', text:'The image was copied locally. Now choose how it should be inserted into the post.', fields:[
        {name:'alt', label:'Alt text', value:defaultAlt, help:'Describes the image for accessibility and search engines.'},
        {name:'caption', label:'Caption optional', value:''},
        ...imageOptionFields(NEW_IMAGE_OPTIONS)
      ], okText:'Insert image'});
      if (!data) return;
      const titlePart = markdownTitlePart(data.caption);
      insertText(`![${markdownPlainText((data.alt || '').trim())}](${url}${titlePart})${attrsFromData(data)}`);
      await refreshMedia();
      await previewCurrent(false);
    } else {
      const data = await modalDialog({title:'Insert file', fields:[{name:'label', label:'Linktext', value:file.name}], okText:'Insert file'});
      if (!data) return;
      insertText(`[${markdownPlainText(data.label || file.name)}](${url})`);
    }
    toast(trf('{name} inserted.', {name: file.name}));
  } catch (err) { toast(err.message, true); } finally { input.value = ''; }
}
function isSettingsMediaField(target) {
  return [el.socialImage, el.siteFavicon, el.siteLogo].includes(target);
}

async function uploadIntoField(input, target) {
  try {
    const result = await uploadBinary(input, 'image'); if (!result) return;
    target.value = result.url;
    target.dispatchEvent(new Event('input', {bubbles:true}));
    const settingsField = isSettingsMediaField(target);
    setDirty(true, settingsField ? 'settings' : 'content');
    await refreshMedia();
    if (settingsField) {
      await saveSettings(false);
      toast(trf('{name} applied and saved.', {name: result.file.name}));
    } else {
      toast(trf('{name} applied.', {name: result.file.name}));
      await previewCurrent(false);
    }
  } catch (err) { toast(err.message, true); } finally { input.value = ''; }
}


function selectedTaxSlugs(view) {
  if (!state.taxonomySelection) state.taxonomySelection = {categories: [], tags: []};
  if (!Array.isArray(state.taxonomySelection[view])) state.taxonomySelection[view] = [];
  return state.taxonomySelection[view];
}
function setSelectedTaxSlugs(view, slugs) {
  if (!state.taxonomySelection) state.taxonomySelection = {categories: [], tags: []};
  state.taxonomySelection[view] = Array.from(new Set((slugs || []).map(String).filter(Boolean)));
}
function taxonomySelectionCell(view, slugRaw) {
  const slug = String(slugRaw || '');
  const checked = selectedTaxSlugs(view).includes(slug) ? ' checked' : '';
  return `<label class="row-select" title="Choose"><input type="checkbox" data-tax-select-row="${escapeHtml(slug)}"${checked}><span class="sr-only">Select entry</span></label>`;
}
function selectedTrashKeys() {
  if (!Array.isArray(state.trashSelection)) state.trashSelection = [];
  return state.trashSelection;
}
function trashKey(item) {
  return `${item?.kind || ''}::${item?.trash_file || ''}`;
}
function parseTrashKey(key) {
  const parts = String(key || '').split('::');
  return {kind: parts.shift() || '', trash_file: parts.join('::') || ''};
}
function setSelectedTrashKeys(keys) {
  state.trashSelection = Array.from(new Set((keys || []).map(String).filter(Boolean)));
}
function trashSelectionCell(item) {
  const key = trashKey(item);
  const checked = selectedTrashKeys().includes(key) ? ' checked' : '';
  return `<label class="row-select" title="Choose"><input type="checkbox" data-trash-select-row="${escapeHtml(key)}"${checked}><span class="sr-only">Select entry</span></label>`;
}
function trashDeletedAtLabel(item) {
  return displayDateTimeLabel(item?.deleted_at || '') || serverDisplayLabel(item?.display_deleted_at || '');
}
function taxonomyCountLabel(view, count) {
  const n = Number(count || 0);
  if (view === 'tags') return n === 1 ? trf('1 tag') : trf('{n} tags', {n});
  return n === 1 ? trf('1 category') : trf('{n} categories', {n});
}
// Renaming, merging or trashing a tag or category moves or removes its menu
// links on the server (D4, NT-Z1). The menu editor has to show them, or the
// next settings save writes the old rows back. Only the menus are taken over:
// other settings may hold unsaved input, and so may a menu list, which takes
// the changes row by row (NTG-R1).
function takeServerMenus(site, trash) {
  if (!site || !state.site) return;
  state.trash = trash || state.trash;
  for (const key of ['menu', 'footer_menu', 'widget_menu']) state.site[key] = Array.isArray(site[key]) ? site[key] : [];
  renderMenuEditor(true);
}
// Tag and category actions change site.json too. They run one at a time in
// the queue of the settings saves, after the dialog is answered: an answer
// that came late could otherwise put an older menu over a newer one (NTG-R2).
function runTaxonomyAction(job) { return runInSettingsQueue(job); }
// Tags and categories are deleted for good, no longer through the trash (24.11.2026). Asked first, with what goes:
// the posts that lose them and the menu links to their pages. A head Werkstatt cannot change keeping all else stops
// the deletion before anything is written, naming the file.
async function confirmTaxonomyDelete(isTags, keys, title, seen = null) {
  const again = Boolean(seen);
  // The tags as this list shows them go along: under a slug now another tag, nothing is deleted (AP-133).
  seen = seen || await api('/api/delete-preview', {method:'POST', body: JSON.stringify({kind: isTags ? 'tag' : 'category', keys, names: isTags ? keys.map(key => ((state.tags || []).find(tag => tag.slug === key) || {}).name || '') : undefined})});
  taxonomyQuestionShown = seen;
  if (seen.refused) { toast(seen.refused, true); return null; }
  const posts = seen.posts || [];
  const named = isTags ? keys.map(key => ((state.tags || []).find(tag => tag.slug === key) || {}).name || key) : keys;
  // The question names what it deletes (AP-133).
  if (named.length === 1 && !again) title = trf(isTags ? 'Delete tag “{name}”?' : 'Delete category “{name}”?', {name: named[0]});
  const parts = named.length > 1 || again ? [trf(isTags ? 'Tags: {names}.' : 'Categories: {names}.', {names: named.join(', ')})] : [];
  parts.push(posts.length ? trf('Affected posts ({count}): {titles}.', {count: posts.length, titles: posts.slice(0, 12).join(', ') + (posts.length > 12 ? ' …' : '')}) : tr('No post is affected.'));
  if (seen.trashed_posts) parts.push(trf('Posts in the trash: {count}.', {count: seen.trashed_posts}));
  if ((seen.menu_links || []).length) parts.push(trf('Menu links that are removed: {labels}.', {labels: seen.menu_links.join(', ')}));
  if ((seen.menu_links_moved || []).length) parts.push(trf('Menu links that get the new address of their post: {labels}.', {labels: seen.menu_links_moved.join(', ')}));
  parts.push(tr(isTags ? 'Only the tag is removed from these posts, nothing else in them changes. This cannot be undone.' : 'These posts are left without a category, nothing else in them changes. This cannot be undone.'));
  return (await confirmDialog(title, parts.join(' '), 'Delete')) ? String(seen.stamp || '') : null;
}
// Deleted as it was asked: the confirmation carries the stamp of its question. Changed since - another window saved
// a post with the tag, a menu link to its page - nothing goes and the new question is asked (AP-123).
async function deleteTaxonomyKeys(isTags, keys, title) {
  let stamp = await confirmTaxonomyDelete(isTags, keys, title);
  while (stamp !== null) {
    const data = await runTaxonomyAction(() => api(isTags ? '/api/delete-tags' : '/api/delete-categories', {method:'POST', body: JSON.stringify({keys, stamp})}));
    if (!data.outdated) {
      // Deleted as asked, so the menu rows the question named are the ones that went: this window's own (ES-19).
      for (const [list, id] of taxonomyQuestionShown?.menu_rows || []) takenRowsHere.add(`${list} ${id}`);
      state.tags = data.tags || state.tags;
      state.categories = data.categories || state.categories;
      state.posts = data.posts || state.posts;
      state.trash = data.trash || state.trash;
      takeServerMenus(data.site, data.trash);
      return true;
    }
    stamp = await confirmTaxonomyDelete(isTags, keys, tr('Changed meanwhile: delete anyway?'), data.outdated);
  }
  return false;
}
async function bulkDeleteTaxonomy(view) {
  const slugs = selectedTaxSlugs(view);
  if (!slugs.length) return;
  const isTags = view === 'tags';
  const label = taxonomyCountLabel(view, slugs.length);
  try {
    if (!(await deleteTaxonomyKeys(isTags, slugs, trf('Delete {label}?', {label})))) return;
    setSelectedTaxSlugs(view, []);
    invalidateDerivedChecks(false);
    toast(trf('{label} deleted.', {label}));
  } catch (err) {
    toast(err.message, true);
  } finally {
    const data = await refreshContentState();
    state.categories = data.categories || state.categories;
    takeServerMenus(data.site, data.trash);
    const available = new Set((view === 'tags' ? state.tags : getCategories()).map(row => view === 'tags' ? row.slug : row.name));
    setSelectedTaxSlugs(view, selectedTaxSlugs(view).filter(key => available.has(key)));
    renderTags(); renderPosts(); renderTrash();
  }
}
async function bulkMergeTags() {
  const slugs = selectedTaxSlugs('tags');
  if (slugs.length < 2) { toast('Choose at least two tags to merge.', true); return; }
  const selected = (state.tags || []).filter(tag => slugs.includes(tag.slug));
  const first = selected[0] || {};
  const data = await modalDialog({title:'Merge tags', text:'All selected tags are rewritten to the target tag in one step. The old tags are deleted.', fields:[
    {name:'name', label:'Target tag', value:first.name || ''}
  ], okText:'Merge'});
  if (!data || !String(data.name || '').trim()) return;
  try {
    let movedLinks = null;
    await runTaxonomyAction(async () => {
      const result = await api('/api/merge-tags', {method:'POST', body:JSON.stringify({source_slugs:slugs, source_names: Object.fromEntries(selected.map(tag => [tag.slug, tag.name])), target_name:String(data.name).trim()})});
      movedLinks = result.moved_links;
      state.posts = result.posts || state.posts;
      state.tags = result.tags || state.tags;
      state.categories = result.categories || state.categories;
      state.trash = result.trash || state.trash;
      takeServerMenus(result.site, result.trash);
    });
    setSelectedTaxSlugs('tags', []);
    renderTags(); renderPosts(); renderTrash();
    invalidateDerivedChecks(false);
    toast('Tags merged.');
    offerMovedLinks(movedLinks).catch(() => {});
  } catch (err) { toast(err.message, true); }
}
async function bulkMergeCategories() {
  const names = selectedTaxSlugs('categories');
  if (names.length < 2) { toast('Choose at least two categories to merge.', true); return; }
  const selected = getCategories().filter(cat => names.includes(cat.name));
  const first = selected[0] || {};
  const data = await modalDialog({title:'Merge categories', text:'Posts from the selected categories are moved to the target category in one step. The posts themselves are not deleted.', fields:[
    {name:'name', label:'Target category', value:first.name || ''}
  ], okText:'Merge'});
  if (!data || !String(data.name || '').trim()) return;
  try {
    let movedLinks = null;
    await runTaxonomyAction(async () => {
      const result = await api('/api/merge-categories', {method:'POST', body:JSON.stringify({names, target_name:String(data.name).trim()})});
      movedLinks = result.moved_links;
      state.posts = result.posts || state.posts;
      state.categories = result.categories || state.categories;
      state.trash = result.trash || state.trash;
      takeServerMenus(result.site, result.trash);
    });
    setSelectedTaxSlugs('categories', []);
    renderTags(); renderPosts(); renderTrash();
    invalidateDerivedChecks(false);
    toast('Categories merged.');
    offerMovedLinks(movedLinks).catch(() => {});
  } catch (err) { toast(err.message, true); }
}
function restorableTrashKeys(keys) { return keys.filter(key => (state.trash || []).some(item => trashKey(item) === key && item.restorable !== false)); }
async function bulkRestoreTrash() {
  const keys = restorableTrashKeys(selectedTrashKeys());
  if (!keys.length) return;
  const kept = selectedTrashKeys().length - keys.length;
  if (!(await confirmDialog((keys.length === 1 ? trf('Restore 1 entry?') : trf('Restore {n} entries?', {n: keys.length})), kept ? trf('The selected entries are restored from the trash. {n} of them cannot be restored and stay in the trash.', {n: kept}) : 'The selected entries are restored from the trash.', 'Restore'))) return;
  const failures = [];
  const notAssigned = [];
  const renamed = [];
  // Files the restored posts and pages show that are not there, said once at the end (W109-05).
  const namedMedia = [];
  let completed = 0;
  const progressToken = startOperationProgress({title:'Restoring trash items', message:'Restoring the selected items one by one …', mode:'determinate', current:0, total:keys.length});
  for (const key of keys) {
    const item = parseTrashKey(key);
    try {
      const restored = await api('/api/restore-trash', {method:'POST', body: JSON.stringify({kind: item.kind, trash_file: item.trash_file})});
      notAssigned.push(...(restored.item?.not_assigned || []));
      if (restored.item?.renamed_from) renamed.push(restored.item.title);
      namedMedia.push(...restoredEntryMedia(restored.item));
      completed += 1;
      updateOperationProgress(progressToken, {current:completed, total:keys.length});
    } catch (err) {
      failures.push({key, message: err?.message || 'Unknown error'});
    }
  }
  updateOperationProgress(progressToken, {mode:'indeterminate', message:'Updating Werkstatt views …', detail:'Reloading content, media and trash.'});
  try {
    const data = await refreshContentState();
    state.media = data.media || state.media;
    state.site = data.site || state.site;
    state.trash = data.trash || state.trash || [];
  } catch (err) {
    failures.push({key:'', message: err?.message || 'Refresh failed'});
  }
  await stopOperationProgress(progressToken);
  setSelectedTrashKeys(failures.map(item => item.key).filter(Boolean));
  invalidateDerivedChecks(false);
  renderTrash(); renderPosts(); renderPages(); renderTags(); renderMenuEditor(true); renderWidgetEditor(true); renderMedia(); renderStructurePreview();
  const files = mediaStillAwayText(namedMedia, completed > 1);
  const withFiles = text => files ? `${text} ${files}` : text;
  if (failures.length) {
    const detail = failures[0]?.message ? ` ${failures[0].message}` : '';
    toast(withFiles(trf('{done} of {total} entries restored; {failed} failed.{detail}', {done: completed, total: keys.length, failed: failures.length, detail})), true);
  } else if (notAssigned.length) {
    toast(withFiles(notAssignedText(completed === 1 ? trf('1 entry restored.') : trf('{n} entries restored.', {n: completed}), notAssigned)), true);
  } else if (renamed.length) {
    toast(withFiles(trf('{n} entries restored; under a new name: {names}', {n: completed, names: renamed.join(', ')})), true);
  } else {
    toast(withFiles(completed === 1 ? trf('1 entry restored.') : trf('{n} entries restored.', {n: completed})), Boolean(files));
  }
}
async function bulkPurgeTrash() {
  const keys = selectedTrashKeys();
  if (!keys.length) return;
  if (!(await confirmDialog((keys.length === 1 ? trf('Permanently delete 1 entry?') : trf('Permanently delete {n} entries?', {n: keys.length})), 'This action cannot be undone.', 'Delete permanently'))) return;
  const failures = [];
  let completed = 0;
  const progressToken = startOperationProgress({title:'Permanently deleting trash items', message:'Removing the selected items one by one …', mode:'determinate', current:0, total:keys.length});
  for (const key of keys) {
    const item = parseTrashKey(key);
    try {
      await api('/api/purge-trash', {method:'POST', body: JSON.stringify({kind: item.kind, trash_file: item.trash_file})});
      purgedHere.add(trashEntryKey(item));
      completed += 1;
      updateOperationProgress(progressToken, {current:completed, total:keys.length});
    } catch (err) {
      failures.push({key, message: err?.message || 'Unknown error'});
    }
  }
  updateOperationProgress(progressToken, {mode:'indeterminate', message:'Updating trash …', detail:'Reloading the remaining items.'});
  try {
    const data = await api('/api/trash', {method:'POST', body:'{}'});
    state.trash = data.trash || [];
  } catch (err) {
    failures.push({key:'', message: err?.message || 'Refresh failed'});
  }
  await stopOperationProgress(progressToken);
  setSelectedTrashKeys(failures.map(item => item.key).filter(Boolean));
  renderTrash(); renderMenuEditor(true); renderWidgetEditor(true);
  if (failures.length) {
    const detail = failures[0]?.message ? ` ${failures[0].message}` : '';
    toast(trf('{done} of {total} entries permanently deleted; {failed} failed.{detail}', {done: completed, total: keys.length, failed: failures.length, detail}), true);
  } else {
    toast(completed === 1 ? trf('1 entry permanently deleted.') : trf('{n} entries permanently deleted.', {n: completed}));
  }
}


function taxonomyNameKey(value) {
  return String(value || '').normalize('NFKC').trim().toLocaleLowerCase();
}
// The key of a category as the server gives it (taxonomy_name_key: NFKC and casefold), sent with each post. Made here
// with toLocaleLowerCase, "Fußball" was "fußball" and the server's "fussball", so its settings were not found and saved
// back as defaults, and "Straße" and "STRASSE" were two categories here and one on the website (W114-01). A browser
// cannot make the server's key itself (casefold differs for hundreds of characters); a name no post carries yet keeps
// the rule of this page.
function categoryKey(name) {
  const wanted = String(name || '').trim();
  const post = (state.posts || []).find(item => item.category_key && String(item.category || '').trim() === wanted);
  return post ? post.category_key : taxonomyNameKey(wanted);
}
function getCategories() {
  const map = new Map();
  for (const post of state.posts || []) {
    const name = String(post.category || '').trim();
    if (!name) continue;
    const key = post.category_key || taxonomyNameKey(name);
    const entry = map.get(key) || {name, slug:slugFromTitle(name), key:name, count:0};
    entry.count += 1;
    map.set(key, entry);
  }
  return Array.from(map.values()).sort((a, b) => taxonomyNameKey(a.name).localeCompare(taxonomyNameKey(b.name), uiLanguage()));
}
function taxonomySortButton(key, label) {
  const active = state.taxonomySort.key === key;
  const arrow = active ? (state.taxonomySort.dir === 'asc' ? ' ↑' : ' ↓') : '';
  return `<button type="button" data-tax-sort="${key}" class="sort-button ${active ? 'active' : ''}">${label}${arrow}</button>`;
}
function renderTags() {
  const panel = el.tagsPanel;
  if (!panel) return;
  const view = state.taxonomyView || 'categories';
  const term = state.taxonomySearch || '';
  const rows = view === 'categories' ? getCategories() : (state.tags || []);
  const filtered = sortItems(rows.filter(row => {
    const hay = `${row.name || ''} ${row.slug || ''} ${row.description || (view === 'tags' ? '' : categoryDescription(row.name))}`.toLowerCase();
    return !term || hay.includes(term.toLowerCase());
  }), state.taxonomySort);
  const rowIdentity = row => String(view === 'tags' ? (row.slug || '') : (row.name || ''));
  const filteredSlugs = filtered.map(rowIdentity).filter(Boolean);
  setSelectedTaxSlugs(view, selectedTaxSlugs(view).filter(key => rows.some(row => rowIdentity(row) === key)));
  const selected = selectedTaxSlugs(view);
  const allFilteredSelected = filteredSlugs.length > 0 && filteredSlugs.every(key => selected.includes(key));
  const bulkBar = selected.length ? `<div class="bulk-actions" role="region" aria-label="Bulk actions">
    <strong>${trf('{n} selected', {n: selected.length})}</strong>
    ${selected.length >= 2 ? `<button type="button" data-tax-bulk-merge>${view === 'tags' ? 'Merge tags' : 'Merge categories'}</button>` : ''}
    <button type="button" class="danger" data-tax-bulk-delete>Delete</button>
    <button type="button" data-tax-clear-selection>Clear selection</button>
  </div>` : '';
  panel.innerHTML = `<section class="taxonomy-workspace">
    <div class="workspace-head">
      <div><strong>Categories &amp; tags</strong><span>Manage categories and tags</span></div>
      <div class="segmented">
        <button type="button" data-tax-view="categories" class="${view === 'categories' ? 'active' : ''}">Categories</button>
        <button type="button" data-tax-view="tags" class="${view === 'tags' ? 'active' : ''}">Tags</button>
      </div>
    </div>
    <p class="workspace-note">${view === 'tags' ? 'Tags sind normale Textmarker. Umbenennen ändert sie auch in deinen Beiträgen.' : 'Categories are sections for posts. They come from the category field of your posts.'}</p>
    <div class="overview-toolbar taxonomy-toolbar">
      <input id="taxonomySearch" type="search" value="${escapeHtml(term)}" placeholder="${view === 'tags' ? 'Tags suchen' : 'Kategorien suchen'}">
      ${view === 'tags' ? '<input id="taxonomyNewName" type="text" placeholder="New tag"><button id="taxonomyNewBtn" type="button">Create tag</button>' : '<span class="hint">Create new categories from the category field in a post.</span>'}
    </div>
    ${bulkBar}
    <div class="taxonomy-header">
      <label class="row-select row-select-head" title="Select all visible"><input id="taxonomySelectAll" type="checkbox"${allFilteredSelected ? ' checked' : ''}><span class="sr-only">Select all visible entries</span></label>
      ${taxonomySortButton('name', 'Name')}
      ${taxonomySortButton('slug', 'Slug')}
      <span>Description</span>
      ${taxonomySortButton('count', 'Beiträge')}
      <span class="actions-heading">⋯</span>
    </div>
    <div class="taxonomy-list">
      ${filtered.length ? filtered.map(row => taxonomyRow(view, row)).join('') : emptyState(term ? 'No results' : (view === 'tags' ? 'No tags yet' : 'No categories yet'), term ? 'Adjust the search.' : (view === 'tags' ? 'Tags are created while writing or can be added here.' : 'Categories are created through the category field in posts.'))}
    </div>
  </section>`;
  panel.querySelectorAll('[data-tax-view]').forEach(btn => btn.addEventListener('click', () => { state.taxonomyView = btn.dataset.taxView; state.taxonomySearch = ''; renderTags(); }));
  const search = panel.querySelector('#taxonomySearch');
  if (search) search.addEventListener('input', ev => {
    const caret = ev.target.selectionStart ?? ev.target.value.length;
    state.taxonomySearch = ev.target.value;
    renderTags();
    const nextSearch = el.tagsPanel?.querySelector('#taxonomySearch');
    if (nextSearch) {
      nextSearch.focus();
      try { nextSearch.setSelectionRange(caret, caret); } catch {}
    }
  });
  panel.querySelector('#taxonomySelectAll')?.addEventListener('change', ev => {
    setSelectedTaxSlugs(view, ev.target.checked ? filteredSlugs : []);
    renderTags();
  });
  panel.querySelectorAll('[data-tax-select-row]').forEach(input => input.addEventListener('change', ev => {
    const set = new Set(selectedTaxSlugs(view));
    const slug = ev.target.dataset.taxSelectRow || '';
    ev.target.checked ? set.add(slug) : set.delete(slug);
    setSelectedTaxSlugs(view, Array.from(set));
    renderTags();
  }));
  panel.querySelector('[data-tax-clear-selection]')?.addEventListener('click', () => { setSelectedTaxSlugs(view, []); renderTags(); });
  panel.querySelector('[data-tax-bulk-delete]')?.addEventListener('click', () => bulkDeleteTaxonomy(view));
  panel.querySelector('[data-tax-bulk-merge]')?.addEventListener('click', () => view === 'tags' ? bulkMergeTags() : bulkMergeCategories());
  panel.querySelectorAll('[data-tax-sort]').forEach(btn => btn.addEventListener('click', () => {
    const key = btn.dataset.taxSort;
    state.taxonomySort = {key, dir: state.taxonomySort.key === key && state.taxonomySort.dir === 'asc' ? 'desc' : 'asc'};
    renderTags();
  }));
  const add = panel.querySelector('#taxonomyNewBtn');
  if (add) add.addEventListener('click', addTagFromTaxonomy);
  panel.querySelectorAll('[data-tax-edit]').forEach(btn => btn.addEventListener('click', () => view === 'tags' ? editTagDialog(btn.dataset.taxEdit) : editCategoryDialog(btn.dataset.taxEdit)));
  panel.querySelectorAll('[data-tax-delete]').forEach(btn => btn.addEventListener('click', () => view === 'tags' ? deleteTagBySlug(btn.dataset.taxDelete) : removeCategory(btn.dataset.taxDelete)));
  setupActionMenus(panel);
}
function taxonomyRow(view, row) {
  const text = row.description || (view === 'tags' ? '' : categoryDescription(row.name));
  const description = text ? escapeHtml(text) : '<span class="muted">—</span>';
  const slug = escapeHtml(row.slug || '');
  const identity = view === 'tags' ? String(row.slug || '') : String(row.name || '');
  const safeIdentity = escapeHtml(identity);
  return `<div class="taxonomy-row">
    ${taxonomySelectionCell(view, identity)}
    <div><button type="button" class="taxonomy-name" data-tax-edit="${safeIdentity}">${userHtml(row.name || '', 'strong')}</button></div>
    <div><code data-i18n-skip>${slug}</code></div>
    <div data-i18n-skip>${description}</div>
    <div><span>${Number(row.count || 0)}×</span></div>
    <div class="overview-actions compact-actions">${rowActionMenu(view === 'tags' ? 'taxonomy-tag' : 'taxonomy-category', identity)}</div>
  </div>`;
}

async function addTagFromTaxonomy() {
  const field = el.tagsPanel.querySelector('#taxonomyNewName');
  const name = field?.value.trim();
  if (!name) return;
  if ((state.tags || []).some(tag => taxonomyNameKey(tag.name) === taxonomyNameKey(name))) {
    toast('A tag with this name already exists.', true);
    return;
  }
  try {
    const data = await api('/api/save-tag', {method:'POST', body: JSON.stringify({name})});
    state.tags = data.tags || [];
    state.categories = data.categories || state.categories;
    state.taxonomySearch = '';
    renderTags();
    invalidateDerivedChecks(false);
    toast('Tag created.');
  } catch (err) { toast(err.message, true); }
}
async function editTagDialog(slug) {
  const tag = (state.tags || []).find(t => t.slug === slug);
  if (!tag) return;
  const data = await modalDialog({title:'Edit tag', fields:[
    {name:'name', label:'Name', value:tag.name || ''},
    {name:'slug', label:'Slug', value:tag.slug || ''},
    {name:'description', label:'Description', type:'textarea', value:tag.description || ''}
  ], okText:'Save'});
  if (!data) return;
  try {
    let movedLinks = null;
    await runTaxonomyAction(async () => {
      const res = await api('/api/save-tag', {method:'POST', body: JSON.stringify({original_slug: slug, original_name: tag.name, name:data.name, slug:data.slug, description:data.description})});  // the tag the dialog showed (AP-134)
      movedLinks = res.moved_links;
      state.tags = res.tags || [];
      state.categories = res.categories || state.categories;
      state.posts = res.posts || state.posts;
      takeServerMenus(res.site, res.trash);
    });
    renderTags(); renderPosts();
    invalidateDerivedChecks(false);
    toast('Tag saved.');
    offerMovedLinks(movedLinks).catch(() => {});
  } catch (err) { toast(err.message, true); }
}
async function deleteTagBySlug(slug) {
  try {
    if (!(await deleteTaxonomyKeys(true, [slug], 'Delete tag?'))) return;
    renderTags(); renderPosts(); renderTrash();
    invalidateDerivedChecks(false);
    toast('Tag deleted.');
  } catch (err) { toast(err.message, true); }
}
// The order chosen for the posts of a category and its description, as site.json keeps them.
function categorySortMode(name) {
  const table = (state.site && state.site.category_sort) || {};
  return table[categoryKey(name)] || 'newest';
}
function categoryDescription(name) {
  const table = (state.site && state.site.category_descriptions) || {};
  return table[categoryKey(name)] || '';
}
// Chosen per category: kept off the start page or out of the feed (JP-7).
function categoryHidden(name, place) {
  const table = (state.site && state.site[`category_hide_${place}`]) || {};
  return table[categoryKey(name)] === 'yes';
}
async function editCategoryDialog(name) {
  const cat = getCategories().find(c => categoryKey(c.name) === categoryKey(name));
  if (!cat) return;
  const data = await modalDialog({title:'Edit category', text:'A new name is changed in all affected posts. An existing category is not silently merged.', fields:[
    {name:'name', label:'Name', value:cat.name},
    {name:'description', label:'Description', type:'textarea', value:categoryDescription(cat.name), help:'Appears on the category page and in the overview of the categories.'},
    {name:'sort', label:'Order of the posts on the category page', type:'select', value:categorySortMode(cat.name), options:[{value:'newest', label:'Newest first'}, {value:'oldest', label:'Oldest first'}, {value:'title', label:'By title (A–Z)'}, {value:'manual', label:'Own order (position in the post)'}], help:'With “Own order”, every post gets its number under Taxonomy → Position in the category.'},
    {name:'show_home', label:'Show on the start page', type:'checkbox', value:!categoryHidden(cat.name, 'home'), help:'Off: the posts of this category stay off the start page; category page, archive, tags and search keep them.'},
    {name:'show_feed', label:'Show in the RSS feed', type:'checkbox', value:!categoryHidden(cat.name, 'feed')},
  ], okText:'Save'});
  if (!data || !data.name.trim()) return;
  try {
    let movedLinks = null;
    await runTaxonomyAction(async () => {
      const result = await api('/api/rename-category', {method:'POST', body:JSON.stringify({old_name:cat.name, new_name:data.name.trim(), sort:data.sort, description:data.description, hide_home:data.show_home ? 'no' : 'yes', hide_feed:data.show_feed ? 'no' : 'yes'})});
      movedLinks = result.moved_links;
      state.posts = result.posts || state.posts;
      state.categories = result.categories || state.categories;
      // Only the order is taken over: other settings may hold unsaved changes.
      if (result.site && state.site) { state.site.category_sort = result.site.category_sort || {}; state.site.category_descriptions = result.site.category_descriptions || {}; state.site.category_hide_home = result.site.category_hide_home || {}; state.site.category_hide_feed = result.site.category_hide_feed || {}; }
      takeServerMenus(result.site, result.trash);
    });
    renderTags(); renderPosts();
    invalidateDerivedChecks(false);
    toast('Category saved.');
    offerMovedLinks(movedLinks).catch(() => {});
  } catch (err) { toast(err.message, true); }
}
async function removeCategory(name) {
  const cat = getCategories().find(c => categoryKey(c.name) === categoryKey(name));
  if (!cat) return;
  try {
    if (!(await deleteTaxonomyKeys(false, [cat.name], 'Delete category?'))) return;
    renderTags(); renderPosts(); renderTrash();
    invalidateDerivedChecks(false);
    toast('Category deleted.');
  } catch (err) { toast(err.message, true); }
}

async function saveTagRow(row) { return editTagDialog(row.dataset.originalSlug); }
async function deleteTagRow(row) { return deleteTagBySlug(row.dataset.originalSlug); }
async function addTag() { return addTagFromTaxonomy(); }


function trashSortButton(key, label) {
  const active = state.trashSort.key === key;
  const arrow = active ? (state.trashSort.dir === 'asc' ? ' ↑' : ' ↓') : '';
  return `<button type="button" data-trash-sort="${key}" class="sort-button ${active ? 'active' : ''}">${label}${arrow}</button>`;
}

function securityFilterOptions(kind) {
  if (kind === 'exports') return [
    ['all', 'All exports'], ['project', 'Project'], ['posts', 'Beiträge'], ['pages', 'Seiten']
  ];
  if (kind === 'reports') return [
    ['all', 'All reports'], ['backup', 'Backup'], ['export', 'Export'], ['restore', 'Wiederherstellung'], ['import', 'Import'], ['check', 'Checks']
  ];
  return [['all', 'All backups'], ['backup', 'Backups']];
}
function securityFilterLabel(kind) {
  if (kind === 'exports') return 'Export type';
  if (kind === 'reports') return 'Report type';
  return 'Backup type';
}
function securityDateLabel(item) {
  return displayDateTimeLabel(item.created_at || item.modified || '') || '—';
}
function securityItemType(item, kind) {
  if (kind === 'reports') return item.report_group || item.report_kind || 'other';
  return item.archive_kind || (kind === 'backups' ? 'backup' : 'export');
}
function securityItemLabel(item, kind) {
  if (kind === 'reports') return item.report_label || item.report_kind || tr('Report');
  return item.archive_label || item.archive_kind || (kind === 'backups' ? 'Backup' : 'Export');
}
function securityCountsLine(item) {
  const rows = Array.isArray(item.counts_compact) ? item.counts_compact : [];
  if (!rows.length) return '';
  return rows.map(row => `${escapeHtml(row.label || row.key || '')}: <strong>${escapeHtml(row.value ?? '')}</strong>`).join(' · ');
}
function securitySearchText(item, kind) {
  const counts = item.counts || {};
  return [
    item.search_text || '', item.name || '', item.description || '', item.message || '', item.source || '',
    securityItemLabel(item, kind), securityItemType(item, kind), JSON.stringify(counts || {})
  ].join(' ').toLowerCase();
}
function filteredSecurityItems(items, kind) {
  const query = String(state.safetySearch?.[kind] || '').trim().toLowerCase();
  const filter = String(state.safetyFilter?.[kind] || 'all');
  return (items || []).filter(item => {
    const type = securityItemType(item, kind);
    const filterOk = filter === 'all' || type === filter || item.report_kind === filter || item.archive_kind === filter;
    if (!filterOk) return false;
    if (!query) return true;
    return securitySearchText(item, kind).includes(query);
  });
}
function securityControls(kind, total, filtered) {
  const options = securityFilterOptions(kind).map(([value, label]) => `<option value="${escapeHtml(value)}" ${(state.safetyFilter?.[kind] || 'all') === value ? 'selected' : ''}>${escapeHtml(label)}</option>`).join('');
  const placeholder = kind === 'reports' ? 'Search reports' : (kind === 'exports' ? 'Search exports' : 'Search backups');
  const countText = total === filtered ? entriesCountLabel(filtered) : trf('{shown} of {total} entries', {shown: filtered, total});
  return `<div class="security-tools">
    <label><span>Search</span><input type="search" data-safety-search="${kind}" placeholder="${placeholder}" value="${escapeHtml(state.safetySearch?.[kind] || '')}"></label>
    <label><span>${securityFilterLabel(kind)}</span><select data-safety-filter="${kind}">${options}</select></label>
    <small>${countText}</small>
  </div>`;
}
function securityList(items, emptyText, kind) {
  const all = items || [];
  const filtered = filteredSecurityItems(all, kind);
  const controls = securityControls(kind, all.length, filtered.length);
  if (!all.length) return `${controls}${emptyState('Nothing here yet', emptyText)}`;
  if (!filtered.length) return `${controls}${emptyState('No results', 'Adjust search or filter.')}`;
  const per = state.safetyPerPage || 8;
  const totalPages = Math.max(1, Math.ceil(filtered.length / per));
  const page = Math.min(Math.max(1, state.safetyPage[kind] || 1), totalPages);
  state.safetyPage[kind] = page;
  const start = (page - 1) * per;
  const slice = filtered.slice(start, start + per);
  const rows = slice.map(item => {
    const restore = kind === 'backups' ? `<button type="button" class="small-button danger" data-restore-known-backup="${escapeHtml(item.name || '')}">Restore</button>` : '';
    const detail = kind === 'reports' ? `<button type="button" class="small-button" data-report-detail="${escapeHtml(item.name || '')}">Details</button>` : '';
    const date = securityDateLabel(item);
    const counts = securityCountsLine(item);
    const message = kind === 'reports' && item.message ? `<small>${escapeHtml(item.message)}</small>` : '';
    const description = kind !== 'reports' && item.description ? `<small>${escapeHtml(item.description)}</small>` : '';
    return `<div class="security-file-row ${kind === 'reports' ? 'security-report-row' : ''}">
      <div class="security-file-main">
        <strong title="${escapeHtml(item.name || '')}">${escapeHtml(item.name || '')}</strong>
        <div class="security-meta"><mark>${escapeHtml(securityItemLabel(item, kind))}</mark><span>${escapeHtml(date)}</span>${item.display_size ? `<span>${escapeHtml(item.display_size)}</span>` : ''}</div>
        ${counts ? `<div class="security-counts">${counts}</div>` : ''}
        ${message || description}
      </div>
      <div class="security-row-actions">${detail}${restore}</div>
    </div>`;
  }).join('');
  const pager = totalPages > 1 ? `<div class="security-pager">
    <button type="button" data-security-page="${kind}" data-security-dir="-1" ${page <= 1 ? 'disabled' : ''}>Back</button>
    <span>${trf('Page {page} of {total} · {label}', {page, total: totalPages, label: entriesCountLabel(filtered.length)})}</span>
    <button type="button" data-security-page="${kind}" data-security-dir="1" ${page >= totalPages ? 'disabled' : ''}>Next</button>
  </div>` : `<p class="hint">${escapeHtml(entriesCountLabel(filtered.length))}</p>`;
  return `${controls}<div class="security-file-list">${rows}</div>${pager}`;
}
function reportCountDetails(counts, labels) {
  if (!counts || typeof counts !== 'object') return '';
  const rows = Object.entries(counts).filter(([, value]) => value !== '' && value !== null && value !== undefined).map(([key, value]) => `<div><dt>${escapeHtml(labels?.[key] || key.replaceAll('_', ' '))}</dt><dd>${escapeHtml(value)}</dd></div>`).join('');
  return rows ? `<dl class="report-count-grid">${rows}</dl>` : '';
}
function reportDetailLists(report) {
  const q = String(state.reportDetailSearch || '').toLowerCase().trim();
  const matches = values => !q || values.map(v => String(v || '').toLowerCase()).join(' ').includes(q);
  const skipped = Array.isArray(report.skipped_conflicts) ? report.skipped_conflicts : [];
  const renamed = Array.isArray(report.renamed_slugs) ? report.renamed_slugs : [];
  const unsupported = Array.isArray(report.unsupported_types_detail) ? report.unsupported_types_detail : [];
  const missingRefs = Array.isArray(report.missing_media_refs) ? report.missing_media_refs : [];
  const unmatchedMarkers = Array.isArray(report.unmatched_media_markers) ? report.unmatched_media_markers : [];
  const remainingMarkers = Array.isArray(report.remaining_media_markers) ? report.remaining_media_markers : [];
  const expectedPaths = Array.isArray(report.expected_media_paths) ? report.expected_media_paths : [];
  const mediaUsage = report.media_usage && typeof report.media_usage === 'object' ? report.media_usage : {};
  const usedMedia = Array.isArray(report.used_media) ? report.used_media : (Array.isArray(mediaUsage.used_media) ? mediaUsage.used_media : []);
  const unusedMedia = Array.isArray(report.unused_media) ? report.unused_media : (Array.isArray(mediaUsage.unused_media) ? mediaUsage.unused_media : []);
  const unusedMediaGroups = Array.isArray(report.unused_media_groups) ? report.unused_media_groups : (Array.isArray(mediaUsage.unused_media_groups) ? mediaUsage.unused_media_groups : []);
  const cleanupPreview = report.cleanup_preview && typeof report.cleanup_preview === 'object' ? report.cleanup_preview : (mediaUsage.cleanup_preview && typeof mediaUsage.cleanup_preview === 'object' ? mediaUsage.cleanup_preview : {});
  const cleanupCandidateGroups = Array.isArray(report.cleanup_candidate_groups) ? report.cleanup_candidate_groups : (Array.isArray(cleanupPreview.candidate_groups) ? cleanupPreview.candidate_groups : []);
  const cleanupReviewGroups = Array.isArray(report.cleanup_review_groups) ? report.cleanup_review_groups : (Array.isArray(cleanupPreview.review_groups) ? cleanupPreview.review_groups : []);
  const cleanupCandidates = Array.isArray(report.cleanup_candidate_media) ? report.cleanup_candidate_media : (Array.isArray(cleanupPreview.candidates) ? cleanupPreview.candidates : []);
  const cleanupReview = Array.isArray(report.cleanup_review_media) ? report.cleanup_review_media : (Array.isArray(cleanupPreview.review_required) ? cleanupPreview.review_required : []);
  const warnings = report.wordpress_warnings && typeof report.wordpress_warnings === 'object' ? report.wordpress_warnings : null;
  const warningRows = warnings ? Object.entries(warnings).filter(([, value]) => {
    if (value && typeof value === 'object') return Object.keys(value).length;
    return Number(value || 0) > 0;
  }) : [];
  const hasLists = skipped.length || renamed.length || unsupported.length || missingRefs.length || unmatchedMarkers.length || remainingMarkers.length || expectedPaths.length || usedMedia.length || unusedMedia.length || unusedMediaGroups.length || cleanupCandidateGroups.length || cleanupReviewGroups.length || cleanupCandidates.length || cleanupReview.length || warningRows.length;
  const copyExpectedButton = expectedPaths.length ? `<button type="button" class="small-button" data-copy-report-expected-media-paths>Copy expected list</button>` : '';
  const copyUnusedButton = unusedMedia.length ? `<button type="button" class="small-button" data-copy-report-unused-media>Copy unused media</button>` : '';
  const cleanupThumbnailRows = Array.isArray(report.cleanup_thumbnail_media) ? report.cleanup_thumbnail_media : (Array.isArray(cleanupPreview.thumbnail_candidates) ? cleanupPreview.thumbnail_candidates : []);
  const cleanupIntermediateRows = Array.isArray(report.cleanup_intermediate_media) ? report.cleanup_intermediate_media : (Array.isArray(cleanupPreview.intermediate_candidates) ? cleanupPreview.intermediate_candidates : []);
  const cleanupExport = report.cleanup_export && typeof report.cleanup_export === 'object' ? report.cleanup_export : (cleanupPreview.export && typeof cleanupPreview.export === 'object' ? cleanupPreview.export : {});
  const cleanupExportText = String(report.cleanup_export_text || cleanupPreview.export_text || cleanupExport.text || '').trim();
  const cleanupExportJsonText = String(report.cleanup_export_json_text || cleanupPreview.export_json_text || cleanupExport.json_text || '').trim();
  const copyCleanupButton = cleanupCandidates.length ? `<button type="button" class="small-button" data-copy-report-cleanup-candidates>Copy all candidates</button>` : '';
  const copyCleanupThumbButton = cleanupThumbnailRows.length ? `<button type="button" class="small-button" data-copy-report-cleanup-thumbnails>Copy thumbnails</button>` : '';
  const copyCleanupIntermediateButton = cleanupIntermediateRows.length ? `<button type="button" class="small-button" data-copy-report-cleanup-intermediate>Copy intermediate sizes</button>` : '';
  const copyCleanupExportTextButton = cleanupExportText ? `<button type="button" class="small-button" data-copy-report-cleanup-export-text>Copy cleanup text report</button>` : '';
  const copyCleanupExportJsonButton = cleanupExportJsonText ? `<button type="button" class="small-button" data-copy-report-cleanup-export-json>Copy cleanup JSON</button>` : '';
  const controls = hasLists ? `<div class="import-detail-tools report-detail-tools"><label>Search report <input data-report-detail-search value="${escapeHtml(state.reportDetailSearch || '')}" placeholder="Slug, file, image name, type, usage, cleanup …"></label>${copyExpectedButton}${copyUnusedButton}${copyCleanupButton}${copyCleanupThumbButton}${copyCleanupIntermediateButton}${copyCleanupExportTextButton}${copyCleanupExportJsonButton}</div>` : '';
  const list = (rows, title, render, searchValues) => {
    const filtered = rows.filter(row => matches(searchValues ? searchValues(row) : Object.values(row || {})));
    return rows.length ? `<details class="import-ignored" ${filtered.length && q ? 'open' : ''}><summary>${escapeHtml(tr(title))} (${filtered.length}/${rows.length})</summary>${filtered.length ? `<ul>${filtered.slice(0, 200).map(render).join('')}</ul>` : '<p class="hint">No results for this search.</p>'}${filtered.length > 200 ? '<p class="hint">The first 200 results are shown. The complete data is available in the raw data.</p>' : ''}</details>` : '';
  };
  const mediaGroupList = (groups, title = 'Unused media by WordPress size') => {
    const rendered = groups.map(group => {
      const items = Array.isArray(group.items) ? group.items : [];
      const filtered = items.filter(row => matches([group.label, group.key, group.hint, row.name, row.file, row.url, row.target_url, row.display_size, row.variant_label, row.variant_group, row.variant_hint, row.cleanup_recommendation, row.cleanup_hint]));
      if (q && !filtered.length && !matches([group.label, group.key, group.hint])) return '';
      const rows = q && filtered.length ? filtered : items;
      const listItems = rows.slice(0, 80).map(row => `<li><strong data-i18n-skip>${escapeHtml(row.name || row.file || '')}</strong><br><code data-i18n-skip>${escapeHtml(row.url || row.target_url || '')}</code><br><small>${escapeHtml([row.display_size, row.variant_label || group.label].filter(Boolean).join(' · '))}</small></li>`).join('');
      const count = Number(group.count || items.length || 0);
      const shown = q ? filtered.length : items.length;
      return `<details class="import-ignored" ${q ? 'open' : ''}><summary>${escapeHtml(tr(group.label || group.key || 'Mediengruppe'))} (${shown}/${count})</summary>${group.hint ? `<p class="hint">${escapeHtml(group.hint)}</p>` : ''}${listItems ? `<ul>${listItems}</ul>` : '<p class="hint">No results for this search.</p>'}${rows.length > 80 || group.limited ? '<p class="hint">Only the first results are shown. The complete data is available in the raw data and in the copy list.</p>' : ''}</details>`;
    }).filter(Boolean).join('');
    return groups.length ? `<details class="import-ignored" ${q ? 'open' : ''}><summary>${escapeHtml(tr(title))} (${groups.length})</summary>${rendered || '<p class="hint">No results for this search.</p>'}</details>` : '';
  };
  return controls + [
    list(skipped, 'Skipped conflicts', row => `<li><strong data-i18n-skip>${escapeHtml(row.title || row.slug || '')}</strong><br><code data-i18n-skip>${escapeHtml(row.slug || '')}</code> · ${escapeHtml(tr(row.item_label || row.item_kind || 'Content'))}<br><small>${escapeHtml(row.reason || '')}</small></li>`, row => [row.title, row.slug, row.file, row.item_label, row.reason]),
    list(renamed, 'Renamed slugs', row => `<li><strong data-i18n-skip>${escapeHtml(row.title || row.old_slug || '')}</strong><br><code data-i18n-skip>${escapeHtml(row.old_slug || '')}</code> → <code data-i18n-skip>${escapeHtml(row.new_slug || '')}</code> · ${escapeHtml(tr(row.method === 'manual' ? 'manuell' : 'automatisch'))}</li>`, row => [row.title, row.old_slug, row.new_slug, row.file, row.method]),
    list(unsupported, 'Types not imported', row => `<li><code data-i18n-skip>${escapeHtml(row.type || '')}</code> · ${Number(row.count || 0)}</li>`, row => [row.type, row.count]),
    list(missingRefs, 'Missing WordPress image files from the WXR', row => `<li><strong data-i18n-skip>${escapeHtml(row.title || row.slug || '')}</strong><br><code data-i18n-skip>${escapeHtml(row.expected_zip_path || row.upload_key || row.basename || '')}</code><br><small data-i18n-skip>${escapeHtml(row.ref || '')}</small></li>`, row => [row.title, row.slug, row.basename, row.upload_key, row.expected_zip_path, row.ref, row.file]),
    list(unmatchedMarkers, 'Image notes not replaced', row => `<li><strong data-i18n-skip>${escapeHtml(row.file || '')}</strong><br><code data-i18n-skip>${escapeHtml(row.expected_zip_path || row.label || '')}</code><br><small>${escapeHtml((row.candidates || []).join(', ') || row.hint || '')}</small></li>`, row => [row.file, row.label, row.expected_zip_path, ...(row.candidates || []), row.hint]),
    list(remainingMarkers, 'Image notes still present in the project', row => `<li><strong data-i18n-skip>${escapeHtml(row.file || '')}</strong><br><code data-i18n-skip>${escapeHtml(row.expected_zip_path || row.label || '')}</code><br><small>${escapeHtml((row.candidates || []).join(', ') || row.hint || '')}</small></li>`, row => [row.file, row.label, row.expected_zip_path, ...(row.candidates || []), row.hint]),
    list(usedMedia, 'Media report: used', row => `<li><strong data-i18n-skip>${escapeHtml(row.name || row.file || '')}</strong><br><code data-i18n-skip>${escapeHtml(row.url || row.target_url || '')}</code><br>${(row.used_by || []).length ? `<small data-i18n-skip>${escapeHtml(row.used_by.join(', '))}</small>` : `<small>${escapeHtml('verwendet')}</small>`}</li>`, row => [row.name, row.file, row.url, row.target_url, ...(row.used_by || []), row.kind]),
    mediaGroupList(unusedMediaGroups, 'Unused media by WordPress size'),
    cleanupPreview.message ? `<details class="import-ignored" open><summary>Cleanup preview</summary><p class="hint">${escapeHtml(cleanupPreview.message)}</p>${cleanupPreview.warning ? `<p class="hint"><strong>${escapeHtml(tr('Warum Originale nicht vorgeschlagen werden:'))}</strong> ${escapeHtml(cleanupPreview.warning)}</p>` : ''}<p><strong>${Number(cleanupPreview.candidate_count || cleanupCandidates.length || 0)}</strong> Kandidaten · <strong>${Number((cleanupPreview.candidate_counts_by_group || {}).thumbnail || cleanupThumbnailRows.length || 0)}</strong> Thumbnails · <strong>${Number((cleanupPreview.candidate_counts_by_group || {}).intermediate || cleanupIntermediateRows.length || 0)}</strong> Zwischengrößen · <strong>${Number(cleanupPreview.review_count || cleanupReview.length || 0)}</strong> manuell zu prüfen · keine automatische Löschung.</p>${cleanupExportText || cleanupExportJsonText ? `<p class="hint"><strong>${escapeHtml(tr('Exportierbare Vorbereitung:'))}</strong> Textbericht und JSON sind reine Prüflisten mit Warnhinweisen. Sie enthalten keine Löschaktion.</p>` : ''}</details>` : '',
    mediaGroupList(cleanupCandidateGroups, 'Cleanup preview: candidates'),
    mediaGroupList(cleanupReviewGroups, 'Cleanup preview: manual review'),
    list(unusedMedia, 'Media report: unused — full list', row => `<li><strong data-i18n-skip>${escapeHtml(row.name || row.file || '')}</strong><br><code data-i18n-skip>${escapeHtml(row.url || row.target_url || '')}</code><br><small>${escapeHtml([row.display_size, row.variant_label || row.kind || 'unbenutzt'].filter(Boolean).join(' · '))}</small></li>`, row => [row.name, row.file, row.url, row.target_url, row.display_size, row.kind, row.variant_group, row.variant_label, row.variant_hint, 'unbenutzt']),
    list(expectedPaths.map(path => ({path})), 'Copyable list of detected media paths', row => `<li><code data-i18n-skip>${escapeHtml(row.path || '')}</code></li>`, row => [row.path]),
    warningRows.length ? `<details class="import-ignored"><summary>${escapeHtml(tr('WordPress-Sonderfälle'))} (${warningRows.length})</summary><ul>${warningRows.map(([key, value]) => `<li><code>${escapeHtml(key.replaceAll('_', ' '))}</code>: ${escapeHtml(typeof value === 'object' ? JSON.stringify(value) : String(value))}</li>`).join('')}</ul></details>` : '',
  ].join('');
}

function renderReportDetailBox() {
  const detail = state.reportDetail;
  if (!detail || !detail.meta) return '';
  const meta = detail.meta || {};
  const report = detail.report || {};
  const rawFull = JSON.stringify(report, null, 2);
  const rawLimit = 500000;
  const rawLimited = rawFull.length > rawLimit;
  const rawNote = uiLanguage() === 'en'
    ? `… Raw data truncated (${rawFull.length.toLocaleString()} characters). The complete JSON file remains in the project folder.`
    : `… Rohdaten gekürzt (${rawFull.length.toLocaleString()} Zeichen). Die vollständige JSON-Datei bleibt im Projektordner erhalten.`;
  const raw = rawLimited ? `${rawFull.slice(0, rawLimit)}

${rawNote}` : rawFull;
  const notes = Array.isArray(report.migration_notes) && report.migration_notes.length ? `<details class="import-ignored" open><summary>Migration notes</summary><ul>${report.migration_notes.map(note => `<li>${escapeHtml(note)}</li>`).join('')}</ul></details>` : '';
  const checkSections = Array.isArray(report.sections) && report.sections.length ? `<details class="project-check-section" open><summary>Check sections</summary>${report.sections.map(section => `<details class="project-check-section" ${section.status !== 'ok' ? 'open' : ''}><summary><span class="project-check-dot project-check-${escapeHtml(section.status || 'ok')}"></span>${escapeHtml(section.title || 'Prüfung')} <small>${escapeHtml(checkLevelLabel(section.status || 'ok'))}</small></summary>${renderCheckItems(section.items || [])}</details>`).join('')}</details>` : '';
  return `<div class="report-detail-box" tabindex="-1">
    <div class="report-detail-head">
      <div><h4>Report details</h4><p class="hint">${escapeHtml(meta.name || '')}</p></div>
      <button type="button" class="small-button" data-report-close>Close</button>
    </div>
    <dl class="report-detail-dl">
      <dt>Type</dt><dd>${escapeHtml(meta.report_label || meta.report_kind || tr('Report'))}</dd>
      <dt>Time</dt><dd>${escapeHtml(securityDateLabel(meta))}</dd>
      <dt>Source/file</dt><dd>${escapeHtml(report.source || report.file || '—')}</dd>
      <dt>Sicherheitsbackup</dt><dd>${escapeHtml(report.safety_backup || report.backup_before_import || '—')}</dd>
      <dt>Message</dt><dd>${escapeHtml(report.message || report.description || '—')}</dd>
    </dl>
    ${reportCountDetails(report.counts, detail.count_labels)}
    ${reportDetailLists(report)}
    ${notes}
    ${checkSections}
    <details class="report-raw"><summary>Show raw data</summary><pre>${escapeHtml(raw)}</pre></details>
  </div>`;
}

function checkLevelLabel(level) {
  if (level === 'error') return 'Errors';
  if (level === 'warning') return 'Note';
  if (level === 'ok') return 'OK';
  return level || 'Info';
}
function renderCheckItems(items) {
  const rows = (items || []).slice(0, 80).map(item => `<li class="project-check-item project-check-${escapeHtml(item.level || 'info')}">
    <strong>${escapeHtml(checkLevelLabel(item.level || 'info'))}</strong>
    <span>${escapeHtml(item.text || '')}</span>
    ${item.where ? `<code>${escapeHtml(item.where)}</code>` : ''}
    ${Array.isArray(item.details) && item.details.length ? `<details class="project-check-details"><summary>Show list</summary><ul>${item.details.map(row => `<li><code data-i18n-skip>${escapeHtml(row)}</code></li>`).join('')}</ul></details>` : ''}
  </li>`).join('');
  if (!rows) return '<p class="hint">No entries.</p>';
  const more = (items || []).length > 80 ? `<p class="hint">${items.length === 81 ? trf('1 more entry hidden.') : trf('{n} more entries hidden.', {n: items.length - 80})}</p>` : '';
  return `<ul class="project-check-list">${rows}</ul>${more}`;
}
function renderProjectCheckBox() {
  const check = state.projectCheck;
  if (!check) {
    return `<div class="project-check-box project-check-empty">
      <p class="hint">The publish check builds the website and then checks the finished output in <code>public/</code>: required files, posts/pages, archive, tags/categories, missing media and external assets.</p>
    </div>`;
  }
  const counts = check.counts || {};
  const status = check.status || (check.ok ? 'ready' : 'error');
  const statusText = status === 'ready' ? 'Ready' : (status === 'warnings' ? 'Ready with warnings' : 'Not ready');
  const metricValue = value => {
    if (value === '' || value === null || value === undefined || Number.isNaN(value)) return 0;
    return value;
  };
  const metrics = [
    ['Public posts', counts.posts_public],
    ['Public pages', counts.pages_public],
    ['Post drafts', counts.posts_draft],
    ['Page drafts', counts.pages_draft],
    ['Scheduled posts', counts.posts_scheduled],
    ['Needs review', counts.needs_review],
    ['Files in public/', counts.public_files],
    ['HTML files', counts.html_files],
    ['Errors', counts.errors],
    ['Warnings', counts.warnings],
    ['Open import media', counts.open_import_media_notes],
    ['External assets', counts.external_assets],
    ['External links', counts.external_links],
    ['Missing local files', counts.missing_local_assets]
  ].map(([label, value]) => `<div><span>${escapeHtml(label)}</span><strong>${escapeHtml(metricValue(value))}</strong></div>`).join('');
  const sections = (check.sections || []).map(section => `<details class="project-check-section" ${section.status !== 'ok' ? 'open' : ''}>
    <summary><span class="project-check-dot project-check-${escapeHtml(section.status || 'ok')}"></span>${escapeHtml(section.title || 'Prüfung')} <small>${escapeHtml(checkLevelLabel(section.status || 'ok'))}</small></summary>
    ${renderCheckItems(section.items || [])}
  </details>`).join('');
  const reportButton = check.report_name ? `<button type="button" class="small-button" data-report-detail="${escapeHtml(check.report_name)}">Open report</button>` : '';
  const reportError = check.report_error ? `<p class="hint warning-text">${escapeHtml(check.report_error)}</p>` : '';
  const checkedAt = check.checked_at ? `<small class="project-check-time">${escapeHtml(trf('Checked at {date}', {date: displayDateTimeLabel(check.checked_at)}))}</small>` : '';
  return `<div class="project-check-box project-check-status-${escapeHtml(status)}">
    <div class="project-check-head">
      <div><strong>${escapeHtml(statusText)}</strong><p>${escapeHtml(check.message || '')}</p>${checkedAt}</div>
      <span>${check.autarky?.ok ? 'lokal/autark' : 'check external sources'}</span>
    </div>
    ${reportButton ? `<div class="stability-report-link">${reportButton}</div>` : ''}
    ${reportError}
    <div class="project-check-metrics">${metrics}</div>
    ${sections || ''}
  </div>`;
}
async function runProjectCheck() {
  // It builds the website, as "Build website" does: what is unsaved is saved first, and it checks what is built (W107-01).
  try { await saveSettlingMovedLinks(); } catch (err) { return null; }
  return runOperationProgress({title:'Publish check is running', message:'Building and checking the website …', detail:'Werkstatt is checking required files, media, links and external resources.'}, async update => {
    const data = await api('/api/project-check', {method:'POST', body: JSON.stringify({})});
    update({message:'Preparing the check result …', detail:'Updating the report and metrics in the backup view.'});
    state.projectCheck = data.check || null;
    if (data.safety) state.safety = data.safety;
    renderSafety();
    await followDueScheduledPosts();
    if (state.projectCheck?.ok && state.projectCheck?.status !== 'warnings') toast('Publish check complete: public/ is ready.');
    else if (state.projectCheck?.ok) toast('Publish check complete: public/ is ready, check the notes.');
    else toast('Publish check complete: please check the errors.', true);
  });
}
function stabilityLevelLabel(level) {
  if (level === 'ready' || level === 'ok') return 'Ready';
  if (level === 'warnings' || level === 'warning') return 'Warnings';
  if (level === 'error') return 'Errors';
  return level || 'Info';
}
function renderStabilityMiniList(items, emptyText) {
  const rows = (items || []).slice(0, 8).map(item => `<li><strong>${escapeHtml(item.title || item.level || '')}</strong>${item.text ? `<span>${escapeHtml(item.text)}</span>` : ''}${item.where ? `<code>${escapeHtml(item.where)}</code>` : ''}</li>`).join('');
  return rows ? `<ul class="stability-mini-list">${rows}</ul>` : `<p class="hint">${escapeHtml(emptyText || 'No entries.')}</p>`;
}
function renderStabilityCheckBox() {
  const check = state.stabilityCheck;
  if (!check) {
    return `<div class="stability-box stability-empty">
      <p>No stability report in this run yet. The check builds the website and verifies structure and self-sufficiency.</p>
    </div>`;
  }
  const status = check.status || (check.ok ? 'ready' : 'error');
  const counts = check.counts || {};
  const metrics = [
    ['Errors', counts.errors || 0], ['Warnings', counts.warnings || 0], ['OK', counts.ok || 0],
    ['Backups', counts.backups || 0], ['Exports', counts.exports || 0], ['Reports', counts.reports || 0]
  ].map(([label, value]) => `<div><strong>${escapeHtml(value)}</strong><span>${escapeHtml(label)}</span></div>`).join('');
  const errors = (check.items?.errors || []);
  const warnings = (check.items?.warnings || []);
  const important = errors.length ? errors : warnings;
  const reportButton = check.report_name ? `<button type="button" class="small-button" data-report-detail="${escapeHtml(check.report_name)}">Open report</button>` : '';
  return `<div class="stability-box stability-status-${escapeHtml(status)}">
    <div class="stability-head">
      <div><strong>${escapeHtml(stabilityLevelLabel(status))}</strong><p>${escapeHtml(check.message || '')}</p></div>
      <span>${escapeHtml(check.version || state.version || '')}</span>
    </div>
    ${reportButton ? `<div class="stability-report-link">${reportButton}</div>` : ''}
    <div class="project-check-metrics stability-metrics">${metrics}</div>
    <div class="import-safety-note ok"><strong>Data-loss protection:</strong> ${escapeHtml(trf('Slugs are checked project-wide across posts and pages. Reported conflicts: {count}', {count: String(check.counts?.slug_conflicts || 0)}))}</div>
    ${important.length ? `<details class="stability-section" open><summary>Important notes</summary>${renderStabilityMiniList(important, 'No notes.')}</details>` : ''}
  </div>`;
}
async function runStabilityCheck() {
  // Unsaved settings are saved first, as for the publish check (W107-01).
  try { await saveSettlingMovedLinks(); } catch (err) { return null; }
  return runOperationProgress({title:'Creating stability report', message:'Checking the build, structure and local output …', detail:'Also evaluating runtime traces and reports.'}, async update => {
    const data = await api('/api/stability-check', {method:'POST', body: JSON.stringify({})});
    update({message:'Applying the stability report …', detail:'Updating metrics and notes.'});
    state.stabilityCheck = data.stability || null;
    if (data.safety) state.safety = data.safety;
    renderSafety();
    await followDueScheduledPosts();
    if (state.stabilityCheck?.ok && state.stabilityCheck?.status !== 'warnings') toast('Stability report complete: no errors found.');
    else if (state.stabilityCheck?.ok) toast('Stability report complete: check the notes.');
    else toast('Stability report complete: check the errors.', true);
  });
}


function renderFullRunBox() {
  const check = state.fullRunCheck;
  if (!check) {
    return `<div class="project-check-box project-check-empty">
      <p class="hint">The full run builds the website, performs the publish and stability checks, then creates a fresh backup and project export.</p>
    </div>`;
  }
  const counts = check.counts || {};
  const status = check.status || (check.ok ? 'ready' : 'error');
  const statusText = status === 'ready' ? 'Ready' : (status === 'warnings' ? 'With notes' : 'Check errors');
  const metrics = [
    ['Errors', counts.errors || 0], ['Warnings', counts.warnings || 0], ['Schritte', counts.steps || 0],
    ['Backups', counts.backups || 0], ['Exports', counts.exports || 0], ['Reports', counts.reports || 0]
  ].map(([label, value]) => `<div><strong>${escapeHtml(value)}</strong><span>${escapeHtml(label)}</span></div>`).join('');
  const sections = (check.sections || []).map(section => `<details class="project-check-section" ${section.status !== 'ok' ? 'open' : ''}>
    <summary><span class="project-check-dot project-check-${escapeHtml(section.status || 'ok')}"></span>${escapeHtml(section.title || 'Prüfung')} <small>${escapeHtml(checkLevelLabel(section.status || 'ok'))}</small></summary>
    ${renderCheckItems(section.items || [])}
  </details>`).join('');
  const reportButton = check.report_name ? `<button type="button" class="small-button" data-report-detail="${escapeHtml(check.report_name)}">Open report</button>` : '';
  return `<div class="project-check-box project-check-status-${escapeHtml(status)}">
    <div class="project-check-head">
      <div><strong>${escapeHtml(statusText)}</strong><p>${escapeHtml(check.message || '')}</p></div>
      <span>${escapeHtml(check.version || state.version || '')}</span>
    </div>
    ${reportButton ? `<div class="stability-report-link">${reportButton}</div>` : ''}
    <div class="project-check-metrics">${metrics}</div>
    ${sections || ''}
  </div>`;
}
async function runFullRunCheck() {
  // Unsaved settings are saved first, as for the publish check (W107-01).
  try { await saveSettlingMovedLinks(); } catch (err) { return null; }
  return runOperationProgress({title:'Running the full run', message:'Running the complete local check …', detail:'Build, publish check, stability, backup and project export are run in sequence.'}, async update => {
    const data = await api('/api/full-run-check', {method:'POST', body: JSON.stringify({})});
    update({message:'Preparing the result …', detail:'Adding reports, backup and export to the overview.'});
    state.fullRunCheck = data.full_run || null;
    if (data.safety) state.safety = data.safety;
    renderSafety();
    await followDueScheduledPosts();
    if (state.fullRunCheck?.ok && state.fullRunCheck?.status !== 'warnings') toast('Full run finished: backup and export created.');
    else if (state.fullRunCheck?.ok) toast('Full run complete: check the notes.');
    else toast('Full run complete: check the errors.', true);
  });
}


function foreignImportMediaTotal(previewOrResult) {
  const s = previewOrResult?.summary || previewOrResult?.counts || {};
  // The images the entries name. Attachments are files of the old media library,
  // whether an entry uses them or not; adding them counted one image twice (HB-16).
  return Number(s.external_media || 0) + Number(s.missing_media || 0);
}
function foreignImportAffectedItems(previewOrResult) {
  return Number((previewOrResult?.summary || previewOrResult?.counts || {}).media_affected_items || 0);
}
function foreignImportReadinessBox(previewOrResult, phase = 'preview') {
  const kind = previewOrResult?.kind || previewOrResult?.import_kind || previewOrResult?.source_format || '';
  if (!(kind === 'wordpress' || kind === 'ghost')) return '';
  const total = foreignImportMediaTotal(previewOrResult);
  const affected = foreignImportAffectedItems(previewOrResult);
  const label = kind === 'ghost' ? 'Ghost' : 'WordPress';
  const references = total === 1 ? trf('1 image/media reference') : trf('{n} image/media references', {n: total});
  const headline = total > 0 ? trf('{label}: rework needed for images', {label}) : trf('{label}: content only', {label});
  const text = total > 0
    ? (affected
        ? trf('{entries} with image references; {references} not imported as files. Visitors do not see public placeholders for missing images.', {entries: entriesCountLabel(affected), references})
        : trf('Some entries contain image references; {references} not imported as files. Visitors do not see public placeholders for missing images.', {references}))
    : trf('{label} imports migrate content only. Images, downloads, themes and system functions are not imported.', {label});
  return `<div class="import-readiness-warning ${total > 0 ? 'has-missing-media' : 'content-only'} compact" role="status">
    <strong>${escapeHtml(headline)}</strong>
    <p>${escapeHtml(text)}</p>
  </div>`;
}

function renderImport() {
  const panel = el.importPanel;
  if (!panel) return;
  const hasImportPreview = Boolean(state.importPreview || state.importResult || state.importProgress);
  panel.innerHTML = `<section class="import-workspace simple-import-workspace">
    <div class="workspace-head">
      <div><strong>Import &amp; migration</strong><span>Import content and review it in batches afterwards</span></div>
      <div class="workspace-actions">${hasImportPreview ? '<button id="discardImportTopBtn" type="button">Discard preview</button>' : ''}</div>
    </div>
    <input id="importFileInput" type="file" accept=".zip,.xml,.wxr,.json,application/zip,application/xml,text/xml,application/json" hidden>
    <div class="import-step-grid">
      <section class="import-step-card">
        <small>1</small>
        <strong>Werkstatt export</strong>
        <p>For backups or exports from Werkstatt. Media can be restored because the format and folder structure are known.</p>
        <div class="export-actions">
          <button data-import-kind="project" data-import-accept=".zip,application/zip" type="button">Choose project</button>
          <button data-import-kind="posts" data-import-accept=".zip,application/zip" type="button">Choose posts</button>
          <button data-import-kind="pages" data-import-accept=".zip,application/zip" type="button">Choose pages</button>
        </div>
      </section>
      <section class="import-step-card import-step-card-warning">
        <small>2</small>
        <strong>Migrate from WordPress or Ghost</strong>
        <p><strong>Content-only:</strong> Posts, pages, categories, tags and readable text. Images and downloads are not imported.</p>
        <p>Imported content remains drafts for review. Missing image locations are visible only in Werkstatt, not publicly.</p>
        <p><strong>Please check:</strong> Review the imported drafts before you publish them.</p>
        <div class="export-actions">
          <button data-import-kind="wordpress" data-import-accept=".xml,.wxr,.zip,application/xml,text/xml,application/zip" type="button">Choose WordPress export</button>
          <button data-import-kind="ghost" data-import-accept=".json,.zip,application/json,application/zip" type="button">Choose Ghost export</button>
        </div>
      </section>
      <section class="import-step-card">
        <small>3</small>
        <strong>Markdown ZIP</strong>
        <p>For prepared Markdown files. Media files are not copied automatically.</p>
        <div class="export-actions">
          <button data-import-kind="markdown_posts" data-import-accept=".zip,application/zip" type="button">Import as posts</button>
          <button data-import-kind="markdown_pages" data-import-accept=".zip,application/zip" type="button">Import as pages</button>
        </div>
      </section>
    </div>
    <div class="import-aftercare-note">
      <strong>WordPress and Ghost imports arrive as drafts. Markdown files and Werkstatt exports keep the status they bring along.</strong>
      <p>Use the “Needs review” or “With missing imported media” filter in Posts/Pages. There you can select several entries and publish them, set them as drafts or move them to the trash in one batch.</p>
    </div>
    <div id="importPreviewBox" class="import-preview-box"></div>
  </section>`;
  bindImportControls(panel);
  keepFolds(panel, 'importFolds', `${state.importPreview?.token || ''}|${state.importResult ? 'result' : ''}|${state.importDetailFilter}|${state.importDetailSearch || ''}`);
}


// A list a person opened or closed stays so while paging and redrawing; a new
// preview, filter or search starts again from the defaults (HB-39). Pop-up
// action menus are no lists and keep closing on their own.
function foldKey(node) { return `${node.className}|${(node.querySelector(':scope > summary')?.textContent || '').replace(/\s*\([\d\s/]+\)\s*$/, '').trim()}`; }
function keepFolds(host, store, context) {
  if (!host) return;
  if (!state[store] || state[store].context !== context) state[store] = {context, open: {}};
  host.querySelectorAll('details:not(.action-menu)').forEach(node => { const key = foldKey(node); if (key in state[store].open) node.open = state[store].open[key]; });
  if (host.dataset.foldsKept) return;
  host.dataset.foldsKept = store;
  host.addEventListener('toggle', ev => { const node = ev.target; if (node?.tagName === 'DETAILS' && !node.classList.contains('action-menu') && state[store]) state[store].open[foldKey(node)] = node.open; }, true);
}
function rerenderImportArea() {
  if (state.currentPanel === 'import') renderImport();
}

// Backups, exports and reports are listed on the safety page and summarized on
// the import page; after they change, whichever of the two is open is redrawn.
function rerenderSafetyAreas() {
  if (state.currentPanel === 'safety') renderSafety();
  rerenderImportArea();
}

function bindImportControls(panel) {
  const previewBox = panel.querySelector('#importPreviewBox');
  if (previewBox) previewBox.innerHTML = renderImportPreviewBox();
  panel.querySelectorAll('[data-import-kind]').forEach(btn => btn.addEventListener('click', () => {
    state.importKind = btn.dataset.importKind || 'posts';
    const input = panel.querySelector('#importFileInput');
    if (input && btn.dataset.importAccept) input.setAttribute('accept', btn.dataset.importAccept);
    input?.click();
  }));
  panel.querySelector('#importFileInput')?.addEventListener('change', ev => previewImportFile(ev.target.files?.[0], state.importKind, ev.target));
  panel.querySelector('[data-import-cancel-job]')?.addEventListener('click', ev => cancelImportJob(ev.currentTarget.dataset.importCancelJob || ''));
  panel.querySelector('[data-import-item-search]')?.addEventListener('input', ev => {
    const cursor = ev.target.selectionStart || 0;
    state.importDetailSearch = ev.target.value || '';
    state.importDetailPage.items = 1; state.importDetailPage.media = 1; state.importDetailPage.ignored = 1; state.importDetailPage.ignoredTypes = 1; state.importDetailPage.missingMedia = 1;
    rerenderImportArea();
    const host = state.currentPanel === 'import' ? el.importPanel : el.safetyPanel;
    const next = host?.querySelector('[data-import-item-search]');
    if (next) { next.focus(); try { next.setSelectionRange(cursor, cursor); } catch (_) {} }
  });
  panel.querySelector('[data-import-item-filter]')?.addEventListener('change', ev => {
    state.importDetailFilter = ev.target.value || 'all';
    state.importDetailPage.items = 1; state.importDetailPage.media = 1; state.importDetailPage.ignored = 1; state.importDetailPage.ignoredTypes = 1; state.importDetailPage.missingMedia = 1;
    rerenderImportArea();
  });
  panel.querySelector('[data-copy-expected-media-paths]')?.addEventListener('click', async () => {
    const text = (state.importPreview?.expected_media_paths_text || (state.importPreview?.expected_media_paths || []).join('\n') || state.importPreview?.attachment_expected_media_paths_text || (state.importPreview?.attachment_expected_media_paths || []).join('\n') || '').trim();
    if (!text) return toast('No expected-path list available.');
    try { await navigator.clipboard.writeText(text); toast('Expected-path list copied.'); } catch { toast(text); }
  });
  panel.querySelector('#applyImportBtn')?.addEventListener('click', ev => withButtonBusy(ev.currentTarget, 'Import running …', applyCurrentImport));
  panel.querySelectorAll('[data-import-open-review]').forEach(btn => btn.addEventListener('click', () => {
    const type = btn.dataset.importOpenReview || 'posts';
    state.overviewStatus[type] = 'needs_review';
    state.overviewSearch[type] = '';
    state.overviewPage[type] = 1;
    switchPanel(type);
  }));
  panel.querySelectorAll('[data-import-open-list]').forEach(btn => btn.addEventListener('click', () => {
    const type = btn.dataset.importOpenList || 'posts';
    state.overviewStatus[type] = 'all';
    state.overviewSearch[type] = '';
    state.overviewPage[type] = 1;
    switchPanel(type);
  }));
  panel.querySelector('#importConflictStrategy')?.addEventListener('change', ev => {
    state.importConflictStrategy = ev.target.value || 'skip';
    rerenderImportArea();
  });
  panel.querySelectorAll('[data-import-manual-file]').forEach(input => input.addEventListener('input', ev => {
    const file = ev.target.dataset.importManualFile || '';
    state.importConflictManual[file] = ev.target.value || '';
    updateManualImportValidation();
  }));
  panel.querySelectorAll('[data-import-project-option]').forEach(input => input.addEventListener('change', ev => {
    const key = ev.target.dataset.importProjectOption || '';
    if (!setImportProjectOption(key, ev.target.checked)) return;
    rerenderImportArea();
    document.querySelector(`[data-import-project-option="${key}"]`)?.focus();
  }));
  panel.querySelector('[data-import-fill-suggestions]')?.addEventListener('click', () => {
    (state.importPreview?.conflicts || []).forEach(row => {
      if (row.file) state.importConflictManual[row.file] = row.suggested_slug || slugFromTitle(row.title || row.slug || row.file);
    });
    state.importConflictStrategy = 'manual';
    rerenderImportArea();
  });
  const discard = async () => {
    const token = state.importPreview?.token || '';
    state.importPreview = null;
    state.importConflictManual = {};
    state.importDetailPage = {items: 1, media: 1, ignored: 1, ignoredTypes: 1, missingMedia: 1};
    state.importDetailSearch = '';
    state.importDetailFilter = 'all';
    state.importConflictStrategy = 'skip';
    resetImportProjectOptions();
    rerenderImportArea();
    if (token) {
      try { await api('/api/import-discard', {method:'POST', body: JSON.stringify({token})}); }
      catch (err) { console.warn(err); }
    }
  };
  panel.querySelector('#discardImportBtn')?.addEventListener('click', discard);
  panel.querySelector('#discardImportTopBtn')?.addEventListener('click', discard);
  panel.querySelectorAll('[data-import-conflict-dir]').forEach(btn => btn.addEventListener('click', () => {
    state.importConflictPage = Math.max(1, (state.importConflictPage || 1) + Number(btn.dataset.importConflictDir || 0));
    rerenderImportArea();
  }));
  panel.querySelectorAll('[data-import-detail-dir]').forEach(btn => btn.addEventListener('click', () => {
    const key = btn.dataset.importDetailKey || '';
    if (!state.importDetailPage) state.importDetailPage = {items: 1, media: 1, ignored: 1, ignoredTypes: 1, missingMedia: 1};
    state.importDetailPage[key] = Math.max(1, (state.importDetailPage[key] || 1) + Number(btn.dataset.importDetailDir || 0));
    rerenderImportArea();
  }));
}

function renderSafety() {
  const panel = el.safetyPanel;
  if (!panel) return;
  const safety = state.safety || {backups: [], exports: [], reports: []};
  panel.innerHTML = `<section class="safety-workspace">
    <div class="workspace-head">
      <div><strong>Safety</strong><span>Manage backups, exports and restores clearly</span></div>
      <div class="workspace-actions"><button id="safetyRefresh" type="button">Refresh</button></div>
    </div>

    <div class="safety-grid">
      <section class="safety-section">
        <h3>Create backup</h3>
        <p>Creates a safety copy of your current project. It includes content, pages, media, settings, menus, widgets, categories, tags, trash and custom CSS. It excludes <code>public/</code>, earlier backups, exports and program files.</p>
        <p class="hint">Werkstatt never deletes backups automatically. All backups stay in the <code>backups/</code> folder until you remove them yourself.</p>
        <button id="createBackupBtn" type="button">Create backup</button>
      </section>

      <section class="safety-section">
        <h3>Export</h3>
        <p>Exports are intended for transfer or archiving. They overwrite nothing and are stored in the <code>exports/</code>  folder.</p>
        <div class="export-actions">
          <button data-export-kind="project" type="button">Export project</button>
          <button data-export-kind="posts" type="button">Export posts only</button>
          <button data-export-kind="pages" type="button">Export pages only</button>
        </div>
        <p class="hint">Post and page exports contain the corresponding Markdown files and used media. Werkstatt shows conflicts before importing and restores included media locally.</p>
      </section>

      <section class="safety-section project-check-card">
        <h3>Publish check</h3>
        <p>Checks whether the website builds, whether <code>public/</code> is ready to upload, whether media are missing and whether external scripts, fonts, CDNs or media sources are present.</p>
        <div class="export-actions">
          <button id="projectCheckBtn" type="button">Check project</button>
          <button id="openPublicBtn" type="button">Open public/</button>
        </div>
        ${renderProjectCheckBox()}
      </section>


      <details class="safety-advanced"${(state.safetyAdvancedOpen || state.stabilityCheck || state.fullRunCheck) ? ' open' : ''}>
        <summary>Advanced checks</summary>
        <p class="hint">These tools are intended for Werkstatt development. For normal use, the publish check above is sufficient.</p>
        <div class="safety-advanced-grid">
          <section class="safety-section project-check-card stability-card">
            <h3>Stability report</h3>
            <p>Checks structure, build, self-sufficiency, runtime traces and reports.</p>
            <div class="export-actions">
              <button id="stabilityCheckBtn" type="button">Check stability</button>
            </div>
            ${renderStabilityCheckBox()}
          </section>

          <section class="safety-section project-check-card full-run-card">
            <h3>Full run</h3>
            <p>Runs the build, publish check and stability report, then creates a fresh backup and project export.</p>
            <div class="export-actions">
              <button id="fullRunBtn" type="button">Start full run</button>
            </div>
            ${renderFullRunBox()}
          </section>
        </div>
      </details>


      <section class="safety-section danger-zone">
        <h3>Restore backup</h3>
        <p>You can choose a ZIP file or restore an existing backup directly from the list below. Werkstatt automatically creates a safety backup of the current state before every restore.</p>
        <input id="restoreBackupInput" type="file" accept=".zip,application/zip" hidden>
        <button id="restoreBackupBtn" type="button" class="danger">Choose backup file</button>
      </section>

      <section class="safety-section">
        <h3>Open folders</h3>
        <p>Backups and exports stay locally in your Werkstatt folder. You can copy, archive or back them up externally.</p>
        <div class="export-actions">
          <button id="openBackupsBtn" type="button">Open backups</button>
          <button id="openExportsBtn" type="button">Open exports</button>
        </div>
      </section>
    </div>

    <section class="safety-section safety-wide">
      <h3>Backups</h3>
      <p class="hint">All backups found. You can search them; “Restore” replaces current project content only after confirmation.</p>
      ${securityList(safety.backups || [], 'No backups yet.', 'backups')}
    </section>

    <section class="safety-section safety-wide">
      <h3>Exports</h3>
      <p class="hint">All project, post and page exports. Exports are archive files and do not change your project.</p>
      ${securityList(safety.exports || [], 'No exports yet.', 'exports')}
    </section>

    <section class="safety-section safety-wide">
      <h3>Reports</h3>
      <p class="hint">Reports for backups, exports, restores and imports. Filters and details are especially useful for larger migrations.</p>
      ${renderReportDetailBox()}
      ${securityList(safety.reports || [], 'No reports yet.', 'reports')}
    </section>
  </section>`;

  panel.querySelector('#safetyRefresh')?.addEventListener('click', ev => withButtonBusy(ev.currentTarget, 'Updating …', refreshSafety));
  panel.querySelector('.safety-advanced')?.addEventListener('toggle', ev => { state.safetyAdvancedOpen = ev.currentTarget.open; });
  panel.querySelector('#projectCheckBtn')?.addEventListener('click', ev => withButtonBusy(ev.currentTarget, 'Checking project …', runProjectCheck));
  panel.querySelector('#stabilityCheckBtn')?.addEventListener('click', ev => withButtonBusy(ev.currentTarget, 'Checking stability …', runStabilityCheck));
  panel.querySelector('#fullRunBtn')?.addEventListener('click', ev => withButtonBusy(ev.currentTarget, 'Running full run …', runFullRunCheck));
  panel.querySelector('#openPublicBtn')?.addEventListener('click', ev => withButtonBusy(ev.currentTarget, 'Opening public/ …', () => api('/api/open-public', {method:'POST'}).then(() => toast('public/ opened.'))));
  panel.querySelector('#createBackupBtn')?.addEventListener('click', ev => withButtonBusy(ev.currentTarget, 'Backup running …', createBackupNow));
  panel.querySelectorAll('[data-export-kind]').forEach(btn => btn.addEventListener('click', ev => withButtonBusy(ev.currentTarget, 'Export running …', () => createExportNow(btn.dataset.exportKind))));
  panel.querySelector('#restoreBackupBtn')?.addEventListener('click', () => panel.querySelector('#restoreBackupInput')?.click());
  panel.querySelector('#restoreBackupInput')?.addEventListener('change', ev => restoreBackupFile(ev.target.files?.[0], ev.target));
  const previewBox = panel.querySelector('#importPreviewBox');
  if (previewBox) previewBox.innerHTML = renderImportPreviewBox();
  panel.querySelectorAll('[data-import-kind]').forEach(btn => btn.addEventListener('click', () => {
    state.importKind = btn.dataset.importKind || 'posts';
    const input = panel.querySelector('#importFileInput');
    if (input && btn.dataset.importAccept) input.setAttribute('accept', btn.dataset.importAccept);
    input?.click();
  }));
  panel.querySelector('#importFileInput')?.addEventListener('change', ev => previewImportFile(ev.target.files?.[0], state.importKind, ev.target));
  panel.querySelector('[data-import-cancel-job]')?.addEventListener('click', ev => cancelImportJob(ev.currentTarget.dataset.importCancelJob || ''));
  panel.querySelector('[data-import-item-search]')?.addEventListener('input', ev => {
    const cursor = ev.target.selectionStart || 0;
    state.importDetailSearch = ev.target.value || '';
    state.importDetailPage.items = 1; state.importDetailPage.media = 1; state.importDetailPage.ignored = 1; state.importDetailPage.ignoredTypes = 1; state.importDetailPage.missingMedia = 1;
    renderSafety();
    const next = el.safetyPanel?.querySelector('[data-import-item-search]');
    if (next) {
      next.focus();
      try { next.setSelectionRange(cursor, cursor); } catch (_) {}
    }
  });
  panel.querySelector('[data-import-item-filter]')?.addEventListener('change', ev => {
    state.importDetailFilter = ev.target.value || 'all';
    state.importDetailPage.items = 1; state.importDetailPage.media = 1; state.importDetailPage.ignored = 1; state.importDetailPage.ignoredTypes = 1; state.importDetailPage.missingMedia = 1;
    renderSafety();
  });
  panel.querySelector('[data-copy-expected-media-paths]')?.addEventListener('click', async () => {
    const text = (state.importPreview?.expected_media_paths_text || (state.importPreview?.expected_media_paths || []).join('\n') || state.importPreview?.attachment_expected_media_paths_text || (state.importPreview?.attachment_expected_media_paths || []).join('\n') || '').trim();
    if (!text) return toast('No expected-path list available.');
    try { await navigator.clipboard.writeText(text); toast('Expected-path list copied.'); } catch { toast(text); }
  });
  panel.querySelector('#applyImportBtn')?.addEventListener('click', ev => withButtonBusy(ev.currentTarget, 'Import running …', applyCurrentImport));
  panel.querySelector('#importConflictStrategy')?.addEventListener('change', ev => {
    state.importConflictStrategy = ev.target.value || 'skip';
    renderSafety();
  });
  panel.querySelectorAll('[data-import-manual-file]').forEach(input => input.addEventListener('input', ev => {
    const file = ev.target.dataset.importManualFile || '';
    state.importConflictManual[file] = ev.target.value || '';
    updateManualImportValidation();
  }));
  panel.querySelectorAll('[data-import-project-option]').forEach(input => input.addEventListener('change', ev => {
    const key = ev.target.dataset.importProjectOption || '';
    if (!setImportProjectOption(key, ev.target.checked)) return;
    renderSafety();
    document.querySelector(`[data-import-project-option="${key}"]`)?.focus();
  }));
  panel.querySelector('[data-import-fill-suggestions]')?.addEventListener('click', () => {
    (state.importPreview?.conflicts || []).forEach(row => {
      if (row.file) state.importConflictManual[row.file] = row.suggested_slug || slugFromTitle(row.title || row.slug || row.file);
    });
    state.importConflictStrategy = 'manual';
    renderSafety();
  });
  panel.querySelector('#discardImportBtn')?.addEventListener('click', async () => {
    const token = state.importPreview?.token || '';
    state.importPreview = null;
    state.importConflictManual = {};
    state.importDetailPage = {items: 1, media: 1, ignored: 1, ignoredTypes: 1, missingMedia: 1};
    state.importDetailSearch = '';
    state.importDetailFilter = 'all';
    state.importConflictStrategy = 'skip';
    resetImportProjectOptions();
    renderSafety();
    if (token) {
      try { await api('/api/import-discard', {method:'POST', body: JSON.stringify({token})}); }
      catch (err) { console.warn(err); }
    }
  });
  panel.querySelectorAll('[data-import-conflict-dir]').forEach(btn => btn.addEventListener('click', () => {
    state.importConflictPage = Math.max(1, (state.importConflictPage || 1) + Number(btn.dataset.importConflictDir || 0));
    renderSafety();
  }));
  panel.querySelectorAll('[data-import-detail-dir]').forEach(btn => btn.addEventListener('click', () => {
    const key = btn.dataset.importDetailKey || '';
    if (!state.importDetailPage) state.importDetailPage = {items: 1, media: 1, ignored: 1, ignoredTypes: 1, missingMedia: 1};
    state.importDetailPage[key] = Math.max(1, (state.importDetailPage[key] || 1) + Number(btn.dataset.importDetailDir || 0));
    renderSafety();
  }));
  panel.querySelector('#openBackupsBtn')?.addEventListener('click', ev => withButtonBusy(ev.currentTarget, 'Opening folder …', () => api('/api/open-backups', {method:'POST'}).catch(err => toast(err.message, true))));
  panel.querySelector('#openExportsBtn')?.addEventListener('click', ev => withButtonBusy(ev.currentTarget, 'Opening folder …', () => api('/api/open-exports', {method:'POST'}).catch(err => toast(err.message, true))));
  panel.querySelectorAll('[data-security-page]').forEach(btn => btn.addEventListener('click', () => {
    const kind = btn.dataset.securityPage;
    state.safetyPage[kind] = Math.max(1, (state.safetyPage[kind] || 1) + Number(btn.dataset.securityDir || 0));
    renderSafety();
  }));
  panel.querySelectorAll('[data-safety-search]').forEach(input => input.addEventListener('input', ev => {
    const kind = ev.target.dataset.safetySearch || '';
    const cursor = ev.target.selectionStart || 0;
    if (!state.safetySearch) state.safetySearch = {backups:'', exports:'', reports:''};
    state.safetySearch[kind] = ev.target.value || '';
    state.safetyPage[kind] = 1;
    renderSafety();
    const next = el.safetyPanel?.querySelector(`[data-safety-search="${kind}"]`);
    if (next) {
      next.focus();
      try { next.setSelectionRange(cursor, cursor); } catch (_) {}
    }
  }));
  panel.querySelectorAll('[data-safety-filter]').forEach(select => select.addEventListener('change', ev => {
    const kind = ev.target.dataset.safetyFilter || '';
    if (!state.safetyFilter) state.safetyFilter = {backups:'all', exports:'all', reports:'all'};
    state.safetyFilter[kind] = ev.target.value || 'all';
    state.safetyPage[kind] = 1;
    renderSafety();
  }));
  panel.querySelectorAll('[data-report-detail]').forEach(btn => btn.addEventListener('click', () => loadReportDetail(btn.dataset.reportDetail || '')));
  panel.querySelector('[data-report-close]')?.addEventListener('click', () => { state.reportDetail = null; state.reportDetailSearch = ''; renderSafety(); });
  panel.querySelector('[data-report-detail-search]')?.addEventListener('input', ev => {
    const cursor = ev.target.selectionStart || 0;
    state.reportDetailSearch = ev.target.value || '';
    renderSafety();
    const next = el.safetyPanel?.querySelector('[data-report-detail-search]');
    if (next) { next.focus(); try { next.setSelectionRange(cursor, cursor); } catch (_) {} }
  });
  panel.querySelector('[data-copy-report-expected-media-paths]')?.addEventListener('click', async () => {
    const report = state.reportDetail?.report || {};
    const text = (report.expected_media_paths_text || (report.expected_media_paths || []).join('\n') || '').trim();
    if (!text) return toast('No expected-path list available.');
    try { await navigator.clipboard.writeText(text); toast('Expected-path list copied.'); } catch { toast(text); }
  });
  panel.querySelector('[data-copy-report-unused-media]')?.addEventListener('click', async () => {
    const report = state.reportDetail?.report || {};
    const usage = report.media_usage && typeof report.media_usage === 'object' ? report.media_usage : {};
    const rows = Array.isArray(report.unused_media) ? report.unused_media : (Array.isArray(usage.unused_media) ? usage.unused_media : []);
    const text = (report.unused_media_text || usage.unused_media_text || rows.map(row => row.url || row.target_url || '').filter(Boolean).join('\n') || '').trim();
    if (!text) return toast('No unused media in this report.');
    try { await navigator.clipboard.writeText(text); toast('Unused media list copied.'); } catch { toast(text); }
  });
  const copyCleanupReportList = async (kind) => {
    const report = state.reportDetail?.report || {};
    const usage = report.media_usage && typeof report.media_usage === 'object' ? report.media_usage : {};
    const cleanup = report.cleanup_preview && typeof report.cleanup_preview === 'object' ? report.cleanup_preview : (usage.cleanup_preview && typeof usage.cleanup_preview === 'object' ? usage.cleanup_preview : {});
    let rows = [];
    let text = '';
    let emptyMessage = 'No cleanup candidates in this report.';
    let okMessage = 'Cleanup candidates copied.';
    if (kind === 'thumbnail') {
      rows = Array.isArray(report.cleanup_thumbnail_media) ? report.cleanup_thumbnail_media : (Array.isArray(cleanup.thumbnail_candidates) ? cleanup.thumbnail_candidates : []);
      text = report.cleanup_thumbnail_text || cleanup.thumbnail_candidate_text || '';
      emptyMessage = 'No thumbnail candidates in this report.';
      okMessage = 'Thumbnail candidates copied.';
    } else if (kind === 'intermediate') {
      rows = Array.isArray(report.cleanup_intermediate_media) ? report.cleanup_intermediate_media : (Array.isArray(cleanup.intermediate_candidates) ? cleanup.intermediate_candidates : []);
      text = report.cleanup_intermediate_text || cleanup.intermediate_candidate_text || '';
      emptyMessage = 'No intermediate-size candidates in this report.';
      okMessage = 'Intermediate-size candidates copied.';
    } else {
      rows = Array.isArray(report.cleanup_candidate_media) ? report.cleanup_candidate_media : (Array.isArray(cleanup.candidates) ? cleanup.candidates : []);
      text = report.cleanup_candidate_text || cleanup.candidate_text || '';
    }
    text = (text || rows.map(row => row.url || row.target_url || '').filter(Boolean).join('\n') || '').trim();
    if (!text) return toast(emptyMessage);
    try { await navigator.clipboard.writeText(text); toast(okMessage); } catch { toast(text); }
  };
  const copyCleanupExport = async (kind) => {
    const report = state.reportDetail?.report || {};
    const usage = report.media_usage && typeof report.media_usage === 'object' ? report.media_usage : {};
    const cleanup = report.cleanup_preview && typeof report.cleanup_preview === 'object' ? report.cleanup_preview : (usage.cleanup_preview && typeof usage.cleanup_preview === 'object' ? usage.cleanup_preview : {});
    const exportData = report.cleanup_export && typeof report.cleanup_export === 'object' ? report.cleanup_export : (cleanup.export && typeof cleanup.export === 'object' ? cleanup.export : {});
    let text = '';
    let okMessage = 'Cleanup preparation copied.';
    if (kind === 'json') {
      text = report.cleanup_export_json_text || cleanup.export_json_text || exportData.json_text || '';
      if (!text && report.cleanup_export_json) text = JSON.stringify(report.cleanup_export_json, null, 2);
      if (!text && cleanup.export_json) text = JSON.stringify(cleanup.export_json, null, 2);
      if (!text && exportData.json) text = JSON.stringify(exportData.json, null, 2);
      okMessage = 'Cleanup JSON copied.';
    } else {
      text = report.cleanup_export_text || cleanup.export_text || exportData.text || '';
      okMessage = 'Cleanup text report copied.';
    }
    text = String(text || '').trim();
    if (!text) return toast('No exportable cleanup preparation in this report.');
    try { await navigator.clipboard.writeText(text); toast(okMessage); } catch { toast(text); }
  };
  panel.querySelector('[data-copy-report-cleanup-candidates]')?.addEventListener('click', () => copyCleanupReportList('all'));
  panel.querySelector('[data-copy-report-cleanup-thumbnails]')?.addEventListener('click', () => copyCleanupReportList('thumbnail'));
  panel.querySelector('[data-copy-report-cleanup-intermediate]')?.addEventListener('click', () => copyCleanupReportList('intermediate'));
  panel.querySelector('[data-copy-report-cleanup-export-text]')?.addEventListener('click', () => copyCleanupExport('text'));
  panel.querySelector('[data-copy-report-cleanup-export-json]')?.addEventListener('click', () => copyCleanupExport('json'));
  panel.querySelectorAll('[data-restore-known-backup]').forEach(btn => btn.addEventListener('click', () => restoreKnownBackup(btn.dataset.restoreKnownBackup)));
  keepFolds(panel, 'safetyFolds', `${state.importPreview?.token || ''}|${state.importDetailFilter}|${state.importDetailSearch || ''}`);
}
async function loadReportDetail(name) {
  if (!name) return;
  try {
    const data = await api('/api/report-detail', {method:'POST', body: JSON.stringify({name})});
    state.reportDetail = data.detail || null;
    state.reportDetailSearch = '';
    renderSafety();
    showReportDetailBox();
  } catch (err) { toast(err.message, true); }
}
// The report opens far below the button that asked for it (HB-15).
function showReportDetailBox() {
  const box = el.safetyPanel?.querySelector('.report-detail-box');
  if (!box) return;
  box.scrollIntoView({block: 'start'});
  const covered = Math.max(0, document.querySelector('.topbar')?.getBoundingClientRect().bottom || 0);
  const top = box.getBoundingClientRect().top;
  if (top < covered) window.scrollBy(0, top - covered - 8);
  box.focus({preventScroll: true});
}
function renderImportResultBox() {
  const result = state.importResult;
  if (!result || !result.counts) return '';
  return `<div class="import-preview import-result">
    <h4>Letzter Importbericht</h4>
    ${foreignImportReadinessBox(result, 'result')}
    ${importResultMetricGroups(result)}
    ${(result.migration_notes || []).length ? `<details class="import-ignored"><summary>Migration notes</summary><ul>${(result.migration_notes || []).map(note => `<li>${escapeHtml(note)}</li>`).join('')}</ul></details>` : ''}
    <p class="hint">${escapeHtml(result.message || 'Import complete.')} ${escapeHtml(tr('Safety backup:'))} <code>${escapeHtml(result.safety_backup || result.backup_before_import || '—')}</code></p>
  </div>`;
}

function importDefaultProjectOptions(preview) {
  const opts = preview?.project_options || {};
  return {
    settings: false,
    structure: false,
    menus_widgets: false,
    custom_css: false,
    custom_html: false,
    settings_available: Number(opts.settings_available || 0),
    structure_available: Number(opts.structure_available || 0),
    menus_widgets_available: Number(opts.menus_widgets_available || 0),
    custom_css_available: Boolean(opts.custom_css_available)
  };
}

function resetImportProjectOptions(preview = null) {
  const base = importDefaultProjectOptions(preview);
  state.importProjectOptions = {
    settings: false,
    structure: false,
    menus_widgets: false,
    custom_css: false,
    custom_html: false,
    settings_available: base.settings_available,
    structure_available: base.structure_available,
    menus_widgets_available: base.menus_widgets_available,
    custom_css_available: base.custom_css_available
  };
}

// Ticks a part of the project. A system path is held by the structure the import leaves, so with
// "Structure & public paths" the conflicts are those of the structure that comes in; the preview carries
// them as with_structure for every entry the two structures judge differently. Says whether the conflicts
// shown have changed (HB-47).
function setImportProjectOption(key, checked) {
  if (!key) return false;
  state.importProjectOptions[key] = Boolean(checked);
  const preview = state.importPreview;
  const items = Array.isArray(preview?.items) ? preview.items : [];
  if (key !== 'structure' || !items.some(row => row.with_structure)) return false;
  const keys = ['conflict', 'reason', 'reserved_system_path', 'suggested_slug'];
  for (const row of items) {
    if (!row.with_structure) continue;
    row.without_structure ||= Object.fromEntries(keys.map(name => [name, row[name]]));
    const said = checked ? row.with_structure : row.without_structure;
    for (const name of keys) row[name] = said[name];
  }
  preview.conflicts = items.filter(row => row.conflict);
  preview.summary = {...(preview.summary || {}), conflicts: preview.conflicts.length, new: items.length - preview.conflicts.length};
  const typed = state.importConflictManual || {};
  state.importConflictManual = Object.fromEntries(preview.conflicts.filter(row => row.file).map(row => [row.file, typed[row.file] ?? (row.suggested_slug || slugFromTitle(row.title || row.slug || row.file))]));
  state.importConflictPage = 1;
  return true;
}

function importManualValidation(preview = state.importPreview) {
  const result = {ok: true, errors: {}};
  if (!preview) return result;
  const conflicts = preview.conflicts || [];
  const items = preview.items || [];
  const reserved = new Set();
  (state.posts || []).forEach(item => { if (item.slug) reserved.add(String(item.slug)); });
  (state.pages || []).forEach(item => { if (item.slug) reserved.add(String(item.slug)); });
  items.forEach(row => {
    if (!row.conflict && row.slug) reserved.add(String(row.slug));
  });
  const seen = new Map();
  const slugRe = /^[a-z0-9]+(?:-[a-z0-9]+)*$/;
  conflicts.forEach(row => {
    const file = row.file || '';
    const value = String(state.importConflictManual[file] || '').trim();
    let error = '';
    if (!value) error = 'Please enter a new slug.';
    else if (!slugRe.test(value) || slugFromTitle(value) !== value) error = 'Only lowercase letters, numbers and simple hyphens.';
    else if (reserved.has(value)) error = 'Slug is already taken across the project.';
    else if (seen.has(value)) error = 'Slug was assigned more than once.';
    if (error) {
      result.ok = false;
      result.errors[file] = error;
    }
    seen.set(value, file);
  });
  return result;
}

function updateManualImportValidation() {
  const validation = importManualValidation();
  document.querySelectorAll('[data-import-manual-file]').forEach(input => {
    const file = input.dataset.importManualFile || '';
    const err = validation.errors[file] || '';
    input.classList.toggle('invalid', Boolean(err));
    const msg = input.closest('.import-conflict-row')?.querySelector('[data-import-manual-error]');
    if (msg) msg.textContent = err;
  });
  const applyBtn = document.querySelector('#applyImportBtn');
  if (applyBtn && state.importConflictStrategy === 'manual') applyBtn.disabled = !validation.ok;
}

function renderProjectImportOptions(preview) {
  if (!preview || preview.kind !== 'project') return '';
  const s = preview.summary || {};
  const opts = state.importProjectOptions || {};
  const row = (key, label, count, description, available = true) => `
    <label class="import-option-row ${available ? '' : 'muted'}">
      <input type="checkbox" data-import-project-option="${key}" ${opts[key] ? 'checked' : ''} ${available ? '' : 'disabled'}>
      <span><strong>${label}</strong><br><small>${description}</small></span>
      <em>${count}</em>
    </label>`;
  return `<div class="import-project-options">
    <strong>Import project parts</strong>
    <p class="hint">Posts, pages and tags are imported according to the conflict rule. The media of the export come along. These additional areas are only applied when you explicitly select them here.</p>
    ${row('settings', 'Website settings & design', s.settings_changes || 0, 'Title, intro, colors, theme, display options and similar settings.', (s.settings_changes || 0) > 0)}
    ${row('structure', 'Structure & public paths', s.structure_changes || 0, 'Post URL mode, categories, tags, archive, RSS and structure paths.', (s.structure_changes || 0) > 0)}
    ${row('menus_widgets', 'Menus & widgets', s.menu_widget_changes || 0, 'Header menu, footer menu, widget menu and sidebar widgets.', (s.menu_widget_changes || 0) > 0)}
    ${row('custom_css', 'Custom CSS', s.custom_css_changed || 0, 'Apply static/custom.css from the project export.', Boolean(s.custom_css_changed))}
    ${row('custom_html', 'Custom HTML', s.custom_html_changed || 0, 'Apply the custom HTML of the project. It then runs on every page of your website.', Boolean(s.custom_html_changed))}
  </div>`;
}


function importMetricRows(groups) {
  return groups.map(group => {
    const rows = (group.rows || []).filter(row => row && row[0] !== undefined);
    if (!rows.length) return '';
    return `<div class="import-metric-group"><strong>${escapeHtml(group.title || '')}</strong><dl class="import-summary">${rows.map(([label, value]) => `<dt>${escapeHtml(label)}</dt><dd>${escapeHtml(String(value ?? 0))}</dd>`).join('')}</dl></div>`;
  }).join('');
}

// WordPress and Ghost content is always written as a draft for review, whatever
// status it had in the source. The list showed only the source status, which read
// as a promise that the item would arrive published.
function importArrivesAsDraft(row) {
  const format = String(row?.source_format || '').toLowerCase();
  if (format !== 'wordpress' && format !== 'ghost') return false;
  const status = String(row?.status || '').toLowerCase();
  return Boolean(status) && status !== 'entwurf' && status !== 'draft';
}

function importPreviewMetricGroups(preview) {
  const s = preview?.summary || {};
  const groups = [
    {title: 'Content', rows: [
      ['Total entries', s.items || 0],
      ...(preview.kind === 'project' || preview.kind === 'wordpress' || preview.kind === 'ghost' ? [['Beiträge', s.posts || 0], ['Seiten', s.pages || 0]] : []),
      ['Without slug conflict', s.new || 0],
      ['Slug conflicts', s.conflicts || 0],
      ...(preview.kind === 'project' ? [['Categories in import', s.categories || 0]] : []),
      ...(preview.kind === 'wordpress' ? [['Kategorien', s.categories || 0], ['Shortcodes', s.shortcodes || 0]] : []),
    ]},
    {title: 'Medien', rows: [
      ['Media in Werkstatt import', s.media || 0],
      ['Media to create', s.media_new || 0],
      ['Reuse media', s.media_reuse || 0],
      ['Rename media', s.media_conflicts || 0],
      ...(preview.kind === 'wordpress' || preview.kind === 'ghost' ? [['Local media paths in content', s.local_media || 0], ['External media not imported', s.external_media || 0], ['Missing local media', s.missing_media || 0], ...(preview.kind === 'wordpress' ? [['Missing WP image files', s.wordpress_missing_uploads || 0], ['Missing image references', s.wordpress_missing_upload_refs || 0], ['Erwartete ZIP-Pfade', s.wordpress_expected_media_paths || 0], ['Attachment-Mediendateien', s.wordpress_attachment_media_refs || 0], ['Attachment-ZIP-Pfade', s.wordpress_attachment_expected_media_paths || 0]] : []), ['Internal links detected', s.internal_links || 0]] : []),
    ]},
    {title: 'Technical import', rows: [
      ['Tags to create', s.tags_new || 0],
      ['Reuse tags', s.tags_reuse || 0],
      ...(preview.kind === 'project' ? [['Settings', s.settings_changes || 0], ['Structure', s.structure_changes || 0], ['Menus/widgets', s.menu_widget_changes || 0], ['Custom CSS', s.custom_css_changed || 0], ['Custom HTML', s.custom_html_changed || 0]] : []),
      ...(preview.kind === 'wordpress' ? [['WordPress WXR entries', s.wordpress_total_items || s.items || 0], ['WP entries not imported', s.wordpress_ignored_items || s.unsupported_types || 0], ['Attachment entries', s.wordpress_attachment_items || 0], ['Media-only WXR', s.wordpress_media_only_export ? 'ja' : 'nein'], ['WP comments in export', s.wordpress_comments || 0], ['Custom fields in export', s.wordpress_custom_fields || 0], ['Unsupported WP types', s.unsupported_types || 0], ['Duplicate WordPress IDs', s.wordpress_duplicate_ids || 0], ['Generated slugs', s.wordpress_generated_slugs || 0], ['Empty WP slugs', s.wordpress_empty_slugs || 0], ['Empty titles', s.wordpress_empty_titles || 0], ['Adjusted import slugs', s.wordpress_slug_adjustments || 0], ['Long titles', s.wordpress_long_titles || 0], ['Unusual status values', s.wordpress_unusual_statuses || 0]] : []),
      ...(preview.kind === 'ghost' ? [['Unsupported Ghost types', s.unsupported_types || 0], ['Cards not imported', s.unsupported_cards || 0]] : []),
      ['Ignoriert', s.ignored || 0],
    ]},
  ];
  return `<details class="import-technical-details"><summary>Show technical details</summary>${importMetricRows(groups)}</details>`;
}


function importResultMainRows(result) {
  const c = result?.counts || {};
  const source = result?.source_format || result?.import_kind || '';
  const missing = Number(c.external_media || 0) + Number(c.missing_media || 0) + Number(c.wordpress_missing_uploads || 0);
  const rows = [
    ['Importiert', c.imported || 0],
    ...(c.posts_imported !== undefined ? [['Beiträge', c.posts_imported || 0]] : []),
    ...(c.pages_imported !== undefined ? [['Seiten', c.pages_imported || 0]] : []),
    ...(c.skipped ? [['Skipped', c.skipped || 0]] : []),
    ...(c.renamed ? [['Umbenannt', c.renamed || 0]] : []),
    ...(missing ? [['Media follow-up', missing]] : []),
    ...((c.tags_added || c.tags_reused) ? [['Tags', Number(c.tags_added || 0) + Number(c.tags_reused || 0)]] : []),
    ...(source === 'wordpress' && c.shortcodes ? [['Shortcodes', c.shortcodes || 0]] : []),
    ...(source === 'ghost' && c.unsupported_cards ? [['Cards not imported', c.unsupported_cards || 0]] : []),
  ];
  return `<dl class="import-summary import-summary-main">${rows.map(([label, value]) => `<div><dt>${escapeHtml(label)}</dt><dd>${escapeHtml(String(value ?? 0))}</dd></div>`).join('')}</dl>`;
}

function importResultFollowupActions(result) {
  const c = result?.counts || {};
  const actions = [];
  // What waits for review opens in that filter. An import that kept its status
  // leaves nothing to review, and the filter would be empty (HB-18).
  const waits = list => (list || []).some(item => itemNeedsReview(item));
  const button = (type, count, review, open) => Number(count || 0) > 0 ? (waits(state[type]) ? `<button type="button" data-import-open-review="${type}">${review}</button>` : `<button type="button" data-import-open-list="${type}">${open}</button>`) : '';
  const buttons = [button('posts', c.posts_imported, 'Review posts', 'Open posts'), button('pages', c.pages_imported, 'Review pages', 'Open pages')].filter(Boolean);
  actions.push(...buttons);
  if (!actions.length) return '';
  const hint = actions.join('').includes('data-import-open-review') ? '<span class="hint">opens the “Needs review” filter directly.</span>' : '';
  return `<div class="import-followup-actions"><strong>Next step:</strong>${actions.join('')}${hint}</div>`;
}

function importResultMetricGroups(result) {
  const c = result?.counts || {};
  const source = result?.source_format || result?.import_kind || '';
  const migrationLabel = source === 'ghost' ? 'Ghost' : (source === 'wordpress' ? 'WordPress' : 'Migration');
  const technicalGroups = [
    {title: 'Content', rows: [
      ['Importiert', c.imported || 0],
      ...(c.posts_imported !== undefined ? [['Beiträge', c.posts_imported || 0]] : []),
      ...(c.pages_imported !== undefined ? [['Seiten', c.pages_imported || 0]] : []),
      ['Skipped', c.skipped || 0],
      ['Umbenannt', c.renamed || 0],
      ['Automatic', c.auto_renamed || 0],
      ['Manuell', c.manual_renamed || 0],
      ['Konflikte vorher', c.preview_conflicts || 0],
    ]},
    {title: 'Media & tags', rows: [
      ...(c.media_files !== undefined ? [['Media in ZIP', c.media_files || 0]] : []),
      ['New media', c.media_new || 0],
      ['Reused media', c.media_reused || 0],
      ['Renamed media', c.media_renamed || 0],
      ...(c.updated_markdown_files !== undefined ? [['Updated content', c.updated_markdown_files || 0], ['Image notes found', c.missing_media_markers_seen || 0], ['Image notes replaced', c.replaced_missing_media_markers || 0], ['WP notes not replaced', c.unmatched_wordpress_missing_media_markers || 0], ['External notes not replaced', c.unmatched_external_media_markers || 0], ['Remaining WP notes', c.remaining_wordpress_missing_media_markers || 0], ['Remaining external notes', c.remaining_external_media_markers || 0], ['ZIP paths still expected', c.remaining_expected_media_paths || 0], ['Media usage checked', c.imported_media_usage_checked || 0], ['Davon verwendet', c.imported_media_used || 0], ['Davon unbenutzt', c.imported_media_unused || 0], ['Unused originals', c.unused_media_original || 0], ['Unbenutzte Thumbnails', c.unused_media_thumbnails || 0], ['Unused intermediate sizes', c.unused_media_intermediate || 0], ['Unused downloads', c.unused_media_downloads || 0], ['Cleanup candidates', c.cleanup_preview_candidates || 0], ['Candidates: thumbnails', c.cleanup_preview_thumbnails || 0], ['Candidates: intermediate sizes', c.cleanup_preview_intermediate || 0], ['Manual review', c.cleanup_preview_review_required || 0]] : []),
      ['New tags', c.tags_added || 0],
      ['Reused tags', c.tags_reused || 0],
      ['Ignoriert', c.ignored || c.ignored_files || 0],
    ]},
    ...(source === 'wordpress' || source === 'ghost' ? [{title: migrationLabel, rows: [
      ...(source === 'wordpress' ? [['WordPress WXR entries', c.wordpress_total_items || 0], ['WP entries not imported', c.wordpress_ignored_items || 0], ['WP comments in export', c.wordpress_comments || 0], ['Custom fields in export', c.wordpress_custom_fields || 0], ['Duplicate WordPress IDs', c.wordpress_duplicate_ids || 0], ['Generated slugs', c.wordpress_generated_slugs || 0], ['Empty WP slugs', c.wordpress_empty_slugs || 0], ['Empty titles', c.wordpress_empty_titles || 0], ['Adjusted import slugs', c.wordpress_slug_adjustments || 0], ['Long titles', c.wordpress_long_titles || 0], ['Unusual status values', c.wordpress_unusual_statuses || 0]] : []),
      ...(c.shortcodes !== undefined ? [['WordPress-Shortcodes', c.shortcodes || 0]] : []),
      ['Local media in content', c.local_media || 0],
      ['External/not imported media', c.external_media || 0],
      ['Missing local media', c.missing_media || 0],
      ...(source === 'wordpress' ? [['Missing WP image files', c.wordpress_missing_uploads || 0], ['Erwartete ZIP-Pfade', c.wordpress_expected_media_paths || 0]] : []),
      ['Internal links rewritten', c.internal_links || 0],
      ...(c.unsupported_cards !== undefined ? [['Cards not imported', c.unsupported_cards || 0]] : []),
      ...(c.unsupported_types !== undefined ? [['Unsupported types', c.unsupported_types || 0]] : []),
    ]}] : []),
    ...(c.settings_applied !== undefined ? [{title: 'Project parts', rows: [
      ['Settings applied', c.settings_applied || 0],
      ['Structure applied', c.structure_applied || 0],
      ['Menus/widgets applied', c.menus_widgets_applied || 0],
      ['Custom CSS applied', c.custom_css_applied || 0],
      ['Custom HTML applied', c.custom_html_applied || 0],
    ]}] : []),
  ];
  return `${importResultMainRows(result)}${importResultFollowupActions(result)}<details class="import-technical-details"><summary>Show technical details</summary>${importMetricRows(technicalGroups)}</details>`;
}

function mediaStateLabel(state) {
  if (state === 'reuse') return 'wiederverwenden';
  if (state === 'rename') return 'umbenennen';
  return 'neu';
}

function renderImportDetailPager(key, total, per) {
  const pageState = state.importDetailPage || {items: 1, media: 1, ignored: 1};
  const totalPages = Math.max(1, Math.ceil(total / per));
  const page = Math.min(Math.max(1, pageState[key] || 1), totalPages);
  pageState[key] = page;
  state.importDetailPage = pageState;
  if (total <= per) return '';
  return `<div class="security-pager">
    <button type="button" data-import-detail-key="${escapeHtml(key)}" data-import-detail-dir="-1" ${page <= 1 ? 'disabled' : ''}>Back</button>
    <span>${trf('Page {page} of {total} · {label}', {page, total: totalPages, label: total})}</span>
    <button type="button" data-import-detail-key="${escapeHtml(key)}" data-import-detail-dir="1" ${page >= totalPages ? 'disabled' : ''}>Next</button>
  </div>`;
}

function renderImportPreviewDetails(preview) {
  if (!preview) return '';
  const per = 12;
  const search = String(state.importDetailSearch || '').toLowerCase().trim();
  const filter = state.importDetailFilter || 'all';
  const textMatches = values => {
    if (!search) return true;
    return values.map(v => String(v || '').toLowerCase()).join(' ').includes(search);
  };
  const itemMatches = row => {
    if (filter === 'ignored_types' || filter === 'media' || filter === 'ignored_files' || filter === 'missing_media') return false;
    if (filter === 'posts' && row.item_kind !== 'posts') return false;
    if (filter === 'pages' && row.item_kind !== 'pages') return false;
    if (filter === 'conflicts' && !row.conflict) return false;
    if (filter === 'new' && row.conflict) return false;
    // The words the row shows, in the language of the interface, as well (W113-02).
    const shown = [row.item_label && tr(row.item_label), tr(row.status ? displayStatusLabel(row.status) : 'without status'), importArrivesAsDraft(row) && tr('Entwurf'), row.conflict && tr('Conflict'), row.slug_adjusted && tr('Slug adjusted'), row.title_missing && tr('without WP title')];
    return textMatches([row.title, row.slug, row.file, row.status, row.reason, row.item_label, row.wp_post_id, ...shown]);
  };
  const renderPaged = (key, list, renderItem) => {
    const total = list.length;
    const pageState = state.importDetailPage || {items: 1, media: 1, ignored: 1, ignoredTypes: 1, missingMedia: 1};
    const totalPages = Math.max(1, Math.ceil(total / per));
    const page = Math.min(Math.max(1, pageState[key] || 1), totalPages);
    pageState[key] = page;
    state.importDetailPage = pageState;
    const slice = list.slice((page - 1) * per, page * per);
    return slice.length ? `<ul>${slice.map(renderItem).join('')}</ul>${renderImportDetailPager(key, total, per)}` : '<p class="hint">No entries for this selection.</p>';
  };
  const itemsRaw = Array.isArray(preview.items) ? preview.items : [];
  const items = itemsRaw.filter(itemMatches);
  const mediaRaw = Array.isArray(preview.media) ? preview.media : [];
  const media = mediaRaw.filter(row => (filter === 'all' || filter === 'media') && textMatches([row.file, row.target_url, row.state, row.source_format, tr(mediaStateLabel(row.state))]));
  const ignoredRaw = Array.isArray(preview.ignored_files) ? preview.ignored_files : [];
  const ignored = ignoredRaw.filter(name => (filter === 'all' || filter === 'ignored_files') && textMatches([name]));
  const ignoredTypesRaw = preview.ignored_types && typeof preview.ignored_types === 'object' ? Object.entries(preview.ignored_types).sort((a, b) => String(a[0]).localeCompare(String(b[0]), 'de')) : [];
  const ignoredTypes = ignoredTypesRaw.filter(([name, count]) => (filter === 'all' || filter === 'ignored_types') && textMatches([name, count, 'ignored, not imported']));
  const missingMediaRaw = Array.isArray(preview.missing_media_refs) ? preview.missing_media_refs : [];
  const attachmentMediaRaw = Array.isArray(preview.attachment_media_refs) ? preview.attachment_media_refs : [];
  const expectedMediaPaths = Array.isArray(preview.expected_media_paths) && preview.expected_media_paths.length ? preview.expected_media_paths : (Array.isArray(preview.attachment_expected_media_paths) ? preview.attachment_expected_media_paths : []);
  const missingMedia = missingMediaRaw.filter(row => (filter === 'all' || filter === 'missing_media') && textMatches([row.title, row.slug, row.basename, row.upload_key, row.expected_zip_path, row.ref, row.file]));
  const attachmentMedia = attachmentMediaRaw.filter(row => (filter === 'all' || filter === 'missing_media') && textMatches([row.title, row.wp_post_id, row.basename, row.upload_key, row.expected_zip_path, row.source]));
  const copyExpectedButton = expectedMediaPaths.length ? `<button type="button" class="small-button" data-copy-expected-media-paths>Copy expected list</button>` : '';
  const tools = (itemsRaw.length || mediaRaw.length || ignoredRaw.length || ignoredTypesRaw.length || missingMediaRaw.length || attachmentMediaRaw.length) ? `<div class="import-detail-tools">
    <label>Search <input data-import-item-search value="${escapeHtml(state.importDetailSearch || '')}" placeholder="Title, slug, file, type …"></label>
    <label>Filter <select data-import-item-filter>
      <option value="all" ${filter === 'all' ? 'selected' : ''}>alles</option>
      <option value="posts" ${filter === 'posts' ? 'selected' : ''}>posts only</option>
      <option value="pages" ${filter === 'pages' ? 'selected' : ''}>pages only</option>
      <option value="conflicts" ${filter === 'conflicts' ? 'selected' : ''}>conflicts only</option>
      <option value="new" ${filter === 'new' ? 'selected' : ''}>new entries only</option>
      <option value="media" ${filter === 'media' ? 'selected' : ''}>media only</option>
      <option value="ignored_types" ${filter === 'ignored_types' ? 'selected' : ''}>ignored types only</option>
      <option value="ignored_files" ${filter === 'ignored_files' ? 'selected' : ''}>ignored files only</option>
      <option value="missing_media" ${filter === 'missing_media' ? 'selected' : ''}>missing media only</option>
    </select></label>
    <small>${trf('{items} content items · {media} media · {missing} missing media · {attachments} attachment media · {ignoredTypes} ignored types · {files} files visible', {items: items.length, media: media.length, missing: missingMedia.length, attachments: attachmentMedia.length, ignoredTypes: ignoredTypes.length, files: ignored.length})}</small>
    ${copyExpectedButton}
  </div>` : '';
  const itemBlock = (itemsRaw.length && !['media','ignored_types','ignored_files','missing_media'].includes(filter)) ? `<details class="import-ignored" open><summary>${trf('Content list ({shown}/{total})', {shown: items.length, total: itemsRaw.length})}</summary>${tools}${renderPaged('items', items, row => `<li><strong data-i18n-skip>${escapeHtml(row.title || row.slug || row.file || '')}</strong> ${row.item_label ? `<small>· ${escapeHtml(tr(row.item_label))}</small>` : ''}<br><code data-i18n-skip>${escapeHtml(row.slug || '')}</code> · ${escapeHtml(tr(row.status ? displayStatusLabel(row.status) : 'without status'))}${importArrivesAsDraft(row) ? ` → ${escapeHtml(tr('Entwurf'))}` : ''}${row.conflict ? ` · <mark>Conflict</mark> ${escapeHtml(row.reason || '')}` : ''}${row.slug_adjusted ? ` · <mark>Slug adjusted</mark>` : ''}${row.title_missing ? ` · <mark>without WP title</mark>` : ''}<br><small data-i18n-skip>${escapeHtml(row.file || '')}</small></li>`)}</details>` : (tools ? `<div class="import-ignored">${tools}</div>` : '');
  const mediaBlock = (mediaRaw.length && (filter === 'all' || filter === 'media')) ? `<details class="import-ignored" ${filter === 'media' ? 'open' : ''}><summary>${trf('Media list ({shown}/{total})', {shown: media.length, total: mediaRaw.length})}</summary>${renderPaged('media', media, row => `<li><code data-i18n-skip>${escapeHtml(row.file || '')}</code><br><small>${escapeHtml(tr(mediaStateLabel(row.state)))}${row.target_url ? ` → ${escapeHtml(row.target_url)}` : ''}</small></li>`)}</details>` : '';
  const ignoredTypeBlock = (ignoredTypesRaw.length && (filter === 'all' || filter === 'ignored_types')) ? `<details class="import-ignored" ${filter === 'ignored_types' ? 'open' : ''}><summary>${trf('WordPress/Ghost types not imported ({shown}/{total})', {shown: ignoredTypes.reduce((sum, [, count]) => sum + Number(count || 0), 0), total: ignoredTypesRaw.reduce((sum, [, count]) => sum + Number(count || 0), 0)})}</summary>${renderPaged('ignoredTypes', ignoredTypes, ([name, count]) => `<li><code data-i18n-skip>${escapeHtml(name)}</code> · ${Number(count || 0)}</li>`)}</details>` : '';
  const ignoredBlock = (ignoredRaw.length && (filter === 'all' || filter === 'ignored_files')) ? `<details class="import-ignored" ${filter === 'ignored_files' ? 'open' : ''}><summary>${trf('Ignored files ({shown}/{total})', {shown: ignored.length, total: ignoredRaw.length})}</summary>${renderPaged('ignored', ignored, name => `<li><code data-i18n-skip>${escapeHtml(name)}</code></li>`)}</details>` : '';
  const missingBlock = (missingMediaRaw.length && (filter === 'all' || filter === 'missing_media')) ? `<details class="import-ignored" ${filter === 'missing_media' ? 'open' : ''}><summary>${trf('Missing WordPress media ({shown}/{total})', {shown: missingMedia.length, total: missingMediaRaw.length})}</summary>${renderPaged('missingMedia', missingMedia, row => `<li><strong data-i18n-skip>${escapeHtml(row.title || row.slug || '')}</strong><br><code data-i18n-skip>${escapeHtml(row.expected_zip_path || row.basename || row.upload_key || '')}</code><br><small data-i18n-skip>${escapeHtml(row.ref || '')}</small></li>`)}</details>` : '';
  const attachmentBlock = (attachmentMediaRaw.length && (filter === 'all' || filter === 'missing_media')) ? `<details class="import-ignored" ${filter === 'missing_media' ? 'open' : ''}><summary>${trf('Attachment media files from WXR ({shown}/{total})', {shown: attachmentMedia.length, total: attachmentMediaRaw.length})}</summary>${renderPaged('missingMedia', attachmentMedia, row => `<li><strong data-i18n-skip>${escapeHtml(row.title || row.basename || '')}</strong><br><code data-i18n-skip>${escapeHtml(row.expected_zip_path || row.upload_key || '')}</code><br><small>${escapeHtml(row.source || '')}${row.wp_post_id ? ` · WP-ID ${escapeHtml(row.wp_post_id)}` : ''}</small></li>`)}</details>` : '';
  return itemBlock + mediaBlock + missingBlock + attachmentBlock + ignoredTypeBlock + ignoredBlock;
}

function renderImportCompositionSummary(preview) {
  const s = preview?.summary || {};
  const conflicts = Array.isArray(preview?.conflicts) ? preview.conflicts : [];
  const postConflicts = conflicts.filter(row => row.item_kind === 'posts').length;
  const pageConflicts = conflicts.filter(row => row.item_kind === 'pages').length;
  const missingMedia = Number(s.external_media || 0) + Number(s.missing_media || 0) + Number(s.wordpress_missing_uploads || 0) + Number(s.wordpress_missing_upload_refs || 0);
  const conflictSuffix = n => n ? ` (${n === 1 ? trf('1 conflict') : trf('{n} conflicts', {n})})` : '';
  const parts = [
    trf('Entries: {n}', {n: Number(s.items || 0)}),
    trf('Posts: {n}{suffix}', {n: Number(s.posts || 0), suffix: conflictSuffix(postConflicts)}),
    trf('Pages: {n}{suffix}', {n: Number(s.pages || 0), suffix: conflictSuffix(pageConflicts)}),
    trf('Slug conflicts: {n}', {n: Number(s.conflicts || 0)}),
  ];
  if (preview?.kind === 'wordpress' || preview?.kind === 'ghost') {
    parts.push(trf('image/media references not imported: {n}', {n: missingMedia}));
  }
  if (preview?.kind === 'wordpress') parts.push(trf('Total WXR entries: {n}', {n: Number(s.wordpress_total_items || 0)}));
  if (preview?.kind === 'ghost') parts.push(trf('unsupported types: {n}', {n: Number(s.unsupported_types || 0)}));
  return `<div class="import-split-summary compact">${parts.map(part => `<span>${escapeHtml(part)}</span>`).join('')}</div>`;
}


function renderMigrationNotes(preview) {
  const notes = preview?.migration_notes || [];
  if (!notes.length) return '';
  const list = rows => `<ul>${rows.map(note => `<li>${escapeHtml(note)}</li>`).join('')}</ul>`;
  if (!(preview?.kind === 'wordpress' || preview?.kind === 'ghost')) return `<details class="import-ignored" open><summary>Migration note</summary>${list(notes)}</details>`;
  // The server names the groups, so they do not depend on the language of the notes.
  const attention = preview.migration_notes_attention || [];
  const positive = preview.migration_notes_imported || [];
  const limits = notes.filter(note => !positive.includes(note) && !attention.includes(note));
  const changes = preview.address_changes || [];
  return `<details class="import-ignored" open><summary>Migration note</summary>
    ${attention.length ? list(attention) : ''}
    ${positive.length ? `<strong>Will be imported</strong>${list(positive)}` : ''}
    ${limits.length ? `<strong>Will not be imported</strong>${list(limits)}` : ''}
  </details>${changes.length ? `<details class="import-ignored" data-address-changes><summary>${escapeHtml(trf('Changed addresses ({count})', {count: changes.length}))}</summary><ul data-i18n-skip>${changes.map(change => `<li>${escapeHtml(change.old)} → ${escapeHtml(change.new)}</li>`).join('')}</ul></details>` : ''}`;
}

function renderImportPreviewBox() {
  const progressBox = renderImportProgressBox();
  const preview = state.importPreview;
  const resultBox = renderImportResultBox();
  if (!preview) return `${progressBox}${resultBox}<p class="hint">No import selected yet. Choose an import path above; Werkstatt will create a preview first.</p>`;
  const s = preview.summary || {};
  const conflicts = preview.conflicts || [];
  const strategy = state.importConflictStrategy || 'skip';
  const validation = importManualValidation(preview);
  const per = 10;
  const totalPages = Math.max(1, Math.ceil(conflicts.length / per));
  const page = Math.min(Math.max(1, state.importConflictPage || 1), totalPages);
  state.importConflictPage = page;
  const slice = conflicts.slice((page - 1) * per, page * per);
  const conflictRows = slice.map(row => {
    const file = row.file || '';
    const value = state.importConflictManual[file] ?? row.suggested_slug ?? '';
    const err = validation.errors[file] || '';
    const manual = strategy === 'manual' ? `<label class="import-manual-label">New slug
        <input data-import-manual-file="${escapeHtml(file)}" value="${escapeHtml(value)}" class="${err ? 'invalid' : ''}" placeholder="neuer-slug">
        <span class="field-error" data-import-manual-error>${escapeHtml(err)}</span>
      </label>` : '';
    return `<li class="import-conflict-row">
      <div><strong data-i18n-skip>${escapeHtml(row.title || row.slug)}</strong> ${row.item_label ? `<small>· ${escapeHtml(tr(row.item_label))}</small>` : ''}<br><code data-i18n-skip>${escapeHtml(row.slug || '')}</code> · ${escapeHtml(row.reason || 'Konflikt')}<br><small data-i18n-skip>${escapeHtml(row.file || '')}</small></div>
      ${manual}
    </li>`;
  }).join('');
  const conflictPager = conflicts.length > per ? `<div class="security-pager">
    <button type="button" data-import-conflict-dir="-1" ${page <= 1 ? 'disabled' : ''}>Back</button>
    <span>${trf('Conflicts page {page} of {total} · {label}', {page, total: totalPages, label: conflicts.length === 1 ? trf('1 conflict') : trf('{n} conflicts', {n: conflicts.length})})}</span>
    <button type="button" data-import-conflict-dir="1" ${page >= totalPages ? 'disabled' : ''}>Next</button>
  </div>` : '';
  const manualHint = strategy === 'manual'
    ? `<p class="hint">Each conflict needs a new project-wide unique slug. Werkstatt checks these slugs again on the server before creating the safety backup.</p>`
    : '';
  const noImportableItems = preview.kind === 'wordpress' && Number(s.items || 0) === 0;
  const conflictGuard = noImportableItems ? `<div class="import-safety-note"><strong>No importable content:</strong> This WordPress file contains no posts or pages. Media-/attachment-only files are not imported.</div>` : (conflicts.length ? `<div class="import-safety-note"><strong>Data-loss protection active:</strong> ${trf('{n} slug conflict(s) are not overwritten. Choose skip, automatic rename or manually enter unique slugs.', {n: conflicts.length})}</div>` : `<div class="import-safety-note ok"><strong>Data-loss protection:</strong> No slug conflicts in this preview.</div>`);
  const foreignBox = foreignImportReadinessBox(preview, 'preview');
  const foreignAck = (preview.kind === 'wordpress' || preview.kind === 'ghost') ? `<label class="checkline import-required-ack"><input id="foreignImportAcknowledge" type="checkbox"> ${escapeHtml(trf('I understand that images and downloads from {label} are not imported and that the imported content must be reviewed before publishing.', {label: preview.kind === 'ghost' ? 'Ghost' : 'WordPress'}))}</label>` : '';
  return `${progressBox}${resultBox}<div class="import-preview">
    <h4>${escapeHtml(trf('Import preview: {label}', {label: tr(preview.kind_label || '')}))}</h4>
    ${foreignBox}
    ${importPreviewMetricGroups(preview)}
    ${renderImportCompositionSummary(preview)}
    ${conflictGuard}
    ${renderProjectImportOptions(preview)}
    ${renderMigrationNotes(preview)}
    ${preview.kind === 'wordpress' && preview.ignored_types && Object.keys(preview.ignored_types).length ? `<details class="import-ignored"><summary>Nicht unterstützte WordPress-Typen</summary><ul>${Object.entries(preview.ignored_types).map(([key, val]) => `<li><code>${escapeHtml(key)}</code>: ${Number(val) || 0}</li>`).join('')}</ul></details>` : ''}
    ${preview.kind === 'ghost' && preview.ignored_types && Object.keys(preview.ignored_types).length ? `<details class="import-ignored"><summary>Unsupported Ghost types</summary><ul>${Object.entries(preview.ignored_types).map(([key, val]) => `<li><code>${escapeHtml(key)}</code>: ${Number(val) || 0}</li>`).join('')}</ul></details>` : ''}
    <div class="import-rule-box">
      <label>Conflict handling
        <select id="importConflictStrategy">
          <option value="skip" ${strategy === 'skip' ? 'selected' : ''}>Skip conflicts</option>
          <option value="rename" ${strategy === 'rename' ? 'selected' : ''}>Rename conflicts automatically</option>
          <option value="manual" ${strategy === 'manual' ? 'selected' : ''}>Rename conflicts manually</option>
        </select>
      </label>
      ${conflicts.length ? '<button type="button" data-import-fill-suggestions>Apply slug suggestions</button>' : ''}
    </div>
    ${manualHint}
    ${conflicts.length ? `<div class="import-conflicts"><strong>Konflikte</strong><ul>${conflictRows}</ul>${conflictPager}</div>` : '<p class="hint">No slug conflicts found.</p>'}
    ${renderImportPreviewDetails(preview)}
    ${foreignAck}
    <div class="export-actions">
      <button id="applyImportBtn" type="button" class="primary" ${noImportableItems || (strategy === 'manual' && !validation.ok) ? 'disabled' : ''}>Run import</button>
      <button id="discardImportBtn" type="button">Discard preview</button>
    </div>
    <p class="hint">${escapeHtml(tr('Vor dem Import erstellt Werkstatt automatisch ein Sicherheitsbackup. Überschreiben ist absichtlich keine Option.'))}${preview.kind === 'wordpress' ? ' ' + escapeHtml(tr('WordPress-spezifische Themes, Plugins, Kommentare und Datenbankfunktionen werden nicht übernommen.')) : ''}${preview.kind === 'ghost' ? ' ' + escapeHtml(tr('Ghost-spezifische Themes, Mitglieder, Newsletter-Funktionen, Integrationen und Einstellungen werden nicht übernommen.')) : ''}</p>
  </div>`;
}

async function previewImportFile(file, kind, input) {
  if (!file) return;
  const importKind = kind || 'posts';
  const contentType = file.name.toLowerCase().endsWith('.xml') ? 'application/xml' : (file.name.toLowerCase().endsWith('.json') ? 'application/json' : 'application/zip');
  try {
    state.importPreview = null;
    state.importResult = null;
    state.importConflictManual = {};
    state.importDetailPage = {items: 1, media: 1, ignored: 1, ignoredTypes: 1, missingMedia: 1};
    state.importDetailSearch = '';
    state.importDetailFilter = 'all';
    state.importConflictStrategy = 'skip';
    resetImportProjectOptions();
    startImportProgress({phase: 'preview', kind: importKind, file});
    const data = await uploadJsonWithProgress(`/api/import-preview-job?kind=${encodeURIComponent(importKind)}&filename=${encodeURIComponent(file.name)}`, file, contentType, updateImportUploadProgress);
    if (data.job) updateImportJobProgress(data.job);
    const jobResult = await waitForImportJob(data.job_id);
    stopImportProgress(true);
    state.importPreview = jobResult.preview || null;
    state.importConflictPage = 1;
    state.importDetailPage = {items: 1, media: 1, ignored: 1, ignoredTypes: 1, missingMedia: 1};
    state.importDetailSearch = '';
    state.importDetailFilter = 'all';
    state.importConflictStrategy = 'skip';
    state.importConflictManual = {};
    resetImportProjectOptions(state.importPreview);
    (state.importPreview?.conflicts || []).forEach(row => {
      if (row.file) state.importConflictManual[row.file] = row.suggested_slug || slugFromTitle(row.title || row.slug || row.file);
    });
    rerenderImportArea();
    const summary = state.importPreview?.summary || {};
    toast(trf('Import preview created: {items} entries, {conflicts} conflicts.', {items: summary.items || 0, conflicts: summary.conflicts || 0}));
  } catch (err) {
    stopImportProgress(true);
    state.importPreview = null;
    state.importConflictManual = {};
    state.importDetailPage = {items: 1, media: 1, ignored: 1, ignoredTypes: 1, missingMedia: 1};
    state.importDetailSearch = '';
    state.importDetailFilter = 'all';
    state.importConflictStrategy = 'skip';
    resetImportProjectOptions();
    toast(err.message, !err.importCancelled);
    rerenderImportArea();
  } finally {
    if (input) input.value = '';
  }
}
// What the question before an import names: the label of the import way is the
// text of its button ("Import Werkstatt project") and made no sentence (IM-02).
const IMPORT_CONFIRM_OBJECTS = {project: 'a Werkstatt project', posts: 'posts from a Werkstatt export', pages: 'pages from a Werkstatt export', markdown_posts: 'Markdown files as posts', markdown_pages: 'Markdown files as pages', wordpress: 'a WordPress export', ghost: 'a Ghost export'};
function importConfirmObject(preview) {
  return IMPORT_CONFIRM_OBJECTS[preview?.requested_kind] || IMPORT_CONFIRM_OBJECTS[preview?.kind] || 'the selected content';
}
async function applyCurrentImport() {
  const preview = state.importPreview;
  if (!preview || !preview.token) return;
  const importHost = state.currentPanel === 'import' ? el.importPanel : el.safetyPanel;
  const strategy = importHost?.querySelector('#importConflictStrategy')?.value || state.importConflictStrategy || 'skip';
  if (strategy === 'manual') {
    const validation = importManualValidation(preview);
    if (!validation.ok) {
      updateManualImportValidation();
      toast('Please check the manual slugs.', true);
      return;
    }
  }
  if ((preview.kind === 'wordpress' || preview.kind === 'ghost') && !importHost?.querySelector('#foreignImportAcknowledge')?.checked) {
    toast('Please first confirm that images and downloads are not imported.', true);
    return;
  }
  const settled = await settleUnsavedChanges('Import with unsaved changes?', 'The import loads the project anew. Save the unsaved changes first, or discard them?');
  if (!settled) return;
  const ok = await confirmDialog(
    'Run import?',
    trf('Werkstatt imports {kind}. A safety backup is created automatically beforehand. Existing content is not overwritten.', {kind: tr(importConfirmObject(preview))}),
    'Run import'
  );
  if (!ok) return;
  const settledNow = await settleBeforeReplacing(settled, 'Import with unsaved changes?', 'The import loads the project anew. Save the unsaved changes first, or discard them?');
  if (!settledNow) return;
  try {
    startImportProgress({phase: 'apply', kind: preview.kind || state.importKind || 'posts', label: tr(preview.kind_label || 'Import')});
    const data = await replaceProjectAfterSaves(async () => {
      const started = await api('/api/import-apply-job', {method:'POST', body: JSON.stringify({token: preview.token, conflict_strategy: strategy, conflict_map: state.importConflictManual || {}, project_options: state.importProjectOptions || {}})});
      if (started.job) updateImportJobProgress(started.job);
      const done = await waitForImportJob(started.job_id);
      stopImportProgress(true);
      applyRestoredState({ok:true, ...done});
      if (settledNow === 'discard') setClean('both');
      return done;
    });
    state.importPreview = null;
    state.importResult = data.result || null;
    state.importConflictManual = {};
    state.importDetailPage = {items: 1, media: 1, ignored: 1, ignoredTypes: 1, missingMedia: 1};
    state.importDetailSearch = '';
    state.importDetailFilter = 'all';
    state.importConflictStrategy = 'skip';
    resetImportProjectOptions();
    rerenderImportArea();
    const c = data.result?.counts || {};
    toast(trf('Import complete: {imported} imported, {skipped} skipped, {renamed} renamed.', {imported: c.imported || 0, skipped: c.skipped || 0, renamed: c.renamed || 0}));
    // An import that brought another structure along: the links in the texts may follow (A10).
    offerMovedLinks(data.result?.moved_links).catch(() => {});
  } catch (err) {
    stopImportProgress(true);
    toast(err.message, !err.importCancelled);
    rerenderImportArea();
  }
}


async function refreshSafety() {
  try {
    const data = await api('/api/safety', {method:'POST'});
    state.safety = data.safety || state.safety;
    rerenderSafetyAreas();
  } catch (err) { toast(err.message, true); }
}
async function createBackupNow() {
  try {
    await runOperationProgress({title:'Creating backup', message:'Collecting project files …', detail:'Content, settings, media and trash remain fully local.'}, async update => {
      const data = await api('/api/create-backup', {method:'POST', body: JSON.stringify({})});
      update({message:'Adding backup to the overview …', detail:data.result?.file || 'The archive was saved in the backups/ folder.'});
      state.safety = data.safety || state.safety;
      state.safetyPage.backups = 1;
      state.safetyPage.reports = 1;
      rerenderSafetyAreas();
      // The backend answers success with a translated warning when only the
      // report sidecar could not be saved; swallowing it here would be the same
      // silent success the backend was taught not to report.
      if (data.result?.report_warning) toast(data.result.report_warning, true);
      else toast(trf('Backup created: {file}', {file: data.result?.file || tr('done')}));
    });
  } catch (err) { toast(err.message, true); }
}
async function createExportNow(kind) {
  const labels = {project: 'Project', posts: 'Beiträge', pages: 'Seiten'};
  const label = labels[kind] || 'Export';
  const progressTitles = {project:'Exporting project', posts:'Exporting posts', pages:'Exporting pages'};
  try {
    await runOperationProgress({title:progressTitles[kind] || 'Creating export', message:'Compiling the selected data …', detail:'The transport archive is saved locally in the exports/ folder.'}, async update => {
      const data = await api('/api/create-export', {method:'POST', body: JSON.stringify({kind})});
      update({message:'Adding export to the overview …', detail:data.result?.file || 'The archive was created.'});
      state.safety = data.safety || state.safety;
      state.safetyPage.exports = 1;
      state.safetyPage.reports = 1;
      rerenderSafetyAreas();
      // Same rule as for backups: a success that carries the backend's report
      // warning must show it instead of the plain success line.
      if (data.result?.report_warning) toast(data.result.report_warning, true);
      else toast(trf('{label} exported: {file}', {label: tr(label), file: data.result?.file || tr('done')}));
    });
  } catch (err) { toast(err.message, true); }
}
function applyRestoredState(data) {
  clearProjectReplacementUiState();
  state.site = data.site || state.site;
  state.structure = data.structure || state.structure;
  // A restored or imported project can bring a theme the open interface did not
  // know: without it the selection stayed empty and the next settings save
  // replaced the theme by "werkstatt" (W-11). Categories come along as well.
  state.themes = data.themes || state.themes;
  state.themeCatalog = data.theme_catalog || state.themeCatalog;
  state.themeProblems = data.theme_problems || state.themeProblems;
  state.categories = data.categories || state.categories;
  state.posts = data.posts || [];
  state.pages = data.pages || [];
  state.tags = data.tags || [];
  state.media = data.media || [];
  state.trash = data.trash || [];
  state.safety = data.safety || state.safety;
  // What was reported as damaged may be repaired now; the server read it anew (HB-22).
  if (Array.isArray(data.state_errors)) { state.stateErrors = data.state_errors; renderStateWarning(); }
  state.safetyPage.backups = 1;
  state.safetyPage.reports = 1;
  el.customCss.value = data.custom_css || '';
  fillSettings();
  renderStructurePreview();
  renderPosts();
  renderPages();
  renderTags();
  renderMenuEditor();
  renderWidgetEditor();
  renderMedia();
  renderTrash();
  renderSafety();
  rememberSettingsBase();
}
function restoreResultToast(result = {}) {
  // An empty safety_backup is not a missing name, it is the backend saying that
  // nothing could be kept - on the damaged-state path there is no safety ZIP at
  // all. Filling that gap with a word ("created") claimed a copy exists right
  // next to the backend sentence explaining that it does not.
  const safety = result?.safety_backup || '';
  // The backend sentence is the authoritative outcome and arrives already
  // translated. It is the only place that distinguishes a normal safety backup
  // from a damaged previous state that was quarantined instead - composing a
  // generic text here hid exactly that. The interface adds only what the
  // backend does not carry: which copy was kept. Nothing is dropped, because a
  // message the studio swallows is the same silent success the backend was
  // taught not to report; and nothing is repeated, because parts may overlap.
  const parts = [
    result?.message || (safety
      ? trf('Backup restored. Safety backup: {safety}', {safety})
      : tr('Backup restored.')),
    safety ? trf('Kept as: {safety}', {safety}) : '',
    result?.public_message,
    result?.report_warning,
    result?.leftover_workspace_warning,
    result?.damaged_state_warning,
  ];
  const shown = [];
  for (const part of parts) {
    if (part && !shown.some(already => already.includes(part))) shown.push(part);
  }
  return shown.join(' ');
}

async function restoreKnownBackup(name) {
  if (!name) return;
  const settled = await settleUnsavedChanges('Restore with unsaved changes?', 'Restoring loads the project anew. Save the unsaved changes first, or discard them?');
  if (!settled) return;
  const ok = await confirmDialog(
    'Restore backup?',
    trf('Das Backup „{name}“ ersetzt die aktuellen Projektinhalte. Werkstatt erstellt vorher automatisch ein Sicherheitsbackup des jetzigen Zustands.', {name}),
    'Restore backup'
  );
  if (!ok) return;
  const settledNow = await settleBeforeReplacing(settled, 'Restore with unsaved changes?', 'Restoring loads the project anew. Save the unsaved changes first, or discard them?');
  if (!settledNow) return;
  try {
    await runOperationProgress({title:'Restoring backup', message:'Creating a safety backup of the current state …', detail:name}, update => replaceProjectAfterSaves(async () => {
      const data = await api('/api/restore-existing-backup', {method:'POST', body: JSON.stringify({name})});
      update({message:'Loading restored data …', detail:'Updating interface, content and local output.'});
      // A blocked project could not be read back, so the response carries no
      // lists to apply - applying it would blank the studio. Show what happened
      // and what to do instead, and leave the view untouched until it is fixed.
      if (data.blocked) { toast(`${restoreResultToast(data.result)} ${data.blocked}`, true); return; }
      applyRestoredState(data);
      if (settledNow === 'discard') setClean('both');
      toast(restoreResultToast(data.result));
    }));
  } catch (err) { toast(err.message, true); }
}
async function restoreBackupFile(file, input) {
  if (!file) return;
  const settled = await settleUnsavedChanges('Restore with unsaved changes?', 'Restoring loads the project anew. Save the unsaved changes first, or discard them?');
  if (!settled) { if (input) input.value = ''; return; }
  const ok = await confirmDialog(
    'Restore backup?',
    'This replaces the current content, pages, media, settings, trash and CSS with this backup. Werkstatt automatically creates a safety backup of the current state beforehand.',
    'Restore backup'
  );
  if (!ok) { if (input) input.value = ''; return; }
  const settledNow = await settleBeforeReplacing(settled, 'Restore with unsaved changes?', 'Restoring loads the project anew. Save the unsaved changes first, or discard them?');
  if (!settledNow) { if (input) input.value = ''; return; }
  try {
    await runOperationProgress({title:'Transferring backup file', message:'Handing the local ZIP file to Werkstatt …', detail:file.name, mode:'determinate', current:0, total:file.size || 1, delay:120}, update => replaceProjectAfterSaves(async () => {
      const data = await uploadOperationRequest(`/api/restore-backup?filename=${encodeURIComponent(file.name)}`, file, {
        contentType:'application/zip',
        errorText:'Backup could not be restored.',
        onProgress:(loaded, total) => update({mode:'determinate', current:loaded, total:total || file.size || 1, percent:null}),
        onUploadComplete:() => update({mode:'indeterminate', percent:null, message:'Checking and restoring the backup …', detail:'Werkstatt automatically creates a safety backup first.'})
      });
      update({mode:'indeterminate', message:'Loading restored data …', detail:'Updating interface, content and local output.'});
      if (data.blocked) { toast(`${restoreResultToast(data.result)} ${data.blocked}`, true); return; }
      applyRestoredState(data);
      if (settledNow === 'discard') setClean('both');
      toast(restoreResultToast(data.result));
    }));
  } catch (err) {
    toast(err.message, true);
  } finally {
    if (input) input.value = '';
  }
}

// The entries of the trash by kind and file: as this window has them, and as it drew them last (renderTrash) -
// what the reader saw of it. An answer to a request of this window can bring a newer list than the one drawn.
function trashEntriesNow() { return (state.trash || []).map(item => ({kind: item.kind, trash_file: item.trash_file})); }
let trashShown = null;
function renderTrash() {
  const panel = el.trashPanel;
  if (!panel) return;
  trashShown = trashEntriesNow();
  const term = state.trashSearch || '';
  const type = state.trashType || 'all';
  let items = (state.trash || []).filter(item => {
    return (type === 'all' || item.kind === type) && (!term || trashSearchText(item).includes(term.toLowerCase()));
  });
  items = sortItems(items, state.trashSort);
  const visibleKeys = items.map(trashKey).filter(Boolean);
  setSelectedTrashKeys(selectedTrashKeys().filter(key => (state.trash || []).some(item => trashKey(item) === key)));
  const selected = selectedTrashKeys();
  const allVisibleSelected = visibleKeys.length > 0 && visibleKeys.every(key => selected.includes(key));
  // Restore is offered only for entries that can come back: not for tags and categories of an earlier version (AP-129).
  const bulkBar = selected.length ? `<div class="bulk-actions" role="region" aria-label="Bulk actions">
    <strong>${trf('{n} selected', {n: selected.length})}</strong>
    ${restorableTrashKeys(selected).length ? '<button type="button" data-trash-bulk-restore>Restore</button>' : ''}
    <button type="button" class="danger" data-trash-bulk-purge>Delete permanently</button>
    <button type="button" data-trash-clear-selection>Clear selection</button>
  </div>` : '';
  panel.innerHTML = `<section class="trash-workspace">
    <div class="workspace-head">
      <div><strong>Trash</strong><span>${trf('Manage deleted entries · {label}', {label: trf('{shown} of {total} entries', {shown: items.length, total: (state.trash || []).length})})}</span></div>
      <div class="workspace-actions"><button id="trashRefresh" type="button">Refresh</button><button id="trashEmpty" type="button" class="danger">Empty trash</button></div>
    </div>
    <p class="workspace-note">Deleted posts, pages, media, menu items and widgets are placed here first. You can restore or permanently delete them. Tags and categories are deleted for good; entries an earlier version put here can only be deleted permanently.</p>
    <div class="overview-toolbar">
      <input id="trashSearch" type="search" value="${escapeHtml(term)}" placeholder="Search trash">
      <select id="trashType" aria-label="Filter by type">
        <option value="all"${type === 'all' ? ' selected' : ''}>All types</option>
        <option value="post"${type === 'post' ? ' selected' : ''}>Posts</option>
        <option value="page"${type === 'page' ? ' selected' : ''}>Pages</option>
        <option value="media"${type === 'media' ? ' selected' : ''}>Media</option>
        <option value="tag"${type === 'tag' ? ' selected' : ''}>Tags</option>
        <option value="category"${type === 'category' ? ' selected' : ''}>Categories</option>
        <option value="menu"${type === 'menu' ? ' selected' : ''}>Menu items</option>
        <option value="widget"${type === 'widget' ? ' selected' : ''}>Widgets</option>
        <option value="metadata"${type === 'metadata' ? ' selected' : ''}>Damaged data</option>
      </select>
    </div>
    ${bulkBar}
    <div class="trash-header">
      <label class="row-select row-select-head" title="Select all visible"><input id="trashSelectAll" type="checkbox"${allVisibleSelected ? ' checked' : ''}><span class="sr-only">Select all visible entries</span></label>
      ${trashSortButton('kind_label', 'Type')}
      ${trashSortButton('title', 'Title')}
      ${trashSortButton('slug', 'Slug')}
      ${trashSortButton('deleted_at', 'Deleted at')}
      ${trashSortButton('status', 'Status')}
      <span class="actions-heading">⋯</span>
    </div>
    <div class="trash-list">
      ${items.length ? items.map(trashRow).join('') : emptyState((state.trash || []).length ? 'No results' : 'Trash is empty', (state.trash || []).length ? 'Adjust search or type filter.' : 'Deleted content appears here first and can be restored.')}
    </div>
  </section>`;
  const search = panel.querySelector('#trashSearch');
  if (search) search.addEventListener('input', ev => {
    const caret = ev.target.selectionStart ?? ev.target.value.length;
    state.trashSearch = ev.target.value;
    renderTrash();
    const nextSearch = el.trashPanel?.querySelector('#trashSearch');
    if (nextSearch) {
      nextSearch.focus();
      try { nextSearch.setSelectionRange(caret, caret); } catch {}
    }
  });
  const typeField = panel.querySelector('#trashType');
  if (typeField) typeField.addEventListener('change', ev => { state.trashType = ev.target.value; renderTrash(); });
  panel.querySelector('#trashSelectAll')?.addEventListener('change', ev => { setSelectedTrashKeys(ev.target.checked ? visibleKeys : []); renderTrash(); });
  panel.querySelectorAll('[data-trash-select-row]').forEach(input => input.addEventListener('change', ev => {
    const set = new Set(selectedTrashKeys());
    const key = ev.target.dataset.trashSelectRow || '';
    ev.target.checked ? set.add(key) : set.delete(key);
    setSelectedTrashKeys(Array.from(set));
    renderTrash();
  }));
  panel.querySelector('[data-trash-clear-selection]')?.addEventListener('click', () => { setSelectedTrashKeys([]); renderTrash(); });
  panel.querySelector('[data-trash-bulk-restore]')?.addEventListener('click', bulkRestoreTrash);
  panel.querySelector('[data-trash-bulk-purge]')?.addEventListener('click', bulkPurgeTrash);
  panel.querySelectorAll('[data-trash-sort]').forEach(btn => btn.addEventListener('click', () => {
    const key = btn.dataset.trashSort;
    state.trashSort = {key, dir: state.trashSort.key === key && state.trashSort.dir === 'asc' ? 'desc' : 'asc'};
    renderTrash();
  }));
  panel.querySelectorAll('[data-trash-restore]').forEach(btn => btn.addEventListener('click', () => restoreTrashItem(btn.dataset.trashKind, btn.dataset.trashFile)));
  panel.querySelectorAll('[data-trash-purge]').forEach(btn => btn.addEventListener('click', () => purgeTrashItem(btn.dataset.trashKind, btn.dataset.trashFile)));
  const refresh = panel.querySelector('#trashRefresh');
  if (refresh) refresh.addEventListener('click', refreshTrash);
  const empty = panel.querySelector('#trashEmpty');
  if (empty) empty.addEventListener('click', emptyTrash);
  setupActionMenus(panel);
}
function trashRow(item) {
  const kind = escapeHtml(item.kind || '');
  const file = escapeHtml(item.trash_file || '');
  const status = escapeHtml(displayStatusLabel(item.status || ''));
  const restoreButton = item.restorable === false ? `<button type="button" disabled title="${['tag', 'category'].includes(item.kind) ? 'Tags and categories can no longer be restored. Delete the entry permanently.' : 'Damaged or unsafe files can only be deleted permanently.'}">Cannot be restored</button>` : `<button type="button" data-trash-restore data-trash-kind="${kind}" data-trash-file="${file}">Restore</button>`;
  return `<div class="trash-row">
    ${trashSelectionCell(item)}
    <div><span class="pill">${escapeHtml(item.kind_label || '')}</span></div>
    <div><strong>${userHtml(item.title || '(untitled)')}</strong></div>
    <div><code>${userHtml(item.slug || '')}</code></div>
    <div><span>${userHtml(trashDeletedAtLabel(item))}</span></div>
    <div><span>${status}</span></div>
    <div class="overview-actions compact-actions"><details class="action-menu">
      <summary aria-label="Actions">⋯</summary>
      <div class="action-menu-popover">
        ${restoreButton}
        <button type="button" class="danger" data-trash-purge data-trash-kind="${kind}" data-trash-file="${file}">Delete permanently</button>
      </div>
    </details></div>
  </div>`;
}

async function refreshTrash() {
  try {
    const data = await api('/api/trash', {method:'POST', body:'{}'});
    state.trash = data.trash || [];
    renderTrash();
  } catch (err) { toast(err.message, true); }
}
// The files a restored post or page shows that are not there (W109-05), as the server named them.
function restoredEntryMedia(item) { return [...(item?.media_in_trash || []), ...(item?.media_missing || [])]; }
// Said from the state after the restore: a file taken back in the same step is not named, one in the trash
// is told apart from one that is gone. Used by the single and the bulk restore alike.
function mediaStillAwayText(urls, several = false) {
  const named = [...new Set(urls || [])];
  if (!named.length) return '';
  const present = new Set((state.media || []).map(media => media.url));
  const trashed = new Set((state.trash || []).filter(entry => entry.kind === 'media').map(entry => entry.url));
  const away = named.filter(url => !present.has(url));
  const fileNames = list => list.map(url => String(url).split('/').pop()).join(', ');
  const inTrash = away.filter(url => trashed.has(url));
  const missing = away.filter(url => !trashed.has(url));
  return [
    ...(inTrash.length ? [trf(several ? 'These files of the restored entries are still in the trash: {names}. You can restore them there.' : 'These files of the entry are still in the trash: {names}. You can restore them there.', {names: fileNames(inTrash)})] : []),
    ...(missing.length ? [trf(several ? 'These files of the restored entries are missing: {names}.' : 'These files of the entry are missing: {names}.', {names: fileNames(missing)})] : []),
  ].join(' ');
}
async function restoreTrashItem(kind, trashFile) {
  try {
    const data = await api('/api/restore-trash', {method:'POST', body: JSON.stringify({kind, trash_file: trashFile})});
    state.posts = data.posts || state.posts;
    state.pages = data.pages || state.pages;
    state.tags = data.tags || state.tags;
    state.media = data.media || state.media;
    state.site = data.site || state.site;
    state.trash = data.trash || [];
    invalidateDerivedChecks(false);
    renderTrash(); renderPosts(); renderPages(); renderTags(); renderMenuEditor(true); renderWidgetEditor(true); renderMedia(); renderStructurePreview();
    const unclear = data.item?.not_assigned || [];
    // A file whose old name no file may have comes back under a cleaned one, and says so (WS-13).
    const restored = data.item?.renamed_from ? trf('Restored as {name}: the old name cannot be used.', {name: data.item.title}) : 'Entry restored.';
    const files = mediaStillAwayText(restoredEntryMedia(data.item));
    const said = unclear.length ? notAssignedText(restored, unclear) : tr(restored);
    toast(files ? `${said} ${files}` : said, Boolean(unclear.length || data.item?.renamed_from || files));
  } catch (err) { toast(err.message, true); }
}
// A tag or category from an earlier version may name a post by an address an
// active post and one in the trash both hold. It is not guessed (UFG01).
function notAssignedText(done, titles) {
  return `${tr(done)} ${trf('The trash can no longer tell which of these posts the entry belonged to, so none of them got it back: {titles}. Add it to the right post in the editor.', {titles: titles.join(', ')})}`;
}
async function purgeTrashItem(kind, trashFile) {
  if (!(await confirmDialog('Delete permanently?', 'This entry will be permanently deleted. This cannot be undone.', 'Delete permanently'))) return;
  try {
    const data = await api('/api/purge-trash', {method:'POST', body: JSON.stringify({kind, trash_file: trashFile})});
    purgedHere.add(trashEntryKey({kind, trash_file: trashFile}));
    state.trash = data.trash || [];
    renderTrash(); renderMenuEditor(true); renderWidgetEditor(true);
    toast('Entry permanently deleted.');
  } catch (err) { toast(err.message, true); }
}
async function emptyTrash() {
  if (!(state.trash || []).length) return;
  const seen = trashShown || trashEntriesNow();
  if (!(await confirmDialog('Empty trash?', 'All entries in the trash will be permanently deleted.', 'Empty trash'))) return;
  try {
    // What another window moved to the trash since this list was drawn was never shown here: emptied with the
    // rest, it was deleted for good unseen (AP-39). Looked up by this window first and emptied with a second
    // request, an entry that came between the two went all the same (AP-43): the server gets what was drawn
    // here, and compares and empties in one step.
    const data = await api('/api/empty-trash', {method:'POST', body: JSON.stringify({kind:'all', seen})});
    state.trash = data.trash || [];
    if (data.refused) { renderTrash(); toast('The trash was changed in another window meanwhile. Nothing was deleted. Check the list and empty the trash again.', true); return; }
    // What this window showed and another one brought back meanwhile was not deleted here: the answer names what was.
    (data.purged || []).forEach(item => purgedHere.add(trashEntryKey(item)));
    renderTrash(); renderMenuEditor(true); renderWidgetEditor(true);
    toast(data.count === 1 ? trf('1 entry permanently deleted.') : trf('{n} entries permanently deleted.', {n: data.count || 0}));
  } catch (err) { toast(err.message, true); }
}

// Menu and widget rows are settings the reader may not have saved yet. Entry
// saves, the trash and bulk actions draw them again with keepChanged, because
// the server can change links to pages meanwhile. Each list remembers the rows
// it showed, the items it drew them from, and each row its item.
const shownSettingsRows = new WeakMap();
const shownListItems = new WeakMap();
// Which of the items a list was drawn from went to the trash since, until its rows are drawn again: with
// input typed meanwhile they are not drawn at once, and what they were drawn from still holds the row (AP-7).
const trashedSources = new WeakMap();
function rememberTrashedSource(listEl, source) { if (Number.isInteger(source)) trashedSources.set(listEl, new Set([...(trashedSources.get(listEl) || []), source])); }
const rowSources = new WeakMap();
// Why the server no longer has a row, as far as this window knows it for itself. The trash names the rows that
// lie in it (trash_rows_shown); which of its entries this window put there or deleted for good, only the window
// knows - by kind and file of the entry. What a reader did here needs no word about another window (ES-1).
const trashedContentHere = new Set();
const purgedHere = new Set();
// Menu rows that went for good with a tag or category this window deleted (list and id, as its question named
// them): they went with what they led to, as with the trash before (ES-1, AP-36) - with the link untouched the row
// goes, with a link typed anew it is a row of its own. Held instead, the next save of the menu was refused with a
// word about another window, in one window alone (ES-19).
const takenRowsHere = new Set();
let taxonomyQuestionShown = null;
function trashEntryKey(item) { return `${item?.kind} ${item?.trash_file}`; }
// After this window moved a page, post, tag or category to the trash: the entries the server made for it, as its
// answer names them (trashed_by). Looked up by slug or title among the entries new to this window, the entry of
// another window counted as made here (AP-41).
function noteTrashedHere(made) { for (const item of Array.isArray(made) ? made : []) trashedContentHere.add(trashEntryKey(item)); }
// A menu row whose link was typed anew while the link it had went to the trash with its page, post, tag or
// category: the entry of the trash it went with. Such a row is still that row, and the next save brings it back.
const releasedRows = new WeakMap();
// What a row that lost its item showed for it last, and the fields of the project's own that item had.
const rowDrawn = new WeakMap();
const rowOwnFields = new WeakMap();
function settingsListKey(listEl) { return listEl === el.widgetList ? 'widgets' : listEl === el.footerMenuList ? 'footer_menu' : listEl === el.widgetMenuList ? 'widget_menu' : 'menu'; }
// Where the rows of a list lie in the trash: put there by their button (in whichever window), or gone with what
// they led to - then with the entry they went with. By list: rows of two menus may carry the same id (AP-38).
function trashedRowsOf(listKey) {
  const byButton = new Set();
  const withContent = new Map();
  const positions = new Map();
  for (const item of state.trash || []) {
    if ((item.kind === 'menu' || item.kind === 'widget') && item.werkstatt_row && item.werkstatt_list === listKey) byButton.add(item.werkstatt_row);
    if (Array.isArray(item.werkstatt_places)) {
      for (const place of item.werkstatt_places) {
        if (Array.isArray(place) && place[0] === listKey && Number.isInteger(place[2])) {
          positions.set(place[1], {rank: place[2], next: place[3]});
        }
      }
    }
    for (const pair of Array.isArray(item.werkstatt_rows) ? item.werkstatt_rows : []) if (pair[0] === listKey && !withContent.has(pair[1])) withContent.set(pair[1], trashEntryKey(item));
  }
  return {byButton, withContent, positions};
}
// Each row has an id: the one its item came with from the server, or a new one for a row added here. It
// is sent with the row, and the server knows by it which row this is - renamed, moved or standing beside
// one that says the same. Told by text and place, rows were taken for one another (AP-14, AP-16). It
// travels as werkstatt_row: a field named id may be the project's own (AP-22).
const rowIds = new WeakMap();
function rowIdFor(item) {
  return typeof item?.werkstatt_row === 'string' && /^[A-Za-z0-9_-]{1,40}$/.test(item.werkstatt_row) ? item.werkstatt_row : `n${Date.now().toString(36)}${Math.random().toString(36).slice(2, 12)}`;
}
// What a list shows: its rows by their ids, in their order, and what their fields say. By the fields alone, two
// rows that say the same could be swapped and the list counted as untouched: it was drawn anew from the
// server at the next occasion, and the order chosen was gone (AP-32).
function settingsRowsValue(listEl) { return JSON.stringify([Array.from(listEl.children, row => rowIds.get(row) || ''), Array.from(listEl.querySelectorAll('input, select, textarea')).map(editorFieldValue)]); }
function settingsRowsChanged(listEl) {
  if (shownSettingsRows.get(listEl) !== settingsRowsValue(listEl)) return true;
  // Typing the original address again restores the field snapshot, but the
  // held row still needs reconciling with its target before it leaves the UI.
  return Array.from(listEl.querySelectorAll('.menu-row')).some(row => releasedRows.has(row));
}
// What a row shows for an item, field by field, as addMenuRow and addWidgetRow
// fill it in.
function sameRowId(a, b) { return a?.werkstatt_row && b?.werkstatt_row ? (a.werkstatt_row === b.werkstatt_row ? 2 : 0) : null; }
const SETTINGS_ROW_KINDS = {
  // Rows are matched by text and link first, by text alone after that: the
  // server never changes a text, but moves links, and two rows may share a
  // text (G2). Where both carry an id, the id says it (sameRowId).
  menu: {row: '.menu-row', fields: ['label', 'url', 'enabled', 'new_window', ...MENU_REL_VALUES.map(value => `rel_${value}`)], same: (a, b) => sameRowId(a, b) ?? (String(a?.label || '') !== String(b?.label || '') ? 0 : String(a?.url || '') === String(b?.url || '') ? 2 : 1),
    shows: item => ({label: item?.label || '', url: item?.url || '', enabled: (item?.enabled || 'yes') !== 'no', ...menuOptionsShown(item)}),
    gone: (row, was) => row.querySelector('[data-field="url"]').value === was.url,
    add: (item, listEl) => addMenuRow(item, listEl), refresh: listEl => refreshMenuRowOrderButtons(listEl)},
  widget: {row: '.widget-row', fields: ['type', 'title', 'count', 'text', 'menu_key', 'enabled'], same: (a, b) => sameRowId(a, b) ?? (JSON.stringify(SETTINGS_ROW_KINDS.widget.shows(a)) === JSON.stringify(SETTINGS_ROW_KINDS.widget.shows(b)) ? 1 : 0),
    shows: item => ({type: item?.type || 'text', title: item?.title || '', count: item?.count || '', text: item?.text || '', menu_key: item?.menu_key || 'widget', enabled: (item?.enabled || 'no') !== 'no'}),
    gone: (row, was) => SETTINGS_ROW_KINDS.widget.fields.every(name => editorFieldValue(row.querySelector(`[data-field="${name}"]`)) === was[name]),
    add: item => addWidgetRow(item), refresh: () => refreshWidgetRowOrderButtons()},
};
function rememberDrawnRows(listEl, kind, items) {
  const rows = Array.from(listEl.querySelectorAll(SETTINGS_ROW_KINDS[kind].row));
  rows.forEach((row, index) => rowSources.set(row, index));
  shownListItems.set(listEl, JSON.parse(JSON.stringify(items)));
  trashedSources.delete(listEl);
  shownSettingsRows.set(listEl, settingsRowsValue(listEl));
}
// The items both lists hold in the same order, matched so that the sum of
// same(old, new) is highest: for each item of the new list the index it had
// in the old one, or -1. A full match (2) counts more than any number of
// matches by text alone (1) together: weighed 2 against 1, two of these
// outweighed one full match, and a typed text went to the wrong link
// (N3B-03).
function alignedRows(before, after, same) {
  const full = Math.min(before.length, after.length) + 1;
  const weigh = (a, b) => { const score = same(a, b); return score >= 2 ? full : score; };
  const best = Array.from({length: before.length + 1}, () => new Array(after.length + 1).fill(0));
  for (let i = before.length - 1; i >= 0; i -= 1) for (let j = after.length - 1; j >= 0; j -= 1) {
    const score = weigh(before[i], after[j]);
    best[i][j] = Math.max(best[i + 1][j], best[i][j + 1], score > 0 ? score + best[i + 1][j + 1] : 0);
  }
  const pairs = new Array(after.length).fill(-1);
  for (let i = 0, j = 0; i < before.length && j < after.length;) {
    const score = weigh(before[i], after[j]);
    if (score > 0 && best[i][j] === score + best[i + 1][j + 1]) { pairs[j] = i; i += 1; j += 1; } else if (best[i + 1][j] >= best[i][j + 1]) i += 1; else j += 1;
  }
  return pairs;
}
// Where every item of both lists carries its id, an item is the one with its
// id, wherever it stands by now. Matched in their order only (alignedRows),
// two rows another window had swapped could not both be found: the one typed
// in went as a row the server had taken out, or stayed beside a new row for
// itself, and the next save wrote the list without the text typed (AP-26).
function pairedRows(before, after, same) {
  const idOf = item => typeof item?.werkstatt_row === 'string' ? item.werkstatt_row : '';
  if (!before.every(idOf) || !after.every(idOf)) return alignedRows(before, after, same);
  const places = new Map();
  before.forEach((item, index) => { if (!places.has(idOf(item))) places.set(idOf(item), index); });
  return after.map(item => { const source = places.get(idOf(item)); places.delete(idOf(item)); return source ?? -1; });
}
// A list with unsaved rows takes over what the server changed since it was
// drawn, row by row. A field typed in stays as typed; an untouched field
// follows the server, so a link the server moved moves here too. A row the
// server took out goes - unless it was typed in. Then it stays, and so does
// the item it was drawn from, at its place among the others: the next save
// sends a row changed here that the server no longer has, and the server
// says so, as it does without this step. Taken out of what the list was
// drawn from, that save was accepted instead: a text typed was gone without a
// word, and a row with a link or a widget typed in stood in the list again
// though the row another window had removed lay in the trash (AP-30) - or
// was deleted for good there (AP-35). Two things a reader does in this one
// window are no such conflict. A row this window itself moved to the trash
// is left as before (its button took the version from before). And a menu
// row that went with its page, post, tag or category: with its link
// untouched it goes, if this window moved that to the trash itself (ES-1);
// with its link typed anew it stays and is held too - the server brings it
// back with the next save, as the row it is (releasedRows, AP-36, AP-37),
// and should this window delete what it led to for good meanwhile, it is a
// row of its own from then on.
// A row the server put back comes in next to the rows it stands next to
// there. Rows added here stay. Before, the whole list was kept, and the next
// settings save wrote dead links back or dropped restored ones (NTG-R1). The
// rows stand in the order of the server, unless they were sorted here since
// they were drawn: that order is unsaved input like a text typed.
function followServerFields(row, spec, was, now) {
  for (const name of spec.fields) {
    const field = row.querySelector(`[data-field="${name}"]`);
    if (!field || editorFieldValue(field) !== was[name] || was[name] === now[name]) continue;
    if (field.type === 'checkbox') field.checked = now[name]; else field.value = now[name];
  }
}
function takeServerRows(listEl, kind, items) {
  const spec = SETTINGS_ROW_KINDS[kind];
  const before = shownListItems.get(listEl) || [];
  const after = Array.isArray(items) ? items : [];
  const pairs = pairedRows(before, after, spec.same);
  const rowFor = new Map();
  const bySource = new Map();
  for (const row of listEl.querySelectorAll(spec.row)) if (rowSources.has(row)) bySource.set(rowSources.get(row), row);
  const paired = new Set(pairs);
  const drawnOrder = Array.from(bySource.keys()).filter(source => paired.has(source));
  const sortedHere = drawnOrder.some((source, index) => index > 0 && source < drawnOrder[index - 1]);
  const placeOf = new Map();
  pairs.forEach((source, index) => {
    const row = bySource.get(source);
    if (source < 0 || !row) return;
    followServerFields(row, spec, spec.shows(before[source]), spec.shows(after[index]));
    placeOf.set(source, index);
    if (after[index]?.werkstatt_row) rowIds.set(row, after[index].werkstatt_row);
    releasedRows.delete(row);
    rowFor.set(index, row);
  });
  const trashedHere = trashedSources.get(listEl) || new Set();
  const {byButton, withContent, positions} = trashedRowsOf(settingsListKey(listEl));
  const held = [];
  bySource.forEach((row, source) => {
    if (paired.has(source)) return;
    const was = spec.shows(before[source]);
    const typed = spec.fields.some(name => { const field = row.querySelector(`[data-field="${name}"]`); return Boolean(field) && editorFieldValue(field) !== was[name]; });
    const id = before[source]?.werkstatt_row;
    const entry = withContent.get(id) || '';
    const linkTyped = !spec.gone(row, was);
    const takenMine = Boolean(id) && !entry && !byButton.has(id) && takenRowsHere.has(`${settingsListKey(listEl)} ${id}`);
    const wentWithMine = (Boolean(entry) && !linkTyped && trashedContentHere.has(entry)) || (takenMine && !linkTyped);
    const freed = (!entry && !byButton.has(id) && releasedRows.has(row) && purgedHere.has(releasedRows.get(row))) || (takenMine && linkTyped);
    if (typed && !trashedHere.has(source) && !wentWithMine && !freed) {
      if (entry && linkTyped) releasedRows.set(row, entry);
      held.push({row, source, item: before[source]});
      return;
    }
    if (wentWithMine && releasedRows.get(row) === entry) {
      const item = menuItemFromRow(row);
      leftOutWithTarget.push(item.label || item.url);
    }
    if (freed) rowOwnFields.set(row, Object.fromEntries(Object.entries(before[source] || {}).filter(([name]) => !['label', 'url', 'enabled', 'new_window', 'rel'].includes(name) && !name.startsWith('werkstatt_'))));
    releasedRows.delete(row);
    rowSources.delete(row);
    rowDrawn.set(row, before[source]);
    if (spec.gone(row, was)) row.remove();
  });
  // A row that stayed here without its item (typed in after its own trash button took it, or a row of its own
  // by now) is that row again when the server brings back a row with its id, and its untouched fields follow the
  // server: drawn anew beside it, the list held the row twice under one id, and the next save made one of them a
  // new row (ES-2); taken as it stood, it wrote its older text over the one another window had saved (AP-36).
  const stayed = new Map();
  for (const row of listEl.querySelectorAll(spec.row)) if (!rowSources.has(row) && !held.some(one => one.row === row) && rowIds.get(row)) stayed.set(rowIds.get(row), row);
  pairs.forEach((source, index) => {
    if (source >= 0 && bySource.get(source)) return;
    const back = stayed.get(after[index]?.werkstatt_row);
    if (back) {
      stayed.delete(after[index].werkstatt_row);
      if (rowDrawn.has(back)) followServerFields(back, spec, spec.shows(rowDrawn.get(back)), spec.shows(after[index]));
      rowDrawn.delete(back); rowOwnFields.delete(back);
      rowFor.set(index, back);
      return;
    }
    const row = spec.add(after[index], listEl);
    let neighbour = null;
    for (let other = index - 1; other >= 0 && !neighbour; other -= 1) neighbour = rowFor.get(other) || null;
    if (neighbour) neighbour.after(row);
    else {
      for (let other = index + 1; other < after.length && !neighbour; other += 1) neighbour = rowFor.get(other) || null;
      if (neighbour) neighbour.before(row);
    }
    rowFor.set(index, row);
  });
  // What the list is drawn from now: the rows of the server in their order, and each held item before the item
  // it stood before. Put behind them all, a held row counted as sorted anew in this window at the next save.
  const heldBefore = new Map();
  const heldLast = [];
  const serverIndexes = new Map(after.map((item, index) => [item?.werkstatt_row, index]));
  function heldRank(one) { return positions.get(one.item?.werkstatt_row)?.rank ?? one.source; }
  for (const one of held.sort((a, b) => heldRank(a) - heldRank(b))) {
    const position = positions.get(one.item?.werkstatt_row);
    let next = -1;
    if (position && (!position.next || serverIndexes.has(position.next))) {
      next = serverIndexes.get(position.next) ?? -1;
    } else {
      for (let other = one.source + 1; other < before.length && next < 0; other += 1) if (placeOf.has(other)) next = placeOf.get(other);
    }
    if (next < 0) heldLast.push(one); else heldBefore.set(next, [...(heldBefore.get(next) || []), one]);
  }
  // The list shows a held row at that place too, with the rows added behind it. Left behind the row it stood
  // behind, it stood elsewhere once another window had moved that row away: the list counted as sorted here, and
  // the next save put the row where this form had it, not where the order saved last has it (ES-5). A held row
  // this window itself moved stays where it was put: that is sorting here, and the save says so.
  const places = new Map(rowFor);
  heldBefore.forEach((ones, next) => ones.forEach((one, index) => places.set(next - 1 + (index + 1) / (ones.length + 1), one.row)));
  heldLast.forEach((one, index) => places.set(after.length + index, one.row));
  const heldSources = new Set(held.map(one => one.source));
  const heldOrder = Array.from(bySource.keys()).filter(source => paired.has(source) || heldSources.has(source));
  const heldMoved = heldOrder.some((source, index) => index > 0 && source < heldOrder[index - 1]);
  if (!sortedHere) followServerOrder(listEl, spec.row, heldMoved ? rowFor : places);
  const drawnFrom = [];
  const hold = one => { rowSources.set(one.row, drawnFrom.length); drawnFrom.push(one.item); };
  after.forEach((item, index) => {
    (heldBefore.get(index) || []).forEach(hold);
    if (rowFor.get(index)) rowSources.set(rowFor.get(index), drawnFrom.length);
    drawnFrom.push(item);
  });
  heldLast.forEach(hold);
  shownListItems.set(listEl, JSON.parse(JSON.stringify(drawnFrom)));
  trashedSources.delete(listEl);
  if (kind === 'widget') listEl.querySelectorAll(spec.row).forEach(row => updateWidgetRowControls(row));
  spec.refresh(listEl);
}
// Before a save: a held menu row whose link is the old one again goes after all, if this window itself moved what
// it led to to the trash - the link typed anew was all that kept it. Sent as it stood, a text typed into it made the
// save a conflict with another window, in a window alone (ES-1). The next message names it (toast, ES-4).
function dropRowsGoneWithTheirTarget() {
  for (const listEl of [el.menuList, el.footerMenuList, el.widgetMenuList]) {
    const drawn = shownListItems.get(listEl) || [];
    for (const row of Array.from(listEl.querySelectorAll('.menu-row'))) {
      const source = rowSources.get(row);
      if (!releasedRows.has(row) || !trashedContentHere.has(releasedRows.get(row)) || !drawn[source] || !SETTINGS_ROW_KINDS.menu.gone(row, SETTINGS_ROW_KINDS.menu.shows(drawn[source]))) continue;
      rememberTrashedSource(listEl, source);
      leftOutWithTarget.push(menuItemFromRow(row).label || menuItemFromRow(row).url);
      releasedRows.delete(row); rowSources.delete(row); row.remove();
    }
    refreshMenuRowOrderButtons(listEl);
  }
}
// The rows of a list in the order their items have on the server (rowFor: row
// by place there; a row kept though the server took it out has the place
// between them that takeServerRows gives it). A row without one - added
// here - stays behind the row it stands behind. Only rows out of place are
// moved, each behind the one before it.
function followServerOrder(listEl, selector, rowFor) {
  const place = new Map(Array.from(rowFor, ([index, row]) => [row, index]));
  const first = [];
  const groups = [];
  for (const row of listEl.querySelectorAll(selector)) {
    if (place.has(row)) groups.push([place.get(row), [row]]); else (groups.length ? groups[groups.length - 1][1] : first).push(row);
  }
  const wanted = first.concat(...groups.sort((a, b) => a[0] - b[0]).map(group => group[1]));
  const focused = document.activeElement;
  wanted.forEach((row, index) => {
    const now = Array.from(listEl.querySelectorAll(selector));
    if (now[index] === row) return;
    if (index === 0) now[0].before(row); else wanted[index - 1].after(row);
  });
  if (focused && focused !== document.activeElement && focused.isConnected && typeof focused.focus === 'function') focused.focus();
}
// After a save the server holds what was sent. Rows typed in while it ran
// stay as they are, but count from the rows sent on, or the next change from
// the server would take a row saved with a new text for a new row. From the
// rows SENT (``site`` is what the save sent), not from what the server holds
// by now: that may be the change of another window to a row these rows do
// not show, and the next save here wrote the older row back over it (AP-15).
function rememberSavedRows(sentRows, site) {
  for (const [listEl, kind, key, rows] of sentRows) {
    const items = Array.isArray(site?.[key]) ? site[key] : null;
    if (!items || items.length !== rows.length) continue;
    for (const row of listEl.querySelectorAll(SETTINGS_ROW_KINDS[kind].row)) rowSources.delete(row);
    rows.forEach((row, index) => { if (row.isConnected) rowSources.set(row, index); releasedRows.delete(row); rowDrawn.delete(row); });
    shownListItems.set(listEl, JSON.parse(JSON.stringify(items)));
    trashedSources.delete(listEl);
  }
}
function sentSettingsRows() {
  const complete = listEl => Array.from(listEl.querySelectorAll('.menu-row')).filter(row => { const item = menuItemFromRow(row); return item.label && item.url; });
  return [[el.menuList, 'menu', 'menu', complete(el.menuList)], [el.footerMenuList, 'menu', 'footer_menu', complete(el.footerMenuList)], [el.widgetMenuList, 'menu', 'widget_menu', complete(el.widgetMenuList)],
    [el.widgetList, 'widget', 'widgets', Array.from(el.widgetList.querySelectorAll('.widget-row')).filter(row => { const item = widgetItemFromRow(row); return item.title || item.type; })]];
}
// A trash button removes its row once the server has answered. From the click
// until then its list is not drawn again, by no action and no save, so the
// row stays the one clicked. The button waits in the settings queue and takes
// the row's place and fields only when its turn comes, as its save sends
// them. A row changed after that stays as typed; the trash has the version
// from before.
const trashingRows = new WeakMap();
function settingsRowValue(row) { return JSON.stringify(Array.from(row.querySelectorAll('input, select, textarea')).map(editorFieldValue)); }
function startTrashingRow(listEl, row) {
  const mark = {row, value: ''};
  trashingRows.set(listEl, [...(trashingRows.get(listEl) || []), mark]);
  return mark;
}
function listIsTrashing(listEl) { return (trashingRows.get(listEl) || []).length > 0; }
function removeTrashedRow(mark) {
  if (mark.row.isConnected && settingsRowValue(mark.row) === mark.value) mark.row.remove();
}
function forgetTrashingRow(listEl, mark) {
  trashingRows.set(listEl, (trashingRows.get(listEl) || []).filter(other => other !== mark));
}
function renderMenuEditor(keepChanged = false) {
  for (const [listEl, items] of [[el.menuList, state.site.menu], [el.footerMenuList, state.site.footer_menu], [el.widgetMenuList, state.site.widget_menu]]) {
    if (listIsTrashing(listEl)) continue;
    if (keepChanged && settingsRowsChanged(listEl)) { takeServerRows(listEl, 'menu', items); continue; }
    listEl.innerHTML = '';
    for (const item of (Array.isArray(items) ? items : [])) addMenuRow(item, listEl);
    rememberDrawnRows(listEl, 'menu', Array.isArray(items) ? items : []);
  }
}
function markSettingsDirtyOnRow(row) { row.querySelectorAll('input, select, textarea').forEach(field => field.addEventListener('input', () => setDirty(true, 'settings'))); }
function menuKeyForList(listEl) {
  if (listEl === el.footerMenuList) return 'footer';
  if (listEl === el.widgetMenuList) return 'widget';
  return 'header';
}
function menuItemFromRow(row) {
  return {...(rowOwnFields.get(row) || {}), label: row.querySelector('[data-field="label"]').value.trim(), url: row.querySelector('[data-field="url"]').value.trim(), enabled: row.querySelector('[data-field="enabled"]').checked ? 'yes' : 'no', ...menuRowOptions(row), werkstatt_row: rowIds.get(row)};
}
// The place of a row in the saved menu. Saving keeps only rows with a text and
// a link (collectMenu), so rows without them are not counted (N-02).
function savedMenuRowIndex(listEl, row) {
  return Array.from(listEl.querySelectorAll('.menu-row')).filter(candidate => {
    const item = menuItemFromRow(candidate);
    return item.label && item.url;
  }).indexOf(row);
}
// Werkstatt refused a menu or widget trash request because the row changed
// meanwhile, for example in another window. Without unsaved input the lists are
// drawn from the saved settings again; the rows on screen are outdated, and
// saving them would bring back the old row and drop rows saved meanwhile
// (N01-R2).
async function settingsRowsAfterRefusal() {
  if (state.settingsDirty) return;
  try {
    const fresh = await api('/api/state');
    // Input typed while the settings were read stays, unsaved (N01-R3).
    if (state.settingsDirty) return;
    state.site = fresh.site || state.site;
    state.trash = fresh.trash || state.trash;
  } catch (err) { return; }
  renderMenuEditor(); renderWidgetEditor(); renderTrash();
  setClean('settings');
}
function refreshMenuRowOrderButtons(listEl) {
  const rows = Array.from(listEl.querySelectorAll('.menu-row'));
  rows.forEach((row, index) => {
    const up = row.querySelector('[data-action="move-up"]');
    const down = row.querySelector('[data-action="move-down"]');
    if (up) up.disabled = index === 0;
    if (down) down.disabled = index === rows.length - 1;
  });
}
function moveMenuRow(row, listEl, direction) {
  if (direction < 0 && row.previousElementSibling) listEl.insertBefore(row, row.previousElementSibling);
  if (direction > 0 && row.nextElementSibling) listEl.insertBefore(row.nextElementSibling, row);
  refreshMenuRowOrderButtons(listEl);
  setDirty(true, 'settings');
}
function addMenuRow(item = {label:'', url:'/', enabled:'yes'}, listEl = el.menuList) {
  const row = document.createElement('div');
  row.className = 'menu-row';
  rowIds.set(row, rowIdFor(item));
  row.innerHTML = `<div class="menu-row-main">
    <label>Text <input data-field="label" value="${escapeHtml(item.label || '')}" placeholder="${uiLanguage() === 'en' ? 'Legal notice' : 'Impressum'}"></label>
    <label>Link <input data-field="url" value="${escapeHtml(item.url || '')}" placeholder="${uiLanguage() === 'en' ? '/legal-notice/' : '/impressum/'}"></label>
  </div>
  <div class="menu-row-actions">
    <label class="checkline"><input data-field="enabled" type="checkbox" ${(item.enabled || 'yes') !== 'no' ? 'checked' : ''}> show</label>
    <button type="button" data-action="move-up">Move up</button>
    <button type="button" data-action="move-down">Move down</button>
    <button type="button" data-action="remove">Move to trash</button>
  </div>
  <details class="menu-row-options"${Object.values(menuOptionsShown(item)).some(Boolean) ? ' open' : ''}><summary>Link options</summary>
    <label class="checkline"><input data-field="new_window" type="checkbox"${item.new_window === 'yes' ? ' checked' : ''}> Open in a new window</label>
    ${MENU_REL_VALUES.map(value => `<label class="checkline"><input data-field="rel_${value}" type="checkbox"${menuOptionsShown(item)[`rel_${value}`] ? ' checked' : ''}> ${MENU_REL_LABELS[value]}</label>`).join('')}
  </details>`;
  row.querySelector('[data-action="move-up"]').addEventListener('click', () => moveMenuRow(row, listEl, -1));
  row.querySelector('[data-action="move-down"]').addEventListener('click', () => moveMenuRow(row, listEl, 1));
  row.querySelector('[data-action="remove"]').addEventListener('click', async () => {
    const mark = startTrashingRow(listEl, row);
    try {
      await runInSettingsQueue(async () => {
        const itemData = menuItemFromRow(row);
        const index = savedMenuRowIndex(listEl, row);
        mark.value = settingsRowValue(row);
        // Save all current row edits first. If any sibling row is invalid, nothing
        // is removed and no orphaned trash entry is created.
        await saveSettingsNow(false, false);
        const source = rowSources.get(row);
        const res = await api('/api/trash-menu-item', {method:'POST', body: JSON.stringify({menu_key: menuKeyForList(listEl), index, item: itemData})});
        state.site = res.site || state.site;
        state.trash = res.trash || state.trash;
        rememberTrashedSource(listEl, source);
        forgetTrashingRow(listEl, mark);
        // Input typed while this ran stays unsaved; only this row goes.
        removeTrashedRow(mark); refreshMenuRowOrderButtons(listEl);
        if (!state.settingsDirty) { renderMenuEditor(); renderWidgetEditor(); setClean('settings'); }
        renderTrash();
        toast('Menu item moved to trash.');
      });
    } catch (err) { toast(err.message, true); forgetTrashingRow(listEl, mark); await settingsRowsAfterRefusal(); }
    finally { forgetTrashingRow(listEl, mark); }
  });
  markSettingsDirtyOnRow(row);
  listEl.appendChild(row);
  refreshMenuRowOrderButtons(listEl);
  return row;
}

// Automatic menu texts are website text: they follow the website language, not the interface (F-16).
const MENU_TEXTS_DE = {home:'Startseite', posts:'Beiträge', categories:'Kategorien', tags:'Tags', archive:'Archiv', search:'Suche', rss:'RSS'};
const MENU_TEXTS_EN = {home:'Home page', posts:'Posts', categories:'Categories', tags:'Tags', archive:'Archive', search:'Search', rss:'RSS'};
function automaticMenuText(key) { return ((state.site || {}).language === 'en' ? MENU_TEXTS_EN : MENU_TEXTS_DE)[key]; }
function internalMenuOptions() {
  const opts = [{value:'/', label:'Home page', text:automaticMenuText('home')}];
  const site = state.site || {};
  const publicPages = (state.pages || []).filter(isPublicContentItem);
  publicPages.sort((a, b) => String(a.title || '').localeCompare(String(b.title || ''), uiLanguage() === 'en' ? 'en' : 'de'));
  const publicPosts = (state.posts || []).filter(isPublicContentItem);
  if (site.post_url_mode === 'section' && (site.post_index_enabled || 'no') !== 'no') opts.push({value:`/${slugPathFromTitle(site.post_section_slug, 'blog')}/`, label:'Post index', text: site.post_section_title || automaticMenuText('posts')});
  for (const page of publicPages) opts.push({value:`/${page.slug}/`, label: trf('Page: {title}', {title: page.title}), text:page.title});
  for (const post of publicPosts) opts.push({value: post.public_url || `/${post.slug}/`, label: trf('Post: {title}', {title: post.title}), text:post.title});
  if ((site.category_enabled || 'no') !== 'no') {
    // Each category once, under the address the server gives it: made here from the name, "Łódź" led to /kategorien/odz/, a page that is not built (AP-2).
    const cats = new Map();
    for (const post of publicPosts) if ((post.category || '').trim() && !cats.has(post.category_key || taxonomyNameKey(post.category))) cats.set(post.category_key || taxonomyNameKey(post.category), post);
    const base = slugPathFromTitle(site.category_slug, 'kategorien');
    opts.push({value:`/${base}/`, label:'Category index', text:automaticMenuText('categories')});
    for (const post of [...cats.values()].sort((a, b) => String(a.category_label || a.category).localeCompare(String(b.category_label || b.category), uiLanguage() === 'en' ? 'en' : 'de'))) {
      const cat = String(post.category_label || post.category).trim();
      opts.push({value: post.category_url || `/${base}/${slugFromTitle(cat)}/`, label: trf('Category: {title}', {title: cat}), text:cat});
    }
  }
  if ((site.tags_enabled || 'yes') !== 'no') {
    const base = slugPathFromTitle(site.tags_slug, 'tags');
    // The tags of the public posts by their names as the server knows them. Compared by an address made
    // here, "Αθήνα" and "Θέατρο" were the same, and a tag of a draft alone was offered - its page is not built (AP-3).
    const publicTagNames = new Set();
    for (const post of publicPosts) for (const tag of post.tag_labels || post.tags || []) publicTagNames.add(taxonomyNameKey(tag));
    opts.push({value:`/${base}/`, label:'Tag index', text:automaticMenuText('tags')});
    for (const tag of state.tags || []) {
      if (!publicTagNames.has(taxonomyNameKey(tag.name || ''))) continue;
      opts.push({value:`/${base}/${tag.slug}/`, label: trf('Tag: {title}', {title: tag.name}), text:tag.name});
    }
  }
  if ((site.archive_enabled || 'yes') !== 'no') opts.push({value:`/${slugPathFromTitle(site.archive_slug, 'archiv')}/`, label:'Archiv', text:automaticMenuText('archive')});
  if ((site.search_enabled || 'no') === 'yes') opts.push({value:`/${slugPathFromTitle(site.search_slug, 'suche')}/`, label:'Search', text:automaticMenuText('search')});
  if ((site.rss_enabled || 'yes') !== 'no') opts.push({value:'/feed.xml', label:'RSS feed', text:automaticMenuText('rss')});
  return opts;
}
async function addMenuItemDialog(listEl) {
  if (listEl.querySelectorAll('.menu-row').length >= MENU_ITEMS_MAX) {
    toast('This menu may contain at most 250 entries.', true);
    return;
  }
  const typeResult = await modalDialog({title:'Add menu item', text:'Choose an existing target. Only with “Custom URL” do you need to enter the link yourself.', fields:[{name:'type', label:'Menu item type', type:'select', value:'internal', options:[{value:'internal', label:'Existing page, post, tag or system link'}, {value:'custom', label:'Custom URL / custom path'}]}], okText:'Next'});
  if (!typeResult) return;
  if (typeResult.type === 'custom') {
    const custom = await modalDialog({title:'Add custom URL', fields:[{name:'label', label:'Text', value: tr('New menu item')}, {name:'url', label:'Link', value:'/', placeholder:'/pfad/ oder https://...'}], okText:'Add'});
    if (!custom || !custom.label || !custom.url) return;
    addMenuRow({label:custom.label, url:custom.url, enabled:'yes'}, listEl);
    setDirty(true, 'settings');
    return;
  }
  const opts = internalMenuOptions();
  const targetOptions = opts.map((o, index) => ({value:String(index), label:o.label}));
  const target = await modalDialog({title:'Choose internal target', fields:[{name:'target_index', label:'Target', type:'select', value:'0', options:targetOptions}, {name:'label', label:'Optional menu text', value:'', placeholder:'empty = automatic'}], okText:'Add'});
  if (!target) return;
  const chosen = opts[Number.parseInt(target.target_index, 10)] || opts[0];
  addMenuRow({label: target.label || chosen.text || chosen.label, url: chosen.value, enabled:'yes'}, listEl);
  setDirty(true, 'settings');
}

const MENU_ITEMS_MAX = 250;
const WIDGET_ITEMS_MAX = 100;
const WIDGET_TITLES_DE = {latest:'Neueste Beiträge', tags:'Tags', categories:'Kategorien', archive:'Archiv', about:'Über diese Seite', rss:'RSS', last_updated:'Letztes Update', menu:'Menü', text:'Notiz', html:'HTML'};
const WIDGET_TITLES_EN = {latest:'Latest posts', tags:'Tags', categories:'Categories', archive:'Archive', about:'About this site', rss:'RSS', last_updated:'Last update', menu:'Menu', text:'Note', html:'HTML'};
const WIDGET_TEXT_DE = {about:'Ein kleines autarkes Webprojekt.', text:'Freier Text für die Seitenleiste.'};
const WIDGET_TEXT_EN = {about:'A small self-contained web project.', text:'Free text for the sidebar.'};
const WIDGET_DEFAULT_COUNTS = {latest:'5', tags:'20', categories:'20', archive:'12'};
function widgetDefaultTitle(type) { const map = uiLanguage() === 'en' ? WIDGET_TITLES_EN : WIDGET_TITLES_DE; return map[type] || map.text || 'Notiz'; }
function widgetDefaultText(type) { const map = uiLanguage() === 'en' ? WIDGET_TEXT_EN : WIDGET_TEXT_DE; return map[type] || ''; }
function widgetDefaultItem(type = 'text') { return {type, title: widgetDefaultTitle(type), enabled:'yes', count: WIDGET_DEFAULT_COUNTS[type] || '', text: widgetDefaultText(type), menu_key:'widget'}; }
function isDefaultWidgetTitle(value) { const text = String(value || '').trim(); return Object.values(WIDGET_TITLES_DE).includes(text) || Object.values(WIDGET_TITLES_EN).includes(text); }
function isDefaultWidgetText(value) { const text = String(value || '').trim(); return Object.values(WIDGET_TEXT_DE).includes(text) || Object.values(WIDGET_TEXT_EN).includes(text); }
function refreshWidgetRowOrderButtons() {
  const rows = Array.from(el.widgetList.querySelectorAll('.widget-row'));
  rows.forEach((row, index) => {
    const up = row.querySelector('[data-action="move-up"]');
    const down = row.querySelector('[data-action="move-down"]');
    if (up) up.disabled = index === 0;
    if (down) down.disabled = index === rows.length - 1;
  });
}
function moveWidgetRow(row, direction) {
  if (direction < 0 && row.previousElementSibling) el.widgetList.insertBefore(row, row.previousElementSibling);
  if (direction > 0 && row.nextElementSibling) el.widgetList.insertBefore(row.nextElementSibling, row);
  refreshWidgetRowOrderButtons();
  setDirty(true, 'settings');
}
function updateWidgetRowControls(row) {
  const type = row.querySelector('[data-field="type"]').value || 'text';
  const countWrap = row.querySelector('[data-widget-control="count"]');
  const menuWrap = row.querySelector('[data-widget-control="menu"]');
  const textWrap = row.querySelector('[data-widget-control="text"]');
  if (countWrap) countWrap.hidden = !['latest','tags','categories','archive'].includes(type);
  if (menuWrap) menuWrap.hidden = type !== 'menu';
  if (textWrap) textWrap.hidden = !['about','text','html'].includes(type);
  const textLabel = row.querySelector('[data-widget-text-label]');
  if (textLabel) textLabel.textContent = type === 'html' ? 'HTML' : 'Text';
  updateWidgetRowNote(row);
}
// FP-4: these widgets show only what an area under Structure builds. The row
// says which switch that is while it is off; it changes nothing by itself.
function updateWidgetRowNote(row) {
  const notes = {
    tags: ['tags_enabled', 'Appears on the website once “Generate tag index pages” is switched on under Structure.'],
    categories: ['category_enabled', 'Appears on the website once “Generate category index pages” is switched on under Structure.'],
    archive: ['archive_enabled', 'Appears on the website once “Generate archive page” is switched on under Structure.'],
    rss: ['rss_enabled', 'Appears on the website once “Generate RSS feed” is switched on under Structure.']
  };
  const note = row.querySelector('[data-widget-note]');
  if (!note) return;
  const area = notes[row.querySelector('[data-field="type"]').value || 'text'];
  const off = Boolean(area) && (state.site || {})[area[0]] !== 'yes';
  note.hidden = !off;
  note.textContent = off ? tr(area[1]) : '';
}
function renderWidgetEditor(keepChanged = false) {
  if (listIsTrashing(el.widgetList)) return;
  const widgets = Array.isArray(state.site.widgets) ? state.site.widgets : [];
  if (keepChanged && settingsRowsChanged(el.widgetList)) { takeServerRows(el.widgetList, 'widget', widgets); return; }
  el.widgetList.innerHTML = '';
  for (const item of widgets) addWidgetRow(item);
  refreshWidgetRowOrderButtons();
  rememberDrawnRows(el.widgetList, 'widget', widgets);
}
function widgetItemFromRow(row) {
  return {type: row.querySelector('[data-field="type"]').value, title: row.querySelector('[data-field="title"]').value.trim(), enabled: row.querySelector('[data-field="enabled"]').checked ? 'yes' : 'no', count: row.querySelector('[data-field="count"]').value.trim(), text: row.querySelector('[data-field="text"]').value.trim(), menu_key: row.querySelector('[data-field="menu_key"]')?.value || 'widget', werkstatt_row: rowIds.get(row)};
}
function addWidgetItem() {
  if (el.widgetList.querySelectorAll('.widget-row').length >= WIDGET_ITEMS_MAX) {
    toast('At most 100 widgets can be created.', true);
    return;
  }
  addWidgetRow();
  setDirty(true, 'settings');
}
function addWidgetRow(item = null) {
  item = item || widgetDefaultItem('text');
  const row = document.createElement('div');
  row.className = 'widget-row';
  rowIds.set(row, rowIdFor(item));
  row.innerHTML = `<label>Type <select data-field="type"><option value="latest">Latest posts</option><option value="tags">Tags</option><option value="categories">Categories</option><option value="archive">Archive</option><option value="about">About this site</option><option value="rss">RSS link</option><option value="last_updated">Last updated</option><option value="menu">Menu</option><option value="text">Free text</option><option value="html">HTML</option></select></label><label>Title <input data-field="title" maxlength="80" value="${escapeHtml(item.title || '')}"></label><label data-widget-control="count">Count <input data-field="count" type="number" min="1" max="99999999" step="1" value="${escapeHtml(item.count || '')}" placeholder="5"></label><label data-widget-control="menu">Menu selection <select data-field="menu_key"><option value="widget">Widget menu</option><option value="footer">Footer menu</option><option value="header">Header menu</option></select></label><label class="checkline"><input data-field="enabled" type="checkbox" ${(item.enabled || 'no') !== 'no' ? 'checked' : ''}> active</label><label class="span-2" data-widget-control="text"><span data-widget-text-label>Text</span> <textarea data-field="text" maxlength="1500" rows="3">${escapeHtml(item.text || '')}</textarea></label><p class="hint span-2 widget-row-note" data-widget-note hidden></p><div class="widget-row-actions"><button type="button" data-action="move-up">Move up</button><button type="button" data-action="move-down">Move down</button><button type="button" data-action="remove">Move to trash</button></div>`;
  const typeField = row.querySelector('[data-field="type"]');
  const titleField = row.querySelector('[data-field="title"]');
  const countField = row.querySelector('[data-field="count"]');
  const textField = row.querySelector('[data-field="text"]');
  typeField.value = item.type || 'text';
  row.querySelector('[data-field="menu_key"]').value = item.menu_key || 'widget';
  typeField.addEventListener('change', () => {
    const type = typeField.value || 'text';
    if (!titleField.value.trim() || isDefaultWidgetTitle(titleField.value)) titleField.value = widgetDefaultTitle(type);
    if (countField && (!countField.value.trim() || !['latest','tags','categories','archive'].includes(type))) countField.value = WIDGET_DEFAULT_COUNTS[type] || '';
    if (textField && (!textField.value.trim() || isDefaultWidgetText(textField.value))) textField.value = widgetDefaultText(type);
    updateWidgetRowControls(row);
    setDirty(true, 'settings');
  });
  row.querySelector('[data-action="move-up"]').addEventListener('click', () => moveWidgetRow(row, -1));
  row.querySelector('[data-action="move-down"]').addEventListener('click', () => moveWidgetRow(row, 1));
  row.querySelector('[data-action="remove"]').addEventListener('click', async () => {
    const mark = startTrashingRow(el.widgetList, row);
    try {
      await askToEnableSidebar();
      await runInSettingsQueue(async () => {
        const itemData = widgetItemFromRow(row);
        const index = Array.from(el.widgetList.querySelectorAll('.widget-row')).indexOf(row);
        mark.value = settingsRowValue(row);
        // Save all current widget edits first. If another row or a shared setting
        // is invalid, nothing is removed and no orphaned trash entry is created.
        await saveSettingsNow(false, false);
        const source = rowSources.get(row);
        const res = await api('/api/trash-widget', {method:'POST', body: JSON.stringify({index, item: itemData})});
        state.site = res.site || state.site;
        state.trash = res.trash || state.trash;
        rememberTrashedSource(el.widgetList, source);
        forgetTrashingRow(el.widgetList, mark);
        // Input typed while this ran stays unsaved; only this row goes.
        removeTrashedRow(mark); refreshWidgetRowOrderButtons();
        if (!state.settingsDirty) { renderWidgetEditor(); setClean('settings'); }
        renderTrash();
        toast('Widget moved to trash.');
      });
    } catch (err) { toast(err.message, true); forgetTrashingRow(el.widgetList, mark); await settingsRowsAfterRefusal(); }
    finally { forgetTrashingRow(el.widgetList, mark); }
  });
  markSettingsDirtyOnRow(row);
  el.widgetList.appendChild(row);
  updateWidgetRowControls(row);
  refreshWidgetRowOrderButtons();
  return row;
}


function mediaUsedText(item) {
  const usedBy = item.used_by || [];
  if (!item.used) return tr('unbenutzt');
  return trf('verwendet in: {items}', {items: usedBy.join(', ')});
}
function filteredMedia() {
  const term = (el.mediaSearch?.value || '').trim().toLowerCase();
  const filter = el.mediaFilter?.value || 'all';
  const sort = el.mediaSort?.value || 'name';
  let items = [...(state.media || [])];
  if (term) items = items.filter(item => mediaSearchText(item).includes(term));
  if (filter === 'image') items = items.filter(item => item.kind === 'image');
  if (filter === 'download') items = items.filter(item => item.kind === 'download');
  if (filter === 'used') items = items.filter(item => item.used);
  if (filter === 'unused') items = items.filter(item => !item.used);
  items.sort((a, b) => {
    if (sort === 'size_desc') return (b.size || 0) - (a.size || 0);
    if (sort === 'size_asc') return (a.size || 0) - (b.size || 0);
    // By the date of the file, newest or oldest first; one without a date
    // last (WF-1). The instant itself (mtime, seconds since 1970): local
    // minutes sorted two files of one minute by name and the hour the
    // clocks go back the wrong way round (PD-8).
    if (sort === 'date_desc' || sort === 'date_asc') {
      const at = Number.isFinite(a.mtime) ? a.mtime : null, bt = Number.isFinite(b.mtime) ? b.mtime : null;
      if (at !== bt) return at === null ? 1 : bt === null ? -1 : (sort === 'date_desc' ? bt - at : at - bt);
      return a.name.localeCompare(b.name);
    }
    if (sort === 'usage') return Number(b.used) - Number(a.used) || a.name.localeCompare(b.name);
    return a.name.localeCompare(b.name);
  });
  return items;
}
function renderMedia() {
  if (!el.mediaGrid) return;
  const items = filteredMedia();
  const unusedCount = (state.media || []).filter(item => !item.used).length;
  for (const btn of [el.deleteUnusedMediaBtn, el.deleteUnusedMediaBtn2]) if (btn) btn.disabled = unusedCount === 0;
  el.mediaGrid.classList.toggle('media-list-view', state.mediaView === 'list');
  el.mediaGrid.innerHTML = '';
  if (!items.length) {
    const hasMedia = (state.media || []).length > 0;
    el.mediaGrid.innerHTML = emptyState(hasMedia ? 'No results' : 'No media yet', hasMedia ? 'Adjust search, filter or sorting.' : 'Upload images or downloads, or insert media directly in the editor.', '<button type="button" data-empty-upload-image>Upload image</button><button type="button" data-empty-upload-file>Upload download</button>');
    el.mediaGrid.querySelector('[data-empty-upload-image]')?.addEventListener('click', () => el.mediaImageInput.click());
    el.mediaGrid.querySelector('[data-empty-upload-file]')?.addEventListener('click', () => el.mediaFileInput.click());
    renderMediaDetail(null);
    return;
  }
  if (!items.some(item => item.url === state.selectedMediaUrl)) state.selectedMediaUrl = items[0].url;
  for (const item of items) {
    const card = document.createElement('button');
    card.type = 'button';
    card.className = 'media-card' + (item.url === state.selectedMediaUrl ? ' active' : '');
    card.dataset.mediaUrl = item.url;
    const preview = item.kind === 'image' ? `<img src="${escapeHtml(mediaHref(item))}" alt="">` : '<span class="media-file-icon">Download</span>';
    card.innerHTML = `<div class="media-card-preview">${preview}</div><div class="media-card-info">${userHtml(item.name, 'strong')}<span>${userHtml(item.display_size || '')} · ${escapeHtml(tr(item.used ? 'verwendet' : 'unbenutzt'))}</span></div>`;
    card.title = 'Open media details'; card.addEventListener('click', () => { state.selectedMediaUrl = item.url; renderMedia(); openMediaInfoDialog(item, item.url); });
    el.mediaGrid.appendChild(card);
  }
  renderMediaDetail((state.media || []).find(item => item.url === state.selectedMediaUrl) || items[0]);
}

function openMediaInfoDialog(item, returnFocusUrl = '') {
  if (!item) return;
  const modal = document.createElement('div');
  modal.className = 'modal media-info-open';
  const preview = item.kind === 'image'
    ? `<img class="media-info-image" src="${escapeHtml(mediaHref(item))}" alt="">`
    : '<div class="detail-file-icon">Download file</div>';
  const uses = item.used
    ? `<ul>${(item.used_by || []).map(mediaUseHtml).join('')}</ul>`
    : '<p class="ok-text">This file is currently not used.</p>';
  modal.innerHTML = `<div class="modal-card media-info-card" role="dialog" aria-modal="true" aria-label="Media details">
    <div class="modal-head">
      <h2>Media details</h2>
      <button type="button" class="ghost" data-action="close">Close</button>
    </div>
    <div class="media-info-body">
      <div class="media-info-preview">${preview}</div>
      <div class="media-info-meta">
        ${userHtml(item.name, 'h3')}
        <code data-i18n-skip>${escapeHtml(mediaHref(item))}</code>
        <dl>
          <dt>Type</dt><dd>${item.kind === 'image' ? 'Image' : 'Download'}</dd>
          <dt>Size</dt><dd data-i18n-skip>${escapeHtml(item.display_size || '')}</dd>
        </dl>
        <h4>Usage</h4>
        ${uses}
      </div>
    </div>
    <div class="modal-actions">
      <button type="button" data-action="copy">Copy path</button>
      <button type="button" class="danger" data-action="delete" ${item.used ? 'disabled title="File is still in use"' : ''}>Move to trash</button>
      <button type="button" class="primary" data-action="close">Done</button>
    </div>
  </div>`;
  const previousFocus = document.activeElement;
  const returnFocus = () => Array.from(el.mediaGrid?.querySelectorAll('.media-card') || []).find(card => card.dataset.mediaUrl === returnFocusUrl) || previousFocus;
  const close = () => {
    document.removeEventListener('keydown', onKey);
    modal.remove();
    const target = returnFocus();
    if (target && typeof target.focus === 'function') setTimeout(() => target.focus(), 0);
  };
  const onKey = (ev) => {
    if (ev.key === 'Escape') { ev.preventDefault(); close(); return; }
    if (ev.key !== 'Tab') return;
    const focusable = Array.from(modal.querySelectorAll('button:not([disabled]), input:not([disabled]), textarea:not([disabled]), select:not([disabled]), [href], [tabindex]:not([tabindex="-1"])'))
      .filter(node => !node.hidden && node.getClientRects().length > 0);
    if (!focusable.length) { ev.preventDefault(); return; }
    const first = focusable[0];
    const last = focusable[focusable.length - 1];
    if (ev.shiftKey && document.activeElement === first) { ev.preventDefault(); last.focus(); }
    else if (!ev.shiftKey && document.activeElement === last) { ev.preventDefault(); first.focus(); }
  };
  document.addEventListener('keydown', onKey);
  modal.addEventListener('click', ev => { if (ev.target === modal) close(); });
  modal.querySelectorAll('[data-action="close"]').forEach(btn => btn.addEventListener('click', close));
  modal.querySelector('[data-action="copy"]').addEventListener('click', async () => {
    try { await navigator.clipboard.writeText(mediaHref(item)); toast('Path copied.'); }
    catch { toast(mediaHref(item)); }
  });
  const del = modal.querySelector('[data-action="delete"]');
  if (del) del.addEventListener('click', async () => { close(); await deleteMedia(item.url); });
  document.body.appendChild(modal);
  modal.querySelector('[data-action="close"]')?.focus();
}


function renderMediaDetail(item) {
  if (!el.mediaDetail) return;
  if (!item) { el.mediaDetail.innerHTML = emptyState('No selection', 'Select a media file to see details, usage and actions.'); return; }
  const preview = item.kind === 'image' ? `<img class="detail-preview-img" src="${escapeHtml(mediaHref(item))}" alt="">` : '<div class="detail-file-icon">Download file</div>';
  const uses = item.used ? `<ul>${(item.used_by || []).map(mediaUseHtml).join('')}</ul>` : '<p class="ok-text">This file is currently not used.</p>';
  const blocked = item.used ? '<p class="hint">Deleting is locked because this file is still in use.</p>' : '';
  el.mediaDetail.innerHTML = `<div class="detail-preview">${preview}</div>${userHtml(item.name, 'h2')}<code data-i18n-skip>${escapeHtml(mediaHref(item))}</code><dl><dt>Type</dt><dd>${item.kind === 'image' ? 'Image' : 'Download'}</dd><dt>Size</dt><dd data-i18n-skip>${escapeHtml(item.display_size || '')}</dd></dl><h3>Usage</h3>${uses}${blocked}<p class="hint">${escapeHtml(trf('To insert it, open a post or page and use the “{label}” button there.', {label: tr(item.kind === 'image' ? 'Image' : 'File')}))}${item.kind === 'image' ? ' ' + escapeHtml(trf('To edit it there, put the cursor in the image and click “{label}”.', {label: tr('Image')})) : ''}</p><div class="detail-actions"><button type="button" data-action="copy">Copy path</button><button type="button" data-action="delete" ${item.used ? 'disabled title="File is still in use"' : ''}>Trash</button></div>`;
  el.mediaDetail.querySelector('[data-action="copy"]').addEventListener('click', async () => { try { await navigator.clipboard.writeText(mediaHref(item)); toast('Path copied.'); } catch { toast(mediaHref(item)); } });
  el.mediaDetail.querySelector('[data-action="delete"]').addEventListener('click', () => deleteMedia(item.url));
}
async function refreshMedia(showToast = true) {
  try { const data = await api('/api/media', {method:'POST', body:'{}'}); state.media = data.media || []; renderMedia(); if (showToast) toast('Media updated.'); } catch (err) { toast(err.message, true); }
}
// Whether a file is used is read from what is saved: an image chosen as logo and not yet saved counted as
// unused and went into the trash. Unsaved settings are saved first, as the checks do (W109-04); a failed
// save has said so already, and nothing is moved.
async function saveBeforeMovingMedia() {
  if (!state.settingsDirty && !state.contentDirty) return true;
  try { await saveSettlingMovedLinks(); } catch (err) { return false; }
  await refreshMedia(false);
  return true;
}
async function deleteMedia(url) {
  if (!(await saveBeforeMovingMedia())) return;
  const item = (state.media || []).find(m => m.url === url);
  if (item?.used) { toast('This file is still used and cannot be deleted.', true); return; }
  if (!(await confirmDialog('Move media item to trash?', trf('The file {name} is unused. Move it to trash?', {name: url}), 'Move to trash'))) return;
  try {
    const data = await api('/api/delete-media', {method:'POST', body: JSON.stringify({url})});
    state.media = data.media || [];
    state.trash = data.trash || state.trash;
    state.selectedMediaUrl = null;
    invalidateDerivedChecks(false);
    renderMedia(); renderTrash();
    toast('File moved to trash.');
  } catch (err) { toast(err.message, true); }
}
async function deleteUnusedMedia() {
  if (!(await saveBeforeMovingMedia())) return;
  const unused = (state.media || []).filter(item => !item.used);
  if (!unused.length) { toast('No unused media available.'); return; }
  if (!(await confirmDialog('Move unused media to trash?', trf('{n} unused file(s) will be moved to trash. Please make sure beforehand that none of them are linked manually.', {n: unused.length}), 'Delete'))) return;
  try {
    await runOperationProgress({title:'Moving unused media', message:'Moving files to the trash one by one …', detail:unused[0]?.name || '', mode:'determinate', current:0, total:unused.length}, async update => {
      let deleted = 0;
      const refused = [];
      for (const [index, item] of unused.entries()) {
        update({current:index, total:unused.length, detail:item.name || item.url || ''});
        // A refused file does not stop the others; the message names it (WS-13).
        try { await api('/api/delete-media', {method:'POST', body: JSON.stringify({url:item.url})}); deleted++; }
        catch (err) { refused.push(`${item.name || item.url}: ${err.message}`); }
        update({current:index + 1, total:unused.length});
      }
      update({mode:'indeterminate', message:'Updating media overview …', detail:'Reloading trash and usage status.'});
      await refreshContentState();
      invalidateDerivedChecks(false);
      renderMedia(); renderTrash();
      toast(trf('{n} unused file(s) moved to trash.', {n: deleted}) + (refused.length ? ' ' + trf('Not moved: {names}', {names: refused.join(' · ')}) : ''), Boolean(refused.length));
    });
  } catch (err) { toast(err.message, true); }
}
// The media library takes several files at once. They are handed over one
// after the other; a refused file does not stop the others, and the message
// at the end names what failed.
async function uploadMediaLibrary(input, kind) {
  const files = Array.from(input.files || []);
  const uploaded = [];
  const failed = [];
  const work = async update => {
    for (const [index, file] of files.entries()) {
      const detail = files.length > 1 ? trf('{name} ({current} of {total})', {name: file.name, current: index + 1, total: files.length}) : '';
      if (update) update({message:'Handing the local file to Werkstatt …', detail, mode:'determinate', current:0, total:file.size || 1, percent:null});
      try {
        const result = await uploadBinary(input, kind, file, detail);
        if (result) uploaded.push(result);
      } catch (err) { failed.push(`${file.name}: ${err.message}`); }
    }
  };
  try {
    // Several files share one progress window instead of one window each.
    if (files.length > 1) await runOperationProgress({title: kind === 'image' ? 'Uploading images' : 'Uploading files', message:'Handing the local file to Werkstatt …', detail:'', mode:'indeterminate'}, work);
    else await work(null);
    if (uploaded.length) {
      await refreshContentState();
      invalidateDerivedChecks(false);
      state.selectedMediaUrl = uploaded[uploaded.length - 1].url;
      renderMedia(); renderPosts(); renderPages();
      if (state.currentPanel === 'posts' || state.currentPanel === 'pages') renderContentOverview(state.currentPanel);
    }
    if (failed.length) toast((uploaded.length ? filesUploadedLabel(uploaded.length) + ' ' : '') + trf('Not uploaded: {names}', {names: failed.join(' · ')}), true);
    else if (uploaded.length === 1) toast(trf('{name} uploaded.', {name: uploaded[0].file.name}));
    else if (uploaded.length) toast(filesUploadedLabel(uploaded.length));
  } catch (err) { toast(err.message, true); } finally { input.value = ''; }
}
async function insertMediaIntoCurrent(item) {
  if (!item) return;
  if (!el.body.value.trim()) { toast('Open a post or page first.', true); return; }
  showEditor(state.currentType === 'page' ? 'page' : 'post');
  if (item.kind === 'download') {
    const data = await modalDialog({title:'Insert download', fields:[{name:'label', label:'Linktext', value:item.name}], okText:'Insert'});
    if (!data) return;
    insertText(`[${markdownPlainText(data.label || item.name)}](${mediaHref(item)})`);
    return;
  }
  const defaultAlt = item.name.replace(/\.[^.]+$/, '').replace(/[-_]+/g, ' ');
  const data = await modalDialog({title:'Insert image', fields:[
    {name:'alt', label:'Alt text', value:defaultAlt},
    {name:'caption', label:'Caption optional', value:''},
    ...imageOptionFields(NEW_IMAGE_OPTIONS)
  ], okText:'Insert'});
  if (!data) return;
  insertImageMarkdown(mediaHref(item), data);
}
function attrsFromData(data) {
  const attrs = [];
  // Without a size the website shows the original size.
  if (data.size && data.size !== 'original') attrs.push(`size=${data.size}`);
  if (data.align && data.align !== 'none') attrs.push(`align=${data.align}`);
  if (data.zoom && data.zoom !== 'auto') attrs.push(`lightbox=${data.zoom}`);
  return attrs.length ? `{${attrs.join(' ')}}` : '';
}
function insertImageMarkdown(url, data) {
  const titlePart = markdownTitlePart(data.caption);
  insertText(`![${markdownPlainText((data.alt || '').trim())}](${url}${titlePart})${attrsFromData(data)}`);
  previewCurrent(false);
}
const IMAGE_SIZES = ['original', 'small', 'medium', 'large', 'full'];
// A new image starts as the plain Markdown image ![alt](url): original size,
// default alignment and the website's zoom setting, which is what the website
// shows for an image without {…}.
const NEW_IMAGE_OPTIONS = Object.freeze({size:'original', align:'none', zoom:'auto'});
// The size, alignment and zoom fields of every image dialog. The labels are the
// catalog keys that translate in both directions ("Medium" would read as the
// German word for a media file).
function imageOptionFields(values) {
  return [
    {name:'size', label:'Image size', type:'select', value:values.size || NEW_IMAGE_OPTIONS.size, options:[{value:'original', label:'Original size'}, {value:'small', label:'Small'}, {value:'medium', label:'Mittel'}, {value:'large', label:'Large'}, {value:'full', label:'Full content width'}]},
    {name:'align', label:'Alignment', type:'select', value:values.align || NEW_IMAGE_OPTIONS.align, options:[{value:'none', label:'Default'}, {value:'left', label:'Left'}, {value:'center', label:'Center'}, {value:'right', label:'Right'}]},
    {name:'zoom', label:'Image zoom', type:'select', value:values.zoom || NEW_IMAGE_OPTIONS.zoom, options:[{value:'auto', label:'Use website setting'}, {value:'yes', label:'Lightbox'}, {value:'no', label:'No enlargement'}]}
  ];
}
// The same fields as plain selects for the media picker (#pickerSize, #pickerAlign, #pickerZoom).
function imageOptionSelectHtml(field) {
  const id = `picker${field.name[0].toUpperCase()}${field.name.slice(1)}`;
  const options = field.options.map(option => `<option value="${option.value}"${option.value === field.value ? ' selected' : ''}>${option.label}</option>`).join('');
  return `<label>${field.label} <select id="${id}">${options}</select></label>`;
}
// Reads the {…} after an image the way the website renders it
// (werkstatt_lib/markdown.py, img_repl): what is missing or unknown is the
// original size, the default alignment and the website's zoom setting.
// Whether the braces behind an image name a size or an alignment, read like
// werkstatt_lib/markdown_figures.py image_placement_given.
function imagePlacementGiven(text) {
  const raw = String(text || '');
  const attrs = {};
  for (const pair of raw.matchAll(/([a-zA-Z_-]+)\s*=\s*([a-zA-Z0-9_-]+)/g)) attrs[pair[1].toLowerCase()] = pair[2].toLowerCase();
  const size = attrs.size || (raw.match(/\b[a-zA-Z_-]+\b/g) || []).map(word => word.toLowerCase()).find(word => IMAGE_SIZES.includes(word)) || '';
  return IMAGE_SIZES.includes(size) || ['left', 'center', 'right'].includes(attrs.align);
}
function imageOptionsFromAttrs(text) {
  const raw = String(text || '');
  const attrs = {};
  for (const pair of raw.matchAll(/([a-zA-Z_-]+)\s*=\s*([a-zA-Z0-9_-]+)/g)) attrs[pair[1].toLowerCase()] = pair[2].toLowerCase();
  let size = attrs.size || '';
  if (!size) size = (raw.match(/\b[a-zA-Z_-]+\b/g) || []).map(word => word.toLowerCase()).find(word => IMAGE_SIZES.includes(word)) || '';
  if (!IMAGE_SIZES.includes(size)) size = 'original';
  const align = ['left', 'center', 'right'].includes(attrs.align) ? attrs.align : 'none';
  const zoom = attrs.lightbox ?? attrs.zoom ?? 'auto';
  return {size, align, zoom: ['yes', 'no', 'auto'].includes(zoom) ? zoom : 'auto'};
}
// The images of a Markdown text, read like the website reads them
// (werkstatt_lib/markdown.py, _replace_markdown_links_and_images and
// _parse_markdown_target): the label ends at the first "](", the address at
// the ")" that closes it, with balanced parentheses and backslash escapes in
// between. A pattern of its own missed "![a [b]](x)" and "x_(1).png" (F06).
function markdownCharacterIsEscaped(value, index) {
  let backslashes = 0;
  for (let i = index - 1; i >= 0 && value[i] === '\\'; i--) backslashes++;
  return backslashes % 2 === 1;
}
function unescapeMarkdownPunctuation(value) {
  return String(value || '').replace(/\\([\\`*{}\[\]()#+\-.!_<>~|"'])/g, '$1');
}
// Address and optional title of a Markdown target; a title counts only after
// whitespace, so "x_(1).png" stays one address.
function splitMarkdownTarget(value) {
  let destination = value;
  let title = '';
  const last = value.slice(-1);
  let opener = -1;
  if (last === '"' || last === "'") {
    for (opener = value.length - 2; opener >= 0; opener--) {
      if (value[opener] === last && !markdownCharacterIsEscaped(value, opener)) break;
    }
  } else if (last === ')') {
    let depth = 0;
    for (let i = value.length - 1; i >= 0; i--) {
      if (markdownCharacterIsEscaped(value, i)) continue;
      if (value[i] === ')') depth++;
      else if (value[i] === '(' && --depth === 0) { opener = i; break; }
    }
  }
  if (opener > 0 && /\s/.test(value[opener - 1])) {
    const candidate = value.slice(0, opener).trimEnd();
    if (candidate) { destination = candidate; title = value.slice(opener + 1, -1); }
  }
  return {destination, title};
}
// The editor holds the Markdown as written; the website reads entities in it
// as text too, so nothing is decoded here: "&amp;" stays "&amp;" (UF04).
function parseMarkdownTarget(raw) {
  const value = String(raw || '').trim();
  if (!value) return {url: '', caption: '', rawUrl: ''};
  let {destination, title} = splitMarkdownTarget(value);
  if (destination.startsWith('<') && destination.endsWith('>')) destination = destination.slice(1, -1);
  // The address as written, for writing the image back unchanged.
  const rawUrl = splitMarkdownTarget(String(raw || '').trim()).destination;
  return {url: unescapeMarkdownPunctuation(destination), caption: unescapeMarkdownPunctuation(title), rawUrl};
}
// Code is text on the website: lines between ``` fences and inline `code`
// show an image example, not an image. Blanked out with spaces of the same
// length, the scan below keeps every position of the real text (UF02).
// Inline code stays inside the block the website renders on its own, as
// markdown_to_html splits it: a paragraph, a quote, a list item, a heading, a
// table cell. Two backticks in different blocks are no code (UFG03).
// White space and digits as Python reads them (str.strip, \s, \d), so the editor reads a line as the website does (VA-05).
const MARKDOWN_SPACE = '\\t-\\r\\x1c-\\x20\\x85\\xa0\\u1680\\u2000-\\u200a\\u2028\\u2029\\u202f\\u205f\\u3000';
const MARKDOWN_LEADING_SPACE_RE = new RegExp(`^[${MARKDOWN_SPACE}]+`);
const MARKDOWN_TRAILING_SPACE_RE = new RegExp(`[${MARKDOWN_SPACE}]+$`);
const markdownStripStart = value => String(value).replace(MARKDOWN_LEADING_SPACE_RE, '');
const markdownStrip = value => markdownStripStart(value).replace(MARKDOWN_TRAILING_SPACE_RE, '');
const MARKDOWN_LIST_ITEM_RE = new RegExp(`^( *)([-*+]|\\p{Nd}{1,9}[.)])[${MARKDOWN_SPACE}]+([^\\n]*[^${MARKDOWN_SPACE}])[${MARKDOWN_SPACE}]*$`, 'u');
// A rule and a heading, read from a stripped line, as _HR_RE and _HEADING_RE.
const MARKDOWN_HR_RE = /^([-*_])(?:[ \t]*\1){2,}$/;
const MARKDOWN_HEADING_RE = new RegExp(`^#{1,6}[${MARKDOWN_SPACE}]+[^\\n]+$`, 'u');
const MARKDOWN_MAX_QUOTE_DEPTH = 16;
function markdownExpandTabs(line) {
  // Columns count characters, not UTF-16 units, and start again after a line break (str.expandtabs).
  let out = '', column = 0;
  for (const char of line) {
    const width = char === '\t' ? 4 - (column % 4) : 1;
    out += char === '\t' ? ' '.repeat(width) : char;
    column = char === '\n' || char === '\r' ? 0 : column + width;
  }
  return out;
}
// The cells of a table line: a pipe parts them behind an even number of backslashes, \\| too (_CELL_PIPE_RE, WD-02).
function markdownCellSplit(line) {
  const cells = [];
  let start = 0;
  for (const pipe of String(line).matchAll(/(?<!\\)(?:\\\\)*\|/g)) {
    cells.push(line.slice(start, pipe.index + pipe[0].length - 1));
    start = pipe.index + pipe[0].length;
  }
  return [...cells, String(line).slice(start)];
}
function markdownTableCells(line) {
  let cells = markdownCellSplit(markdownStrip(line));
  if (cells.length > 1 && !markdownStrip(cells[0])) cells = cells.slice(1);
  if (cells.length > 1 && !markdownStrip(cells[cells.length - 1])) cells = cells.slice(0, -1);
  return cells.map(markdownStrip);
}
function markdownTableRow(line, header) {
  const stripped = markdownStrip(line);
  if (!stripped.includes('|') || stripped.startsWith('!')) return false;
  // A heading, a quote or a list item below a table begins a block of its own, | in it or not (NE-02); a line that
  // would open a fence, after quote marks too, stays a row (VA-01).
  if (!header && !markdownCodeFence(line.slice(markdownQuoteMarks(line)[1])) && (stripped.startsWith('>') || MARKDOWN_HEADING_RE.test(stripped) || MARKDOWN_LIST_ITEM_RE.test(markdownExpandTabs(line)))) return false;
  return !header || markdownTableCells(stripped).some(Boolean);
}
function markdownTableSeparator(line) {
  const stripped = markdownStrip(line ?? '');
  return stripped.includes('|') && markdownTableCells(stripped).every(cell => /^:?-+:?$/.test(cell));
}
function markdownTableStartsAt(lines, index) {
  return index + 1 < lines.length && markdownTableRow(lines[index], true) && markdownTableSeparator(lines[index + 1])
    && markdownTableCells(lines[index]).length === markdownTableCells(lines[index + 1]).length;
}
function markdownCodeFence(line) {
  const match = /^( *)(`{3,}|~{3,})[ \t]*([^\n]*?)[ \t]*$/.exec(markdownExpandTabs(line));
  if (!match || (match[2][0] === '`' && match[3].includes('`'))) return null;
  return {indent: match[1].length, mark: match[2], info: match[3]};
}
// With keepText only the quote marks become blanks: the text as written, read
// the way the website reads a quote, whose marks it takes off first (PC-7).
// units, when given, learns which lines the website reads as one block, of
// which kind, and where the text of a quote line starts (PF-1).
// How many quote marks a line starts with (at most most) and where the text after them begins,
// as the website takes them off (_quote_marks).
function markdownQuoteMarks(line, most = -1) {
  let depth = 0, at = 0;
  while (depth !== most) {
    const rest = markdownStripStart(line.slice(at));
    if (!rest.startsWith('>')) break;
    at = line.length - rest.length + 1;
    if (line[at] === ' ') at++;
    depth++;
  }
  return [depth, at];
}
// The comments the website hides, as mask_comments reads them: each character of one a
// "\u001a", line breaks and every other character where they were. What opens first wins: a
// comment runs to the next "-->"; code is read in the blocks the website makes - a fence after
// the marks of a quote and ending with it, a code span inside its paragraph, list item, heading
// or table cell (WK-01, RN-02, NN-05, T-02, T-05).
function markdownCommentMask(text) {
  if (!text.includes('<!--')) return text;
  const lines = text.split('\n'), starts = [0], out = text.split(''), lastClose = text.lastIndexOf('-->');
  for (const line of lines.slice(0, -1)) starts.push(starts[starts.length - 1] + line.length + 1);
  const marks = lines.map(line => markdownQuoteMarks(line));
  const content = lines.map((line, k) => line.slice(marks[k][1]));
  const indentOf = value => { const expanded = markdownExpandTabs(value); return expanded.length - expanded.replace(/^ +/, '').length; };
  const tableAt = k => k + 1 < lines.length && marks[k + 1][0] === marks[k][0] && markdownTableStartsAt(content.slice(k, k + 2), 0);
  const beginsBlock = k => { const stripped = markdownStrip(content[k]); return !stripped || Boolean(markdownCodeFence(content[k]) || MARKDOWN_HR_RE.test(stripped) || MARKDOWN_HEADING_RE.test(stripped) || MARKDOWN_LIST_ITEM_RE.test(markdownExpandTabs(content[k])) || tableAt(k)); };
  const unitEnds = new Map();
  const unitEnd = k => {
    if (!unitEnds.has(k)) {
      const item = MARKDOWN_LIST_ITEM_RE.exec(markdownExpandTabs(content[k]));
      let last = k;
      while (!MARKDOWN_HEADING_RE.test(markdownStrip(content[k])) && last + 1 < lines.length && marks[last + 1][0] === marks[k][0] && !beginsBlock(last + 1)
             && (!item || indentOf(content[last + 1]) >= item[1].length + 2)) last++;
      for (let at = k; at <= last; at++) if (!unitEnds.has(at)) unitEnds.set(at, starts[last] + lines[last].length);
    }
    return unitEnds.get(k);
  };
  const runAt = (at, end) => { let to = at; while (to < end && text[to] === '`') to++; return to - at; };
  let fence = null, table = -1, row = false, index = 0, pos = 0;
  while (index < lines.length) {
    const start = starts[index], end = start + lines[index].length;
    if (pos <= start) {
      const depth = marks[index][0];
      if (fence && depth >= fence[1]) {
        const closing = markdownCodeFence(lines[index].slice(markdownQuoteMarks(lines[index], fence[1])[1]));
        if (closing && closing.mark[0] === fence[0][0] && closing.mark.length >= fence[0].length && !closing.info) fence = null;
        index++; pos = end + 1; continue;
      }
      fence = null;
      const found = markdownCodeFence(content[index]);
      if (found) { fence = [found.mark, depth]; table = -1; index++; pos = end + 1; continue; }
      row = depth === table && markdownTableRow(content[index], false);
      if (!row && tableAt(index)) { table = depth; row = true; } else if (!row) table = -1;
      pos = start + marks[index][1];
    }
    while (pos < end) {
      if (text[pos] === '\\' && pos + 1 < end && /[!-/:-@[-`{-~]/.test(text[pos + 1])) pos += 2;
      else if (text[pos] === '`') {
        const length = runAt(pos, end);
        let bound = row ? end : unitEnd(index);
        if (row) bound = Math.min(end, pos + length + markdownCellSplit(text.slice(pos + length, end))[0].length);
        let next = pos + length;
        for (let at = pos + length, found; at < bound; at += found || 1) { found = runAt(at, bound); if (found === length) { next = at + found; break; } }
        pos = next;
      } else if (text.startsWith('<!--', pos) && pos + 4 <= lastClose) {
        const close = text.indexOf('-->', pos + 4) + 3;
        for (let at = pos; at < close; at++) if (out[at] !== '\n') out[at] = '\u001a';
        pos = close; row = false;
      } else pos++;
    }
    index++;
    while (pos > end && index < lines.length && starts[index] + lines[index].length < pos) index++;
  }
  return out.join('');
}
function markdownWithoutCode(text, depth = 0, blockStarts = null, keepText = false, units = null) {
  const spaces = value => value.replace(/[^\n]/g, ' ');
  const blank = value => keepText ? value : spaces(value);
  // In the order the website reads them: code, then a backslash, then comments.
  // A masked character is text, not a blank: it stands as \u001a, so "/a\)b"
  // stays one address for the title rule of markdownTargetEnd (KL-2).
  const maskCode = value => value
    .replace(/(?<![`\\])(`+)(?!`)([\s\S]+?)(?<!`)\1(?!`)/g, blank)
    .replace(/\\[!-/:-@[-`{-~]/g, escaped => '\u001a'.repeat(escaped.length));
  const maskComments = value => {
    let done = 0, kept = '';
    for (;;) {
      const start = value.indexOf('<!--', done);
      const end = start >= 0 ? value.indexOf('-->', start + 4) : -1;
      if (end < 0) return kept + value.slice(done);
      kept += value.slice(done, start) + blank(value.slice(start, end + 3));
      done = end + 3;
    }
  };
  const maskText = value => keepText ? value : maskComments(maskCode(value));
  const maskCells = line => markdownCellSplit(line).map(maskText).join('|');
  // The comments the website hides, read once for the whole text (markdownCommentMask): a line of
  // one keeps only its quote marks, a line it ends before text its marks in front (comment_free_lines).
  const original = String(text || '').split('\n');
  const lines = (keepText ? String(text || '') : markdownCommentMask(String(text || ''))).split('\n')
    .map((line, at) => /[^ \t>\u001a]/.test(line) ? line.replace(/\u001a+$/, mark => ' '.repeat(mark.length))
      : original[at].match(/^[ \t>]*/)[0] + ' '.repeat(line.length - original[at].match(/^[ \t>]*/)[0].length));
  const out = [];
  let unit = [], unitKind = '', codeMark = '', listIndent = -1;
  let unitFirst = 0;
  const note = (kind, first, count = 1) => { if (units) units.push({kind, first, count}); };
  const flush = () => { if (unit.length) { out.push(maskText(unit.join('\n'))); note(unitKind, unitFirst, unit.length); } unit = []; unitKind = ''; };
  const add = (kind, line, index) => { if (unitKind !== kind) flush(); if (!unit.length) unitFirst = index; unitKind = kind; unit.push(line); };
  const enterItem = indent => { if (listIndent < 0 || indent < listIndent + 2) listIndent = -1; };
  for (let i = 0; i < lines.length; i++) {
    const line = lines[i];
    const stripped = markdownStrip(line);
    const fence = markdownCodeFence(line);
    if (codeMark) {
      if (fence && fence.mark[0] === codeMark[0] && fence.mark.length >= codeMark.length && !fence.info) codeMark = '';
      out.push(blank(line)); note(codeMark ? 'code' : 'fence-close', i);
      continue;
    }
    if (fence) { flush(); enterItem(fence.indent); codeMark = fence.mark; out.push(blank(line)); note('fence-open', i); continue; }
    if (!stripped) { flush(); out.push(line); note('blank', i); continue; }
    if (markdownTableStartsAt(lines, i)) {
      flush(); enterItem(markdownExpandTabs(line).length - markdownStripStart(markdownExpandTabs(line)).length);
      out.push(maskCells(line), lines[i + 1]); note('table', i); note('table-separator', i + 1);
      i += 2;
      while (i < lines.length && markdownTableRow(lines[i], false)) { note('table', i); out.push(maskCells(lines[i++])); }
      i--;
      continue;
    }
    // A heading, a rule or a table indented under a list item stays in it (WD-03).
    if (MARKDOWN_HR_RE.test(stripped)) { flush(); enterItem(markdownExpandTabs(line).length - markdownStripStart(markdownExpandTabs(line)).length); out.push(line); note('hr', i); continue; }
    if (MARKDOWN_HEADING_RE.test(stripped)) { flush(); enterItem(markdownExpandTabs(line).length - markdownStripStart(markdownExpandTabs(line)).length); out.push(maskText(line)); note('heading', i); continue; }
    if (stripped.startsWith('>')) {
      let end = i;
      const heads = [], contents = [], tails = [];
      while (end < lines.length && markdownStrip(lines[end]).startsWith('>')) {
        const raw = lines[end];
        const inner = markdownStrip(raw);
        const lead = raw.length - markdownStripStart(raw).length;
        const skip = inner[1] === ' ' ? 2 : 1;
        heads.push(raw.slice(0, lead + skip));
        contents.push(inner.slice(skip));
        tails.push(raw.slice(lead + inner.length));
        end++;
      }
      if (contents.some(content => markdownStrip(content))) {
        flush();
        enterItem(markdownExpandTabs(line).length - markdownStripStart(markdownExpandTabs(line)).length);
        const inner = units ? [] : null;
        const innerStarts = new Set([0]);
        const masked = depth < MARKDOWN_MAX_QUOTE_DEPTH ? markdownWithoutCode(contents.join('\n'), depth + 1, innerStarts, keepText, inner).split('\n') : maskText(contents.join('\n')).split('\n');
        if (inner && depth >= MARKDOWN_MAX_QUOTE_DEPTH) inner.push({kind: 'paragraph', first: 0, count: contents.length});
        // A unit inside a quote: its lines start after the quote marks.
        for (const found of inner || []) units.push({kind: found.kind, first: found.first + i, count: found.count, cols: Array.from({length: found.count}, (_, k) => heads[found.first + k].length + (found.cols ? found.cols[k] : 0))});
        // The "> " of each line is no text of the quote: a link whose title
        // stands on the next line of a quote reads as on the website (PC-7).
        // A block of the quote stays one block: each line was one, and braces or a link text over two
        // lines of one quoted paragraph were not read - the wrong picture was removed (NG-04b).
        let at = 0, group = [];
        masked.forEach((content, index) => {
          if (index && innerStarts.has(at)) { out.push(group.join('\n')); group = []; }
          group.push(spaces(heads[index]) + content + tails[index]);
          at += content.length + 1;
        });
        out.push(group.join('\n'));
        i = end - 1;
        continue;
      }
      listIndent = -1;
      for (; i < end; i++) add('paragraph', lines[i], i);
      i--;
      continue;
    }
    const expanded = markdownExpandTabs(line);
    const item = MARKDOWN_LIST_ITEM_RE.exec(expanded);
    if (item) { flush(); if (listIndent < 0) listIndent = item[1].length; add('item', line, i); continue; }
    const indent = expanded.length - expanded.replace(/^ +/, '').length;
    if (listIndent >= 0 && indent >= listIndent + 2 && unitKind !== 'paragraph') { add('item', line, i); continue; }
    listIndent = -1;
    add('paragraph', line, i);
  }
  flush();
  if (blockStarts) {
    let position = 0;
    for (const block of out) { blockStarts.add(position); position += block.length + 1; }
  }
  return out.join('\n');
}
function markdownTargetEnd(source, targetStart) {
  let cursor = targetStart;
  let nested = 0;
  while (cursor < source.length && cursor - targetStart <= 4000) {
    const char = source[cursor];
    if (char === '\\' && cursor + 1 < source.length) { cursor += 2; continue; }
    // A title in quotes after the address may hold a lone ")" or "(": the
    // target ends after its closing quote, as the website reads it (KL-1).
    if ((char === '"' || char === "'") && nested === 0) {
      const before = source.slice(targetStart, cursor);
      const address = before.trim();
      if (address && /\s$/.test(before) && (/^<[^<>\n]*>$/.test(address) || !/\s/.test(address))) {
        let close = cursor;
        do { close = source.indexOf(char, close + 1); } while (close >= 0 && close - targetStart <= 4000 && markdownCharacterIsEscaped(source, close));
        if (close >= 0 && close - targetStart <= 4000) {
          const gap = /[ \t]*/y;
          gap.lastIndex = close + 1;
          gap.exec(source);
          if (source[gap.lastIndex] === ')') return gap.lastIndex;
        }
      }
    }
    if (char === '(') nested++;
    else if (char === ')') { if (nested === 0) return cursor; nested--; }
    cursor++;
  }
  return -1;
}
// A link text holds its brackets in pairs: in "[at] … ![Bild](x)" the "[at]" closes first.
function markdownBracketsBalance(source, start, end) {
  let depth = 0;
  for (let at = start; at < end; at++) {
    if (source[at] !== '[' && source[at] !== ']') continue;
    if (markdownCharacterIsEscaped(source, at)) continue;
    depth += source[at] === '[' ? 1 : -1;
    if (depth < 0) return false;
  }
  return depth === 0;
}
// Where the text of a link ends, as the website reads it: the "](" of an image
// inside belongs to that image, so a logo with words stays one link (B-1).
function markdownLinkLabelEnd(source, labelStart, blockStarts = null) {
  let at = labelStart;
  let limit = Math.min(source.length, labelStart + 1002);
  while (at < limit) {
    const close = source.slice(0, limit).indexOf('](', at);
    const image = close >= 0 ? source.lastIndexOf('![', close - 1) : -1;
    if (image < at || !markdownBracketsBalance(source, image + 2, close)) return close;
    const end = markdownTargetEnd(source, close + 2);
    if (end < 0) return close;
    let after = end + 1;
    const shut = markdownBracesEnd(source, after, blockStarts);
    if (shut >= 0) after = shut + 1;
    limit = Math.min(source.length, limit + after - close);
    at = after;
  }
  return -1;
}
// The "}" of the braces opened at ``at`` behind an image or a link, read as the website reads them: within 1000
// characters and in the same block. A later paragraph is no part of them; removing the image removed it (NG-04a).
function markdownBracesEnd(source, at, blockStarts) {
  const shut = source[at] === '{' ? source.slice(at + 1, Math.min(source.length, at + 1002)).indexOf('}') : -1;
  return shut < 0 || markdownCrossesBlock(source, at, at + 1 + shut, blockStarts) ? -1 : at + 1 + shut;
}
// Whether a block starts between from and to: the website reads a link or its braces inside one block.
function markdownCrossesBlock(source, from, to, blockStarts) {
  for (let line = source.indexOf('\n', from); line >= 0 && line < to; line = source.indexOf('\n', line + 1)) if (blockStarts?.has(line + 1)) return true;
  return false;
}
function markdownImages(text) {
  const raw = String(text || '');
  const blockStarts = new Set();
  const source = markdownWithoutCode(raw, 0, blockStarts);
  const view = markdownWithoutCode(raw, 0, null, true);
  const images = [];
  const linkTexts = [];
  let index = 0;
  while (index < source.length) {
    const isImage = source.startsWith('![', index);
    const isLink = source[index] === '[' && (index === 0 || source[index - 1] !== '!');
    if (!isImage && !isLink) { index++; continue; }
    const labelStart = index + (isImage ? 2 : 1);
    if (isLink) {
      // A link whose text holds images: they are part of the link, no figures.
      const close = markdownLinkLabelEnd(source, labelStart, blockStarts);
      const targetEnd = close > labelStart ? markdownTargetEnd(source, close + 2) : -1;
      // Its end with the braces behind it: removing its one image removes the link around it as well (NG-04).
      const shut = targetEnd > close + 2 ? markdownBracesEnd(source, targetEnd + 1, blockStarts) : -1;
      const linkEnd = shut >= 0 ? shut + 1 : targetEnd + 1;
      // A link text over two blocks is none: the image in it is a figure there, and found as one (NG-04a).
      if (targetEnd > close + 2 && source.slice(labelStart, close).includes('![') && markdownBracketsBalance(source, labelStart, close) && !markdownCrossesBlock(source, labelStart, close, blockStarts)) linkTexts.push([labelStart, close, linkEnd]);
    }
    const labelEnd = source.slice(labelStart, Math.min(source.length, labelStart + 1002)).indexOf('](');
    if (labelEnd < 0 || (!isImage && labelEnd === 0) || !markdownBracketsBalance(source, labelStart, labelStart + labelEnd)) { index++; continue; }
    // The website reads a link inside one block: a lone "[" does not reach into the next one.
    let crossesBlock = false;
    for (let at = source.indexOf('\n', labelStart); at >= 0 && at < labelStart + labelEnd; at = source.indexOf('\n', at + 1)) crossesBlock = crossesBlock || blockStarts.has(at + 1);
    if (crossesBlock) { index++; continue; }
    const targetStart = labelStart + labelEnd + 2;
    const targetEnd = markdownTargetEnd(source, targetStart);
    if (isLink && source.startsWith('![', labelStart) && targetEnd >= 0) {
      // A link around an image: the image inside is the image to edit.
      const shut = markdownBracesEnd(source, targetEnd + 1, blockStarts);
      if (source.startsWith('](', shut >= 0 ? shut + 1 : targetEnd + 1)) { index++; continue; }
    }
    if (targetEnd < 0 || targetEnd === targetStart) { index++; continue; }
    let end = targetEnd + 1;
    let attrs = '';
    const shut = markdownBracesEnd(source, end, blockStarts);
    if (shut >= 0) { attrs = raw.slice(end + 1, shut); end = shut + 1; }
    if (isImage) {
      const target = parseMarkdownTarget(view.slice(targetStart, targetEnd));
      // The website shows an image that is a link's whole text inside that link, not as a figure (N8-3).
      const box = linkTexts.find(([from, to]) => index >= from && end <= to);
      // The one image of a link with a size or an alignment is a figure there (JP-9).
      const sole = !!box && !source.slice(box[0], index).trim() && !source.slice(end, box[1]).trim();
      const linkFigure = sole && imagePlacementGiven(attrs);
      // The link it alone stands in, also without a size: edited from the text, it goes with it (T04).
      images.push({start: index, end, raw: raw.slice(index, end), alt: raw.slice(labelStart, labelStart + labelEnd), url: target.url, rawUrl: target.rawUrl, caption: target.caption, attrs, linked: !!box, linkFigure, link: linkFigure ? [box[0] - 1, box[2]] : null, soleLink: sole ? [box[0] - 1, box[2]] : null});
    }
    index = end;
  }
  return images;
}
// The image whose Markdown holds the cursor - inside it, not right behind it, where the button inserts one -,
// counted among the images of its address like the figures of the preview. Safari hands no click on to the
// preview, a frame without scripts, so this is the way to the dialog there, and with the keyboard (V102-08).
function imageUnderCursor() {
  const from = el.body.selectionStart, to = el.body.selectionEnd;
  // A linked image without a size has no figure in the preview, but from the text it is edited too (N05).
  const images = markdownImages(el.body.value).filter(image => image.url);
  const found = images.find(image => image.start < from && to < image.end);
  if (!found) return null;
  const normalized = normalizeMediaUrl(found.url);
  return {src: found.url, occurrence: images.filter(image => normalizeMediaUrl(image.url) === normalized).indexOf(found)};
}
function parseImageMarkdownBySrc(src, occurrence = 0, fromText = false) {
  const normalized = normalizeMediaUrl(src);
  // Counted like the preview's figures: a linked image has one only with a size or an alignment. From the text
  // (the cursor in the image, V102-08) every image counts, a linked one without a size too (N05).
  const matching = markdownImages(el.body.value).filter(image => (fromText || !image.linked || image.linkFigure) && image.url && normalizeMediaUrl(image.url) === normalized);
  const found = matching[occurrence];
  return found ? {start: found.start, end: found.end, link: found.link, soleLink: found.soleLink, raw: found.raw, alt: found.alt, url: found.url, rawUrl: found.rawUrl, caption: found.caption, ...imageOptionsFromAttrs(found.attrs)} : null;
}
// A media item names its file with url (used_by, deleting, choosing) and gives
// its address with href: a file put into static/ by hand may have "#" or "%" in
// its name, and the path as an address showed or inserted another file (WS-01).
function mediaHref(item) { return item?.href || item?.url || ''; }
function normalizeMediaUrl(url) {
  try { return new URL(url, location.origin).pathname; } catch { return String(url || '').split('?')[0]; }
}
async function editImageBySrc(src, occurrence = 0, fromText = false) {
  const found = parseImageMarkdownBySrc(src, occurrence, fromText);
  if (!found) { toast('This image could not be found unambiguously in the Markdown.', true); return; }
  // The dialog shows the text as the website does; a text left as it was stays as it was written (WS-06).
  const shownAlt = unescapeMarkdownPunctuation(found.alt);
  const data = await modalDialog({title:'Edit image', text:'Werkstatt updates the Markdown code in the editor.', fields:[
    {name:'action', label:'Aktion', type:'select', value:'update', options:[{value:'update', label:'Update image data'}, {value:'remove', label:'Remove image from content'}]},
    {name:'alt', label:'Alt text', value:shownAlt},
    {name:'caption', label:'Caption optional', value:found.caption},
    ...imageOptionFields(found)
  ], okText:'Apply'});
  if (!data) return;
  if (data.action === 'remove') {
    // A linked image goes with the link around it: "[](/ziel/)" stayed and the website showed it as text (NG-04).
    const [from, to] = found.link || found.soleLink || [found.start, found.end];
    const before = el.body.value.slice(0, from);
    const after = el.body.value.slice(to);
    // Only the line breaks around the image close up; code elsewhere keeps its blank lines (N8-4).
    const head = before.replace(/\n+$/, '');
    const tail = after.replace(/^\n+/, '');
    const breaks = Math.min(2, before.length - head.length + after.length - tail.length);
    replaceBodyRange(head && tail ? '\n'.repeat(breaks) : '', head.length, to + after.length - tail.length);
  } else {
    const titlePart = markdownTitlePart(data.caption);
    // A linked image is a figure with its caption only with a size or an alignment: original size is written (NG-05),
    // also beside a zoom setting - {lightbox=no} alone made it a plain linked picture without its caption (NG-05a).
    let attrPart = attrsFromData(data);
    // A linked image without a size shows a caption only as such a figure too (T04); without one it stays as it was.
    if ((found.link || (found.soleLink && titlePart)) && !imagePlacementGiven(attrPart)) attrPart = `{size=original${attrPart ? ' ' + attrPart.slice(1, -1) : ''}}`;
    const alt = (data.alt || '').trim() === shownAlt.trim() ? found.alt.trim() : markdownPlainText((data.alt || '').trim());
    replaceBodyRange(`![${alt}](${found.rawUrl || found.url}${titlePart})${attrPart}`, found.start, found.end, 'select');
  }
  await previewCurrent(false);
}
const boundPreviewDocuments = new WeakSet();

// A-03: the place of the keyboard in the preview, the image that has the
// focus there with its ring shown. A preview drawn anew gives the focus to the
// image at the same place; a mouse leaves no ring and nothing is carried.
// The link around the picture, not one in its caption, or the figure itself.
function previewImageControl(fig) {
  const link = fig.querySelector('img')?.closest('a[href]');
  return link && fig.contains(link) ? link : fig;
}
function focusCarriedPreviewImage() {
  try {
    const doc = el.previewFrame.contentDocument;
    if (state.previewFocusCarry == null || !doc || !boundPreviewDocuments.has(doc)) return;
    if (document.activeElement !== el.previewFrame || doc.activeElement !== doc.body) return;
    const fig = doc.querySelectorAll('figure.image-block')[state.previewFocusCarry];
    if (fig) previewImageControl(fig).focus();
  } catch { /* the preview is being replaced */ }
}
function previewKeyboardImageIndex(doc) {
  try {
    const active = doc?.activeElement;
    if (document.activeElement !== el.previewFrame || !active || active === doc.body || !active.matches(':focus-visible')) return null;
    const fig = active.closest('figure.image-block');
    return fig ? Array.from(doc.querySelectorAll('figure.image-block')).indexOf(fig) : null;
  } catch { return null; }
}

function bindPreviewImageEditing() {
  try {
    const doc = el.previewFrame.contentDocument;
    // A document still being read is bound once it is read; one already bound
    // keeps its listeners, a second set would open each dialog twice.
    if (!doc || doc.readyState === 'loading' || boundPreviewDocuments.has(doc)) return;
    boundPreviewDocuments.add(doc);
    const events = previewDeliversEvents(doc);
    const occurrenceByUrl = new Map();
    const figures = Array.from(doc.querySelectorAll('figure.image-block'));
    figures.forEach((fig, index) => {
      const link = fig.querySelector('a.image-zoom-link');
      const img = fig.querySelector('img');
      const src = link?.getAttribute('href') || img?.getAttribute('src') || '';
      const normalized = normalizeMediaUrl(src);
      const occurrence = occurrenceByUrl.get(normalized) || 0;
      occurrenceByUrl.set(normalized, occurrence + 1);
      if (!events) {
        // Safari: a click or a key in the preview never reaches Werkstatt, so
        // the image is no control there. It says how it is edited (L-07, V102-08).
        // Its link - to enlarge it, or its own - is none in the preview either:
        // it said "Enlarge image" over the picture and kept a Tab stop (WS110-01).
        const hint = tr('To edit it, put the cursor into this image in the text and click “Image”.');
        fig.title = hint;
        const control = previewImageControl(fig);
        if (control !== fig) {
          control.removeAttribute('href');
          control.title = hint;
          control.style.cursor = 'auto';
        }
        return;
      }
      fig.title = tr('Edit image');
      fig.style.cursor = 'pointer';
      fig.addEventListener('click', ev => {
        ev.preventDefault();
        ev.stopPropagation();
        editImageBySrc(src, occurrence);
      }, true);
      // A-03, A-05: every image is one control that edits it, for the keyboard
      // and a screen reader alike: its link (to enlarge it, or its own), named
      // so instead of "Enlarge image", or else the figure with a Tab stop.
      const alt = (img?.getAttribute('alt') || '').trim();
      const control = previewImageControl(fig);
      if (control === fig) fig.tabIndex = 0;
      control.setAttribute('role', 'button');
      control.setAttribute('aria-label', alt ? `${tr('Edit image')}: ${alt}` : tr('Edit image'));
      control.title = tr('Edit image');
      control.addEventListener('keydown', ev => {
        if (ev.target !== control || (ev.key !== 'Enter' && ev.key !== ' ')) return;
        ev.preventDefault();
        editImageBySrc(src, occurrence);
      });
    });
    if (el.modal.hidden) focusCarriedPreviewImage();
  } catch {}
}

// A-02: the skip link takes the keyboard to the work area that is shown now:
// the content list, a section, the editor or the media library.
function skipToWorkArea(ev) {
  ev.preventDefault();
  const area = ['#browserPane', '#workspacePane', '.editor-pane', '#mediaWorkspace']
    .map(selector => document.querySelector(selector))
    .find(node => node && !node.hidden && node.getClientRects().length && getComputedStyle(node).display !== 'none');
  if (!area) return;
  area.classList.add('skip-target');
  if (!area.hasAttribute('tabindex')) area.setAttribute('tabindex', '-1');
  area.focus();
}

function clearEditorAfterProjectReset() {
  // The emptied editor is a new entry: a preview answer still on its way
  // belongs to the old content and must not fill the emptied frame again.
  state.editorEntry += 1;
  state.currentType = 'post';
  state.currentSlug = null;
  state.originalSlug = null;
  state.lastAutoSlug = '';
  state.lastAutoPageMenuLabel = '';
  updateTypeUi();
  el.title.value = '';
  el.slug.value = '';
  el.date.value = localDateTimeValue();
  el.modified.value = '';
  updateModifiedDisplay('');
  el.status.value = 'entwurf';
  el.category.value = '';
  el.tags.value = '';
  el.summary.value = '';
  el.featuredImage.value = ''; el.featuredImageCaption.value = '';
  el.postImage.value = ''; el.postImageAlt.value = ''; el.postSortOrder.value = '';
  el.seoTitle.value = '';
  el.postMetaDescription.value = '';
  el.canonical.value = '';
  setRobotsEditor('content', 'inherit', 'inherit', 'inherit', 'inherit');
  el.pageMenuLabel.value = '';
  el.pageSortOrder.value = '100';
  el.pageShowInMenu.checked = false;
  loadEditorBody('');
  if (el.previewFrame) el.previewFrame.srcdoc = '';
  updateCounters();
  rememberUntouchedEntry();
}
function resetResultToast(data = {}) {
  const backup = data.backup || tr('created');
  if (data.public_rebuilt) return trf('Reset done. Backup: {backup}. public/ rebuilt.', {backup});
  if (data.public_error) return trf('Reset done. Backup: {backup}. public/ was discarded; please build the website again.', {backup});
  return trf('Reset done. Backup: {backup}', {backup});
}
async function resetWerkstatt(mode, button = null) {
  const messages = {
    design: 'Werkstatt creates a backup first. Then design and interface are reset, including your own CSS in static/custom.css and your own HTML.',
    menus_widgets: 'Werkstatt creates a backup first. Then menus and widgets are reset.',
    structure: 'Werkstatt creates a backup first. Then structure and permalinks are reset.',
    settings: 'Werkstatt creates a backup first. Then all settings are reset, including your own CSS in static/custom.css and your own HTML.',
    demo_content: 'Werkstatt creates a backup first. Then a localized sample post is restored.',
    project: 'Werkstatt creates a backup first. Then the complete project is reset to an empty starting state. Content, pages, media, trash, tags and the old built output are removed; then public/ is rebuilt fresh and empty.'
  };
  const text = messages[mode] || 'Werkstatt creates a backup first. Then the selected area is reset.';
  // A reset fills forms and editor anew, also outside the reset area, and
  // its safety backup holds only what was saved (UF03).
  const settled = await settleUnsavedChanges('Reset with unsaved changes?', 'Resetting loads the project anew. Save the unsaved changes first, or discard them?');
  if (!settled) return;
  if (!(await confirmDialog('Reset?', text, 'Reset'))) return;
  const settledNow = await settleBeforeReplacing(settled, 'Reset with unsaved changes?', 'Resetting loads the project anew. Save the unsaved changes first, or discard them?');
  if (!settledNow) return;
  const run = async () => {
    try {
      await runOperationProgress({title:'Resetting Werkstatt', message:'Creating a safety backup first …', detail:'The selected area will then be rebuilt in a controlled way.'}, update => replaceProjectAfterSaves(async () => {
        const data = await api('/api/reset', {method:'POST', body: JSON.stringify({mode})});
        update({message:'Loading the reset state …', detail:'Updating interface, content and local output.'});
        applyRestoredState(data);
        if (mode === 'project' || mode === 'demo_content') clearEditorAfterProjectReset();
        renderPosts();
        renderPages();
        renderTags();
        renderTrash();
        renderSafety();
        setClean('settings');
        setClean('content');
        toast(resetResultToast(data));
        // The reset built the website already; links moved after it are built in again (WS-102-04, N02).
        offerMovedLinks(data.moved_links).then(moved => { if (moved) buildSite(true).catch(() => {}); }).catch(() => {});
      }));
    } catch (err) { toast(err.message, true); }
  };
  return withButtonBusy(button, 'Resetting …', run);
}


function renderStructurePreview() {
  const rows = state.structure || [];
  if (!el.structurePreview) return;
  if (!rows.length) { el.structurePreview.innerHTML = '<p class="hint">After saving, the structure will be shown here.</p>'; return; }
  el.structurePreview.innerHTML = rows.map(row => `<div class="structure-row"><strong>${escapeHtml(row.name)}</strong><code>${escapeHtml(row.url)}</code><span>${escapeHtml(row.note || '')}</span></div>`).join('');
}
function structureDirtyPreview() {
  const mode = el.postUrlMode.value;
  const sec = '/' + slugPathFromTitle(el.postSectionSlug.value, 'blog') + '/';
  const catBase = '/' + slugPathFromTitle(el.categorySlug.value, 'kategorien') + '/';
  const tagBase = '/' + slugPathFromTitle(el.tagsSlug.value, 'tags') + '/';
  const arch = '/' + slugPathFromTitle(el.archiveSlug.value, 'archiv') + '/';
  const search = '/' + slugPathFromTitle(el.searchSlug.value, 'suche') + '/';
  const rows = [{name:'Home page', url:'/', note:'always active'}];
  if (mode === 'root') rows.push({name:'Beiträge', url:'/{slug}/', note:'directly under the domain'});
  if (mode === 'section') { rows.push({name:'Beiträge', url: sec + '{slug}/', note:'in a freely named section'}); if (el.postIndexEnabled.checked) rows.push({name:'Post index', url: sec, note:'automatic index'}); }
  if (mode === 'category') rows.push({name:'Beiträge', url:'/' + tr('{category}') + '/{slug}/', note:'permalink contains the post category'});
  if (mode === 'date') rows.push({name:'Beiträge', url:'/YYYY/MM/{slug}/', note:'date-based permalinks'});
  if (el.categoryEnabled.checked) {
    rows.push({name:'Kategorien', url: catBase, note:'index of all categories'});
    rows.push({name:'Category pages', url: catBase + tr('{category}') + '/', note:'automatic index pages from post categories'});
  }
  if (el.tagsEnabled.checked) {
    rows.push({name:'Tags', url: tagBase, note:'index of all tags'});
    rows.push({name:'Tag pages', url: tagBase + '{tag}/', note:'automatically from post tags'});
  }
  if (el.archiveEnabled.checked) rows.push({name:'Archiv', url: arch, note:'automatic index'});
  if (el.searchEnabled.checked) rows.push({name:'Search', url: search, note:'local in-browser search, no external services'});
  if (el.rssEnabled.checked) rows.push({name:'RSS', url:'/feed.xml', note:'feed file'});
  rows.push({name:'Static pages', url:'/' + tr('{page-slug}') + '/', note:'from the Pages tab'});
  state.structure = rows; renderStructurePreview();
}
function updateCounters() { const md = el.metaDescription.value.length; el.metaDescriptionCount.textContent = trf('{n} characters. Recommended: about 120–156 characters. Used as a fallback for search snippets and social previews.', {n: md}); const pd = el.postMetaDescription.value.length; el.postMetaDescriptionCount.textContent = trf('{n} characters. Recommended: about 120–156 characters.', {n: pd}); }
// The address made from the title of a new entry avoids the ones in use, the
// way an uploaded file gets "-2": a second post with the same title failed on
// saving with a message about a field in the closed details (FT-16).
function freeAutoSlug(slug) {
  if (!slug) return slug;
  const taken = new Set([...(state.posts || []), ...(state.pages || [])].map(item => String(item.slug || '')));
  const isPage = state.currentType === 'page';
  const site = state.site || {};
  let parent = '';
  if (!isPage) {
    if (site.post_url_mode === 'section') parent = slugPathFromTitle(site.post_section_slug, 'blog') + '/';
    else if (site.post_url_mode === 'category') parent = slugFromTitle(el.category.value.trim() || site.category_permalink_fallback || 'allgemein') + '/';
    else if (site.post_url_mode === 'date') {
      const date = (el.date.value || localDateTimeValue()).slice(0, 7);
      parent = date.replace('-', '/') + '/';
    }
  }
  for (const path of state.reserved_paths?.[isPage ? 'pages' : 'posts'] || []) {
    if (path.startsWith(parent)) taken.add(path.slice(parent.length));
  }
  let free = slug;
  for (let n = 2; taken.has(free); n++) {
    const suffix = '-' + n;
    free = slug.slice(0, Math.min(86, 90 - suffix.length)).replace(/-+$/, '') + suffix;
  }
  return free;
}
function updateSlugFromTitle() {
  if (!state.currentSlug) {
    const current = el.slug.value.trim();
    const next = slugFromTitle(el.title.value).slice(0, 90).replace(/-+$/, '');
    if (!current || current === state.lastAutoSlug) { const free = freeAutoSlug(next); el.slug.value = free; state.lastAutoSlug = free; }
  }
  if (state.currentType === 'page') {
    const currentMenuLabel = el.pageMenuLabel.value;
    if (!currentMenuLabel.trim() || currentMenuLabel === state.lastAutoPageMenuLabel) {
      const label = pageMenuLabelFrom(el.title.value);
      el.pageMenuLabel.value = label;
      state.lastAutoPageMenuLabel = label;
    }
  }
}
// A menu label has at most 200 characters, a title 300: the whole title as
// the label refused the page, its menu link switched off or not (W-04).
function pageMenuLabelFrom(title) { return Array.from(String(title || '')).slice(0, 200).join(''); }
function toggleZen(forceOff = false) {
  if (!document.body.classList.contains('editor-mode') && !forceOff) {
    toast('Zen mode is only available in the editor.', true);
    return;
  }
  const wasZen = document.body.classList.contains('zen');
  if (!wasZen && !forceOff) state.previewBeforeZen = !!state.editorPreviewVisible;
  if (forceOff) document.body.classList.remove('zen');
  else document.body.classList.toggle('zen');
  const isZen = document.body.classList.contains('zen');
  if (isZen) {
    state.editorPreviewVisible = false;
    applyEditorPreviewPreference();
    if (el.previewPane) el.previewPane.hidden = true;
    el.body.focus();
  } else if (wasZen && document.body.classList.contains('editor-mode')) {
    state.editorPreviewVisible = !!state.previewBeforeZen;
    applyEditorPreviewPreference();
    clearTimeout(state.previewTimer);
    if (state.editorPreviewVisible) previewCurrent(false);
  }
  el.zenBtn.textContent = isZen ? 'Leave Zen' : 'Zen';
}

function bindEvents() {
  bindRobotsEditors();
  document.addEventListener('click', ev => {
    if (!ev.target.closest('.action-menu')) closeActionMenus();
  });
  document.addEventListener('keydown', ev => {
    if (ev.key === 'Escape') closeActionMenus();
  });
  document.getElementById('skipToWork')?.addEventListener('click', skipToWorkArea);
  el.newPageBtn.addEventListener('click', newPage); el.saveBtn.addEventListener('click', ev => withButtonBusy(ev.currentTarget, 'Saving …', () => saveCurrent())); if (el.editorDetailsBtn) el.editorDetailsBtn.addEventListener('click', toggleEditorDetails); el.previewBtn.addEventListener('click', toggleEditorPreview); el.buildBtn.addEventListener('click', ev => withButtonBusy(ev.currentTarget, 'Baue …', () => buildSite())); el.openSiteBtn.addEventListener('click', ev => withButtonBusy(ev.currentTarget, 'Opening …', () => openSite())); el.openFolderBtn.addEventListener('click', ev => withButtonBusy(ev.currentTarget, 'Opening folder …', () => openPublicFolder())); el.zenBtn.addEventListener('click', () => toggleZen()); el.quitBtn.addEventListener('click', shutdownStudio);
  for (const name of ['posts','pages','structure','design','tags','menu','widgets','media','import','safety','trash','reset','help','about']) el[name + 'Tab'].addEventListener('click', () => navigateToPanel(name));
  $$('[data-help-panel]').forEach(btn => btn.addEventListener('click', () => navigateToPanel(btn.dataset.helpPanel)));
  $$('[data-copy-about]').forEach(btn => btn.addEventListener('click', () => copyAboutValue(btn)));
  el.postSearch.addEventListener('input', renderPosts); if (el.refreshMediaBtn) el.refreshMediaBtn.addEventListener('click', () => refreshMedia());
  for (const btn of [el.mediaUploadImageBtn, el.mediaUploadImageBtn2]) if (btn) btn.addEventListener('click', () => el.mediaImageInput.click());
  for (const btn of [el.mediaUploadFileBtn, el.mediaUploadFileBtn2]) if (btn) btn.addEventListener('click', () => el.mediaFileInput.click());
  for (const btn of [el.deleteUnusedMediaBtn, el.deleteUnusedMediaBtn2]) if (btn) btn.addEventListener('click', deleteUnusedMedia);
  if (el.mediaImageInput) el.mediaImageInput.addEventListener('change', () => uploadMediaLibrary(el.mediaImageInput, 'image'));
  if (el.mediaFileInput) el.mediaFileInput.addEventListener('change', () => uploadMediaLibrary(el.mediaFileInput, 'download'));
  for (const field of [el.mediaSearch, el.mediaFilter, el.mediaSort]) if (field) field.addEventListener('input', renderMedia);
  if (el.mediaViewGrid) el.mediaViewGrid.addEventListener('click', () => { state.mediaView = 'grid'; el.mediaViewGrid.classList.add('active'); el.mediaViewList.classList.remove('active'); renderMedia(); });
  if (el.mediaViewList) el.mediaViewList.addEventListener('click', () => { state.mediaView = 'list'; el.mediaViewList.classList.add('active'); el.mediaViewGrid.classList.remove('active'); renderMedia(); });
  $$('[data-reset-mode]').forEach(btn => btn.addEventListener('click', () => resetWerkstatt(btn.dataset.resetMode, btn))); if (el.themePreviewCards) el.themePreviewCards.addEventListener('click', ev => { const btn = ev.target.closest('[data-theme]'); if (!btn) return; el.siteTheme.value = btn.dataset.theme; renderThemeCards(); updateDesignPreview(); setDirty(true, 'settings'); }); if (el.designOpenPreviewBtn) el.designOpenPreviewBtn.addEventListener('click', () => openSite()); el.saveSiteBtn.addEventListener('click', () => saveSettings().catch(() => {})); el.saveStructureBtn.addEventListener('click', () => saveSettings().catch(() => {})); el.saveMenuBtn.addEventListener('click', () => saveSettings().catch(() => {})); el.saveWidgetsBtn.addEventListener('click', () => saveWidgetsSettings().catch(() => {})); el.addMenuBtn.addEventListener('click', () => addMenuItemDialog(el.menuList)); el.addFooterMenuBtn.addEventListener('click', () => addMenuItemDialog(el.footerMenuList)); el.addWidgetMenuBtn.addEventListener('click', () => addMenuItemDialog(el.widgetMenuList)); el.addWidgetBtn.addEventListener('click', addWidgetItem);
  if (el.addTagBtn) el.addTagBtn.addEventListener('click', addTag); if (el.newTagName) el.newTagName.addEventListener('keydown', ev => { if (ev.key === 'Enter') addTag(); }); el.studioMode.addEventListener('change', () => { applyStudioMode(el.studioMode.value); setDirty(true, 'settings'); }); if (el.studioLanguage) el.studioLanguage.addEventListener('change', () => { changeStudioLanguage(el.studioLanguage.value).catch(err => toast(err.message, true)); }); if (el.zenWidth) el.zenWidth.addEventListener('change', () => { applyZenSettings(); setDirty(true, 'settings'); }); if (el.zenFontSize) el.zenFontSize.addEventListener('change', () => { applyZenSettings(); setDirty(true, 'settings'); });
  const systemColorScheme = window.matchMedia?.('(prefers-color-scheme: dark)');
  if (systemColorScheme) systemColorScheme.addEventListener('change', () => { if (el.siteColorMode?.value === 'auto') updateDesignPreview(); });
  [el.customHeadHtml, el.customBodyHtml, el.siteTitle, el.siteSubtitle, el.showSubtitle, el.footerMenuEnabled, el.siteAuthor, el.siteBaseUrl, el.siteLanguage, el.introEnabled, el.introTitle, el.introText, el.metaDescription, el.socialImage, el.socialImageAlt, el.siteFavicon, el.siteLogo, el.headerBranding, el.siteTheme, el.customAccent, el.siteAccent, el.titleMark, el.customPalette, el.backgroundColor, el.panelColor, el.textColor, el.lineColor, el.codeBackgroundColor, el.siteWidth, el.siteColorMode, el.siteLayout, el.siteListLayout, el.postTitleSize, el.typographyStyle, el.contentDensity, el.blockStyle, el.cornerStyle, el.shadowStyle, el.headerStyle, el.imageLightbox, el.showFeaturedImagePost, el.showFeaturedImageList, el.showPostSummaryDetail, el.fediverseShareEnabled, el.backToTopEnabled, el.showPageSummaryDetail, el.showDate, el.showDateTime, el.showTags, el.showCategory, el.showReadingTime, el.showAuthorPublic, el.showModifiedDate, el.showModifiedTime, el.showPageDate, el.showPageDateTime, el.showPageModifiedDate, el.showPageModifiedTime, el.showStatus, el.readingWpm, el.paginationEnabled, el.postsPerPage, el.sidebarEnabled, el.sidebarPosition, el.sidebarMobile, el.footerText, el.footerAlign, el.showLastUpdated, el.lastUpdatedPosition, el.lastUpdatedText, el.searchHeaderPosition, el.customCss].forEach(field => {
    if (!field) return;
    const handler = () => { if (field === el.customPalette || field === el.customAccent) updatePaletteFields(); else updateDesignPreview(); setDirty(true, 'settings'); updateCounters(); };
    field.addEventListener('input', handler);
    field.addEventListener('change', handler);
  });
  [el.postUrlMode, el.postSectionSlug, el.postSectionTitle, el.postSectionDescription, el.postIndexEnabled, el.categoryEnabled, el.categorySlug, el.categoryFallback, el.tagsEnabled, el.tagsSlug, el.archiveEnabled, el.archiveSlug, el.searchEnabled, el.searchSlug, el.searchHeaderPosition, el.rssEnabled].forEach(field => { if (field) field.addEventListener('input', () => { setDirty(true, 'settings'); structureDirtyPreview(); }); });
  el.imageInput.addEventListener('change', () => uploadSelectedFile(el.imageInput, 'image')); el.downloadInput.addEventListener('change', () => uploadSelectedFile(el.downloadInput, 'download')); el.featuredImageBtn.addEventListener('click', () => chooseImageForField(el.featuredImage, el.featuredImageInput)); el.featuredImageInput.addEventListener('change', () => uploadIntoField(el.featuredImageInput, el.featuredImage)); el.postImageBtn.addEventListener('click', () => chooseImageForField(el.postImage, el.postImageInput)); el.postImageInput.addEventListener('change', () => uploadIntoField(el.postImageInput, el.postImage)); el.socialImageBtn.addEventListener('click', () => chooseImageForField(el.socialImage, el.socialImageInput)); el.socialImageInput.addEventListener('change', () => uploadIntoField(el.socialImageInput, el.socialImage)); el.siteFaviconBtn.addEventListener('click', () => chooseImageForField(el.siteFavicon, el.siteFaviconInput)); el.siteFaviconInput.addEventListener('change', () => uploadIntoField(el.siteFaviconInput, el.siteFavicon)); el.siteLogoBtn.addEventListener('click', () => chooseImageForField(el.siteLogo, el.siteLogoInput)); el.siteLogoInput.addEventListener('change', () => uploadIntoField(el.siteLogoInput, el.siteLogo));
  $$('.formatbar button[data-action]').forEach(btn => btn.addEventListener('click', () => handleFormat(btn.dataset.action)));
  $$('[data-site-key]').forEach(field => ['input', 'change'].forEach(name => field.addEventListener(name, () => setDirty(true, 'settings'))));
  el.fediverseShareEnabled?.addEventListener('change', updateShareStyleField);
  if (el.homePageSelect) el.homePageSelect.addEventListener('focus', () => fillHomePageOptions());
  [el.title, el.slug, el.date, el.modified, el.status, el.category, el.tags, el.summary, el.featuredImage, el.featuredImageCaption, el.postImage, el.postImageAlt, el.postSortOrder, el.seoTitle, el.postMetaDescription, el.canonical, el.pageMenuLabel, el.pageSortOrder, el.pageShowInMenu, el.body].forEach(field => field.addEventListener('input', () => { setDirty(true); updateCounters(); scheduleEditorPreview(); }));
  [el.status, el.date].forEach(field => field.addEventListener('input', updateStatusHelp));
  [el.metaDescription, el.postMetaDescription].forEach(field => field.addEventListener('input', updateCounters)); el.title.addEventListener('input', updateSlugFromTitle);
  for (const field of [el.category, el.date]) field.addEventListener('change', () => {
    if (state.currentType === 'post' && !state.currentSlug && el.title.value.trim() && el.slug.value === state.lastAutoSlug) updateSlugFromTitle();
  });
  el.pageMenuLabel.addEventListener('input', () => { if (el.pageMenuLabel.value !== state.lastAutoPageMenuLabel) state.lastAutoPageMenuLabel = ''; }); el.emojiClose.addEventListener('click', closeEmojiPanel); el.emojiPanel.addEventListener('keydown', ev => { if (ev.key === 'Escape') { ev.preventDefault(); ev.stopPropagation(); closeEmojiPanel(); } }); el.emojiSearch.addEventListener('input', renderEmojiGrid);
  document.addEventListener('keydown', ev => {
    const mod = ev.ctrlKey || ev.metaKey;
    const key = ev.key.toLowerCase();
    if (mod && key === 's' && editorSaveShortcutAllowed()) { ev.preventDefault(); saveCurrent().catch(() => {}); }
    if (mod && key === 'b' && editorShortcutTargetAllowed(ev)) { ev.preventDefault(); wrapSelection('**','**','bold text'); }
    if (mod && key === 'i' && editorShortcutTargetAllowed(ev)) { ev.preventDefault(); wrapSelection('*','*','italic text'); }
    if (ev.key === 'Escape' && document.body.classList.contains('zen')) toggleZen();
  });
  window.addEventListener('beforeunload', ev => {
    if (!state.dirty) return;
    ev.preventDefault();
    ev.returnValue = '';
  });
}

async function init() { setupWorkspaceLayout(); bindEvents(); try { await loadState(); switchPanel('posts'); maybeShowLanguageSetup(); } catch (err) { toast(err.message, true); } }
init();
