"""CLI commands for the learning loop."""

import json
import os
import uuid
from datetime import UTC, datetime
from pathlib import Path
from subprocess import TimeoutExpired

import click
from flask import current_app
from openai import OpenAIError

from app import db
from app.languages.audio_lessons import MAX_EXTRA_RESPONSE_SECONDS
from app.learning.analytics import metrics_summary
from app.learning.audio_catalog import publish_track, valid_slug
from app.learning.seed_data import seed_content
from app.models import ContentReport, Item
from app.models_language import Language
from app.services.audio import DEFAULT_TTS_MODEL, generate_audio
from app.services.lesson_audio import load_lesson, render_lesson, speech_clips
from app.services.lesson_gemini import DEFAULT_GEMINI_LESSON_MODEL
from app.utils.media import AudioBatch, remove_files, safe_audio_filename


def register_learning_cli(app):
    @app.cli.command("generate-lesson-audio")
    @click.argument("script", type=click.Path(exists=True, dir_okay=False, path_type=Path))
    @click.argument("output", type=click.Path(dir_okay=False, path_type=Path))
    @click.option("--offline", is_flag=True, help="Require recordings or cached clips.")
    @click.option("--dry-run", is_flag=True, help="Validate the script and report its size.")
    @click.option("--timings", is_flag=True, help="Print measured response windows.")
    @click.option("--portal", metavar="SLUG", help="Add this export to Audio lessons in Kiku.")
    @click.option("--extra-response-seconds", type=int, help="Add seconds after every speaking cue.")
    def generate_lesson_audio_command(
        script, output, offline, dry_run, timings, portal, extra_response_seconds,
    ):
        """Render a lesson SCRIPT (JSON) to a single OUTPUT (.wav or .mp3)."""
        if output.suffix.lower() not in {".wav", ".mp3"}:
            raise click.BadParameter("use a .wav or .mp3 extension", param_hint="OUTPUT")
        if portal is not None and not valid_slug(portal):
            raise click.BadParameter("use a name such as cafe-order", param_hint="--portal")
        if extra_response_seconds is not None and not (
            0 <= extra_response_seconds <= MAX_EXTRA_RESPONSE_SECONDS
        ):
            raise click.BadParameter(
                f"use 0–{MAX_EXTRA_RESPONSE_SECONDS} seconds", param_hint="--extra-response-seconds",
            )
        config = current_app.config
        try:
            lesson, chapters = load_lesson(
                script,
                guide_voice=config["TTS_VOICE_2"],
                lead_voice=config["TTS_VOICE_1"],
                partner_voice=config["TTS_VOICE_2"],
            )
            if lesson.synthesis == "gemini":
                model = config.get("GEMINI_LESSON_TTS_MODEL") or DEFAULT_GEMINI_LESSON_MODEL
            else:
                model = config.get("TTS_MODEL") or DEFAULT_TTS_MODEL
            extra = (
                lesson.extra_response_seconds
                if extra_response_seconds is None else extra_response_seconds
            )
            if dry_run:
                cache = output.parent / ".lesson-clips"
                sources = {step.source(cache, model) for step in speech_clips(chapters)}
                missing = sum(not source.is_file() for source in sources)
                click.echo(f"{lesson.title} · {len(chapters)} chapters · {len(sources)} unique clips")
                click.echo(f"Speech synthesis needed for {missing} of those clips.")
                click.echo(f"Extra time after each speaking cue · {extra}s")
                return

            timeline, duration, responses = render_lesson(
                lesson.title, chapters, output, model=model, offline=offline,
                extra_response_seconds=extra,
            )
            if portal:
                publish_track(
                    config["LESSON_AUDIO_DIR"], lesson.language, portal, output,
                    lesson.title, duration, timeline, extra=extra, curriculum=lesson.curriculum,
                )
        except (ValueError, OSError, RuntimeError, OpenAIError, TimeoutExpired) as error:
            raise click.ClickException(str(error)) from error

        click.echo(f"Wrote {output} ({duration:.1f} seconds)")
        if portal:
            pace_query = f"&extra={extra}" if extra else ""
            click.echo(f"Audio lessons · /{lesson.language}/audio-lessons?lesson={portal}{pace_query}")
        for start, chapter in timeline:
            minutes, seconds = divmod(int(start), 60)
            click.echo(f"{minutes:02d}:{seconds:02d} {chapter}")
        if timings:
            for start, end, mode in responses:
                click.echo(f"{start:6.2f}–{end:6.2f}s · {end - start:.2f}s · {mode}")

    @app.cli.command("seed-content")
    def seed_content_command():
        """Insert the starter Korean content and create review cards."""
        user, created_items, created_cards = seed_content()
        click.echo(
            f"User {user.id}: added {created_items} item(s), "
            f"created {created_cards} review card(s)."
        )

    @app.cli.command("seed-amharic")
    def seed_amharic_command():
        """Insert the starter Amharic deck and fidel content metadata."""
        from app.languages.seed import seed_amharic

        result = seed_amharic()
        click.echo(
            f"Amharic language {result['language_id']}: "
            f"{result['created_items']} new item(s), "
            f"{result['total_items']} total, "
            f"{result['created_cards']} review card(s)."
        )

    @app.cli.command("metrics")
    def metrics_command():
        """Print the alpha activation and retention summary."""
        click.echo(json.dumps(metrics_summary(), indent=2))

    @app.cli.command("language-audit")
    def language_audit_command():
        """Report legacy-to-language-core backfill coverage."""
        from app.models import Conversation, Event, Item, Phrase, User
        from app.models_language import ItemForm, ItemGloss, Language

        languages = Language.query.order_by(Language.code.asc()).all()
        items = Item.query.all()
        untagged_items = sum(1 for item in items if item.language_id is None)
        items_without_form = sum(1 for item in items if not item.forms)
        items_without_gloss = sum(1 for item in items if not item.glosses)

        payload = {
            "languages": [
                {"code": language.code, "active": language.is_active}
                for language in languages
            ],
            "items": len(items),
            "items_untagged": untagged_items,
            "items_without_primary_form": items_without_form,
            "items_without_gloss": items_without_gloss,
            "item_forms": ItemForm.query.count(),
            "item_glosses": ItemGloss.query.count(),
            "phrases_untagged": Phrase.query.filter(
                Phrase.target_language_id.is_(None)
            ).count(),
            "conversations_untagged": Conversation.query.filter(
                Conversation.language_id.is_(None)
            ).count(),
            "users_untagged": User.query.filter(
                User.target_language_id.is_(None)
            ).count(),
            "events_untagged": Event.query.filter(
                Event.language_id.is_(None)
            ).count(),
        }
        click.echo(json.dumps(payload, indent=2))

    @app.cli.command("library-audit")
    @click.option("--json", "as_json", is_flag=True, help="Emit machine-readable JSON.")
    def library_audit_command(as_json):
        """Report duplicate lookups, item duplicates, and suspicious audio.

        This is read-only. It never calls a model and never deletes a file.
        """
        from app.languages.common_phrases import (
            all_phrasebook_audio_filenames,
        )
        from app.languages.variants import all_variant_audio_filenames
        from app.learning.audit import audit_library
        from app.models import Conversation, Item, Phrase
        from app.models_language import Language
        from app.services.paradigm_audio import all_paradigm_audio_filenames
        from app.utils.media import referenced_audio_filenames

        items = Item.query.order_by(Item.id.asc()).all()
        phrases = Phrase.query.order_by(Phrase.id.asc()).all()
        language_codes = {
            language.id: language.code for language in Language.query.all()
        }
        referenced = referenced_audio_filenames(
            [phrase.audio_path for phrase in phrases],
            [row[0] for row in db.session.query(Conversation.audio_path).all()],
            [item.audio_path for item in items],
            all_variant_audio_filenames(current_app.config["AUDIO_DIR"]),
            all_phrasebook_audio_filenames(current_app.config["AUDIO_DIR"]),
            all_paradigm_audio_filenames(current_app.config["AUDIO_DIR"]),
        )
        report = audit_library(
            items,
            phrases,
            language_codes,
            current_app.config["AUDIO_DIR"],
            referenced,
        )

        if as_json:
            click.echo(json.dumps(report, indent=2, ensure_ascii=False))
            return

        duplicate_phrase_rows = sum(
            len(group["ids"]) - 1 for group in report["phrases"]["duplicate_groups"]
        )
        duplicate_item_rows = sum(
            len(group["ids"]) - 1 for group in report["items"]["duplicate_groups"]
        )
        click.echo(
            f"Items: {report['items']['total']} "
            f"({report['items']['without_audio']} without audio, "
            f"{report['items']['unchecked']} not native-checked)"
        )
        click.echo(f"Lookups: {report['phrases']['total']} saved phrase(s)")
        click.echo(
            f"Duplicate lookups: {len(report['phrases']['duplicate_groups'])} "
            f"group(s), {duplicate_phrase_rows} extra row(s)"
        )
        for group in report["phrases"]["duplicate_groups"]:
            click.echo(
                f"  keep #{group['keeper_id']}: {group['source_text']} → "
                f"{group['target_text']} (ids {group['ids']})"
            )
        click.echo(
            f"Duplicate items: {len(report['items']['duplicate_groups'])} "
            f"group(s), {duplicate_item_rows} extra row(s)"
        )
        for group in report["items"]["duplicate_groups"]:
            click.echo(
                f"  keep #{group['keeper_id']}: {group['text']} "
                f"(ids {group['ids']}, glosses {group['glosses']})"
            )

        audio = report["audio"]
        click.echo(
            f"Audio: {audio['referenced']} referenced, "
            f"{len(audio['orphans'])} orphaned, "
            f"{len(audio['missing'])} missing"
        )
        for name in audio["orphans"]:
            click.echo(f"  orphan  {name}")
        for name in audio["missing"]:
            click.echo(f"  missing {name}")
        if audio["identical_files"]:
            click.echo(
                f"Identical audio: {len(audio['identical_files'])} group(s)"
            )
            for names in audio["identical_files"]:
                click.echo(f"  same bytes: {', '.join(names)}")
        if audio["duration_outliers"]:
            click.echo(
                f"Suspicious duration: {len(audio['duration_outliers'])} clip(s)"
            )
            for entry in audio["duration_outliers"]:
                click.echo(
                    f"  {entry['label']}: {entry['duration']:.2f}s "
                    f"(peer median {entry['typical_duration']:.2f}s)"
                )

    @app.cli.command("library-dedupe")
    @click.option(
        "--apply",
        is_flag=True,
        help="Delete duplicate rows. Without this flag the command is a dry run.",
    )
    @click.option(
        "--language",
        "language_code",
        default=None,
        help="Only lookups in this language code (e.g. ko, am).",
    )
    def library_dedupe_command(apply, language_code):
        """Merge duplicate saved lookups, keeping the oldest usable row.

        Audio is not deleted here; run ``flask media-gc`` afterwards to remove
        the clips that no longer have a row.
        """
        from app.learning.audit import dedupe_phrases
        from app.models import ConversationLine, Phrase

        query = Phrase.query
        if language_code:
            language = Language.query.filter_by(code=language_code).first()
            if language is None:
                raise click.ClickException(
                    f"Unknown language code: {language_code}"
                )
            query = query.filter(Phrase.target_language_id == language.id)
        phrases = query.order_by(Phrase.id.asc()).all()

        plan, stats = dedupe_phrases(
            phrases,
            current_app.config["AUDIO_DIR"],
            ConversationLine,
            apply=apply,
        )
        if not plan:
            click.echo("No duplicate lookups.")
            return

        for entry in plan:
            keeper = entry["keeper"]
            loser_ids = [phrase.id for phrase in entry["losers"]]
            click.echo(
                f"keep #{keeper.id}: {keeper.source_text} → "
                f"{keeper.target_text}; merge ids {loser_ids}"
            )
            for loser in entry["losers"]:
                if loser.audio_path and loser.audio_path != keeper.audio_path:
                    click.echo(
                        f"  audio left for media-gc: "
                        f"{loser.audio_path.rsplit('/', 1)[-1]}"
                    )

        if apply:
            click.echo(
                f"Removed {stats['removed']} duplicate row(s); "
                f"repointed {stats['repointed']} conversation line(s). "
                "Run `flask media-gc` to delete the orphaned audio."
            )
        else:
            click.echo(
                f"Dry run: {len(plan)} group(s) would lose "
                f"{sum(len(entry['losers']) for entry in plan)} row(s). "
                "Re-run with --apply to merge them."
            )

    @app.cli.command("content-reports")
    @click.option(
        "--status",
        "report_status",
        default="open",
        show_default=True,
        type=click.Choice(["open", "accepted", "rejected", "all"]),
    )
    @click.option("--limit", default=50, show_default=True, type=int)
    def content_reports_command(report_status, limit):
        """List learner-flagged content corrections."""
        query = ContentReport.query
        if report_status != "all":
            query = query.filter(ContentReport.status == report_status)
        reports = (
            query.order_by(
                ContentReport.created_at.desc(), ContentReport.id.desc()
            )
            .limit(max(1, limit))
            .all()
        )
        if not reports:
            click.echo("No content reports.")
            return
        for report in reports:
            click.echo(
                f"#{report.id} [{report.status}] "
                f"{report.surface}/{report.kind}"
            )
            click.echo(f"  shown:    {report.snapshot_text or '(none)'}")
            if report.suggested_text:
                click.echo(f"  suggest:  {report.suggested_text}")
            if report.context:
                click.echo(f"  context:  {report.context}")
            if report.note:
                click.echo(f"  note:     {report.note}")
            if report.item_id:
                click.echo(f"  item:     #{report.item_id}")
            if report.phrase_id:
                click.echo(f"  phrase:   #{report.phrase_id}")
            if report.scene_slug:
                click.echo(
                    f"  scene:    {report.scene_slug} step {report.step_index}"
                )
            if report.construct_slug:
                pair = (
                    f" pair {report.pair_index}"
                    if report.pair_index is not None
                    else ""
                )
                click.echo(f"  construct: {report.construct_slug}{pair}")
            if report.attribution:
                click.echo(f"  credit:   {report.attribution}")
            if report.resolution_note:
                click.echo(f"  resolved: {report.resolution_note}")

    @app.cli.command("content-report-close")
    @click.argument("report_id", type=int)
    @click.option(
        "--status",
        "decision",
        required=True,
        type=click.Choice(["accepted", "rejected"]),
    )
    @click.option("--note", "resolution_note", default=None)
    @click.option(
        "--force",
        is_flag=True,
        help="Change a report that is not currently open.",
    )
    def content_report_close_command(
        report_id, decision, resolution_note, force
    ):
        """Mark a content report accepted or rejected.

        Accepting a report does **not** mark the current text native-checked
        unless the suggestion exactly matches it. Edit the item first, then run
        ``flask content-check <item_id>``; cached audio still needs its own
        regeneration when target_text changes.
        """
        report = db.session.get(ContentReport, report_id)
        if report is None:
            raise click.ClickException(f"No content report #{report_id}.")
        if report.status != "open" and not force:
            raise click.ClickException(
                f"Report #{report.id} is already {report.status}; "
                "pass --force to change it."
            )
        previous_status = report.status
        report.status = decision
        report.resolved_at = datetime.now(UTC)
        if resolution_note:
            report.resolution_note = resolution_note.strip()[:1000]

        if decision == "accepted" and report.item_id and report.kind != "audio":
            item = db.session.get(Item, report.item_id)
            if item is not None:
                suggestion = (report.suggested_text or "").strip()
                if suggestion and suggestion == item.target_text:
                    item.review_status = "native_checked"
                    item.reviewed_at = datetime.now(UTC)
                else:
                    click.echo(
                        "Not marking native-checked: accepting a report does "
                        "not confirm the current text. Edit the item if needed, "
                        "then run `flask content-check <item_id>`."
                    )
        if (
            decision == "rejected"
            and previous_status == "accepted"
            and report.item_id
        ):
            click.echo(
                "If this report set the native-check, clear it with "
                "`flask content-check <item_id> --uncheck`."
            )
        if decision == "accepted" and report.construct_slug:
            click.echo(
                "Construct reports never mark a lesson checked automatically; "
                "edit the pack's speaker/review fields after verifying."
            )
        db.session.commit()
        click.echo(f"Report #{report.id} marked {report.status}.")

    @app.cli.command("content-check")
    @click.argument("item_id", type=int)
    @click.option(
        "--uncheck", is_flag=True, help="Clear a previous native-check."
    )
    def content_check_command(item_id, uncheck):
        """Mark an item as confirmed by a native speaker, or clear it."""
        item = db.session.get(Item, item_id)
        if item is None:
            raise click.ClickException(f"No item #{item_id}.")
        item.review_status = "unchecked" if uncheck else "native_checked"
        item.reviewed_at = None if uncheck else datetime.now(UTC)
        db.session.commit()
        click.echo(f"Item #{item.id} is {item.review_status}.")

    @app.cli.command("construct-audit")
    @click.option(
        "--language", "language_code", default=None, help="Limit to one code."
    )
    def construct_audit_command(language_code):
        """Read-only speaker review status for construct lessons."""
        from app.learning.constructs import CONSTRUCT_PACKS

        packs = CONSTRUCT_PACKS
        if language_code:
            pack = packs.get(language_code)
            if pack is None:
                raise click.ClickException(
                    f"No construct pack for {language_code}."
                )
            packs = {language_code: pack}
        for code, pack in sorted(packs.items()):
            language = Language.query.filter_by(code=code).first()
            click.echo(f"{code}: {pack.provenance_label()}")
            for lesson in pack.lessons:
                reports = 0
                if language is not None:
                    reports = ContentReport.query.filter_by(
                        language_id=language.id,
                        surface="construct",
                        construct_slug=lesson.slug,
                        status="open",
                    ).count()
                click.echo(
                    f"  {lesson.slug}: {lesson.provenance_label()}"
                    f" · open reports: {reports}"
                )

    @app.cli.command("generate-item-audio")
    @click.option("--limit", default=0, type=int, help="Only process N items.")
    @click.option("--voice", default=None, help="Override the configured TTS voice.")
    @click.option(
        "--force",
        is_flag=True,
        help="Regenerate audio even when an item already has a file.",
    )
    @click.option(
        "--dry-run",
        is_flag=True,
        help="List what would be generated without calling the API.",
    )
    @click.option(
        "--language",
        "language_code",
        default=None,
        help="Only items in this language code (e.g. ko, am).",
    )
    @click.option(
        "--item",
        "item_ids",
        multiple=True,
        type=int,
        help="Only regenerate these item IDs (repeat the flag for more).",
    )
    def generate_item_audio(
        limit, voice, force, dry_run, language_code, item_ids
    ):
        """Pre-generate cached audio for review items.

        This is intentionally a separate, explicit command: it spends API
        credits, so it never runs as part of seeding or app startup.
        """
        query = Item.query
        if language_code:
            language = Language.query.filter_by(code=language_code).first()
            if language is None:
                raise click.ClickException(
                    f"Unknown language code: {language_code}"
                )
            query = query.filter(Item.language_id == language.id)
        if item_ids:
            query = query.filter(Item.id.in_(item_ids))
        # Naming an item is an explicit request to redo it, so it overrides the
        # "only items without audio" default.
        items = [
            item
            for item in query.order_by(Item.id.asc()).all()
            if force or item_ids or not item.audio_path
        ]
        if limit and limit > 0:
            items = items[:limit]

        if not items:
            click.echo("No items need audio.")
            return

        voice = voice or current_app.config.get("TTS_VOICE_1", "onyx")
        if dry_run:
            click.echo(
                f"Dry run: would generate {len(items)} item(s) with voice {voice}."
            )
            for item in items:
                click.echo(f"  {item.id}: {item.target_text} — {item.gloss}")
            return

        audio_dir = current_app.config["AUDIO_DIR"]
        batch = AudioBatch(current_app.config["MEDIA_TMP_DIR"])
        pending = []
        generated = 0
        try:
            for item in items:
                pending = []
                filename = (
                    f"item_{item.id}_"
                    f"{safe_audio_filename(item.gloss, max_length=20)}_"
                    f"{uuid.uuid4().hex[:6]}.mp3"
                )
                staged = batch.path(filename)
                language = (
                    db.session.get(Language, item.language_id)
                    if item.language_id
                    else None
                )
                generate_audio(
                    item.target_text,
                    staged,
                    voice=voice,
                    language_code=language.code if language else "ko",
                )
                pending = batch.commit_to(
                    audio_dir, [(staged, filename)]
                )
                old_path = item.audio_path
                item.audio_path = f"/static/audio/{filename}"
                db.session.add(item)
                db.session.commit()
                # The file is referenced now; do not include it in rollback.
                pending = []
                generated += 1
                click.echo(f"  {item.id}: {item.target_text} → {filename}")

                if old_path and old_path != item.audio_path:
                    old_file = old_path.rsplit("/", 1)[-1]
                    remove_files([f"{audio_dir}/{old_file}"])
        except Exception as error:
            db.session.rollback()
            remove_files(pending)
            current_app.logger.exception("Item audio generation failed")
            raise click.ClickException(
                f"Audio generation failed after {generated} item(s): {error}"
            ) from error
        finally:
            batch.cleanup()

        click.echo(f"Generated audio for {generated} item(s).")

    @app.cli.command("generate-variant-audio")
    @click.option("--limit", default=0, type=int, help="Only process N forms.")
    @click.option("--voice", default=None, help="Override the configured TTS voice.")
    @click.option(
        "--force",
        is_flag=True,
        help="Regenerate audio even when a stored file already exists.",
    )
    @click.option(
        "--dry-run",
        is_flag=True,
        help="List what would be generated without calling the API.",
    )
    @click.option(
        "--language",
        "language_code",
        default=None,
        help="Only forms in this language code (e.g. ko, am).",
    )
    def generate_variant_audio_command(
        limit, voice, force, dry_run, language_code
    ):
        """Pre-generate audio for the 'Other ways to say it' forms.

        The gendered Amharic forms are also real items, so this updates their
        item audio too. Curated register forms get a stable file of their own.
        """
        from app.learning.service import review_variants
        from app.services.variant_audio import generate_variant_audio

        if language_code:
            language = Language.query.filter_by(code=language_code).first()
            if language is None:
                raise click.ClickException(
                    f"Unknown language code: {language_code}"
                )
            languages = [language]
        else:
            languages = Language.query.order_by(Language.id.asc()).all()

        candidates = []
        for language in languages:
            seen = set()
            items = (
                Item.query.filter_by(language_id=language.id)
                .order_by(Item.id.asc())
                .all()
            )
            for item in items:
                for variant in review_variants(item, language.code):
                    text = variant["text"]
                    if text in seen:
                        continue
                    seen.add(text)
                    if not force and variant["audio_path"]:
                        continue
                    candidates.append((language, text))

        if limit and limit > 0:
            candidates = candidates[:limit]

        if not candidates:
            click.echo("No variant audio needs generation.")
            return

        if dry_run:
            click.echo(
                f"Dry run: would generate {len(candidates)} form(s)."
            )
            for language, text in candidates:
                click.echo(f"  {language.code}: {text}")
            return

        voice = voice or current_app.config.get("TTS_VOICE_1", "onyx")
        generated = 0
        try:
            for language, text in candidates:
                path = generate_variant_audio(
                    language, text, voice=voice, force=force
                )
                generated += 1
                click.echo(f"  {language.code}: {text} → {path}")
        except Exception as error:
            current_app.logger.exception("Variant audio generation failed")
            raise click.ClickException(
                f"Variant audio failed after {generated} form(s): {error}"
            ) from error

        click.echo(f"Generated audio for {generated} form(s).")

    @app.cli.command("generate-paradigm-audio")
    @click.option("--limit", default=0, type=int, help="Only process N forms.")
    @click.option("--voice", default=None, help="Override the configured TTS voice.")
    @click.option(
        "--force",
        is_flag=True,
        help="Regenerate audio even when a stored file already exists.",
    )
    @click.option(
        "--dry-run",
        is_flag=True,
        help="List what would be generated without calling the API.",
    )
    @click.option(
        "--language",
        "language_code",
        default=None,
        help="Only forms in this language code (e.g. ko, am).",
    )
    def generate_paradigm_audio_command(
        limit, voice, force, dry_run, language_code
    ):
        """Pre-generate audio for every form in the verb tables.

        Forms are keyed by their text, so duplicates across verbs share one
        clip. The page also generates a missing clip on first press.
        """
        from app.learning.paradigm import VERB_TABLES
        from app.services.paradigm_audio import (
            generate_paradigm_audio,
            paradigm_audio_url,
        )

        if language_code:
            tables = VERB_TABLES.get(language_code)
            if tables is None:
                raise click.ClickException(
                    f"No verb tables for: {language_code}"
                )
            packs = [tables]
        else:
            packs = [VERB_TABLES[code] for code in sorted(VERB_TABLES)]

        audio_dir = current_app.config["AUDIO_DIR"]
        candidates = []
        for tables in packs:
            seen = set()
            for paradigm in tables.paradigms:
                for cell in paradigm.cells:
                    if cell.text in seen:
                        continue
                    seen.add(cell.text)
                    if not force and paradigm_audio_url(
                        audio_dir, tables.language_code, cell.text
                    ):
                        continue
                    candidates.append((tables.language_code, cell.text))

        if limit and limit > 0:
            candidates = candidates[:limit]

        if not candidates:
            click.echo("No verb-table audio needs generation.")
            return

        if dry_run:
            click.echo(
                f"Dry run: would generate {len(candidates)} form(s)."
            )
            for code, text in candidates:
                click.echo(f"  {code}: {text}")
            return

        voice = voice or current_app.config.get("TTS_VOICE_1", "onyx")
        generated = 0
        try:
            for code, text in candidates:
                path = generate_paradigm_audio(
                    code, text, voice=voice, force=force
                )
                generated += 1
                click.echo(f"  {code}: {text} → {path}")
        except Exception as error:
            current_app.logger.exception("Verb-table audio generation failed")
            raise click.ClickException(
                f"Verb-table audio failed after {generated} form(s): {error}"
            ) from error

        click.echo(f"Generated audio for {generated} form(s).")

    @app.cli.command("generate-phrasebook-audio")
    @click.option(
        "--language",
        "language_code",
        default=None,
        help="Only this language code (e.g. ko). Defaults to every pack.",
    )
    @click.option("--limit", default=0, type=int, help="Only generate N clips.")
    @click.option("--voice", default=None, help="Override the configured TTS voice.")
    @click.option(
        "--force",
        is_flag=True,
        help="Regenerate clips even when the stable file already exists.",
    )
    @click.option(
        "--default-only",
        is_flag=True,
        help="Only the default register for each phrase.",
    )
    @click.option(
        "--dry-run",
        is_flag=True,
        help="List what would be generated without calling the API.",
    )
    def generate_phrasebook_audio_command(
        language_code, limit, voice, force, default_only, dry_run
    ):
        """Pre-generate stable audio for the common-phrase pack.

        Files are content-addressed (``phrase_<lang>_<hash>.mp3``), so a phrase
        keeps one clip across page loads and phrasebook rows. This spends API
        credits and is never run by the app at startup.
        """
        from app.languages.common_phrases import (
            COMMON_PHRASES,
            phrasebook_audio_filename,
        )
        from app.languages.variants import REGISTER_CHOICES

        codes = (
            [language_code]
            if language_code
            else sorted(COMMON_PHRASES.keys())
        )
        audio_dir = current_app.config["AUDIO_DIR"]

        def exists(path):
            try:
                return os.path.getsize(path) > 0
            except OSError:
                return False

        candidates = []
        for code in codes:
            entries = COMMON_PHRASES.get(code, [])
            default_register = (
                REGISTER_CHOICES.get(code, [("", "")])[0][0]
            )
            for entry in entries:
                forms = entry["forms"]
                if default_only:
                    selected = forms.get(default_register)
                    form_values = [selected] if selected else []
                else:
                    form_values = list(forms.values())
                for form in form_values:
                    text = form["text"]
                    if "…" in text or "..." in text:
                        # Placeholder rows are for the learner to complete.
                        continue
                    filename = phrasebook_audio_filename(code, text)
                    path = os.path.join(audio_dir, filename)
                    if not force and exists(path):
                        continue
                    candidates.append((code, entry["label"], text, filename))

        if limit and limit > 0:
            candidates = candidates[:limit]

        if not candidates:
            click.echo("No phrasebook audio needs generation.")
            return

        if dry_run:
            click.echo(
                f"Dry run: would generate {len(candidates)} clip(s)."
            )
            for code, label, text, filename in candidates:
                click.echo(f"  {code}: {label} — {text} → {filename}")
            return

        voice = voice or current_app.config.get("TTS_VOICE_1", "onyx")
        batch = AudioBatch(current_app.config["MEDIA_TMP_DIR"])
        generated = 0
        try:
            for code, label, text, filename in candidates:
                staged = batch.path(filename)
                generate_audio(
                    text, staged, voice=voice, language_code=code
                )
                batch.commit_to(audio_dir, [(staged, filename)])
                generated += 1
                click.echo(f"  {code}: {label} → {filename}")
        except Exception as error:
            current_app.logger.exception(
                "Phrasebook audio generation failed"
            )
            raise click.ClickException(
                f"Phrasebook audio failed after {generated} clip(s): {error}"
            ) from error
        finally:
            batch.cleanup()

        click.echo(f"Generated {generated} phrasebook clip(s).")
