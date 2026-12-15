"""Pattern-grid content, validation, routes, and deck integration."""

from datetime import UTC, datetime

import pytest

from app import db
from app.languages.ko_patterns import CONSONANTS, VOWELS, compose_block
from app.languages.patterns import (
    PatternAxis,
    PatternCell,
    PatternGrid,
    PatternPack,
    PatternWord,
    validate_pattern_pack,
)
from app.languages.seed import seed_amharic
from app.learning.hangul_data import HANGUL_LESSONS
from app.learning.patterns import (
    PATTERN_PACKS,
    deck_words_for_grid,
    patterns_for,
)
from app.learning.seed_data import seed_content
from app.models import Item
from app.models_language import Language


def _ethiopic(text):
    return all("\u1200" <= char <= "\u137f" or char.isspace() for char in text)


def _hangul(text):
    return all(
        "\uac00" <= char <= "\ud7a3" or char.isspace() for char in text
    )


def test_every_registered_pack_validates():
    for code, pack in PATTERN_PACKS.items():
        validate_pattern_pack(pack)
        assert pack.grids, code


def test_registry_is_language_scoped():
    assert patterns_for("am").language_code == "am"
    assert patterns_for("ko").language_code == "ko"
    assert patterns_for("fr") is None
    assert patterns_for(None) is None


def test_amharic_starter_grid_is_three_rows_by_seven_orders():
    starter = patterns_for("am").grids[0]
    assert starter.slug == "starter"
    assert [row.label for row in starter.rows] == ["በ", "ነ", "ለ"]
    assert len(starter.columns) == 7
    assert len(starter.cells) == 21
    assert [column.label for column in starter.columns] == [
        "1st",
        "2nd",
        "3rd",
        "4th",
        "5th",
        "6th",
        "7th",
    ]
    assert starter.cell("b", "2").text == "ቡ"
    assert starter.cell("n", "4").text == "ና"

    words = {word.text: word for word in starter.words}
    assert {"ቡና", "ሌባ", "በላ"} <= set(words)
    assert words["ቡና"].cells == (("b", "2"), ("n", "4"))
    assert words["ቡና"].gloss == "coffee"
    assert all(_ethiopic(word.text) for word in starter.words)


def test_amharic_full_grid_covers_all_families():
    full = patterns_for("am").grids[1]
    assert full.slug == "full"
    assert len(full.rows) == 33
    assert len(full.columns) == 7
    assert len(full.cells) == 231
    assert full.cell("b", "1").text == "በ"
    assert full.cell("h", "1").text == "ሀ"
    assert full.cell("p", "7").text == "ፖ"
    assert len({cell.text for cell in full.cells}) == 231


def test_korean_grid_is_consonants_by_vowels():
    grid = patterns_for("ko").grids[0]
    assert len(grid.rows) == 14
    assert len(grid.columns) == 10
    assert len(grid.cells) == 140
    assert grid.cell("g", "a").text == "가"
    assert grid.cell("g", "a").transliteration == "ga"
    assert grid.cell("ieung", "a").text == "아"
    assert grid.cell("ieung", "a").transliteration == "a"
    assert compose_block(0, 2) == "갸"
    assert compose_block(18, 20) == "히"
    assert all(_hangul(cell.text) for cell in grid.cells)

    words = {word.text: word for word in grid.words}
    assert {"나", "바나나", "우리"} <= set(words)
    assert words["바나나"].cells == (("b", "a"), ("n", "a"), ("n", "a"))
    assert words["우리"].cells == (("ieung", "u"), ("r", "i"))


def test_korean_pattern_axes_match_the_hangul_curriculum():
    lessons = {lesson["slug"]: lesson for lesson in HANGUL_LESSONS}

    def table_rows(slug, heading):
        lesson = lessons[slug]
        section = next(
            section
            for section in lesson["sections"]
            if section["heading"] == heading
        )
        return [row[0] for row in section["table"]["rows"]]

    consonants = table_rows("letters", "The 14 basic consonants")
    basic_vowels = table_rows("letters", "The 6 basic vowels")
    rest_vowels = table_rows(
        "vowels-and-blocks", "The rest of the vowel inventory"
    )

    assert [row[1] for row in CONSONANTS] == consonants
    assert {row[1] for row in VOWELS} == set(basic_vowels + rest_vowels[:4])
    assert len(VOWELS) == 10


