"""Build the personal phrasebook from the pack, deck, lookups, and terms.

The phrasebook is a lens, not a fifth table. It groups the same meanings the
learner already has in ``Phrase``, ``Item``, and ``TermCard`` rows, and adds the
prebuilt common pack on top. Register and addressee are filters over the forms
inside each row; nothing is duplicated or written here.
"""

import re
from dataclasses import dataclass, field

from sqlalchemy import or_

from app.languages.common_phrases import (
    CATEGORY_ORDER,
    COMMON_PHRASES,
    LABEL_ALIASES,
    phrasebook_audio_url,
)
from app.languages.variants import (
    ADDRESSEE_LABELS,
    ADDRESSEE_LANGUAGES,
    REGISTER_CHOICES,
    alternates_for,
    variant_audio_url,
)
from app.models import Item, Phrase
from app.models_language import TermCard
from app.utils.text import normalize_text

_ADDRESSEE = re.compile(
    r"\s*\((?:to )?(a man|a woman|a group)\)\s*$", re.IGNORECASE
)
_ADDRESSEE_VALUES = {
    "a man": "male",
    "a woman": "female",
    "a group": "group",
}
_ALIASES = {
    normalize_text(key): value for key, value in LABEL_ALIASES.items()
}


def base_label(value):
    """Return the meaning label without a trailing ``(to a man)`` aside."""
    text = (value or "").strip()
    text = _ADDRESSEE.sub("", text).strip()
    if not text:
        return text
    alias = _ALIASES.get(normalize_text(text))
    return alias or (text[0].upper() + text[1:])


def addressee_from_gloss(value):
    match = _ADDRESSEE.search(value or "")
    if match is None:
        return "any"
    return _ADDRESSEE_VALUES.get(match.group(1).lower(), "any")


def register_options(language_code):
    return list(REGISTER_CHOICES.get(language_code, []))


def default_register(language_code):
    choices = register_options(language_code)
    return choices[0][0] if choices else ""


def addressee_options(language_code):
    if language_code not in ADDRESSEE_LANGUAGES:
        return []
    return [("any", "Anyone")] + [
        (value, ADDRESSEE_LABELS[value])
        for value in ("male", "female", "group")
    ]


def normalize_register(language_code, value):
    choices = {choice for choice, _label in register_options(language_code)}
    return value if value in choices else default_register(language_code)


def normalize_addressee_choice(language_code, value):
    if language_code not in ADDRESSEE_LANGUAGES:
        return "any"
    return value if value in {"any", "male", "female", "group"} else "any"


@dataclass
class Form:
    text: str
    transliteration: str = ""
    audio_path: str | None = None
    register: str | None = None
    addressee: str = "any"

    @property
    def identity(self):
        return normalize_text(self.text)

    def to_dict(self):
        return {
            "text": self.text,
            "transliteration": self.transliteration,
            "audio": self.audio_path,
            "register": self.register,
            "addressee": self.addressee,
        }


@dataclass
class Row:
    key: str
    label: str
    category: str
    notes: str = ""
    order: int = 500
    saved: bool = False
    forms: dict[str, Form] = field(default_factory=dict)

    def add(self, form):
        if not form.text:
            return
        existing = self.forms.get(form.identity)
        if existing is None:
            self.forms[form.identity] = form
            return
        # Prefer the richer copy: keep the pack's register, but fill in audio
        # and romanization from the deck or a saved lookup.
        if not existing.transliteration:
            existing.transliteration = form.transliteration
        if not existing.audio_path:
            existing.audio_path = form.audio_path
        if existing.register is None and form.register:
            existing.register = form.register
        # A form that works for anyone stays "any". Narrowing it because a
        # lookup for one addressee happened to use the same text would make the
        # default Anyone view show a needlessly specific form.

    def to_dict(self):
        return {
            "key": self.key,
            "label": self.label,
            "category": self.category,
            "notes": self.notes,
            "saved": self.saved,
            "forms": [form.to_dict() for form in self.forms.values()],
        }


def _pack_for_label(language_code, label):
    for entry in COMMON_PHRASES.get(language_code, []):
        if normalize_text(entry["label"]) == normalize_text(label):
            return entry
    return None


