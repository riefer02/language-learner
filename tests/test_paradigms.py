"""Verb-table content, validation, and route coverage.

The content is hand-curated, so these tests protect the *shape*: every grid is
complete, the script matches the language, and the page renders without a model
call or database row.
"""

import os
from pathlib import Path

import pytest

from app.languages.paradigms import Axis, Cell, Paradigm, VerbTables, validate_tables
from app.learning.paradigm import VERB_TABLES, tables_for


def _ethiopic(text):
    return all("\u1200" <= char <= "\u137f" or char.isspace() for char in text)


def _hangul(text):
    return all(
        "\uac00" <= char <= "\ud7a3" or char.isspace() for char in text
    )


def test_every_registered_pack_validates():
    for code, tables in VERB_TABLES.items():
        validate_tables(tables)
        assert tables.paradigms, code


def test_registry_is_language_scoped():
    assert tables_for("am").language_code == "am"
    assert tables_for("ko").language_code == "ko"
    assert tables_for("fr") is None
    assert tables_for(None) is None


def test_amharic_every_verb_covers_eight_persons_and_two_tenses():
    tables = tables_for("am")
    for paradigm in tables.paradigms:
        assert len(paradigm.rows) == 8, paradigm.slug
        assert len(paradigm.columns) == 2, paradigm.slug
        assert len(paradigm.cells) == 16, paradigm.slug
        for row in paradigm.rows:
            for column in paradigm.columns:
                cell = paradigm.cell(row.key, column.key)
                assert cell is not None, f"{paradigm.slug} {row.key}/{column.key}"


def test_korean_grid_is_tense_by_register():
    tables = tables_for("ko")
    for paradigm in tables.paradigms:
        assert [row.key for row in paradigm.rows] == ["present", "past"]
        assert [column.key for column in paradigm.columns] == [
            "polite",
            "formal",
            "casual",
        ]
        assert len(paradigm.cells) == 6, paradigm.slug


def test_forms_use_the_language_script():
    for paradigm in tables_for("am").paradigms:
        for cell in paradigm.cells:
            assert _ethiopic(cell.text), (paradigm.slug, cell.text)
        assert _ethiopic(paradigm.infinitive)
        assert _ethiopic(paradigm.citation)

    for paradigm in tables_for("ko").paradigms:
        for cell in paradigm.cells:
            assert _hangul(cell.text), (paradigm.slug, cell.text)


def test_row_pairs_follow_declared_order():
    paradigm = tables_for("am").paradigms[0]
    pairs = paradigm.row_pairs()

    assert [row.key for row, _cells in pairs] == [row.key for row in paradigm.rows]
    assert [cell.text for _column, cell in pairs[0][1]] == [
        "በላሁ",
        "እበላለሁ",
    ]


def _tables_with(paradigm):
    return VerbTables(
        language_code="xx",
        language_name="Test",
        row_heading="Person",
        intro="",
        question_note="",
        paradigms=(paradigm,),
    )


def _paradigm(cells):
    return Paradigm(
        slug="test",
        infinitive="x",
        infinitive_transliteration="x",
        gloss="test",
        rows=(Axis("a", "A"), Axis("b", "B")),
        columns=(Axis("x", "X"),),
        cells=tuple(cells),
    )


def test_validation_rejects_a_missing_cell():
    tables = _tables_with(_paradigm([Cell("a", "x", "one")]))

    with pytest.raises(ValueError, match="missing cells"):
        validate_tables(tables)


def test_validation_rejects_a_duplicate_cell():
    tables = _tables_with(
        _paradigm(
            [
                Cell("a", "x", "one"),
                Cell("a", "x", "two"),
                Cell("b", "x", "three"),
            ]
        )
    )

    with pytest.raises(ValueError, match="duplicate cell"):
        validate_tables(tables)


def test_validation_rejects_a_cell_with_no_axis():
    tables = _tables_with(
        _paradigm(
            [
                Cell("a", "x", "one"),
                Cell("b", "x", "two"),
                Cell("c", "x", "three"),
            ]
        )
    )

    with pytest.raises(ValueError, match="no axis"):
        validate_tables(tables)


def test_validation_rejects_empty_text():
    tables = _tables_with(
        _paradigm([Cell("a", "x", " "), Cell("b", "x", "two")])
    )

    with pytest.raises(ValueError, match="empty text"):
        validate_tables(tables)


def test_verbs_page_renders_for_both_languages(client):
    amharic = client.get("/am/verbs")
    assert amharic.status_code == 200
    body = amharic.get_data(as_text=True)
    assert "Verb tables" in body
    assert "በላሁ" in body
    assert "belahu" in body

    korean = client.get("/ko/verbs")
    assert korean.status_code == 200
    body = korean.get_data(as_text=True)
    assert "먹어요" in body
    assert "meogeoyo" in body


