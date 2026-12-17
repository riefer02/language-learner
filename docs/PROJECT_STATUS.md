# Project Status — 17 December 2026

**Verdict:** a working local-first, single-user alpha for **Korean** and
**Amharic**: FSRS review, dictionary and phrasebook, script bootcamps, pattern
grids, construct lessons with real-use tasks and 7/30-day check-ins, verb
tables, and a real-time voice teacher. Not ready for public use: no accounts,
no phoneme-level pronunciation scoring, Amharic speech quality is unverified,
and content is starter depth until native-checked.

Current map: [`ARCHITECTURE.md`](ARCHITECTURE.md).
UI system: [`DESIGN.md`](DESIGN.md).
Decisions: [`architecture/00-decision-2026-11-23.md`](architecture/00-decision-2026-11-23.md).

## What works today

- **Review core:** 30 Korean + 70 Amharic starter items with generated clips,
  FSRS-6 scheduling, 1–4 grading, review log, 3/10/25-minute sessions, and a
  10-new-card/day cap.
- **Words and reference:** translation/lookup with saved-result URLs and audio,
  dictionary, My terms tabs, derived Phrasebook with register/addressee lens,
  and hand-curated Verb tables (5 verbs per language; Amharic person × tense,
  Korean tense × register) with per-form audio.
- **Script courses:** Hangul (7 lessons, 88 drills) and Fidel (6 lessons);
  Pattern grid (`/<lang>/patterns`) for Amharic fidel and Korean syllable
  blocks, with Explore/Practice and per-grid `localStorage` progress.
- **Construct lessons (`/<lang>/constructs`):** one productive rule per lesson
  (`-ም` indefinites, `-도` “also/too”), rule/pair formulas, 16 generated MCQ
  checks, 3 one-tap sentence-frame **Use it** tasks, and 2 fresh delayed
  check-in tasks. Server grading records first-attempt `practice_evidence`
  (`learn`, `day7`, `day30`); Today shows a quick win and due check-ins;
  Progress reports check-ins separately from FSRS delayed recall.
- **Speaker provenance:** construct lessons carry `source`, `review_state`,
  `speaker`, `reviewed_on`, optional real audio paths, and the existing
  `content_report` path supports `surface="construct"` with attribution;
  `flask construct-audit` lists review state.
- **Voice teacher:** OpenAI Realtime by default (Korean and Amharic), short
  turns, live transcript, translation/suggested-reply coach, allowlisted tools,
  and post-call drills → review cards. An optional Gemini Live adapter exists
  behind `TEACHER_PROVIDER=gemini_live`. Amharic transcription uses auto-detect
  and its quality is unverified.
- **Korean-only:** 4 scripted mission scenes (can-do artifacts) and Sound Gym
  (11 perception + 8 production prompts, transcript-based speech checks).
