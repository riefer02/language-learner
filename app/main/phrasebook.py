"""The personal phrasebook: a reference view over common phrases and lookups."""

from flask import abort, current_app, render_template, request

from app.learning.phrasebook import (
    addressee_options,
    build_phrasebook,
    group_rows,
    normalize_addressee_choice,
    normalize_register,
    register_options,
)
from app.learning.seed_data import seed_content
from app.learning.service import current_language, get_or_create_local_user
from app.main import main
from app.models import Item
from app.utils.text import tts_lang


@main.route("/<lang_code>/phrasebook")
def phrasebook():
    # A brand-new database has no language row yet. Seeding here is the same
    # first-run behaviour as Today, and makes the reference page usable before
    # the learner has opened a review card.
    if Item.query.count() == 0:
        user, _items, _cards = seed_content()
    else:
        user = get_or_create_local_user()
    language = current_language(user)
    if language is None:
        abort(404)

    register = normalize_register(
        language.code, request.args.get("register")
    )
    addressee = normalize_addressee_choice(
        language.code, request.args.get("addressee")
    )
    query = (request.args.get("q") or "").strip()[:100]

    rows = build_phrasebook(
        language,
        user.id,
        current_app.config["AUDIO_DIR"],
        register,
        addressee,
    )
    needle = query.lower()
    matched = [
        row for row in rows if not needle or needle in row["search"]
    ]
    matched_keys = {row["key"] for row in matched}
    visible_categories = {row["category"] for row in matched}

    return render_template(
        "phrasebook.html",
        language=language,
        rows=rows,
        groups=group_rows(rows),
        matched_keys=matched_keys,
        visible_categories=visible_categories,
        visible_count=len(matched),
        register=register,
        addressee=addressee,
        register_choices=register_options(language.code),
        addressee_choices=addressee_options(language.code),
        q=query,
        tts_language=tts_lang(language.code, "ko-KR"),
    )
