"""Construct-lesson content, validation, exercise generation, and routes."""

import json
import re
from dataclasses import replace
from datetime import UTC, datetime, timedelta

import pytest

from app import db
from app.languages.am_constructs import AMHARIC_CONSTRUCTS
from app.languages.constructs import (
    ConstructCheck,
    ConstructForm,
    ConstructLesson,
    ConstructPack,
    ConstructPair,
    ConstructUseTask,
    validate_construct_pack,
)
from app.languages.seed import seed_amharic
from app.learning.constructs import (
    CONSTRUCT_PACKS,
    build_exercises,
    constructs_for,
    lesson_payload,
)
from app.learning.evidence import (
    due_checkins,
    evidence_summary,
    next_quick_win,
    record_attempt,
)
from app.learning.scheduler import utcnow
from app.learning.seed_data import seed_content
from app.learning.service import get_or_create_local_user
from app.models import (
    ContentReport,
    Item,
    PracticeEvidence,
    ReviewCard,
    ReviewLog,
)
from app.models_language import Language


def _ethiopic(text):
    return all("\u1200" <= char <= "\u137f" or char.isspace() for char in text)


def _hangul(text):
    return all(
        "\uac00" <= char <= "\ud7a3" or char.isspace() for char in text
    )


def test_every_registered_pack_validates():
    for code, pack in CONSTRUCT_PACKS.items():
        validate_construct_pack(pack)
        assert pack.lessons, code


def test_registry_is_language_scoped():
    assert constructs_for("am").language_code == "am"
    assert constructs_for("ko").language_code == "ko"
    assert constructs_for("fr") is None
    assert constructs_for(None) is None


def test_amharic_final_m_lesson_has_five_pairs():
    pack = constructs_for("am")
    lesson = pack.lessons[0]
    assert lesson.slug == "final-m"
    assert lesson.marker == "ም"
    assert lesson.marker_position == "suffix"
    assert lesson.marker_label() == "-ም"
    assert len(lesson.pairs) == 5
    assert lesson.exercise_count() == 16

    pairs = {pair.base.text: pair for pair in lesson.pairs}
    assert list(pairs) == ["ምን", "ማን", "መቼ", "የት", "አንድ"]
    assert pairs["ምን"].result.text == "ምንም"
    assert pairs["ምን"].result.gloss == "nothing / anything"
    assert pairs["ማን"].result.text == "ማንም"
    assert pairs["መቼ"].result.text == "መቼም"
    assert pairs["የት"].result.text == "የትም"
    assert pairs["አንድ"].result.text == "አንድም"
    for pair in lesson.pairs:
        assert pair.result.text == pair.base.text + "ም"
        assert _ethiopic(pair.base.text)
        assert _ethiopic(pair.result.text)


def test_korean_do_lesson_has_five_pairs():
    pack = constructs_for("ko")
    lesson = pack.lessons[0]
    assert lesson.slug == "do-also"
    assert lesson.marker == "도"
    assert lesson.marker_position == "suffix"
    assert lesson.marker_label() == "-도"
    assert len(lesson.pairs) == 5
    assert lesson.exercise_count() == 16

    pairs = {pair.base.text: pair for pair in lesson.pairs}
    assert pairs["나"].result.text == "나도"
    assert pairs["커피"].result.text == "커피도"
    assert pairs["오늘"].result.text == "오늘도"
    for pair in lesson.pairs:
        assert pair.result.text == pair.base.text + "도"
        assert _hangul(pair.base.text)
        assert _hangul(pair.result.text)


@pytest.mark.parametrize("code", ["am", "ko"])
def test_exercise_generation_is_complete_and_playable(code):
    pack = constructs_for(code)
    for lesson in pack.lessons:
        exercises = build_exercises(lesson)
        assert len(exercises) == lesson.exercise_count()
        assert len({exercise.id for exercise in exercises}) == len(exercises)

        kinds = [exercise.kind for exercise in exercises]
        assert kinds.count("transform") == len(lesson.pairs)
        assert kinds.count("meaning") == len(lesson.pairs)
        assert kinds.count("identify") == len(lesson.pairs)
        assert kinds.count("check") == len(lesson.checks)

        for exercise in exercises:
            values = [option.value for option in exercise.options]
            assert len(values) >= 2, exercise.id
            assert len(set(values)) == len(values), exercise.id
            assert exercise.answer in values, exercise.id
            assert exercise.prompt.strip(), exercise.id
            assert exercise.explanation.strip(), exercise.id
            assert exercise.kind_label.strip(), exercise.id

        payload = lesson_payload(pack, lesson)
        assert payload["language"] == code
        assert len(payload["exercises"]) == len(exercises)
        assert payload["exercises"][0]["options"]


def _use_tasks():
    return (
        ConstructUseTask(
            id="use-a",
            prompt="Complete: first with x.",
            before="",
            after="ok",
            answer="ax",
            tiles=("a", "ax"),
            translation="First with x.",
            explanation="a + x = ax.",
        ),
    )


def _checkin_tasks():
    return (
        ConstructUseTask(
            id="checkin-b",
            prompt="Complete: second with x.",
            before="",
            after="now",
            answer="bx",
            tiles=("b", "bx"),
            translation="Second with x.",
            explanation="b + x = bx.",
        ),
        ConstructUseTask(
            id="checkin-a",
            prompt="Complete: first with x.",
            before="",
            after="later",
            answer="ax",
            tiles=("a", "ax"),
            translation="First with x.",
            explanation="a + x = ax.",
        ),
    )


