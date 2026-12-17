"""Gemini WAV synthesis for authored lesson clips."""

import base64
import time
import wave
from io import BytesIO

import httpx
from flask import current_app

DEFAULT_GEMINI_LESSON_MODEL = "gemini-3.8-flash-tts"
INTERACTIONS_URL = "https://generativelanguage.googleapis.com/v1beta/interactions"
RETRY_DELAYS = (15, 35, 60)


def _retry_delay(response, fallback):
    try:
        return max(1, int(response.headers["Retry-After"]))
    except (KeyError, ValueError):
        return fallback


def generate_lesson_wav(text, path, *, voice, model, style):
    key = current_app.config.get("GEMINI_API_KEY")
    if not key:
        raise ValueError("GEMINI_API_KEY is required to synthesize uncached Gemini lesson audio")

    content = {"type": "text", "text": text}
    if style:
        content["annotations"] = [{"type": "speech_metadata", "style": style}]
    request = {
        "model": model,
        "store": False,
        "input": [{"type": "user_input", "content": [content]}],
        "response_format": {"type": "audio", "mime_type": "audio/wav"},
        "generation_config": {"speech_config": [{"voice": voice}]},
    }
    for attempt, fallback in enumerate((*RETRY_DELAYS, None)):
        try:
            response = httpx.post(
                INTERACTIONS_URL,
                headers={"x-goog-api-key": key},
                json=request,
                timeout=45,
            )
        except httpx.HTTPError as error:
            raise ValueError("Gemini lesson audio could not reach the speech API") from error
        if response.is_success:
            break
        if fallback is None or response.status_code not in {429, 500, 502, 503, 504}:
            raise ValueError(f"Gemini lesson voice {voice} failed (HTTP {response.status_code})")
        delay = _retry_delay(response, fallback)
        if delay > RETRY_DELAYS[-1]:
            raise ValueError(
                f"Gemini lesson voice {voice} failed (HTTP {response.status_code}). "
                f"The provider requested a wait of {delay} seconds. "
                "Completed clips are cached for the next render."
            )
        current_app.logger.warning(
            "Retrying Gemini lesson voice %s in %s seconds (attempt %s)",
            voice, delay, attempt + 2,
        )
        time.sleep(delay)

    try:
        result = response.json()
        if result.get("status") not in (None, "completed"):
            raise ValueError("Incomplete speech response")
        parts = [
            part["data"]
            for step in result.get("steps", []) if step.get("type") == "model_output"
            for part in step.get("content", []) if part.get("type") == "audio"
        ]
        if len(parts) != 1:
            raise ValueError("Expected one WAV clip")
        wav = base64.b64decode(parts[0], validate=True)
        with wave.open(BytesIO(wav), "rb") as reader:
            if reader.getnchannels() != 1 or reader.getsampwidth() != 2:
                raise ValueError("Expected mono 16-bit PCM")
            frames = reader.getnframes()
            if frames == 0 or len(reader.readframes(frames)) != 2 * frames:
                raise ValueError("Incomplete WAV frames")
    except (AttributeError, EOFError, KeyError, TypeError, ValueError, wave.Error) as error:
        raise ValueError(f"Gemini lesson voice {voice} returned an invalid WAV clip") from error
    path.write_bytes(wav)
