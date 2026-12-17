"""Render an authored, hands-free lesson to one audio track."""

import hashlib
import json
import math
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import wave
from array import array
from dataclasses import dataclass
from pathlib import Path
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field

from app.languages.audio_lessons import MAX_EXTRA_RESPONSE_SECONDS, Curriculum
from app.services.audio import generate_audio
from app.services.lesson_gemini import generate_lesson_wav

SAMPLE_RATE = 48_000
SAMPLE_BYTES = 2
FLOAT_BYTES = 4
TURN_GAP = 0.35
CHAPTER_GAP = 1.0
CUE_SECONDS = 0.12
EDGE_PADDING = 0.075
EDGE_FLOOR = 10 ** (-75 / 20)
SPEECH_LUFS = -20
TRUE_PEAK_LIMIT = -3
MAX_BOOST_DB = 6
PCM_INPUT = ("-f", "f32le", "-ar", str(SAMPLE_RATE), "-ac", "1", "-i", "pipe:0")
SpokenText = Annotated[str, Field(min_length=1, max_length=180)]
Character = Annotated[str, Field(pattern=r"^[a-z][a-z0-9_-]{0,39}$")]
PracticeMode = Literal["repeat", "recall", "dialogue"]
# Each mode has a minimum gap and a preparation allowance before speaking.
RESPONSE_TIMING = {"repeat": (3, 1.4), "recall": (4, 2.6), "dialogue": (4.5, 3)}


