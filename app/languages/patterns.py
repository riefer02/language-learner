"""Types for hand-curated reading pattern grids.

A pattern grid lays a script out on two axes so families line up visually:
Amharic rows are consonants and columns are vowel orders, Korean rows are
initial consonants and columns are vowels. The renderer reads the axes from the
pack rather than assuming a script.

Like verb tables, a grid is content, not learner state: it is hand-curated,
validated at import, and never writes cards or calls a model.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class PatternAxis:
    """One row or column heading."""

    key: str
    label: str
    # Secondary line on the heading, usually a transliteration or vowel sign.
    detail: str = ""
    # Short learner-facing cue, e.g. an English sound comparison.
    hint: str = ""


@dataclass(frozen=True)
class PatternCell:
    """One glyph at the intersection of a row and a column."""

    row: str
    column: str
    text: str
    transliteration: str = ""


@dataclass(frozen=True)
class PatternWord:
    """A word the learner can build by tapping cells in reading order."""

    text: str
    transliteration: str
    gloss: str
    # Ordered (row, column) coordinates. A cell may appear more than once.
    cells: tuple[tuple[str, str], ...]
    note: str = ""
    audio_url: str | None = None


@dataclass(frozen=True)
class PatternGrid:
    """One complete row x column matrix plus the words hidden in it."""

    slug: str
    title: str
    summary: str
    row_heading: str
    column_heading: str
    rows: tuple[PatternAxis, ...]
    columns: tuple[PatternAxis, ...]
    cells: tuple[PatternCell, ...]
    words: tuple[PatternWord, ...] = ()
    note: str = ""

    def cell(self, row_key: str, column_key: str) -> PatternCell | None:
        for cell in self.cells:
            if cell.row == row_key and cell.column == column_key:
                return cell
        return None

    def row_pairs(self):
        """Rows with their ordered cells, ready for a template loop."""
        return [
            (
                row,
                [
                    (column, self.cell(row.key, column.key))
                    for column in self.columns
                ],
            )
            for row in self.rows
        ]


@dataclass(frozen=True)
class PatternPack:
    """All grids for one language, plus the page copy around them."""

    language_code: str
    language_name: str
    eyebrow: str
    heading: str
    intro: str
    provenance: str
    grids: tuple[PatternGrid, ...]


def validate_pattern_pack(pack: PatternPack) -> None:
    """Fail loudly on a grid that cannot be rendered or practiced."""

    if not pack.grids:
        raise ValueError(f"{pack.language_code}: no pattern grids")

    slugs = set()
    for grid in pack.grids:
        where = f"{pack.language_code}/{grid.slug}"
        if grid.slug in slugs:
            raise ValueError(f"{where}: duplicate slug")
        slugs.add(grid.slug)

        row_keys = [row.key for row in grid.rows]
        column_keys = [column.key for column in grid.columns]
        if not row_keys:
            raise ValueError(f"{where}: no rows")
        if not column_keys:
            raise ValueError(f"{where}: no columns")
        if len(set(row_keys)) != len(row_keys):
            raise ValueError(f"{where}: duplicate row key")
        if len(set(column_keys)) != len(column_keys):
            raise ValueError(f"{where}: duplicate column key")

        expected = {(r, c) for r in row_keys for c in column_keys}
        seen = set()
        texts = set()
        for cell in grid.cells:
            pair = (cell.row, cell.column)
            if pair not in expected:
                raise ValueError(f"{where}: cell {pair} has no axis")
            if pair in seen:
                raise ValueError(f"{where}: duplicate cell {pair}")
            if not cell.text.strip():
                raise ValueError(f"{where}: empty text at {pair}")
            if cell.text in texts:
                raise ValueError(f"{where}: duplicate glyph {cell.text!r}")
            seen.add(pair)
            texts.add(cell.text)

        missing = expected - seen
        if missing:
            raise ValueError(f"{where}: missing cells {sorted(missing)}")

        word_texts = set()
        for word in grid.words:
            if not word.text.strip():
                raise ValueError(f"{where}: word with empty text")
            if word.text in word_texts:
                raise ValueError(f"{where}: duplicate word {word.text!r}")
            word_texts.add(word.text)
            if not word.cells:
                raise ValueError(f"{where}: word {word.text!r} has no cells")
            glyphs = []
            for pair in word.cells:
                if pair not in expected:
                    raise ValueError(
                        f"{where}: word {word.text!r} uses unknown cell {pair}"
                    )
                cell = grid.cell(*pair)
                glyphs.append(cell.text)
            built = "".join(glyphs)
            if built != word.text:
                raise ValueError(
                    f"{where}: word {word.text!r} builds {built!r} from its cells"
                )
