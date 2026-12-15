# Architecture

Current as of 14 December 2026. This is the map; `AGENTS.md` is the working
contract, `docs/PROJECT_STATUS.md` is the honest state, and
`docs/architecture/00-decision-2026-11-23.md` is the decision record.

## Shape

```
Browser (Jinja + vanilla JS)
   │  forms / fetch + CSRF
   ▼
Flask blueprints
   ├─ main        /<lang>/, dictionary, phrasebook, verbs, patterns, constructs, library, settings, translate, command-index, PWA, /design
   ├─ learn       /learn, /learn/review, /learn/fidel, /learn/hangul, scenes
   ├─ onboarding  /welcome
   └─ teacher     /<lang>/learn/teacher, /api/teacher/*
   │
   ├─ app/learning   review queue, FSRS, stats, scenes, dictionary, phrasebook, verb tables, pattern grids, construct lessons, practice evidence
   ├─ app/languages  content packs + seeders (common phrases, variants, paradigms, patterns, constructs)
   ├─ app/services   AI clients, translation, audio, speech, teacher engine
   └─ app/utils      text, media, retries, rate limits, schemas
   ▼
SQLAlchemy / SQLite (Postgres-ready)
```

One process, one database, one local user. No worker queue, no websocket server
of our own. The browser talks to OpenAI directly for the voice teacher; Flask
only mints the session and serves tools.

## Data model

### Language-neutral core

```
language ──< language_script >── script
   │
   ├──< level_scale
   ├──< course ──< deck ──< deck_item >── item
   │                                          │
   │                                          ├──< item_form   (script, text, translit, audio)
   │                                          ├──< item_gloss  (lang, translation)
   │                                          └──0..1 dictionary_entry ──< dictionary_sense
   │
   └──< term_card >── user
```

- `item` is one learnable unit for any language. `item_type` is
  `lexeme | chunk | grammar | sentence`.
- `item_form` is where written forms live: citation, inflected, variant. A form
  carries a script, normalized text, transliteration scheme, and audio.
- `item_gloss` is a meaning in a UI language. `english` is not a column.
- `dictionary_entry`/`dictionary_sense` are the browseable lexicon;
  `term_card` is the learner's saved copy with context.

### Learner state

- `review_card` is FSRS state for `(user, item, skill)`. Shape is unchanged
  from the Korean-only app; language is implied by the item.
- `review_log` is append-only history.
- `term_card` is the personal library. Saving a term also ensures a review card.
- `content_report` is a learner-flagged correction with a snapshot of what was
  shown. Triage is manual and never rewrites content automatically. It can
  target `surface="construct"` with nullable `construct_slug`, `pair_index`,
  and `attribution`.
- `item.review_status` records provenance: `unchecked` or `native_checked`.
- `can_do_artifact`, `scene_session`, `speech_attempt` are learner evidence.
- `practice_evidence` is first-attempt evidence for construct sentence tasks
  and delayed check-ins (`surface`, `slug`, `task_id`, `stage` = `learn` /
  `day7` / `day30`, `passed`); it is separate from FSRS state and immutable
  per `(user, language, surface, slug, task_id, stage)`.

### Teacher

```
teacher_session ──< teacher_turn
       │
       └──< drill ──< drill_attempt ──0..1 review_card
```

`teacher_session.provider` names the adapter; `provider_session_id` is opaque.
Raw audio is never persisted.

## Column names

`item.target_text`, `item.gloss`, and `item.transliteration` are the canonical
names for target text, English gloss, and romanization. `phrase.source_text`
and `phrase.target_text` are canonical. The old `korean`/`english`/`korean_text`
columns were renamed in migration `20261123_0014`; do not reintroduce them.

## Request flows

All learner pages live under `/<lang_code>/` (`ko` or `am`). A URL value
preprocessor resolves the language into `g.language`; `url_for` automatically
fills `lang_code` from `g`. Unprefixed legacy paths (`/learn`, `/settings`, …)
301-redirect to the active language. API routes stay unprefixed and resolve the
language from the learner.

### Review

`GET /<lang>/learn` → `current_language(user)` → `ensure_review_cards(user, language)`
→ `stats(user, language)` → `learn_today.html`.
`GET /learn/review` → `next_due_card(user, language)` → reveal → POST rating →
`apply_rating` → `ReviewLog`.

New cards are capped by `NEW_CARDS_PER_DAY`; due reviews always come first.
Gendered Amharic items (`… (to a man/woman/group)`) and register alternates from
`app/languages/variants.py` also render an **Other ways to say it** block from
`review_variants(item, language_code)`, so every review shows the curated forms,
not just the one the card happened to pick.

