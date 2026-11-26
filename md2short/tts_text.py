"""TTS-only text preparation. Display captions are never modified here."""

from __future__ import annotations

import re

from md2short.korean_numbers import native_counter, sino

# Native-counter units read with 고유어 numerals for 1..99 (한 잔, 서른 개).
NATIVE_UNITS = ("가지", "시간", "마리", "번", "잔", "개", "시", "살", "명", "컵", "병", "끼", "달")
# Sino units read with 한자어 numerals (삼십 분, 이 편).
SINO_UNITS = ("분", "초", "편", "일", "년", "월", "원", "회", "층", "주", "단계", "위", "등", "세")
# Latin/symbol units spelled out, read with 한자어 numerals.
SPELLED_UNITS = {
    "kcal": "킬로칼로리",
    "kg": "킬로그램",
    "km": "킬로미터",
    "cm": "센티미터",
    "mm": "밀리미터",
    "ml": "밀리리터",
    "g": "그램",
    "l": "리터",
    "%": "퍼센트",
}

_UNIT_ALTERNATION = "|".join(
    re.escape(unit)
    for unit in sorted((*NATIVE_UNITS, *SINO_UNITS, *SPELLED_UNITS), key=len, reverse=True)
)
_NUMBER_UNIT_RE = re.compile(rf"(?P<num>\d[\d,]*)\s*(?P<unit>{_UNIT_ALTERNATION})(?![A-Za-z])", re.IGNORECASE)
_BARE_NUMBER_RE = re.compile(r"\d[\d,]*")
_EXCLAIM_RE = re.compile(r"[!！]+")
_DOTS_RE = re.compile(r"\.{2,}")
_MIDDLE_DOT_RE = re.compile(r"\s*[·ㆍ]\s*")
_SPACES_RE = re.compile(r"[ \t]+")


def prepare_tts_text(text: str) -> str:
    """Return the string sent to TTS: numbers read in Korean, exclamation pauses flattened."""
    result = _NUMBER_UNIT_RE.sub(_replace_number_unit, text)
    result = _BARE_NUMBER_RE.sub(lambda m: sino(int(m.group().replace(",", ""))), result)
    result = _MIDDLE_DOT_RE.sub(", ", result)
    result = _EXCLAIM_RE.sub(".", result)
    result = _DOTS_RE.sub(".", result)
    result = re.sub(r"\.\s*\?", "?", result)
    result = _SPACES_RE.sub(" ", result)
    return result.strip()


def prepare_cut_texts(narrations: list[str]) -> list[str]:
    return [prepare_tts_text(n) for n in narrations]


def _replace_number_unit(match: re.Match[str]) -> str:
    number = int(match.group("num").replace(",", ""))
    unit = match.group("unit")
    spelled = SPELLED_UNITS.get(unit.lower())
    if spelled is not None:
        return f"{sino(number)} {spelled}"
    if unit in NATIVE_UNITS:
        return f"{native_counter(number)} {unit}"
    return f"{sino(number)} {unit}"
