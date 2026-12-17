"""Gemini lesson synthesis keeps the selected voice and writes complete WAVs."""

import base64
import wave
from io import BytesIO

import httpx
import pytest

from app.services import lesson_gemini


def _wav_bytes():
    buffer = BytesIO()
    with wave.open(buffer, "wb") as audio:
        audio.setparams((1, 2, 24000, 0, "NONE", "not compressed"))
        audio.writeframes(bytes(4800))
    return buffer.getvalue()


def _response(wav):
    return httpx.Response(200, json={
        "status": "completed",
        "steps": [{
            "type": "model_output",
            "content": [{"type": "audio", "data": base64.b64encode(wav).decode("ascii")}],
        }],
    })


def test_gemini_lesson_retries_without_changing_the_cast(app, monkeypatch, tmp_path):
    requests = []
    waits = []
    wav = _wav_bytes()
    responses = iter([httpx.Response(429, headers={"Retry-After": "2"}), _response(wav)])

    def post(url, **arguments):
        requests.append((url, arguments))
        return next(responses)

    monkeypatch.setattr(lesson_gemini.httpx, "post", post)
    monkeypatch.setattr(lesson_gemini.time, "sleep", waits.append)
    app.config["GEMINI_API_KEY"] = "test-key"
    destination = tmp_path / "greeting.wav"
    with app.app_context():
        lesson_gemini.generate_lesson_wav(
            "ሰላም።", destination, voice="am-et-assistant-1",
            model=lesson_gemini.DEFAULT_GEMINI_LESSON_MODEL, style="Casual and dry",
        )

    assert waits == [2]
    assert requests[0] == requests[1]
    url, arguments = requests[0]
    assert url == lesson_gemini.INTERACTIONS_URL
    assert arguments["headers"] == {"x-goog-api-key": "test-key"}
    body = arguments["json"]
    assert body["store"] is False
    assert body["response_format"] == {"type": "audio", "mime_type": "audio/wav"}
    assert body["generation_config"]["speech_config"] == [{"voice": "am-et-assistant-1"}]
    assert body["input"][0]["content"] == [{
        "type": "text", "text": "ሰላም።",
        "annotations": [{"type": "speech_metadata", "style": "Casual and dry"}],
    }]
    assert destination.read_bytes() == wav


def test_gemini_lesson_rejects_truncated_wav(app, monkeypatch, tmp_path):
    monkeypatch.setattr(lesson_gemini.httpx, "post", lambda *args, **kwargs: _response(_wav_bytes()[:-2]))
    app.config["GEMINI_API_KEY"] = "test-key"
    destination = tmp_path / "truncated.wav"
    with app.app_context(), pytest.raises(ValueError, match="invalid WAV"):
        lesson_gemini.generate_lesson_wav(
            "Hello.", destination, voice="Aoede",
            model=lesson_gemini.DEFAULT_GEMINI_LESSON_MODEL, style=None,
        )
    assert not destination.exists()


def test_gemini_lesson_reports_a_long_quota_wait(app, monkeypatch, tmp_path):
    waits = []
    response = httpx.Response(429, headers={"Retry-After": "3600"})
    monkeypatch.setattr(lesson_gemini.httpx, "post", lambda *args, **kwargs: response)
    monkeypatch.setattr(lesson_gemini.time, "sleep", waits.append)
    app.config["GEMINI_API_KEY"] = "test-key"
    with app.app_context(), pytest.raises(ValueError, match="wait of 3600 seconds"):
        lesson_gemini.generate_lesson_wav(
            "Hello.", tmp_path / "hello.wav", voice="Aoede",
            model=lesson_gemini.DEFAULT_GEMINI_LESSON_MODEL, style=None,
        )
    assert waits == []
