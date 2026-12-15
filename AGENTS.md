# AGENTS.md

Kiku is a **local-first language-learning app**: Flask 2.0, SQLAlchemy 1.4,
SQLite by default, server-rendered Jinja, vanilla JS. Python 3.12 in `./venv`.
It currently teaches **Korean** and **Amharic**. Both have FSRS review,
dictionary, phrasebook, script courses, pattern grids, construct lessons, and
the voice teacher; Korean-only surfaces are scenes and Sound Gym. One local
user, no accounts.

## Read first

- `docs/ARCHITECTURE.md` — module map, data model, request flows, invariants.
- `docs/DESIGN.md` — framework decision, tokens, components, IA and a11y rules.
  Live reference at `/design`.
- `docs/PROJECT_STATUS.md` — what is actually working and what is not.
- `docs/architecture/00-decision-2026-11-23.md` — why the teacher, languages,
  and model choices are what they are.
- Open `docs/research/*` only when the task is about vendor/model choice.

## Commands (always from the repo root)

```bash
make test                                  # full pytest suite
venv/bin/python -m pytest tests/test_teacher.py -q
venv/bin/ruff check app config.py run.py tests
venv/bin/python run.py                     # dev server on :5000

FLASK_APP=run.py venv/bin/python -m flask db upgrade
FLASK_APP=run.py venv/bin/python -m flask seed-content
FLASK_APP=run.py venv/bin/python -m flask seed-amharic
FLASK_APP=run.py venv/bin/python -m flask generate-item-audio --language am
FLASK_APP=run.py venv/bin/python -m flask generate-variant-audio --language am
FLASK_APP=run.py venv/bin/python -m flask generate-paradigm-audio --language am
FLASK_APP=run.py venv/bin/python -m flask generate-phrasebook-audio --language ko
FLASK_APP=run.py venv/bin/python -m flask library-audit
FLASK_APP=run.py venv/bin/python -m flask library-dedupe            # dry run
```

`.env` is read at process start. **Restart the server after changing it.**
Never commit `.env`, `*.db`, `backups/`, `audio_output/`, or generated media.

## Layout that carries meaning

| Path | Responsibility |
|---|---|
| `app/models.py` | Core tables (`Item`, `ReviewCard`, `ReviewLog`, `ContentReport`, `PracticeEvidence`, learner state); imports the language and teacher model modules |
| `app/models_language.py` | Language, Script, LevelScale, Course/Deck, ItemForm/ItemGloss, Dictionary, TermCard |
| `app/models_teacher.py` | TeacherSession, TeacherTurn, Drill, DrillAttempt |
| `app/main/` | `main` blueprint: home, content, phrasebook, verbs, patterns, constructs, commands, settings, system, translate, conversations, design |
| `app/learning/service.py` | Review queue, stats, streak, language resolution — every query is language-scoped |
| `app/learning/dictionary.py` | Dictionary search, save-term, review-card handoff |
| `app/learning/phrasebook.py` | Derived phrasebook rows: pack + deck + terms + lookups, register/addressee selection |
| `app/learning/paradigm.py` | Verb-table registry; validates every pack grid at import |
| `app/languages/paradigms.py` | Paradigm/Axis/Cell types; packs in `am_paradigms.py` / `ko_paradigms.py` |
| `app/learning/patterns.py` | Pattern-grid registry + deck-word discovery; packs in `app/languages/*_patterns.py` |
| `app/learning/constructs.py` | Construct registry, generated MCQ practice, check-in payloads; packs in `app/languages/*_constructs.py` |
| `app/learning/evidence.py` | First-attempt `practice_evidence`, 7/30-day due check-ins, Progress summary, quick-win rotation |
| `app/main/commands.py` | Language-scoped command-palette index (navigation, actions, phrases) |
| `app/static/js/command_palette.js` | Global `⌘K` palette: fetch index, fuzzy match, recents, keyboard/a11y |
| `app/learning/audit.py` | Read-only library/audio audit and the phrase dedupe plan |
| `app/services/teacher.py` | Teacher engine, provider adapter, tool router, drill grading |
| `app/teacher/routes.py` | Teacher HTTP/API surface and page |
| `app/languages/` | Content packs and seeders (`ko` legacy, `am`), curated variants, `common_phrases.py` |
| `app/utils/text.py` | The one normalization/similarity/script helper |
| `app/templates/`, `app/static/js/` | Server-rendered UI; one JS file per page |

