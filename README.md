# Werkstatt 1.1.0

*Documentation is available in **English** (this section) and **Deutsch** (below the divider).*

**New to Werkstatt?** Start with `Werkstatt-Guide.pdf` in this folder. It takes you step by step from the download to your first website online. This README is the complete reference.

Werkstatt is a local, self-contained Python web app for editing and publishing a static website. The app uses only the Python standard library and bundled local files. No external scripts, fonts, CDN assets, tracking services, telemetry or cloud services are required.

## Verify and fully extract the download

Werkstatt must not be started directly from the opened `.zip` file. Download `werkstatt-1.1.0.zip` and `werkstatt-1.1.0.zip.sha256` into the same folder, verify the SHA-256 checksum and fully extract the archive into a locally writable folder.

Linux:

```bash
sha256sum -c werkstatt-1.1.0.zip.sha256
unzip werkstatt-1.1.0.zip
```

macOS:

```bash
shasum -a 256 -c werkstatt-1.1.0.zip.sha256
unzip werkstatt-1.1.0.zip
```

Windows PowerShell:

```powershell
$archive = 'werkstatt-1.1.0.zip'
$expected = (Get-Content "$archive.sha256").Split()[0].ToLower()
$actual = (Get-FileHash $archive -Algorithm SHA256).Hash.ToLower()
if ($actual -ne $expected) { throw 'SHA-256 checksum mismatch' }
Expand-Archive $archive -DestinationPath .
```

After extracting, run the internal package check inside the Werkstatt project folder:

Linux/macOS:

```bash
python3 verify_release.py
```

Windows:

```bat
py -3 verify_release.py
```

The check compares all payload files against `MANIFEST.sha256`, detects missing, changed and unexpected files, verifies starter permissions on POSIX systems and the CRLF line endings of the Windows starter. It is meant for a freshly extracted, still unchanged release.

## Requirements

- Python 3.12 or newer required. The core deliberately uses language and regex features from Python 3.12 onward; on older versions the start aborts with a clear message.
- No additional Python or JavaScript packages required.
- No internet connection required for editing, building or previewing.
- A locally writable project folder. Paths with spaces and Unicode are supported.
- Start Werkstatt as a normal user, never with `sudo` or as root. A root start leaves root-owned paths behind — the private lock files (`.werkstatt-build.lock`, `.werkstatt-instance.lock`), the `public/` build folder, and anything a root session saved or built — so a later start of the same project as a normal user fails with a permission error. Deleting the two lock files alone is not enough: restore the ownership of the whole project folder (on Linux for example `sudo chown -R youruser: /path/to/project`), or extract the archive again as the normal user and copy your own content over.

You can check the installed version with:

```bash
python3 --version
```

on Windows alternatively:

```bat
py -3 --version
```

## Start per platform

### Linux

In the extracted project folder:

```bash
./start-linux.sh
```

Alternatively:

```bash
python3 werkstatt.py
```

The file `Werkstatt starten.desktop` can be used in supported desktop environments. The release ships it executable; some file managers additionally require "Allow Launching". On first start, `start-linux.sh` installs a local copy of the bundled Werkstatt favicon under the unique name `werkstatt-local-cms`. If the desktop environment cannot use this local icon, a neutral default symbol remains. If a download program removed execute permissions:

```bash
chmod +x start-linux.sh "Werkstatt starten.desktop"
```

The starter really requires Python 3.12 or newer. A plain `python3` package of an older distribution is not automatically sufficient.

### Windows

First fully extract the archive, then double-click `start-windows.bat`. Alternatively in PowerShell or the command prompt:

```bat
py -3 werkstatt.py
```

The starter first uses the Windows Python launcher and falls back to a suitable `python` command. It does not start with Python below 3.12. If Windows SmartScreen appears, continue only after a successful SHA256 comparison and only for the unchanged downloaded release via "More info". Depending on the settings, Windows shows "Open File - Security Warning" instead; continue there with "Run" under the same conditions. It asks again on every start until the checkbox in that window is cleared. Do not disable the security feature system-wide.

The Windows starter ships with CRLF line endings and also works in paths with spaces.

### macOS

In the terminal:

```bash
./start-macos.command
```

Alternatively open or run `start-macos.command` in Finder:

```bash
python3 werkstatt.py
```

If Gatekeeper does not let the file open on the first start, close the message, open System Settings → Privacy & Security (older macOS: System Preferences → Security & Privacy, General tab) and click "Open Anyway" next to the note about `start-macos.command`; if macOS asks again, choose "Open". Then start the file again and close any Terminal window left over from an earlier attempt. Do not disable Gatekeeper system-wide. The release ships `start-macos.command` executable; if an extractor removed the permission:

```bash
chmod +x start-macos.command
```

## First start and project type

On the very first start the first-run setup appears before Werkstatt creates any content or menus:

1. **Choose language:** German or English.
2. **Choose project type:** **Empty project** or **Sample project**.

**Empty project** is preselected. It contains no posts, pages, categories, tags, menu items or widgets. Werkstatt only creates a technically valid, localized base configuration. Until the first real content, the public website shows a localized empty state; this notice is not a saved post.

The optional **Sample project** contains one sample post, three draft pages, sample tags, menus and widgets. All sample texts, paths and slugs are created directly in the previously chosen language.

A later switch under **Design → Interface** first only changes the Werkstatt interface. If the project is still clearly recognizable as a sample project, Werkstatt explicitly asks whether the **still unchanged** sample texts, sample slugs, tags, menus and widgets should be switched as well. Your own, added or edited content and values are never automatically translated or renamed.

Existing projects are recognized as such and are not sent through first-run setup again.

## Browser, ports and multiple instances

Werkstatt normally opens the browser automatically. Without automatic opening:

```bash
python3 werkstatt.py --no-browser
```

Windows:

```bat
py -3 werkstatt.py --no-browser
```

Port `7070` is the starting value. If it is busy, Werkstatt checks locally up to and including port `7099`. With `--port N` the range `N` to `N+29` is checked, limited by port 65535. The actually used address is shown in the terminal, under **Help**, under **About** and via `--status`.

The address printed in the terminal carries the session key of this run (`http://127.0.0.1:7070/?token=…`). Open Werkstatt through that address: the browser keeps the key for exactly this address and then keeps working under the plain address. Typing the plain address into a different browser, or into the same one after a restart, shows a short note instead of the interface — fetch the current address from the Werkstatt window or with `--status`. This is what keeps another account on the same computer out of your project.

Werkstatt reuses an already running instance of the same project. `--no-reuse` does not start a second one: it refuses to reuse, and because a second writable instance for the same project is not allowed, it stops with an error. To work in parallel, use a copy of the project folder.

**One tab:** Werkstatt is meant to be used in a single browser tab. With several tabs open at once, actions taken in an outdated tab can affect the wrong entry.

**Several websites:** Each website is its own Werkstatt folder; the folder holds the program and the data of exactly this website. For a second website, unpack the Werkstatt package again into a new folder and start Werkstatt from there. Both can run at the same time: the second one takes the next free port, for example `7071`.

## Status, quitting and troubleshooting

While Werkstatt is running, the associated terminal window stays open. Quitting is possible via the **Quit** button or in the terminal with `Ctrl + C`. If there are unsaved changes, **Quit** first asks whether to save them, discard them or keep working.

The status of a project instance can be checked without changing project content:

```bash
python3 werkstatt.py --status
```

On Windows:

```bat
py -3 werkstatt.py --status
```

The output names the actually used address, the project folder, the version and the process. For unclear import, backup, restore or check operations, the corresponding reports are available under **Safety → Reports**.

## Included local functions

- Edit posts and pages; narrow the post overview by status, category or tag
- Manage media, also several files at once, sorted by name, size, date (newest or oldest first) or use; a restore or an import keeps the date of a file
- Create a local preview and static output under `public/`
- Import, export, backup, restore, trash and reset
- Publishing check, stability report and full run
- Local themes and local UI assets

## Typical workflow

1. Start Werkstatt and open the actually printed local address.
2. Under **Design → Website**, enter the complete `https://` base URL of the later website. It is required for canonical links, RSS, the sitemap and `robots.txt`.
3. Edit and save posts, pages, media, structure, menus and widgets.
4. **Build website** creates `public/` atomically. **Open website** saves open changes, rebuilds and opens the new output. **Upload folder** also rebuilds and then opens `public/`.
5. Under **Safety → Publishing check** verify the finished output for required files, missing media, internal links and external assets. The check also warns while the base URL is still missing.
6. Upload only the **content** of `public/` to the web space. The Werkstatt folder, backups, exports, import files, trash, check reports and program files stay local.

Depending on the structure, a post's URL may live for example under `/my-post/`, `/blog/my-post/`, `/2026/07/my-post/` or inside a category. Many `index.html` files in the build are therefore normal.

## Publishing status and scheduled posts

Posts carry the `status:` field in their frontmatter. If this field is missing in a manually created file, or the value is empty or invalid, Werkstatt treats the post as a **draft** for safety. It then appears neither on the built website nor in RSS, sitemap or search index. To publish, the status must be set explicitly to one of the public values: `veröffentlicht`, `veroeffentlicht`, `published`, `stabil`, `archiviert` or `experimentell`. Everything else, including `entwurf`, `draft`, `privat` and `private`, stays unpublished.

A post marked as published with a publication date in the future counts as **scheduled** until that time. Werkstatt also holds it back from website, RSS, sitemap and search index. It never appears by itself: the website is the files you upload, so it comes in with the first build after its time, and you upload the website again after that build. After building, Werkstatt names the next scheduled post, and when Werkstatt opens it says which scheduled posts have become due since the last build. The publishing check reports scheduled content separately. In the editor, a short note below the status says what it means for the website, and after building Werkstatt says when the open entry is not on the website because it is a draft or scheduled. Building and opening the website never upload anything.

A post whose date Werkstatt cannot read is held back during the build and listed in the overview as “Date unreadable” until the date is corrected. Menu items that point to a draft, a scheduled or a private entry are left out by the build and named in the build result; the menu setting itself is kept.

Images and downloads do not belong to a single post. To protect your privacy, **Structure → Media on the website → Publish only media the website uses** is on by default: a build copies to `public/` only the files of `static/images/` and `static/downloads/` that a published page, the design or a menu links to, shows or sends a form to. A file name that only stands in text or code, or belongs to the address of another website, does not count, and neither does a file that only your own JavaScript loads. Images of drafts and scheduled posts stay private until their post is published; every other file stays in the project and its backups, and the project check names the files that stay off the website. A file you only want to share by its link must therefore be linked from a published page, or you switch the setting off: then every build copies everything in both folders to `public/`, including files that only a draft or a scheduled post uses, and the check names those.

## Custom themes

