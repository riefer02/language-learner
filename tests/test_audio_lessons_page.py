"""The local audio lesson library shares a language and navigation with Kiku."""

from pathlib import Path

from app.languages.seed import seed_amharic
from app.learning import cli
from app.learning.audio_catalog import publish_track


def test_portal_export_plays_and_downloads_the_rendered_track(client, app, runner, tmp_path, monkeypatch):
    client.get("/ko/learn/")
    recipe = tmp_path / "cafe.json"
    recipe.write_text(
        '{"title":"Order at a café","language":"ko","phrases":{},'
        '"curriculum":{"sequence":2,"level":"Beginner","topic":"Food and drink","goal":"Order tea."},'
        '"chapters":[{"title":"Listen","steps":[{"say":"Listen."}]}]}',
        encoding="utf-8",
    )
    source = tmp_path / "personal.mp3"

    def render(title, chapters, output, *, extra_response_seconds, **_options):
        assert title == "Order at a café"
        assert chapters[0][0] == "Listen"
        output.write_bytes(b"extra time" if extra_response_seconds else b"recorded audio")
        return [(0, "Listen"), (15.25 + extra_response_seconds, "Take a turn")], 45 + extra_response_seconds, []

    monkeypatch.setattr(cli, "render_lesson", render)
    result = runner.invoke(args=[
        "generate-lesson-audio", str(recipe), str(source), "--portal", "cafe-order",
    ])
    assert result.exit_code == 0, result.output
    assert source.read_bytes() == b"recorded audio"
    slower = runner.invoke(args=[
        "generate-lesson-audio", str(recipe), str(tmp_path / "more-time.mp3"),
        "--portal", "cafe-order", "--extra-response-seconds", "3",
    ])
    assert slower.exit_code == 0, slower.output

    page = client.get("/ko/audio-lessons?lesson=cafe-order")
    assert page.status_code == 200
    assert "Order at a café" in page.get_data(as_text=True)
    assert b'data-start="15.25"' in page.data
    assert b"Lesson 2" in page.data and b"Order tea." in page.data
    assert b"+3 seconds per reply" in page.data
    assert b"Download MP3" in page.data
    assert b"Download WAV" not in page.data
    nav = page.get_data(as_text=True).split('href="/ko/audio-lessons"', 1)[1]
    assert 'aria-current="page"' in nav.split("</a>", 1)[0]

    stream = client.get("/ko/audio-lessons/cafe-order/mp3", headers={"Range": "bytes=0-7"})
    assert stream.status_code == 206
    assert stream.data == b"recorded"
    assert stream.content_type == "audio/mpeg"
    download = client.get("/ko/audio-lessons/cafe-order/mp3?download=1")
    assert download.data == source.read_bytes()
    assert download.headers["Content-Disposition"] == "attachment; filename=cafe-order.mp3"
    extended_page = client.get("/ko/audio-lessons?lesson=cafe-order&extra=3")
    assert b'data-start="18.25"' in extended_page.data
    assert client.get("/ko/audio-lessons/cafe-order/mp3?extra=3").data == b"extra time"
    assert client.get("/ko/audio-lessons/cafe-order/mp3?extra=31").status_code == 404
    assert b"Order at a caf" in client.get("/ko/learn/progress").data

    with app.app_context():
        seed_amharic()
    assert client.get("/am/audio-lessons/cafe-order/mp3").status_code == 404
    assert client.get("/ko/audio-lessons/cafe-order/json").status_code == 404
    assert client.get("/ko/audio-lessons?lesson=missing").status_code == 404
    commands = client.get("/api/command-index?lang=am").get_json()["commands"]
    assert any(row["url"] == "/am/audio-lessons" for row in commands)


def test_wav_only_lesson_can_play_and_missing_recordings_are_hidden(client, app, tmp_path):
    client.get("/ko/learn/")
    with app.app_context():
        seed_amharic()
    page = client.get("/am/audio-lessons")
    assert page.status_code == 200
    assert b"No audio lessons yet" in page.data

    recording = tmp_path / "recording.wav"
    recording.write_bytes(b"amharic wav")
    directory = Path(app.config["LESSON_AUDIO_DIR"])
    publish_track(directory, "am", "greetings", recording, "Greet a friend", 20, [(0, "Rehearse")])
    page = client.get("/am/audio-lessons")
    assert b'src="/am/audio-lessons/greetings/wav"' in page.data
    assert b"Download WAV" in page.data

    (directory / "am" / "greetings.wav").write_bytes(b"unregistered replacement")
    assert b"No audio lessons yet" in client.get("/am/audio-lessons").data
    assert client.get("/am/audio-lessons/greetings/wav").status_code == 404


def test_curriculum_uses_lesson_sequence_across_exports(client, app, tmp_path):
    from app.languages.audio_lessons import Curriculum

    client.get("/ko/learn/")
    recording = tmp_path / "recording.mp3"
    recording.write_bytes(b"korean audio")
    for sequence, slug, title in [(2, "a-second", "Second lesson"), (1, "z-first", "First lesson")]:
        curriculum = Curriculum(sequence=sequence, level="Beginner", topic="Food", goal="Order a drink")
        publish_track(
            app.config["LESSON_AUDIO_DIR"], "ko", slug, recording, title, 20,
            [(0, "Rehearse")], curriculum=curriculum,
        )
    page = client.get("/ko/audio-lessons")
    assert page.data.index(b"First lesson") < page.data.index(b"Second lesson")
    assert b'src="/ko/audio-lessons/z-first/mp3"' in page.data
