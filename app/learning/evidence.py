"""First-attempt evidence and delayed check-ins for construct lessons.

This is separate from FSRS: nothing here touches ``ReviewCard``,
``ReviewLog``, or ``retention_signal``. Learn-stage evidence records a
successful sentence-frame attempt; delayed check-ins record the first attempt
at day 7 and day 30 so a retry cannot overwrite the evidence.
"""

from datetime import timedelta

from sqlalchemy.exc import IntegrityError

from app import db
from app.learning.constructs import checkin_task, constructs_for
from app.learning.scheduler import ensure_utc, utcnow
from app.models import PracticeEvidence
from app.models_language import Language

# Construct is the live surface; pattern is reserved for future grid evidence.
EVIDENCE_SURFACES = {"construct", "pattern"}
EVIDENCE_STAGES = ("learn", "day7", "day30")
CHECKIN_HORIZONS = (("day7", timedelta(days=7)), ("day30", timedelta(days=30)))


def record_attempt(
    user_id,
    language_id,
    surface,
    slug,
    task_id,
    stage,
    passed,
    answer_text=None,
    now=None,
):
    """Store first-attempt evidence, or return the existing row unchanged."""
    if surface not in EVIDENCE_SURFACES:
        raise ValueError("Unknown evidence surface")
    if stage not in EVIDENCE_STAGES:
        raise ValueError("Unknown evidence stage")
    if stage != "learn":
        baseline = PracticeEvidence.query.filter_by(
            user_id=user_id,
            language_id=language_id,
            surface=surface,
            slug=slug,
            stage="learn",
            passed=True,
        ).first()
        if baseline is None:
            raise ValueError("A check-in requires a learned baseline")

    existing = PracticeEvidence.query.filter_by(
        user_id=user_id,
        language_id=language_id,
        surface=surface,
        slug=slug,
        task_id=task_id,
        stage=stage,
    ).first()
    if existing is not None:
        return existing, False

    answer = (answer_text or "").strip()[:300] or None
    row = PracticeEvidence(
        user_id=user_id,
        language_id=language_id,
        surface=surface,
        slug=slug,
        task_id=task_id,
        stage=stage,
        passed=bool(passed),
        answer_text=answer,
        created_at=ensure_utc(now) if now else utcnow(),
    )
    db.session.add(row)
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        existing = PracticeEvidence.query.filter_by(
            user_id=user_id,
            language_id=language_id,
            surface=surface,
            slug=slug,
            task_id=task_id,
            stage=stage,
        ).first()
        if existing is None:
            raise
        return existing, False
    return row, True


def _pack_for_language_id(language_id):
    language = db.session.get(Language, language_id)
    if language is None:
        return None
    return constructs_for(language.code)


def _construct_rows(user_id, language_id):
    return (
        PracticeEvidence.query.filter_by(
            user_id=user_id,
            language_id=language_id,
            surface="construct",
        )
        .order_by(PracticeEvidence.created_at.asc(), PracticeEvidence.id.asc())
        .all()
    )


def _baselines(rows):
    """Earliest successful learn attempt per lesson."""
    baselines = {}
    for row in rows:
        if row.stage != "learn" or not row.passed:
            continue
        created = ensure_utc(row.created_at)
        if row.slug not in baselines or created < baselines[row.slug]:
            baselines[row.slug] = created
    return baselines


def _checkin_rows(rows):
    by_slug = {}
    for row in rows:
        if row.stage in {"day7", "day30"}:
            by_slug.setdefault(row.slug, {})[row.stage] = row
    return by_slug


def _stage_label(stage):
    return "Day 7 check-in" if stage == "day7" else "Day 30 check-in"