The eleven bundled themes Werkstatt, Journal, Notizbuch, Atelier, Klar, Terminal, Plakat, Rohbau, Hypertext, Zine and Katalog live under `themes/` and belong to the program. Custom themes go separately into the `themes-local/` folder:

```text
themes-local/
└── my-theme/
    ├── theme.css
    └── theme.json
```

`theme.css` is required. `theme.json` is optional but recommended, so that Werkstatt can show the correct name, a description, the preview palette and the light/dark behavior in the design selection. The manifest uses this format:

```json
{
  "format": "werkstatt-theme-v1",
  "name": {"de": "Mein Theme", "en": "My theme"},
  "description": {"de": "Kurze Beschreibung", "en": "Short description"},
  "palette": {
    "light": {"bg": "#f8fafc", "panel": "#ffffff", "text": "#1e293b", "line": "#d6dde8", "code": "#edf2f7"},
    "dark": {"bg": "#0f172a", "panel": "#111c31", "text": "#e5edf7", "line": "#334155", "code": "#0b1220"}
  },
  "always_dark": false,
  "auto_follows_system": true,
  "preview_style": "system"
}
```

For `preview_style` the values `system`, `serif` and `mono` are provided. Folder names must be portable file names and must not collide with the bundled theme names. In local theme folders Werkstatt accepts only `theme.css` and `theme.json`, checks dangerous URL schemes and limits the file size. Local themes are included in full backups and project exports. On project import, identical themes are reused; name conflicts are resolved with a new folder name and the imported theme selection is adjusted accordingly.

The package check `verify_release.py` deliberately treats `themes-local/` as a mutable user folder. Custom themes therefore do not change the check of the shipped program core; symbolic links remain disallowed there too.

## Custom HTML

Under **Design → Custom HTML** there are two fields. **Custom HTML in the head** stands on every page of the built website before `</head>`, **Custom HTML at the end** before `</body>`. Each holds 20,000 characters and is taken over exactly as written, for example for meta tags, a verification line for search engines or a script of your own. Images are noted as in a post with `/images/picture.png` and are adjusted during the build for websites under a subpath.

Scripts in it only run on the web space: the preview in Werkstatt shows the custom HTML without scripts and without content from outside, **Open website** shows it without scripts. On saving, Werkstatt names obvious slips such as a tag that is not closed, but does not refuse the text; the publishing check shows that custom HTML is active. On project import, custom HTML only comes along when it is explicitly selected. **Reset → Reset design and interface** empties both fields.

## Backup, import, trash and reset

- Full backups contain project data including the trash, but not `public/`, earlier backups, exports or program files.
- Before restore and every valid destructive reset action, Werkstatt automatically creates a safety backup.
- Restore and reset build a matching new public output. If the build fails, an output that no longer matches is discarded; the safety backup allows returning.
- A successful import does not rebuild `public/` automatically. First check imported content and then build or run the publishing check.
- Werkstatt and Markdown imports can adopt status values. WordPress and Ghost content is imported as drafts first, for safe reworking.
- On project import you choose whether, besides content and media, settings, structure, menus and widgets, custom CSS and custom HTML are taken over as well.
- Markdown files without `date:` get the time of the import; all files of one import get the same time.
- Trash entries can be restored or permanently deleted. Damaged or unsafe entries stay visible but are not restorable.

## Moving to a new Werkstatt version

A new version goes into its own folder; the old folder stays untouched until the new one works.

1. In the old version, choose **Safety → Create backup**. The backup lands in the `backups/` folder of the old folder.
2. Quit the old version.
3. Unpack the new version into a new, empty folder. Do not unpack it over the old folder.
4. Start the new version and complete the first start.
5. Under **Safety → Restore backup**, click **Choose backup file** and choose the backup from the `backups/` folder of the old folder. Werkstatt takes over posts, pages, media, settings, menus, widgets, categories, tags, custom CSS, custom HTML, custom themes and the trash.
6. Build the website and check it. Keep the old folder until everything works in the new one.

If the backup in the old version stops with a message about a file, the message names the file. A file named `.DS_Store`, for example `themes-local/.DS_Store`, comes from the Finder on a Mac: it creates such files by itself and does not show them. A file whose name begins with `._`, for example `content/._my-post.md`, can come from macOS as well, which writes such files on USB sticks and other disks that Apple did not format; it can also be a file of your own. In Terminal, type `cd` and a space, drag the folder named in the message (for example `themes-local/` of the old version) from the Finder into the Terminal window and press Return. `pwd` then shows the folder Terminal is in: it must be the folder of the old version named in the message. A `.DS_Store` can go: `rm .DS_Store` removes it. Do not delete a file whose name begins with `._`, move it out of the project instead: `mkdir -p ~/werkstatt-set-aside` creates the folder `werkstatt-set-aside` in your home folder, and `mv -i "._my-post.md" ~/werkstatt-set-aside/`, with the file name from the message between the quotation marks, moves the file there. If Terminal asks whether to overwrite a file, answer `n` and choose another folder. Create the backup again afterwards. From version 1.1.0 on, the backup no longer stops at such files: from `themes-local/` Werkstatt takes only the theme files, from `content/` and `pages/` only Markdown files, and it leaves out a file beginning with `._` that macOS wrote, wherever it is. A `.DS_Store` in the media folders or in the trash goes into the backup and does no harm there.

## Lists, categories and texts of the website

- **Start page:** **Design → Home page → The home page shows** offers the newest posts (default), an overview of the categories or one of the pages. The overview needs the category index pages and shows each category with the number of its posts and its description. A chosen page must be published; its title and text take the place of the intro section. The start page takes over its SEO title, its robots setting and its canonical address; a page set to `noindex` keeps the start page out of search engines and the sitemap. The own address of the page points search engines to the start page, unless the page names another canonical address. Whatever cannot be shown falls back to the newest posts.
- **Description of a category:** Under **Categories & tags**, click a category and enter a **Description**. It appears on the category page, in the overview of the categories and as its meta description.
- **Category off the start page or the feed:** In the same dialog, **Show on the start page** and **Show in the RSS feed** are ticked by default. Without the tick, the posts of the category stay off the start page or out of the feed; the category page, the archive, tags, search and the sitemap keep them.
- **Header layout Minimal:** **Design → Colors & appearance → Header layout → Minimal** shows the website name without the tagline. What else stays depends on the theme: most themes hide only the menu, the search in the header and the light/dark switch stay; Journal, Atelier and Notebook show only the name.
- **Menu on phones:** **Design → Colors & appearance → Menu on narrow screens** shows the menu open as before (default) or behind a menu button. On phones and windows up to 820 px wide the button opens the menu, the search in the header and the light/dark switch below the header; a tap on a link, the button or Escape closes it. Without JavaScript the menu stays open. **Text of the menu button** replaces “Menu”. With the header layout **Minimal** the header stays as the theme shows it, without a button.
- **Reading on at the end of a post:** **Design → Public post details → At the end of a post** shows nothing (default), the previous and next post, more posts with the same tag or category, or both. More posts with more tags in common come first, then the newer ones; **Number of more posts** sets how many, 1 to 10 (default 3). Drafts and scheduled posts never appear. The texts **Previous post**, **Next post** and **More posts** can be replaced by own ones; empty fields keep the standard text in the language of the website.
- **Titles of pages:** **Design → SEO & preview → Website name in titles** adds the website name to the title of a page everywhere (default), in the browser title only and not in link previews, or nowhere; the start page keeps its title. **Take an own SEO title as written** puts an SEO title into the browser title without the website name. **Title in link previews and structured data** takes the SEO title if there is one (default) or the title of the post or page. **Separator** sets the sign between title and website name (default ·).
- **Content of the RSS feed:** **Design → SEO & preview → RSS feed content** offers **Summary** (default): each entry carries the summary of the post. **Whole post** adds the complete text with headings, lists, links and images as on the website; the summary stays as its description. Links and images get complete addresses from the base URL under **Design → Website**. Images keep the size chosen for them: each carries its width and height, at most as wide as its size (small 320, medium 640, large 960 pixels). **Posts in the RSS feed** sets how many of the newest posts it holds, 1 to 100 (default 20).
- **Width of titles and blocks:** Code, quotes, lists, tables and headings in a post are as wide as its paragraphs. **Design → Colors & appearance → Title width** keeps the width each theme gives its titles (default) or lets them run across the whole content area.
- **Layout of the lists:** **Design → Home page layout** sets the start page. **Layout of the other post lists** sets the category, tag and archive pages and the post index; by default they look like the start page.
- **Order within a category:** Under **Categories & tags**, click a category. **Order of the posts on the category page** offers newest first (default), oldest first, by title and an own order. By title, case and accents do not count, and “Step 2” comes before “Step 10”. With the own order, each post gets a number in the editor under **Taxonomy → Position in the category** (in the frontmatter `sort_order:`). Smaller numbers come first; posts without a number follow by title.
- **Texts of the list pages:** Under **Structure → Texts of the list pages** you replace the fixed texts: the titles of the category and tag overviews, the heading of a category page, the browser title of a tag page, the prefix `#` before tags and the number of posts. `{name}` stands for the name of the category or tag, `{n}` for the number. An empty field keeps the standard text in the language of the website.
- **Widgets and search:** The tag and category widgets show the most used tags and categories, in alphabetical order. The search of the website shows 50 results first; **Show more results** shows the next 50.
- **Following pages:** A list with more posts than **Design → Pagination → Posts per page** continues at `…/seite/2/`. **Address part of the following pages** takes another word, for example `page` to keep the addresses of a moved website; new English projects start with `page`. One word without `/`.
- **Copyright line:** **Design → Footer & update note → Show the copyright line** switches the line `© year name` in the footer off. **Own copyright line** replaces it; `{year}` stands for the year of the build, `{name}` for the author, without one the title of the website.
- **Footer text:** **Design → Footer & update note → Footer text** is one line of text below the copyright line. A link in it is written as in Markdown, `[text](address)`; an address inside the website begins with `/`, for example `[Legal notice](/impressum/)`. Everything else stays text as you typed it.
- **Search without JavaScript:** Visitors without JavaScript see a note on the search page instead of the result list. By default it names the archive, the tags and the categories, as far as they are switched on, with their names on the website and as links. **Structure → Search → Note for visitors without JavaScript** takes an own text; an empty field keeps the automatic note.
- **Text under search results:** **Structure → Search → Text under search results** shows either the **passage with the search word** (default) or the **summary of the post**, as in the post lists: the own summary or the first words of the text. **Highlight the search words in the results** marks every search word in that text.
- **Link options of menu items:** Under **Menus**, every menu item has **Link options**: **Open in a new window** and the `rel` values `nofollow`, `sponsored`, `ugc`, `noopener` and `noreferrer`. Everything is off by default; the menu item gets exactly what is ticked. The **Add** button stands next to the heading of each menu. Links in texts and in HTML widgets also get only the `rel` values written or chosen in the link dialog; **Open in a new window** adds no `rel` of its own.
- **Links and undo in the editor:** With the cursor in a link or the link selected, **Link** opens **Edit link** with its text, address, new window and `rel` values; **Apply** replaces the link, further attributes and its title stay, and **Remove link, keep the text** unlinks it. **↶** (undo) and **↷** (redo) in the formatting bar take back typing and every change made with the bar, like Ctrl/Cmd+Z and Ctrl/Cmd+Shift+Z; the history belongs to the open entry and starts anew with the next one.
- **Own CSS per kind of page:** `<body>` names the kind of page in `data-page`: `home`, `post`, `page`, `category`, `tag`, `archive`, `categories`, `tags`, `posts`, `search` or `404`. Posts and pages also carry `data-slug`, posts with a category and category pages `data-category`, tag pages `data-tag`, each with the address part; the start page names in `data-home` what it shows (`posts`, `categories` or `page`). Example in `static/custom.css`: `body[data-page="category"][data-category="accounts"] h1 { … }`.
- **Light/dark switch for visitors:** **Design → Colors & appearance → Light/dark switch for visitors** puts a button into the header of the website. It shows a moon while the page is light and a sun while it is dark: the mode a click leads to. The choice of a visitor is kept in their browser; without JavaScript the button does not appear. It is off by default and does not appear with own colors or with a theme that is always dark.
- **Own fonts and symbols:** Font files (`woff2`, `woff`, `ttf`, `otf`) are uploaded under **Media** as downloads and loaded in `static/custom.css` with `@font-face` and `url(/downloads/…)`. Images and fonts may also stand in the stylesheet as `data:` addresses, SVG symbols too; an SVG there runs no script. SVG files themselves are not taken into the media library.

