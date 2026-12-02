# Verb tables — spec (2 December 2026)

## Problem

A learner (the user) is sent Amharic conjugation snippets by a friend — one
verb, a handful of person forms, statement next to "question". They want the
same thing inside Kiku: a page where one verb is laid out clearly enough to see
the pattern and break it down.

This is the gap already listed in `PROJECT_STATUS.md` under "what still does not
exist": *"Fuller grammar reference: parsed examples, register notes, and
contrast pages beyond short item notes."*

## What this is (and is not)

**Is:** a read-only reference surface. Hand-curated content pack → route →
table. No scheduling, no cards, no model calls.

**Is not:**

- a conjugation engine (no generating forms from a root at request time);
- a review deck (one `ReviewCard` per verb would flood the queue);
- a schema change (`ItemForm` can model inflected forms, but this is content,
  not learner state — same call as `common_phrases.py` and `hangul_data.py`);
- a claim that the forms are native-checked (see "Provenance").

## Grammar research (sources in the footer of this doc)

Amharic is the driver; the model must not assume one language's shape.

**Past (perfective)** — suffix on a fixed stem, no prefix:

| Person | Ending | `bäl-` (eat) |
|---|---|---|
| I | -ሁ / -hu | በላሁ belahu |
| you (m.) | -ህ / -h | በላህ belah |
| you (f.) | -ሽ / -sh | በላሽ belash |
| he | — (final -ä) | በላ bela |
| she | -ች / -ch | በላች belach |
| we | -ን / -n | በላን belan |
| you (pl.) | -ችሁ / -chihu | በላችሁ belachihu |
| they | -ኡ / -u | በሉ belu |

Stems ending in a consonant take `-ku/-k/-sh…` (ሄደ → ሄድኩ *hedku*); stems ending
in a vowel take `-hu/-h…` (በላ → በላሁ *belahu*). One suffix set, two surface
variants by stem shape.

**Present / future (imperfective)** — prefix + stem + `-al-` + person ending:

`እ-` I · `ት-` you / she · `ይ-` he / they · `እን-` we
e.g. እበላለሁ *ebelalehu* "I eat / I will eat".

**Questions are intonation, not morphology.** Confirmed in two independent
sources: the statement form *is* the question form, marked by rising pitch (and
the Amharic question mark `፧` in writing). There is an optional spoken particle
`ወይ` / `እንዴ` for emphasis, but it is not a conjugation.

> This corrects the snippet that started this work: the friend's "question"
> column (`bela → belah`, `belach → belash`) is the **2nd person** forms
> (you m. / you f.), not interrogatives. The page states the real rule, so the
> app does not preserve the error.

**Korean is a different grid.** No person marking; the axes are tense
(present/past) and register (polite 해요 / formal 합니다 / casual 반말). The data
model must therefore let each language declare its own rows and columns.

## Data structures

`app/languages/paradigms.py` — types + validation, no content:

```python
@dataclass(frozen=True)
class Axis:
    key: str            # "1s", "past"
    label: str          # "I", "Past"
    hint: str = ""      # optional line under the heading ("-ሁ / -hu")

@dataclass(frozen=True)
class Cell:
    row: str
    column: str
    text: str                 # በላሁ
    transliteration: str = "" # belahu
    gloss: str = ""           # I ate

@dataclass(frozen=True)
class Paradigm:
    slug: str
    infinitive: str
    infinitive_transliteration: str
    citation: str                 # dictionary form: በላ (he ate)
    citation_transliteration: str
    gloss: str
    note: str
    rows: tuple[Axis, ...]
    columns: tuple[Axis, ...]
    cells: tuple[Cell, ...]
    # helpers: cell(row, col), row_pairs()

@dataclass(frozen=True)
class VerbTables:
    language_code: str
    language_name: str
    row_heading: str      # "Person" | "Tense"
    intro: str
    question_note: str
    paradigms: tuple[Paradigm, ...]
```

