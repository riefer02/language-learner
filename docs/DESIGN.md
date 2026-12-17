# Design System

Current as of 14 December 2026. This is how Kiku’s UI is built and how to extend
it without making the interface harder to understand.

## Framework decision

Kiku is **Flask + Jinja + vanilla JavaScript + plain CSS**. There is no React,
no Vue, no Tailwind, no bundler, and no Node build step.

Revisited December 2026 in
[`research/13-frontend-command-palette-2026.md`](research/13-frontend-command-palette-2026.md):
a framework is not justified yet. The global command palette and the
sticky/compact phrasebook shipped as the first slice. Measure those before
considering TanStack Router in SPA mode over the Flask API. TanStack Start is
not a replacement path for the Python/AI core.

Why:

- The app is server-rendered and form-driven. A client framework would add state
  duplication and a build pipeline without removing real complexity.
- One CSS file is easy to audit, cache-bust, and test in a browser. It keeps the
  deploy to “Python + static files.”
- The hard problems here are information architecture, accessibility, and clear
  copy — not utility-class generation.

**Tailwind was considered and rejected for now.** It would require a Node
toolchain and a rewrite of the ~5,800-line stylesheet into template class
strings. It does not fix navigation, language context, or page purpose by
itself. Revisit only if several contributors edit the UI daily and utility
classes become a shared convention.

## Token layers

Tokens live at the top of `app/static/css/style.css`.

1. **Primitive** — raw palette values: `--blue-500`, `--ink-700`,
   `--orange-600`, `--green-100`, etc. These should appear only in `:root`.
2. **Semantic** — what a component should use: `--primary`, `--primary-soft`,
   `--accent`, `--surface`, `--surface-muted`, `--border`, `--ink-600`,
   `--success`, `--danger`, `--focus`.
3. **Scales** — `--space-1…8` (4px base), `--radius-sm/md/lg/pill`,
   `--shadow-sm/md/lg`, `--text-xs…3xl`, `--leading-tight/body`,
   `--transition-fast/base`, `--content-max/narrow`.

Rules:

- New components use semantic tokens and scales, not raw hex or arbitrary px.
- Legacy rules are migrated opportunistically. Do not add new hard-coded color
  values; prefer a token. `tests/test_style_contract.py` budgets the remaining
  raw hex/px and duplicate selectors, so debt can shrink but not grow.
- Status color is never the only signal. Pair it with text or an icon.
- The focus ring is `var(--focus)` at 3px with a 3px offset.

Current debt: 42 unique hex values in the file, **13 outside `:root`**, and
**474 raw px** values outside the scale. The stylesheet has more than 500
top-level class rules; they are being retired component by component, not in
one risky rewrite.

## Information architecture

The home route is **Today**, not the translation utility. `/` redirects to the
learner’s language, and `/<lang>/` redirects to `/<lang>/learn`.

Navigation is grouped so the learner does not have to parse eight equal links.
Since 15 Dec 2026 it is a persistent **sidebar** (an application dashboard,
not a top bar with dropdowns): a sticky topbar carries the brand, the global
**Look up** field, and the `⌘K` trigger; the sidebar carries the language
switch and four flat sections. Below 960px the sidebar becomes an off-canvas
drawer opened by **Menu** (`#nav-toggle`).

| Group | Contents |
|---|---|
| **Learn** | Today, Review, Progress, Hangul/Fidel, Listening (Amharic), Audio lessons, Pattern grid, Constructs (when the language has a pack) |
| **Practice** | Teacher (Korean, Amharic), Scenes and Sound Gym (Korean only) |
| **Words** | Look up, Phrasebook, Verb tables, My terms (Find words / Saved words / Looked up) |
| **Settings** | Language, goal, timezone, reminders (one page) |

- The current language is a persistent select in the sidebar. Changing it lands
  on Today in that language.
- The topbar also carries **Look up**, the free-association search. It submits
  `?q=…` to the Look up page, which searches/translates and plays the audio.
- The page body uses the full remaining width (max 1240px). Tool pages fill it
  with grids instead of a centered single column: Today is a 12-column board,
  Phrasebook is a control rail plus a category board, Look up is a form rail
  plus result, and My terms is a card grid.
