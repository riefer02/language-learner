"""Korean reading pattern grid: initial consonants x basic vowels.

Each cell is one open syllable block (consonant + vowel, no batchim). The grid
is the Korean counterpart to the Amharic fidel grid: hold the row consonant and
move across the vowel columns, or hold the column vowel and move down the
consonant rows.
"""

from app.languages.patterns import (
    PatternAxis,
    PatternCell,
    PatternGrid,
    PatternPack,
    PatternWord,
)

# (row key, glyph, heading detail, initial index, cell romanization)
CONSONANTS = (
    ("g", "ㄱ", "g", 0, "g"),
    ("n", "ㄴ", "n", 2, "n"),
    ("d", "ㄷ", "d", 3, "d"),
    ("r", "ㄹ", "r / l", 5, "r"),
    ("m", "ㅁ", "m", 6, "m"),
    ("b", "ㅂ", "b", 7, "b"),
    ("s", "ㅅ", "s", 9, "s"),
    ("ieung", "ㅇ", "silent", 11, ""),
    ("j", "ㅈ", "j", 12, "j"),
    ("ch", "ㅊ", "ch", 14, "ch"),
    ("k", "ㅋ", "k", 15, "k"),
    ("t", "ㅌ", "t", 16, "t"),
    ("p", "ㅍ", "p", 17, "p"),
    ("h", "ㅎ", "h", 18, "h"),
)

# (column key, glyph, romanization, English cue, jungseong index)
VOWELS = (
    ("a", "ㅏ", "a", "as in father", 0),
    ("ya", "ㅑ", "ya", "yah", 2),
    ("eo", "ㅓ", "eo", "uh / aw", 4),
    ("yeo", "ㅕ", "yeo", "yuh", 6),
    ("o", "ㅗ", "o", "as in go", 8),
    ("yo", "ㅛ", "yo", "yoh", 12),
    ("u", "ㅜ", "u", "as in moon", 13),
    ("yu", "ㅠ", "yu", "yoo", 17),
    ("eu", "ㅡ", "eu", "u in put, lips spread", 18),
    ("i", "ㅣ", "i", "as in meet", 20),
)


def compose_block(initial_index: int, vowel_index: int) -> str:
    """Return the precomposed Hangul syllable with no final consonant."""
    return chr(0xAC00 + (initial_index * 21 + vowel_index) * 28)


ROWS = tuple(
    PatternAxis(key=key, label=glyph, detail=detail)
    for key, glyph, detail, _initial, _roman in CONSONANTS
)

COLUMNS = tuple(
    PatternAxis(key=key, label=glyph, detail=roman, hint=hint)
    for key, glyph, roman, hint, _vowel in VOWELS
)

CELLS = tuple(
    PatternCell(
        row=key,
        column=vowel_key,
        text=compose_block(initial, vowel_index),
        transliteration=f"{roman}{vowel_roman}",
    )
    for key, _glyph, _detail, initial, roman in CONSONANTS
    for vowel_key, _vglyph, vowel_roman, _hint, vowel_index in VOWELS
)

WORDS = (
    PatternWord(
        text="나",
        transliteration="na",
        gloss="I / me (informal)",
        cells=(("n", "a"),),
    ),
    PatternWord(
        text="너",
        transliteration="neo",
        gloss="you (informal)",
        cells=(("n", "eo"),),
    ),
    PatternWord(
        text="누나",
        transliteration="nuna",
        gloss="older sister (for a man)",
        cells=(("n", "u"), ("n", "a")),
    ),
    PatternWord(
        text="바나나",
        transliteration="banana",
        gloss="banana",
        cells=(("b", "a"), ("n", "a"), ("n", "a")),
    ),
    PatternWord(
        text="아기",
        transliteration="agi",
        gloss="baby",
        cells=(("ieung", "a"), ("g", "i")),
    ),
    PatternWord(
        text="고기",
        transliteration="gogi",
        gloss="meat",
        cells=(("g", "o"), ("g", "i")),
    ),
    PatternWord(
        text="가구",
        transliteration="gagu",
        gloss="furniture",
        cells=(("g", "a"), ("g", "u")),
    ),
    PatternWord(
        text="다리",
        transliteration="dari",
        gloss="leg / bridge",
        cells=(("d", "a"), ("r", "i")),
    ),
    PatternWord(
        text="머리",
        transliteration="meori",
        gloss="head",
        cells=(("m", "eo"), ("r", "i")),
    ),
    PatternWord(
        text="우리",
        transliteration="uri",
        gloss="we / our",
        cells=(("ieung", "u"), ("r", "i")),
    ),
    PatternWord(
        text="바다",
        transliteration="bada",
        gloss="sea",
        cells=(("b", "a"), ("d", "a")),
    ),
    PatternWord(
        text="나라",
        transliteration="nara",
        gloss="country",
        cells=(("n", "a"), ("r", "a")),
    ),
)

GRID = PatternGrid(
    slug="blocks",
    title="Hangul syllable blocks",
    summary=(
        "Rows are initial consonants and columns are vowels. Every cell is one "
        "block: hold the row consonant and move right to change the vowel."
    ),
    row_heading="Consonant",
    column_heading="Vowel",
    rows=ROWS,
    columns=COLUMNS,
    cells=CELLS,
    words=WORDS,
    note=(
        "Open syllables only (no batchim); hand-curated starter words, not "
        "native-checked."
    ),
)

KOREAN_PATTERNS = PatternPack(
    language_code="ko",
    language_name="Korean",
    eyebrow="Pattern grid",
    heading="See the Hangul blocks line up.",
    intro=(
        "One row is one initial consonant; one column is one vowel. Tap cells "
        "to build open syllables, then practice finding the same cells."
    ),
    provenance="Hand-curated starter content, not native-checked.",
    grids=(GRID,),
)
