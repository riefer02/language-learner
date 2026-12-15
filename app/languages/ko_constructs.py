"""Korean construct lessons.

Starter content, not native-checked. The first lesson teaches the additive
particle ``도`` (“also / too”) through five short pairs.
"""

from app.languages.constructs import (
    ConstructCheck,
    ConstructForm,
    ConstructLesson,
    ConstructPack,
    ConstructPair,
    ConstructUseTask,
)

DO_ALSO = ConstructLesson(
    slug="do-also",
    title="Add -도 for “also” and “too”",
    summary=(
        "Attach 도 to a noun, pronoun, or time word to say “also” or “too”: "
        "나 → 나도, 커피 → 커피도, 오늘 → 오늘도."
    ),
    rule_title="Add -도 to the end",
    marker="도",
    marker_position="suffix",
    level=1,
    can_do="I can attach -도 to words to say “also” or “too”.",
    explanation=(
        ("도 (do) is a particle placed after a noun, pronoun, or time word to "
        "mean “also”, “too”, or “even”. In a simple sentence it often replaces "
        "the subject or object marker instead of stacking on top of it."),
        ("The shape does not change after a consonant or a vowel: 나 + 도 = "
        "나도, 물 + 도 = 물도, 오늘 + 도 = 오늘도."),
    ),
    pairs=(
        ConstructPair(
            ConstructForm("나", "na", "I / me (informal)"),
            ConstructForm("나도", "nado", "me too / I also"),
        ),
        ConstructPair(
            ConstructForm("너", "neo", "you (informal)"),
            ConstructForm("너도", "neodo", "you too"),
        ),
        ConstructPair(
            ConstructForm("커피", "keopi", "coffee"),
            ConstructForm("커피도", "keopido", "coffee too"),
        ),
        ConstructPair(
            ConstructForm("물", "mul", "water"),
            ConstructForm("물도", "muldo", "water too"),
        ),
        ConstructPair(
            ConstructForm("오늘", "oneul", "today"),
            ConstructForm("오늘도", "oneuldo", "today too / again today"),
        ),
    ),
    notes=(
        "도 does not change after a consonant or a vowel.",
        ("In a full sentence, 도 replaces the subject or object marker rather "
        "than appearing beside it."),
    ),
    checks=(
        ConstructCheck(
            prompt="Where does -도 go?",
            options=(
                "Before the word",
                "After the word",
                "At the end of the verb",
                "Only after verbs",
            ),
            answer="After the word",
            explanation=(
                "도 is a particle and follows the noun, pronoun, or time word "
                "it adds “also/too” to."
            ),
        ),
    ),
    uses=(
        ConstructUseTask(
            id="also-like-coffee",
            prompt="Complete: “I also like coffee.”",
            before="",
            after="커피를 좋아해요",
            answer="나도",
            tiles=("나", "나도", "너도"),
            translation="I also like coffee.",
            explanation="나 + 도 = 나도 (“me too / I also”).",
        ),
        ConstructUseTask(
            id="water-too-please",
            prompt="Complete: “Water too, please.”",
            before="",
            after="주세요",
            answer="물도",
            tiles=("물", "물도", "커피도"),
            translation="Water too, please.",
            explanation="물 + 도 = 물도 (“water too”).",
        ),
        ConstructUseTask(
            id="study-today-too",
            prompt="Complete: “I study today too.”",
            before="",
            after="공부해요",
            answer="오늘도",
            tiles=("오늘", "오늘도", "커피도"),
            translation="I study today too.",
            explanation="오늘 + 도 = 오늘도 (“today too / again today”).",
        ),
    ),
    checkins=(
        ConstructUseTask(
            id="checkin-drink-coffee-too",
            prompt="Complete: “I drink coffee too.”",
            before="",
            after="마셔요",
            answer="커피도",
            tiles=("커피", "커피도", "물도"),
            translation="I drink coffee too.",
            explanation="커피 + 도 = 커피도 (“coffee too”).",
        ),
        ConstructUseTask(
            id="checkin-you-also-like-coffee",
            prompt="Complete: “You also like coffee.”",
            before="",
            after="커피를 좋아해요",
            answer="너도",
            tiles=("너", "너도", "나도"),
            translation="You also like coffee.",
            explanation="너 + 도 = 너도 (“you too”).",
        ),
    ),
)

KOREAN_CONSTRUCTS = ConstructPack(
    language_code="ko",
    language_name="Korean",
    eyebrow="Construct lessons",
    heading="One rule, more words.",
    intro=(
        "Bespoke word-building lessons: one small pattern, paired examples, "
        "and quick checks that make the rule stick."
    ),
    provenance="Hand-curated starter content, not native-checked.",
    lessons=(DO_ALSO,),
)
