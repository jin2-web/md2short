from __future__ import annotations

import json
from pathlib import Path

from md2short.assets import AUTO_EXCLUDE, LOGO_IMAGE, select_images
from md2short.plan import build_props, props_to_json
from md2short.schema import Cut, CutSpan, RenderProps
from md2short.storyboard import parse_file

ROOT = Path(__file__).resolve().parent.parent
EMOTICON = ROOT / "emoticon"
FIXTURES = Path(__file__).resolve().parent / "fixtures"


def test_sample_images_are_deterministic():  # AC-8
    doc = parse_file(ROOT / "sample.md", EMOTICON)
    first = select_images(doc.cuts, EMOTICON)
    second = select_images(doc.cuts, EMOTICON)
    assert first == second
    assert first == [
        "02-다이아트성공기.png",
        "03-건강한 식단 시작.png",
        "02-유혹을 이겨내기.png",
        "02-유혹을 이겨내기.png",
        "02-다이아트성공기.png",
    ]
    assert not set(first) & AUTO_EXCLUDE


def test_no_keyword_falls_back_to_logo():  # AC-8
    cut = Cut(index=1, narration="아무 관련 없는 문장", caption="무관")
    assert select_images([cut], EMOTICON) == [LOGO_IMAGE]


def test_explicit_image_wins():
    cut = Cut(index=1, narration="간식 과자 야식", caption="x", image="10-자연 산책.png")
    assert select_images([cut], EMOTICON) == ["10-자연 산책.png"]


def _spans() -> list[CutSpan]:
    bounds = [(0, 5200), (5200, 11800), (11800, 18000), (18000, 25500), (25500, 31234)]
    return [
        CutSpan(index=i + 1, start_ms=s, end_ms=e, caption=f"자막 {i + 1}", image=f"이미지{i + 1}.png", match_ratio=1.0)
        for i, (s, e) in enumerate(bounds)
    ]


def build_sample_props() -> RenderProps:
    return build_props(job_id="sf_20261126_abcdef", title="뱃살 로그아웃 2편: 물과 간식 루틴", spans=_spans(), audio_ms=32100)


def test_props_frames_and_paths():  # AC-9
    props = build_sample_props()
    assert props.duration_in_frames == 963
    assert props.cuts[0].start_frame == 0
    assert props.cuts[0].caption_start_frame == 45  # after the opening
    assert props.cuts[1].start_frame == 156  # 5200 ms
    assert props.cuts[1].caption_start_frame == 156
    assert props.cuts[-1].end_frame == props.duration_in_frames  # tail silence covered
    for prev, cur in zip(props.cuts, props.cuts[1:]):
        assert prev.end_frame == cur.start_frame
    assert props.cuts[2].image_src == "jobs/sf_20261126_abcdef/cut_03.png"
    assert props.audio_src == "jobs/sf_20261126_abcdef/narration.mp3"
    assert all(src.isascii() for src in [props.audio_src, props.logo_src, *(c.image_src for c in props.cuts)])


def test_caption_start_clamped_for_short_first_cut():  # AC-9
    spans = _spans()
    spans[1] = spans[1].model_copy(update={"start_ms": 1000})
    props = build_props(job_id="j", title="t", spans=spans, audio_ms=32100)
    first = props.cuts[0]
    assert first.end_frame == 30
    assert first.caption_start_frame == first.end_frame - 1
    assert all(c.end_frame - c.caption_start_frame >= 1 for c in props.cuts)


def test_props_contract_fixture():  # AC-9: Python <-> Remotion contract (camelCase)
    data = json.loads(props_to_json(build_sample_props()))
    assert set(data) == {"title", "audioSrc", "logoSrc", "durationInFrames", "openingFrames", "cuts", "theme"}
    assert set(data["cuts"][0]) == {"index", "startFrame", "endFrame", "captionStartFrame", "caption", "imageSrc"}
    assert {"headerBg", "captionBg", "captionText", "fontFamily"} <= set(data["theme"])
    fixture = FIXTURES / "props_sample.json"
    if not fixture.exists():
        fixture.parent.mkdir(parents=True, exist_ok=True)
        fixture.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    assert json.loads(fixture.read_text(encoding="utf-8")) == data
