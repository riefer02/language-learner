"""Language-scoped registry, validation, and generated practice for constructs.

A construct lesson is one productive rule plus paired forms. The practice
questions are generated deterministically from those pairs, so every language
gets the same three exercise shapes (build, meaning, find) without writing
bespoke question banks by hand.
"""

from dataclasses import dataclass

from app.languages.am_constructs import AMHARIC_CONSTRUCTS
from app.languages.constructs import (
    ConstructForm,
    ConstructLesson,
    ConstructPack,
    validate_construct_pack,
)
from app.languages.ko_constructs import KOREAN_CONSTRUCTS

CONSTRUCT_PACKS: dict[str, ConstructPack] = {
    pack.language_code: pack
    for pack in (AMHARIC_CONSTRUCTS, KOREAN_CONSTRUCTS)
}

for _pack in CONSTRUCT_PACKS.values():
    validate_construct_pack(_pack)

_KIND_LABELS = {
    "transform": "Build the word",
    "meaning": "Meaning",
    "identify": "Find the word",
    "check": "Rule check",
}


@dataclass(frozen=True)
class ConstructOption:
    value: str
    label: str
    detail: str = ""

    def to_dict(self) -> dict:
        return {
            "value": self.value,
            "label": self.label,
            "detail": self.detail,
        }


@dataclass(frozen=True)
class ConstructExercise:
    id: str
    kind: str
    kind_label: str
    prompt: str
    options: tuple[ConstructOption, ...]
    answer: str
    explanation: str

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "kind": self.kind,
            "kind_label": self.kind_label,
            "prompt": self.prompt,
            "options": [option.to_dict() for option in self.options],
            "answer": self.answer,
            "explanation": self.explanation,
        }


def constructs_for(language_code: str | None) -> ConstructPack | None:
    """Return the construct pack for a language, or ``None``."""
    return CONSTRUCT_PACKS.get(language_code or "")


def checkin_task(lesson: ConstructLesson, stage: str):
    """Pick the check-in task for a delayed horizon."""
    if not lesson.checkins:
        return None
    if stage == "day30" and len(lesson.checkins) > 1:
        return lesson.checkins[1]
    return lesson.checkins[0]


def _form_option(form: ConstructForm) -> ConstructOption:
    return ConstructOption(
        value=form.text,
        label=form.text,
        detail=form.transliteration,
    )


def _gloss_option(gloss: str) -> ConstructOption:
    return ConstructOption(value=gloss, label=gloss)


def _word_label(form: ConstructForm) -> str:
    if form.transliteration:
        return f"{form.text} ({form.transliteration})"
    return form.text


def _form_phrase(form: ConstructForm) -> str:
    parts = [_word_label(form)]
    if form.gloss:
        parts.append(f"“{form.gloss}”")
    return " ".join(parts)


def _build_options(correct, pool, offset, limit=4):
    """Pick distractors and place the correct answer at a varying index."""
    seen = {correct.value}
    distractors = []
    if pool:
        total = len(pool)
        for step in range(total):
            option = pool[(offset + step) % total]
            if option.value in seen:
                continue
            seen.add(option.value)
            distractors.append(option)
            if len(distractors) >= limit - 1:
                break
    options = [correct] + distractors
    if len(options) > 1:
        shift = offset % len(options)
        options = options[shift:] + options[:shift]
    return tuple(options)


def _change_sentence(lesson: ConstructLesson, pair) -> str:
    marker = lesson.marker_label()
    if marker and lesson.marker_position == "prefix":
        return (
            f"{marker} + {_word_label(pair.base)} = "
            f"{_word_label(pair.result)} (“{pair.result.gloss}”)."
        )
    if marker:
        return (
            f"{_word_label(pair.base)} + {marker} = "
            f"{_word_label(pair.result)} (“{pair.result.gloss}”)."
        )
    return (
        f"{_word_label(pair.base)} → {_word_label(pair.result)} "
        f"(“{pair.result.gloss}”)."
    )


