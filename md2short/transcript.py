"""ElevenLabs Scribe adapter: audio -> word-level timestamps (words.json, ms ints)."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import httpx

from md2short._retry import post_with_retry
from md2short.errors import TranscriptError
from md2short.schema import STT_LANGUAGE, STT_MODEL_ID, Word, WordsDoc
from md2short.voice import ELEVENLABS_BASE_URL


@dataclass(frozen=True)
class TranscriptResult:
    words: WordsDoc
    raw: dict[str, Any]


def transcribe(client: httpx.Client, *, api_key: str, audio_path: Path) -> TranscriptResult:
    url = f"{ELEVENLABS_BASE_URL}/v1/speech-to-text"
    with audio_path.open("rb") as handle:
        response = post_with_retry(
            client,
            url,
            headers={"xi-api-key": api_key},
            data={
                "model_id": STT_MODEL_ID,
                "language_code": STT_LANGUAGE,
                "timestamps_granularity": "word",
                "tag_audio_events": "false",
            },
            files={"file": (audio_path.name, handle.read(), "audio/mpeg")},
        )
    raw = response.json()
    return TranscriptResult(words=normalize_words(raw), raw=raw)


def normalize_words(raw: dict[str, Any]) -> WordsDoc:
    """Keep `type == word` entries, convert seconds to rounded ms, enforce monotonic order."""
    entries = raw.get("words")
    if not isinstance(entries, list):
        raise TranscriptError("Scribe 응답에 words 배열이 없습니다.")
    words: list[Word] = []
    for entry in entries:
        if entry.get("type", "word") != "word":
            continue
        text = str(entry.get("text", "")).strip()
        if not text:
            continue
        start_ms = int(round(float(entry["start"]) * 1000))
        end_ms = int(round(float(entry["end"]) * 1000))
        if end_ms < start_ms:
            raise TranscriptError(f"단어 '{text}' 의 end({end_ms}) < start({start_ms})")
        if words and start_ms < words[-1].start_ms:
            raise TranscriptError(f"단어 '{text}' 의 start 가 이전 단어보다 앞섭니다.")
        words.append(Word(text=text, start_ms=start_ms, end_ms=end_ms))
    if not words:
        raise TranscriptError("Scribe 응답에서 단어를 하나도 얻지 못했습니다.")
    return WordsDoc(words=words)