Alternate forms use stored audio, never browser speech synthesis: gendered forms
are real items and use `item.audio_path`; curated register forms use a stable
`variant_<lang>_<hash>.mp3`. `flask generate-variant-audio` pre-generates them;
`POST /api/variants/audio` generates one missing form on demand after checking it
belongs to the card. `media-audit`/`media-gc` count existing variant files as
referenced.

### Teacher (voice)

```
Start → getUserMedia → RTCPeerConnection + oai-events channel → SDP offer
Flask POST /api/teacher/sessions
  → create TeacherSession (pending)
  → POST /v1/realtime/calls (multipart sdp + session config)
  → answer SDP, provider call id, status=active
Browser audio + transcript events
  → function_call_arguments.done
  → POST /api/teacher/tools/<name>  (allowlisted, language-scoped)
  → conversation.item.create(function_call_output) + response.create
End → POST /api/teacher/sessions/<id>/end → debrief
  → POST /api/teacher/drills/<id>/attempt → DrillAttempt + ReviewCard
```

Tools: `get_due_items`, `lookup_dictionary`, `create_drill`,
`add_term_to_library`, `log_attempt`, `end_session_summary`.

### Dictionary

`/dictionary?q=` → `search_items(language_id, q)` → save POST →
`save_term` → `TermCard` + `ReviewCard` for the item's default skill.
The teacher's `add_term_to_library` calls the same function.

### Translation

`POST /api/translate` → `translate_text_with_romanization(text, target_code,
addressee, register)` → script validation (Hangul for `ko`, Ethiopic for `am`) →
`generate_audio` → `Phrase` with source/target ids, `target_text`,
`target_transliteration`, `addressee`, and `register` → JSON with `target_text`,
`romanization`, `addressee`, `register`, and `target_lang`.

The romanization is generated in the same model call as the translation (Revised
Romanization for Korean, a simple Latin transliteration for Amharic). It is a
reading guide, not a pronunciation grade, and the field is optional: a response
without it still saves the translation.

For Amharic, `addressee` is `male`, `female`, `group`, or `any`. The prompt uses
the matching second-person forms; `any` asks for both when the phrase has a
gender contrast. The value is stored on the phrase and shown in the library.

Every language can also set `register`: `casual`, `polite`, or `formal`.
Korean defaults to `polite` (해요) and offers formal (합니다) and casual (반말);
Amharic defaults to `formal` (እርስዎ) and offers everyday (አንተ/አንቺ). The chosen
speech level changes the prompt, the cache key, and the saved phrase. The API
accepts `register` (the internal field is `formality`; both names validate),
and values the target language does not offer are clamped to its default. A
language with no register choices stores no register label. Migration `0020`
labels pre-formality Amharic phrases as `casual`; Korean legacy rows stay
unrecorded and are shown without a register line.

`GET /<lang>/translate?phrase=<uuid>` is the canonical, replay-free URL for a
saved result: it renders the phrase (text, romanization, addressee, register,
audio) from SQLite and never calls the model or generates audio. Look up pushes
this URL into history after a successful request, so Back and Forward move
between results at no cost. The old `?q=…&run=1` header shortcut stays a
one-shot and is replaced by the phrase URL when it succeeds.

`generate_audio` uses `gpt-audio-1.5` with a `<read>` contract and rejects
conversational output whose transcript does not match the input, including a
transcript that is the same text read twice.

The Phrasebook (`/<lang>/phrasebook`) is a derived read model, not a table.
`app/learning/phrasebook.build_rows` merges `common_phrases.py`, `Item`,
`Phrase`, and `TermCard` by normalized English meaning; `select_form` applies
the register/addressee lens. It never writes content or creates review cards,
and every query is language-scoped.

Verb tables (`/<lang>/verbs`) are a static, hand-curated read model too.
`app/languages/{am,ko}_paradigms.py` hold `Paradigm` objects; each declares its
own rows and columns because the languages disagree about the grid (Amharic:
person × tense; Korean: tense × register). `app/learning/paradigm.py` registers
them and runs `validate_tables` at import, which requires every `(row, column)`
pair to be covered exactly once. The page renders the declared axes; it makes
no model calls and creates no cards.

Pattern grids (`/<lang>/patterns`) are the reading-script counterpart:
`app/languages/{am,ko}_patterns.py` declare row × column matrices (Amharic:
fidel consonant family × seven vowel orders; Korean: initial consonant × basic
vowel) plus words that can be built from their cells.
`app/learning/patterns.py` validates every pair and checks each word spells its
listed cells in order; the route adds language-scoped deck items whose whole
spelling fits the grid (read-only query, no cards, no model calls). Practice is
client-side (`patterns.js`) with solved words stored in `localStorage`; stored
deck audio is reused when an item has a clip, never synthesized at request
time.