## Important project paths

- `content/` – posts
- `pages/` – static pages
- `static/images/` – images
- `static/downloads/` – downloads
- `static/custom.css` – custom CSS
- `themes-local/` – custom local themes
- `public/` – finished built website to upload
- `backups/` – full backups
- `exports/` – project, post and page exports
- `imports/` – import reports and temporary import data
- `trash/` – trash
- `checks/` – check logs

The concrete absolute paths of the running instance are shown in the interface under **About**.

## Images and local content links

Werkstatt deliberately distinguishes two image fields for posts:

- `featured_image:` is the visible post image. Depending on the design setting it appears in the single post and optionally in post overviews.
- `featured_image_caption:` is the caption under it, in the editor **Caption of the featured image**: one line, with links, *italic* and **bold**, for example a credit like `Image: [Name](https://example.org)`. It appears under the featured image in the post and in the whole post of the RSS feed, not in overviews. The Ghost import takes the caption of a cover image over; the cover image itself is not in a Ghost export, so the caption appears once you set the featured image.
- `image:` is exclusively the social/preview image for Open Graph and JSON-LD. It is not output as a visible content image. If it stays empty, Werkstatt uses `featured_image:` first and then the website's general social image.
- `image_alt:` is the alt text of this preview image, in the editor **Alt text of the preview image**. Without a preview image of its own it also describes the visible featured image. For the website's general social image, **Design → SEO & preview** has **Alt text of the default social image**. Werkstatt writes it as `og:image:alt` and `twitter:image:alt`, together with the size of the image.

Images and downloads inside Markdown content should be noted root-relative, for example `![Alt text](/images/photo.jpg)` or `[PDF](/downloads/file.pdf)`. Werkstatt can correctly relativize such paths when building for websites under a subpath. Bare relative entries like `images/photo.jpg` refer to the respective output page and are deliberately not rewritten. Werkstatt's media picker inserts the suitable root-relative paths automatically.

## Fediverse sharing under posts

Under **Design → Public post info** the option **Show Fediverse sharing under posts** can be enabled. It is off by default.

- **Look of the sharing box** (`fediverse_share_style`): *Compact* is one line, “Did you like this post? Share it on your instance.”, with two buttons: **Share in the Fediverse** opens the field for the instance with the privacy note (Escape closes it again), **Copy link** copies the post address at once and shows it to copy by hand if the browser does not allow copying. Without JavaScript the compact box stays hidden, as nothing in it works then. *Detailed* is the larger box with the field and the address always open. New projects and **Reset design** start compact; a website that never chose keeps the detailed box unchanged. The rules and the script of the compact box are only written when it is chosen.
- The box is output exclusively under individual post detail pages. Static pages, home page, post overviews, categories, tags, archive, search, RSS and sitemap get no box.
- Werkstatt generates controlled HTML and the local script `assets/fediverse-share.js`; posts themselves contain no freely executable JavaScript and no inline event handlers. The remaining executable scripts of the finished public website are also referenced exclusively as local files; JSON-LD metadata stays non-executable structured data.
- The visitor enters the domain of their Fediverse instance. The browser tries to detect the software via NodeInfo and supports specific paths for Mastodon-compatible systems, Lemmy, Friendica, Hubzilla and Diaspora. If detection fails or is blocked by CORS, the Mastodon-compatible `/share?text=` path is used.
- Empty, local, IP-based or with-path/credentials/port/query/fragment entries are rejected. Detection has a short time limit.
- The post URL can alternatively be copied locally. Without a base URL the script uses the current browser address.
- No third-party scripts, tracking services or external libraries are loaded. For NodeInfo the visitor's browser connects directly to the HTTPS instance they entered.
- With a custom Content Security Policy, `connect-src 'self' https:` must be allowed for this function. `script-src` can still be limited to local scripts (`'self'`).

## Search engine control

Under **Design → SEO & preview** the website default is set. In the SEO area of each post and page this default can be adopted or overridden individually. The two basic decisions are separate: **indexing** (`index`/`noindex`) and **following links** (`follow`/`nofollow`). This makes all four combinations available.

The advanced area supports text snippets (`nosnippet`, `max-snippet`), image previews (`max-image-preview`), video previews (`max-video-preview`), image indexing (`noimageindex`), translation offers (`notranslate`), an expiry date (`unavailable_after`) as well as `indexifembedded` together with `noindex`. For Googlebot and Googlebot News, optional server-side validated expert values can be set. For Bing, `noarchive` and `nocache` can be output individually or together.

Werkstatt shows the generated `<meta>` tags directly in the interface. Unknown, duplicate or contradictory rules are rejected on saving. Pages effectively marked `noindex` are removed from the sitemap. In the sitemap every post and page carries the date of its last change (`lastmod`, at the earliest its publication, with the time zone); lists, tags, categories and the archive carry none. The structured data of a post (`dateModified`) gives the same date. Tag and category pages follow the website unless **Structure → Tag index pages → Search engines on tag pages** or **Structure → Category index pages → Search engines on category pages** says otherwise; the choice also applies to their overview and following pages. By default `robots.txt` allows everything (`Allow: /`), so crawlers can fetch each page and read its `noindex` meta tag. Under **Design → SEO & preview → Own robots.txt** an own text takes its place; if it has no `Sitemap:` line, Werkstatt adds one. Neither `noindex` nor `nofollow` protect confidential content from access; a web server access lock is required for that.


## Language

The Werkstatt interface is bilingual (English and German): interface, server messages, progress, check logs and console output together follow the Werkstatt language chosen at first start. No interface language is silently preselected; first-run setup requires an explicit choice. You can change the interface later under **Design → Interface**. The language of the published website is independent of that and is configured under **Design → Website → Website language**.

## Local security model and size limits

Werkstatt is a single-user local application. The interface listens only on a loopback address, and every start creates a random **session key** for that one run. The key is handed to the browser through the start address (`http://127.0.0.1:7070/?token=…`); the interface keeps it for exactly this address and sends it with each request in a header. Apart from that it is only readable in the runtime file `.werkstatt-runtime.json`, which belongs to the account that started Werkstatt (`0600`). Without that key the whole `/api/` interface answers with HTTP 403, so another program or another user account on the same computer cannot read the project, change it, create backups or quit Werkstatt. Only `/api/health` stays open, because a second start uses it to find a running instance before it can know any key. It answers with the bare minimum that search needs - name, version, port and a random identifier of the running instance, which a second start of the same project reads from the private instance lock file - and never with the key, the folder path, the process id or anything about your machine; those belong to the session. Requests are additionally restricted to local `Host` and `Origin` values, which stops a website in your browser from driving the interface. The browser also receives a session cookie (`HttpOnly`, `SameSite=Strict`, one per port) that only opens the interface page and the media files. It does not carry the key, because a browser sends the cookies of `127.0.0.1` to every port of that address. A service on another port of this address that your browser visits can therefore read your images and downloads with it, including files not published yet, but nothing else of the project.

The key is deliberately not stored beyond the run: a restart creates a new one, and an interface tab left open from the previous run reports that the session is no longer valid. Open Werkstatt again through the address shown in the Werkstatt window. The published preview under `/site/` stays readable without the key, because it is the built website. The raw project media below `/images/` and `/downloads/` need the session, because they can also hold files that are not published yet. Werkstatt remains a single-user application: the port must never be forwarded or exposed to a network.

Project files are written readable by their owner only (`0600`); the folders under `public/` are written `0755`/`0644`, because that output exists to be uploaded. On Windows these modes have no effect: Python can only set the read-only flag there, and the access rights (ACL) of the project folder decide who can read the runtime file and the project. Keep the project inside your own user profile, whose default rights exclude other standard accounts, and not in a folder that other accounts may read.

Werkstatt keeps its size limits deliberately fixed:

- at most 500 MB per project file, and therefore also per file inside a backup;
- at most 500 MB per direct media upload, the same ceiling as a project file, and at most 512 MB per archive transfer - a larger backup is restored from the `backups` folder instead, without any transfer;
- at most 16 MB per text file inside an archive (`site.json`, Markdown, WordPress XML, Ghost JSON);
- at most 4 GB unpacked and at most 50,000 entries per archive;
- at most 4 MB per settings request and 16 MB per post or page request;
- at most 64 requests handled at the same time, and at most three unfinished import tasks - beyond that Werkstatt answers with HTTP 503 respectively 429 instead of taking on more work;
- at most ten seconds for a newly opened connection to send its request at all, and at most 30 seconds for the request line and headers of a request to be complete, while a transfer already under way keeps the full inactivity allowance.

## Package integrity

The file `werkstatt-1.1.0.zip.sha256` verifies the downloaded archive `werkstatt-1.1.0.zip`. After fully extracting, `verify_release.py` compares the program files with the internal file `MANIFEST.sha256`, as described above. This check is meant for the unchanged initial state; after your own editing, project files change as expected.

Optional local HTTP request diagnostics can be enabled for troubleshooting with `WERKSTATT_HTTP_LOG=1`. Only method, URL path and status are written to stderr; query strings, request bodies and filesystem paths are omitted.

