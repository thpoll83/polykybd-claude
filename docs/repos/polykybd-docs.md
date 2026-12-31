# Rules for polykybd-docs (www.polykybd.org)

Paths in backticks are relative to the `polykybd-docs` checkout
(`/home/user/polykybd-docs`). Links are relative to this file.

The public documentation site, Astro 7 + Starlight 0.42.

Documenting a firmware or host feature
is the `update-polykybd-docs` skill (feature→page map, section list, docs-PR flow).
Headless verification recipes, analytics details and the photo workflow:
[`MAINTAINING.md`](../../../polykybd-docs/MAINTAINING.md).

## Commands

```bash
./preview.sh                  # live-reloading dev server (./preview.sh build serves the real output)
npm ci --no-audit --no-fund   # plain npm ci works; sharp installs fine
npm run build > /tmp/build.log 2>&1   # -> dist/, expect "N page(s) built"
```

- ⚠️ **Node 22.12+ is required** (Astro 7 on Vite 8; `deploy.yml` pins 22).
- ⚠️ **Never pipe the build into `head`.** SIGPIPE kills it partway and leaves `dist/`
  half written, which looks like broken image handling.
- ⚠️ **Never use the `--ignore-scripts` + `passthroughImageService` fallback on an image
  change.** It skips `sharp`, so the build stops reflecting what the site serves.

## CI on pull requests

- `pr-build.yml` runs on every pull request: `npm ci`, `npm run build`, then
  `node scripts/check-links.mjs`, which fails on an internal link or `#anchor` that has
  no target in `dist/`. It skips external URLs. Run the same three commands before
  pushing.
- The check does not read the page text. Grep `dist/` for what you changed.
- `deploy.yml` runs on `push: [main]` and `workflow_dispatch` and publishes the site.
  `jbot-review.yml` runs J-Bot on a `/jbot` comment. CodeRabbit must be asked by hand.

- ⚠️ **An on-demand Claude reviewer was tried and removed (2026-08-20). Don't rebuild
  it.** Three requests, every run green, zero reviews posted (`permission_denials_count`
  1–2, output hidden), ~$1.30 spent.

## Merging a page ships it

A merged docs PR is live within minutes; host and firmware features reach users only on
a release. **A page describing new behaviour waits for the
release that contains it.** Say so in the PR body, or name the required version on the
page.

## Writing style

Plain, technical English that a non-native reader can follow. #131 and #133 removed the
habits below from all pages, so don't bring them back.

- **No idioms or metaphors.** Write the plain verb: load-bearing → required; escape hatch →
  build option; lands → is written to / appears; wins, outranks → takes priority; lives in →
  is in / is stored in; carries → has / shows; latches, armed → stays on, active; in lockstep →
  together; command surface → command set; fab → manufacturer; bump → increase; stock →
  standard / default; chord → key combination / shortcut (not "chordal hold", a QMK name);
  behind More… → under More…; pin an OS → set an OS by hand; out of the box → without setup.
  Also no "gotcha", "knobs", "moving parts", "wrinkle", "rule of thumb", "ground truth",
  "source of truth", "hard-won", "quietly", "genuinely", "for free" or personified code.
- **No rhetorical questions** ("New here?", "Where do the 26 bytes go?"). State the point.
- **Cut what the reader does not act on**: design rationale, what older versions did,
  how a render or screenshot was made, frame-by-frame narration of an animation, and
  paragraphs that repeat another on the same page. Keep steps, limits, versions and
  warnings.
- Real technical terms stay (magic number, CRC, starve, backpressure, surface finish), and
  so do product names (Eden, Flow Tap, IDDQD).
- ⚠️ **Renaming a heading changes its anchor.** Grep `src/` for `#<old-anchor>` and fix
  every link in the same change. Moving a heading to another page also breaks outside
  links: add the old URL and the new URL to the map in `public/js/legacy-anchors.js`.

## Page structure

