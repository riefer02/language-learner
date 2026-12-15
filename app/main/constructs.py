"""Construct lessons: bespoke rule lessons with generated practice."""

from flask import abort, g, jsonify, render_template, request

from app.learning.constructs import (
    build_exercises,
    constructs_for,
    lesson_payload,
)
from app.learning.evidence import (
    due_checkins,
    evidence_summary,
    record_attempt,
)
from app.learning.service import get_or_create_local_user
from app.main import main
from app.main.helpers import _check_csrf, _error
from app.utils.text import normalize_text


def _join_frame(task, word):
    parts = [task.before.strip(), word.strip(), task.after.strip()]
    return " ".join(part for part in parts if part)


@main.route("/<lang_code>/constructs")
def constructs():
    pack = constructs_for(g.get("lang_code"))
    if pack is None:
        abort(404)
    return render_template(
        "constructs_index.html",
        pack=pack,
        lessons=pack.lessons,
    )


@main.route("/<lang_code>/constructs/<slug>")
def construct_lesson(slug):
    pack = constructs_for(g.get("lang_code"))
    if pack is None:
        abort(404)
    lesson = next(
        (item for item in pack.lessons if item.slug == slug),
        None,
    )
    if lesson is None:
        abort(404)
    index = pack.lessons.index(lesson)

    language = g.get("language")
    user = get_or_create_local_user() if language is not None else None
    check_stage = request.args.get("check")
    checkin = None
    checkin_notice = ""
    lesson_evidence = None
    if language is not None and user is not None:
        due = due_checkins(user.id, language.id)
        summary = evidence_summary(user.id, language.id, due=due)
        lesson_evidence = next(
            (row for row in summary["lessons"] if row["slug"] == lesson.slug),
            None,
        )
        if check_stage in ("day7", "day30"):
            match = next(
                (
                    item
                    for item in due
                    if item["slug"] == lesson.slug
                    and item["stage"] == check_stage
                ),
                None,
            )
            if match is not None:
                checkin = match
            else:
                checkin_notice = (
                    "No check-in is due for this lesson right now. "
                    "Practice the lesson below, or come back when it is due."
                )
        elif check_stage:
            checkin_notice = "That check-in is not available."

    construct_data = None
    exercise_count = 0
    if checkin is None:
        exercises = build_exercises(lesson)
        exercise_count = len(exercises)
        construct_data = lesson_payload(pack, lesson, exercises)

    return render_template(
        "construct_lesson.html",
        pack=pack,
        lesson=lesson,
        lessons=pack.lessons,
        lesson_number=index + 1,
        exercise_count=exercise_count,
        construct_data=construct_data,
        checkin=checkin,
        checkin_notice=checkin_notice,
        lesson_evidence=lesson_evidence,
    )


@main.route("/<lang_code>/constructs/<slug>/attempt", methods=["POST"])
def construct_attempt(slug):
    """Grade a sentence-frame attempt on the server and record evidence.

    Learn-stage attempts record a baseline only when correct; delayed day7 and
    day30 check-ins record the first attempt whether it passes or not.
    """
    _check_csrf()
    pack = constructs_for(g.get("lang_code"))
    language = g.get("language")
    if pack is None:
        return _error("Unknown language", 404)
    if language is None:
        return _error("Active language not found", 400)
    if not request.is_json:
        return _error("Request body must be JSON", 415)
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return _error("Request body must be a JSON object", 400)

    lesson = next(
        (item for item in pack.lessons if item.slug == slug),
        None,
    )
    if lesson is None:
        return _error("Unknown lesson", 404)

    stage = str(payload.get("stage") or "learn").strip()
    if stage not in ("learn", "day7", "day30"):
        return _error("Unknown attempt stage", 400)
    task_id = str(payload.get("task_id") or "").strip()[:80]
    answer = str(payload.get("answer") or "").strip()[:300]
    if not task_id or not answer:
        return _error("A task and answer are required", 400)

    user = get_or_create_local_user()
    if stage == "learn":
        task = next((item for item in lesson.uses if item.id == task_id), None)
        if task is None:
            return _error("That task is not part of this lesson", 404)
        correct = normalize_text(answer) == normalize_text(task.answer)
        if not correct:
            return jsonify(
                {
                    "correct": False,
                    "message": "Not quite. Try another word.",
                }
            )
        record_attempt(
            user.id,
            language.id,
            "construct",
            lesson.slug,
            task.id,
            "learn",
            True,
            answer,
        )
        return jsonify(
            {
                "correct": True,
                "sentence": _join_frame(task, task.answer),
                "translation": task.translation,
                "explanation": task.explanation,
            }
        )

    due = due_checkins(user.id, language.id)
    match = next(
        (
            item
            for item in due
            if item["slug"] == lesson.slug and item["stage"] == stage
        ),
        None,
    )
    if match is None:
        return _error("This check-in is not due", 409)
    task = match["task"]
    if task.id != task_id:
        return _error("That task is not the due check-in", 400)
    correct = normalize_text(answer) == normalize_text(task.answer)
    _row, created = record_attempt(
        user.id,
        language.id,
        "construct",
        lesson.slug,
        task.id,
        stage,
        correct,
        answer,
    )
    if not created:
        return _error("This check-in was already recorded", 409)
    return jsonify(
        {
            "correct": correct,
            "answer": task.answer,
            "sentence": _join_frame(task, task.answer),
            "translation": task.translation,
            "explanation": task.explanation,
            "recorded": True,
            "stage": stage,
        }
    )
