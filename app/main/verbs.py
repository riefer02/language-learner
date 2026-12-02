"""Verb tables: a read-only reference view over hand-curated conjugations."""

import os

from flask import abort, current_app, g, jsonify, render_template

from app.learning.paradigm import tables_for
from app.main import main
from app.main.helpers import _error, _parse_json
from app.services.ai import OpenAIConfigError
from app.services.paradigm_audio import (
    generate_paradigm_audio,
    paradigm_audio_filename,
)
from app.utils.rate_limit import rate_limit
from app.utils.schemas import ParadigmAudioRequest


def _audio_urls(tables, audio_dir):
    """Resolve stored clips for the whole page with one directory read."""
    try:
        present = set(os.listdir(audio_dir))
    except OSError:
        present = set()

    urls = {}
    for paradigm in tables.paradigms:
        for cell in paradigm.cells:
            filename = paradigm_audio_filename(tables.language_code, cell.text)
            if filename in present:
                urls[cell.text] = f"/static/audio/{filename}"
    return urls


@main.route("/<lang_code>/verbs")
def verbs():
    tables = tables_for(g.get("lang_code"))
    if tables is None:
        abort(404)
    audio_dir = current_app.config["AUDIO_DIR"]
    return render_template(
        "verbs.html",
        verb_tables=tables,
        audio_urls=_audio_urls(tables, audio_dir),
    )


@main.route("/api/verbs/audio", methods=["POST"])
@rate_limit(
    limit=lambda: current_app.config.get("RATE_LIMIT_PARADIGM_AUDIO", 30),
    window_seconds=lambda: current_app.config.get(
        "RATE_LIMIT_WINDOW_SECONDS", 60
    ),
    scope="paradigm_audio",
)
def api_verb_audio():
    """Generate (or reuse) audio for one form in a curated table.

    The form is looked up by its position in the pack, so this endpoint cannot
    be used to synthesize arbitrary speech.
    """
    payload, error = _parse_json(ParadigmAudioRequest)
    if error:
        return error

    tables = tables_for(payload.language)
    if tables is None:
        return _error("Unknown language", 404)

    paradigm = next(
        (item for item in tables.paradigms if item.slug == payload.slug), None
    )
    if paradigm is None:
        return _error("Unknown verb", 404)

    cell = paradigm.cell(payload.row, payload.column)
    if cell is None:
        return _error("That form is not in this table", 400)

    try:
        audio_path = generate_paradigm_audio(tables.language_code, cell.text)
    except OpenAIConfigError:
        return _error("Audio service is not configured", 503)
    except ValueError as exc:
        return _error(str(exc), 400)
    except Exception:
        current_app.logger.exception("Verb-table audio generation failed")
        return _error("Could not generate audio", 500)

    return jsonify({"audio_path": audio_path, "text": cell.text})