- **Hands-free audio:** Audio lessons under Learn plays locally published
  Korean and Amharic tracks with chapter seeking and MP3/WAV downloads.
  The curriculum lists lesson goals and order, remembers playback position,
  and shows self-marked completion on Progress in the same browser.
  `flask generate-lesson-audio --portal` registers exports with configurable
  speaking time. The renderer supports named casts and fixed per-speaker
  mastering gain. The four-lesson Amharic sequence covers greetings addressed
  to men and women, exchanging names, and ordering a drink. All four lessons
  have standard and +3-second exports. A full listening pass of the first
  lesson found the move from easy repetition to harder dialogue well paced.
  See [the format and listening notes](audio-lessons.md#first-listening-pass).
- **Platform:** command palette, onboarding, progress view, reminders/PWA,
  local single user, seeding/audio/audit/dedupe/content-report CLI commands,
  append-only `Event` metrics, security headers/CSRF/rate limits.
- **Verification:** 511 tests pass, ruff clean, Node contract tests pass; CI
  migrates an empty DB and asserts schema, pytest runs offline with fakes.

## What still does not exist

- Real accounts, sessions, OAuth, per-user isolation, and Postgres/multi-worker
  deployment (single local user and SQLite only).
- Phoneme-level pronunciation scoring, prosody feedback, calibrated L2 ASR, and
  reliable Amharic speech checks (current checks are transcript-based, Korean
  only).
- Native-speaker-reviewed content pipeline/queue; starter decks, phrases,
  fidel/hangul items, verb tables, and construct lessons are not native-checked.
- Adaptive placement/mastery modeling, branching scenes, additional scenes,
  offline review queue, and saving a phrasebook row directly to review.
- Grammar reference beyond verb tables and construct lessons. The audio
  curriculum is at starter depth with four Amharic lessons and one Korean lesson.
- Per-user TTS/speech budget controls beyond daily/session caps.
- Cron/HTTPS deployment for reminder delivery.

## Top risks

1. **Content trust:** starter content and reel-derived examples await speaker
   checks; `content_report`/`construct-audit` exist but native review is manual.
2. **Single-user local mode:** no account isolation; Postgres/Redis/multi-worker
   setup is still ahead.
3. **Amharic speech gap:** provider transcription/TTS quality is unverified;
   keep speech claims honest and pre-generated audio checked.
4. **Measurement:** transcript matching is evidence, not pronunciation grading;
   check-ins are self-paced first-attempt evidence, not a proficiency score.
5. **Reminder delivery** needs a cron worker and HTTPS in production.

## Where to go next

- [`ARCHITECTURE.md`](ARCHITECTURE.md) · [`DESIGN.md`](DESIGN.md) · [`README`](../README.md) · [`AGENTS`](../AGENTS.md)
- [`docs/README.md`](README.md) — full docs index
- [`verb-tables-spec-2026-12-02.md`](verb-tables-spec-2026-12-02.md)
- [`architecture/00-decision-2026-11-23.md`](architecture/00-decision-2026-11-23.md)
- [`research/02-learning-science.md`](research/02-learning-science.md),
  [`research/03-korean-pedagogy.md`](research/03-korean-pedagogy.md),
  [`research/09-ethiopian-languages.md`](research/09-ethiopian-languages.md)

**Immediate next steps:** run `flask db upgrade` before serving existing DBs
(migration `20261214_0021` adds `practice_evidence` and construct report
columns); get native-speaker checks on construct lessons and core items; add
delayed transfer evidence over real use; then accounts + Postgres and a small
alpha cohort.

The next audio review is a listening pass on Amharic lessons two through four.
Record the pace used and any turn where the model comes in too early, then try
the final chapter from memory at the next session. Native-speaker review of the
exact Amharic recordings is pending.

## Recent milestones

- **17 Dec 2026:** Published the hands-free Amharic sequence with named
  chapters, two response paces, and local curriculum progress. Checked WAV
  timing at all 48 speaking cues across the four lessons and verified the
  portal's playback and downloads. Completed the first listener pass.
- **15 Dec 2026:** Application-dashboard shell: sticky topbar with global
  Look up + `⌘K`, persistent left sidebar with flat Learn/Practice/Words/
  Settings sections (off-canvas drawer below 960px), 12-column Today board,
  Phrasebook control rail + category board, two-column Look up, card grids on
  My terms; compact page headers; `ASSET_VERSION` `20261215r11`.
- **14 Dec 2026:** Pattern grid + construct lessons + real-use sentence tasks,
  speaker provenance/correction flow, and 7/30-day `practice_evidence`
  check-ins on Today/Progress; migration `20261214_0021`; `ASSET_VERSION`
  `20261214r11`; 494 tests.
- **2 Dec 2026:** Verb tables + cached paradigm audio.
- **1 Dec 2026:** Phrasebook, command palette, and library audit.
- **26 Nov 2026:** Multilingual core, Amharic teacher, teacher hardening,
  optional Gemini Live adapter, formal/register and audio improvements.

Older dated release notes were pruned to keep this file current; use git
history for the full chronology.
