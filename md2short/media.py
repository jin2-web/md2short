"""Media probing and frame extraction through Remotion's bundled ffprobe / ffmpeg.

No system ffmpeg is required (spec R6). mp3 duration falls back to mutagen.
"""

from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path
from typing import Any

from md2short.errors import MediaError

DEFAULT_TIMEOUT_S = 120


def remotion_bin(remotion_dir: Path) -> Path:
    name = "remotion.cmd" if os.name == "nt" else "remotion"
    path = remotion_dir / "node_modules" / ".bin" / name
    if not path.is_file():
        raise MediaError(f"Remotion CLI 가 없습니다: {path}. `cd remotion && npm install` 을 먼저 실행하세요.")
    return path


def run_remotion(
    remotion_dir: Path,
    args: list[str],
    *,
    timeout: int = DEFAULT_TIMEOUT_S,
) -> subprocess.CompletedProcess[str]:
    command = [str(remotion_bin(remotion_dir)), *args]
    try:
        return subprocess.run(
            command,
            cwd=remotion_dir,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            check=False,
        )
    except subprocess.TimeoutExpired as exc:
        raise MediaError(f"Remotion 명령 시간 초과({timeout}s): {' '.join(args[:2])}") from exc


def probe(remotion_dir: Path, media_path: Path) -> dict[str, Any]:
    result = run_remotion(
        remotion_dir,
        [
            "ffprobe",
            "-v",
            "error",
            "-show_entries",
            "format=duration:stream=codec_type,width,height,r_frame_rate",
            "-of",
            "json",
            str(media_path.resolve()),
        ],
    )
    if result.returncode != 0:
        raise MediaError(f"ffprobe 실패({result.returncode}): {result.stderr.strip()[:500]}")
    return parse_probe_output(result.stdout)


def parse_probe_output(stdout: str) -> dict[str, Any]:
    start = stdout.find("{")
    end = stdout.rfind("}")
    if start < 0 or end < start:
        raise MediaError(f"ffprobe 출력에서 JSON 을 찾지 못했습니다: {stdout[:200]!r}")
    try:
        return json.loads(stdout[start : end + 1])
    except json.JSONDecodeError as exc:
        raise MediaError(f"ffprobe JSON 파싱 실패: {exc}") from exc


def probe_duration_ms(info: dict[str, Any]) -> int:
    try:
        return int(round(float(info["format"]["duration"]) * 1000))
    except (KeyError, TypeError, ValueError) as exc:
        raise MediaError("ffprobe 결과에 format.duration 이 없습니다.") from exc


def duration_ms(remotion_dir: Path, media_path: Path) -> int:
    """Duration via bundled ffprobe; mp3 falls back to mutagen if ffprobe is unusable."""
    try:
        return probe_duration_ms(probe(remotion_dir, media_path))
    except MediaError:
        if media_path.suffix.lower() != ".mp3":
            raise
        return mp3_duration_ms(media_path)


def mp3_duration_ms(media_path: Path) -> int:
    from mutagen.mp3 import MP3

    try:
        return int(round(MP3(str(media_path)).info.length * 1000))
    except Exception as exc:  # mutagen raises several unrelated types
        raise MediaError(f"mp3 길이 측정 실패: {exc}") from exc


def extract_frame(remotion_dir: Path, video_path: Path, at_ms: int, out_path: Path) -> None:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    result = run_remotion(
        remotion_dir,
        [
            "ffmpeg",
            "-y",
            "-v",
            "error",
            "-ss",
            f"{at_ms / 1000:.3f}",
            "-i",
            str(video_path.resolve()),
            "-frames:v",
            "1",
            str(out_path.resolve()),
        ],
    )
    if result.returncode != 0 or not out_path.is_file():
        raise MediaError(f"프레임 추출 실패({result.returncode}): {result.stderr.strip()[:500]}")
