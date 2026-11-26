"""Parse `### N컷` storyboard markdown (sample.md format) into a SourceDoc.

Recognized per-cut fields: 나레이션 (required, spoken), 자막 (required, shown),
이미지 (optional, file in the emoticon dir), 길이 (optional, ignored).
Tables, `---`, and other sections are ignored.
"""

from __future__ import annotations

import re
from pathlib import Path

from md2short.errors import AssetNotFoundError, StoryboardError
from md2short.schema import Cut, SourceDoc

_TITLE_RE = re.compile(r"^#\s+(?P<title>.+?)\s*$")
_CUT_RE = re.compile(r"^###\s*(?P<num>\d+)\s*컷\s*$")
_HEADING_RE = re.compile(r"^#{1,6}\s")
_RULE_RE = re.compile(r"^\s*-{3,}\s*$")
_FIELD_RE = re.compile(r"^\s*[-*]\s*(?P<key>[^:：]+?)\s*[:：]\s*(?P<value>.*?)\s*$")

_FIELD_ALIASES = {
    "나레이션": "narration",
    "내레이션": "narration",
    "자막": "caption",
    "이미지": "image",
    "길이": "length",
}


def parse_markdown(text: str, emoticon_dir: Path) -> SourceDoc:
    """Parse storyboard markdown. Raises StoryboardError / AssetNotFoundError."""
    lines = text.splitlines()
    title = _find_title(lines)
    blocks = _collect_cut_blocks(lines)
    if not blocks:
        raise StoryboardError("`### N컷` 블록이 하나도 없습니다. sample.md 형식의 컷 대본이 필요합니다.")

    numbers = [number for number, _ in blocks]
    if len(set(numbers)) != len(numbers):
        duplicates = sorted({n for n in numbers if numbers.count(n) > 1})
        raise StoryboardError(f"컷 번호가 중복됩니다: {', '.join(f'{n}컷' for n in duplicates)}")

    cuts: list[Cut] = []
    for number, fields in blocks:
        narration = fields.get("narration", "").strip()
        caption = fields.get("caption", "").strip()
        if not narration:
            raise StoryboardError(f"{number}컷에 `- 나레이션:` 값이 없습니다.", cut_index=number, field="나레이션")
        if not caption:
            raise StoryboardError(f"{number}컷에 `- 자막:` 값이 없습니다.", cut_index=number, field="자막")
        image = fields.get("image", "").strip() or None
        if image is not None and not (emoticon_dir / image).is_file():
            raise AssetNotFoundError(f"{number}컷의 이미지 파일을 찾을 수 없습니다: {emoticon_dir / image}")
        cuts.append(Cut(index=number, narration=narration, caption=caption, image=image))
    return SourceDoc(title=title, cuts=cuts)


def parse_file(path: Path, emoticon_dir: Path) -> SourceDoc:
    if not path.is_file():
        raise StoryboardError(f"입력 마크다운 파일이 없습니다: {path}")
    return parse_markdown(path.read_text(encoding="utf-8-sig"), emoticon_dir)


def _find_title(lines: list[str]) -> str:
    for line in lines:
        match = _TITLE_RE.match(line)
        if match:
            return match.group("title")
    raise StoryboardError("문서 제목(`# 제목`)이 없습니다.")


def _collect_cut_blocks(lines: list[str]) -> list[tuple[int, dict[str, str]]]:
    blocks: list[tuple[int, dict[str, str]]] = []
    current: dict[str, str] | None = None
    for line in lines:
        cut_match = _CUT_RE.match(line.strip())
        if cut_match:
            current = {}
            blocks.append((int(cut_match.group("num")), current))
            continue
        if current is None:
            continue
        if _HEADING_RE.match(line) or _RULE_RE.match(line):
            current = None
            continue
        field_match = _FIELD_RE.match(line)
        if field_match:
            key = _FIELD_ALIASES.get(field_match.group("key").strip())
            if key is not None:
                current[key] = field_match.group("value")
    return blocks
