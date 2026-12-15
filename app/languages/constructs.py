"""Types for hand-curated construct lessons.

A construct lesson teaches one productive rule — a suffix, particle, prefix, or
other change — through a plain-language explanation and paired before/after
forms. One engine renders every language's lessons and generates practice from
the pairs, so adding a new language is one content pack.
"""

from dataclasses import dataclass
from datetime import date

MARKER_POSITIONS = {"suffix", "prefix", "none"}
REVIEW_STATES = {"unchecked", "native_checked"}


@dataclass(frozen=True)
class ConstructForm:
    """One side of a transformation pair."""

    text: str
    transliteration: str = ""
    gloss: str = ""
    # Optional stored recording of a real speaker; never generated here.
    audio_path: str = ""
    speaker: str = ""


@dataclass(frozen=True)
class ConstructPair:
    """A base word and the form the lesson's rule builds from it."""

    base: ConstructForm
    result: ConstructForm
    note: str = ""


@dataclass(frozen=True)
class ConstructCheck:
    """A bespoke conceptual check attached to a lesson."""

    prompt: str
    options: tuple[str, ...]
    answer: str
    explanation: str = ""


@dataclass(frozen=True)
class ConstructUseTask:
    """A sentence-frame task that asks the learner to use the construct.

    ``before`` + the chosen tile + ``after`` makes a complete sentence.
    ``checkins`` use the same type for fresh delayed prompts.
    """

    id: str
    prompt: str
    before: str
    after: str
    answer: str
    tiles: tuple[str, ...]
    translation: str
    explanation: str = ""


@dataclass(frozen=True)
class ConstructLesson:
    """One rule, its examples, and optional bespoke checks."""

    slug: str
    title: str
    summary: str
    rule_title: str
    marker: str
    marker_position: str
    explanation: tuple[str, ...]
    pairs: tuple[ConstructPair, ...]
    notes: tuple[str, ...] = ()
    checks: tuple[ConstructCheck, ...] = ()
    can_do: str = ""
    level: int = 1
    uses: tuple[ConstructUseTask, ...] = ()
    checkins: tuple[ConstructUseTask, ...] = ()
    source: str = ""
    review_state: str = "unchecked"
    speaker: str = ""
    reviewed_on: str = ""
    provenance_note: str = ""

    def marker_label(self) -> str:
        """Display form of the marker, e.g. ``-ም`` or ``도-``."""
        if not self.marker or self.marker_position == "none":
            return ""
        if self.marker_position == "suffix":
            return f"-{self.marker}"
        if self.marker_position == "prefix":
            return f"{self.marker}-"
        return self.marker

    def exercise_count(self) -> int:
        # Three generated questions per pair (build, meaning, find) plus checks.
        return len(self.pairs) * 3 + len(self.checks)

    def provenance_label(self) -> str:
        if self.review_state == "native_checked":
            label = (
                f"Native-checked by {self.speaker} on {self.reviewed_on}."
            )
        else:
            label = "Hand-curated starter content, not native-checked."
        if self.provenance_note:
            label = f"{label} {self.provenance_note}"
        return label


@dataclass(frozen=True)
class ConstructPack:
    """All construct lessons for one language, plus page copy."""

    language_code: str
    language_name: str
    eyebrow: str
    heading: str
    intro: str
    provenance: str
    lessons: tuple[ConstructLesson, ...]

    def provenance_label(self) -> str:
        checked = sum(
            1
            for lesson in self.lessons
            if lesson.review_state == "native_checked"
        )
        if not checked:
            return self.provenance
        if checked == len(self.lessons):
            return "Every lesson has been speaker-checked."
        return (
            f"{checked} of {len(self.lessons)} lessons are speaker-checked; "
            "the rest are starter content."
        )


def _validate_audio_path(where: str, form) -> None:
    if not form.audio_path:
        return
    prefix = "/static/audio/"
    path = form.audio_path
    filename = path[len(prefix) :] if path.startswith(prefix) else ""
    if (
        not filename
        or "/" in filename
        or "\\" in filename
        or ".." in filename
    ):
        raise ValueError(f"{where}: unsafe audio path {path!r}")