class LessonData(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class Narration(LessonData):
    say: SpokenText
    voice: Character = "guide"
    audio: Path | None = None


class Phrase(LessonData):
    text: SpokenText
    voice: Character = "lead"
    audio: Path | None = None


class ModelLine(LessonData):
    model: str


class Pause(LessonData):
    pause: float = Field(gt=0, le=30)


class Practice(LessonData):
    respond: list[str] = Field(min_length=1, max_length=3)
    mode: PracticeMode
    reveal: bool = True
    extra_seconds: float = Field(default=0, ge=0, le=MAX_EXTRA_RESPONSE_SECONDS)


class Chapter(LessonData):
    title: str = Field(min_length=1)
    steps: list[Narration | ModelLine | Pause | Practice] = Field(min_length=1)


class Lesson(LessonData):
    title: str = Field(min_length=1)
    language: Literal["ko", "am"]
    curriculum: Curriculum | None = None
    extra_response_seconds: int = Field(default=0, ge=0, le=MAX_EXTRA_RESPONSE_SECONDS)
    synthesis: Literal["openai", "gemini"] = "openai"
    cast: dict[Character, Annotated[str, Field(min_length=1)]] = Field(default_factory=dict)
    cast_style: dict[Character, Annotated[str, Field(min_length=1, max_length=350)]] = Field(
        default_factory=dict
    )
    phrases: dict[str, Phrase]
    chapters: list[Chapter] = Field(min_length=1)


@dataclass(frozen=True)
class Speech:
    text: str
    language: str
    voice: str
    recording: Path | None
    character: str
    synthesis: str
    style: str | None

    def source(self, cache: Path, model: str) -> Path:
        if self.recording is not None:
            return self.recording
        fields = [model, self.language, self.voice, self.text]
        if self.synthesis == "gemini":
            key = ["gemini-wav", *fields, self.style]
            extension = "wav"
        else:
            key = ["verified-script", *fields]
            extension = "mp3"
        digest = hashlib.sha256(json.dumps(key).encode()).hexdigest()
        return cache / f"{digest}.{extension}"


@dataclass(frozen=True)
class Response:
    models: tuple[Speech, ...]
    mode: PracticeMode
    reveal: bool
    extra_seconds: float


def load_lesson(path, *, guide_voice, lead_voice, partner_voice):
    lesson = Lesson.model_validate_json(path.read_bytes())
    defaults = {"guide": guide_voice, "lead": lead_voice, "partner": partner_voice}
    voices = lesson.cast if lesson.synthesis == "gemini" else {**defaults, **lesson.cast}

    def speech(text, language, character, recording):
        if recording is not None:
            recording = (path.parent / recording).resolve()
            if not recording.is_file():
                raise ValueError(f"Missing recording: {recording}")
        elif character not in voices:
            raise ValueError(f"Add a cast voice or recording for {character!r}")
        return Speech(
            text, language, voices.get(character, character), recording, character,
            lesson.synthesis, lesson.cast_style.get(character),
        )

    def model_line(name, chapter_title):
        phrase = lesson.phrases.get(name)
        if phrase is None:
            raise ValueError(f"{chapter_title}: unknown phrase {name!r}")
        return speech(phrase.text, lesson.language, phrase.voice, phrase.audio)

    chapters = []
    for chapter in lesson.chapters:
        steps = []
        for step in chapter.steps:
            if isinstance(step, Pause):
                steps.append(step.pause)
            elif isinstance(step, Narration):
                steps.append(speech(step.say, "en", step.voice, step.audio))
            elif isinstance(step, ModelLine):
                steps.append(model_line(step.model, chapter.title))
            else:
                models = tuple(model_line(name, chapter.title) for name in step.respond)
                steps.append(Response(models, step.mode, step.reveal, step.extra_seconds))
        if not any(isinstance(step, Speech) for step in steps):
            raise ValueError(f"{chapter.title}: add at least one spoken line")
        chapters.append((chapter.title, steps))
    return lesson, chapters


def speech_clips(chapters):
    clips = set()
    for _, steps in chapters:
        for step in steps:
            if isinstance(step, Speech):
                clips.add(step)
            elif isinstance(step, Response):
                clips.update(step.models)
    return clips


def _ffmpeg(*args, pcm=None):
    result = subprocess.run(
        ["ffmpeg", "-nostdin", "-hide_banner", "-v", "error", "-xerror", *args],
        check=False,
        capture_output=True,
        input=pcm,
        timeout=300,
    )
    if result.returncode:
        raise ValueError(result.stderr.decode(errors="replace").strip())
    return result


def _decode_voice(path, language):
    filters = "aformat=sample_fmts=flt:channel_layouts=mono,highpass=f=65"
    if language == "en":
        filters += ",lowshelf=f=180:g=-2"
    pcm = _ffmpeg(
        "-i", str(path), "-vn", "-ac", "1", "-ar", str(SAMPLE_RATE),
        "-af", filters, "-f", "f32le", "pipe:1",
    ).stdout
    samples = array("f", pcm)
    if sys.byteorder == "big":
        samples.byteswap()
    peak = max(map(abs, samples), default=0)
    threshold = max(EDGE_FLOOR, 0.004 * peak)
    start = next((i for i, sample in enumerate(samples) if abs(sample) > threshold), None)
    if start is None:
        raise ValueError(f"Recording contains no speech signal: {path.name}")
    tail = next(i for i, sample in enumerate(reversed(samples)) if abs(sample) > threshold)
    margin = round(EDGE_PADDING * SAMPLE_RATE)
    first = max(0, start - margin)
    end = min(len(samples), len(samples) - tail + margin)
    return pcm[first * FLOAT_BYTES : end * FLOAT_BYTES]


def _voice_samples(speech, cache, scratch, model, offline):
    source = speech.source(cache, model)
    if speech.recording is not None:
        return _decode_voice(source, speech.language)
    if source.is_file():
        try:
            return _decode_voice(source, speech.language)
        except ValueError as error:
            if offline:
                raise ValueError(f"Invalid cached clip: {source}") from error
    if offline:
        raise ValueError(f"Cached clip is unavailable: {source.name}")

    pending = scratch / source.name
    if speech.synthesis == "gemini":
        generate_lesson_wav(speech.text, pending, voice=speech.voice, model=model, style=speech.style)
    else:
        generate_audio(
            speech.text, pending, voice=speech.voice, language_code=speech.language,
            require_exact=True,
        )
    pcm = _decode_voice(pending, speech.language)
    pending.replace(source)
    return pcm


def _speaker_gain(clips):
    separator = bytes(round(0.1 * SAMPLE_RATE) * FLOAT_BYTES)
    # Use loudnorm only as a meter. Its processed output is discarded.
    meter = _ffmpeg(
        "-v", "info", *PCM_INPUT,
        "-af", "loudnorm=dual_mono=true:print_format=json", "-f", "null", "-",
        pcm=separator.join(clips),
    )
    match = re.search(rb'\{\s*"input_i".*?\}', meter.stderr, flags=re.DOTALL)
    if match is None:
        raise ValueError("FFmpeg did not report speech loudness")
    levels = json.loads(match[0])
    loudness = float(levels["input_i"])
    peak = float(levels["input_tp"])
    target_gain = SPEECH_LUFS - loudness if math.isfinite(loudness) else 0
    return min(target_gain, TRUE_PEAK_LIMIT - peak, MAX_BOOST_DB)


def _level_speakers(decoded):
    speakers = {}
    for speech, pcm in decoded.items():
        speakers.setdefault((speech.character, speech.language), {})[speech] = pcm

    leveled = {}
    for clips in speakers.values():
        gain = _speaker_gain(clips.values())
        for speech, pcm in clips.items():
            leveled[speech] = _ffmpeg(
                *PCM_INPUT, "-af", f"volume={gain:.6f}dB", "-f", "s16le", "pipe:1",
                pcm=pcm,
            ).stdout
    return leveled


def _write_gap(track, seconds):
    track.writeframesraw(bytes(round(seconds * SAMPLE_RATE) * SAMPLE_BYTES))


def _speak_cue():
    frames = round(CUE_SECONDS * SAMPLE_RATE)
    cue = bytearray()
    for frame in range(frames):
        envelope = math.sin(math.pi * frame / frames) ** 2
        tone = math.sin(math.tau * 660 * frame / SAMPLE_RATE)
        cue.extend(struct.pack("<h", round(2200 * envelope * tone)))
    return bytes(cue)


def _response_seconds(mode, clips):
    spoken_seconds = sum(map(len, clips)) / (SAMPLE_RATE * SAMPLE_BYTES)
    spoken_seconds += (len(clips) - 1) * TURN_GAP
    minimum, preparation = RESPONSE_TIMING[mode]
    return math.ceil(max(minimum, preparation + 1.35 * spoken_seconds) * 2) / 2


def render_lesson(title, chapters, output, *, model, offline=False, extra_response_seconds=0):
    """Return chapter starts, duration, and response windows from the written samples."""
    if shutil.which("ffmpeg") is None:
        raise ValueError("Install FFmpeg to render an audio lesson.")

    cache = output.parent / ".lesson-clips"
    speech = sorted(
        speech_clips(chapters),
        key=lambda clip: (clip.character, clip.language, clip.text, str(clip.recording)),
    )
    sources = {step.source(cache, model) for step in speech}
    missing = sum(not source.is_file() for source in sources)
    if offline and missing:
        raise ValueError(f"Supply recordings or cached audio for {missing} missing clip(s).")

    output.parent.mkdir(parents=True, exist_ok=True)
    if missing:
        cache.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output.parent) as temp_name:
        scratch = Path(temp_name)
        master = scratch / "master.wav"
        timeline = []
        responses = []
        decoded = {
            step: _voice_samples(step, cache, scratch, model, offline)
            for step in speech
        }
        leveled = _level_speakers(decoded)
        del decoded
        cue = _speak_cue()

        with wave.open(str(master), "wb") as track:
            track.setparams((1, SAMPLE_BYTES, SAMPLE_RATE, 0, "NONE", "not compressed"))
            for chapter_title, steps in chapters:
                if timeline:
                    _write_gap(track, CHAPTER_GAP)
                timeline.append((track.tell() / SAMPLE_RATE, chapter_title))
                previous_was_speech = False
                for step in steps:
                    if isinstance(step, float):
                        _write_gap(track, step)
                        previous_was_speech = False
                        continue
                    if previous_was_speech:
                        _write_gap(track, TURN_GAP)
                    if isinstance(step, Speech):
                        track.writeframesraw(leveled[step])
                        previous_was_speech = True
                    else:
                        clips = [leveled[line] for line in step.models]
                        track.writeframesraw(cue)
                        start = track.tell() / SAMPLE_RATE
                        seconds = _response_seconds(step.mode, clips)
                        _write_gap(track, seconds + extra_response_seconds + step.extra_seconds)
                        end = track.tell() / SAMPLE_RATE
                        responses.append((start, end, step.mode))
                        previous_was_speech = step.reveal
                        if step.reveal:
                            for index, clip in enumerate(clips):
                                if index:
                                    _write_gap(track, TURN_GAP)
                                track.writeframesraw(clip)
            duration = track.tell() / SAMPLE_RATE

        if output.suffix.lower() == ".mp3":
            mp3 = scratch / "lesson.mp3"
            _ffmpeg(
                "-i", str(master), "-c:a", "libmp3lame", "-q:a", "2",
                "-metadata", f"title={title}", str(mp3),
            )
            master = mp3
        master.replace(output)
    return timeline, duration, responses