Do not create per-language tables. One `item` table with `language_id` is a
load-bearing decision because FSRS is keyed by `(user, item, skill)`.

## Invariants

- **Language scoping:** any new content query filters `Item.language_id` (or
  joins through it). Use `available_cards(..., language_id=...)`; never
  `Item.query` without a scope in learner-facing code.
- **Column names:** `item.target_text`, `item.gloss`, `item.transliteration`,
  and `phrase.source_text` / `phrase.target_text` are canonical. Never
  reintroduce `korean` / `english` / `korean_text` columns.
- **Language URLs:** every learner page is `/<lang_code>/...`; `g.language` is
  set by the URL preprocessor and `url_for` fills `lang_code` automatically.
  API routes stay unprefixed and resolve language from the learner.
- **Review scheduling:** teacher/drill paths may create a `ReviewCard`, but
  never call `apply_rating` to fabricate a review. Only the review page grades.
- **Practice evidence:** construct use tasks record first-attempt evidence in
  `practice_evidence`, never in FSRS tables; `day7`/`day30` check-ins are
  server-graded and idempotent per attempt key. Pattern-grid practice is
  client-side (`localStorage`) only.
- **Teacher:** the OpenAI key stays server-side; tools are allowlisted; drill
  item IDs are intersected with the session's language; raw audio is never stored.
- **Content corrections:** capture into `content_report` with a snapshot of what
  was shown; triage through the CLI. Never auto-rewrite item text or audio from
  a report, and never infer `native_checked` from a model.
- **TTS:** `gpt-audio-1.5` must *read* the text. Keep the literal-read guard in
  `generate_audio`; a conversational reply or doubled read is a bug, not audio.
- **Phrasebook is derived:** it reads `Item`, `Phrase`, `TermCard`, and
  `common_phrases.py`; it never writes content or creates review cards. Keep
  its queries language-scoped and its pack audio in `media-audit`/`media-gc`.
- **Migrations:** never edit an applied migration. SQLite cannot batch-rebuild
  `phrase`/`item` while rows reference them with FKs on — use plain nullable
  `ADD COLUMN`, and add an old→new test that seeds referencing rows.
- **Provider boundary.** OpenAI is the default provider; the Gemini Live
  teacher adapter exists behind `TEACHER_PROVIDER=gemini_live`. Do not add
  another provider/model without an explicit ask.

## Where does this change go?

