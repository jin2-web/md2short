from __future__ import annotations

import pytest

from md2short.align import align_cuts, normalize
from md2short.errors import AlignmentError
from md2short.transcript import normalize_words
from tests.conftest import SAMPLE_TTS_TEXTS, scribe_raw_from_texts

CAPTIONS = [f"자막{i}" for i in range(1, 6)]
IMAGES = [f"img{i}.png" for i in range(1, 6)]


def _first_word_starts(raw: dict) -> list[int]:
    """Expected cut starts: the first word of each TTS text in the synthetic fixture."""
    words = normalize_words(raw).words
    starts, idx = [], 0
    for text in SAMPLE_TTS_TEXTS:
        starts.append(words[idx].start_ms)
        idx += len(text.split())
    return starts


def _assert_contiguous(spans, last_end):  # AC-7 shape
    assert [s.index for s in spans] == [1, 2, 3, 4, 5]
    assert spans[0].start_ms == 0
    for prev, cur in zip(spans, spans[1:]):
        assert prev.end_ms == cur.start_ms
        assert cur.start_ms > prev.start_ms
    assert spans[-1].end_ms == last_end


def test_exact_transcript():  # AC-7
    raw = scribe_raw_from_texts(SAMPLE_TTS_TEXTS)
    words = normalize_words(raw).words
    spans = align_cuts(words, SAMPLE_TTS_TEXTS, CAPTIONS, IMAGES)
    _assert_contiguous(spans, words[-1].end_ms)
    assert [s.start_ms for s in spans][1:] == _first_word_starts(raw)[1:]
    assert spans[2].caption == "자막3" and spans[2].image == "img3.png"


@pytest.mark.parametrize(
    "replacements",
    [
        {"이": "2편,", "편,": ""},  # "이 편," transcribed as digits
        {"삼십": "30분", "분": ""},
        {"한": "1잔.", "잔.": ""},  # native counter vs Sino reading -> replace block
        {"로그아웃": "log out"},
        {"시작합니다.": "시작합니다", "줄어듭니다.": "줄어듭니다!"},
    ],
)
def test_scribe_deviations_keep_boundaries(replacements):  # AC-7
    raw = scribe_raw_from_texts(SAMPLE_TTS_TEXTS, replacements=replacements)
    raw["words"] = [w for w in raw["words"] if w["text"] != ""]
    words = normalize_words(raw).words
    spans = align_cuts(words, SAMPLE_TTS_TEXTS, CAPTIONS, IMAGES)
    _assert_contiguous(spans, words[-1].end_ms)
    assert [s.start_ms for s in spans][1:] == _first_word_starts(scribe_raw_from_texts(SAMPLE_TTS_TEXTS))[1:]


def test_boundary_inside_merged_word_snaps_to_nearest_word_start():
    texts = ["가나다 라마.", "바사 아자."]
    raw = scribe_raw_from_texts(["가나다 라마바사", "아자."])  # Scribe merged across the boundary
    words = normalize_words(raw).words
    spans = align_cuts(words, texts, ["a", "b"], ["x", "y"])
    assert spans[1].start_ms == words[2].start_ms  # tie between word starts -> later word


def test_boundary_inside_replace_block_snaps_after_block():
    texts = ["가나다라마바사아자차 라마.", "바사 하하호호후후히히 아자."]
    # Scribe garbles the boundary region ("라마 바사" -> "로모 보소").
    raw = scribe_raw_from_texts(["가나다라마바사아자차 로모", "보소 하하호호후후히히 아자."])
    words = normalize_words(raw).words
    spans = align_cuts(words, texts, ["a", "b"], ["x", "y"])
    assert spans[1].start_ms == words[3].start_ms  # first word after the replace block


def test_unrelated_transcript_fails():
    raw = scribe_raw_from_texts(["완전히 다른 내용의 전사 결과입니다 정말로"])
    words = normalize_words(raw).words
    with pytest.raises(AlignmentError):
        align_cuts(words, SAMPLE_TTS_TEXTS, CAPTIONS, IMAGES)


def test_normalize_digits_and_symbols():
    assert normalize("뱃살 2편, Log-Out!") == "뱃살이편logout"