## No external assets

The interface and the generated website use local CSS/JS/image files. External links in content stay normal user links; they are not loaded automatically on start. Version checks do not happen automatically on start. Without a favicon of your own in the **Website favicon** field under **Design**, the build ships the Werkstatt icon as `assets/werkstatt-favicon.png`, so browsers do not ask into the void.

## License

Werkstatt is free software under the GNU Affero General Public License v3.0 with additional terms under section 7: copies and modified versions keep the copyright notice “© 2026 Jools” and name Werkstatt by Jools as their origin, and modified versions are marked as changed. The full text is in `LICENSE`. Werkstatt comes without any warranty.

---

**Neu bei Werkstatt?** Fang mit der `Werkstatt-Anleitung.pdf` in diesem Ordner an. Sie führt dich Schritt für Schritt vom Download bis zur ersten Website im Internet. Diese README ist das vollständige Nachschlagewerk.

Werkstatt ist eine lokale, autarke Python-Web-App zum Bearbeiten und Veröffentlichen einer statischen Website. Die App nutzt nur die Python-Standardbibliothek und mitgelieferte lokale Dateien. Es werden keine externen Skripte, Fonts, CDN-Assets, Trackingdienste, Telemetrie oder Cloud-Dienste benötigt.

## Download prüfen und vollständig entpacken

Werkstatt darf nicht direkt aus der geöffneten `.zip`-Datei gestartet werden. `werkstatt-1.1.0.zip` und `werkstatt-1.1.0.zip.sha256` in denselben Ordner herunterladen, die SHA-256-Prüfsumme prüfen und das Archiv anschließend vollständig in einen lokal beschreibbaren Ordner entpacken.

Linux:

```bash
sha256sum -c werkstatt-1.1.0.zip.sha256
unzip werkstatt-1.1.0.zip
```

macOS:

```bash
shasum -a 256 -c werkstatt-1.1.0.zip.sha256
unzip werkstatt-1.1.0.zip
```

Windows PowerShell:

```powershell
$archive = 'werkstatt-1.1.0.zip'
$expected = (Get-Content "$archive.sha256").Split()[0].ToLower()
$actual = (Get-FileHash $archive -Algorithm SHA256).Hash.ToLower()
if ($actual -ne $expected) { throw 'SHA-256-Prüfsumme stimmt nicht' }
Expand-Archive $archive -DestinationPath .
```

Nach dem Entpacken im Werkstatt-Projektordner die interne Paketprüfung ausführen:

Linux/macOS:

```bash
python3 verify_release.py
```

Windows:

```bat
py -3 verify_release.py
```

Die Prüfung vergleicht alle Paketdateien mit `MANIFEST.sha256`, erkennt fehlende, veränderte und unerwartete Dateien, kontrolliert auf POSIX-Systemen die Starterrechte und prüft die CRLF-Zeilenenden des Windows-Starters. Sie ist für einen frisch entpackten, noch unveränderten Release gedacht.

## Voraussetzungen

- Python 3.12 oder neuer erforderlich. Der Kern nutzt bewusst Sprach- und Regex-Funktionen ab Python 3.12; auf älteren Versionen bricht der Start mit einer verständlichen Meldung ab.
- Keine zusätzlichen Python- oder JavaScript-Pakete erforderlich.
- Keine Internetverbindung für Bearbeitung, Build oder Vorschau erforderlich.
- Ein lokal beschreibbarer Projektordner. Pfade mit Leerzeichen und Unicode werden unterstützt.
- Werkstatt als normaler Benutzer starten, niemals mit `sudo` oder als Root. Ein Root-Start hinterlässt Pfade mit Root-Eigentümer — die privaten Sperrdateien (`.werkstatt-build.lock`, `.werkstatt-instance.lock`), den Build-Ordner `public/` und alles, was eine Root-Sitzung gespeichert oder gebaut hat —, sodass ein späterer Start desselben Projekts als normaler Benutzer mit einem Berechtigungsfehler scheitert. Nur die beiden Sperrdateien zu löschen genügt nicht: die Eigentümerschaft des gesamten Projektordners wiederherstellen (unter Linux zum Beispiel `sudo chown -R deinbenutzer: /pfad/zum/projekt`) oder das Archiv erneut als normaler Benutzer entpacken und eigene Inhalte hinüberkopieren.

Die installierte Version lässt sich prüfen mit:

```bash
python3 --version
```

unter Windows alternativ:

```bat
py -3 --version
```

## Start nach Plattform

### Linux

Im entpackten Projektordner:

```bash
./start-linux.sh
```

Alternativ:

```bash
python3 werkstatt.py
```

Die Datei `Werkstatt starten.desktop` kann in unterstützten Desktopumgebungen verwendet werden. Das Release liefert sie ausführbar aus; manche Dateimanager verlangen zusätzlich „Start erlauben“ beziehungsweise „Allow Launching“. Beim ersten Start installiert `start-linux.sh` eine lokale Kopie des mitgelieferten Werkstatt-Favicons unter dem eindeutigen Namen `werkstatt-local-cms`. Kann die Desktopumgebung dieses lokale Icon nicht verwenden, bleibt ein neutrales Standardsymbol. Falls ein Downloadprogramm Ausführungsrechte entfernt hat:

```bash
chmod +x start-linux.sh "Werkstatt starten.desktop"
```

Der Starter verlangt tatsächlich Python 3.12 oder neuer. Ein bloßes `python3`-Paket einer älteren Distribution genügt nicht automatisch.

### Windows

Das Archiv zuerst vollständig entpacken und dann doppelt auf `start-windows.bat` klicken. Alternativ in PowerShell oder Eingabeaufforderung:

```bat
py -3 werkstatt.py
```

Der Starter verwendet zuerst den Windows-Python-Launcher und fällt auf einen passenden `python`-Befehl zurück. Er startet nicht mit Python unter 3.12. Erscheint Windows SmartScreen, nur nach erfolgreichem SHA256-Abgleich und nur für das unveränderte heruntergeladene Release über „Weitere Informationen“ fortfahren. Je nach Einstellung zeigt Windows stattdessen „Datei öffnen - Sicherheitswarnung“; dort unter denselben Bedingungen mit „Ausführen“ fortfahren. Windows fragt bei jedem Start erneut, bis der Haken in diesem Fenster entfernt ist. Die Sicherheitsfunktion nicht systemweit deaktivieren.

Der Windows-Starter wird mit CRLF-Zeilenenden ausgeliefert und arbeitet auch in Pfaden mit Leerzeichen.

### macOS

Im Terminal:

```bash
./start-macos.command
```

Alternativ `start-macos.command` im Finder öffnen oder ausführen:

```bash
python3 werkstatt.py
```

Lässt Gatekeeper die Datei beim ersten Start nicht öffnen, die Meldung schließen, Systemeinstellungen → Datenschutz & Sicherheit öffnen (ältere macOS: Systemeinstellungen → Sicherheit & Datenschutz, Reiter „Allgemein“) und neben dem Hinweis auf `start-macos.command` „Dennoch öffnen“ klicken; fragt macOS noch einmal nach, „Öffnen“ wählen. Danach die Datei erneut starten und ein Terminalfenster von einem früheren Versuch schließen. Gatekeeper nicht systemweit deaktivieren. Das Release liefert `start-macos.command` ausführbar aus; falls ein Entpacker das Recht entfernt hat:

```bash
chmod +x start-macos.command
```

## Erster Start und Projektart

Beim allerersten Start erscheint die Ersteinrichtung, bevor Werkstatt Inhalte oder Menüs anlegt:

1. **Sprache wählen:** Deutsch oder English.
2. **Projektart wählen:** **Leeres Projekt** oder **Beispielprojekt**.

**Leeres Projekt** ist vorausgewählt. Es enthält keine Beiträge, Seiten, Kategorien, Tags, Menüpunkte oder Widgets. Werkstatt legt nur eine technisch gültige, lokalisierte Grundkonfiguration an. Die öffentliche Website zeigt bis zum ersten echten Inhalt einen lokalisierten Leerzustand; dieser Hinweis ist kein gespeicherter Beitrag.

Das optionale **Beispielprojekt** enthält einen Beispielbeitrag, drei Entwurfsseiten, Beispiel-Tags, Menüs und Widgets. Sämtliche Beispieltexte, Pfade und Slugs werden direkt in der zuvor gewählten Sprache erzeugt.

Ein späterer Wechsel unter **Design → Oberfläche** ändert zunächst nur die Werkstatt-Oberfläche. Ist das Projekt noch eindeutig als Beispielprojekt erkennbar, fragt Werkstatt ausdrücklich, ob zusätzlich die **noch unveränderten** Beispieltexte, Beispielslugs, Tags, Menüs und Widgets umgestellt werden sollen. Eigene, ergänzte oder bearbeitete Inhalte und Werte werden niemals automatisch übersetzt oder umbenannt.

Bestehende Projekte werden als solche erkannt und nicht erneut in die Ersteinrichtung geschickt.

## Browser, Ports und mehrere Instanzen

Werkstatt öffnet normalerweise automatisch den Browser. Ohne automatisches Öffnen:

```bash
python3 werkstatt.py --no-browser
```

Windows:

```bat
py -3 werkstatt.py --no-browser
```

Port `7070` ist der Startwert. Ist er belegt, prüft Werkstatt lokal bis einschließlich Port `7099`. Bei `--port N` wird entsprechend der Bereich `N` bis `N+29` geprüft, begrenzt durch Port 65535. Die tatsächlich verwendete Adresse wird im Terminal, unter **Hilfe**, unter **Über** und durch `--status` angezeigt.

Die im Terminal ausgegebene Adresse enthält den Sitzungsschlüssel dieses Laufs (`http://127.0.0.1:7070/?token=…`). Öffne Werkstatt über genau diese Adresse: Der Browser behält den Schlüssel für genau diese Adresse und arbeitet danach unter der schlichten Adresse weiter. Wer die schlichte Adresse in einem anderen Browser oder nach einem Neustart aufruft, sieht statt der Oberfläche einen kurzen Hinweis — die aktuelle Adresse steht im Werkstatt-Fenster oder liefert `--status`. Genau das hält ein anderes Konto auf demselben Rechner aus deinem Projekt heraus.

Werkstatt verwendet eine bereits laufende Instanz desselben Projekts wieder. `--no-reuse` startet keine zweite: Die Option verweigert die Wiederverwendung, und da eine zweite schreibende Instanz für dasselbe Projekt nicht zulässig ist, bricht der Start mit einer Fehlermeldung ab. Für paralleles Arbeiten dient eine Kopie des Projektordners.