def validate_construct_pack(pack: ConstructPack) -> None:
    """Fail loudly on a lesson that cannot teach or generate valid practice."""

    if not pack.lessons:
        raise ValueError(f"{pack.language_code}: no construct lessons")

    slugs = set()
    for lesson in pack.lessons:
        where = f"{pack.language_code}/{lesson.slug}"
        if lesson.slug in slugs:
            raise ValueError(f"{where}: duplicate slug")
        slugs.add(lesson.slug)

        if not lesson.title.strip():
            raise ValueError(f"{where}: empty title")
        if not lesson.summary.strip():
            raise ValueError(f"{where}: empty summary")
        if not lesson.rule_title.strip():
            raise ValueError(f"{where}: empty rule title")
        if lesson.marker_position not in MARKER_POSITIONS:
            raise ValueError(f"{where}: unknown marker position")
        if lesson.marker_position in {"suffix", "prefix"} and not lesson.marker.strip():
            raise ValueError(f"{where}: marker is required")
        if lesson.marker_position == "none" and lesson.marker.strip():
            raise ValueError(f"{where}: marker must be empty when position is none")
        if not lesson.explanation:
            raise ValueError(f"{where}: no explanation")
        if lesson.review_state not in REVIEW_STATES:
            raise ValueError(f"{where}: unknown review state")
        if lesson.review_state == "native_checked":
            if not lesson.speaker.strip():
                raise ValueError(
                    f"{where}: native_checked requires a speaker"
                )
            try:
                date.fromisoformat(lesson.reviewed_on)
            except ValueError as error:
                raise ValueError(
                    f"{where}: native_checked requires YYYY-MM-DD reviewed_on"
                ) from error
        elif lesson.reviewed_on:
            try:
                date.fromisoformat(lesson.reviewed_on)
            except ValueError as error:
                raise ValueError(
                    f"{where}: reviewed_on must be YYYY-MM-DD"
                ) from error
        if len(lesson.pairs) < 2:
            raise ValueError(f"{where}: need at least two pairs")

        base_texts = set()
        result_texts = set()
        result_glosses = set()
        for pair in lesson.pairs:
            if not pair.base.text.strip() or not pair.result.text.strip():
                raise ValueError(f"{where}: pair with empty text")
            if not pair.base.gloss.strip() or not pair.result.gloss.strip():
                raise ValueError(f"{where}: pair with empty gloss")
            if pair.base.text in base_texts:
                raise ValueError(f"{where}: duplicate base {pair.base.text!r}")
            if pair.result.text in result_texts:
                raise ValueError(f"{where}: duplicate result {pair.result.text!r}")
            if pair.result.gloss in result_glosses:
                raise ValueError(
                    f"{where}: duplicate result gloss {pair.result.gloss!r}"
                )
            _validate_audio_path(where, pair.base)
            _validate_audio_path(where, pair.result)
            base_texts.add(pair.base.text)
            result_texts.add(pair.result.text)
            result_glosses.add(pair.result.gloss)

            if lesson.marker_position == "suffix":
                expected = pair.base.text + lesson.marker
                if pair.result.text != expected:
                    raise ValueError(
                        f"{where}: {pair.base.text!r} + {lesson.marker!r} "
                        f"builds {expected!r}, not {pair.result.text!r}"
                    )
            elif lesson.marker_position == "prefix":
                expected = lesson.marker + pair.base.text
                if pair.result.text != expected:
                    raise ValueError(
                        f"{where}: {lesson.marker!r} + {pair.base.text!r} "
                        f"builds {expected!r}, not {pair.result.text!r}"
                    )

        for check in lesson.checks:
            if not check.prompt.strip():
                raise ValueError(f"{where}: check with empty prompt")
            if len(check.options) < 2:
                raise ValueError(f"{where}: check needs at least two options")
            if len(set(check.options)) != len(check.options):
                raise ValueError(f"{where}: check has duplicate options")
            if check.answer not in check.options:
                raise ValueError(f"{where}: check answer is not an option")

        if not lesson.uses:
            raise ValueError(f"{where}: need at least one use task")
        if len(lesson.checkins) < 2:
            raise ValueError(
                f"{where}: need at least two check-in tasks (day 7 and day 30)"
            )
        task_ids = set()
        for label, tasks in (
            ("use task", lesson.uses),
            ("check-in task", lesson.checkins),
        ):
            for task in tasks:
                if not task.id.strip():
                    raise ValueError(f"{where}: {label} with empty id")
                if task.id in task_ids:
                    raise ValueError(
                        f"{where}: duplicate task id {task.id!r}"
                    )
                task_ids.add(task.id)
                if not task.prompt.strip():
                    raise ValueError(
                        f"{where}: task {task.id!r} with empty prompt"
                    )
                if not task.translation.strip():
                    raise ValueError(
                        f"{where}: task {task.id!r} with empty translation"
                    )
                if not task.explanation.strip():
                    raise ValueError(
                        f"{where}: task {task.id!r} with empty explanation"
                    )
                if not (task.before + task.after).strip():
                    raise ValueError(
                        f"{where}: task {task.id!r} with empty frame"
                    )
                if task.answer not in result_texts:
                    raise ValueError(
                        f"{where}: task {task.id!r} answer is not a result"
                    )
                if len(task.tiles) < 2 or len(set(task.tiles)) != len(task.tiles):
                    raise ValueError(
                        f"{where}: task {task.id!r} needs unique tiles"
                    )
                if any(not tile.strip() for tile in task.tiles):
                    raise ValueError(
                        f"{where}: task {task.id!r} has an empty tile"
                    )
                if task.answer not in task.tiles:
                    raise ValueError(
                        f"{where}: task {task.id!r} answer is not a tile"
                    )