- Page headers are compact: a small eyebrow, a short title, and one line of
  context; instructions stay behind `?`.
- Script courses sit under **Learn**, not **Practice**; lessons carry a
  clickable course stepper.
- **Phrasebook** is the reference surface: one row per meaning, with register
  and addressee controls, romanization, and audio. It merges the prebuilt pack,
  deck rows, saved terms, and lookups; it is not a review queue.
- “My terms” is one page with three tabs: **Find words** (deck search + save),
  **Saved words** (terms you kept), **Looked up** (your phrase history with
  audio). There is no separate Dictionary destination; `/dictionary` redirects
  to the Find words tab. **Resources** remains a deeper browse view, not a
  top-level destination.
- Scenes and Sound Gym are Korean-only and hidden for Amharic; the Teacher is
  offered in both
  rather than shown and then rejected; Fidel replaces Hangul under Learn.

## Components

Live reference: **`/design`** (not linked from the learner nav).

| Class | Use |
|---|---|
| `.page-hero` | Page title, one-sentence purpose, language badge |
| `.language-badge` | Current target language |
| `.surface-card` | Generic white panel |
| `.teacher-panel` | Interactive panel (teacher, dictionary sections) |
| `.help-tip` | Native `<details>` explanation; never a hover-only tooltip |
| `.empty-state` | What is missing, why, and the next action |
| `.chip-row` / `.chip` | Suggested searches, compact links |
| `.btn`, `.btn-primary`, `.btn-large`, `.link-button` | Actions |
| `.learn-meta` | Secondary text |
| `.term-list` / `.term-card` | Saved terms |
| `.tab-bar` / `.tab` / `.tab-count` | In-page view tabs (links with `aria-current="page"`, counts as pills) |
| `.listen-question` / `.listen-option` | Audio multiple choice: a clip plus four meaning options, checked in one submit |
| `.audio-chapter-list` / `.audio-chapter` | Timestamped links to sections of a full audio lesson. The playing chapter is marked with `aria-current`. |
| `.review-listen-toggle` | Per-card “Listen first”: hides the written prompt until the answer is revealed |
| `.teacher-suggest-toggle` / `.teacher-suggestion` | Teacher scaffold: the learner's suggested line, switched off in one click |
| `.phrase-list` / `.phrase-entry` | Looks-up phrases: one row each with pronunciation, transliteration, addressee, a play button that works collapsed, and a caret that opens the detail |
| `.verb-table` / `.verb-play` | Verb tables: one card per verb, a real table with form, transliteration, gloss, and a play button on every form |
| `.pattern-table` / `.pattern-cell` / `.pattern-readout` / `.pattern-word` | Pattern grid: a language pack’s reading matrix; tap cells to build words, then practice finding them |
| `.construct-formula` / `.construct-pair` / `.construct-options` | Construct lesson: rule pairs and generated MCQ practice reusing `.drill` / `.drill-option` |
| `.construct-use-task` / `.construct-tile` / `.construct-use-slot` | One-tap sentence-frame use on lessons, Today’s quick win, and delayed check-ins |
| `.construct-due` / `.construct-quickwin` / `.construct-checkin` | Today cards for due 7/30-day check-ins and the 30-second quick win; focused check-in card |
| `.construct-speaker` / `_content_flag.html` | Provenance line and correction form; optional attribution (`Speaker’s name` on construct surfaces) |
| `.fidel-glyph`, `.fidel-progress-bar` | Fidel trainer |
| `.scene-reply` (with `.help-tip`) | Collapsed natural reply + audio on a scene step |
| `.content-flag` (with `.help-tip`) | Quiet correction form; flat until opened |
| `.review-gradebar` | Sticky grading bar with the four buttons and keyboard hint |
| `.app-topbar` / `.app-sidebar` / `.app-nav` | App shell: sticky topbar, permanent navigation column, flat grouped links (`.app-nav-label`, active item `aria-current="page"`) |
| `.app-scrim` / `.nav-toggle` | Mobile drawer: off-canvas sidebar below 960px, scrim closes on click, Escape returns focus to the toggle |
| `.dashboard` | Today’s 12-column board: hero 8 cols, stats 4, cards 6; stacks below 820px |
| `.phrasebook-layout` / `.phrasebook-rail` | Phrasebook control rail (filters, toggles, category jumps) beside the category board |
| `.lookup-layout` / `.lookup-output` / `.lookup-empty` | Look up form rail beside the result or the empty-state hint |
| `.dictionary-results` / `.term-list` | Auto-filling card grids on My terms |
| `.nav-lookup` | Topbar Look up field; submits `?q=` to the Look up page |
| `.course-stepper` | Clickable lesson nodes; current node is `aria-current="step"` |
| `.dash-hero` / `.dash-stats` / `.dash-card` | Today board pieces: primary action, compact stats, continue/terms/phrasebook |
| `.phrasebook-toolbar` / `.phrasebook-choice` | Phrasebook register/addressee lens inside the rail: compact links with `aria-current`, not a native select |
| `.phrasebook-row` / `.phrasebook-play` | One meaning per row: label, target text, romanization, one play control |
| `.phrasebook-match` | Quiet “Closest form” note; never hide that the exact form is missing |
| `.page-head` / `.page-help` | Page title + one-time instructions behind a `?` control |
| `.command-trigger` / `.command-palette` | Global `⌘K` search surface; modal dialog with a result listbox |
| `.command-option` / `.command-type` / `.command-foot` | Keyboard-first result row, type chip, and shortcut hints |