**Ein Tab:** Werkstatt ist dafür gedacht, in einem einzigen Browser-Tab benutzt zu werden. In mehreren Tabs gleichzeitig können Aktionen aus einem veralteten Tab den falschen Eintrag treffen.

**Mehrere Websites:** Jede Website ist ein eigener Werkstatt-Ordner; der Ordner enthält das Programm und die Daten genau dieser Website. Für eine zweite Website entpackst du das Werkstatt-Paket noch einmal in einen neuen Ordner und startest Werkstatt von dort. Beide können gleichzeitig laufen: Die zweite nimmt den nächsten freien Port, zum Beispiel `7071`.

## Status, Beenden und Fehlerbehebung

Solange Werkstatt läuft, bleibt das zugehörige Terminalfenster geöffnet. Beenden ist über die Schaltfläche **Beenden** oder im Terminal mit `Strg/Ctrl + C` möglich. Gibt es ungespeicherte Änderungen, fragt **Beenden** zuerst, ob sie gespeichert oder verworfen werden sollen oder ob du weiterarbeitest.

Der Status einer Projektinstanz kann geprüft werden, ohne Projektinhalte zu verändern:

```bash
python3 werkstatt.py --status
```

Unter Windows:

```bat
py -3 werkstatt.py --status
```

Die Ausgabe nennt die tatsächlich verwendete Adresse, den Projektordner, die Version und den Prozess. Bei unklaren Import-, Backup-, Restore- oder Prüfvorgängen stehen die zugehörigen Berichte unter **Sicherung → Protokolle**.

## Enthaltene lokale Funktionen

- Beiträge und Seiten bearbeiten; die Beitragsübersicht nach Status, Kategorie oder Tag eingrenzen
- Medien verwalten, auch mehrere Dateien auf einmal, sortiert nach Name, Größe, Datum (neueste oder älteste zuerst) oder Verwendung; Wiederherstellung und Import behalten das Datum einer Datei
- lokale Vorschau und statische Ausgabe unter `public/` erzeugen
- Import, Export, Backup, Restore, Papierkorb und Reset
- Veröffentlichungs-Check, Stabilitätsbericht und Komplettlauf
- lokale Themes und lokale UI-Assets

## Typischer Arbeitsablauf

1. Werkstatt starten und die tatsächlich ausgegebene lokale Adresse öffnen.
2. Unter **Design → Website** die vollständige `https://`-Basis-URL der späteren Website eintragen. Sie wird für Canonical-Links, RSS, Sitemap und `robots.txt` benötigt.
3. Beiträge, Seiten, Medien, Struktur, Menüs und Widgets bearbeiten und speichern.
4. **Webseite bauen** erzeugt `public/` atomar. **Webseite öffnen** speichert offene Änderungen, baut erneut und öffnet die neue Ausgabe. **Upload-Ordner** baut ebenfalls erneut und öffnet anschließend `public/`.
5. Unter **Sicherung → Veröffentlichungs-Check** die fertige Ausgabe auf Pflichtdateien, fehlende Medien, interne Links und externe Assets prüfen. Der Check warnt auch, solange die Basis-URL fehlt.
6. Nur den **Inhalt** von `public/` auf den Webspace hochladen. Der Werkstatt-Ordner, Backups, Exporte, Importdateien, Papierkorb, Prüfprotokolle und Programmdateien bleiben lokal.

Die URL eines Beitrags kann je nach Struktur beispielsweise unter `/mein-beitrag/`, `/blog/mein-beitrag/`, `/2026/07/mein-beitrag/` oder innerhalb einer Kategorie liegen. Viele `index.html`-Dateien im Build sind deshalb normal.

## Veröffentlichungsstatus und geplante Beiträge

Beiträge besitzen im Frontmatter das Feld `status:`. Fehlt dieses Feld bei einer von Hand angelegten Datei oder ist der Wert leer beziehungsweise ungültig, behandelt Werkstatt den Beitrag aus Sicherheitsgründen als **Entwurf**. Er erscheint dann weder auf der gebauten Website noch in RSS, Sitemap oder Suchindex. Für eine Veröffentlichung muss der Status ausdrücklich auf einen der öffentlichen Werte gesetzt werden: `veröffentlicht`, `veroeffentlicht`, `published`, `stabil`, `archiviert` oder `experimentell`. Alles andere, auch `entwurf`, `draft`, `privat` und `private`, bleibt unveröffentlicht.

Ein als veröffentlicht markierter Beitrag mit einem Veröffentlichungsdatum in der Zukunft gilt bis zu diesem Zeitpunkt als **geplant**. Werkstatt hält ihn ebenfalls aus Website, RSS, Sitemap und Suchindex zurück. Er erscheint nie von selbst: Die Website besteht aus den Dateien, die du hochlädst. Er kommt mit dem ersten Build nach seinem Zeitpunkt dazu, und nach diesem Build lädst du die Website neu hoch. Nach dem Bauen nennt Werkstatt den nächsten geplanten Beitrag, und beim Öffnen sagt Werkstatt, welche geplanten Beiträge seit dem letzten Build fällig geworden sind. Der Veröffentlichungs-Check weist geplante Inhalte gesondert aus. Im Editor sagt ein kurzer Hinweis unter dem Status, was er für die Website bedeutet, und nach dem Bauen nennt Werkstatt den Grund, wenn der geöffnete Eintrag als Entwurf oder geplanter Beitrag nicht auf der Website steht. Website bauen und öffnen lädt nie etwas hoch.

Ein Beitrag, dessen Datum Werkstatt nicht lesen kann, wird beim Bau zurückgehalten und in der Übersicht als „Datum unlesbar“ geführt, bis das Datum berichtigt ist. Menüpunkte, die auf einen Entwurf, einen geplanten oder einen privaten Eintrag zeigen, lässt der Bau weg und nennt sie im Bauergebnis; die Menüeinstellung selbst bleibt erhalten.

Bilder und Downloads gehören nicht zu einem einzelnen Beitrag. Zum Schutz der Privatsphäre ist **Struktur → Medien auf der Website → Nur Medien veröffentlichen, die die Website verwendet** von Anfang an eingeschaltet: Ein Build bringt aus `static/images/` und `static/downloads/` nur die Dateien nach `public/`, die eine veröffentlichte Seite, das Design oder ein Menü verlinkt, zeigt oder als Ziel eines Formulars nennt. Ein Dateiname, der nur im Text oder Code steht oder zur Adresse einer anderen Website gehört, zählt nicht, ebenso wenig eine Datei, die nur dein eigenes JavaScript lädt. Bilder aus Entwürfen und geplanten Beiträgen bleiben privat, bis ihr Beitrag erscheint; alle übrigen Dateien bleiben im Projekt und in seinen Backups, und die Projektprüfung nennt die Dateien, die nicht auf die Website kommen. Eine Datei, die du nur über ihren Link weitergeben willst, muss deshalb von einer veröffentlichten Seite verlinkt sein, oder du schaltest die Einstellung aus: Dann bringt jeder Build alles aus beiden Ordnern nach `public/`, auch Dateien, die nur ein Entwurf oder ein geplanter Beitrag verwendet, und die Prüfung nennt diese.

## Eigene Themes

Die elf mitgelieferten Themes Werkstatt, Journal, Notizbuch, Atelier, Klar, Terminal, Plakat, Rohbau, Hypertext, Zine und Katalog liegen unter `themes/` und gehören zum Programm. Eigene Themes kommen getrennt davon in den Ordner `themes-local/`:

```text
themes-local/
└── mein-theme/
    ├── theme.css
    └── theme.json
```

`theme.css` ist erforderlich. `theme.json` ist optional, aber empfohlen, damit Werkstatt in der Designauswahl den richtigen Namen, eine Beschreibung, die Vorschaupalette und das Hell-/Dunkelverhalten anzeigen kann. Das Manifest verwendet dieses Format:

```json
{
  "format": "werkstatt-theme-v1",
  "name": {"de": "Mein Theme", "en": "My theme"},
  "description": {"de": "Kurze Beschreibung", "en": "Short description"},
  "palette": {
    "light": {"bg": "#f8fafc", "panel": "#ffffff", "text": "#1e293b", "line": "#d6dde8", "code": "#edf2f7"},
    "dark": {"bg": "#0f172a", "panel": "#111c31", "text": "#e5edf7", "line": "#334155", "code": "#0b1220"}
  },
  "always_dark": false,
  "auto_follows_system": true,
  "preview_style": "system"
}
```

Für `preview_style` sind `system`, `serif` und `mono` vorgesehen. Ordnernamen müssen portable Dateinamen sein und dürfen nicht mit den mitgelieferten Theme-Namen kollidieren. Werkstatt akzeptiert in lokalen Theme-Ordnern ausschließlich `theme.css` und `theme.json`, prüft gefährliche URL-Schemes und begrenzt die Dateigröße. Lokale Themes werden in vollständige Backups und Projekt-Exporte aufgenommen. Beim Projektimport werden identische Themes wiederverwendet; Namenskonflikte werden durch einen neuen Ordnernamen gelöst und die importierte Theme-Auswahl entsprechend angepasst.

Die Paketprüfung `verify_release.py` behandelt `themes-local/` bewusst als veränderbaren Anwenderordner. Eigene Themes verändern daher nicht die Prüfung des ausgelieferten Programmkerns; symbolische Links bleiben auch dort unzulässig.

## Eigenes HTML

Unter **Design → Eigenes HTML** gibt es zwei Felder. **Eigenes HTML im Kopf** steht auf jeder Seite der gebauten Website vor `</head>`, **Eigenes HTML am Ende** vor `</body>`. Beide fassen je 20.000 Zeichen und werden genau so übernommen, wie sie geschrieben sind, zum Beispiel für Meta-Angaben, eine Bestätigungszeile für Suchmaschinen oder ein eigenes Skript. Bilder werden wie im Beitrag mit `/images/bild.png` notiert und beim Bau für Websites unter einem Unterpfad mit angepasst.

Skripte darin laufen erst auf dem Webspace: Die Vorschau in Werkstatt zeigt das eigene HTML ohne Skripte und ohne Inhalte von außen, **Webseite öffnen** zeigt es ohne Skripte. Beim Speichern nennt Werkstatt offensichtliche Versehen wie ein nicht geschlossenes Tag, lehnt den Text aber nicht ab; der Veröffentlichungs-Check zeigt an, dass eigenes HTML aktiv ist. Beim Projektimport kommt eigenes HTML nur mit, wenn es ausdrücklich mitgewählt ist. **Zurücksetzen → Design und Oberfläche zurücksetzen** leert beide Felder.

## Sicherung, Import, Papierkorb und Reset