Content packs: `app/languages/am_paradigms.py`, `app/languages/ko_paradigms.py`.

Registry + validation: `app/learning/paradigm.py` (`tables_for(code)`), which
calls `validate_tables()` at import so a bad pack fails at boot, not in a
template.

`validate_tables()` invariants (also asserted in tests):

1. unique paradigm slugs;
2. unique row keys and column keys within a paradigm;
3. every cell names a declared row and column;
4. every `(row, column)` pair is covered **exactly once** — no holes, no dupes;
5. no empty cell text.

The exactly-once rule is the point: a 8×2 Amharic grid that silently lost a form
is a bug a reviewer would never spot by eye.

## Route and UI

- `GET /<lang_code>/verbs` → `main.verbs` → `app/templates/verbs.html`.
- Words nav group, after Phrasebook: **Verb tables**. Add to the command palette
  `_NAVIGATION` list with keywords `conjugation grammar verb`.
- Page: page-head + `page_help`, a chip row that jumps to each verb, then one
  `surface-card` per verb containing a real `<table>`:
  - `<caption class="sr-only">`;
  - `<th scope="col">` for columns, `<th scope="row">` for the person;
  - each cell: form (with `lang` so the bundled Ethiopic font applies),
    transliteration, gloss;
  - wrapped in the existing `.table-scroll`.
- A closing "Questions" card states the intonation rule.
- No JavaScript. Native tables, native anchors, works without JS.

New CSS: `.verb-table` (+ `.verb-form`, `.verb-translit`, `.verb-gloss`,
`.verb-hint`, `.verb-card`, `.verb-note`), token-based only. Documented on
`/design`.

## Provenance

Every pack is hand-curated starter content, **not native-checked**. The page
says so, matching the phrasebook's wording. Nothing in this feature can set
`native_checked`; corrections arrive through the existing content-report flow
once forms are linked to items (follow-up).

## Audio

Every form is playable. Clips are keyed by content, not position:
`paradigm_<lang>_<sha12>.mp3` from `sha256("<lang>\0<text>")`, built by
`content_audio_filename()` in `app/utils/media.py` (the variant clips now share
that helper). Consequences:

- the same form on two pages shares one file;
- editing a form produces a new hash, so the old clip becomes a normal orphan;
- `POST /api/verbs/audio` takes `{language, slug, row, column}` and resolves the
  cell through the pack — it cannot synthesize arbitrary text;
- the first press generates (~1–2 s) and stores; later presses play instantly;
- `flask generate-paradigm-audio --language am` pre-generates in bulk
  (`--limit`, `--force`, `--dry-run`);
- `all_paradigm_audio_filenames()` feeds `media-audit`, `library-audit`, and
  `media-gc`, so GC never deletes a live clip.

Mobile note: generation happens across a network round trip, which can outlive
the tap gesture. The handler plays stored clips synchronously; after a
generation the status says "Tap play again" if the browser blocked playback.

## Non-goals for v1

- negatives, jussive/imperative, compound tenses;
- link from a review card into the table;
- Korean honorific/irregular classes beyond the five regular verbs;
- a "play the whole table" queue (a batch of 16 generations is slow and costly;
  per-form playback covers training).

## Done means

- `venv/bin/ruff check app config.py run.py tests`
- `venv/bin/python -m pytest -q`
- `/am/verbs` and `/ko/verbs` render at 390px with no horizontal page overflow;
- tests: pack validation, 8-person coverage for every Amharic verb, route 200 for
  both languages, unknown language 404, daily-cap/FSRS untouched.

## Sources

- Wikipedia, *Amharic* (perfect/imperfect affix tables).
- Preply, *Amharic past tense explained* (subject endings, stem classes).
- SpeakFluentli, *Amharic verb tenses* (present-future prefixes, "-al",
  "questions are intonation").
- Gursha, *Amharic verb conjugation* (citation = 3ms past, `ሄደ` full past).
