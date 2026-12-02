# Frontend & command-palette research — December 2026

**Question:** should Kiku move from Flask + Jinja + vanilla JS to a client
framework so navigation, phrase search, and a global command palette feel
instant?

**Short answer:** not yet as a full rewrite. The first slice — a
framework-agnostic command palette plus a shorter phrasebook — is now shipped.
If the app later earns a client framework, **TanStack Router in SPA mode over
the existing Flask API** is the best fit; **TanStack Start should not replace
Flask** for this app. The detailed reasoning is below.

**Status (1 December 2026):** Phase 0 palette is live at `⌘K` / `Ctrl+K`
(`app/main/commands.py`, `app/static/js/command_palette.js`). Phrasebook
sticky/compact/category-jump controls are live. The decision gate below still
applies before any SPA migration.

---

## 1. What is actually slow or hard today

- The phrasebook is 60–77 rows. Search and filters exist, but the page is long
  and the filter bar scrolls away. Fixed in this pass: sticky toolbar on
  desktop, category jump chips, compact-row toggle.
- The top navigation is grouped, but the Words dropdown rendered as a flex row
  because `.site-nav ul` won specificity over `.nav-submenu`. Fixed by using
  `.site-nav .nav-submenu`; a style-contract test now pins the grid.
- There is no global “type anything” surface. Finding a phrase means opening
  the phrasebook, scrolling, or using the header Look up field, which creates a
  new phrase instead of navigating to the existing one.
- The app is server-rendered and form-driven. That is still a strength for a
  local, single-user app: one process, one SQLite file, Python tests, no build
  step. A client framework should remove real complexity, not add a second
  application for its own sake.

## 2. The realistic options

Versions below are the current npm `latest` values on 1 December 2026.

| Option | Current version | Fit for Kiku | Migration cost | Main risk |
|---|---:|---|---|---|
| **Keep Flask/Jinja + vanilla JS** | — | Best fit for today | none | UI stays page-based; complex interactions stay custom |
| **Flask/Jinja + htmx** | htmx 2.0.11 | Strong incremental fit | low–medium | still hand-written JS for palette; partial-swap discipline |
| **Flask/Jinja + Datastar** | 1.0.0-beta.11 | Interesting, not yet | medium | 1.0 beta; smaller ecosystem |
| **TanStack Router SPA over Flask API** | 1.170.46 | Best React option for this app | high | two runtimes, auth/CSRF, build/deploy, test rewrite |
| **TanStack Start (full stack)** | 1.170.0 | Poor unless Flask is replaced | very high | would duplicate or proxy the Python/OpenAI core |
| **React Router 8 framework** | 8.5.3 | Good mainstream React option | high | less search-param-centric than TanStack |
| **SvelteKit 3 + Svelte 5** | 3.4.1 | Excellent greenfield; good form actions | high | new ecosystem for this codebase; rewrite |
| **Astro 7** | 7.4.14 | Not an app-shell fit | medium | islands are for content, not a whole learning app |

### TanStack Router

Strengths that map directly to the phrasebook:

- **Type-safe search params** with `validateSearch` and `Route.useSearch()`.
  The phrasebook’s `q`, `register`, `addressee`, `category`, and `saved` filters
  become one typed URL state instead of ad-hoc `request.args` reads.
- **Loaders and `loaderDeps`**: changing the filter triggers exactly the right
  fetch and keeps previous data visible.
- **Pending components** (`pendingMs`, `pendingMinMs`) for deliberate, non-
  flickering transitions.
- **Code splitting** and preloading, with devtools for route/loader state.
- **`useBlocker`** for unsaved forms, useful for lookup and settings.
- Bundle size is slightly larger than React Router, but the feature set is
  aimed exactly at a search/filter-heavy app.

It does not solve the backend. Adopting it means a Vite/React/TypeScript app
that talks to Flask. That is a real second stack: sessions/CSRF, audio streaming
for the teacher, PWA caching, error pages, accessibility, and tests all need to
be re-proven.

### TanStack Start

