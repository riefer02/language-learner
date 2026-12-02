"""Generate and cache audio for one verb-table form.

Clips are keyed by the form's text, not by its position in the grid, so the same
form shares one file across pages and an edited form naturally gets a new hash.
No database row is involved: the pack is the allowlist.
"""

import os

from flask import current_app

from app.learning.paradigm import VERB_TABLES
from app.services.audio import generate_audio
from app.utils.media import (
    AudioBatch,
    content_audio_filename,
    existing_audio_url,
    remove_files,
)


def paradigm_audio_filename(language_code, text):
    """A stable filename for one form, independent of which table shows it."""
    return content_audio_filename("paradigm", language_code, text)


def paradigm_audio_url(audio_dir, language_code, text):
    """Return the public URL when the stored clip exists and is non-empty."""
    return existing_audio_url(
        audio_dir, paradigm_audio_filename(language_code, text)
    )


def all_paradigm_audio_filenames(audio_dir):
    """Existing paradigm clips, so ``media-gc`` does not treat them as orphans."""
    filenames = set()
    for code, tables in VERB_TABLES.items():
        for paradigm in tables.paradigms:
            for cell in paradigm.cells:
                filename = paradigm_audio_filename(code, cell.text)
                try:
                    if os.path.getsize(os.path.join(audio_dir, filename)) > 0:
                        filenames.add(filename)
                except OSError:
                    continue
    return sorted(filenames)


def generate_paradigm_audio(language_code, text, voice=None, force=False):
    """Read one form aloud once and return its public audio URL."""
    text = (text or "").strip()
    if not text:
        raise ValueError("Empty text provided for audio generation")

    audio_dir = current_app.config["AUDIO_DIR"]
    if not force:
        existing = paradigm_audio_url(audio_dir, language_code, text)
        if existing is not None:
            return existing

    filename = paradigm_audio_filename(language_code, text)
    batch = AudioBatch(current_app.config["MEDIA_TMP_DIR"])
    moved = []
    try:
        staged = batch.path(filename)
        generate_audio(text, staged, voice=voice, language_code=language_code)
        moved = batch.commit_to(audio_dir, [(staged, filename)])
        return f"/static/audio/{filename}"
    except Exception:
        remove_files(moved)
        raise
    finally:
        batch.cleanup()