def _pack(grid):
    return PatternPack(
        language_code="xx",
        language_name="Test",
        eyebrow="Pattern grid",
        heading="Test",
        intro="",
        provenance="",
        grids=(grid,),
    )


def _grid(cells, words=(), rows=("a", "b"), columns=("x",)):
    return PatternGrid(
        slug="test",
        title="Test",
        summary="",
        row_heading="Row",
        column_heading="Column",
        rows=tuple(PatternAxis(key=row, label=row.upper()) for row in rows),
        columns=tuple(
            PatternAxis(key=column, label=column.upper()) for column in columns
        ),
        cells=tuple(cells),
        words=tuple(words),
    )


def test_validation_rejects_a_missing_cell():
    pack = _pack(_grid([PatternCell("a", "x", "one")]))

    with pytest.raises(ValueError, match="missing cells"):
        validate_pattern_pack(pack)


def test_validation_rejects_a_duplicate_glyph():
    pack = _pack(
        _grid(
            [
                PatternCell("a", "x", "same"),
                PatternCell("b", "x", "same"),
            ]
        )
    )

    with pytest.raises(ValueError, match="duplicate glyph"):
        validate_pattern_pack(pack)


def test_validation_rejects_a_word_that_does_not_match_its_cells():
    word = PatternWord("zz", "zz", "test", (("a", "x"), ("b", "x")))
    pack = _pack(
        _grid(
            [
                PatternCell("a", "x", "one"),
                PatternCell("b", "x", "two"),
            ],
            words=[word],
        )
    )

    with pytest.raises(ValueError, match="builds"):
        validate_pattern_pack(pack)


def test_validation_rejects_a_word_with_an_unknown_cell():
    word = PatternWord("one", "one", "test", (("a", "y"),))
    pack = _pack(
        _grid([PatternCell("a", "x", "one"), PatternCell("b", "x", "two")], words=[word])
    )

    with pytest.raises(ValueError, match="unknown cell"):
        validate_pattern_pack(pack)


def test_validation_allows_a_repeated_word_cell():
    word = PatternWord("oneone", "oneone", "test", (("a", "x"), ("a", "x")))
    pack = _pack(
        _grid(
            [
                PatternCell("a", "x", "one"),
                PatternCell("b", "x", "two"),
            ],
            words=[word],
        )
    )

    validate_pattern_pack(pack)


def test_deck_words_skip_phrases_and_duplicates():
    starter = patterns_for("am").grids[0]

    class FakeItem:
        def __init__(self, target_text, gloss, transliteration="x", audio_path=None):
            self.target_text = target_text
            self.gloss = gloss
            self.transliteration = transliteration
            self.audio_path = audio_path

    items = [
        FakeItem("ቡና", "coffee"),  # already curated
        FakeItem("ቡና አንድ", "phrase with space"),
        FakeItem("ነበ", "fake longer word", "näbä"),
        FakeItem("ኔ", "ne", "ne", "/static/audio/ne.mp3"),
        FakeItem("ኒ", "ni", "ni"),
        FakeItem("ኔ", "duplicate"),
    ]
    words = deck_words_for_grid(starter, items)

    assert [word.text for word in words] == ["ኒ", "ኔ", "ነበ"]
    assert words[0].cells == (("n", "3"),)
    assert words[1].transliteration == "ne"
    assert words[1].audio_url == "/static/audio/ne.mp3"
    assert words[1].cells == (("n", "5"),)
    assert words[2].cells == (("n", "1"), ("b", "1"))


def test_patterns_page_renders_for_both_languages(client):
    amharic = client.get("/am/patterns")
    assert amharic.status_code == 200
    body = amharic.get_data(as_text=True)
    assert "See the fidel pattern." in body
    assert "ቡና" in body
    assert "በላ" in body
    assert 'id="pattern-data"' in body
    assert "js/patterns.js" in body
    assert body.count('class="pattern-cell"') == 21
    assert 'data-first-visit="kiku-help-patterns"' in body

    full = client.get("/am/patterns?grid=full")
    assert full.status_code == 200
    assert full.get_data(as_text=True).count('class="pattern-cell"') == 231

    korean = client.get("/ko/patterns")
    assert korean.status_code == 200
    ko_body = korean.get_data(as_text=True)
    assert "바나나" in ko_body
    assert "우리" in ko_body
    assert ko_body.count('class="pattern-cell"') == 140