def _lesson(
    pairs,
    checks=(),
    slug="test",
    marker="x",
    uses=None,
    checkins=None,
):
    return ConstructLesson(
        slug=slug,
        title="Test",
        summary="Test lesson",
        rule_title="Add x",
        marker=marker,
        marker_position="suffix",
        explanation=("Test rule.",),
        pairs=tuple(pairs),
        checks=tuple(checks),
        uses=_use_tasks() if uses is None else uses,
        checkins=_checkin_tasks() if checkins is None else checkins,
    )


def _pack(lesson):
    return ConstructPack(
        language_code="xx",
        language_name="Test",
        eyebrow="Construct lessons",
        heading="Test",
        intro="",
        provenance="",
        lessons=(lesson,),
    )


def _pairs():
    return (
        ConstructPair(
            ConstructForm("a", "a", "first"),
            ConstructForm("ax", "ax", "first with x"),
        ),
        ConstructPair(
            ConstructForm("b", "b", "second"),
            ConstructForm("bx", "bx", "second with x"),
        ),
    )


def test_validation_rejects_a_rule_mismatch():
    lesson = _lesson(
        (
            ConstructPair(
                ConstructForm("a", "a", "first"),
                ConstructForm("a", "a", "first"),
            ),
            ConstructPair(
                ConstructForm("b", "b", "second"),
                ConstructForm("bx", "bx", "second with x"),
            ),
        )
    )

    with pytest.raises(ValueError, match="builds"):
        validate_construct_pack(_pack(lesson))


def test_validation_requires_at_least_two_pairs():
    lesson = _lesson(_pairs()[:1])

    with pytest.raises(ValueError, match="at least two pairs"):
        validate_construct_pack(_pack(lesson))


def test_validation_rejects_duplicate_slugs():
    lesson = _lesson(_pairs())
    pack = ConstructPack(
        language_code="xx",
        language_name="Test",
        eyebrow="Construct lessons",
        heading="Test",
        intro="",
        provenance="",
        lessons=(lesson, lesson),
    )

    with pytest.raises(ValueError, match="duplicate slug"):
        validate_construct_pack(pack)


def test_validation_rejects_a_check_answer_outside_options():
    check = ConstructCheck(
        prompt="Pick one",
        options=("one", "two"),
        answer="three",
        explanation="",
    )

    with pytest.raises(ValueError, match="not an option"):
        validate_construct_pack(_pack(_lesson(_pairs(), checks=(check,))))


def test_marker_label_supports_prefix_and_no_marker():
    prefix = ConstructLesson(
        slug="pre",
        title="",
        summary="",
        rule_title="",
        marker="un",
        marker_position="prefix",
        explanation=("",),
        pairs=_pairs(),
    )
    assert prefix.marker_label() == "un-"

    none = ConstructLesson(
        slug="none",
        title="",
        summary="",
        rule_title="",
        marker="",
        marker_position="none",
        explanation=("",),
        pairs=_pairs(),
    )
    assert none.marker_label() == ""


def test_validation_rejects_a_marker_for_no_marker_lessons():
    lesson = ConstructLesson(
        slug="none",
        title="Test",
        summary="Test lesson",
        rule_title="Add x",
        marker="x",
        marker_position="none",
        explanation=("Test rule.",),
        pairs=_pairs(),
    )

    with pytest.raises(ValueError, match="position is none"):
        validate_construct_pack(_pack(lesson))


def test_validation_rejects_duplicate_result_glosses():
    lesson = _lesson(
        (
            ConstructPair(
                ConstructForm("a", "a", "first"),
                ConstructForm("ax", "ax", "same"),
            ),
            ConstructPair(
                ConstructForm("b", "b", "second"),
                ConstructForm("bx", "bx", "same"),
            ),
        )
    )

    with pytest.raises(ValueError, match="duplicate result gloss"):
        validate_construct_pack(_pack(lesson))


def test_prefix_explanation_uses_prefix_order():
    uses = (
        ConstructUseTask(
            id="use-a",
            prompt="Complete: first.",
            before="",
            after="ok",
            answer="una",
            tiles=("a", "una"),
            translation="First with un.",
            explanation="un- + a = una.",
        ),
    )
    checkins = (
        ConstructUseTask(
            id="checkin-b",
            prompt="Complete: second.",
            before="",
            after="now",
            answer="unb",
            tiles=("b", "unb"),
            translation="Second with un.",
            explanation="un- + b = unb.",
        ),
        ConstructUseTask(
            id="checkin-a",
            prompt="Complete: first.",
            before="",
            after="later",
            answer="una",
            tiles=("a", "una"),
            translation="First with un.",
            explanation="un- + a = una.",
        ),
    )
    lesson = ConstructLesson(
        slug="pre",
        title="Test",
        summary="Test lesson",
        rule_title="Add un-",
        marker="un",
        marker_position="prefix",
        explanation=("Test rule.",),
        pairs=(
            ConstructPair(
                ConstructForm("a", "a", "first"),
                ConstructForm("una", "una", "first with un"),
            ),
            ConstructPair(
                ConstructForm("b", "b", "second"),
                ConstructForm("unb", "unb", "second with un"),
            ),
        ),
        uses=uses,
        checkins=checkins,
    )
    validate_construct_pack(_pack(lesson))
    first = build_exercises(lesson)[0]

    assert "un- + a (a) = una (una)" in first.explanation


