"""Build the Remotion props (edit/props.json) — the render contract SSOT.

All frame math happens here (AGENTS.md §3.1). Asset paths are relative to the Remotion
public dir and ASCII-only; render.py copies files to exactly these paths.
"""

from __future__ import annotations

from pathlib import PurePosixPath

from md2short.schema import CutSpan, PropsCut, RenderProps, Theme
from md2short.timeutil import ms_to_frames

OPENING_FRAMES = 45  # 1.5 s title opening


def staged_dir(job_id: str) -> PurePosixPath:
    return PurePosixPath("jobs") / job_id


def staged_image_name(index: int, source_name: str) -> str:
    suffix = PurePosixPath(source_name).suffix.lower() or ".png"
    return f"cut_{index:02d}{suffix}"


def build_props(
    *,
    job_id: str,
    title: str,
    spans: list[CutSpan],
    audio_ms: int,
    theme: Theme | None = None,
    opening_frames: int = OPENING_FRAMES,
) -> RenderProps:
    base = staged_dir(job_id)
    duration = ms_to_frames(audio_ms)
    if duration <= 0:
        raise ValueError("audio duration 이 0 이하입니다.")
    cuts: list[PropsCut] = []
    for position, span in enumerate(spans):
        start = 0 if position == 0 else ms_to_frames(span.start_ms)
        is_last = position == len(spans) - 1
        end = duration if is_last else ms_to_frames(spans[position + 1].start_ms)
        end = min(max(end, start + 1), duration)
        caption_start = min(max(start, opening_frames), end - 1)
        cuts.append(
            PropsCut(
                index=span.index,
                start_frame=start,
                end_frame=end,
                caption_start_frame=caption_start,
                caption=span.caption,
                image_src=str(base / staged_image_name(span.index, span.image)),
            )
        )
    return RenderProps(
        title=title,
        audio_src=str(base / "narration.mp3"),
        logo_src=str(base / "logo.png"),
        duration_in_frames=duration,
        opening_frames=min(opening_frames, duration),
        cuts=cuts,
        theme=theme or Theme(),
    )


def props_to_json(props: RenderProps) -> str:
    return props.model_dump_json(by_alias=True, indent=2)
