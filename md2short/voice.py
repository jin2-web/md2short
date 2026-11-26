"""ElevenLabs text-to-speech adapter."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import httpx

from md2short._retry import post_with_retry
from md2short.schema import TTS_MODEL_ID

ELEVENLABS_BASE_URL = "https://api.elevenlabs.io"
TTS_OUTPUT_FORMAT = "mp3_44100_128"


@dataclass(frozen=True)
class TTSResult:
    audio: bytes
    meta: dict[str, Any]


def synthesize(
    client: httpx.Client,
    *,
    api_key: str,
    text: str,
    voice_id: str,
    speed: float = 1.0,
) -> TTSResult:
    url = f"{ELEVENLABS_BASE_URL}/v1/text-to-speech/{voice_id}"
    payload = {
        "text": text,
        "model_id": TTS_MODEL_ID,
        "voice_settings": {"stability": 0.5, "similarity_boost": 0.75, "speed": speed},
    }
    response = post_with_retry(
        client,
        url,
        params={"output_format": TTS_OUTPUT_FORMAT},
        headers={"xi-api-key": api_key, "accept": "audio/mpeg"},
        json=payload,
    )
    meta = {
        "status_code": response.status_code,
        "voice_id": voice_id,
        "model_id": TTS_MODEL_ID,
        "output_format": TTS_OUTPUT_FORMAT,
        "characters": len(text),
        "bytes": len(response.content),
        "request_id": response.headers.get("request-id"),
        "character_cost": response.headers.get("character-cost"),
        "content_type": response.headers.get("content-type"),
    }
    return TTSResult(audio=response.content, meta=meta)
