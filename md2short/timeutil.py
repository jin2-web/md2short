"""The single ms <-> frame conversion point (AGENTS.md §4.2).

Remotion never converts time; it consumes the frame values computed here.
"""

from __future__ import annotations

FPS = 30


def ms_to_frames(ms: int | float) -> int:
    """Convert milliseconds to a frame index at FPS, rounding half away from zero."""
    value = ms * FPS / 1000
    return int(value + 0.5) if value >= 0 else -int(-value + 0.5)


def frames_to_ms(frames: int) -> int:
    """Convert a frame index back to milliseconds (used only for QC frame sampling)."""
    return int(frames * 1000 / FPS + 0.5)
