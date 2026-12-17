"""JSON index for the global command palette.

The palette is intentionally framework-free: one endpoint returns the static
navigation/actions plus the same phrase rows the Phrasebook renders. The client
does local fuzzy matching, so typing never waits on a network request.
"""

from flask import abort, current_app, jsonify, url_for

from app.learning.audio_catalog import LANGUAGES as AUDIO_LESSON_LANGUAGES
from app.learning.constructs import constructs_for
from app.learning.patterns import patterns_for
from app.learning.phrasebook import build_phrasebook, default_register
from app.learning.service import (
    current_language,
    get_or_create_local_user,
    request_language,
)
from app.main import main
from app.models_language import Language

# These are the pages a learner reliably wants from anywhere. Keep this list
# short; the palette should feel curated, not like a sitemap.
_NAVIGATION = [
    ("today", "Today", "Your review queue and next action", "home dashboard due", "learn.today"),
    ("review", "Review", "Open the FSRS review loop", "study cards practice", "learn.review"),
    ("progress", "Progress", "Skills, retention, and can-do proof", "stats streak history", "learn.progress"),
    ("phrasebook", "Phrasebook", "Browse phrases by meaning, register, and addressee", "phrases reference vocabulary", "main.phrasebook"),
    ("verbs", "Verb tables", "Conjugations by person, tense, and register", "conjugation grammar verb paradigm tense", "main.verbs"),
    ("library", "My terms", "Saved words and looked-up phrases", "saved terms library history", "main.library"),
    ("lookup", "Look up", "Translate a word or phrase and generate audio", "translate search new", "main.index"),
    ("teacher", "Voice teacher", "Start a live speaking lesson", "speak conversation tutor", "teacher.panel"),
    ("settings", "Settings", "Language, goal, timezone, and reminders", "preferences profile", "main.settings"),
]


def _page_commands(language):
    code = language.code
    commands = []
    for key, label, description, keywords, endpoint in _NAVIGATION:
        commands.append(
            {
                "id": f"nav:{key}",
                "type": "navigate",
                "group": "Navigate",
                "label": label,
                "description": description,
                "keywords": keywords,
                "url": url_for(endpoint, lang_code=code),
            }
        )

    if code == "am":
        commands.append(
            {
                "id": "nav:fidel",
                "type": "navigate",
                "group": "Navigate",
                "label": "Fidel",
                "description": "Read the Ge’ez shapes",
                "keywords": "script alphabet amharic",
                "url": url_for("learn.fidel", lang_code=code),
            }
        )
    else:
        commands.append(
            {
                "id": "nav:hangul",
                "type": "navigate",
                "group": "Navigate",
                "label": "Hangul",
                "description": "Read Hangul, one block at a time",
                "keywords": "script alphabet korean",
                "url": url_for("learn.hangul", lang_code=code),
            }
        )
        commands.append(
            {
                "id": "nav:scenes",
                "type": "navigate",
                "group": "Navigate",
                "label": "Scenes",
                "description": "Scripted roleplay with a can-do result",
                "keywords": "roleplay mission speaking",
                "url": url_for("learn.scenes", lang_code=code),
            }
        )
        commands.append(
            {
                "id": "nav:sound_gym",
                "type": "navigate",
                "group": "Navigate",
                "label": "Sound Gym",
                "description": "Minimal-pair listening and production drills",
                "keywords": "listening pronunciation pairs",
                "url": url_for("learn.sound_gym", lang_code=code),
            }
        )
    if code in AUDIO_LESSON_LANGUAGES:
        commands.append(
            {
                "id": "nav:audio-lessons",
                "type": "navigate",
                "group": "Navigate",
                "label": "Audio lessons",
                "description": "Play or download full speaking lessons",
                "keywords": "audio playback headphones mp3 wav listening speaking",
                "url": url_for("main.audio_lessons", lang_code=code),
            }
        )
    if patterns_for(code) is not None:
        commands.append(
            {
                "id": "nav:patterns",
                "type": "navigate",
                "group": "Navigate",
                "label": "Pattern grid",
                "description": "Read the script as a consonant-by-vowel grid",
                "keywords": "script alphabet pattern grid fidel hangul reading",
                "url": url_for("main.patterns", lang_code=code),
            }
        )
    if constructs_for(code) is not None:
        commands.append(
            {
                "id": "nav:constructs",
                "type": "navigate",
                "group": "Navigate",
                "label": "Construct lessons",
                "description": "Build words from one rule or ending",
                "keywords": "grammar construct word building suffix particle lesson",
                "url": url_for("main.constructs", lang_code=code),
            }
        )
    return commands


