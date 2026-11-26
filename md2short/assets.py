"""Deterministic image selection per cut: explicit `- 이미지:` -> keyword match -> logo."""

from __future__ import annotations

from pathlib import Path

from md2short.schema import Cut

LOGO_IMAGE = "00-로고.png"

# Sheets / before-after imagery are never auto-selected (PRD §7); explicit use only.
AUTO_EXCLUDE = frozenset({LOGO_IMAGE, "01-다이아트성공기.png", "05-가벼운몸.png"})

KEYWORDS: dict[str, tuple[str, ...]] = {
    "02-다이아트성공기.png": ("다이어트", "습관", "성공", "뱃살", "로그아웃", "작심삼일", "시작합니다"),
    "02-유혹을 이겨내기.png": ("유혹", "간식", "과자", "야식", "달콤", "참기", "배고"),
    "03-건강한 식단 시작.png": ("식단", "식사", "물 한", "물과", "물을", "포만감", "과식", "사과", "토마토", "단백질"),
    "04-운동은 즐겁게.png": ("운동", "걷기", "스트레칭", "움직", "줄넘기", "달리기", "산책하"),
    "04-음식은 야채로.png": ("야채", "채소", "샐러드"),
    "06-취미 전체.png": ("취미",),
    "07-새로운 취미 시작.png": ("새로운 취미",),
    "08-독서의 시간.png": ("독서", "책"),
    "09-요리 시간.png": ("요리",),
    "10-자연 산책.png": ("자연", "산책"),
    "11-친구와 피크닉.png": ("친구", "피크닉"),
}


def select_image(cut: Cut, emoticon_dir: Path) -> str:
    """Return the emoticon filename for a cut. Same input -> same output."""
    if cut.image:
        return cut.image
    text = f"{cut.narration} {cut.caption}"
    best_name, best_score = LOGO_IMAGE, 0
    for name in sorted(KEYWORDS):
        if name in AUTO_EXCLUDE or not (emoticon_dir / name).is_file():
            continue
        score = sum(1 for keyword in KEYWORDS[name] if keyword in text)
        if score > best_score:
            best_name, best_score = name, score
    return best_name


def select_images(cuts: list[Cut], emoticon_dir: Path) -> list[str]:
    return [select_image(cut, emoticon_dir) for cut in cuts]
