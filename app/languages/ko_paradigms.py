"""Hand-curated Korean verb tables.

Korean does not mark person on the verb, so the axes are different from the
Amharic pack: rows are tense and columns are register. That difference is the
reason the renderer reads axes from the data instead of assuming a person grid.

Five regular verbs, present and past, in the three registers the app already
uses: everyday polite (해요), formal (합니다), and casual (반말).

Starter content: not native-checked. See ``docs/verb-tables-spec-2026-12-02.md``.
"""

from app.languages.paradigms import Axis, Cell, Paradigm, VerbTables

ROWS = (
    Axis("present", "Present"),
    Axis("past", "Past"),
)

COLUMNS = (
    Axis("polite", "Everyday polite", "해요"),
    Axis("formal", "Formal", "합니다"),
    Axis("casual", "Casual", "반말"),
)

_SHARED_NOTE = (
    "Korean does not mark the subject on the verb, so one form covers I, you, "
    "he, she, we, and they. The register column, not the person, is what "
    "changes."
)


def _cells(forms):
    """Build cells from ``(row, column, text, transliteration)`` tuples."""
    return tuple(Cell(*form) for form in forms)


PARADIGMS = (
    Paradigm(
        slug="gada",
        infinitive="가다",
        infinitive_transliteration="gada",
        gloss="to go",
        note=_SHARED_NOTE,
        rows=ROWS,
        columns=COLUMNS,
        cells=_cells(
            (
                ("present", "polite", "가요", "gayo"),
                ("present", "formal", "갑니다", "gamnida"),
                ("present", "casual", "가", "ga"),
                ("past", "polite", "갔어요", "gasseoyo"),
                ("past", "formal", "갔습니다", "gasseumnida"),
                ("past", "casual", "갔어", "gasseo"),
            )
        ),
    ),
    Paradigm(
        slug="meokda",
        infinitive="먹다",
        infinitive_transliteration="meokda",
        gloss="to eat",
        note=_SHARED_NOTE,
        rows=ROWS,
        columns=COLUMNS,
        cells=_cells(
            (
                ("present", "polite", "먹어요", "meogeoyo"),
                ("present", "formal", "먹습니다", "meokseumnida"),
                ("present", "casual", "먹어", "meogeo"),
                ("past", "polite", "먹었어요", "meogeosseoyo"),
                ("past", "formal", "먹었습니다", "meogeosseumnida"),
                ("past", "casual", "먹었어", "meogeosseo"),
            )
        ),
    ),
    Paradigm(
        slug="hada",
        infinitive="하다",
        infinitive_transliteration="hada",
        gloss="to do",
        note=_SHARED_NOTE + " 하다 contracts to 해- in the polite and casual forms.",
        rows=ROWS,
        columns=COLUMNS,
        cells=_cells(
            (
                ("present", "polite", "해요", "haeyo"),
                ("present", "formal", "합니다", "hamnida"),
                ("present", "casual", "해", "hae"),
                ("past", "polite", "했어요", "haesseoyo"),
                ("past", "formal", "했습니다", "haesseumnida"),
                ("past", "casual", "했어", "haesseo"),
            )
        ),
    ),
    Paradigm(
        slug="boda",
        infinitive="보다",
        infinitive_transliteration="boda",
        gloss="to see",
        note=_SHARED_NOTE,
        rows=ROWS,
        columns=COLUMNS,
        cells=_cells(
            (
                ("present", "polite", "봐요", "bwayo"),
                ("present", "formal", "봅니다", "bomnida"),
                ("present", "casual", "봐", "bwa"),
                ("past", "polite", "봤어요", "bwasseoyo"),
                ("past", "formal", "봤습니다", "bwasseumnida"),
                ("past", "casual", "봤어", "bwasseo"),
            )
        ),
    ),
    Paradigm(
        slug="oda",
        infinitive="오다",
        infinitive_transliteration="oda",
        gloss="to come",
        note=_SHARED_NOTE,
        rows=ROWS,
        columns=COLUMNS,
        cells=_cells(
            (
                ("present", "polite", "와요", "wayo"),
                ("present", "formal", "옵니다", "omnida"),
                ("present", "casual", "와", "wa"),
                ("past", "polite", "왔어요", "wasseoyo"),
                ("past", "formal", "왔습니다", "wasseumnida"),
                ("past", "casual", "왔어", "wasseo"),
            )
        ),
    ),
)

KOREAN_VERB_TABLES = VerbTables(
    language_code="ko",
    language_name="Korean",
    row_heading="Tense",
    intro=(
        "Korean verbs change for tense and politeness, not for the person "
        "doing the action. Learn the stem once and the three registers carry "
        "you from a friend to a stranger."
    ),
    question_note=(
        "Korean yes/no questions keep the same word too: 가요? (gayo?) is both "
        "\u201cI go\u201d and \u201cDo you go?\u201d — only the rising "
        "intonation changes. Question words like 뭐 (mwo, what) and 어디 "
        "(eodi, where) slot in front of the verb."
    ),
    paradigms=PARADIGMS,
)
