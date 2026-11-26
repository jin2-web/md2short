"""Align cut narrations (TTS input) to Scribe words.json to find cut boundaries.

Rules (plan r3, Step 5):
- Normalize both sides: NFC, lowercase, Arabic digits -> Sino-Korean reading, keep only
  Hangul / latin letters.
- difflib.SequenceMatcher(autojunk=False) over the concatenated cut text vs word text.
- A cut boundary inside an `equal` block maps to the corresponding character; inside a
  non-equal block it snaps to the first character after the block. The boundary word is the
  word whose first character is nearest to that target character (ties -> later word).
- Cut 1 starts at 0 ms, cut k starts at its boundary word's start, ends at the next cut start;
  the last cut ends at the last word's end.
"""

from __future__ import annotations

import bisect
import re
import unicodedata
from difflib import SequenceMatcher

from md2short.errors import AlignmentError
from md2short.korean_numbers import sino
from md2short.schema import CutSpan, Word

MIN_TOTAL_RATIO = 0.8
MIN_CUT_RATIO = 0.6

_DIGITS_RE = re.compile(r"\d+")
_KEEP_RE = re.compile(r"[^가-힣a-z]")


def normalize(text: str) -> str:
    text = unicodedata.normalize("NFC", text).lower()
    text = _DIGITS_RE.sub(lambda m: sino(int(m.group())), text)
    return _KEEP_RE.sub("", text)


def align_cuts(
    words: list[Word],
    cut_texts: list[str],
    captions: list[str],
    images: list[str],
) -> list[CutSpan]:
    if not (len(cut_texts) == len(captions) == len(images)):
        raise AlignmentError("컷 텍스트·자막·이미지 개수가 일치하지 않습니다.")
    if not cut_texts:
        raise AlignmentError("정렬할 컷이 없습니다.")
    if not words:
        raise AlignmentError("words.json 이 비어 있습니다.")

    cut_norms = [normalize(t) for t in cut_texts]
    for i, norm in enumerate(cut_norms):
        if not norm:
            raise AlignmentError(f"{i + 1}번째 컷 나레이션에 정렬 가능한 글자가 없습니다.")
    a = "".join(cut_norms)
    cut_offsets = _cumulative_offsets(cut_norms)

    b_chars: list[str] = []
    word_starts: list[int] = []  # b index of each aligned word's first char
    word_ids: list[int] = []  # original index into `words`
    for wi, word in enumerate(words):
        norm = normalize(word.text)
        if not norm:
            continue
        word_starts.append(len(b_chars))
        word_ids.append(wi)
        b_chars.extend(norm)
    b = "".join(b_chars)
    if not b:
        raise AlignmentError("words.json 단어에서 정렬 가능한 글자를 얻지 못했습니다.")

    matcher = SequenceMatcher(None, a, b, autojunk=False)
    total_ratio = matcher.ratio()
    if total_ratio < MIN_TOTAL_RATIO:
        raise AlignmentError(f"나레이션과 전사 결과의 일치율이 낮습니다 ({total_ratio:.2f} < {MIN_TOTAL_RATIO}).")
    opcodes = matcher.get_opcodes()
    cut_ratios = _per_cut_ratios(matcher, cut_offsets, len(a))

    boundary_words: list[int] = [0]
    for k in range(1, len(cut_texts)):
        target = _map_boundary(opcodes, cut_offsets[k], len(b))
        boundary_words.append(_nearest_word(word_starts, target))

    for k in range(1, len(boundary_words)):
        if boundary_words[k] <= boundary_words[k - 1]:
            raise AlignmentError(f"{k + 1}컷 경계를 단조 증가로 정렬하지 못했습니다.")

    spans: list[CutSpan] = []
    for k in range(len(cut_texts)):
        if cut_ratios[k] < MIN_CUT_RATIO:
            raise AlignmentError(f"{k + 1}컷 일치율이 낮습니다 ({cut_ratios[k]:.2f} < {MIN_CUT_RATIO}).")
        start_ms = 0 if k == 0 else words[word_ids[boundary_words[k]]].start_ms
        if k + 1 < len(cut_texts):
            end_ms = words[word_ids[boundary_words[k + 1]]].start_ms
        else:
            end_ms = words[-1].end_ms
        if end_ms <= start_ms:
            raise AlignmentError(f"{k + 1}컷 길이가 0 이하입니다 ({start_ms}~{end_ms}ms).")
        spans.append(
            CutSpan(
                index=k + 1,
                start_ms=start_ms,
                end_ms=end_ms,
                caption=captions[k],
                image=images[k],
                match_ratio=round(cut_ratios[k], 4),
            )
        )
    return spans


def _cumulative_offsets(parts: list[str]) -> list[int]:
    offsets, total = [], 0
    for part in parts:
        offsets.append(total)
        total += len(part)
    return offsets


def _map_boundary(opcodes: list[tuple[str, int, int, int, int]], position: int, b_len: int) -> int:
    for tag, i1, i2, j1, j2 in opcodes:
        if i1 <= position < i2:
            if tag == "equal":
                return j1 + (position - i1)
            return min(j2, b_len - 1)
    raise AlignmentError(f"경계 위치 {position} 를 정렬 결과에서 찾지 못했습니다.")


def _nearest_word(word_starts: list[int], target: int) -> int:
    idx = bisect.bisect_left(word_starts, target)
    if idx == 0:
        return 0
    if idx >= len(word_starts):
        return len(word_starts) - 1
    before, after = word_starts[idx - 1], word_starts[idx]
    return idx if (after - target) <= (target - before) else idx - 1


def _per_cut_ratios(matcher: SequenceMatcher, cut_offsets: list[int], a_len: int) -> list[float]:
    bounds = [*cut_offsets, a_len]
    matched = [0] * len(cut_offsets)
    for block in matcher.get_matching_blocks():
        for offset in range(block.size):
            pos = block.a + offset
            k = bisect.bisect_right(cut_offsets, pos) - 1
            matched[k] += 1
    return [matched[k] / max(1, bounds[k + 1] - bounds[k]) for k in range(len(cut_offsets))]
