from __future__ import annotations

import json
from pathlib import Path

import pytest
from typer.testing import CliRunner

from md2short import cli
from md2short.config import AppConfig
from md2short.errors import ExternalAPIError, JobFailedError, StoryboardError
from md2short.pipeline import Services, run_job
from md2short.render import RenderRequest
from md2short.schema import JobStatus
from md2short.transcript import TranscriptResult, normalize_words
from md2short.voice import TTSResult
from tests.conftest import SAMPLE_TTS_TEXTS, scribe_raw_from_texts


class FakeWorld:
    """Fake external effects: records calls, produces deterministic artifacts."""

    def __init__(self, *, mp4_ms_delta: int = 0, tts_error: Exception | None = None):
        self.raw = scribe_raw_from_texts(SAMPLE_TTS_TEXTS)
        self.words = normalize_words(self.raw)
        self.audio_ms = self.words.words[-1].end_ms + 300
        self.mp4_ms_delta = mp4_ms_delta
        self.tts_error = tts_error
        self.render_requests: list[RenderRequest] = []
        self.tts_inputs: list[str] = []

    def services(self) -> Services:
        return Services(
            tts=self.tts,
            stt=lambda _path: TranscriptResult(words=self.words, raw=self.raw),
            duration_ms=lambda _path: self.audio_ms,
            probe=self.probe,
            render=self.render,
            extract_frame=self.extract_frame,
        )

    def tts(self, text: str) -> TTSResult:
        self.tts_inputs.append(text)
        if self.tts_error:
            raise self.tts_error
        return TTSResult(audio=b"ID3fake", meta={"characters": len(text)})

    def render(self, request: RenderRequest) -> None:
        self.render_requests.append(request)
        for source in request.staged_files.values():
            assert source.is_file(), source
        request.output_path.parent.mkdir(parents=True, exist_ok=True)
        request.output_path.write_bytes(b"mp4")
        request.log_path.write_text("ok", encoding="utf-8")

    def probe(self, _path: Path) -> dict:
        return {
            "format": {"duration": str((self.audio_ms + self.mp4_ms_delta) / 1000)},
            "streams": [
                {"codec_type": "video", "width": 1080, "height": 1920, "r_frame_rate": "30/1"},
                {"codec_type": "audio"},
            ],
        }

    def extract_frame(self, _video: Path, _at_ms: int, out: Path) -> None:
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(b"png")


def _cfg(root: Path, output: Path | None = None) -> AppConfig:
    return AppConfig(api_key="test-key", project_root=root, jobs_root=root / "jobs", output_path=output)


def test_full_pipeline_success(project_copy: Path):  # AC-11/13/14/15 with fakes
    world = FakeWorld()
    out = project_copy / "output" / "ret.mp4"
    result = run_job(project_copy / "sample.md", _cfg(project_copy, out), world.services(), job_id="sf_20261126_aaaaaa")

    assert result.status == JobStatus.QC_PASSED
    assert out.read_bytes() == b"mp4"
    job = result.job_dir
    for rel in [
        "status.json",
        "inputs/source.md",
        "inputs/cuts.json",
        "logs/tts_input.txt",
        "audio/narration.mp3",
        "logs/tts_response_meta.json",
        "transcripts/words.json",
        "logs/scribe_raw.json",
        "edit/cut_spans.json",
        "edit/props.json",
        "edit/final.mp4",
        "logs/render.log",
        "qc_report.json",
        "logs/events.jsonl",
    ]:
        assert (job / rel).is_file(), rel

    status = json.loads((job / "status.json").read_text(encoding="utf-8"))
    assert [h["status"] for h in status["history"]] == [
        "created",
        "scripted",
        "voiced",
        "transcribed",
        "planned",
        "final_rendered",
        "qc_passed",
    ]
    report = json.loads((job / "qc_report.json").read_text(encoding="utf-8"))
    assert report["passed"] is True
    assert {c["name"] for c in report["checks"]} == {
        "sync_last_word_vs_audio",
        "final_mp4_vs_audio",
        "video_format",
        "cut_frames",
    }
    assert report["cost_estimate"]["elevenlabs_tts_usd"] > 0
    frames = next(c for c in report["checks"] if c["name"] == "cut_frames")["samples"]
    assert [s["file"] for s in frames] == [f"logs/qc_frames/cut_0{i}.png" for i in range(1, 6)]
    assert frames[1]["expected_caption"] == "식사 30분 전 물 한 잔, 과식 컷!"

    # TTS got the corrected narration, captions stay original in props.
    assert "삼십 분" in world.tts_inputs[0] and "30분" not in world.tts_inputs[0]
    props = json.loads((job / "edit" / "props.json").read_text(encoding="utf-8"))
    assert props["cuts"][1]["caption"] == "식사 30분 전 물 한 잔, 과식 컷!"
    staged = world.render_requests[0].staged_files
    assert set(staged) == {props["audioSrc"], props["logoSrc"], *(c["imageSrc"] for c in props["cuts"])}


