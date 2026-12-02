"""Phrasebook content, grouping, and route coverage."""

import json
import re

from app import db
from app.languages.common_phrases import (
    all_phrasebook_audio_filenames,
    phrasebook_audio_filename,
)
from app.learning.phrasebook import (
    Form,
    base_label,
    select_form,
)
from app.models import Phrase


def _rows(response):
    body = response.get_data(as_text=True)
    match = re.search(
        r'<script type="application/json" id="phrasebook-data">(.*?)</script>',
        body,
        re.DOTALL,
    )
    assert match is not None
    return json.loads(match.group(1))


def _selected(rows, label):
    row = next(row for row in rows if row["label"] == label)
    return row["selected"]["text"]


def _visible_row_keys(response):
    body = response.get_data(as_text=True)
    return [
        re.search(r'data-row="([^"]+)"', tag).group(1)
        for tag in re.findall(
            r'<li\b[^>]*class="phrasebook-row"[^>]*>', body
        )
        if "hidden" not in tag
    ]


def test_base_label_strips_the_addressee_aside():
    assert base_label("How are you? (to a woman)") == "How are you?"
    assert base_label("Welcome (to a group)") == "Welcome"
    assert base_label("Hello / peace") == "Hello"
    assert base_label("Im fine") == "I'm fine"


def test_select_form_prefers_the_exact_pair_then_falls_back():
    forms = [
        Form(text="formal", register="formal", addressee="any"),
        Form(text="casual man", register="casual", addressee="male"),
        Form(text="polite", register="polite", addressee="any"),
    ]

    exact, match = select_form(forms, "polite", "any")
    assert exact.text == "polite"
    assert match == "exact"

    same_register, match = select_form(forms, "formal", "female")
    assert same_register.text == "formal"
    assert match == "register"

    same_addressee, match = select_form(forms, "polite", "male")
    assert same_addressee.text == "casual man"
    assert match == "addressee"


def test_select_form_treats_a_missing_register_as_neutral():
    neutral = Form(text="ሰላም", register=None, addressee="any")

    form, match = select_form([neutral], "formal", "any")

    assert form is neutral
    assert match == "exact"


def test_phrasebook_route_lists_common_phrases(client):
    response = client.get("/ko/phrasebook")

    assert response.status_code == 200
    body = response.get_data(as_text=True)
    assert "Good morning" in body
    assert "안녕하세요" in body
    assert 'data-register="casual"' in body
    assert "phrasebook-data" in body


def test_register_filter_changes_the_selected_form(client):
    polite = _rows(client.get("/ko/phrasebook"))
    formal = _rows(client.get("/ko/phrasebook?register=formal"))
    casual = _rows(client.get("/ko/phrasebook?register=casual"))

    assert _selected(polite, "Good night") == "안녕히 주무세요"
    assert _selected(formal, "Good night") == "안녕히 주무십시오"
    assert _selected(casual, "Good night") == "잘 자"


def test_amharic_groups_gendered_forms(client, app):
    from app.languages.seed import seed_amharic

    with app.app_context():
        seed_amharic()

    page = client.get("/am/phrasebook")
    body = page.get_data(as_text=True)
    assert page.status_code == 200
    assert "To a woman" in body
    assert "እንደምን ነህ?" in body

    female = client.get("/am/phrasebook?register=casual&addressee=female")
    assert "እንደምን ነሽ?" in female.get_data(as_text=True)
    assert _selected(_rows(female), "How are you?") == "እንደምን ነሽ?"


def test_search_filters_all_forms_not_just_the_selected_one(client):
    response = client.get("/ko/phrasebook?q=good+night")

    assert _visible_row_keys(response) == ["goodnight"]


def test_a_searched_page_still_ships_every_row_for_live_search(client):
    rows = _rows(client.get("/ko/phrasebook?q=good+night"))

    assert len(rows) > 1
    assert "goodmorning" in {row["key"] for row in rows}


def test_a_phrase_without_a_source_label_is_skipped(client, app):
    with app.app_context():
        db.session.add(
            Phrase(
                source_text="",
                target_text="고아 문장",
                audio_path="/static/audio/orphan.mp3",
            )
        )
        db.session.commit()

    response = client.get("/ko/phrasebook")
    body = response.get_data(as_text=True)

    assert response.status_code == 200
    assert "고아 문장" not in body


def test_a_saved_lookup_joins_the_phrasebook(client, app):
    with app.app_context():
        db.session.add(
            Phrase(
                source_text="Good morning",
                target_text="좋은 아침",
                target_transliteration="joeun achim",
                audio_path="/static/audio/lookup.mp3",
                register="casual",
                addressee="any",
            )
        )
        db.session.commit()

    response = client.get("/ko/phrasebook")
    body = response.get_data(as_text=True)

    assert response.status_code == 200
    assert "좋은 아침" in body
    assert "joeun achim" in body


def test_phrasebook_audio_filenames_are_stable_and_referenced(app):
    filename = phrasebook_audio_filename("ko", "안녕하세요")
    assert filename == phrasebook_audio_filename("ko", "안녕하세요")
    assert filename != phrasebook_audio_filename("ko", "감사합니다")

    path = app.config["AUDIO_DIR"] + "/" + filename
    with open(path, "wb") as handle:
        handle.write(b"ID3-fake-audio")

    assert filename in all_phrasebook_audio_filenames(app.config["AUDIO_DIR"])


def test_phrasebook_size_matches_the_rendered_rows(client, app):
    from app.learning.phrasebook import build_rows, phrasebook_size
    from app.learning.service import get_or_create_local_user
    from app.models_language import Language

    client.get("/ko/phrasebook")
    with app.app_context():
        language = Language.query.filter_by(code="ko").first()
        user = get_or_create_local_user()
        assert phrasebook_size(language) == len(
            build_rows(language, user.id, app.config["AUDIO_DIR"])
        )


def test_today_links_to_the_phrasebook(client):
    body = client.get("/ko/learn").get_data(as_text=True)

    assert 'href="/ko/phrasebook"' in body
    assert "phrases and terms" in body


def test_generate_phrasebook_audio_dry_run(app, runner):
    result = runner.invoke(
        args=["generate-phrasebook-audio", "--language", "ko", "--dry-run"]
    )

    assert result.exit_code == 0
    assert "Dry run: would generate" in result.output
    assert "Good morning" in result.output