def test_constructs_index_and_lesson_pages_render(client):
    index = client.get("/am/constructs")
    assert index.status_code == 200
    index_body = index.get_data(as_text=True)
    assert "One rule, more words." in index_body
    assert "Five words in, ten words out" in index_body
    assert "/am/constructs/final-m" in index_body
    assert "16 questions" in index_body

    lesson = client.get("/am/constructs/final-m")
    assert lesson.status_code == 200
    body = lesson.get_data(as_text=True)
    assert "Five words in, ten words out" in body
    assert "ምንም" in body
    assert 'id="construct-data"' in body
    assert 'id="construct-practice"' in body
    assert 'id="construct-drill"' in body
    assert 'id="construct-next"' in body
    assert "0 / 16 done" in body
    assert "js/constructs.js" in body
    assert 'data-first-visit="kiku-help-constructs"' in body
    assert 'id="construct-use"' in body
    assert body.count("data-use-task") == 3
    assert "One tap builds a real sentence." in body
    assert "js/use_task.js" in body
    assert 'id="construct-speaker-check"' in body
    assert "data-content-flag" in body
    assert "Hand-curated starter content, not native-checked." in body
    assert "Source:" in body

    match = re.search(
        r'<script type="application/json" id="construct-data">(.*?)</script>',
        body,
        re.DOTALL,
    )
    assert match is not None
    payload = json.loads(match.group(1))
    assert payload["language"] == "am"
    assert payload["lesson"]["slug"] == "final-m"
    assert len(payload["exercises"]) == 16

    korean = client.get("/ko/constructs/do-also")
    assert korean.status_code == 200
    ko_body = korean.get_data(as_text=True)
    assert "커피도" in ko_body
    assert 'lang="ko"' in ko_body
    assert "0 / 16 done" in ko_body


def test_construct_pages_404_without_pack_or_lesson(client):
    assert client.get("/fr/constructs").status_code == 404
    assert client.get("/am/constructs/nope").status_code == 404
    assert client.get("/am/constructs/do-also").status_code == 404
    assert client.get("/ko/constructs/final-m").status_code == 404


def test_construct_lessons_linked_from_nav_and_courses(client, app):
    with app.app_context():
        seed_content()
        seed_amharic()

    for code in ("am", "ko"):
        page = client.get(f"/{code}/learn").get_data(as_text=True)
        assert f"/{code}/constructs" in page
        assert "Constructs" in page

        course = client.get(
            "/am/learn/fidel" if code == "am" else "/ko/learn/hangul"
        ).get_data(as_text=True)
        assert f"/{code}/constructs" in course


def test_command_palette_indexes_construct_lessons(client, app):
    with app.app_context():
        seed_content()
        seed_amharic()

    for code in ("am", "ko"):
        response = client.get(f"/api/command-index?lang={code}")
        assert response.status_code == 200
        commands = {
            command["id"]: command
            for command in response.get_json()["commands"]
        }
        assert "nav:constructs" in commands
        assert commands["nav:constructs"]["url"] == f"/{code}/constructs"


def test_lessons_have_use_and_checkin_tasks():
    for code in ("am", "ko"):
        lesson = constructs_for(code).lessons[0]
        assert len(lesson.uses) == 3
        assert len(lesson.checkins) == 2
        results = {pair.result.text for pair in lesson.pairs}
        for task in lesson.uses + lesson.checkins:
            assert task.answer in results
            assert task.answer in task.tiles
            assert len(task.tiles) >= 2
            assert len(set(task.tiles)) == len(task.tiles)
            assert task.answer not in (task.before, task.after)
            assert (task.before + task.after).strip()
            assert task.translation
            assert task.explanation


def test_validation_rejects_missing_use_or_checkin_tasks():
    lesson = _lesson(_pairs(), uses=())
    with pytest.raises(ValueError, match="at least one use task"):
        validate_construct_pack(_pack(lesson))

    lesson = _lesson(_pairs(), checkins=())
    with pytest.raises(ValueError, match="at least two check-in tasks"):
        validate_construct_pack(_pack(lesson))

    lesson = _lesson(_pairs(), checkins=_checkin_tasks()[:1])
    with pytest.raises(ValueError, match="at least two check-in tasks"):
        validate_construct_pack(_pack(lesson))


def test_validation_rejects_bad_task_tiles_and_frame():
    bad_task = ConstructUseTask(
        id="bad",
        prompt="Complete.",
        before="",
        after="ok",
        answer="ax",
        tiles=("ax",),
        translation="Bad.",
        explanation="Bad.",
    )
    lesson = _lesson(_pairs(), uses=(bad_task,))
    with pytest.raises(ValueError, match="unique tiles"):
        validate_construct_pack(_pack(lesson))

    no_frame = ConstructUseTask(
        id="bad",
        prompt="Complete.",
        before="",
        after="",
        answer="ax",
        tiles=("a", "ax"),
        translation="Bad.",
        explanation="Bad.",
    )
    lesson = _lesson(_pairs(), uses=(no_frame,))
    with pytest.raises(ValueError, match="empty frame"):
        validate_construct_pack(_pack(lesson))


def test_provenance_validation_and_labels():
    checked = ConstructLesson(
        slug="checked",
        title="Test",
        summary="Test lesson",
        rule_title="Add x",
        marker="x",
        marker_position="suffix",
        explanation=("Test rule.",),
        pairs=_pairs(),
        uses=_use_tasks(),
        checkins=_checkin_tasks(),
        source="A native speaker's notes.",
        review_state="native_checked",
        speaker="Speaker A",
        reviewed_on="2026-12-14",
    )
    validate_construct_pack(_pack(checked))
    assert (
        checked.provenance_label()
        == "Native-checked by Speaker A on 2026-12-14."
    )

    unchecked = _lesson(_pairs())
    assert "not native-checked" in unchecked.provenance_label()

    missing_speaker = ConstructLesson(
        **{**checked.__dict__, "speaker": ""}
    )
    with pytest.raises(ValueError, match="requires a speaker"):
        validate_construct_pack(_pack(missing_speaker))

    bad_date = ConstructLesson(
        **{**checked.__dict__, "reviewed_on": "yesterday"}
    )
    with pytest.raises(ValueError, match="YYYY-MM-DD"):
        validate_construct_pack(_pack(bad_date))

    bad_state = ConstructLesson(
        **{**checked.__dict__, "review_state": "maybe"}
    )
    with pytest.raises(ValueError, match="unknown review state"):
        validate_construct_pack(_pack(bad_state))


