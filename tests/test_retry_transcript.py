from __future__ import annotations

from pathlib import Path

import httpx
import pytest
import respx

from md2short._retry import post_with_retry
from md2short.errors import ExternalAPIError, TranscriptError
from md2short.transcript import normalize_words, transcribe
from md2short.voice import synthesize
from tests.conftest import SAMPLE_TTS_TEXTS, scribe_raw_from_texts

URL = "https://api.elevenlabs.io/v1/text-to-speech/v1"


def _no_sleep(_s: float) -> None:
    pass


@respx.mock
def test_retries_then_succeeds():  # AC-6
    route = respx.post(URL).mock(
        side_effect=[httpx.Response(429), httpx.Response(503), httpx.Response(200, content=b"ok")]
    )
    with httpx.Client() as client:
        response = post_with_retry(client, URL, sleep=_no_sleep)
    assert response.content == b"ok"
    assert route.call_count == 3


@respx.mock
def test_gives_up_after_three_retries_with_body():  # AC-6
    route = respx.post(URL).mock(return_value=httpx.Response(500, text='{"detail":"boom"}'))
    sleeps: list[float] = []
    with httpx.Client() as client, pytest.raises(ExternalAPIError) as info:
        post_with_retry(client, URL, sleep=sleeps.append)
    assert route.call_count == 4
    assert sleeps == [0.5, 1.0, 2.0]
    assert info.value.status_code == 500
    assert "boom" in (info.value.response_body or "")


@respx.mock
def test_client_error_is_not_retried():
    route = respx.post(URL).mock(return_value=httpx.Response(401, text="bad key"))
    with httpx.Client() as client, pytest.raises(ExternalAPIError):
        post_with_retry(client, URL, sleep=_no_sleep)
    assert route.call_count == 1


@respx.mock
def test_timeout_is_retried():
    route = respx.post(URL).mock(side_effect=[httpx.ReadTimeout("slow"), httpx.Response(200, content=b"x")])
    with httpx.Client() as client:
        post_with_retry(client, URL, sleep=_no_sleep)
    assert route.call_count == 2


@respx.mock
def test_synthesize_sends_key_and_model():
    route = respx.post(URL).mock(return_value=httpx.Response(200, content=b"ID3", headers={"request-id": "r1"}))
    with httpx.Client() as client:
        result = synthesize(client, api_key="k", text="안녕", voice_id="v1")
    request = route.calls.last.request
    assert request.headers["xi-api-key"] == "k"
    assert b"eleven_multilingual_v2" in request.content
    assert result.audio == b"ID3"
    assert result.meta["request_id"] == "r1"


def test_normalize_words_ms_and_monotonic():  # AC-5
    raw = scribe_raw_from_texts(SAMPLE_TTS_TEXTS)
    doc = normalize_words(raw)
    assert all(isinstance(w.start_ms, int) and isinstance(w.end_ms, int) for w in doc.words)
    starts = [w.start_ms for w in doc.words]
    assert starts == sorted(starts)
    assert all(w.text.strip() for w in doc.words)  # spacing entries dropped
    assert doc.words[0].start_ms == 0 and doc.words[0].end_ms == 320


def test_normalize_rounds_seconds():
    doc = normalize_words({"words": [{"text": "a", "start": 0.1234, "end": 0.4567, "type": "word"}]})
    assert (doc.words[0].start_ms, doc.words[0].end_ms) == (123, 457)


def test_normalize_rejects_non_monotonic():
    raw = {"words": [{"text": "a", "start": 1.0, "end": 1.2}, {"text": "b", "start": 0.5, "end": 0.6}]}
    with pytest.raises(TranscriptError):
        normalize_words(raw)


@respx.mock
def test_transcribe_posts_scribe_params(tmp_path: Path):
    audio = tmp_path / "n.mp3"
    audio.write_bytes(b"ID3")
    route = respx.post("https://api.elevenlabs.io/v1/speech-to-text").mock(
        return_value=httpx.Response(200, json=scribe_raw_from_texts(["안녕 하세요"]))
    )
    with httpx.Client() as client:
        result = transcribe(client, api_key="k", audio_path=audio)
    body = route.calls.last.request.content
    assert b"scribe_v1" in body and b"kor" in body
    assert [w.text for w in result.words.words] == ["안녕", "하세요"]
