"""Language-scoped registry for the hand-curated verb tables.

Validated at import: a pack with a hole in its grid fails at boot, not in a
template. Adding a language means adding a pack and one entry below.
"""

from app.languages.am_paradigms import AMHARIC_VERB_TABLES
from app.languages.ko_paradigms import KOREAN_VERB_TABLES
from app.languages.paradigms import VerbTables, validate_tables

VERB_TABLES: dict[str, VerbTables] = {
    tables.language_code: tables
    for tables in (AMHARIC_VERB_TABLES, KOREAN_VERB_TABLES)
}

for _tables in VERB_TABLES.values():
    validate_tables(_tables)


def tables_for(language_code: str | None) -> VerbTables | None:
    """Return the tables for a language, or ``None`` when there is no pack."""
    return VERB_TABLES.get(language_code or "")