def test_validation_rejects_unsafe_audio_paths():
    good_pairs = (
        ConstructPair(
            ConstructForm(
                "a",
                "a",
                "first",
                audio_path="/static/audio/speaker_a.mp3",
                speaker="Speaker A",
            ),
            ConstructForm("ax", "ax", "first with x"),
        ),
        _pairs()[1],
    )
    validate_construct_pack(_pack(_lesson(good_pairs)))

    bad_pairs = (
        ConstructPair(
            ConstructForm(
                "a",
                "a",
                "first",
                audio_path="/static/audio/../secret.mp3",
            ),
            ConstructForm("ax", "ax", "first with x"),
        ),
        _pairs()[1],
    )
    with pytest.raises(ValueError, match="unsafe audio path"):
        validate_construct_pack(_pack(_lesson(bad_pairs)))


def test_record_attempt_is_first_attempt_and_language_scoped(app):
    with app.app_context():
        seed_content()
        seed_amharic()
        user = get_or_create_local_user()
        amharic = Language.query.filter_by(code="am").one()
        korean = Language.query.filter_by(code="ko").one()
        baseline = datetime(2026, 12, 1, 9, 0, tzinfo=UTC)

        row, created = record_attempt(
            user.id,
            amharic.id,
            "construct",
            "final-m",
            "saw-nothing",
            "learn",
            True,
            "ምንም",
            now=baseline,
        )
        assert created is True
        assert row.passed is True

        again, created_again = record_attempt(
            user.id,
            amharic.id,
            "construct",
            "final-m",
            "saw-nothing",
            "learn",
            True,
            "ምንም",
            now=baseline + timedelta(days=2),
        )
        assert created_again is False
        assert again.id == row.id

        assert due_checkins(
            user.id, amharic.id, now=baseline + timedelta(days=6, hours=23)
        ) == []
        due = due_checkins(
            user.id, amharic.id, now=baseline + timedelta(days=7)
        )
        assert len(due) == 1
        assert due[0]["stage"] == "day7"
        assert due[0]["task"].id == "checkin-dont-want-anything"
        assert due[0]["due_at"] == baseline + timedelta(days=7)
        assert due_checkins(
            user.id, korean.id, now=baseline + timedelta(days=8)
        ) == []


def test_delayed_checkin_summary_and_30_day_stage(app):
    with app.app_context():
        seed_amharic()
        user = get_or_create_local_user()
        amharic = Language.query.filter_by(code="am").one()
        baseline = datetime(2026, 11, 1, 9, 0, tzinfo=UTC)
        record_attempt(
            user.id,
            amharic.id,
            "construct",
            "final-m",
            "saw-nothing",
            "learn",
            True,
            "ምንም",
            now=baseline,
        )
        summary = evidence_summary(
            user.id, amharic.id, now=baseline + timedelta(days=8)
        )
        assert summary["day7"]["done"] == 0
        assert summary["day7"]["eligible"] == 1
        assert summary["pending"] == 1

        record_attempt(
            user.id,
            amharic.id,
            "construct",
            "final-m",
            "checkin-dont-want-anything",
            "day7",
            True,
            "ምንም",
            now=baseline + timedelta(days=8),
        )
        assert due_checkins(
            user.id, amharic.id, now=baseline + timedelta(days=10)
        ) == []
        due30 = due_checkins(
            user.id, amharic.id, now=baseline + timedelta(days=30)
        )
        assert len(due30) == 1
        assert due30[0]["stage"] == "day30"
        assert due30[0]["task"].id == "checkin-saw-no-one"

        record_attempt(
            user.id,
            amharic.id,
            "construct",
            "final-m",
            "checkin-saw-no-one",
            "day30",
            False,
            "ምንም",
            now=baseline + timedelta(days=30),
        )
        summary = evidence_summary(
            user.id, amharic.id, now=baseline + timedelta(days=31)
        )
        assert summary["day7"] == {"done": 1, "passed": 1, "eligible": 1}
        assert summary["day30"] == {"done": 1, "passed": 0, "eligible": 1}
        assert summary["pending"] == 0
        assert due_checkins(
            user.id, amharic.id, now=baseline + timedelta(days=40)
        ) == []


def test_next_quick_win_rotates_after_attempts(app):
    with app.app_context():
        seed_amharic()
        user = get_or_create_local_user()
        amharic = Language.query.filter_by(code="am").one()
        first = next_quick_win(user.id, amharic.id, "am")
        assert first["task"].id == "saw-nothing"

        record_attempt(
            user.id,
            amharic.id,
            "construct",
            "final-m",
            "saw-nothing",
            "learn",
            True,
            "ምንም",
        )
        second = next_quick_win(user.id, amharic.id, "am")
        assert second["task"].id == "no-one-came"
        assert next_quick_win(user.id, amharic.id, "fr") is None


