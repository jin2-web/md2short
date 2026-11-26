from __future__ import annotations

from pathlib import Path

import pytest

from md2short.errors import AssetNotFoundError, StoryboardError
from md2short.storyboard import parse_file, parse_markdown

ROOT = Path(__file__).resolve().parent.parent
EMOTICON = ROOT / "emoticon"


def test_sample_md_parses_five_cuts():  # AC-1
    doc = parse_file(ROOT / "sample.md", EMOTICON)
    assert doc.title == "뱃살 로그아웃 2편: 물과 간식 루틴"
    assert [c.index for c in doc.cuts] == [1, 2, 3, 4, 5]
    assert doc.cuts[1].narration == "식사 30분 전에 물 한 잔! 포만감은 올라가고 과식은 자연스럽게 줄어듭니다."
    assert doc.cuts[1].caption == "식사 30분 전 물 한 잔, 과식 컷!"
    assert doc.cuts[4].caption == "작은 습관이 뱃살 로그아웃을 만든다"
    assert all(c.image is None for c in doc.cuts)


def test_length_field_and_tables_are_ignored():  # AC-1
    text = "# T\n\n| a | b |\n|---|---|\n\n### 1컷\n- 길이: 99초\n- 나레이션: 말\n- 자막: 글\n"
    doc = parse_markdown(text, EMOTICON)
    assert doc.cuts[0].narration == "말"
    assert doc.cuts[0].caption == "글"


def test_no_cut_blocks_is_an_error():  # AC-2
    with pytest.raises(StoryboardError, match="컷"):
        parse_markdown("# 제목\n\n그냥 메모입니다.\n", EMOTICON)


@pytest.mark.parametrize("missing", ["나레이션", "자막"])
def test_missing_required_field(missing):  # AC-2
    fields = {"나레이션": "- 나레이션: 말", "자막": "- 자막: 글"}
    body = "\n".join(v for k, v in fields.items() if k != missing)
    with pytest.raises(StoryboardError) as info:
        parse_markdown(f"# T\n### 1컷\n{body}\n", EMOTICON)
    assert info.value.field == missing
    assert info.value.cut_index == 1


def test_missing_title_is_an_error():  # AC-2
    with pytest.raises(StoryboardError, match="제목"):
        parse_markdown("### 1컷\n- 나레이션: 말\n- 자막: 글\n", EMOTICON)


def test_explicit_image_is_used():  # AC-3
    doc = parse_markdown("# T\n### 1컷\n- 나레이션: 말\n- 자막: 글\n- 이미지: 03-건강한 식단 시작.png\n", EMOTICON)
    assert doc.cuts[0].image == "03-건강한 식단 시작.png"


def test_explicit_image_must_exist():  # AC-3
    with pytest.raises(AssetNotFoundError):
        parse_markdown("# T\n### 1컷\n- 나레이션: 말\n- 자막: 글\n- 이미지: nope.png\n", EMOTICON)


def test_duplicate_cut_numbers_rejected():  # AC-2
    text = "# T\n### 1컷\n- 나레이션: 가\n- 자막: 가\n### 1컷\n- 나레이션: 나\n- 자막: 나\n"
    with pytest.raises(StoryboardError, match="중복"):
        parse_markdown(text, EMOTICON)


def test_block_ends_at_next_heading():
    text = "# T\n### 1컷\n- 나레이션: 말\n- 자막: 글\n## 기타\n- 자막: 섞이면 안 됨\n"
    doc = parse_markdown(text, EMOTICON)
    assert doc.cuts[0].caption == "글"
