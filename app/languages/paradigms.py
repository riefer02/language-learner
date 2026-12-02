"""Types for hand-curated verb tables.

A verb table is content, not learner state: it is a small, hand-checked pack
like ``common_phrases.py`` or ``hangul_data.py``. Nothing here is scheduled and
nothing is generated at request time.

Axes are declared per table rather than assumed, because languages disagree
about what a paradigm even is. Amharic rows are person and columns are tense;
Korean rows are tense and columns are register. The renderer reads the axes.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class Axis:
    """One row or column heading."""

    key: str
    label: str
    # Optional second line under the heading, e.g. the ending set.
    hint: str = ""
    # Optional grouping so a table can separate singular from plural (or any
    # other block) without hardcoding row counts in CSS.
    group: str = ""


@dataclass(frozen=True)
class Cell:
    """One form at the intersection of a row and a column."""

    row: str
    column: str
    text: str
    transliteration: str = ""
    gloss: str = ""


@dataclass(frozen=True)
class Paradigm:
    """One verb, fully laid out on the axes it needs."""

    slug: str
    infinitive: str
    infinitive_transliteration: str
    gloss: str
    rows: tuple[Axis, ...]
    columns: tuple[Axis, ...]
    cells: tuple[Cell, ...]
    # The dictionary form, when it differs from the infinitive (Amharic cites
    # the 3rd-person masculine past, not the መ-...-ት infinitive).
    citation: str = ""
    citation_transliteration: str = ""
    note: str = ""

    def cell(self, row_key: str, column_key: str) -> Cell | None:
        for cell in self.cells:
            if cell.row == row_key and cell.column == column_key:
                return cell
        return None

    def row_pairs(self):
        """Rows with their ordered cells, ready for a template loop."""
        return [
            (row, [
                (column, self.cell(row.key, column.key))
                for column in self.columns
            ])
            for row in self.rows
        ]


@dataclass(frozen=True)
class VerbTables:
    """All tables for one language, plus the page copy around them."""

    language_code: str
    language_name: str
    row_heading: str
    intro: str
    question_note: str
    paradigms: tuple[Paradigm, ...]


def validate_tables(tables: VerbTables) -> None:
    """Fail loudly on a pack that cannot be rendered.

    The exactly-once rule is the point: a grid that silently lost a form looks
    fine to a reviewer and teaches the wrong thing.
    """

    if not tables.paradigms:
        raise ValueError(f"{tables.language_code}: no paradigms")

    slugs = set()
    for paradigm in tables.paradigms:
        where = f"{tables.language_code}/{paradigm.slug}"
        if paradigm.slug in slugs:
            raise ValueError(f"{where}: duplicate slug")
        slugs.add(paradigm.slug)

        row_keys = [row.key for row in paradigm.rows]
        column_keys = [column.key for column in paradigm.columns]
        if len(set(row_keys)) != len(row_keys):
            raise ValueError(f"{where}: duplicate row key")
        if len(set(column_keys)) != len(column_keys):
            raise ValueError(f"{where}: duplicate column key")

        expected = {(r, c) for r in row_keys for c in column_keys}
        seen = set()
        for cell in paradigm.cells:
            pair = (cell.row, cell.column)
            if pair not in expected:
                raise ValueError(f"{where}: cell {pair} has no axis")
            if pair in seen:
                raise ValueError(f"{where}: duplicate cell {pair}")
            if not cell.text.strip():
                raise ValueError(f"{where}: empty text at {pair}")
            seen.add(pair)

        missing = expected - seen
        if missing:
            raise ValueError(f"{where}: missing cells {sorted(missing)}")