- Vollständige Backups enthalten Projektdaten einschließlich Papierkorb, aber nicht `public/`, frühere Backups, Exporte oder Programmdateien.
- Vor Restore und jeder gültigen destruktiven Reset-Aktion erstellt Werkstatt automatisch ein Sicherheitsbackup.
- Restore und Reset bauen eine passende neue öffentliche Ausgabe. Scheitert der Build, wird eine nicht mehr passende alte Ausgabe verworfen; das Sicherheitsbackup ermöglicht die Rückkehr.
- Ein erfolgreicher Import baut `public/` nicht automatisch neu. Importierte Inhalte zuerst prüfen und danach bauen oder den Veröffentlichungs-Check ausführen.
- Werkstatt- und Markdown-Importe können Statuswerte übernehmen. WordPress- und Ghost-Inhalte werden für die sichere Nacharbeit zunächst als Entwürfe importiert.
- Beim Projektimport wählst du, ob neben Inhalten und Medien auch Einstellungen, Struktur, Menüs und Widgets, eigenes CSS und eigenes HTML übernommen werden.
- Markdown-Dateien ohne `date:` bekommen die Zeit des Imports; alle Dateien eines Imports bekommen dieselbe Zeit.
- Papierkorbeinträge können wiederhergestellt oder endgültig gelöscht werden. Beschädigte oder unsichere Einträge bleiben sichtbar, sind aber nicht wiederherstellbar.

## Wechsel auf eine neue Werkstatt-Version

Eine neue Version kommt in einen eigenen Ordner; der alte Ordner bleibt unverändert, bis der neue funktioniert.

1. In der alten Version **Sicherung → Backup erstellen** wählen. Das Backup liegt danach im Ordner `backups/` des alten Ordners.
2. Die alte Version beenden.
3. Die neue Version in einen neuen, leeren Ordner entpacken. Nicht über den alten Ordner entpacken.
4. Die neue Version starten und den ersten Start abschließen.
5. Unter **Sicherung → Backup wiederherstellen** auf **Backup-Datei auswählen** klicken und das Backup aus dem Ordner `backups/` des alten Ordners wählen. Werkstatt übernimmt Beiträge, Seiten, Medien, Einstellungen, Menüs, Widgets, Kategorien, Tags, eigenes CSS, eigenes HTML, eigene Themes und den Papierkorb.
6. Die Website bauen und prüfen. Den alten Ordner behalten, bis im neuen alles funktioniert.

Bricht das Backup in der alten Version mit einer Meldung zu einer Datei ab, nennt die Meldung die Datei. Eine Datei namens `.DS_Store`, zum Beispiel `themes-local/.DS_Store`, stammt vom Finder auf dem Mac: Er legt solche Dateien selbst an und zeigt sie nicht an. Eine Datei, deren Name mit `._` beginnt, zum Beispiel `content/._mein-beitrag.md`, kann ebenfalls von macOS stammen, das solche Dateien auf USB-Sticks und anderen nicht von Apple formatierten Datenträgern anlegt; sie kann aber auch eine eigene Datei sein. Im Terminal `cd` und ein Leerzeichen tippen, den in der Meldung genannten Ordner der alten Version (zum Beispiel `themes-local/`) aus dem Finder ins Terminal-Fenster ziehen und Enter drücken. `pwd` zeigt danach, in welchem Ordner das Terminal steht: Es muss der in der Meldung genannte Ordner der alten Version sein. Eine `.DS_Store` kann weg: `rm .DS_Store` entfernt sie. Eine Datei, deren Name mit `._` beginnt, nicht löschen, sondern aus dem Projekt verschieben: `mkdir -p ~/werkstatt-beiseite` legt im Benutzerordner den Ordner `werkstatt-beiseite` an, und `mv -i "._mein-beitrag.md" ~/werkstatt-beiseite/` mit dem Dateinamen aus der Meldung zwischen den Anführungszeichen verschiebt die Datei dorthin. Fragt das Terminal, ob es eine Datei überschreiben soll, mit `n` antworten und einen anderen Ordner wählen. Anschließend das Backup noch einmal erstellen. Ab Version 1.1.0 bricht das Backup an solchen Dateien nicht mehr ab: Aus `themes-local/` nimmt Werkstatt nur die Theme-Dateien mit, aus `content/` und `pages/` nur Markdown-Dateien, und eine Datei mit `._`, die macOS angelegt hat, lässt es überall weg. Eine `.DS_Store` in den Medienordnern oder im Papierkorb kommt mit ins Backup und stört dort nicht.

## Listen, Kategorien und Texte der Website

- **Startseite:** **Design → Startseite → Die Startseite zeigt** bietet die neuesten Beiträge (Vorgabe), eine Übersicht der Kategorien oder eine der Seiten. Die Übersicht braucht die Kategorieseiten und zeigt jede Kategorie mit der Zahl ihrer Beiträge und ihrer Beschreibung. Eine gewählte Seite muss veröffentlicht sein; ihr Titel und Text treten an die Stelle des Intro-Bereichs. Die Startseite übernimmt ihren SEO-Titel, ihre Robots-Einstellung und ihre Canonical-Adresse; eine Seite mit `noindex` hält die Startseite aus Suchmaschinen und Sitemap heraus. Die eigene Adresse der Seite verweist Suchmaschinen auf die Startseite, außer die Seite nennt eine andere Canonical-Adresse. Was sich nicht zeigen lässt, fällt auf die neuesten Beiträge zurück.
- **Beschreibung einer Kategorie:** Unter **Kategorien & Tags** auf eine Kategorie klicken und eine **Beschreibung** eintragen. Sie erscheint auf der Kategorieseite, in der Übersicht der Kategorien und als ihre Meta-Beschreibung.
- **Kategorie nicht auf der Startseite oder im Feed:** Im selben Dialog sind **Auf der Startseite zeigen** und **Im RSS-Feed zeigen** ohne Änderung angehakt. Ohne Haken bleiben die Beiträge der Kategorie von der Startseite oder aus dem Feed fern; Kategorieseite, Archiv, Tags, Suche und Sitemap führen sie weiter.
- **Header-Aufbau Minimal:** **Design → Farben & Darstellung → Header-Aufbau → Minimal** zeigt den Namen der Website ohne Slogan. Was sonst bleibt, entscheidet das Theme: Die meisten Themes blenden nur das Menü aus, Suche im Kopf und Hell/Dunkel-Schalter bleiben; Journal, Atelier und Notizbuch zeigen nur den Namen.
- **Menü auf dem Handy:** **Design → Farben & Darstellung → Menü auf schmalen Bildschirmen** zeigt das Menü wie bisher ausgeklappt (Vorgabe) oder hinter einem Menü-Button. Auf Handys und in Fenstern bis 820 px Breite öffnet der Button Menü, Suche im Kopf und Hell/Dunkel-Schalter unter dem Kopf; ein Tipp auf einen Link, den Button oder Escape schließt es. Ohne JavaScript bleibt das Menü offen. **Text des Menü-Buttons** ersetzt „Menü“. Beim Header-Aufbau **Minimal** bleibt der Kopf, wie das Theme ihn zeigt, ohne Button.
- **Weiterlesen am Beitragsende:** **Design → Öffentliche Beitragsinfos → Am Beitragsende** zeigt nichts (Vorgabe), den vorherigen und nächsten Beitrag, weitere Beiträge mit gleichem Tag oder gleicher Kategorie oder beides. Weitere Beiträge mit mehr gemeinsamen Tags stehen vorn, danach die neueren; **Anzahl weiterer Beiträge** legt fest, wie viele, 1 bis 10 (Vorgabe 3). Entwürfe und geplante Beiträge erscheinen nie. Die Texte **Vorheriger Beitrag**, **Nächster Beitrag** und **Weitere Beiträge** lassen sich durch eigene ersetzen; leere Felder behalten den Standardtext in der Sprache der Website.
- **Titel der Seiten:** **Design → SEO & Vorschau → Website-Name im Titel** hängt den Namen der Website an den Titel einer Seite: überall (Vorgabe), nur im Browser-Titel und nicht in der Linkvorschau oder nirgends; die Startseite behält ihren Titel. **Eigenen SEO-Titel unverändert übernehmen** setzt einen SEO-Titel ohne Website-Namen in den Browser-Titel. **Titel in Linkvorschau und strukturierten Daten** nimmt den SEO-Titel, falls vorhanden (Vorgabe), oder den Titel des Beitrags bzw. der Seite. **Trennzeichen** legt das Zeichen zwischen Titel und Website-Name fest (Vorgabe ·).
- **Inhalt des RSS-Feeds:** **Design → SEO & Vorschau → Inhalt des RSS-Feeds** bietet **Kurztext** (Vorgabe): Jeder Eintrag enthält den Kurztext des Beitrags. **Ganzer Beitrag** nimmt den vollständigen Text mit Überschriften, Listen, Links und Bildern wie auf der Website dazu; der Kurztext bleibt seine Beschreibung. Links und Bilder erhalten vollständige Adressen aus der Basis-URL unter **Design → Website**. Bilder behalten die für sie gewählte Größe: Jedes trägt Breite und Höhe, höchstens so breit wie seine Größe (klein 320, mittel 640, groß 960 Pixel). **Beiträge im RSS-Feed** legt fest, wie viele der neuesten Beiträge er enthält, 1 bis 100 (Vorgabe 20).
- **Breite von Titeln und Blöcken:** Code, Zitate, Listen, Tabellen und Zwischenüberschriften im Beitrag sind so breit wie seine Absätze. **Design → Farben & Darstellung → Titelbreite** behält die Breite, die jedes Theme seinen Titeln gibt (Vorgabe), oder lässt sie über den ganzen Inhaltsbereich laufen.
- **Darstellung der Listen:** **Design → Startseiten-Darstellung** bestimmt die Startseite. **Darstellung der übrigen Beitragslisten** bestimmt Kategorie-, Tag- und Archivseiten und die Beitragsübersicht; ohne Änderung sehen sie aus wie die Startseite.
- **Reihenfolge in einer Kategorie:** Unter **Kategorien & Tags** auf eine Kategorie klicken. **Reihenfolge der Beiträge auf der Kategorieseite** bietet „Neueste zuerst“ (Vorgabe), „Älteste zuerst“, „Nach Titel“ und eine eigene Reihenfolge. Nach Titel zählen Groß- und Kleinschreibung und Akzente nicht, und „Schritt 2“ steht vor „Schritt 10“. Bei der eigenen Reihenfolge bekommt jeder Beitrag im Editor unter **Taxonomie → Position in der Kategorie** eine Zahl (im Frontmatter `sort_order:`). Kleinere Zahlen stehen vorn; Beiträge ohne Zahl folgen nach Titel.
- **Texte der Listenseiten:** Unter **Struktur → Texte der Listenseiten** ersetzt du die festen Texte: die Titel der Kategorien- und Tag-Übersicht, die Überschrift einer Kategorieseite, den Browsertitel einer Tag-Seite, den Vorsatz `#` vor Tags und die Zahl der Beiträge. `{name}` steht für den Namen der Kategorie oder des Tags, `{n}` für die Zahl. Ein leeres Feld behält den Standardtext in der Sprache der Website.
- **Widgets und Suche:** Das Tag- und das Kategorien-Widget zeigen die meistgenutzten Tags und Kategorien, alphabetisch sortiert. Die Suche der Website zeigt zuerst 50 Treffer; **Weitere Treffer anzeigen** zeigt die nächsten 50.
- **Folgeseiten:** Eine Liste mit mehr Beiträgen als **Design → Paginierung → Beiträge pro Seite** geht unter `…/seite/2/` weiter. **Adressteil der Folgeseiten** nimmt ein anderes Wort, zum Beispiel `page`, damit eine umgezogene Website ihre Adressen behält; neue englische Projekte beginnen mit `page`. Ein Wort ohne `/`.
- **Copyright-Zeile:** **Design → Footer & Update-Hinweis → Copyright-Zeile zeigen** schaltet die Zeile `© Jahr Name` im Footer ab. **Eigene Copyright-Zeile** ersetzt sie; `{year}` steht für das Jahr des Baus, `{name}` für den Autor, ohne Autor für den Titel der Website.
- **Footer-Text:** **Design → Footer & Update-Hinweis → Footer-Text** ist eine Zeile Text unter der Copyright-Zeile. Ein Link darin wird wie in Markdown geschrieben, `[Text](Adresse)`; eine Adresse innerhalb der Website beginnt mit `/`, zum Beispiel `[Impressum](/impressum/)`. Alles andere bleibt Text, wie du ihn eingegeben hast.
- **Suche ohne JavaScript:** Besucher ohne JavaScript sehen auf der Suchseite statt der Trefferliste einen Hinweis. Ohne Änderung nennt er das Archiv, die Tags und die Kategorien, soweit sie eingeschaltet sind, mit ihren Namen auf der Website und als Links. **Struktur → Suche → Hinweis für Besucher ohne JavaScript** nimmt einen eigenen Text auf; ein leeres Feld behält den automatischen Hinweis.
- **Text unter Suchtreffern:** **Struktur → Suche → Text unter Suchtreffern** zeigt entweder die **Textstelle mit Suchwort** (Vorgabe) oder den **Kurztext des Beitrags** wie in den Beitragslisten: den eigenen Kurztext oder die ersten Wörter des Textes. **Suchwörter in den Treffern hervorheben** markiert jedes Suchwort in diesem Text.
- **Link-Optionen der Menüpunkte:** Unter **Menüs** hat jeder Menüpunkt **Link-Optionen**: **In neuem Fenster öffnen** und die `rel`-Werte `nofollow`, `sponsored`, `ugc`, `noopener` und `noreferrer`. Ohne Änderung ist alles aus; der Menüpunkt bekommt genau das, was angehakt ist. Der Button zum Hinzufügen steht neben der Überschrift jedes Menüs. Auch Links in Texten und in HTML-Widgets bekommen nur die `rel`-Werte, die im Text stehen oder im Link-Dialog gewählt sind; **In neuem Fenster öffnen** fügt kein eigenes `rel` hinzu.
- **Links und Rückgängig im Editor:** Steht der Cursor in einem Link oder ist er markiert, öffnet **Link** den Dialog **Link bearbeiten** mit Text, Adresse, neuem Fenster und den `rel`-Werten; **Übernehmen** ersetzt den Link, weitere Angaben und sein Titel bleiben, und **Link entfernen, Text behalten** löst ihn auf. **↶** (Rückgängig) und **↷** (Wiederholen) in der Formatleiste nehmen wie Strg/Cmd+Z und Strg/Cmd+Umschalt+Z das Tippen und jede Änderung über die Leiste zurück; der Verlauf gehört zum geöffneten Eintrag und beginnt beim nächsten neu.
- **Eigenes CSS je Seitenart:** `<body>` nennt die Art der Seite in `data-page`: `home`, `post`, `page`, `category`, `tag`, `archive`, `categories`, `tags`, `posts`, `search` oder `404`. Beiträge und Seiten tragen zusätzlich `data-slug`, Beiträge mit Kategorie und Kategorieseiten `data-category`, Tag-Seiten `data-tag`, jeweils mit dem Adressteil; die Startseite nennt in `data-home`, was sie zeigt (`posts`, `categories` oder `page`). Beispiel in `static/custom.css`: `body[data-page="category"][data-category="konten"] h1 { … }`.
- **Hell/Dunkel-Schalter für Besucher:** **Design → Farben & Darstellung → Hell/Dunkel-Schalter für Besucher** setzt einen Button in die Kopfzeile der Website. Er zeigt einen Mond, solange die Seite hell ist, und eine Sonne, solange sie dunkel ist: die Ansicht, zu der ein Klick führt. Die Wahl eines Besuchers bleibt in seinem Browser gespeichert; ohne JavaScript erscheint der Button nicht. Er ist ohne Änderung aus und erscheint nicht bei eigenen Farben oder bei einem Theme, das immer dunkel ist.
- **Eigene Schriften und Symbole:** Schriftdateien (`woff2`, `woff`, `ttf`, `otf`) werden unter **Medien** als Download hochgeladen und in `static/custom.css` mit `@font-face` und `url(/downloads/…)` eingebunden. Bilder und Schriften dürfen auch als `data:`-Adressen im Stylesheet stehen, SVG-Symbole ebenso; eine SVG führt dort kein Skript aus. SVG-Dateien selbst nimmt die Mediathek nicht an.