TanStack Start is a full-stack React framework on TanStack Router with server
rendering, streaming, server functions, and SPA mode. It is excellent when the
server is JavaScript/TypeScript.

Kiku’s server is not: SQLite/SQLAlchemy, FSRS, OpenAI adapters, the teacher
engine, migrations, and the pytest suite are Python. Start would either:

1. replace all of that with TypeScript, or
2. proxy server functions to Flask.

Option 1 is a product rewrite disguised as a frontend change. Option 2 adds a
Node process in front of a Python process for no user-visible benefit. Start’s
SPA mode is useful only if we are already committed to a React app; it is not a
reason to adopt Start.

### React Router 8

React Router 8 is the current mainstream choice (v8 shipped June 2026; v7→v8
was deliberately small). Framework mode gives loaders, actions, route-module
type generation, and Vite integration. It is a good choice if the team already
knows React Router deeply. TanStack Router is stronger for Kiku because typed
search params and loader dependencies are central to a phrasebook/filter app.

### SvelteKit 3 / Svelte 5

SvelteKit’s form actions and progressive enhancement map unusually well to
Flask forms, and the runtime is small. If Kiku were starting today and the team
wanted a JS full stack, this would be a serious contender. It is still a full
rewrite of templates, CSS integration, and browser tests, and it introduces a
second language/framework for a one-person local app.

### htmx 2 / Datastar

htmx keeps the server as the source of truth and swaps HTML fragments. It is a
good fit for “make page transitions and filters feel faster without a SPA.”
Datastar adds signals and SSE in one small script, but 1.0 is still beta.

Neither gives a command palette for free. A palette is a client-side component
either way; for 60–300 rows, vanilla JS plus a JSON index is smaller than
adopting a framework.

## 3. Recommendation

**Do not rewrite the frontend now. Build the command palette as a standalone
vanilla component, then let the framework decision follow evidence.**

Why:

- The user-visible pain is navigation and search, not React’s absence.
- A palette over the existing Flask data solves “type a term, get there fast”
  without a build pipeline.
- The phrasebook is 60–77 rows; a client-side index is trivial and offline-
  friendly. There is no scale reason for a SPA yet.
- The expensive parts of a rewrite are the parts that make Kiku good: teacher
  audio, CSRF, review integrity, PWA, accessibility, and Python tests.

If the app later needs client routing, **TanStack Router in SPA mode over
Flask** is the recommended path. Keep Flask as the source of truth; make the
client shell talk to typed JSON endpoints. Do not move the AI/teacher/database
core to Node just to get route transitions.

## 4. Command palette specification

### Invocation and scope

- `⌘K` on macOS, `Ctrl+K` elsewhere; a visible “Search” button in the header.
- `/` focuses the page’s local search when no dialog is open.
- `Esc` closes; `↑`/`↓` move; `Enter` runs; `Tab` moves between scope chips.
- Optional prefixes: `>` commands only, `@` language, `#` category. Do not
  require them; they are power-user accelerators.
- Context default: on the phrasebook, plain text searches phrases first; on
  review, navigation/actions come first and grading is never offered as a
  palette command (retrieval integrity).

### Result types

1. **Navigate** — Today, Review, Progress, Phrasebook, My terms, Settings,
   Hangul/Fidel, Teacher, Scenes, Sound Gym.
2. **Phrasebook** — label, target text, romanization, category, register,
   addressee, audio.
3. **Saved terms / dictionary** — word, gloss, romanization, source.
4. **Actions** — start 3/10/25-minute review, switch language, open phrasebook
   filtered to “Greetings / formal / to a woman”, toggle romanization, play a
   phrase, copy target text, open settings, report content.
5. **Recent** — last commands/routes/phrases, stored locally.

### Ranking

- Exact prefix > word-start > substring > fuzzy.
- Boost the active language, recently/frequently used commands, and selected
  phrasebook lens.
- Show why a match happened: label, target text, romanization, or keyword.
- Use `Fuse.js`/`match-sorter` only if the index grows; a small custom scorer is
  enough for 300 rows and avoids a dependency.
- Debounce 40–60 ms; no network request per keystroke for the local index.

### Data shape