Construct lessons (`/<lang>/constructs`) teach one productive rule at a time:
`app/languages/{am,ko}_constructs.py` declare marker/position pairs (Amharic
`-ም` question-word indefinites; Korean `-도` “also/too”) plus explanation,
notes, checks, sentence-frame `uses` tasks, and two delayed `checkins` tasks.
`app/languages/constructs.py` validates pairs (`base + marker = result`),
checks, task tiles, and honest provenance fields. `app/learning/constructs.py`
registers packs and generates the deterministic MCQ practice; `constructs.js`
runs MCQ practice while `use_task.js` + `use_task_state.js` run one-tap
sentence frames (also on Today’s quick win and check-ins).

`POST /<lang>/constructs/<slug>/attempt` grades a tile server-side, records
`practice_evidence`, and returns the full sentence + explanation.
`app/learning/evidence.py` stores first-attempt evidence (`learn`, `day7`,
`day30`), derives due check-ins and quick-win rotation, and feeds the separate
Use check-ins section on Progress. Today surfaces due check-in links and a
30-second quick win. Construct practice never creates review cards or logs and
makes no model calls. Speaker provenance uses pack fields plus optional
`/static/audio/` recordings; corrections flow through `ContentReport`
(`surface="construct"`) and `flask construct-audit`. Languages without a pack
404, and the Learn nav / command palette hide the link via `has_constructs`.

## Language support

| Capability | Korean (`ko`) | Amharic (`am`) |
|---|---|---|
| Review deck | 30 items | 70 items |
| Script course | Hangul `/learn/hangul` | Fidel `/learn/fidel` |
| Dictionary / terms | yes | yes |
| Phrasebook | 31 pack phrases + deck/lookups | deck/lookups + gendered forms |
| Verb tables | 5 verbs × 2 tenses × 3 registers | 5 verbs × 2 tenses × 8 persons |
| Pattern grid | 14 consonants × 10 vowels + 12 words | 3-row starter + full 33×7 fidel grid |
| Construct lessons | `-도` “also/too” (5 pairs, 3 use tasks, 2 check-ins, 16 MCQ checks) | `-ም` indefinites (5 pairs, 3 use tasks, 2 check-ins, 16 MCQ checks) |
| Pre-generated audio | all 30 items; 84 pack clips via CLI | all 70 items |
| Scenes | 4 | no |
| Voice teacher | yes (OpenAI Realtime default) | yes (auto-detect transcription; quality unverified) |
| Speech checks | transcript-based | disabled |
| Translation | yes | yes |

Language resolution lives in `app/learning/service.current_language()`: user
preference → `ko` fallback. Content packs should not edit core routes.

## Frontend

- Jinja templates extend `base.html`; one JS file per page under
  `app/static/js/` (plus shared pure helpers such as `use_task_state.js`),
  included via `{% block scripts %}`.
- The global command palette (`command_palette.js`) loads
  `/api/command-index?lang=<code>` once and does local matching. The phrasebook
  and command index both derive from `app/learning/phrasebook.py`; neither
  writes content or review cards.
- CSRF: meta tag `csrf-token`; JSON POSTs send `X-CSRFToken`. Pages with forms
  use `csrf_token()`.
- `mic` requires localhost or HTTPS.
- `active_language` is injected by a context processor; use it for language
  labels and `lang`/TTS attributes (`app/utils/text.py` has the maps).
- No build step. Keep JS dependency-free.

## Testing

- `tests/conftest.py` creates a throwaway SQLite file per test and a fake
  OpenAI client; no network, no key.
- Provider behavior is tested with fakes. The live path is manual and budgeted.
- Migration tests build an old DB with real referencing rows, upgrade, assert
  the backfill, then downgrade.
- CI lints, migrates an empty DB, asserts the table set, and runs pytest.

## Known structural debt

1. **Content is starter-depth.** Amharic needs native review and audio review;
   fidel and construct lessons need native audio/speaker checks; scenes are
   Korean-only.
2. **No accounts.** Every feature assumes the single local user.
3. **Amharic ASR/TTS quality is unverified/provider-limited**; do not enable
   speech checks or claim pronunciation feedback.
4. **Korean-only surfaces remain** (scenes, Hangul, Sound Gym, conversations).
   The live Teacher is the exception: its prompt, transcription, and items are
   language-scoped, so it runs in Korean and Amharic.
   They redirect for Amharic, but are not yet generalized.
5. **Onboarding is generic**, but the goals/experience wording and first-word
   choice still need language-specific packs beyond Korean and Amharic.