def test_learn_attempt_records_baseline_without_review_cards(client, app):
    with app.app_context():
        seed_amharic()
        cards_before = ReviewCard.query.count()
        assert ReviewLog.query.count() == 0

    wrong = client.post(
        "/am/constructs/final-m/attempt",
        json={"stage": "learn", "task_id": "saw-nothing", "answer": "ማንም"},
    )
    assert wrong.status_code == 200
    assert wrong.get_json()["correct"] is False
    with app.app_context():
        assert PracticeEvidence.query.count() == 0

    right = client.post(
        "/am/constructs/final-m/attempt",
        json={"stage": "learn", "task_id": "saw-nothing", "answer": "ምንም"},
    )
    assert right.status_code == 200
    payload = right.get_json()
    assert payload["correct"] is True
    assert payload["sentence"] == "ምንም አላየሁም"
    assert payload["translation"] == "I saw nothing."

    repeat = client.post(
        "/am/constructs/final-m/attempt",
        json={"stage": "learn", "task_id": "saw-nothing", "answer": "ምንም"},
    )
    assert repeat.status_code == 200

    with app.app_context():
        rows = PracticeEvidence.query.all()
        assert len(rows) == 1
        assert rows[0].surface == "construct"
        assert rows[0].slug == "final-m"
        assert rows[0].task_id == "saw-nothing"
        assert rows[0].stage == "learn"
        assert rows[0].passed is True
        assert rows[0].answer_text == "ምንም"
        assert ReviewCard.query.count() == cards_before
        assert ReviewLog.query.count() == 0


def test_learn_attempt_rejects_bad_task_and_stage(client, app):
    with app.app_context():
        seed_amharic()

    assert client.post(
        "/am/constructs/final-m/attempt",
        json={"stage": "learn", "task_id": "nope", "answer": "ምንም"},
    ).status_code == 404
    assert client.post(
        "/am/constructs/final-m/attempt",
        json={"stage": "someday", "task_id": "saw-nothing", "answer": "ምንም"},
    ).status_code == 400
    assert client.post(
        "/am/constructs/final-m/attempt",
        json={"stage": "learn", "task_id": "saw-nothing"},
    ).status_code == 400
    assert client.post(
        "/ko/constructs/final-m/attempt",
        json={"stage": "learn", "task_id": "saw-nothing", "answer": "ምንም"},
    ).status_code == 404
    assert client.post(
        "/am/constructs/final-m/attempt",
        json={
            "stage": "day7",
            "task_id": "checkin-dont-want-anything",
            "answer": "ምንም",
        },
    ).status_code == 409


def test_day7_checkin_page_and_first_attempt_evidence(client, app):
    with app.app_context():
        seed_amharic()
        user = get_or_create_local_user()
        amharic = Language.query.filter_by(code="am").one()
        record_attempt(
            user.id,
            amharic.id,
            "construct",
            "final-m",
            "saw-nothing",
            "learn",
            True,
            "ምንም",
            now=utcnow() - timedelta(days=8),
        )

    lesson_page = client.get("/am/constructs/final-m").get_data(as_text=True)
    assert "Check-in ready" in lesson_page
    assert "?check=day7#construct-checkin" in lesson_page

    checkin_page = client.get("/am/constructs/final-m?check=day7")
    assert checkin_page.status_code == 200
    body = checkin_page.get_data(as_text=True)
    assert 'id="construct-checkin"' in body
    assert "Can you still use it?" in body
    assert "Day 7 check-in" in body
    assert "I don’t want anything." in body
    assert "data-stage=\"day7\"" in body
    assert "checkin-dont-want-anything" in body
    assert 'id="construct-data"' not in body
    assert "js/constructs.js" not in body
    assert "With a negative verb, ምንም can mean" not in body
    assert 'id="construct-rule-title"' not in body

    wrong = client.post(
        "/am/constructs/final-m/attempt",
        json={
            "stage": "day7",
            "task_id": "checkin-dont-want-anything",
            "answer": "መቼም",
        },
    )
    assert wrong.status_code == 200
    payload = wrong.get_json()
    assert payload["correct"] is False
    assert payload["answer"] == "ምንም"
    assert payload["sentence"] == "ምንም አልፈልግም"
    assert payload["recorded"] is True

    again = client.post(
        "/am/constructs/final-m/attempt",
        json={
            "stage": "day7",
            "task_id": "checkin-dont-want-anything",
            "answer": "ምንም",
        },
    )
    assert again.status_code == 409

    with app.app_context():
        row = PracticeEvidence.query.filter_by(stage="day7").one()
        assert row.passed is False
        assert row.answer_text == "መቼም"

    no_due = client.get("/am/constructs/final-m?check=day7")
    assert no_due.status_code == 200
    assert "No check-in is due for this lesson right now." in no_due.get_data(
        as_text=True
    )


def test_today_surfaces_quick_win_and_due_checkin(client, app):
    with app.app_context():
        seed_amharic()
        user = get_or_create_local_user()
        amharic = Language.query.filter_by(code="am").one()
        record_attempt(
            user.id,
            amharic.id,
            "construct",
            "final-m",
            "saw-nothing",
            "learn",
            True,
            "ምንም",
            now=utcnow() - timedelta(days=8),
        )

    body = client.get("/am/learn").get_data(as_text=True)
    assert 'id="quick-win"' in body
    assert "Use it now" in body
    assert "A correct tap saves a use baseline" in body
    assert "Add -ም to the end" in body
    assert "js/use_task.js" in body
    assert 'id="return-checks"' in body
    assert "Can you still do it?" in body
    assert "Day 7 check-in" in body
    assert "/am/constructs/final-m?check=day7#construct-checkin" in body