## Wichtige Projektpfade

- `content/` – Beiträge
- `pages/` – statische Seiten
- `static/images/` – Bilder
- `static/downloads/` – Downloads
- `static/custom.css` – eigenes CSS
- `themes-local/` – eigene lokale Themes
- `public/` – fertig gebaute, hochzuladende Website
- `backups/` – vollständige Sicherungen
- `exports/` – Projekt-, Beitrags- und Seitenexporte
- `imports/` – Importberichte und temporäre Importdaten
- `trash/` – Papierkorb
- `checks/` – Prüfprotokolle

Die konkreten absoluten Pfade der laufenden Instanz zeigt die Oberfläche unter **Über**.

## Bilder und lokale Inhaltslinks

Werkstatt unterscheidet bei Beiträgen bewusst zwei Bildangaben:

- `featured_image:` ist das sichtbare Beitragsbild. Je nach Design-Einstellung erscheint es im Einzelbeitrag und optional in Beitragsübersichten.
- `featured_image_caption:` ist die Unterschrift darunter, im Editor **Bildunterschrift des Beitragsbilds**: eine Zeile, mit Links, *kursiv* und **fett**, zum Beispiel eine Quellenangabe wie `Bild: [Name](https://example.org)`. Sie steht im Beitrag und im ganzen Beitrag des RSS-Feeds unter dem Beitragsbild, nicht in Übersichten. Der Ghost-Import übernimmt die Unterschrift eines Titelbilds; das Titelbild selbst ist in einem Ghost-Export nicht enthalten, die Unterschrift erscheint deshalb, sobald du das Beitragsbild einsetzt.
- `image:` ist ausschließlich das Social-/Vorschaubild für Open Graph und JSON-LD. Es wird nicht als sichtbares Inhaltsbild ausgegeben. Bleibt es leer, verwendet Werkstatt dafür zuerst `featured_image:` und danach das allgemeine Social-Bild der Website.
- `image_alt:` ist der Alternativtext dieses Vorschaubilds, im Editor **Alternativtext des Vorschaubilds**. Ohne eigenes Vorschaubild beschreibt er auch das sichtbare Beitragsbild. Für das allgemeine Social-Bild der Website gibt es unter **Design → SEO & Vorschau** das Feld **Alternativtext des Standard-Social-Bilds**. Werkstatt schreibt ihn als `og:image:alt` und `twitter:image:alt`, zusammen mit der Größe des Bilds.

Bilder und Downloads innerhalb von Markdown-Inhalten sollten wurzelrelativ notiert werden, zum Beispiel `![Alttext](/images/foto.jpg)` oder `[PDF](/downloads/datei.pdf)`. Werkstatt kann solche Pfade beim Bau für Websites unter einem Unterpfad korrekt relativieren. Nackte relative Angaben wie `images/foto.jpg` beziehen sich dagegen auf die jeweilige Ausgabeseite und werden absichtlich nicht umgeschrieben. Die Medienauswahl der Werkstatt fügt die geeigneten wurzelrelativen Pfade automatisch ein.

## Fediverse-Teilen unter Beiträgen

Unter **Design → Öffentliche Beitragsinfos** kann die Option **Fediverse-Teilen unter Beiträgen anzeigen** aktiviert werden. Sie ist standardmäßig ausgeschaltet.

- **Darstellung des Teilen-Kastens** (`fediverse_share_style`): *Kompakt* ist eine Zeile „Gefällt dir der Beitrag? Teile ihn auf deiner Instanz.“ mit zwei Buttons: **Im Fediverse teilen** öffnet das Feld für die Instanz mit dem Datenschutz-Hinweis (Esc schließt es wieder), **Link kopieren** kopiert die Beitragsadresse sofort und zeigt sie zum Selbst-Kopieren, wenn der Browser das Kopieren nicht erlaubt. Ohne JavaScript bleibt der kompakte Kasten ausgeblendet, weil dann nichts darin funktioniert. *Ausführlich* ist der größere Kasten mit immer offenem Feld und offener Adresse. Neue Projekte und **Design zurücksetzen** beginnen mit kompakt; eine Website, die nie gewählt hat, behält den ausführlichen Kasten unverändert. Regeln und Skript des kompakten Kastens werden nur geschrieben, wenn er gewählt ist.
- Die Box wird ausschließlich unter einzelnen Beitragsdetailseiten ausgegeben. Statische Seiten, Startseite, Beitragsübersichten, Kategorien, Tags, Archiv, Suche, RSS und Sitemap erhalten keine Box.
- Werkstatt erzeugt kontrolliertes HTML und das lokale Skript `assets/fediverse-share.js`; Beiträge selbst enthalten keinen frei ausführbaren JavaScript-Code und keine Inline-Eventhandler. Auch die übrigen ausführbaren Skripte der fertigen öffentlichen Website werden ausschließlich als lokale Dateien referenziert; JSON-LD-Metadaten bleiben nicht ausführbare strukturierte Daten.
- Der Besucher gibt die Domain seiner Fediverse-Instanz ein. Der Browser versucht die Software über NodeInfo zu erkennen und unterstützt gezielte Pfade für Mastodon-kompatible Systeme, Lemmy, Friendica, Hubzilla und Diaspora. Scheitert die Erkennung oder wird sie durch CORS blockiert, wird der Mastodon-kompatible `/share?text=`-Pfad verwendet.
- Leere, lokale, IP-basierte oder mit Pfad, Zugangsdaten, Port, Query oder Fragment versehene Eingaben werden abgelehnt. Die Erkennung besitzt ein kurzes Zeitlimit.
- Die Beitrags-URL kann alternativ lokal kopiert werden. Bei fehlender Basis-URL verwendet das Skript die aktuelle Browseradresse.
- Es werden keine Drittanbieter-Skripte, Trackingdienste oder externen Bibliotheken geladen. Für NodeInfo verbindet sich der Browser des Besuchers direkt mit der von ihm eingegebenen HTTPS-Instanz.
- Bei einer eigenen Content Security Policy muss für diese Funktion `connect-src 'self' https:` erlaubt sein. `script-src` kann weiterhin auf lokale Skripte (`'self'`) beschränkt bleiben.

