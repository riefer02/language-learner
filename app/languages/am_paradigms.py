"""Hand-curated Amharic verb tables.

Five high-frequency verbs in the two tenses a beginner needs first: the
perfective past and the imperfective present/future. Every grid is 8 persons ×
2 tenses and is checked by ``validate_tables`` when the registry loads.

Transliteration follows the app's plain-Latin style (no diacritics, ejective
consonants written as plain letters), matching ``am_content.py`` so a learner
sees one spelling system across the product.

Starter content: not native-checked. See ``docs/verb-tables-spec-2026-12-02.md``.
"""

from app.languages.paradigms import Axis, Cell, Paradigm, VerbTables

ROWS = (
    Axis("1s", "I", group="singular"),
    Axis("2sm", "You (m.)", group="singular"),
    Axis("2sf", "You (f.)", group="singular"),
    Axis("3sm", "He", group="singular"),
    Axis("3sf", "She", group="singular"),
    Axis("1p", "We", group="plural"),
    Axis("2p", "You (pl.)", group="plural"),
    Axis("3p", "They", group="plural"),
)

COLUMNS = (
    Axis("past", "Past", "-ሁ · -ህ · -ሽ · — · -ች · -ን · -ችሁ · -ኡ"),
    Axis("present", "Present / future", "እ- · ት- · ይ- · እን- + -አል"),
)


def _cells(past, present):
    """Pair one past and one present form per row, in ``ROWS`` order."""
    if len(past) != len(ROWS) or len(present) != len(ROWS):
        raise ValueError("expected one form per person in both tenses")

    cells = []
    for row, past_form, present_form in zip(ROWS, past, present):
        cells.append(Cell(row.key, "past", *past_form))
        cells.append(Cell(row.key, "present", *present_form))
    return tuple(cells)