def test_progress_separates_use_checkins_from_retention(client, app):
    with app.app_context():
        seed_amharic()
        user = get_or_create_local_user()
        amharic = Language.query.filter_by(code="am").one()
        baseline = utcnow() - timedelta(days=8)
        record_attempt(
            user.id,
            amharic.id,
            "construct",
            "final-m",
            "saw-nothing",
            "learn",
            True,
            "ምንም",
            now=baseline,
        )
        record_attempt(
            user.id,
            amharic.id,
            "construct",
            "final-m",
            "checkin-dont-want-anything",
            "day7",
            True,
            "ምንም",
            now=utcnow(),
        )

    body = client.get("/am/learn/progress").get_data(as_text=True)
    assert "Use check-ins" in body
    assert "7-day passed" in body
    assert "30-day passed" in body
    assert "eligible" in body
    assert "1/1" in body
    assert "Sentence-building check-ins from construct lessons, separate from FSRS" in body
    assert "Delayed retention" in body


def test_lesson_marks_built_use_tasks_and_counts(client, app):
    with app.app_context():
        seed_amharic()
        user = get_or_create_local_user()
        amharic = Language.query.filter_by(code="am").one()
        record_attempt(
            user.id,
            amharic.id,
            "construct",
            "final-m",
            "saw-nothing",
            "learn",
            True,
            "ምንም",
        )

    body = client.get("/am/constructs/final-m").get_data(as_text=True)
    normalized = " ".join(body.split())
    assert "1 / 3 sentence tasks built" in normalized
    assert body.count("construct-use-task is-solved") == 1
    assert "Correct. I saw nothing." in normalized


def test_construct_content_report_captures_snapshot_and_credit(client, app):
    with app.app_context():
        seed_amharic()
        amharic = Language.query.filter_by(code="am").one()
        amharic_id = amharic.id

    response = client.post(
        "/api/content-reports",
        json={
            "lang": "am",
            "surface": "construct",
            "construct_slug": "final-m",
            "kind": "naturalness",
            "suggested_text": "A native speaker's version.",
            "context": "to a friend",
            "note": "Checked with my aunt.",
            "attribution": "Speaker A",
        },
    )
    assert response.status_code == 201
    with app.app_context():
        report = ContentReport.query.one()
        assert report.surface == "construct"
        assert report.construct_slug == "final-m"
        assert report.snapshot_text == (
            "Five words in, ten words out — Add -ም to the end — "
            "ምን → ምንም / ማን → ማንም / መቼ → መቼም / የት → የትም / አንድ → አንድም"
        )
        assert report.attribution == "Speaker A"
        assert report.language_id == amharic_id


def test_construct_content_report_validation_and_cli(client, app, runner):
    with app.app_context():
        seed_amharic()
        seed_content()

    assert client.post(
        "/api/content-reports",
        json={"lang": "am", "surface": "construct", "kind": "other"},
    ).status_code == 400
    assert client.post(
        "/api/content-reports",
        json={
            "lang": "am",
            "surface": "construct",
            "construct_slug": "nope",
            "kind": "other",
        },
    ).status_code == 404
    assert client.post(
        "/api/content-reports",
        json={
            "lang": "ko",
            "surface": "construct",
            "construct_slug": "final-m",
            "kind": "other",
        },
    ).status_code == 404
    assert client.post(
        "/api/content-reports",
        json={
            "lang": "am",
            "surface": "construct",
            "construct_slug": "final-m",
            "pair_index": 99,
            "kind": "other",
        },
    ).status_code == 400
    assert client.post(
        "/api/content-reports",
        json={
            "lang": "am",
            "surface": "review",
            "construct_slug": "final-m",
            "kind": "other",
        },
    ).status_code == 400

    created = client.post(
        "/api/content-reports",
        json={
            "lang": "am",
            "surface": "construct",
            "construct_slug": "final-m",
            "pair_index": 0,
            "kind": "naturalness",
            "attribution": "Speaker B",
        },
    )
    assert created.status_code == 201
    listed = runner.invoke(args=["content-reports"])
    assert listed.exit_code == 0, listed.output
    assert "construct: final-m pair 0" in listed.output
    assert "Speaker B" in listed.output

    with app.app_context():
        report_id = ContentReport.query.one().id

    closed = runner.invoke(
        args=["content-report-close", str(report_id), "--status", "accepted"]
    )
    assert closed.exit_code == 0, closed.output
    assert "Construct reports never mark a lesson checked automatically" in closed.output

    reopened = client.post(
        "/api/content-reports",
        json={
            "lang": "am",
            "surface": "construct",
            "construct_slug": "final-m",
            "kind": "meaning",
        },
    )
    assert reopened.status_code == 201

    audit = runner.invoke(args=["construct-audit", "--language", "am"])
    assert audit.exit_code == 0, audit.output
    assert "am:" in audit.output
    assert "final-m" in audit.output
    assert "open reports: 1" in audit.output

    unknown = runner.invoke(args=["construct-audit", "--language", "fr"])
    assert unknown.exit_code != 0
    assert "No construct pack for fr" in unknown.output


def test_late_return_offers_day7_then_day30_in_order(app):
    with app.app_context():
        seed_amharic()
        user = get_or_create_local_user()
        amharic = Language.query.filter_by(code="am").one()
        baseline = datetime(2026, 11, 1, 9, 0, tzinfo=UTC)
        record_attempt(
            user.id,
            amharic.id,
            "construct",
            "final-m",
            "saw-nothing",
            "learn",
            True,
            "ምንም",
            now=baseline,
        )
        late = baseline + timedelta(days=31)
        due = due_checkins(user.id, amharic.id, now=late)
        assert len(due) == 1
        assert due[0]["stage"] == "day7"
        assert due[0]["task"].id == "checkin-dont-want-anything"

        record_attempt(
            user.id,
            amharic.id,
            "construct",
            "final-m",
            "checkin-dont-want-anything",
            "day7",
            True,
            "ምንም",
            now=late,
        )
        due = due_checkins(user.id, amharic.id, now=late)
        assert len(due) == 1
        assert due[0]["stage"] == "day30"
        assert due[0]["task"].id == "checkin-saw-no-one"


