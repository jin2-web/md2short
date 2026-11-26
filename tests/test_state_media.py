from __future__ import annotations

from pathlib import Path

import pytest

from md2short.errors import MediaError, StateError
from md2short.media import parse_probe_output, probe_duration_ms
from md2short.schema import JobStatus
from md2short.state import JobState
from md2short.timeutil import frames_to_ms, ms_to_frames


def _touch(root: Path, rel: str) -> None:
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("x", encoding="utf-8")


def test_state_requires_artifacts(tmp_path: Path):
    state = JobState(tmp_path, "j")
    with pytest.raises(StateError):
        state.create()  # inputs/source.md missing
    _touch(tmp_path, "inputs/source.md")
    state.create()
    with pytest.raises(StateError, match="cuts.json"):
        state.advance(JobStatus.SCRIPTED)


def test_state_rejects_skipping(tmp_path: Path):
    _touch(tmp_path, "inputs/source.md")
    state = JobState(tmp_path, "j")
    state.create()
    with pytest.raises(StateError, match="허용되지"):
        state.advance(JobStatus.VOICED)


def test_fail_records_error(tmp_path: Path):
    _touch(tmp_path, "inputs/source.md")
    state = JobState(tmp_path, "j")
    state.create()
    state.fail("voiced", RuntimeError("boom"))
    assert state.data["status"] == "failed"
    assert state.data["error"] == {"stage": "voiced", "type": "RuntimeError", "message": "boom"}


def test_probe_output_ignores_npx_noise():
    stdout = 'npm warn something\n{"format": {"duration": "31.234567"}, "streams": []}\n'
    assert probe_duration_ms(parse_probe_output(stdout)) == 31235


def test_probe_output_without_json():
    with pytest.raises(MediaError):
        parse_probe_output("no json here")


@pytest.mark.parametrize(("ms", "frames"), [(0, 0), (16, 0), (17, 1), (1000, 30), (5200, 156), (32100, 963)])
def test_ms_to_frames(ms, frames):
    assert ms_to_frames(ms) == frames


def test_frames_to_ms_roundtrip():
    assert frames_to_ms(30) == 1000
    assert ms_to_frames(frames_to_ms(157)) == 157