Set by the maintainer on 2026-12-17, after a readability review of the user pages
(docs#240 and the PRs after it).

- **Order a page or a chapter like a schoolbook** (maintainer, 2026-12-29). This is an
  orientation, not a strict rule. A chapter is a group in the sidebar.
  1. The basics that every reader needs, with one simple example.
  2. What many readers need next: setup, the common choices, a problem that is likely.
  3. Special cases and details.
  4. Topics for few readers, then the links to other pages.

  A new feature goes to the place its audience gives it, not to the top because it is new.
  Example: *Languages & Unicode Input* starts with picking a language and reading a keycap.
  Dead keys and flags come later, and the ancient scripts come last. When you move a
  section, keep its heading text, so its anchor stays, and correct words like "above" and
  "below".
- **One version line per page.** Name the firmware and host version the page describes
  once, at the top (a `SupportedSince` badge or one sentence). A section or row names its
  own version only when it needs a newer one than that line. Do not describe what older
  versions did or where a menu entry used to be. `software/cli.mdx` keeps versions in its
  **Needs** column, not in the description.
  ⚠️ When you remove version notes from a page, add the page line in the same change.
  docs#240 removed notes from eight pages without one, and review found all eight.
- ⚠️ **Name only published versions.** The version in the tree increases with every merge, so
  most numbers are never released. Name the next release instead, or look it up with
  `gh api repos/thpoll83/<repo>/releases --jq '.[].tag_name'`. On 2026-12-31 nine pages named
  firmware 1.30.1 or 1.30.2, which nobody can install. `protocol-versions.mdx` too names the
  first published firmware and host with a protocol, not the merge that added it.
- **Show the result first.** A user page opens with a picture or video of the keycaps,
  then one sentence on what the feature does, then the steps. Put the easiest path first.
  Failure cases, log lines and port numbers go in a *Troubleshooting* section at the end.
- **A feature you can see gets a picture.** Every user page about something the keycaps
  show has at least one image of it. A render is fine when no photo exists; check it
  against the hardware when the drawing code changed.
- **Split a page of more than about 2,000 words** into a short page for using the feature
  and a sub-page with the details, as `using/overlays/` and `using/ai-agents/` do. Add the
  moved headings to `public/js/legacy-anchors.js`.
  Reference pages that readers search rather than read in order stay whole:
  `software/settings.mdx`, `software/cli.mdx`, `using/overlays/supported-apps.mdx`,
  `using/languages/language-list.mdx` and `reference/hid-protocol/*`.
- **One box at a time.** Never put two `<Aside>` boxes directly under each other, or with only
  one short paragraph between them (move the paragraph above or into the box). Merge
  them into one box with the stronger type (caution over note over tip). A second title
  becomes a bold lead-in.
- **Caution only for a real risk**: data loss, a reset, damaged parts, a security exposure,
  keys that stop reaching the computer. A limit, a setup step or a hint is a note. A version
  requirement is never a box: write it as a sentence, or leave it to the page line. The
  caution label reads "Keep in mind" (`src/content/i18n/en.json`).
- **split42 is a development variant.** Give it no box. Only `firmware/variants.mdx`
  describes it.
- **No heading for a sentence.** A section of one or two sentences gets no heading of its
  own: find a common heading and put the text under it (`using/first-run`, docs#255,
  docs#258). Keep a short section that has a list, table, code block, picture or video,
  parallel options, and the navigation sections (Contact, Related pages, See also).
- **A key is a `<kbd>`** (maintainer's rule, 2026-12-18, docs#259, docs#260): the modifiers
  (`<kbd>Ctrl</kbd>`, `<kbd>Shift</kbd>`, `<kbd>Alt</kbd>`, `<kbd>AltGr</kbd>`, `<kbd>GUI</kbd>`,
  `<kbd>Win</kbd>`, `<kbd>Super</kbd>`, macOS `<kbd>Control</kbd>`, `<kbd>Option</kbd>`,
  `<kbd>Command</kbd>`, `<kbd>Cmd</kbd>`), every key of a shortcut (`<kbd>Ctrl</kbd>+<kbd>C</kbd>`,
  never `` `Ctrl+C` ``), and named keys where the text means the key (`<kbd>Intl</kbd>`,
  `<kbd>Fn</kbd>`, `<kbd>Esc</kbd>`, `<kbd>Caps Lock</kbd>`, `<kbd>F5</kbd>`). No bold around a
  `<kbd>`. `src/styles/custom.css` draws it as a rounded frame on a gray background. Not in
  code, headings or attributes (`alt` text), and not for the same word in another meaning: a
  layer name (the Fn layer), the tray GUI, the `Win` unicode mode, a menu choice, the
  accelerator format a developer types. The modifier keycap legends are in
  `public/img/modifiers/`, rendered by `scripts/gen_modifier_icons.py`.
- **No GNOME or KDE logo on the site** (maintainer's rule, 2026-12-18): for the Linux
  <kbd>GUI</kbd> keycap, show the penguin.
- **A table cell is one line.** Put the detail in a section below the table and link to it.
- **The landing page shows what the keyboard does** (a feature tour with one image and one
  line each), not a copy of the sidebar.

## Architecture

- **Pages** are `src/content/docs/<section>/<page>.{md,mdx}`; the path is the URL.
  Collection config: `src/content.config.ts` (Astro 6+ refuses the legacy
  `src/content/config.ts`).
- **The sidebar is hand-curated** in `astro.config.mjs`. A page without an entry is
  invisible. A section with sub-pages (`using/overlays/`, `using/languages/`,
  `using/ai-agents/`, `reference/hid-protocol/`) has its page in `index.mdx` and lists
  each sub-page as its own entry.
- **Diagrams stop at `--pk-diagram-max-width`** (`custom.css`, 85rem). The root font size is
  80%, so 1 rem is 12.8 px. Mermaid keeps its natural size when that is smaller.
- **`redirects:`** in the same file emit meta-refresh stubs (9 today) that are not
  Starlight pages, so nothing from `head` reaches them. "Every HTML file in `dist/`" and
  "every page" are different counts: the build log gives the pages ("N page(s) built"),
  `find dist -name '*.html' | wc -l` gives the files.
- **`routeMiddleware: './src/starlightRouteData.ts'`** clears `toc`, so there is no
  right-hand table of contents and the right side of the viewport is free.
- ⚠️ **Starlight's CSS is in `@layer starlight.*`, and an unlayered rule takes priority
  over every layered one.** A `:root` token override in `src/styles/custom.css` also takes priority in
  the light theme. Give every token override a `:root[data-theme='light']` value too, and
  check the light theme (Playwright `colorScheme: 'light'`). The failure is silent.

## Site-wide `<head>` scripts and analytics

- **A script for every page goes in Starlight's `head:` array.** Behaviour is a plain
  IIFE in `public/js/<name>.js` guarded by a `window.__polyX` flag; styling goes in
  `custom.css` with `--sl-color-*` tokens.
- ⚠️ **The dev server renders the same `<head>`.** Gate anything that must not run
  locally on `process.argv.slice(2)[0] === 'build'`, and verify the gate both ways:
  present after the build, absent from the dev server.
- **GA4 (`G-8JB88YY4E5`) runs under Consent Mode v2, denied by default**, set before the
  loader. Accepting grants `analytics_storage` only; ad storage is never granted. The
  choice is withdrawable on `/reference/website-analytics/`, and revoking deletes the
  `_ga*` cookies. Don't remove that control. Details: `MAINTAINING.md`.

## Images

- **Write plain markdown `![alt](../../../assets/<section>/<file>)`.** Every non-SVG body
  image renders at 55% of the column (82% under 50rem), centred, click-to-enlarge
  (`custom.css`, `public/js/photo-zoom.js`). The one opt-out is the landing page's
  `.pk-strip` (photos, video and renders in one row, `public/js/showcase-strip.js`).
- **Assets are in `src/assets/<section>/`** (`assembly`, `firmware`, `hardware`,
  `howto`, `landing`, `overlays`, `reference`, `schematics`, `software`, `using`).
  Astro re-encodes them to WebP.
- **Size photos ~1400 px on the long edge, quality ~82.** 2000 px was tried and reverted.
- ⚠️ **The splash hero caps a photo at ~305 px.** Keep the badge there and put the photo
  in the body.
- **The pictures of new scripts, of signs in dotted boxes and of unused keys** come from
  `scripts/gen_lang_pictures.py`. Run it again when a font or a legend in them changes.
- **Keycap pictures of one section show the same language and system, at the same size**
  (maintainer's question, 2026-12-26, docs#288: a German 7 key stood beside a Russian 0 key).
  Choose one layout that has every case the section explains, and name it in the text. A new
  picture of one keycap also goes into the `width: 216px` selector in `src/styles/custom.css`,
  or it shows at more than twice the size of the others.
- ⚠️ **Check what the keycap displays show.** One merge-ready photo was a debug render
  with keycode numbers beside every legend. When one photo of a session is unusable,
  check its siblings.
- ⚠️ **Before replacing a photo with a render, read off which half and which revision
  the photo shows** (the silkscreen says "Left Side / Right Side - RevX"). The Rev.2 PCB
  photo was of the right half; a left-half render took three rounds of camera previews
  before that was noticed. Match the photo's colours and angle, not its features: Rev.2
  slots were unplated, rev3.3 slots are plated.

## Narrated pages

A page with `src/narration/<page>.txt` has a voice recording (headphones in the header).
Commands and the full procedure: `MAINTAINING.md` → *Narrated pages*.

- ⚠️ **Editing a narrated page makes its recording out of date** (maintainer's rule,
  2026-12-27: every recording is tracked and goes on an update list when its page changes).
  Run `python3 scripts/gen_narration.py --check` before you push. For each page it lists:
  - the spoken text still fits: `--accept <page>`;
  - it does not: correct `src/narration/<page>.txt` in the same PR and record it again.
- **The list is the GitHub issue "Recordings to update"** (label `recordings`).
  `narration-list.yml` rewrites, closes and reopens it on every push to `main` that touches
  a page or a recording. Never edit it by hand. A PR build only warns.
- The free Gemini tier makes 10 recordings a day, 3 a minute, and resets about 08:05 UTC.
  When the limit is used up, push the corrected text without its recording: the page stays
  on the list as "record it again".
- Compare each new recording with a transcript from another model, and put a name that the
  voice misreads in `SAY` (`scripts/gen_narration.py`).
- Check each spoken sentence against its page before you record it. Privacy statements
  first: the text about logo downloads was wrong in two places (docs#292).

## Looking at the result

Chromium and Playwright are installed; look at the built page rather than reasoning
about markup. Recipes (screenshots, `--dump-dom`, section clips, interaction harnesses):
`MAINTAINING.md`.

- ⚠️ **Serve `dist/` without SPA mode** (`npx serve dist -l <port>` or
  `python3 -m http.server`). `serve -s` returns the landing page for every route.
- ⚠️ **Stop the server by PID**: `pgrep -af http.server` as its own command, then
  `kill <PID>`. A `pkill -f` pattern matches the shell that runs it.
- ⚠️ **Grep Chromium's DOM by attribute, not tag + class order.** It reorders attributes.
