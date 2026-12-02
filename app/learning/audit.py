"""Library auditing and duplicate cleanup.

The lookup library is append-only: every successful lookup becomes a new
``Phrase`` row with its own audio file, even when the learner asked for the same
thing twice. Regenerated item audio can also leave clips that no longer match
the item. This module finds duplicates and suspicious audio without changing
anything; the ``library-audit`` / ``library-dedupe`` CLI commands decide what to
show and what to apply.

Nothing here calls a model or spends credits.
"""

import hashlib
import os
import subprocess
from collections import defaultdict
from statistics import median

from app.languages.common_phrases import (
    COMMON_PHRASES,
    phrasebook_audio_filename,
)
from app.utils.text import normalize_text

KIND_ITEM = "item"
KIND_PHRASE = "phrase"

# A clip this much longer than its peers of the same size is probably a double
# read (or a runaway reply) rather than a slower voice. Both an absolute and a
# relative margin are required so short clips are not flagged for a few ms.
DURATION_RATIO = 2.0
DURATION_MARGIN_SECONDS = 1.0

# Duration is computed per character bucket. Buckets keep unrelated short and
# long phrases from being compared with each other.
CHAR_BUCKET = 4


def audio_file(audio_dir, public_path):
    """Return the on-disk path for a stored ``/static/audio/...`` value."""
    if not public_path:
        return None
    return os.path.join(audio_dir, os.path.basename(str(public_path)))


def audio_exists(audio_dir, public_path):
    path = audio_file(audio_dir, public_path)
    try:
        return bool(path) and os.path.getsize(path) > 0
    except OSError:
        return False