def _action_commands(language):
    code = language.code
    commands = [
        {
            "id": "action:review:3",
            "type": "action",
            "group": "Actions",
            "label": "Start a 3-minute review",
            "description": "A quick session for a busy moment",
            "keywords": "study quick short",
            "url": url_for("learn.review", lang_code=code, mode=3),
        },
        {
            "id": "action:review:10",
            "type": "action",
            "group": "Actions",
            "label": "Start a 10-minute review",
            "description": "The default daily session",
            "keywords": "study normal daily",
            "url": url_for("learn.review", lang_code=code, mode=10),
        },
        {
            "id": "action:review:25",
            "type": "action",
            "group": "Actions",
            "label": "Start a 25-minute review",
            "description": "A longer focus block",
            "keywords": "study deep long",
            "url": url_for("learn.review", lang_code=code, mode=25),
        },
        {
            "id": "action:phrasebook:greetings",
            "type": "action",
            "group": "Actions",
            "label": "Phrasebook: Greetings",
            "description": "Filter the phrasebook to Greetings",
            "keywords": "hello good morning goodbye",
            "url": url_for("main.phrasebook", lang_code=code, q="Greetings"),
        },
        {
            "id": "action:phrasebook:politeness",
            "type": "action",
            "group": "Actions",
            "label": "Phrasebook: Politeness",
            "description": "Please, thank you, sorry, yes, no",
            "keywords": "thanks sorry polite",
            "url": url_for("main.phrasebook", lang_code=code, q="Politeness"),
        },
        {
            "id": "action:phrasebook:repair",
            "type": "action",
            "group": "Actions",
            "label": "Phrasebook: Repair phrases",
            "description": "Ask for slower speech or a repeat",
            "keywords": "understand repeat slowly",
            "url": url_for("main.phrasebook", lang_code=code, q="Repair"),
        },
        {
            "id": "action:phrasebook:formal",
            "type": "action",
            "group": "Actions",
            "label": "Phrasebook: Formal forms",
            "description": "Show the formal register everywhere",
            "keywords": "formal polite register",
            "url": url_for("main.phrasebook", lang_code=code, register="formal"),
        },
        {
            "id": "action:phrasebook:casual",
            "type": "action",
            "group": "Actions",
            "label": "Phrasebook: Casual forms",
            "description": "Show the casual register everywhere",
            "keywords": "casual informal register",
            "url": url_for("main.phrasebook", lang_code=code, register="casual"),
        },
        {
            "id": "action:phrasebook:mine",
            "type": "action",
            "group": "Actions",
            "label": "Phrasebook: My lookups",
            "description": "Your own saved lookups in the phrasebook",
            "keywords": "my phrases history personal",
            "url": url_for("main.phrasebook", lang_code=code, q="My lookups"),
        },
    ]

    if code == "am":
        commands.append(
            {
                "id": "action:phrasebook:woman",
                "type": "action",
                "group": "Actions",
                "label": "Phrasebook: Speaking to a woman",
                "description": "Casual forms addressed to a woman",
                "keywords": "female woman addressee amharic",
                "url": url_for(
                    "main.phrasebook",
                    lang_code=code,
                    register="casual",
                    addressee="female",
                ),
            }
        )

    for other in Language.query.filter_by(is_active=True).order_by(
        Language.id.asc()
    ):
        if other.id == language.id:
            continue
        commands.append(
            {
                "id": f"action:language:{other.code}",
                "type": "action",
                "group": "Actions",
                "label": f"Switch to {other.name}",
                "description": "Change the learning language",
                "keywords": f"language {other.name} {other.code}",
                "action": "switch-language",
                "code": other.code,
            }
        )
    return commands


def _phrase_results(language, user_id, audio_dir):
    register = default_register(language.code)
    rows = build_phrasebook(language, user_id, audio_dir, register, "any")
    results = []
    for row in rows:
        selected = row["selected"]
        results.append(
            {
                "id": f"phrase:{row['key']}",
                "type": "phrase",
                "group": row["category"],
                "label": row["label"],
                "description": " · ".join(
                    part
                    for part in (
                        selected.get("text"),
                        selected.get("transliteration"),
                    )
                    if part
                ),
                "category": row["category"],
                "search": row["search"],
                "url": url_for(
                    "main.phrasebook",
                    lang_code=language.code,
                    q=row["label"],
                ),
            }
        )
    return results


@main.route("/api/command-index")
def command_index():
    """Return navigation, actions, and language-scoped phrases for the palette."""
    user = get_or_create_local_user()
    language = request_language() or current_language(user)
    if language is None:
        abort(404)
    return jsonify(
        {
            "language": {"code": language.code, "name": language.name},
            "commands": _page_commands(language)
            + _action_commands(language),
            "phrases": _phrase_results(
                language, user.id, current_app.config["AUDIO_DIR"]
            ),
        }
    )
