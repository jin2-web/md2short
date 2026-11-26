"""Korean number readings: Sino-Korean (한자어) and native (고유어) numerals."""

from __future__ import annotations

_SINO_DIGITS = ["", "일", "이", "삼", "사", "오", "육", "칠", "팔", "구"]
_SINO_SMALL_UNITS = ["", "십", "백", "천"]
_SINO_BIG_UNITS = ["", "만", "억", "조"]

_NATIVE_ONES = ["", "하나", "둘", "셋", "넷", "다섯", "여섯", "일곱", "여덟", "아홉"]
_NATIVE_TENS = ["", "열", "스물", "서른", "마흔", "쉰", "예순", "일흔", "여든", "아흔"]
_COUNTER_FORMS = {"하나": "한", "둘": "두", "셋": "세", "넷": "네", "스물": "스무"}


def sino(n: int) -> str:
    """Read a non-negative integer in Sino-Korean, e.g. 30 -> 삼십, 2 -> 이, 10000 -> 만."""
    if n < 0:
        return "마이너스 " + sino(-n)
    if n == 0:
        return "영"
    parts: list[str] = []
    group_index = 0
    while n > 0:
        group = n % 10000
        if group:
            text = _read_group(group)
            if group == 1 and group_index == 1:
                text = ""  # 10000 -> 만, not 일만
            parts.append(text + _SINO_BIG_UNITS[group_index])
        n //= 10000
        group_index += 1
    return "".join(reversed(parts))


def _read_group(group: int) -> str:
    out = []
    for position in range(3, -1, -1):
        digit = (group // (10**position)) % 10
        if digit == 0:
            continue
        if digit == 1 and position > 0:
            out.append(_SINO_SMALL_UNITS[position])
        else:
            out.append(_SINO_DIGITS[digit] + _SINO_SMALL_UNITS[position])
    return "".join(out)


def native_counter(n: int) -> str:
    """Native Korean counter form for 1..99 (e.g. 1 -> 한, 20 -> 스무, 30 -> 서른). Falls back to sino."""
    if not 1 <= n <= 99:
        return sino(n)
    tens, ones = divmod(n, 10)
    if ones == 0:
        word = _NATIVE_TENS[tens]
        return _COUNTER_FORMS.get(word, word)
    ones_word = _NATIVE_ONES[ones]
    return _NATIVE_TENS[tens] + _COUNTER_FORMS.get(ones_word, ones_word)