# The pack labels carry their own category. These are the extra meanings the
# deck and saved lookups contribute that are not in the Korean pack.
_EXTRA_CATEGORY_LABELS = {
    "Greetings": {"Welcome", "Goodbye"},
    "Introductions": {"My name is Mariam"},
}
_CATEGORY_BY_LABEL = {
    normalize_text(entry["label"]): entry["category"]
    for entries in COMMON_PHRASES.values()
    for entry in entries
}
_CATEGORY_BY_LABEL.update(
    {
        normalize_text(label): category
        for category, labels in _EXTRA_CATEGORY_LABELS.items()
        for label in labels
    }
)


def category_for_label(language_code, label):
    entry = _pack_for_label(language_code, label)
    if entry is not None:
        return entry["category"]
    return _CATEGORY_BY_LABEL.get(normalize_text(label), "My lookups")


_FOOD = {
    "water",
    "coffee",
    "tea",
    "bread",
    "injeraflatbread",
    "foodmeal",
    "meat",
    "egg",
    "milk",
    "sugar",
    "salt",
    "onecupofcoffeeplease",
    "iwantwater",
    "itisverydelicious",
    "delicious",
    "birrethiopiancurrency",
    "howmuchisit",
    "itisexpensive",
    "itischeap",
    "market",
    "shop",
    "iwantthisone",
}
_PEOPLE = {
    "house",
    "homehouse",
    "school",
    "hospital",
    "family",
    "mother",
    "father",
    "brother",
    "sister",
    "child",
    "friend",
}
_DIRECTIONS = {
    "straightahead",
    "left",
    "right",
    "whereisit",
    "roadstreet",
    "taxi",
    "car",
}
_NUMBERS = {
    "one",
    "two",
    "three",
    "four",
    "five",
    "six",
    "seven",
    "eight",
    "nine",
    "ten",
}


def category_for_item(item, language_code, label):
    entry = _pack_for_label(language_code, label)
    if entry is not None:
        return entry["category"]
    named = _CATEGORY_BY_LABEL.get(normalize_text(label))
    if named is not None:
        return named
    if item.item_type == "grammar":
        return "Grammar"
    key = normalize_text(label)
    if key in _NUMBERS:
        return "Numbers"
    if key in _DIRECTIONS:
        return "Getting around"
    if key in _FOOD:
        return "Food & drink"
    if key in _PEOPLE:
        return "People"
    if item.item_type == "lexeme":
        return "Core words"
    return "Everyday"


def select_form(forms, register=None, addressee="any"):
    """Pick the form that best matches the learner's chosen lens.

    Returns ``(form, match)`` where ``match`` is ``exact``, ``register``,
    ``addressee``, ``neutral``, or ``closest``. A form with no register is
    neutral and counts as a match for any register.
    """
    forms = [form for form in forms if form.text]
    if not forms:
        return None, "none"
    addressee = addressee or "any"

    def register_ok(form):
        return form.register is None or form.register == register

    def exact(form):
        return register_ok(form) and form.addressee == addressee

    def same_register(form):
        return register_ok(form) and form.addressee == "any"

    def same_addressee(form):
        return form.addressee == addressee

    def neutral(form):
        return form.register is None

    for predicate, label in (
        (exact, "exact"),
        (same_addressee, "addressee"),
        (same_register, "register"),
        (neutral, "neutral"),
        (lambda form: form.addressee == "any", "closest"),
    ):
        for form in forms:
            if predicate(form):
                return form, label
    return forms[0], "closest"


def decorate_rows(rows, register, addressee):
    decorated = []
    for row in rows:
        form, match = select_form(row.forms.values(), register, addressee)
        if form is None:
            continue
        payload = row.to_dict()
        payload["selected"] = form.to_dict()
        payload["match"] = match
        payload["search"] = " ".join(
            part
            for part in [
                row.label,
                row.category,
                row.notes,
                " ".join(form.text for form in row.forms.values()),
                " ".join(
                    form.transliteration
                    for form in row.forms.values()
                    if form.transliteration
                ),
            ]
            if part
        ).lower()
        decorated.append(payload)
    return decorated