PARADIGMS = (
    Paradigm(
        slug="meblat",
        infinitive="መብላት",
        infinitive_transliteration="meblat",
        gloss="to eat",
        citation="በላ",
        citation_transliteration="bela",
        note=(
            "Vowel-final stem: the past endings attach to በላ- and the "
            "\u201cI\u201d form takes -ሁ, not -ኩ."
        ),
        rows=ROWS,
        columns=COLUMNS,
        cells=_cells(
            (
                ("በላሁ", "belahu", "I ate"),
                ("በላህ", "belah", "you ate"),
                ("በላሽ", "belash", "you ate"),
                ("በላ", "bela", "he ate"),
                ("በላች", "belach", "she ate"),
                ("በላን", "belan", "we ate"),
                ("በላችሁ", "belachihu", "you all ate"),
                ("በሉ", "belu", "they ate"),
            ),
            (
                ("እበላለሁ", "ebelalehu", "I eat"),
                ("ትበላለህ", "tbelaleh", "you eat"),
                ("ትበላለሽ", "tbelalesh", "you eat"),
                ("ይበላል", "ybelal", "he eats"),
                ("ትበላለች", "tbelalech", "she eats"),
                ("እንበላለን", "enbelalen", "we eat"),
                ("ትበላላችሁ", "tbelalachihu", "you all eat"),
                ("ይበላሉ", "ybelalu", "they eat"),
            ),
        ),
    ),
    Paradigm(
        slug="metetat",
        infinitive="መጠጣት",
        infinitive_transliteration="metetat",
        gloss="to drink",
        citation="ጠጣ",
        citation_transliteration="teta",
        note=(
            "Same shape as መብላት: a vowel-final stem, so ጠጣ- + the "
            "same endings."
        ),
        rows=ROWS,
        columns=COLUMNS,
        cells=_cells(
            (
                ("ጠጣሁ", "tetahu", "I drank"),
                ("ጠጣህ", "tetah", "you drank"),
                ("ጠጣሽ", "tetash", "you drank"),
                ("ጠጣ", "teta", "he drank"),
                ("ጠጣች", "tetach", "she drank"),
                ("ጠጣን", "tetan", "we drank"),
                ("ጠጣችሁ", "tetachihu", "you all drank"),
                ("ጠጡ", "tetu", "they drank"),
            ),
            (
                ("እጠጣለሁ", "etetalehu", "I drink"),
                ("ትጠጣለህ", "ttetaleh", "you drink"),
                ("ትጠጣለሽ", "ttetalesh", "you drink"),
                ("ይጠጣል", "ytetal", "he drinks"),
                ("ትጠጣለች", "ttetalech", "she drinks"),
                ("እንጠጣለን", "entetalen", "we drink"),
                ("ትጠጣላችሁ", "ttetalachihu", "you all drink"),
                ("ይጠጣሉ", "ytetalu", "they drink"),
            ),
        ),
    ),
    Paradigm(
        slug="mehed",
        infinitive="መሄድ",
        infinitive_transliteration="mehed",
        gloss="to go",
        citation="ሄደ",
        citation_transliteration="hede",
        note=(
            "Consonant-final stem, so the past takes -ኩ, -ክ, -ሽ… and never "
            "-ሁ. In the present, ትሄድ-ሽ blends to ትሄጃለሽ."
        ),
        rows=ROWS,
        columns=COLUMNS,
        cells=_cells(
            (
                ("ሄድኩ", "hedku", "I went"),
                ("ሄድክ", "hedk", "you went"),
                ("ሄድሽ", "hedsh", "you went"),
                ("ሄደ", "hede", "he went"),
                ("ሄደች", "hedech", "she went"),
                ("ሄድን", "hedn", "we went"),
                ("ሄዳችሁ", "hedachihu", "you all went"),
                ("ሄዱ", "hedu", "they went"),
            ),
            (
                ("እሄዳለሁ", "ehedalehu", "I go"),
                ("ትሄዳለህ", "thedaleh", "you go"),
                ("ትሄጃለሽ", "thejalesh", "you go"),
                ("ይሄዳል", "yhedal", "he goes"),
                ("ትሄዳለች", "thedalech", "she goes"),
                ("እንሄዳለን", "enhedalen", "we go"),
                ("ትሄዳላችሁ", "thedalachihu", "you all go"),
                ("ይሄዳሉ", "yhedalu", "they go"),
            ),
        ),
    ),
    Paradigm(
        slug="memtat",
        infinitive="መምጣት",
        infinitive_transliteration="memtat",
        gloss="to come",
        citation="መጣ",
        citation_transliteration="meta",
        note="Vowel-final stem, like መብላት and መጠጣት.",
        rows=ROWS,
        columns=COLUMNS,
        cells=_cells(
            (
                ("መጣሁ", "metahu", "I came"),
                ("መጣህ", "metah", "you came"),
                ("መጣሽ", "metash", "you came"),
                ("መጣ", "meta", "he came"),
                ("መጣች", "metach", "she came"),
                ("መጣን", "metan", "we came"),
                ("መጣችሁ", "metachihu", "you all came"),
                ("መጡ", "metu", "they came"),
            ),
            (
                ("እመጣለሁ", "emetalehu", "I come"),
                ("ትመጣለህ", "tmetaleh", "you come"),
                ("ትመጣለሽ", "tmetalesh", "you come"),
                ("ይመጣል", "ymetal", "he comes"),
                ("ትመጣለች", "tmetalech", "she comes"),
                ("እንመጣለን", "enmetalen", "we come"),
                ("ትመጣላችሁ", "tmetalachihu", "you all come"),
                ("ይመጣሉ", "ymetalu", "they come"),
            ),
        ),
    ),
    Paradigm(
        slug="menager",
        infinitive="መናገር",
        infinitive_transliteration="menager",
        gloss="to speak",
        citation="ናገረ",
        citation_transliteration="nagere",
        note=(
            "Consonant-final stem. The 1st-person plural present doubles the "
            "n: እን- + ናገር- → እንናገራለን."
        ),
        rows=ROWS,
        columns=COLUMNS,
        cells=_cells(
            (
                ("ናገርኩ", "nagerku", "I spoke"),
                ("ናገርክ", "nagerk", "you spoke"),
                ("ናገርሽ", "nagersh", "you spoke"),
                ("ናገረ", "nagere", "he spoke"),
                ("ናገረች", "nagerech", "she spoke"),
                ("ናገርን", "nagern", "we spoke"),
                ("ናገራችሁ", "nagerachihu", "you all spoke"),
                ("ናገሩ", "nageru", "they spoke"),
            ),
            (
                ("እናገራለሁ", "enageralehu", "I speak"),
                ("ትናገራለህ", "tnageraleh", "you speak"),
                ("ትናገራለሽ", "tnageralesh", "you speak"),
                ("ይናገራል", "ynageral", "he speaks"),
                ("ትናገራለች", "tnageralech", "she speaks"),
                ("እንናገራለን", "ennageralen", "we speak"),
                ("ትናገራላችሁ", "tnageralachihu", "you all speak"),
                ("ይናገራሉ", "ynageralu", "they speak"),
            ),
        ),
    ),
)

AMHARIC_VERB_TABLES = VerbTables(
    language_code="am",
    language_name="Amharic",
    row_heading="Person",
    intro=(
        "One verb per table, every person, past and present. The endings repeat "
        "across verbs, so learn the grid once and read the rest of the page "
        "faster."
    ),
    question_note=(
        "Amharic asks a yes/no question with the same verb form and rising "
        "intonation — በላ? (bela?) can mean \u201che ate\u201d or \u201cdid he "
        "eat?\u201d. Nothing changes in the word; only the pitch and the "
        "question mark do. The particle ወይ (wey) can be added for emphasis, "
        "but it is not part of the conjugation."
    ),
    paradigms=PARADIGMS,
)
