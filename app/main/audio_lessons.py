"""Language-scoped playback and downloads for locally published audio lessons."""

from pathlib import Path

from flask import abort, current_app, g, render_template, request, send_from_directory

from app.languages.audio_lessons import MAX_EXTRA_RESPONSE_SECONDS
from app.learning.audio_catalog import (
    FORMATS,
    LANGUAGES,
    get_track,
    list_audio_lessons,
    track_filename,
)
from app.main import main


def _lesson_directory():
    language = g.lang_code
    if language not in LANGUAGES:
        abort(404)
    return Path(current_app.config["LESSON_AUDIO_DIR"]).resolve() / language


def _clock(seconds):
    minutes, seconds = divmod(int(seconds), 60)
    return f"{minutes:02d}:{seconds:02d}"


def _extra_time(default=0):
    value = request.args.get("extra")
    if value is None:
        return default
    if value not in {str(seconds) for seconds in range(MAX_EXTRA_RESPONSE_SECONDS + 1)}:
        abort(404)
    return int(value)


@main.route("/<lang_code>/audio-lessons")
def audio_lessons():
    lessons = list_audio_lessons(_lesson_directory())
    requested = request.args.get("lesson")
    lesson = lessons[0] if lessons else None
    if requested:
        lesson = next((entry for entry in lessons if entry.slug == requested), None)
        if lesson is None:
            abort(404)
    extra = _extra_time(lesson.default_pace if lesson else 0)
    formats = lesson.paces.get(extra) if lesson else {}
    if lesson and not formats:
        abort(404)
    play_format = "mp3" if "mp3" in formats else "wav"
    return render_template(
        "audio_lessons.html", lessons=lessons, lesson=lesson, clock=_clock,
        extra=extra, formats=formats, play_format=play_format, track=formats.get(play_format),
    )


@main.route("/<lang_code>/audio-lessons/<slug>/<audio_format>")
def audio_lesson_file(slug, audio_format):
    directory = _lesson_directory()
    extra = _extra_time()
    if get_track(directory, slug, audio_format, extra) is None:
        abort(404)
    return send_from_directory(
        directory,
        track_filename(slug, audio_format, extra),
        mimetype=FORMATS[audio_format],
        as_attachment=request.args.get("download") == "1",
    )