def audio_duration(path):
    """Return an MP3 duration in seconds, or ``None`` when it cannot be read."""
    try:
        result = subprocess.run(
            [
                "ffprobe",
                "-v",
                "error",
                "-show_entries",
                "format=duration",
                "-of",
                "default=nw=1:nk=1",
                path,
            ],
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    try:
        duration = float(result.stdout.strip())
    except (TypeError, ValueError):
        return None
    return duration if duration > 0 else None


def phrase_key(phrase):
    """The identity of a lookup: same languages, words, register, addressee."""
    return (
        phrase.target_language_id,
        normalize_text(phrase.source_text),
        normalize_text(phrase.target_text),
        (phrase.register or "").strip().lower(),
        (phrase.addressee or "any").strip().lower(),
    )


def item_key(item):
    """What makes two items the same thing to a learner.

    The gloss is deliberately excluded: ``hello`` and ``hi`` are the same
    target word, and the database already allows both under its unique
    constraint. ``item_type`` is part of the key so a lexeme and a grammar
    pattern with identical surface text are not collapsed.
    """
    return (
        item.language_id,
        normalize_text(item.target_text),
        (item.item_type or "lexeme").strip().lower(),
    )


def duplicate_groups(records, key):
    """Group records by ``key`` and return only groups with more than one."""
    groups = defaultdict(list)
    for record in records:
        identity = key(record)
        if not identity[1]:
            continue
        groups[identity].append(record)
    return [
        sorted(group, key=lambda record: record.id or 0)
        for group in groups.values()
        if len(group) > 1
    ]


def choose_phrase_keeper(group, audio_dir):
    """Keep the oldest row that still has audio; otherwise the oldest row."""
    def rank(phrase):
        return (
            1 if audio_exists(audio_dir, phrase.audio_path) else 0,
            -(phrase.id or 0),
        )

    return max(group, key=rank)


def choose_item_keeper(group, audio_dir):
    """Prefer native-checked, then a playable clip, then the oldest row."""
    def rank(item):
        return (
            1 if item.review_status == "native_checked" else 0,
            1 if audio_exists(audio_dir, item.audio_path) else 0,
            -(item.id or 0),
        )

    return max(group, key=rank)


def duplicate_hashes(audio_dir):
    """Audio files whose bytes are identical, grouped by SHA-256."""
    by_hash = defaultdict(list)
    try:
        names = sorted(os.listdir(audio_dir))
    except OSError:
        return []
    for name in names:
        path = os.path.join(audio_dir, name)
        if not os.path.isfile(path):
            continue
        try:
            digest = hashlib.sha256()
            with open(path, "rb") as handle:
                for chunk in iter(lambda: handle.read(1024 * 256), b""):
                    digest.update(chunk)
        except OSError:
            continue
        by_hash[digest.hexdigest()].append(name)
    return [
        sorted(names)
        for names in by_hash.values()
        if len(names) > 1
    ]


def duration_outliers(records, audio_dir):
    """Flag clips much longer than same-language peers of similar length.

    ``records`` are dicts with ``kind``, ``language``, ``text``, ``path``, and
    ``label``. The comparison is by character-count bucket so a long sentence
    is never compared with a two-letter word.
    """
    buckets = defaultdict(list)
    measured = []
    for record in records:
        path = audio_file(audio_dir, record["path"])
        duration = audio_duration(path) if path else None
        if duration is None:
            continue
        chars = len(normalize_text(record.get("text") or ""))
        if chars < 2:
            continue
        enriched = dict(record, duration=duration, chars=chars)
        measured.append(enriched)
        bucket = (record["kind"], record.get("language"), chars // CHAR_BUCKET)
        buckets[bucket].append(enriched)

    flagged = []
    for bucket in buckets.values():
        if len(bucket) < 3:
            continue
        typical = median(entry["duration"] for entry in bucket)
        for entry in bucket:
            duration = entry["duration"]
            if (
                duration > typical * DURATION_RATIO
                and duration - typical > DURATION_MARGIN_SECONDS
            ):
                flagged.append(
                    dict(
                        entry,
                        typical_duration=round(typical, 2),
                        reason="longer than peer clips of similar length",
                    )
                )
    return sorted(flagged, key=lambda entry: entry["duration"], reverse=True)


def _audio_records(items, phrases, language_codes):
    records = []
    for item in items:
        if not item.audio_path:
            continue
        records.append(
            {
                "kind": KIND_ITEM,
                "id": item.id,
                "language": language_codes.get(item.language_id),
                "text": item.target_text,
                "gloss": item.gloss,
                "path": item.audio_path,
                "label": f"item #{item.id} {item.target_text}",
            }
        )
    for phrase in phrases:
        if not phrase.audio_path:
            continue
        records.append(
            {
                "kind": KIND_PHRASE,
                "id": phrase.id,
                "language": language_codes.get(phrase.target_language_id),
                "text": phrase.target_text,
                "gloss": phrase.source_text,
                "path": phrase.audio_path,
                "label": f"phrase #{phrase.id} {phrase.source_text} → "
                f"{phrase.target_text}",
            }
        )
    for code, entries in COMMON_PHRASES.items():
        for entry in entries:
            for form in entry["forms"].values():
                filename = phrasebook_audio_filename(code, form["text"])
                records.append(
                    {
                        "kind": "pack",
                        "id": None,
                        "language": code,
                        "text": form["text"],
                        "gloss": entry["label"],
                        "path": f"/static/audio/{filename}",
                        "label": f"pack {entry['label']} ({code})",
                    }
                )
    return records


def audit_library(items, phrases, language_codes, audio_dir, referenced):
    """Return a JSON-serializable report.

    ``referenced`` is the set of filenames the caller already treats as live
    (including curated variant files); the CLI builds it the same way
    ``media-audit`` does.
    """
    present = set()
    try:
        present = {
            name
            for name in os.listdir(audio_dir)
            if os.path.isfile(os.path.join(audio_dir, name))
        }
    except OSError:
        pass

    phrase_groups = duplicate_groups(phrases, phrase_key)
    item_groups = duplicate_groups(items, item_key)
    records = _audio_records(items, phrases, language_codes)
    outliers = duration_outliers(records, audio_dir)

    return {
        "audio_dir": audio_dir,
        "items": {
            "total": len(items),
            "without_audio": sum(1 for item in items if not item.audio_path),
            "missing_audio_file": [
                {
                    "id": item.id,
                    "text": item.target_text,
                    "path": item.audio_path,
                }
                for item in items
                if item.audio_path and not audio_exists(audio_dir, item.audio_path)
            ],
            "duplicate_groups": [
                {
                    "keeper_id": choose_item_keeper(group, audio_dir).id,
                    "ids": [item.id for item in group],
                    "text": group[0].target_text,
                    "glosses": [item.gloss for item in group],
                }
                for group in item_groups
            ],
            "unchecked": sum(
                1 for item in items if item.review_status != "native_checked"
            ),
        },
        "phrases": {
            "total": len(phrases),
            "duplicate_groups": [
                {
                    "keeper_id": choose_phrase_keeper(group, audio_dir).id,
                    "ids": [phrase.id for phrase in group],
                    "source_text": group[0].source_text,
                    "target_text": group[0].target_text,
                }
                for group in phrase_groups
            ],
        },
        "audio": {
            "referenced": len(referenced),
            "orphans": sorted(present - referenced),
            "missing": sorted(referenced - present),
            "identical_files": duplicate_hashes(audio_dir),
            "duration_outliers": outliers,
        },
    }


def dedupe_phrases(phrases, audio_dir, conversation_line_model, apply=False):
    """Merge duplicate lookup rows, optionally applying the change.

    The keeper is the oldest row that still has audio. Conversation lines that
    point at a removed row are repointed at the keeper. Audio files are left
    alone on purpose: ``media-gc`` removes the now-orphaned clips after the
    database change is committed.
    """
    from app import db

    groups = duplicate_groups(phrases, phrase_key)
    plan = []
    removed = 0
    repointed = 0
    for group in groups:
        keeper = choose_phrase_keeper(group, audio_dir)
        losers = [phrase for phrase in group if phrase.id != keeper.id]
        if not losers:
            continue
        entry = {
            "keeper": keeper,
            "losers": losers,
            "repointed": 0,
        }
        plan.append(entry)
        if not apply:
            continue
        for loser in losers:
            count = conversation_line_model.query.filter_by(
                phrase_id=loser.id
            ).update({"phrase_id": keeper.id}, synchronize_session=False)
            repointed += count or 0
            entry["repointed"] += count or 0
            db.session.delete(loser)
            removed += 1
    if apply and removed:
        db.session.commit()
    return plan, {"removed": removed, "repointed": repointed}