def test_record_attempt_validation_and_baseline_requirement(app):
    with app.app_context():
        seed_amharic()
        user = get_or_create_local_user()
        amharic = Language.query.filter_by(code="am").one()

        with pytest.raises(ValueError, match="Unknown evidence surface"):
            record_attempt(
                user.id, amharic.id, "unknown", "final-m", "x", "learn", True
            )
        with pytest.raises(ValueError, match="Unknown evidence stage"):
            record_attempt(
                user.id, amharic.id, "construct", "final-m", "x", "later", True
            )
        with pytest.raises(ValueError, match="learned baseline"):
            record_attempt(
                user.id,
                amharic.id,
                "construct",
                "final-m",
                "checkin-dont-want-anything",
                "day7",
                True,
                "ምንም",
            )

        row, created = record_attempt(
            user.id,
            amharic.id,
            "construct",
            "final-m",
            "saw-nothing",
            "learn",
            True,
            "x" * 400,
        )
        assert created is True
        assert len(row.answer_text) == 300


def test_evidence_summary_ignores_checkins_without_baseline(app):
    with app.app_context():
        seed_amharic()
        user = get_or_create_local_user()
        amharic = Language.query.filter_by(code="am").one()
        row = PracticeEvidence(
            user_id=user.id,
            language_id=amharic.id,
            surface="construct",
            slug="final-m",
            task_id="checkin-dont-want-anything",
            stage="day7",
            passed=True,
            created_at=utcnow(),
        )
        db.session.add(row)
        db.session.commit()

        summary = evidence_summary(user.id, amharic.id)
        assert summary["day7"]["done"] == 0
        assert summary["lessons"][0]["day7"] is None
        assert summary["has_data"] is False


def test_next_quick_win_falls_back_and_rejects_mismatch(app):
    with app.app_context():
        seed_content()
        seed_amharic()
        user = get_or_create_local_user()
        amharic = Language.query.filter_by(code="am").one()
        korean = Language.query.filter_by(code="ko").one()

        assert next_quick_win(user.id, amharic.id, "ko") is None
        assert next_quick_win(user.id, korean.id, "am") is None

        for task_id, answer in (
            ("saw-nothing", "ምንም"),
            ("no-one-came", "ማንም"),
            ("went-nowhere", "የትም"),
        ):
            record_attempt(
                user.id,
                amharic.id,
                "construct",
                "final-m",
                task_id,
                "learn",
                True,
                answer,
            )
        assert next_quick_win(user.id, amharic.id, "am")["task"].id == "saw-nothing"


def test_day30_checkin_page_and_attempt(client, app):
    with app.app_context():
        seed_amharic()
        user = get_or_create_local_user()
        amharic = Language.query.filter_by(code="am").one()
        baseline = utcnow() - timedelta(days=31)
        record_attempt(
            user.id,
            amharic.id,
            "construct",
            "final-m",
            "saw-nothing",
            "learn",
            True,
            "ምንም",
            now=baseline,
        )
        record_attempt(
            user.id,
            amharic.id,
            "construct",
            "final-m",
            "checkin-dont-want-anything",
            "day7",
            False,
            "መቼም",
            now=baseline + timedelta(days=8),
        )

    page = client.get("/am/constructs/final-m?check=day30")
    assert page.status_code == 200
    body = page.get_data(as_text=True)
    assert "Day 30 check-in" in body
    assert "checkin-saw-no-one" in body
    assert "I saw no one." in body

    wrong_task = client.post(
        "/am/constructs/final-m/attempt",
        json={
            "stage": "day30",
            "task_id": "checkin-dont-want-anything",
            "answer": "ምንም",
        },
    )
    assert wrong_task.status_code == 400

    correct = client.post(
        "/am/constructs/final-m/attempt",
        json={
            "stage": "day30",
            "task_id": "checkin-saw-no-one",
            "answer": "ማንም",
        },
    )
    assert correct.status_code == 200
    payload = correct.get_json()
    assert payload["correct"] is True
    assert payload["sentence"] == "ማንም አላየሁም"

    with app.app_context():
        row = PracticeEvidence.query.filter_by(stage="day30").one()
        assert row.passed is True

    notice = client.get("/am/constructs/final-m?check=bogus")
    assert notice.status_code == 200
    assert "That check-in is not available." in notice.get_data(as_text=True)


def test_construct_evidence_is_language_scoped_in_ui(client, app):
    with app.app_context():
        seed_content()
        seed_amharic()
        user = get_or_create_local_user()
        amharic = Language.query.filter_by(code="am").one()
        record_attempt(
            user.id,
            amharic.id,
            "construct",
            "final-m",
            "saw-nothing",
            "learn",
            True,
            "ምንም",
            now=utcnow() - timedelta(days=8),
        )

    am_today = client.get("/am/learn").get_data(as_text=True)
    assert 'id="return-checks"' in am_today
    assert "Five words in, ten words out" in am_today

    ko_today = client.get("/ko/learn").get_data(as_text=True)
    assert 'id="return-checks"' not in ko_today
    assert "Five words in, ten words out" not in ko_today
    assert "Use it now" in ko_today

    am_progress = client.get("/am/learn/progress").get_data(as_text=True)
    ko_progress = client.get("/ko/learn/progress").get_data(as_text=True)
    assert "Use check-ins" in am_progress
    assert "Use check-ins" not in ko_progress