def _phrase_query(language):
    query = Phrase.query
    if language.code == "ko":
        # Legacy Korean lookups predate the language foreign key.
        return query.filter(
            or_(
                Phrase.target_language_id == language.id,
                Phrase.target_language_id.is_(None),
            )
        )
    return query.filter(Phrase.target_language_id == language.id)


def build_rows(language, user_id, audio_dir):
    """Return every phrasebook row in display order, undecorated."""
    rows = {}
    for index, entry in enumerate(COMMON_PHRASES.get(language.code, [])):
        key = normalize_text(entry["label"])
        row = Row(
            key=key,
            label=entry["label"],
            category=entry["category"],
            notes=entry.get("notes") or "",
            order=index,
        )
        for register, form in entry["forms"].items():
            row.add(
                Form(
                    text=form["text"],
                    transliteration=form.get("transliteration") or "",
                    audio_path=phrasebook_audio_url(
                        audio_dir, language.code, form["text"]
                    ),
                    register=register,
                    addressee="any",
                )
            )
        rows[key] = row

    saved_item_ids = set()
    if user_id is not None:
        saved_item_ids = {
            card.item_id
            for card in TermCard.query.filter_by(
                user_id=user_id, language_id=language.id
            ).all()
            if card.item_id
        }

    items = (
        Item.query.filter_by(language_id=language.id)
        .order_by(Item.id.asc())
        .all()
    )
    for item in items:
        if not item.target_text:
            continue
        label = base_label(item.gloss)
        key = normalize_text(label)
        if not key:
            continue
        row = rows.get(key)
        if row is None:
            row = Row(
                key=key,
                label=label,
                category=category_for_item(item, language.code, label),
            )
            rows[key] = row
        addressee = addressee_from_gloss(item.gloss)
        row.add(
            Form(
                text=item.target_text,
                transliteration=item.transliteration or "",
                audio_path=item.audio_path,
                register=None,
                addressee=addressee,
            )
        )
        for alternate in alternates_for(language.code, item.target_text):
            row.add(
                Form(
                    text=alternate["text"],
                    transliteration=alternate.get("transliteration") or "",
                    audio_path=variant_audio_url(
                        audio_dir, language.code, alternate["text"]
                    ),
                    register=alternate.get("register"),
                    addressee="any",
                )
            )
        if item.id in saved_item_ids:
            row.saved = True

    for phrase in _phrase_query(language).order_by(Phrase.id.asc()).all():
        if not phrase.target_text:
            continue
        label = base_label(phrase.source_text)
        key = normalize_text(label)
        if not key:
            continue
        row = rows.get(key)
        if row is None:
            row = Row(
                key=key,
                label=label,
                category=category_for_label(language.code, label),
            )
            rows[key] = row
        row.add(
            Form(
                text=phrase.target_text,
                transliteration=phrase.target_transliteration or "",
                audio_path=phrase.audio_path,
                register=(phrase.register or "").strip() or None,
                addressee=(phrase.addressee or "any").strip().lower(),
            )
        )

    rows = [row for row in rows.values() if row.forms]
    category_index = {name: index for index, name in enumerate(CATEGORY_ORDER)}
    return sorted(
        rows,
        key=lambda row: (
            category_index.get(row.category, len(CATEGORY_ORDER)),
            row.order,
            row.label.lower(),
        ),
    )


def build_phrasebook(language, user_id, audio_dir, register, addressee):
    rows = build_rows(language, user_id, audio_dir)
    return decorate_rows(rows, register, addressee)


def group_rows(rows):
    """Keep the category order while making headings easy for the template."""
    groups = []
    for row in rows:
        if not groups or groups[-1][0] != row["category"]:
            groups.append((row["category"], []))
        groups[-1][1].append(row)
    return groups


def phrasebook_size(language):
    """Number of meanings, for the Today card and empty states."""
    labels = {
        normalize_text(entry["label"])
        for entry in COMMON_PHRASES.get(language.code, [])
    }
    labels.update(
        normalize_text(base_label(item.gloss))
        for item in Item.query.filter_by(language_id=language.id).all()
        if item.target_text
    )
    labels.update(
        normalize_text(base_label(phrase.source_text))
        for phrase in _phrase_query(language).all()
        if phrase.target_text
    )
    labels.discard("")
    return len(labels)