def due_checkins(user_id, language_id, now=None):
    """Return construct lessons with a delayed check-in due now."""
    now = ensure_utc(now or utcnow())
    pack = _pack_for_language_id(language_id)
    if pack is None:
        return []
    rows = _construct_rows(user_id, language_id)
    baselines = _baselines(rows)
    checkins = _checkin_rows(rows)
    due = []
    for lesson in pack.lessons:
        learned_at = baselines.get(lesson.slug)
        if learned_at is None:
            continue
        lesson_checkins = checkins.get(lesson.slug, {})
        if "day30" in lesson_checkins:
            continue
        due30 = learned_at + timedelta(days=30)
        due7 = learned_at + timedelta(days=7)
        if "day7" not in lesson_checkins and now >= due7:
            stage = "day7"
            due_at = due7
        elif now >= due30:
            stage = "day30"
            due_at = due30
        else:
            continue
        task = checkin_task(lesson, stage)
        if task is None:
            continue
        due.append(
            {
                "surface": "construct",
                "slug": lesson.slug,
                "lesson_title": lesson.title,
                "can_do": lesson.can_do,
                "stage": stage,
                "stage_label": _stage_label(stage),
                "task": task,
                "due_at": due_at,
                "overdue_days": max(0, (now - due_at).days),
            }
        )
    return due


def evidence_summary(user_id, language_id, now=None, due=None):
    """Honest counts for the Progress page, separate from FSRS retention."""
    now = ensure_utc(now or utcnow())
    pack = _pack_for_language_id(language_id)
    rows = _construct_rows(user_id, language_id)
    baselines = _baselines(rows)
    checkins = _checkin_rows(rows)
    if due is None:
        due = due_checkins(user_id, language_id, now=now)

    totals = {
        stage: {"done": 0, "passed": 0, "eligible": 0}
        for stage, _delta in CHECKIN_HORIZONS
    }
    lessons = []
    if pack is not None:
        for lesson in pack.lessons:
            learned_at = baselines.get(lesson.slug)
            lesson_checkins = checkins.get(lesson.slug, {})
            day7_row = lesson_checkins.get("day7") if learned_at else None
            day30_row = lesson_checkins.get("day30") if learned_at else None
            lesson_task_ids = {task.id for task in lesson.uses}
            built_task_ids = {
                row.task_id
                for row in rows
                if row.stage == "learn"
                and row.passed
                and row.slug == lesson.slug
                and row.task_id in lesson_task_ids
            }
            for stage, delta in CHECKIN_HORIZONS:
                if learned_at is not None and now >= learned_at + delta:
                    totals[stage]["eligible"] += 1
                row = day7_row if stage == "day7" else day30_row
                if row is not None:
                    totals[stage]["done"] += 1
                    if row.passed:
                        totals[stage]["passed"] += 1
            lessons.append(
                {
                    "slug": lesson.slug,
                    "title": lesson.title,
                    "learned": learned_at is not None,
                    "learned_at": learned_at,
                    "day7": day7_row,
                    "day30": day30_row,
                    "built_task_ids": built_task_ids,
                    "uses_built": len(built_task_ids),
                    "uses_total": len(lesson.uses),
                    "due": next(
                        (
                            item["stage"]
                            for item in due
                            if item["slug"] == lesson.slug
                        ),
                        None,
                    ),
                }
            )
    return {
        **totals,
        "pending": len(due),
        "has_data": bool(baselines),
        "lessons": lessons,
    }


def next_quick_win(user_id, language_id, language_code):
    """Pick the first unattempted sentence task for the active language.

    When every task has been built, fall back to the least recently built
    task for extra practice. A mismatched language id/code returns ``None``.
    """
    language = db.session.get(Language, language_id)
    if language is None or language.code != language_code:
        return None
    pack = constructs_for(language_code)
    if pack is None:
        return None
    attempted = {
        (row.slug, row.task_id): ensure_utc(row.created_at)
        for row in _construct_rows(user_id, language_id)
        if row.surface == "construct" and row.stage == "learn" and row.passed
    }
    fallback = None
    fallback_at = None
    for lesson in pack.lessons:
        for task in lesson.uses:
            if (lesson.slug, task.id) not in attempted:
                return {"lesson": lesson, "task": task}
            built_at = attempted[(lesson.slug, task.id)]
            if fallback_at is None or built_at < fallback_at:
                fallback = {"lesson": lesson, "task": task}
                fallback_at = built_at
    return fallback