```json
{
  "id": "phrase:hello",
  "type": "phrase",
  "label": "Hello",
  "text": "안녕하세요",
  "roman": "annyeonghaseyo",
  "category": "Greetings",
  "url": "/ko/phrasebook?q=hello",
  "audio": "/static/audio/phrase_ko_....mp3",
  "keywords": ["greeting", "polite", "formal", "casual"]
}
```

Serve this from one `/api/command-index?lang=ko` endpoint or embed a small
index in the app shell. Add dictionary results from the existing
`search_items()` path only when the local phrase index has no match.

### Accessibility

- Use a modal `<dialog>` or an overlay with the ARIA combobox/listbox pattern.
- `aria-activedescendant` tracks the highlighted option; do not move DOM focus
  into the list for every arrow key.
- Announce result counts and empty states; keep focus trapped; restore focus to
  the opener on close.
- Respect `prefers-reduced-motion`; no scaling/spring animations that cannot be
  disabled.
- Every command has a text label and, where useful, a shortcut hint.

### Observability

Record `palette_open`, `palette_select`, and `palette_empty` in the existing
`Event` table (not the query text). Use recency/frequency to improve ranking.
Measure time-to-selection and the share of navigation done through the palette.

## 5. Phrasebook UX, independent of the framework

- **Sticky search/lens** on desktop; static on small screens (shipped).
- **Category jump chips** with counts (shipped).
- **Compact rows** to hide notes and tighten spacing (shipped).
- Next: “Phrases only / words only”, “Only mine”, and collapse/expand sections.
- Next: remember scroll position and the last lens per language.
- Next: `j`/`k` row movement, `Enter` play, `Shift+Enter` play all, `Esc` clear.
- If the list grows past a few hundred rows, add SQLite FTS5 and return ranked
  results from `/api/search`; do not virtualize 60 rows.

## 6. Suggested sequence

**Phase 0 — now (low risk)**
1. Nav dropdown specificity fix. (shipped)
2. Sticky phrasebook toolbar, category jump, compact rows. (shipped)
3. Global command palette in vanilla JS over a local index, with navigate,
   phrase search, and the safe actions above. (shipped)
4. Add `Event` instrumentation and a short usability pass. (next)

**Phase 1 — measure**
- Add a typed `/api/command-index` and, if needed, `/api/search`.
- Track time-to-selection, palette usage, empty queries, and remaining scroll.
- Keep the Jinja pages as the primary surfaces.

**Phase 2 — decide**
- If the palette covers most navigation and the remaining pain is complex
  client state, build a TanStack Router SPA shell over Flask, starting with the
  phrasebook and review pages.
- If the pain is still mostly server-rendered content, stay on Jinja + htmx
  and keep improving partial swaps.
- Do not adopt TanStack Start, Next.js, or Remix to replace Flask unless the
  Python/AI core is intentionally being ported.

## 7. Decision gate

A full SPA rewrite is justified only when all of these are true:

- The palette and sticky-search work still leave a measured navigation or
  interaction problem.
- The app has a stable JSON API and an explicit client-state boundary.
- A browser-test budget exists (Playwright or equivalent), because the current
  pytest suite will not cover the new UI.
- The teacher/audio/PWA flows have been proven in the new shell, not just the
  phrasebook.

Until then, a palette is the highest-leverage change and survives any future
framework decision.

## Sources

- TanStack Router docs: <https://tanstack.com/router/latest/docs/overview>,
  search params, loaders, pending states, code splitting, `useBlocker`.
- TanStack Start docs: <https://tanstack.com/start/latest/docs>, server
  functions, SPA mode.
- React Router docs: <https://reactrouter.com/>, framework mode, type safety.
- SvelteKit docs: <https://svelte.dev/docs/kit/form-actions>.
- htmx: <https://htmx.org/>; Datastar: <https://data-star.dev/docs>.
- Command palette patterns: <https://uxpatterns.dev/patterns/advanced/command-palette>,
  <https://builtux.com/command-palette-cmdk-ux-architecture-2026>.
- npm registry `latest` versions checked 1 December 2026.
