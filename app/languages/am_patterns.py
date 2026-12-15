"""Amharic reading pattern grids: fidel families on two axes.

The starter grid reproduces the three-row sheet from the reel that inspired
this page: rows በ, ነ, ለ and the seven vowel orders across the top. The full grid
adds every Ge'ez family. Word lists are hand-curated starter content; words
that already live in the learner's deck are found by the page at request time.
"""

from app.languages.am_content import FIDEL_FAMILIES, VOWEL_ORDERS
from app.languages.patterns import (
    PatternAxis,
    PatternCell,
    PatternGrid,
    PatternPack,
    PatternWord,
)

COLUMNS = tuple(
    PatternAxis(
        key=str(index + 1),
        label=name,
        detail=vowel,
        hint=hint,
    )
    for index, (name, vowel, hint) in enumerate(VOWEL_ORDERS)
)

VOWELS = [vowel for _name, vowel, _hint in VOWEL_ORDERS]


def _build_grid(
    *,
    slug: str,
    title: str,
    summary: str,
    family_indices: list[int],
    words: tuple[PatternWord, ...] = (),
    note: str = "",
) -> PatternGrid:
    rows = tuple(
        PatternAxis(
            key=label,
            label=base,
            detail=label,
        )
        for base, _forms, label in (
            FIDEL_FAMILIES[index] for index in family_indices
        )
    )
    cells = tuple(
        PatternCell(
            row=label,
            column=str(order + 1),
            text=forms[order],
            transliteration=f"{label}{VOWELS[order]}",
        )
        for base, forms, label in (
            FIDEL_FAMILIES[index] for index in family_indices
        )
        for order in range(len(VOWEL_ORDERS))
    )
    return PatternGrid(
        slug=slug,
        title=title,
        summary=summary,
        row_heading="Consonant",
        column_heading="Vowel order",
        rows=rows,
        columns=COLUMNS,
        cells=cells,
        words=words,
        note=note,
    )


STARTER_WORDS = (
    PatternWord(
        text="ቡና",
        transliteration="buna",
        gloss="coffee",
        cells=(("b", "2"), ("n", "4")),
    ),
    PatternWord(
        text="ሌባ",
        transliteration="leba",
        gloss="thief",
        cells=(("l", "5"), ("b", "4")),
    ),
    PatternWord(
        text="በላ",
        transliteration="bela",
        gloss="he ate",
        cells=(("b", "1"), ("l", "4")),
    ),
    PatternWord(
        text="ና",
        transliteration="na",
        gloss="come! (to a man)",
        cells=(("n", "4"),),
    ),
    PatternWord(
        text="ኑ",
        transliteration="nu",
        gloss="come! (plural / polite)",
        cells=(("n", "2"),),
    ),
    PatternWord(
        text="በል",
        transliteration="bel",
        gloss="say! (to a man)",
        cells=(("b", "1"), ("l", "6")),
    ),
    PatternWord(
        text="ልብ",
        transliteration="lib",
        gloss="heart",
        cells=(("l", "6"), ("b", "6")),
    ),
    PatternWord(
        text="ንብ",
        transliteration="nib",
        gloss="bee",
        cells=(("n", "6"), ("b", "6")),
    ),
    PatternWord(
        text="ቡኒ",
        transliteration="buni",
        gloss="brown",
        cells=(("b", "2"), ("n", "3")),
    ),
    PatternWord(
        text="ቢላ",
        transliteration="bila",
        gloss="knife",
        cells=(("b", "3"), ("l", "4")),
    ),
    PatternWord(
        text="ብላ",
        transliteration="bila",
        gloss="eat! (to a man)",
        cells=(("b", "6"), ("l", "4")),
    ),
    PatternWord(
        text="ብሉ",
        transliteration="bilu",
        gloss="eat! / say it! (plural)",
        cells=(("b", "6"), ("l", "2")),
    ),
    PatternWord(
        text="በኔ",
        transliteration="bene",
        gloss="by me / on me",
        cells=(("b", "1"), ("n", "5")),
    ),
    PatternWord(
        text="ቦሌ",
        transliteration="bole",
        gloss="Bole (neighborhood in Addis)",
        cells=(("b", "7"), ("l", "5")),
    ),
    PatternWord(
        text="ሌላ",
        transliteration="lela",
        gloss="other / another",
        cells=(("l", "5"), ("l", "4")),
    ),
    PatternWord(
        text="ባሌ",
        transliteration="bale",
        gloss="my husband / place in Ethiopia",
        cells=(("b", "4"), ("l", "5")),
    ),
)

STARTER = _build_grid(
    slug="starter",
    title="Start with three rows",
    summary=(
        "Just በ, ነ, and ለ. Same row = same consonant; move right = change the "
        "vowel. These 21 cells already spell the words below."
    ),
    family_indices=[9, 13, 1],
    words=STARTER_WORDS,
    note=(
        "Starter rows and word list follow the three-row Amharic reading "
        "sheet that inspired this page."
    ),
)

FULL = _build_grid(
    slug="full",
    title="The whole fidel",
    summary=(
        "All 33 families and seven vowel orders. Read across a row to keep the "
        "consonant and change the vowel; read down a column to see the same "
        "vowel across families."
    ),
    family_indices=list(range(len(FIDEL_FAMILIES))),
    note=(
        "Deck words that fit this grid are listed automatically; hand-curated "
        "rows are starter content."
    ),
)

AMHARIC_PATTERNS = PatternPack(
    language_code="am",
    language_name="Amharic",
    eyebrow="Pattern grid",
    heading="See the fidel pattern.",
    intro=(
        "One row is one consonant; one column is one vowel order. Tap cells to "
        "build a word, then practice finding the same cells yourself."
    ),
    provenance="Hand-curated starter content, not native-checked.",
    grids=(STARTER, FULL),
)