## Page composition

```html
<div class="page-hero">
  <span class="language-badge">Korean</span>
  <h2>What this page does.</h2>
  <p>One sentence about the learner’s outcome.</p>
</div>

<section class="surface-card" aria-labelledby="section-heading">
  <h3 id="section-heading">Section</h3>
  ...
</section>
```

- `base.html` owns the single `<h1>` (brand, in the topbar) and `<main>`.
- Page titles are `<h2>`; sections are `<h3>`.
- Page headers share one type/margin scale. `page-head` is the tool-page header
  and owns the `?` help control; `page-hero`, `learn-header`, and `dash-head`
  are legacy names on the same scale until Phase 1b migrates them.
- Tool pages put the interface first. Instructions live behind a `?`
  disclosure. The first visit shows the same content **inline** once
  (`localStorage`); afterwards it stays behind the `?`. Escape or an outside
  click closes the panel.
- Use `<label>` for every control. Icon-only controls need `aria-label`.
- Use `aria-current="page"` on the active nav item.
- Test at 390px; the sidebar becomes a drawer at 960px (`max-width: 959px`).

## Accessibility contract

- Skip link to `#main-content` on every page.
- Visible focus ring on links, buttons, inputs, selects, summaries.
- Native `<details>`/`<summary>` for disclosures and help.
- `aria-expanded`/`aria-controls` on the mobile nav toggle.
- Live regions: teacher status and transcript, fidel/construct feedback, form
  errors, command-palette result counts.
- The command palette is a modal `<dialog>` with combobox/listbox semantics,
  `aria-activedescendant`, a focus trap, and focus restored to its trigger.
- `prefers-reduced-motion` disables transitions and smooth scrolling.
- No horizontal overflow at 390px.
- Every page: one `h1`, one `main`, no duplicate IDs, no unlabelled controls,
  no unnamed buttons/links, no images without `alt`.

## Changing the UI

1. Prefer an existing class before adding a new one.
2. If a new token is genuinely needed, add it to `:root` with a semantic name.
3. Add the component to `/design` with a short usage note.
4. Check desktop and 390px mobile, keyboard focus, and console errors.
5. Bump `ASSET_VERSION` in `app/__init__.py`; every template shares one
   `?v=` query string. Never hardcode a version in a page. The service worker
   caches same-origin `/static/` files by exact URL, so versioned assets are
   immutable and old releases cannot be served.
6. Update this file and `AGENTS.md` if a convention changed.
7. Shell navigation styles live on `.app-topbar`, `.app-sidebar`, and
   `#primary-nav`; never style a bare `nav` element. Any other `<nav>` (view
   tabs, breadcrumbs, phrasebook categories) would inherit the shell's layout.

**Dated audits (snapshots):**
[`design-audit-2026-11-25.md`](design-audit-2026-11-25.md) ·
[`navigation-audit-2026-11-25.md`](navigation-audit-2026-11-25.md) ·
[`styling-system-decision-2026-11-25.md`](styling-system-decision-2026-11-25.md).
