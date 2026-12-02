"""Library audit and duplicate-cleanup coverage."""

import json
import os

from app import db
from app.learning import audit
from app.models import ConversationLine, Item, Phrase


def _phrase(source="Hello", target="안녕하세요", audio="a.mp3", **kwargs):
    return Phrase(
        source_text=source,
        target_text=target,
        audio_path=f"/static/audio/{audio}",
        register=kwargs.get("register", "polite"),
        addressee=kwargs.get("addressee", "any"),
        target_language_id=kwargs.get("language_id"),
    )


def _item(target="안녕하세요", gloss="hello", **kwargs):
    return Item(
        item_type=kwargs.get("item_type", "chunk"),
        target_text=target,
        gloss=gloss,
        level=1,
        default_skill="produce",
        audio_path=kwargs.get("audio"),
        review_status=kwargs.get("review_status", "unchecked"),
    )


def _touch(audio_dir, name):
    with open(os.path.join(audio_dir, name), "wb") as handle:
        handle.write(b"ID3-fake-audio")


def test_audit_reports_duplicate_lookups_with_the_oldest_keeper(app):
    with app.app_context():
        first = _phrase(audio="first.mp3")
        second = _phrase(audio="second.mp3")
        db.session.add_all([first, second])
        db.session.commit()
        _touch(app.config["AUDIO_DIR"], "first.mp3")
        _touch(app.config["AUDIO_DIR"], "second.mp3")

        report = audit.audit_library(
            [], [first, second], {}, app.config["AUDIO_DIR"],
            {"first.mp3", "second.mp3"},
        )

    groups = report["phrases"]["duplicate_groups"]
    assert len(groups) == 1
    assert groups[0]["keeper_id"] == first.id
    assert groups[0]["ids"] == [first.id, second.id]


def test_audit_does_not_merge_lookups_with_a_different_register(app):
    with app.app_context():
        polite = _phrase(audio="polite.mp3", register="polite")
        casual = _phrase(audio="casual.mp3", register="casual")
        db.session.add_all([polite, casual])
        db.session.commit()

        report = audit.audit_library(
            [], [polite, casual], {}, app.config["AUDIO_DIR"], set()
        )

    assert report["phrases"]["duplicate_groups"] == []


def test_audit_finds_items_with_the_same_surface_text(app):
    with app.app_context():
        first = _item(gloss="hello", audio="/static/audio/one.mp3")
        second = _item(gloss="hi", audio="/static/audio/two.mp3")
        db.session.add_all([first, second])
        db.session.commit()
        _touch(app.config["AUDIO_DIR"], "one.mp3")
        _touch(app.config["AUDIO_DIR"], "two.mp3")

        report = audit.audit_library(
            [first, second], [], {}, app.config["AUDIO_DIR"],
            {"one.mp3", "two.mp3"},
        )

    groups = report["items"]["duplicate_groups"]
    assert len(groups) == 1
    assert groups[0]["ids"] == [first.id, second.id]
    assert groups[0]["glosses"] == ["hello", "hi"]


def test_duration_outlier_flags_a_doubled_clip(monkeypatch):
    durations = {
        "a.mp3": 0.80,
        "b.mp3": 0.90,
        "c.mp3": 0.85,
        "d.mp3": 2.10,
    }
    monkeypatch.setattr(
        audit, "audio_duration", lambda path: durations[os.path.basename(path)]
    )
    records = [
        {
            "kind": "item",
            "id": index,
            "language": "ko",
            "text": "안녕하세요",
            "path": f"/static/audio/{name}",
            "label": name,
        }
        for index, name in enumerate(durations, start=1)
    ]

    flagged = audit.duration_outliers(records, "/tmp")

    assert [entry["label"] for entry in flagged] == ["d.mp3"]
    assert flagged[0]["typical_duration"] == 0.88


def test_dedupe_phrases_is_a_dry_run_until_applied(app):
    with app.app_context():
        first = _phrase(audio="first.mp3")
        second = _phrase(audio="second.mp3")
        db.session.add_all([first, second])
        db.session.commit()
        _touch(app.config["AUDIO_DIR"], "first.mp3")
        _touch(app.config["AUDIO_DIR"], "second.mp3")
        phrases = [first, second]

        _plan, stats = audit.dedupe_phrases(
            phrases, app.config["AUDIO_DIR"], ConversationLine, apply=False
        )
        assert stats == {"removed": 0, "repointed": 0}
        assert Phrase.query.count() == 2

        _plan, stats = audit.dedupe_phrases(
            phrases, app.config["AUDIO_DIR"], ConversationLine, apply=True
        )
        assert stats["removed"] == 1
        assert Phrase.query.count() == 1
        assert db.session.get(Phrase, first.id) is not None
        assert db.session.get(Phrase, second.id) is None


def test_library_audit_cli_reports_and_emits_json(app, runner):
    with app.app_context():
        db.session.add_all([_phrase(audio="first.mp3"), _phrase(audio="second.mp3")])
        db.session.commit()
        _touch(app.config["AUDIO_DIR"], "first.mp3")
        _touch(app.config["AUDIO_DIR"], "second.mp3")

    text = runner.invoke(args=["library-audit"])
    assert text.exit_code == 0
    assert "Duplicate lookups: 1 group(s), 1 extra row(s)" in text.output

    machine = runner.invoke(args=["library-audit", "--json"])
    assert machine.exit_code == 0
    payload = json.loads(machine.output)
    assert payload["phrases"]["duplicate_groups"][0]["keeper_id"] == 1


def test_library_dedupe_cli_applies_on_request(app, runner):
    with app.app_context():
        db.session.add_all([_phrase(audio="first.mp3"), _phrase(audio="second.mp3")])
        db.session.commit()
        _touch(app.config["AUDIO_DIR"], "first.mp3")
        _touch(app.config["AUDIO_DIR"], "second.mp3")

    dry = runner.invoke(args=["library-dedupe"])
    assert dry.exit_code == 0
    assert "Dry run" in dry.output
    with app.app_context():
        assert Phrase.query.count() == 2

    applied = runner.invoke(args=["library-dedupe", "--apply"])
    assert applied.exit_code == 0
    assert "Removed 1 duplicate row(s)" in applied.output
    with app.app_context():
        assert Phrase.query.count() == 1