def test_progress_hides_checkins_before_any_baseline(client, app):
    with app.app_context():
        seed_amharic()

    body = client.get("/am/learn/progress").get_data(as_text=True)
    assert "Use check-ins" not in body


def test_provenance_summary_and_unchecked_date_validation():
    base = _lesson(_pairs())
    checked = replace(
        base,
        slug="checked",
        review_state="native_checked",
        speaker="Speaker A",
        reviewed_on="2026-12-14",
        provenance_note="Reviewed live.",
    )
    unchecked = replace(base, slug="unchecked")
    validate_construct_pack(_pack(checked))
    assert checked.provenance_label() == (
        "Native-checked by Speaker A on 2026-12-14. Reviewed live."
    )

    all_checked = ConstructPack(
        language_code="xx",
        language_name="Test",
        eyebrow="",
        heading="",
        intro="",
        provenance="Starter",
        lessons=(checked,),
    )
    assert all_checked.provenance_label() == (
        "Every lesson has been speaker-checked."
    )
    partial = replace(all_checked, lessons=(checked, unchecked))
    assert "1 of 2 lessons are speaker-checked" in partial.provenance_label()
    none = replace(all_checked, lessons=(unchecked,))
    assert none.provenance_label() == "Starter"

    bad_date = replace(base, reviewed_on="yesterday")
    with pytest.raises(ValueError, match="YYYY-MM-DD"):
        validate_construct_pack(_pack(bad_date))


def test_validation_marker_and_task_branch_edges():
    with pytest.raises(ValueError, match="marker is required"):
        validate_construct_pack(_pack(replace(_lesson(_pairs()), marker="")))
    with pytest.raises(ValueError, match="unknown marker position"):
        validate_construct_pack(
            _pack(replace(_lesson(_pairs()), marker_position="middle"))
        )
    duplicate_use = replace(_use_tasks()[0], id="same")
    duplicate_checkin = replace(_checkin_tasks()[0], id="same")
    with pytest.raises(ValueError, match="duplicate task id"):
        validate_construct_pack(
            _pack(
                _lesson(
                    _pairs(),
                    uses=(duplicate_use,),
                    checkins=(duplicate_checkin, _checkin_tasks()[1]),
                )
            )
        )


def test_validation_rejects_more_unsafe_audio_paths():
    for path in (
        "/tmp/speaker.mp3",
        "/static/audio/sub/speaker.mp3",
        "/static/audio/speaker\\x.mp3",
    ):
        bad_pairs = (
            ConstructPair(
                ConstructForm("a", "a", "first", audio_path=path),
                ConstructForm("ax", "ax", "first with x"),
            ),
            _pairs()[1],
        )
        with pytest.raises(ValueError, match="unsafe audio path"):
            validate_construct_pack(_pack(_lesson(bad_pairs)))


def test_checked_lesson_renders_provenance_and_speaker_audio(
    client, app, monkeypatch
):
    with app.app_context():
        seed_amharic()
    lesson = AMHARIC_CONSTRUCTS.lessons[0]
    first_pair = replace(
        lesson.pairs[0],
        base=replace(
            lesson.pairs[0].base,
            audio_path="/static/audio/am_speaker.mp3",
            speaker="Speaker A",
        ),
    )
    checked = replace(
        lesson,
        pairs=(first_pair,) + lesson.pairs[1:],
        review_state="native_checked",
        speaker="Speaker A",
        reviewed_on="2026-12-14",
        source="Live speaker session.",
    )
    pack = replace(AMHARIC_CONSTRUCTS, lessons=(checked,))
    monkeypatch.setitem(CONSTRUCT_PACKS, "am", pack)

    body = client.get("/am/constructs/final-m").get_data(as_text=True)
    assert "Native-checked by Speaker A on 2026-12-14." in body
    assert "Source: Live speaker session." in body
    assert 'src="/static/audio/am_speaker.mp3"' in body
    assert "Speaker A" in body


def test_construct_content_report_pair_snapshot_and_cross_field_guards(
    client, app
):
    with app.app_context():
        seed_amharic()
        seed_content()
        item_id = Item.query.first().id

    created = client.post(
        "/api/content-reports",
        json={
            "lang": "am",
            "surface": "construct",
            "construct_slug": "final-m",
            "pair_index": 1,
            "kind": "naturalness",
        },
    )
    assert created.status_code == 201
    with app.app_context():
        report = ContentReport.query.one()
        assert report.snapshot_text == (
            "Five words in, ten words out — Add -ም to the end — "
            "ማን → ማንም"
        )

    assert client.post(
        "/api/content-reports",
        json={
            "lang": "am",
            "surface": "construct",
            "construct_slug": "final-m",
            "pair_index": "abc",
            "kind": "other",
        },
    ).status_code == 400
    assert client.post(
        "/api/content-reports",
        json={
            "lang": "am",
            "surface": "construct",
            "construct_slug": "final-m",
            "pair_index": 1.5,
            "kind": "other",
        },
    ).status_code == 400
    assert client.post(
        "/api/content-reports",
        json={
            "lang": "am",
            "surface": "review",
            "pair_index": 0,
            "kind": "other",
        },
    ).status_code == 400
    assert client.post(
        "/api/content-reports",
        json={
            "lang": "am",
            "surface": "construct",
            "construct_slug": "final-m",
            "item_id": item_id,
            "kind": "other",
        },
    ).status_code == 400
    assert client.post(
        "/api/content-reports",
        json={
            "lang": "am",
            "surface": "construct",
            "pair_index": 0,
            "kind": "other",
        },
    ).status_code == 400