def test_qc_failure_does_not_copy_output(project_copy: Path):  # qc_failed path
    world = FakeWorld(mp4_ms_delta=500)
    out = project_copy / "output" / "ret.mp4"
    result = run_job(project_copy / "sample.md", _cfg(project_copy, out), world.services())
    assert result.status == JobStatus.QC_FAILED
    assert not out.exists()
    assert (result.job_dir / "edit" / "final.mp4").is_file()


def test_tts_failure_marks_job_failed_with_raw_log(project_copy: Path):  # AC-6
    error = ExternalAPIError("POST tts 실패 (HTTP 500)", status_code=500, response_body='{"detail":"boom"}')
    world = FakeWorld(tts_error=error)
    with pytest.raises(JobFailedError) as info:
        run_job(project_copy / "sample.md", _cfg(project_copy), world.services(), job_id="sf_x_fail")
    job = project_copy / "jobs" / "sf_x_fail"
    status = json.loads((job / "status.json").read_text(encoding="utf-8"))
    assert status["status"] == "failed"
    assert status["error"]["stage"] == "voiced"
    assert "boom" in (job / "logs" / "voiced_error_response.txt").read_text(encoding="utf-8")
    assert info.value.job_id == "sf_x_fail"


def test_bad_markdown_fails_before_job_dir(project_copy: Path):  # AC-2
    bad = project_copy / "bad.md"
    bad.write_text("# 제목\n메모만 있음\n", encoding="utf-8")
    with pytest.raises(StoryboardError):
        run_job(bad, _cfg(project_copy), FakeWorld().services())
    assert not (project_copy / "jobs").exists()


runner = CliRunner()


def test_cli_missing_key_exits_1(monkeypatch, tmp_path: Path):
    monkeypatch.delenv("ELEVENLABS_API_KEY", raising=False)
    monkeypatch.setattr(cli, "load_api_key", lambda: (_ for _ in ()).throw(cli.UserInputError("no key")))
    result = runner.invoke(cli.app, ["run", str(tmp_path / "x.md")])
    assert result.exit_code == 1


def test_cli_bad_markdown_exits_1(monkeypatch, project_copy: Path):  # AC-2
    bad = project_copy / "bad.md"
    bad.write_text("# 제목\n", encoding="utf-8")
    monkeypatch.setattr(cli, "load_api_key", lambda: "k")
    result = runner.invoke(cli.app, ["run", str(bad), "--jobs-root", str(project_copy / "jobs"), "-o", ""])
    assert result.exit_code == 1
    assert "컷" in result.output


def test_cli_missing_image_exits_1(monkeypatch, project_copy: Path):  # AC-3
    md = project_copy / "img.md"
    md.write_text("# T\n### 1컷\n- 나레이션: 말\n- 자막: 글\n- 이미지: nope.png\n", encoding="utf-8")
    monkeypatch.setattr(cli, "load_api_key", lambda: "k")
    result = runner.invoke(cli.app, ["run", str(md), "--jobs-root", str(project_copy / "jobs"), "-o", ""])
    assert result.exit_code == 1


def test_cli_job_failure_exits_2(monkeypatch, project_copy: Path):
    monkeypatch.setattr(cli, "load_api_key", lambda: "k")

    def boom(*_a, **_k):
        raise JobFailedError("sf_y", "voiced", RuntimeError("x"))

    monkeypatch.setattr(cli, "run_job", boom)
    result = runner.invoke(cli.app, ["run", str(project_copy / "sample.md"), "-o", ""])
    assert result.exit_code == 2


def test_cli_status_prints_summary(project_copy: Path):  # AC-16
    world = FakeWorld()
    run_job(project_copy / "sample.md", _cfg(project_copy), world.services(), job_id="sf_20261126_bbbbbb")
    result = runner.invoke(cli.app, ["status", "sf_20261126_bbbbbb", "--jobs-root", str(project_copy / "jobs")])
    assert result.exit_code == 0
    assert "qc_passed" in result.output
    assert "sync_last_word_vs_audio: pass" in result.output
    assert "cost: $" in result.output


def test_cli_status_unknown_job_exits_1(tmp_path: Path):
    result = runner.invoke(cli.app, ["status", "nope", "--jobs-root", str(tmp_path)])
    assert result.exit_code == 1