def build_exercises(lesson: ConstructLesson) -> tuple[ConstructExercise, ...]:
    """Generate the deterministic practice sequence for one lesson."""
    exercises = []
    marker = lesson.marker_label()
    result_options = [_form_option(pair.result) for pair in lesson.pairs]
    base_options = [_form_option(pair.base) for pair in lesson.pairs]

    for index, pair in enumerate(lesson.pairs):
        if marker:
            prompt = (
                f"Add {marker} to {_form_phrase(pair.base)}. "
                "Which word do you get?"
            )
        else:
            prompt = (
                f"What does {_form_phrase(pair.base)} become in this lesson?"
            )
        explanation = _change_sentence(lesson, pair)
        if pair.note:
            explanation += " " + pair.note
        exercises.append(
            ConstructExercise(
                id=f"{lesson.slug}-transform-{index}",
                kind="transform",
                kind_label=_KIND_LABELS["transform"],
                prompt=prompt,
                options=_build_options(
                    _form_option(pair.result),
                    result_options,
                    offset=index,
                ),
                answer=pair.result.text,
                explanation=explanation,
            )
        )

        gloss_pool = [
            _gloss_option(other.result.gloss)
            for other_index, other in enumerate(lesson.pairs)
            if other_index != index
        ] + [
            _gloss_option(other.base.gloss)
            for other_index, other in enumerate(lesson.pairs)
            if other_index != index
        ]
        meaning_explanation = (
            f"{_word_label(pair.result)} means “{pair.result.gloss}”. "
            + _change_sentence(lesson, pair)
        )
        if pair.note:
            meaning_explanation += " " + pair.note
        exercises.append(
            ConstructExercise(
                id=f"{lesson.slug}-meaning-{index}",
                kind="meaning",
                kind_label=_KIND_LABELS["meaning"],
                prompt=f"What does {_word_label(pair.result)} mean?",
                options=_build_options(
                    _gloss_option(pair.result.gloss),
                    gloss_pool,
                    offset=index + 1,
                ),
                answer=pair.result.gloss,
                explanation=meaning_explanation,
            )
        )

        identify_pool = base_options + [
            option
            for other_index, option in enumerate(result_options)
            if other_index != index
        ]
        identify_explanation = (
            f"{_word_label(pair.result)} means “{pair.result.gloss}”. "
            + _change_sentence(lesson, pair)
        )
        exercises.append(
            ConstructExercise(
                id=f"{lesson.slug}-identify-{index}",
                kind="identify",
                kind_label=_KIND_LABELS["identify"],
                prompt=f"Which word means “{pair.result.gloss}”?",
                options=_build_options(
                    _form_option(pair.result),
                    identify_pool,
                    offset=index + 2,
                ),
                answer=pair.result.text,
                explanation=identify_explanation,
            )
        )

    check_offset = len(lesson.pairs) * 3
    for index, check in enumerate(lesson.checks):
        pool = [
            ConstructOption(value=option, label=option)
            for option in check.options
        ]
        exercises.append(
            ConstructExercise(
                id=f"{lesson.slug}-check-{index}",
                kind="check",
                kind_label=_KIND_LABELS["check"],
                prompt=check.prompt,
                options=_build_options(
                    ConstructOption(value=check.answer, label=check.answer),
                    pool,
                    offset=check_offset + index,
                ),
                answer=check.answer,
                explanation=check.explanation,
            )
        )

    return tuple(exercises)


def lesson_payload(
    pack: ConstructPack,
    lesson: ConstructLesson,
    exercises: tuple[ConstructExercise, ...] | None = None,
) -> dict:
    """Serializable data for the lesson page's client-side practice."""
    if exercises is None:
        exercises = build_exercises(lesson)
    return {
        "language": pack.language_code,
        "lesson": {
            "slug": lesson.slug,
            "title": lesson.title,
            "marker": lesson.marker_label(),
        },
        "exercises": [exercise.to_dict() for exercise in exercises],
    }