## Suchmaschinen-Steuerung

Unter **Design → SEO & Vorschau** wird der Website-Standard festgelegt. Im SEO-Bereich jedes Beitrags und jeder Seite kann dieser Standard übernommen oder individuell überschrieben werden. Die zwei Grundentscheidungen sind getrennt: **Indexierung** (`index`/`noindex`) und **Links folgen** (`follow`/`nofollow`). Dadurch stehen alle vier Kombinationen zur Verfügung.

Der erweiterte Bereich unterstützt Textausschnitte (`nosnippet`, `max-snippet`), Bildvorschauen (`max-image-preview`), Videovorschauen (`max-video-preview`), Bildindexierung (`noimageindex`), Übersetzungsangebote (`notranslate`), ein Ablaufdatum (`unavailable_after`) sowie `indexifembedded` zusammen mit `noindex`. Für Googlebot und Googlebot News können optionale, serverseitig validierte Expertenwerte gesetzt werden. Für Bing lassen sich `noarchive` und `nocache` einzeln oder gemeinsam ausgeben.

Werkstatt zeigt die erzeugten `<meta>`-Tags direkt in der Oberfläche. Unbekannte, doppelte oder widersprüchliche Regeln werden beim Speichern abgewiesen. Effektiv mit `noindex` markierte Seiten werden aus der Sitemap entfernt. In der Sitemap trägt jeder Beitrag und jede Seite das Datum der letzten Änderung (`lastmod`, frühestens die Veröffentlichung, mit Zeitzone); Listen, Tags, Kategorien und Archiv tragen keines. Die strukturierten Daten eines Beitrags (`dateModified`) nennen dasselbe Datum. Tag- und Kategorieseiten folgen der Website, außer **Struktur → Tag-Übersichtsseiten → Suchmaschinen auf Tag-Seiten** oder **Struktur → Kategorie-Übersichtsseiten → Suchmaschinen auf Kategorieseiten** sagt etwas anderes; die Wahl gilt auch für ihre Übersicht und ihre Folgeseiten. Standardmäßig erlaubt die `robots.txt` alles (`Allow: /`), damit Crawler jede Seite abrufen und deren `noindex`-Meta-Tag lesen können. Unter **Design → SEO & Vorschau → Eigene robots.txt** tritt ein eigener Text an ihre Stelle; fehlt darin eine `Sitemap:`-Zeile, ergänzt Werkstatt sie. Weder `noindex` noch `nofollow` schützen vertrauliche Inhalte vor Zugriff; dafür ist eine Zugangssperre am Webserver erforderlich.

## Sprache

Werkstatt ist zweisprachig (Englisch und Deutsch): Oberfläche, Server-Meldungen, Fortschritt, Prüfprotokolle und Konsolenausgaben folgen gemeinsam der beim ersten Start gewählten Werkstatt-Sprache. Es wird keine Sprache still vorausgewählt; die Ersteinrichtung verlangt eine ausdrückliche Wahl. Die Oberfläche kann unter **Design → Oberfläche** später umgestellt werden. Die Sprache der veröffentlichten Website ist davon unabhängig und wird unter **Design → Website → Sprache der Webseite** eingestellt.

## Lokales Sicherheitsmodell und Größengrenzen

Werkstatt ist eine lokale Einzelplatzanwendung. Die Oberfläche lauscht ausschließlich auf einer Loopback-Adresse, und jeder Start erzeugt einen zufälligen **Sitzungsschlüssel** für genau diesen Lauf. Der Schlüssel wird dem Browser über die Startadresse (`http://127.0.0.1:7070/?token=…`) übergeben; die Oberfläche behält ihn für genau diese Adresse und schickt ihn bei jeder Anfrage in einer Kopfzeile mit. Darüber hinaus steht er nur in der Laufzeitdatei `.werkstatt-runtime.json`, die dem Konto gehört, das Werkstatt gestartet hat (`0600`). Ohne diesen Schlüssel beantwortet die gesamte `/api/`-Schnittstelle Anfragen mit HTTP 403; ein anderes Programm oder ein anderes Benutzerkonto auf demselben Rechner kann das Projekt also weder lesen noch ändern, keine Sicherungen anlegen und Werkstatt nicht beenden. Offen bleibt allein `/api/health`, weil ein zweiter Start darüber eine laufende Instanz findet, bevor er einen Schlüssel kennen kann. Die Antwort enthält nur das Nötigste für diese Suche — Name, Version, Port und eine zufällige Kennung der laufenden Instanz, die ein zweiter Start desselben Projekts aus der privaten Instanz-Sperrdatei liest — und niemals den Schlüssel, den Ordnerpfad, die Prozessnummer oder Angaben über deinen Rechner; das steht hinter der Sitzung. Anfragen sind zusätzlich auf lokale `Host`- und `Origin`-Werte begrenzt, was verhindert, dass eine Website im Browser die Oberfläche fernsteuert. Der Browser erhält außerdem ein Sitzungscookie (`HttpOnly`, `SameSite=Strict`, je Port eines), das nur die Oberflächenseite und die Mediendateien öffnet. Es enthält den Schlüssel nicht, weil ein Browser die Cookies von `127.0.0.1` an jeden Port dieser Adresse schickt. Ein Dienst auf einem anderen Port dieser Adresse, den dein Browser aufruft, kann damit deshalb deine Bilder und Downloads lesen, auch noch nicht veröffentlichte, aber sonst nichts aus dem Projekt.

Der Schlüssel wird bewusst nicht über den Lauf hinaus gespeichert: Ein Neustart erzeugt einen neuen, und ein noch offener Oberflächen-Tab des vorherigen Laufs meldet, dass die Sitzung nicht mehr gültig ist. Öffne Werkstatt dann erneut über die Adresse aus dem Werkstatt-Fenster. Die Vorschau unter `/site/` bleibt ohne Schlüssel lesbar, weil sie die gebaute Website ist. Die rohen Projektmedien unter `/images/` und `/downloads/` verlangen die Sitzung, weil dort auch noch unveröffentlichte Dateien liegen können. Werkstatt bleibt eine Einzelplatzanwendung: Der Port darf nicht weitergeleitet oder in ein Netz gestellt werden.

Projektdateien werden nur für den eigenen Benutzer lesbar geschrieben (`0600`); die Dateien unter `public/` erhalten `0755`/`0644`, weil genau diese Ausgabe zum Hochladen bestimmt ist. Unter Windows wirken diese Modi nicht: Python kann dort nur den Schreibschutz setzen, und die Zugriffsrechte (ACL) des Projektordners entscheiden, wer die Laufzeitdatei und das Projekt lesen kann. Lege das Projekt deshalb in dein eigenes Benutzerprofil, dessen Standardrechte andere Standardkonten ausschließen, und nicht in einen Ordner, den andere Konten lesen dürfen.

Die Größengrenzen sind bewusst fest eingestellt:

- höchstens 500 MB je Projektdatei und damit auch je Datei in einer Sicherung;
- höchstens 500 MB je direktem Medien-Upload, also dieselbe Grenze wie für eine Projektdatei, und höchstens 512 MB je Archivtransfer — eine größere Sicherung wird stattdessen ohne Übertragung aus dem Ordner `backups` wiederhergestellt;
- höchstens 16 MB je Textdatei in einem Archiv (`site.json`, Markdown, WordPress-XML, Ghost-JSON);
- höchstens 4 GB entpackt und höchstens 50.000 Einträge je Archiv;
- höchstens 4 MB je Einstellungsanfrage und 16 MB je Beitrags- oder Seitenanfrage;
- höchstens 64 gleichzeitig bearbeitete Anfragen und höchstens drei unfertige Importaufgaben — darüber hinaus antwortet Werkstatt mit HTTP 503 beziehungsweise 429, statt weitere Arbeit anzunehmen;
- höchstens zehn Sekunden, bis eine neu geöffnete Verbindung ihre Anfrage überhaupt stellt, und höchstens 30 Sekunden, bis Anfragezeile und Kopfzeilen einer Anfrage vollständig sind, während eine bereits laufende Übertragung die volle Inaktivitätsfrist behält.

## Paketintegrität

Die Datei `werkstatt-1.1.0.zip.sha256` prüft das heruntergeladene Archiv `werkstatt-1.1.0.zip`. Nach dem vollständigen Entpacken vergleicht `verify_release.py` die Programmdateien mit der internen Datei `MANIFEST.sha256`:

```bash
python3 verify_release.py
```

unter Windows:

```bat
py -3 verify_release.py
```

Die Prüfung ist für den unveränderten Ausgangszustand gedacht. Nach eigener Bearbeitung ändern sich Projektdateien erwartungsgemäß.

Für optionale lokale HTTP-Diagnose kann `WERKSTATT_HTTP_LOG=1` gesetzt werden. Pro Request werden nur Methode, URL-Pfad und Status auf stderr ausgegeben; Query-Strings, Request-Bodies und Dateisystempfade werden nicht protokolliert.

## Keine externen Assets

Die Oberfläche und die erzeugte Webseite verwenden lokale CSS-/JS-/Bilddateien. Externe Links in Inhalten bleiben normale Nutzerlinks; sie werden nicht automatisch beim Start geladen. Version-Checks erfolgen nicht automatisch beim Start. Ohne eigenes Favicon im Feld **Website-Favicon** unter **Design** liefert der Bau das Werkstatt-Icon als `assets/werkstatt-favicon.png` mit, damit Browser nicht ins Leere fragen.

## Lizenz

Werkstatt ist freie Software unter der GNU Affero General Public License v3.0 mit Zusatzbedingungen nach Abschnitt 7: Kopien und veränderte Fassungen behalten den Copyright-Hinweis „© 2026 Jools“ und nennen Werkstatt von Jools als Ursprung, und veränderte Fassungen sind als verändert gekennzeichnet. Der vollständige Text steht in `LICENSE`. Werkstatt wird ohne jede Gewähr geliefert.
