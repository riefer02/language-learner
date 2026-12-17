"""Audio lesson timing, offline re-exports, and script validation."""

import json
import math
import shutil
import struct
import wave

import pytest

from app.services import lesson_audio


def _write_recording(path, seconds, padding=0, amplitude=8000):
    rate = lesson_audio.SAMPLE_RATE
    frames = b"".join(
        struct.pack("<h", round(amplitude * math.sin(2 * math.pi * 440 * i / rate)))
        for i in range(round(seconds * rate))
    )
    edges = bytes(round(padding * rate) * 2)
    with wave.open(str(path), "wb") as recording:
        recording.setparams((1, 2, rate, 0, "NONE", "not compressed"))
        recording.writeframes(edges + frames + edges)


def _write_script(path):
    script = {
        "title": "Amharic greetings",
        "language": "am",
        "phrases": {"thanks": {"text": "አመሰግናለሁ", "voice": "partner"}},
        "chapters": [
            {
                "title": "Practice",
                "steps": [
                    {"say": "Say thank you.", "audio": "guide.wav"},
                    {"pause": 4},
                    {"model": "thanks"},
                    {"model": "thanks"},
                ],
            },
            {"title": "Review", "steps": [{"model": "thanks"}]},
        ],
    }
    path.write_text(json.dumps(script), encoding="utf-8")


def test_lesson_audio_reports_unavailable_clips_without_writing(runner, tmp_path):
    script = tmp_path / "lesson.json"
    _write_script(script)
    output = tmp_path / "output" / "lesson.wav"
    args = ["generate-lesson-audio", str(script), str(output), "--dry-run"]

    invalid = runner.invoke(args=args)
    assert invalid.exit_code != 0
    assert "Missing recording" in invalid.output

    (tmp_path / "guide.wav").touch()
    valid = runner.invoke(args=args)
    assert valid.exit_code == 0
    assert "2 unique clips" in valid.output
    assert "Speech synthesis needed for 1 of those clips" in valid.output
    assert not output.parent.exists()


@pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="requires FFmpeg")
def test_lesson_audio_keeps_pauses_and_reuses_clips(app, runner, monkeypatch, tmp_path):
    script = tmp_path / "lesson.json"
    guide = tmp_path / "guide.wav"
    output = tmp_path / "lesson.wav"
    _write_script(script)
    rate = lesson_audio.SAMPLE_RATE
    voice_frames = round(0.6 * rate)
    _write_recording(guide, 0.6)
    requests = []

    def synthesize(text, path, *, voice, language_code, require_exact):
        assert require_exact
        requests.append((text, voice, language_code))
        shutil.copyfile(guide, path)

    monkeypatch.setattr(lesson_audio, "generate_audio", synthesize)
    args = ["generate-lesson-audio", str(script), str(output)]
    output.write_bytes(b"previous export")
    missing = runner.invoke(args=[*args, "--offline"])
    assert missing.exit_code != 0
    assert output.read_bytes() == b"previous export"
    assert requests == []

    wav = runner.invoke(args=args)
    assert wav.exit_code == 0, wav.output
    assert "00:07 Review" in wav.output
    with wave.open(str(output), "rb") as track:
        assert (track.getframerate(), track.getnchannels()) == (rate, 1)
        track.setpos(voice_frames)
        assert track.readframes(4 * rate) == bytes(4 * rate * 2)
        assert any(track.readframes(voice_frames))
        assert track.getnframes() == round(7.75 * rate)

    mp3_path = output.with_suffix(".mp3")
    mp3 = runner.invoke(args=[*args[:2], str(mp3_path), "--offline"])
    assert mp3.exit_code == 0, mp3.output
    assert mp3_path.stat().st_size > 0
    assert requests == [("አመሰግናለሁ", app.config["TTS_VOICE_2"], "am")]

    previous = mp3_path.read_bytes()
    cached = next((tmp_path / ".lesson-clips").glob("*.mp3"))
    cached.write_bytes(b"damaged audio")
    offline = runner.invoke(args=[*args[:2], str(mp3_path), "--offline"])
    assert offline.exit_code != 0
    assert "Invalid cached clip" in offline.output
    assert mp3_path.read_bytes() == previous

    recovered = runner.invoke(args=args)
    assert recovered.exit_code == 0, recovered.output
    assert len(requests) == 2
    assert cached.read_bytes() == guide.read_bytes()


@pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="requires FFmpeg")
def test_response_windows_follow_the_cue_and_scale_with_the_reply(tmp_path):
    script = tmp_path / "lesson.json"
    _write_recording(tmp_path / "short.wav", 0.6, padding=1)
    _write_recording(tmp_path / "long.wav", 2.2, padding=1)
    script.write_text(json.dumps({
        "title": "Timing",
        "language": "am",
        "phrases": {
            "short": {"text": "ሰላም", "audio": "short.wav"},
            "long": {"text": "አመሰግናለሁ", "audio": "long.wav"},
        },
        "chapters": [{
            "title": "Practice",
            "steps": [
                {"model": "short"},
                {"respond": ["short"], "mode": "repeat"},
                {"respond": ["short", "long"], "mode": "recall", "reveal": False, "extra_seconds": 1},
            ],
        }],
    }), encoding="utf-8")
    lesson, chapters = lesson_audio.load_lesson(
        script, guide_voice="guide", lead_voice="lead", partner_voice="partner",
    )
    output = tmp_path / "lesson.wav"
    _, duration, responses = lesson_audio.render_lesson(
        lesson.title, chapters, output, model="test", offline=True,
    )
    rate = lesson_audio.SAMPLE_RATE
    first, second = responses
    assert first[0] == pytest.approx(1.22, abs=0.04)
    assert first[1] - first[0] == pytest.approx(3)
    assert second[1] - second[0] == pytest.approx(8.5)
    assert second[1] == duration
    with wave.open(str(output), "rb") as track:
        for start, end, mode in responses:
            cue_frames = round(rate * lesson_audio.CUE_SECONDS)
            track.setpos(round(start * rate) - cue_frames)
            assert any(track.readframes(cue_frames)), mode
            silence_frames = round((end - start) * rate)
            assert track.readframes(silence_frames) == bytes(silence_frames * 2)
        assert track.tell() == track.getnframes()

    _, longer, alternate_responses = lesson_audio.render_lesson(
        lesson.title, chapters, tmp_path / "extra.wav", model="test",
        offline=True, extra_response_seconds=3,
    )
    assert longer == pytest.approx(duration + 6)
    for (start, end, _), (long_start, long_end, _) in zip(responses, alternate_responses, strict=True):
        assert long_end - long_start == pytest.approx(end - start + 3)


@pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="requires FFmpeg")
def test_voice_cast_uses_fixed_character_gain_and_preserves_line_dynamics(tmp_path):
    _write_recording(tmp_path / "first.wav", 0.6, amplitude=12000)
    _write_recording(tmp_path / "second.wav", 0.6, amplitude=6000)
    _write_recording(tmp_path / "other.wav", 0.6, amplitude=30000)
    script = tmp_path / "cast.json"
    script.write_text(json.dumps({
        "title": "Two friends",
        "language": "am",
        "cast": {"first-friend": "speaker-one", "second-friend": "speaker-two"},
        "phrases": {
            "hello": {"text": "ሰላም", "voice": "first-friend", "audio": "first.wav"},
            "fine": {"text": "ደህና ነኝ", "voice": "first-friend", "audio": "second.wav"},
            "thanks": {"text": "አመሰግናለሁ", "voice": "second-friend", "audio": "other.wav"},
        },
        "chapters": [{
            "title": "Dialogue",
            "steps": [{"model": "hello"}, {"model": "fine"}, {"model": "thanks"}],
        }],
    }), encoding="utf-8")
    lesson, chapters = lesson_audio.load_lesson(
        script, guide_voice="guide", lead_voice="lead", partner_voice="partner",
    )
    assert [line.voice for line in chapters[0][1]] == ["speaker-one", "speaker-one", "speaker-two"]
    output = tmp_path / "cast.wav"
    lesson_audio.render_lesson(lesson.title, chapters, output, model="test", offline=True)
    rate = lesson_audio.SAMPLE_RATE
    peaks = []
    with wave.open(str(output), "rb") as track:
        for start in (0.2, 1.15, 2.10):
            track.setpos(round(start * rate))
            peaks.append(max(abs(value) for (value,) in struct.iter_unpack(
                "<h", track.readframes(round(0.25 * rate)),
            )))
    assert peaks[0] / peaks[1] == pytest.approx(2, abs=0.03)
    assert max(peaks) < 32768 * 10 ** (-3 / 20)
    assert peaks[2] < peaks[0] * 2
