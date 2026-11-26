from __future__ import annotations

import pytest

from md2short.korean_numbers import native_counter, sino
from md2short.tts_text import prepare_tts_text


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("식사 30분 전에", "식사 삼십 분 전에"),
        ("뱃살 로그아웃 2편, 물과", "뱃살 로그아웃 이 편, 물과"),
        ("1잔", "한 잔"),
        ("30개", "서른 개"),
        ("20개", "스무 개"),
        ("100개", "백 개"),
        ("5kg 감량", "오 킬로그램 감량"),
        ("체지방 10%", "체지방 십 퍼센트"),
        ("5가지 습관", "다섯 가지 습관"),
        ("하루 2시간", "하루 두 시간"),
        ("1,000원", "천 원"),
    ],
)
def test_number_unit_readings(raw, expected):  # AC-4
    assert prepare_tts_text(raw) == expected


def test_exclamations_flattened_question_kept():  # AC-4
    assert prepare_tts_text("첫째! 물 마시기!! 정말요?") == "첫째. 물 마시기. 정말요?"


def test_middle_dot_becomes_comma():
    assert prepare_tts_text("사과·방울토마토") == "사과, 방울토마토"


def test_caption_text_is_not_touched_by_parser():  # AC-4: display caption stays original
    from pathlib import Path

    from md2short.storyboard import parse_file

    root = Path(__file__).resolve().parent.parent
    doc = parse_file(root / "sample.md", root / "emoticon")
    assert "30분" in doc.cuts[1].caption
    assert prepare_tts_text(doc.cuts[1].narration).startswith("식사 삼십 분 전에 물 한 잔.")


@pytest.mark.parametrize(
    ("n", "expected"),
    [(0, "영"), (1, "일"), (10, "십"), (11, "십일"), (30, "삼십"), (105, "백오"), (1000, "천"), (10000, "만"), (25000, "이만오천")],
)
def test_sino(n, expected):
    assert sino(n) == expected


@pytest.mark.parametrize(("n", "expected"), [(1, "한"), (2, "두"), (3, "세"), (4, "네"), (21, "스물한"), (99, "아흔아홉")])
def test_native_counter(n, expected):
    assert native_counter(n) == expected
