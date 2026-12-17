"""Locally published lesson recordings and their measured chapter times."""

import re
import shutil
import tempfile
from dataclasses import dataclass
from pathlib import Path

from pydantic import BaseModel, Field, ValidationError, model_validator

from app.languages.audio_lessons import MAX_EXTRA_RESPONSE_SECONDS, Curriculum

FORMATS = {"mp3": "audio/mpeg", "wav": "audio/wav"}
LANGUAGES = {"ko", "am"}


def valid_slug(value):
    return len(value) <= 64 and re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", value) is not None


def track_filename(slug, audio_format, extra):
    suffix = f"--plus-{extra}s" if extra else ""
    return f"{slug}{suffix}.{audio_format}"


class ChapterTime(BaseModel):
    start: float = Field(ge=0, allow_inf_nan=False)
    title: str = Field(min_length=1)


class LessonTrack(BaseModel):
    title: str = Field(min_length=1)
    duration: float = Field(gt=0, allow_inf_nan=False)
    chapters: list[ChapterTime] = Field(min_length=1)
    size: int = Field(gt=0)
    modified_ns: int
    curriculum: Curriculum | None = None

    @model_validator(mode="after")
    def check_timeline(self):
        starts = [chapter.start for chapter in self.chapters]
        if starts[0] != 0 or starts != sorted(set(starts)) or starts[-1] >= self.duration:
            raise ValueError("Chapter starts must increase from zero and fit the recording")
        return self


@dataclass(frozen=True)
class AudioLesson:
    slug: str
    paces: dict[int, dict[str, LessonTrack]]

    @property
    def default_pace(self):
        return min(self.paces)

    @property
    def track(self):
        formats = self.paces[self.default_pace]
        return formats["mp3"] if "mp3" in formats else formats["wav"]


def publish_track(
    root, language, slug, source, title, duration, timeline, *, extra=0, curriculum=None,
):
    audio_format = source.suffix.lower().lstrip(".")
    if language not in LANGUAGES or not valid_slug(slug) or audio_format not in FORMATS:
        raise ValueError("Publishing requires a supported language, slug, and audio format")
    if not 0 <= extra <= MAX_EXTRA_RESPONSE_SECONDS:
        raise ValueError("Extra response time is outside the supported range")

    directory = Path(root) / language
    directory.mkdir(parents=True, exist_ok=True)
    filename = track_filename(slug, audio_format, extra)
    with tempfile.TemporaryDirectory(dir=directory) as temporary:
        staged = Path(temporary) / filename
        shutil.copyfile(source, staged)
        stat = staged.stat()
        track = LessonTrack(
            title=title,
            duration=duration,
            chapters=[ChapterTime(start=start, title=name) for start, name in timeline],
            size=stat.st_size,
            modified_ns=stat.st_mtime_ns,
            curriculum=curriculum,
        )
        manifest = staged.with_suffix(f".{audio_format}.json")
        manifest.write_text(track.model_dump_json(), encoding="utf-8")
        staged.replace(directory / filename)
        manifest.replace(directory / manifest.name)


def get_track(directory, slug, audio_format, extra=0):
    if audio_format not in FORMATS or not valid_slug(slug):
        return None
    audio = directory / track_filename(slug, audio_format, extra)
    metadata = directory / f"{audio.name}.json"
    try:
        if audio.is_symlink() or metadata.is_symlink() or not audio.is_file():
            return None
        track = LessonTrack.model_validate_json(metadata.read_bytes())
        stat = audio.stat()
    except (OSError, ValidationError):
        return None
    if track.size != stat.st_size or track.modified_ns != stat.st_mtime_ns:
        return None
    return track


def list_audio_lessons(directory):
    paces_by_lesson = {}
    for manifest in sorted(directory.glob("*.*.json")):
        stem, audio_format, _suffix = manifest.name.rsplit(".", 2)
        slug, _, pace = stem.partition("--plus-")
        extra = 0
        if pace:
            if re.fullmatch(r"[1-9][0-9]?s", pace) is None:
                continue
            extra = int(pace[:-1])
            if extra > MAX_EXTRA_RESPONSE_SECONDS:
                continue
        track = get_track(directory, slug, audio_format, extra)
        if track is not None:
            paces_by_lesson.setdefault(slug, {}).setdefault(extra, {})[audio_format] = track
    lessons = [AudioLesson(slug, paces) for slug, paces in paces_by_lesson.items()]

    def curriculum_order(lesson):
        curriculum = lesson.track.curriculum
        sequence = curriculum.sequence if curriculum is not None else float("inf")
        return sequence, lesson.track.title.casefold(), lesson.slug

    return sorted(lessons, key=curriculum_order)