| Change | Do |
|---|---|
| New learner page | `app/main/` (or the owning blueprint) route under `/<lang_code>/` + template + JS + nav link + test |
| Review/queue logic | `app/learning/service.py`, then tests in `tests/test_learning_loop.py` |
| Dictionary/library | `app/learning/dictionary.py`, `app/main/content.py`, `templates/library.html`, `templates/_find_words.html` |
| Phrasebook | `app/languages/common_phrases.py` + `app/learning/phrasebook.py` + `app/main/phrasebook.py` + `templates/phrasebook.html` + `js/phrasebook.js` |
| Verb table / conjugation | `app/languages/<code>_paradigms.py` + `app/learning/paradigm.py` + `app/main/verbs.py` + `templates/verbs.html` + `js/verbs.js` |
| Pattern grid / reading matrix | `app/languages/<code>_patterns.py` + `app/learning/patterns.py` + `app/main/patterns.py` + `templates/patterns.html` + `js/patterns.js` |
| Construct lesson / word-building rule | `app/languages/<code>_constructs.py` + `app/learning/constructs.py` + `app/main/constructs.py` + `templates/construct_*.html`, `_construct_use_task.html` + `js/constructs.js`, `use_task.js`, `use_task_state.js` |
| Use check-ins / speaker reports | `app/learning/evidence.py` + `app/main/constructs.py` + `app/main/content.py` + `app/learning/cli.py` (`construct-audit`, `content-reports`) |
| Command palette | `app/main/commands.py` + `templates/base.html` + `js/command_palette.js` + `css/style.css` |
| Audio audit/cleanup | `app/learning/audit.py`, `app/learning/cli.py`, `app/utils/media.py` |
| Teacher behavior/tool | `app/services/teacher.py` (`TOOL_SCHEMAS` + handler + `TOOL_HANDLERS`), route if new HTTP surface |
| New language | `app/languages/<code>_content.py` + `seed.py` + CLI; no core edits |
| New table | matching `models_*.py`, import in `app/models.py`, migration, CI table list |
| New prompt/model | `app/services/translation.py` or `teacher.py`; keep provider/model in config |

## UI conventions

- `base.html` owns the single `<h1>` (brand) and the `<main>` landmark. Page
  titles are `<h2>`; sections are `<h3>`.
- Use semantic tokens (`--primary`, `--surface`, `--space-*`, `--radius-*`,
  `--text-*`). Never add a new raw hex value; see `docs/DESIGN.md`.
- Reuse the existing classes: `page-head` (title + `?` help), `surface-card`,
  `help-tip` (native `<details>`), `empty-state`, `chip-row`, `learn-meta`.
- Home is Today. Look up lives at `/<lang>/translate` (the route keeps its old
  name). The Words group is Look up / Phrasebook / My terms: the phrasebook is
  the reference view, “My terms” is the saved-term library. Keep both on Today.
- Header groups are Learn / Practice / Words / Settings. Do not go back to a
  flat list of eight links. The global `⌘K` / `Ctrl+K` command palette is the
  escape hatch; keep its trigger in the header and its index language-scoped.
- Prefer an existing component and add it to `/design` when you introduce one.
- Every control needs a visible `<label>` or `aria-label`; every icon button
  needs a name. Keep the skip link and the global focus-visible ring.
- The primary nav collapses at 900px via `#nav-toggle`; test a new nav item at
  390px before shipping.
- Bump the `?v=` query on changed CSS/JS includes so Chrome does not test a
  stale asset.

## Workflows

**Add a language**
1. Add items/script data under `app/languages/`.
2. Seed `Language`, `LanguageScript`, `Course`, `Deck`, `Item`, `ItemForm`,
   `ItemGloss`, `DeckItem`, then `ensure_review_cards(user, language_id)`.
3. Add capability flags for script/teacher/scenes surfaces; settings derives
   active languages from `Language.is_active`. Scope every new query; run tests.
4. Do not claim speech support unless the provider actually supports the language.

**Change the teacher**
1. Prefer adding a tool to the existing allowlist over widening the prompt.
2. Validate args with Pydantic, scope item IDs to the session, persist the turn.
3. Add a fake-provider test in `tests/test_teacher.py`; never call the live API
   in tests.

**Change the schema**
1. Expand with nullable columns → backfill → dual-write → contract, in separate
   releases.
2. Add an old→new migration test with real referencing rows.
3. Update `.github/workflows/ci.yml` expected tables if you add one.

## Done means

- `venv/bin/ruff check app config.py run.py tests` passes.
- `venv/bin/python -m pytest -q` passes.
- A migration change upgrades a **fresh** DB and a **seeded legacy** DB.
- A new page has a smoke test; a new tool has a fake-provider test.
- Node contract tests pass (`node --test tests/js/*.test.js`) when JS helpers change.
- `docs/PROJECT_STATUS.md` reflects any user-visible change.
- Live API checks are manual and budgeted; ask before spending beyond cents.
