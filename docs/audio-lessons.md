# Hands-free audio lessons

## Which courses to study

| Course | How it runs | What Kiku adopts |
|---|---|---|
| Rosetta Stone Audio Companion | Downloadable MP3s reinforce the interactive unit. The official guide describes pronunciation, vocabulary, sentence repetition, spoken exchanges, and conversation replay. | Hear a short exchange, practice its pieces, then hear the complete exchange again. [Audio Companion support](https://support.rosettastone.com/audio-companion-faq/) · [Official guide](https://resources.rosettastone.com/support/SF/institutional/pdfs/mp3_audio_companion_guides/ENG.pdf#page=5) |
| Pimsleur | A roughly 30-minute spoken lesson introduces phrases in context and asks the learner to retrieve them aloud at intervals. Reviewed selected it as its audio pick in November 2026. | Make the track self-contained. Pose a prompt, leave time to answer, then play the model. Bring earlier phrases back after intervening tasks. [Pimsleur method](https://www.pimsleur.com/pimsleur-about-us/) · [Reviewed's 2026 comparison](https://www.reviewed.com/lifestyle/best-right-now/best-language-learning-apps) |
| Language Transfer | The learner listens, pauses, reasons through a language pattern, and answers aloud. Some courses are distributed on YouTube and as downloads. | Give one short explanation of a reusable pattern, then ask the learner to make a new sentence with it. [Language Transfer courses](https://www.languagetransfer.org/courses) |
| Talk To Me In Korean | Its beginner IYAGI course uses natural conversations between two speakers, with transcripts and translations. | Give the exchange two distinct voices and keep the dialogue grounded in a situation learners might encounter. [IYAGI beginner course](https://courses.talktomeinkorean.com/iyagi-beginner-listening-in-100-natural-korean-non) |

Pimsleur is the closest fit for a lesson that works from start to finish in
headphones. Rosetta Stone offers a useful model for the pronunciation and
conversation drills inside it. A second-language meta-analysis found that
spaced practice improved learning and that longer gaps helped on delayed tests.
It found comparable results for equal and expanding intervals. Kiku can bring
phrases back later in the track and again in subsequent lessons without
committing to a fixed interval formula. [Kim and Webb, *Language Learning*](https://doi.org/10.1111/lang.12479)

## Kiku's lesson structure

1. Introduce one practical goal and play a short conversation at everyday speed.
2. Explain one useful pattern in English. Model the phrases in the target
   language and leave time for the learner to repeat.
3. Alternate recall and comprehension. Ask for a spoken answer before
   revealing the model and revisit earlier phrases in a different order.
4. Put the learner in one role. Play the other speaker's lines and leave space
   for replies. Finish with the full conversation so the learner can compare.

The Korean café lesson teaches a polite request pattern across coffee, tea,
water, and a receipt. The Amharic sequence builds one conversation skill at
a time. Each lesson gives the learner a final exchange to try from memory
and a chapter to revisit the next day.

1. **Greet a friend.** Say hello, ask a male friend how he is, and answer
   that you're fine. [DLIFLC's Amharic greetings](https://fieldsupport.dliflc.edu/products/amharic/ac_nv_LSK/module8.html)
2. **Greet both friends.** Hear the two familiar forms of “how are you” and
   choose the ending for the person you're addressing. [Bisrat Online Academy's greetings guide](https://bisratacademy.et/guides/amharic-greetings-and-everyday-phrases)
3. **Exchange names.** Introduce yourself with your own name and ask a
   classmate theirs. This brings the addressee distinction back in a different
   part of the question. [Peace Corps Ethiopia's introduction guide](https://www.livelingua.com/peace-corps/Amharic/Amharic%20Peace%20Corps%20Language%20Manual-2015.pdf#page=33) · [Leeds Asylum Seekers' Support Network phrase guide](https://lassn.org.uk/wp-content/uploads/2026/01/L1-Amharic.pdf#page=13)
4. **Order a drink.** Put water, coffee, or tea before a polite request, then
   use the thank-you from the first lesson. [Talk in Amharic's ordering guide](https://talkinamharic.com/order-food-amharic/#Ordering_your_meal)

## Pacing review

The first café draft used the same kind of silence to mean “think,” “speak,”
and “the next line is coming.” I measured about seven tenths of a second of
extra silence at some turns. The revised lesson explains a soft
speaking cue up front and uses it at each response. It also removes
extraneous quiet at clip edges before assembling the conversation. Listening
questions use an explicit “think” instruction and a short beat. Guided
responses play the model immediately after the gap. The final role-play
lets the learner keep their turn in the conversation before hearing the
complete answer.

| Learner action | Pacing in the rendered drafts |
|---|---|
| Echo a model immediately | 3–5 seconds after the cue |
| Recall a line or pair from a prompt | 4–6 seconds after the cue |
| Take a turn in dialogue | 4.5–6.5 seconds after the cue |

The gap is based on reply length and the work involved. Each mode gets a
minimum window, plus a longer allowance for longer recorded replies. The
short echo window comes first because the learner just heard the answer.
Recall and dialogue add time for finding the words. Classroom wait-time
research supports giving learners room to process and shows that context
matters. The ranges above describe the starter drafts. The longer final
introductions prompt has a standard window of 9.5 seconds because it asks for
a greeting, the learner's own name, and a question in one turn. Short, named
chapters give the learner a way to replay one task at a time. [Smith and King on L2 wait time](https://doi.org/10.1016/j.system.2017.05.005) · [Nakata on repeated L2 retrieval](https://doi.org/10.1017/S0272263116000280) · [Rey et al. on segmentation](https://eric.ed.gov/?id=EJ1217373)

To test the pacing with a beginner, play the lesson once without a
transcript. Note where they miss the cue, finish before the model, get cut
off, or need to pause. On the next day, ask them to try the final role-play
before playing the model again. Those observations can guide adjustments
to individual turns and show which phrases the learner retained.

### First listening pass

On December 17, a learner finished **Greet a friend** in one sitting. They
reported that the opening felt easy, the later turns became challenging at
the right pace, and the revised voices sounded good. This is feedback on one
complete listen. Next-day recall, turn-by-turn timing, and pronunciation
accuracy still need their own checks.

The next three lessons keep the progression from listening to repetition,
recall, and dialogue. **Greet both friends** adds the familiar form used with
a woman in its own lesson, so the learner can hear the change within a question
they already know. **Exchange names** brings back that addressee distinction in
a new phrase. **Order a drink** changes the scene and retrieves the thank-you
from the first lesson. The next listening round can record which pace was used,
which replies ran into the model, and whether the learner can do the final
exchange at their next session.

## Render a lesson

With FFmpeg installed, run from the repository root.

```bash
FLASK_APP=run.py venv/bin/python -m flask generate-lesson-audio \
  app/languages/audio_lessons/ko_cafe_01.json audio_output/lessons/ko-cafe-01.mp3

FLASK_APP=run.py venv/bin/python -m flask generate-lesson-audio \
  app/languages/audio_lessons/am_greetings_01.json audio_output/lessons/am-greetings-01.mp3
```

Use a `.wav` destination for a 48 kHz mono PCM editing master. The MP3 is the
smaller listening copy. The renderer applies a fixed gain for each character,
inserts timed silence, and reports chapter timestamps from the rendered audio.

- Add `--dry-run` to validate the script and count clips that need synthesis.
  Add `--timings` to print each speaking window from cue end to model or next
  turn. With the default OpenAI synthesis, the renderer checks the returned
  transcript against the whole line before caching the clip. Exports in the
  same folder reuse generated clips from `.lesson-clips`. A render can
  replace a damaged cache entry when synthesis is enabled.
- A script declares its language (`ko` or `am`), named target phrases, and
  ordered chapters. A step can narrate in English (`say`), play a named
  phrase (`model`), or leave a listening gap in seconds (`pause`). For a
  speaking turn, use `respond` with the expected phrase keys and set its
  `mode` to `repeat`, `recall`, or `dialogue`. Use `"reveal": false` when
  the other speaker should carry on after the learner replies. Set a phrase's
  `voice` to `partner` for the second synthesized dialogue voice.
- Add an `audio` path to a phrase or an English narration step to use your own
  recording. Relative paths resolve from the JSON script. Add `--offline` to
  require supplied recordings or cached clips and disable synthesis.
- Use `cast` to map character names to IDs from the configured voice provider. Assign a
  character with the `voice` field on a phrase or narration step. Supplied
  recordings can use the same character names for level matching. For example,
  give a first friend and a second friend separate voice IDs, then reuse each
  name throughout the conversation.

## Add an export to Kiku

Open **Learn → Audio lessons** in Korean or Amharic. The catalog shows the
lesson order, level, topic, and practice goal. The player jumps between
chapters and downloads the selected version. Kiku remembers where you
stopped and which lessons you marked complete in the same browser. The
**Progress** page also shows the audio curriculum.

Add `--portal` with a lesson slug to the usual export command. For example:

```bash
FLASK_APP=run.py venv/bin/python -m flask generate-lesson-audio \
  app/languages/audio_lessons/ko_cafe_01.json audio_output/lessons/ko-cafe-01.mp3 \
  --portal cafe-order
```

Use the same slug for the WAV to make both downloads available on the same
lesson. The command still writes your standalone export to the path you chose.
It also copies that track and its measured timestamps to the local portal
library under `instance/lesson_audio` by default.

### Give yourself more time to answer

Add `--extra-response-seconds 3` when generating a file to give yourself three
more seconds after every speaking cue. Use a separate output filename and the
same `--portal` slug to make both paces available for playback and download.
The added time is included in the exported audio.

For authors, set `extra_response_seconds` on a script to choose its default
when the CLI flag is omitted. Set `extra_seconds` on one `respond` step if
only that reply needs longer. The catalog accepts optional `curriculum`
metadata with `sequence`, `level`, `topic`, and `goal`.

The Amharic greetings recipe uses `"synthesis": "gemini"` with Aoede for the
guide, Puck for one friend, and the Amharic Assistant for the other. It uses
the existing `GEMINI_API_KEY` to generate uncached WAV clips. The recipe's
`cast_style` keeps delivery directions separate from the spoken text. Renders
in the same folder reuse those WAVs for both response timings and export formats.
The local greetings export uses Flash and Flash-Lite takes of the same cast.
The first Korean recording uses macOS system voices for personal practice.
[Google audio output and voice controls](https://aistudio.google.com/docs/speech-generation) · [macOS Tahoe license, section 2F](https://www.apple.com/legal/sla/docs/macOSTahoe.pdf#page=3)

### Local Amharic release

The portal and `audio_output/lessons/` have both MP3 and WAV copies. The
extra-time files add `-plus-3s` to the base name.

| Lesson | Export base name | Standard | +3 seconds | Cues | MP3 loudness | MP3 true peak |
|---|---|---:|---:|---:|---:|---:|
| 1. Greet a friend | `am-greetings-01` | 3:36 | 4:18 | 14 | −19.95 LUFS | −3.88 dBTP |
| 2. Greet both friends | `am-greetings-02` | 3:17 | 3:50 | 11 | −20.16 LUFS | −4.64 dBTP |
| 3. Exchange names | `am-names-03` | 3:14 | 3:47 | 11 | −19.92 LUFS | −4.50 dBTP |
| 4. Order a drink | `am-cafe-04` | 3:28 | 4:04 | 12 | −20.15 LUFS | −4.14 dBTP |

MP3 loudness uses dual-mono compensation. Sample-level WAV checks confirmed
exactly three extra seconds at each cue and identical audio outside that
inserted silence. The portal serves both formats at both paces, and lists the
four lessons in order on Audio lessons and Progress.

The recording recipe for lesson one is
`audio_output/lessons/amharic-approved-cast/am-greetings-01.json`. Recipes for
lessons two through four are in `audio_output/lessons/amharic-02-04/`. Use
those local recipes with `--offline` to keep the same takes when changing pauses.
For example, this publishes a five-second option for lesson two.

```bash
FLASK_APP=run.py venv/bin/python -m flask generate-lesson-audio \
  audio_output/lessons/amharic-02-04/am_greetings_02.json \
  audio_output/lessons/am-greetings-02-plus-5s.mp3 \
  --offline --extra-response-seconds 5 --portal greet-both-friends --timings
```

Lessons two through four add the Amharic Tutor to the established cast.
Gemini Live supplied most new lines after the speech synthesis quota filled.
Matching the recordings to the script caught incomplete or improvised takes
before assembly. A native-speaker pass on timing, register, and pronunciation
remains open.

YouTube video uploads need a video container. Pair the WAV with a title card or
other visuals and export an MP4. The printed timestamps can be pasted into the
description for chapters. [YouTube file formats](https://support.google.com/youtube/troubleshooter/2888402) · [YouTube chapter requirements](https://support.google.com/youtube/answer/9884579)

## Voice and mix review

The first Amharic draft reused four DLIFLC recordings across both dialogue
roles, including the same take of “hello” for both. The English guide used
macOS Samantha. Across its 20 unique source lines, the narrator measured
about −14.2 to −12.4 LUFS with dual-mono compensation, before the old
renderer processed each fragment with dynamic loudness normalization. The
emailed MP3 measured −18.2 LUFS and −5.0 dBTP. The listener found the
narrator bass-heavy and harsh and had trouble telling the characters apart.
That feedback led to distinct voices and a comparison at matched levels.
[DLIFLC phrase recordings](https://fieldsupport.dliflc.edu/products/amharic/ac_nv_LSK/module8.html)

The updated renderer removes low rumble at 65 Hz and uses a gentle
−2 dB low shelf at 180 Hz on the English guide. It measures a speaker's
speech as a group, applies one fixed gain for that character, and keeps each
line's dynamics. The targets are −20 LUFS dual mono with a −3 dBTP
ceiling and at most +6 dB of makeup gain. The audition is dry so the
voices can be compared directly. For later indoor dialogue, try a quiet
short room impulse on the dialogue only. For an outdoor scene, audition a
quiet ambience bed. Keep the narrator, model repeats, and speaking gaps
clear. [EBU production guidelines](https://tech.ebu.ch/publications/tech3343) · [FFmpeg loudness filter](https://ffmpeg.org/ffmpeg-filters.html#loudnorm)

| Source | Fit for the Amharic cast |
|---|---|
| Google Gemini 3.8 Flash TTS | The existing API key returned two Amharic-accented catalog voices, a low male Assistant and a mid-pitched female Tutor. Both generated WAV samples. Puck is a second male candidate from the general multilingual library. Aoede and Algieba are the English narrator candidates. [Google speech generation and voice catalog](https://aistudio.google.com/docs/speech-generation) |
| Addis AI Voices 2 | Lists 19 Amharic options with gender, style, and previews. Audition this pool for two clearly different Amharic speakers in the same scene. [Addis voice catalog](https://docs.addisassistant.com/docs/capabilities/text-to-speech) |
| ElevenLabs | Eleven v4 lists Amharic support. The v3 language list omits Amharic. Use v4 and audition the chosen voice on the lesson's exact phrases, especially when the voice's source accent differs. [ElevenLabs model and language lists](https://elevenlabs.io/docs/overview/models#eleven-v4) |
| Azure Speech | Offers the Ethiopian Amharic voices Ameha and Mekdes. They provide a male/female pair for an additional comparison. [Azure voice catalog](https://learn.microsoft.com/en-us/azure/ai-services/Speech-Service/language-support#text-to-speech-voices) |

For a pronunciation course, use a native-speaker pass on the exact lines
before committing to a cast. Check how the speakers handle vowel quality,
consonant length, register, and the question endings. A two-person recording
with fluent Amharic speakers is the reference for deciding what the
synthetic candidates should sound like. [Amharic synthesis and gemination research](https://www.isca-archive.org/interspeech_2026/tamiru26_interspeech.html)

The local audition is in `audio_output/lessons/voice-audition/`.
It opens with the original cast at a matched speech level, switches to the
new cast at **0:11**, compares the same reply in three voices at **0:21**,
and plays the alternate English narrator at **0:31**. The WAV source clips
and the audition script are in the same folder.