def test_patterns_page_has_practice_controls_and_accessibility_hooks(client):
    body = client.get("/am/patterns").get_data(as_text=True)

    assert 'role="status"' in body
    assert 'aria-live="polite"' in body
    assert 'data-pattern-mode="explore"' in body
    assert 'data-pattern-mode="practice"' in body
    assert 'id="pattern-target"' in body
    assert 'id="pattern-hint-btn"' in body
    assert 'id="pattern-next-btn"' in body
    assert '<caption class="sr-only">' in body
    assert 'scope="col"' in body
    assert 'scope="row"' in body
    assert 'lang="am"' in body


def test_patterns_page_404s_for_unknown_language_or_grid(client):
    assert client.get("/fr/patterns").status_code == 404
    assert client.get("/am/patterns?grid=nope").status_code == 404
    assert client.get("/ko/patterns?grid=starter").status_code == 404


def test_patterns_page_uses_language_scoped_deck_words(client, app):
    with app.app_context():
        seed_content()
        seed_amharic()
        korean = Language.query.filter_by(code="ko").one()
        db.session.add(
            Item(
                item_type="lexeme",
                target_text="가나",
                gloss="fake open-syllable word",
                transliteration="gana",
                language_id=korean.id,
            )
        )
        coffee = Item.query.filter_by(target_text="ቡና").one()
        coffee.audio_path = "/static/audio/buna.mp3"
        db.session.commit()

    full = client.get("/am/patterns?grid=full")
    assert full.status_code == 200
    body = full.get_data(as_text=True)
    assert "ቡና" in body
    assert "buna" in body
    assert "Coffee" in body
    assert "From your deck" in body
    assert 'data-audio-src="/static/audio/buna.mp3"' in body
    assert "fake open-syllable word" not in body

    korean = client.get("/ko/patterns")
    assert korean.status_code == 200
    ko_body = korean.get_data(as_text=True)
    assert "fake open-syllable word" in ko_body
    assert "Coffee" not in ko_body


def test_patterns_page_hides_unpublished_and_deleted_deck_items(client, app):
    with app.app_context():
        seed_content()
        korean = Language.query.filter_by(code="ko").one()
        db.session.add_all(
            [
                Item(
                    item_type="lexeme",
                    target_text="가나",
                    gloss="visible open word",
                    transliteration="gana",
                    language_id=korean.id,
                    status="published",
                ),
                Item(
                    item_type="lexeme",
                    target_text="가다",
                    gloss="draft hidden word",
                    transliteration="gada",
                    language_id=korean.id,
                    status="draft",
                ),
                Item(
                    item_type="lexeme",
                    target_text="가리",
                    gloss="deleted hidden word",
                    transliteration="gari",
                    language_id=korean.id,
                    status="published",
                    deleted_at=datetime.now(UTC),
                ),
            ]
        )
        db.session.commit()

    body = client.get("/ko/patterns").get_data(as_text=True)
    assert "visible open word" in body
    assert "draft hidden word" not in body
    assert "deleted hidden word" not in body


def test_patterns_page_is_linked_from_learn_nav_and_courses(client, app):
    with app.app_context():
        seed_content()
        seed_amharic()

    for code in ("am", "ko"):
        page = client.get(f"/{code}/learn").get_data(as_text=True)
        assert f"/{code}/patterns" in page
        assert "Pattern grid" in page

    assert "/am/patterns" in client.get("/am/learn/fidel").get_data(as_text=True)
    assert "/ko/patterns" in client.get("/ko/learn/hangul").get_data(as_text=True)


def test_command_palette_indexes_the_pattern_grid(client, app):
    with app.app_context():
        seed_content()
        seed_amharic()
    for code in ("am", "ko"):
        response = client.get(f"/api/command-index?lang={code}")
        assert response.status_code == 200
        ids = {command["id"] for command in response.get_json()["commands"]}
        assert "nav:patterns" in ids


def test_nav_and_palette_hide_pattern_grid_without_pack(
    client, app, monkeypatch
):
    from app.learning.patterns import PATTERN_PACKS

    with app.app_context():
        seed_content()
        seed_amharic()

    monkeypatch.delitem(PATTERN_PACKS, "ko")
    body = client.get("/ko/learn").get_data(as_text=True)
    assert "/ko/patterns" not in body
    assert "/ko/constructs" in body

    payload = client.get("/api/command-index?lang=ko").get_json()
    ids = {command["id"] for command in payload["commands"]}
    assert "nav:patterns" not in ids
    assert "nav:constructs" in ids
