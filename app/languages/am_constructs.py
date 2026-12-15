"""Amharic construct lessons.

Starter content, not native-checked. The first lesson turns the five-word
``-ም`` pattern from the reel into paired examples and generated practice.
"""

from app.languages.constructs import (
    ConstructCheck,
    ConstructForm,
    ConstructLesson,
    ConstructPack,
    ConstructPair,
    ConstructUseTask,
)

FINAL_M = ConstructLesson(
    slug="final-m",
    title="Five words in, ten words out",
    summary=(
        "Add -ም to five everyday words and get five new words — ten forms in "
        "all: what → nothing, who → no one, when → never, where → nowhere, "
        "and one → not a single one."
    ),
    rule_title="Add -ም to the end",
    marker="ም",
    marker_position="suffix",
    level=1,
    can_do=(
        "I can add -ም to ምን, ማን, መቼ, የት, and አንድ and read the ten words "
        "they make."
    ),
    explanation=(
        ("Amharic -ም (m) is a small ending that means “also”, “too”, or "
        "“even”. When it attaches to a question word or to አንድ (“one”), the "
        "word becomes indefinite: what → anything/nothing, who → anyone/no "
        "one, when → ever/never, where → anywhere/nowhere, one → any/not a "
        "single one."),
        ("The negative readings — nothing, no one, never, nowhere, not a "
        "single one — normally go with a negative verb. Without a negative "
        "verb the same form can mean “anything / anyone / ever / anywhere”."),
    ),
    pairs=(
        ConstructPair(
            ConstructForm("ምን", "min", "what"),
            ConstructForm("ምንም", "minim", "nothing / anything"),
            "With a negative verb: nothing.",
        ),
        ConstructPair(
            ConstructForm("ማን", "man", "who"),
            ConstructForm("ማንም", "manim", "no one / anyone"),
            "With a negative verb: no one.",
        ),
        ConstructPair(
            ConstructForm("መቼ", "meche", "when"),
            ConstructForm("መቼም", "mechem", "never / ever"),
            "With a negative verb: never.",
        ),
        ConstructPair(
            ConstructForm("የት", "yet", "where"),
            ConstructForm("የትም", "yetim", "nowhere / anywhere"),
            "With a negative verb: nowhere.",
        ),
        ConstructPair(
            ConstructForm("አንድ", "and", "one"),
            ConstructForm("አንድም", "andim", "not a single one / any"),
            "With a negative verb: not a single one.",
        ),
    ),
    notes=(
        ("On ordinary nouns and pronouns, -ም usually means “also / too” "
        "(for example እኔም, “me too”); with question words and አንድ it makes "
        "indefinite or negative words."),
        ("Transliterations follow the reel's reading guide: minim, manim, "
        "mechem, yetim, andim."),
        "Check new sentences with a native speaker.",
    ),
    source=(
        "Pattern and word list inspired by @desyemil.amharic's Amharic "
        "teaching reel."
    ),
    checks=(
        ConstructCheck(
            prompt="What does adding -ም to a question word or አንድ create?",
            options=(
                "A plural",
                "An indefinite or negative word",
                "A past-tense verb",
                "A question form",
            ),
            answer="An indefinite or negative word",
            explanation=(
                "A question word (or አንድ) + -ም gives a word like nothing/no "
                "one/never/nowhere with a negative verb, or anything/anyone/"
                "ever/anywhere without one."
            ),
        ),
    ),
    uses=(
        ConstructUseTask(
            id="saw-nothing",
            prompt="Complete: “I saw nothing.”",
            before="",
            after="አላየሁም",
            answer="ምንም",
            tiles=("ማንም", "ምንም", "መቼም"),
            translation="I saw nothing.",
            explanation="With a negative verb, ምንም means “nothing.”",
        ),
        ConstructUseTask(
            id="no-one-came",
            prompt="Complete: “No one came.”",
            before="",
            after="አልመጣም",
            answer="ማንም",
            tiles=("መቼም", "የትም", "ማንም"),
            translation="No one came.",
            explanation="ማንም + a negative verb means “no one.”",
        ),
        ConstructUseTask(
            id="went-nowhere",
            prompt="Complete: “I didn’t go anywhere.”",
            before="",
            after="አልሄድኩም",
            answer="የትም",
            tiles=("የትም", "ምንም", "አንድም"),
            translation="I didn’t go anywhere.",
            explanation="የትም + a negative verb means “nowhere / anywhere.”",
        ),
    ),
    checkins=(
        ConstructUseTask(
            id="checkin-dont-want-anything",
            prompt="Complete: “I don’t want anything.”",
            before="",
            after="አልፈልግም",
            answer="ምንም",
            tiles=("መቼም", "ምንም", "የትም"),
            translation="I don’t want anything.",
            explanation=(
                "With a negative verb, ምንም can mean “anything” or "
                "“nothing.”"
            ),
        ),
        ConstructUseTask(
            id="checkin-saw-no-one",
            prompt="Complete: “I saw no one.”",
            before="",
            after="አላየሁም",
            answer="ማንም",
            tiles=("ማንም", "ምንም"),
            translation="I saw no one.",
            explanation="ማንም + a negative verb means “no one.”",
        ),
    ),
)

AMHARIC_CONSTRUCTS = ConstructPack(
    language_code="am",
    language_name="Amharic",
    eyebrow="Construct lessons",
    heading="One rule, more words.",
    intro=(
        "Bespoke word-building lessons: one small pattern, paired examples, "
        "and quick checks that make the rule stick."
    ),
    provenance="Hand-curated starter content, not native-checked.",
    lessons=(FINAL_M,),
)
