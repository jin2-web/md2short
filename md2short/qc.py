"""Automatic QC: timing sync, container format, per-cut frame samples, cost estimate."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Any

from md2short.media import probe_duration_ms
from md2short.schema import RenderProps, WordsDoc
from md2short.timeutil import FPS, frames_to_ms

TAIL_TOLERANCE_MS = 1000
MP4_TOLERANCE_MS = 100
TTS_USD_PER_1K_CHARS = 0.30
STT_USD_PER_HOUR = 0.40


def run_qc(
    *,
    job_dir: Path,
    words: WordsDoc,
    audio_ms: int,
    mp4_info: dict[str, Any],
    props: RenderProps,
    extract_frame: Callable[[int, Path], None],
    tts_chars: int,
) -> dict[str, Any]:
    checks: list[dict[str, Any]] = []

    last_end = words.words[-1].end_ms
    tail_diff = audio_ms - last_end
    checks.append(
        {
            "name": "sync_last_word_vs_audio",
            "passed": abs(tail_diff) <= TAIL_TOLERANCE_MS,
            "audio_ms": audio_ms,
            "last_word_end_ms": last_end,
            "diff_ms": tail_diff,
            "tolerance_ms": TAIL_TOLERANCE_MS,
        }
    )

    mp4_ms = probe_duration_ms(mp4_info)
    checks.append(
        {
            "name": "final_mp4_vs_audio",
            "passed": abs(mp4_ms - audio_ms) <= MP4_TOLERANCE_MS,
            "mp4_ms": mp4_ms,
            "audio_ms": audio_ms,
            "diff_ms": mp4_ms - audio_ms,
            "tolerance_ms": MP4_TOLERANCE_MS,
        }
    )

    checks.append(_video_format_check(mp4_info))
    checks.append(_cut_frames_check(job_dir, props, extract_frame))

    audio_seconds = audio_ms / 1000
    cost = {
        "elevenlabs_tts_usd": round(tts_chars * TTS_USD_PER_1K_CHARS / 1000, 4),
        "elevenlabs_stt_usd": round(audio_seconds * STT_USD_PER_HOUR / 3600, 4),
        "tts_characters": tts_chars,
        "audio_seconds": round(audio_seconds, 3),
    }
    cost["total_usd"] = round(cost["elevenlabs_tts_usd"] + cost["elevenlabs_stt_usd"], 4)

    return {
        "passed": all(check["passed"] for check in checks),
        "checks": checks,
        "cost_estimate": cost,
        "duration_policy": {"source": "tts_audio_duration", "fps": FPS},
    }


def _video_format_check(info: dict[str, Any]) -> dict[str, Any]:
    streams = info.get("streams", [])
    video = next((s for s in streams if s.get("codec_type") == "video"), {})
    has_audio = any(s.get("codec_type") == "audio" for s in streams)
    width, height, rate = video.get("width"), video.get("height"), video.get("r_frame_rate")
    return {
        "name": "video_format",
        "passed": width == 1080 and height == 1920 and rate == "30/1" and has_audio,
        "width": width,
        "height": height,
        "r_frame_rate": rate,
        "has_audio": has_audio,
    }


def _cut_frames_check(
    job_dir: Path,
    props: RenderProps,
    extract_frame: Callable[[int, Path], None],
) -> dict[str, Any]:
    samples: list[dict[str, Any]] = []
    all_ok = True
    for cut in props.cuts:
        frame = (cut.caption_start_frame + cut.end_frame) // 2
        at_ms = frames_to_ms(frame)
        rel = f"logs/qc_frames/cut_{cut.index:02d}.png"
        out = job_dir / rel
        error = None
        try:
            extract_frame(at_ms, out)
        except Exception as exc:  # recorded, check fails
            error = f"{type(exc).__name__}: {exc}"
        ok = error is None and out.is_file() and out.stat().st_size > 0
        all_ok = all_ok and ok
        samples.append(
            {
                "cut": cut.index,
                "frame": frame,
                "t_ms": at_ms,
                "file": rel,
                "expected_caption": cut.caption,
                "expected_image": cut.image_src,
                "ok": ok,
                "error": error,
            }
        )
    return {"name": "cut_frames", "passed": all_ok and bool(samples), "samples": samples}
