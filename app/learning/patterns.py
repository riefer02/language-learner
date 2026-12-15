"""Language-scoped registry for reading pattern grids.

Validated at import: a grid with a hole fails at boot, not in a template.
Adding a language means adding a pack and one entry below.
"""

from dataclasses import replace

from app.languages.am_patterns import AMHARIC_PATTERNS
from app.languages.ko_patterns import KOREAN_PATTERNS
from app.languages.patterns import (
    PatternPack,
    PatternWord,
    validate_pattern_pack,
)

PATTERN_PACKS: dict[str, PatternPack] = {
    pack.language_code: pack for pack in (AMHARIC_PATTERNS, KOREAN_PATTERNS)
}

for _pack in PATTERN_PACKS.values():
    validate_pattern_pack(_pack)


def patterns_for(language_code: str | None) -> PatternPack | None:
    """Return the pattern pack for a language, or ``None`` when there is none."""
    return PATTERN_PACKS.get(language_code or "")


def deck_words_for_grid(grid, items) -> tuple[PatternWord, ...]:
    """Find language items whose whole spelling fits on this grid.

    Items are already language-scoped by the caller. Phrases with spaces or
    punctuation do not fit and are skipped. Words already curated in the pack
    keep their hand-written gloss and note.
    """
    index = {cell.text: (cell.row, cell.column) for cell in grid.cells}
    seen = {word.text for word in grid.words}
    words = []
    for item in items:
        text = (item.target_text or "").strip()
        if not text or text in seen:
            continue
        if any(char not in index for char in text):
            continue
        words.append(
            PatternWord(
                text=text,
                transliteration=item.transliteration or "",
                gloss=item.gloss or "",
                cells=tuple(index[char] for char in text),
                note="From your deck",
                audio_url=item.audio_path or None,
            )
        )
        seen.add(text)
    words.sort(key=lambda word: (len(word.text), word.text))
    return tuple(words)


def words_with_audio(grid, items) -> tuple[PatternWord, ...]:
    """Attach stored deck audio to curated words, then add deck words."""
    audio_by_text = {
        item.target_text: item.audio_path
        for item in items
        if item.target_text and item.audio_path
    }
    words = []
    for word in grid.words:
        audio_url = word.audio_url or audio_by_text.get(word.text)
        words.append(
            replace(word, audio_url=audio_url) if audio_url else word
        )
    words.extend(deck_words_for_grid(grid, items))
    return tuple(words)