def test_every_form_has_a_play_button(client):
    body = client.get("/am/verbs").get_data(as_text=True)

    assert body.count('class="verb-play"') == 80
    assert 'id="verb-audio"' in body
    assert "js/verbs.js" in body
    assert 'aria-live="polite"' in body


def test_amharic_rows_break_between_singular_and_plural(client):
    body = client.get("/am/verbs").get_data(as_text=True)

    # One break per verb, before "We".
    assert body.count('class="verb-group-start"') == 5


def test_korean_rows_have_no_group_break(client):
    body = client.get("/ko/verbs").get_data(as_text=True)

    assert "verb-group-start" not in body


def test_verbs_page_404s_without_a_pack(client):
    assert client.get("/fr/verbs").status_code == 404


def test_verbs_page_is_linked_from_the_words_menu(client):
    body = client.get("/am/learn").get_data(as_text=True)
    assert "Verb tables" in body
    assert "/am/verbs" in body


def test_command_palette_indexes_the_page(client, app):
    from app.languages.seed import seed_amharic

    with app.app_context():
        seed_amharic()

    response = client.get("/api/command-index?lang=am")
    assert response.status_code == 200
    ids = {command["id"] for command in response.get_json()["commands"]}
    assert "nav:verbs" in ids


# ---------------------------------------------------------------------------
# Audio
# ---------------------------------------------------------------------------

FORM = {"language": "am", "slug": "meblat", "row": "1s", "column": "past"}


def _audio_calls(monkeypatch):
    calls = []

    def fake_generate(text, path, voice=None, language_code="am"):
        calls.append((language_code, text))
        with open(path, "wb") as file:
            file.write(b"ID3-fake-audio")
        return path

    monkeypatch.setattr(
        "app.services.paradigm_audio.generate_audio", fake_generate
    )
    return calls


def test_form_audio_is_generated_once_then_reused(client, app, monkeypatch):
    calls = _audio_calls(monkeypatch)

    first = client.post("/api/verbs/audio", json=FORM)
    second = client.post("/api/verbs/audio", json=FORM)

    assert first.status_code == 200
    assert second.status_code == 200
    payload = first.get_json()
    assert payload["text"] == "በላሁ"
    assert payload["audio_path"].startswith("/static/audio/paradigm_am_")
    assert second.get_json()["audio_path"] == payload["audio_path"]
    assert calls == [("am", "በላሁ")]

    stored = Path(app.config["AUDIO_DIR"]) / os.path.basename(
        payload["audio_path"]
    )
    assert stored.exists() and stored.stat().st_size > 0


def test_form_audio_ignores_free_text(client, app, monkeypatch):
    calls = _audio_calls(monkeypatch)

    response = client.post(
        "/api/verbs/audio", json={**FORM, "text": "anything I like"}
    )

    assert response.status_code == 200
    assert calls == [("am", "በላሁ")]


def test_form_audio_rejects_positions_outside_the_pack(client, monkeypatch):
    _audio_calls(monkeypatch)
    assert client.post(
        "/api/verbs/audio", json={**FORM, "slug": "nope"}
    ).status_code == 404
    assert client.post(
        "/api/verbs/audio", json={**FORM, "language": "fr"}
    ).status_code == 404
    assert client.post(
        "/api/verbs/audio", json={**FORM, "column": "nope"}
    ).status_code == 400
    assert client.post(
        "/api/verbs/audio",
        json={
            **FORM,
            "language": "ko",
            "slug": "gada",
            "row": "present",
            "column": "formal",
        },
    ).status_code == 200


def test_form_audio_is_rate_limited(client, app, monkeypatch):
    _audio_calls(monkeypatch)
    app.config["RATE_LIMIT_ENABLED"] = True
    app.config["RATE_LIMIT_PARADIGM_AUDIO"] = 2

    for _ in range(2):
        assert client.post("/api/verbs/audio", json=FORM).status_code == 200

    assert client.post("/api/verbs/audio", json=FORM).status_code == 429


def test_media_audit_counts_paradigm_clips_as_referenced(
    client, app, monkeypatch
):
    from app.services.paradigm_audio import all_paradigm_audio_filenames

    _audio_calls(monkeypatch)
    client.post("/api/verbs/audio", json=FORM)

    names = all_paradigm_audio_filenames(app.config["AUDIO_DIR"])
    assert len(names) == 1
    assert names[0].startswith("paradigm_am_")
    assert (Path(app.config["AUDIO_DIR"]) / names[0]).exists()


def test_generate_paradigm_audio_command_dry_run(runner):
    result = runner.invoke(
        args=["generate-paradigm-audio", "--dry-run", "--language", "am"]
    )

    assert result.exit_code == 0
    assert "would generate 80 form(s)" in result.output

