from __future__ import annotations

import shutil
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
FIXTURES = Path(__file__).resolve().parent / "fixtures"

SAMPLE_TTS_TEXTS = [
    "배고픈 게 아니라 목마른 거라고요? 뱃살 로그아웃 이 편, 물과 간식 루틴 시작합니다.",
    "식사 삼십 분 전에 물 한 잔. 포만감은 올라가고 과식은 자연스럽게 줄어듭니다.",
    "오후만 되면 당기는 달콤한 간식, 과자 대신 사과나 방울토마토로 바꿔보세요.",
    "야식 생각나는 밤에는 스마트폰 끄고 일찍 눕기. 잠만 잘 자도 식욕 호르몬이 안정돼요.",
    "거창한 작심삼일 대신 작은 습관 하나부터. 오늘도 뱃살 로그아웃 성공해 볼까요?",
]


def scribe_raw_from_texts(
    texts: list[str],
    *,
    replacements: dict[str, str] | None = None,
    word_ms: int = 320,
    gap_ms: int = 80,
    sentence_gap_ms: int = 400,
) -> dict:
    """Build a Scribe-like response (seconds, word/spacing entries) from TTS texts.

    `replacements` rewrites individual words the way Scribe might transcribe them
    (e.g. "편," -> "2편,").
    """
    replacements = replacements or {}
    entries: list[dict] = []
    t = 0
    for text in texts:
        tokens = text.split()
        for i, token in enumerate(tokens):
            token = replacements.get(token, token)
            entries.append({"text": token, "start": t / 1000, "end": (t + word_ms) / 1000, "type": "word"})
            t += word_ms
            if i < len(tokens) - 1:
                entries.append({"text": " ", "start": t / 1000, "end": (t + gap_ms) / 1000, "type": "spacing"})
                t += gap_ms
        t += sentence_gap_ms
    return {"language_code": "kor", "text": " ".join(texts), "words": entries}


@pytest.fixture
def project_copy(tmp_path: Path) -> Path:
    """A temporary project root holding sample.md and the emoticon assets."""
    root = tmp_path / "proj"
    root.mkdir()
    shutil.copyfile(ROOT / "sample.md", root / "sample.md")
    shutil.copytree(ROOT / "emoticon", root / "emoticon")
    return root
