"""Pattern grids: a read-only reading matrix with a word-building practice."""

from dataclasses import replace

from flask import abort, g, render_template, request

from app.learning.patterns import patterns_for, words_with_audio
from app.main import main
from app.models import Item


def _axis_payload(axis):
    return {
        "key": axis.key,
        "label": axis.label,
        "detail": axis.detail,
        "hint": axis.hint,
    }


def _grid_payload(pack, grid):
    return {
        "language": pack.language_code,
        "language_name": pack.language_name,
        "grid": {
            "slug": grid.slug,
            "rows": [_axis_payload(row) for row in grid.rows],
            "columns": [_axis_payload(column) for column in grid.columns],
            "cells": [
                {
                    "row": cell.row,
                    "column": cell.column,
                    "text": cell.text,
                    "transliteration": cell.transliteration,
                }
                for cell in grid.cells
            ],
            "words": [
                {
                    "text": word.text,
                    "transliteration": word.transliteration,
                    "gloss": word.gloss,
                    "cells": [list(pair) for pair in word.cells],
                    "note": word.note,
                    "audio_url": word.audio_url or "",
                }
                for word in grid.words
            ],
        },
    }


@main.route("/<lang_code>/patterns")
def patterns():
    pack = patterns_for(g.get("lang_code"))
    if pack is None:
        abort(404)

    requested = request.args.get("grid") or pack.grids[0].slug
    base = next((grid for grid in pack.grids if grid.slug == requested), None)
    if base is None:
        abort(404)

    language = g.get("language")
    items = []
    if language is not None:
        items = (
            Item.query.filter(
                Item.language_id == language.id,
                Item.deleted_at.is_(None),
                Item.status == "published",
            )
            .order_by(Item.id.asc())
            .all()
        )

    grid = replace(base, words=words_with_audio(base, items))
    return render_template(
        "patterns.html",
        pack=pack,
        grid=grid,
        grids=pack.grids,
        pattern_data=_grid_payload(pack, grid),
    )
