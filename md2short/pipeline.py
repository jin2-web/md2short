"""Single-job orchestration: markdown -> narration -> words.json -> props -> MP4 -> QC."""

from __future__ import annotations

import json
import secrets
import shutil
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

import httpx

from md2short import media, render as render_mod, transcript, voice
from md2short.align import align_cuts
from md2short.assets import LOGO_IMAGE, select_images
from md2short.config import AppConfig
from md2short.errors import ExternalAPIError, JobFailedError
from md2short.plan import build_props, props_to_json, staged_dir, staged_image_name
from md2short.qc import run_qc
from md2short.schema import JobStatus, SourceDoc
from md2short.state import JobState
from md2short.storyboard import parse_file
from md2short.tts_text import prepare_cut_texts

StageCallback = Callable[[str], None]


@dataclass
class Services:
    """External effects, injectable for tests."""

    tts: Callable[[str], voice.TTSResult]
    stt: Callable[[Path], transcript.TranscriptResult]
    duration_ms: Callable[[Path], int]
    probe: Callable[[Path], dict[str, Any]]
    render: Callable[[render_mod.RenderRequest], None]
    extract_frame: Callable[[Path, int, Path], None]


@dataclass(frozen=True)
class JobResult:
    job_id: str
    job_dir: Path
    status: JobStatus
    output_path: Path | None
    qc_report: dict[str, Any]


def default_services(cfg: AppConfig, client: httpx.Client) -> Services:
    remotion_dir = cfg.remotion_dir
    return Services(
        tts=lambda text: voice.synthesize(client, api_key=cfg.api_key, text=text, voice_id=cfg.voice_id, speed=cfg.speed),
        stt=lambda path: transcript.transcribe(client, api_key=cfg.api_key, audio_path=path),
        duration_ms=lambda path: media.duration_ms(remotion_dir, path),
        probe=lambda path: media.probe(remotion_dir, path),
        render=lambda request: render_mod.render(remotion_dir, request),
        extract_frame=lambda video, at_ms, out: media.extract_frame(remotion_dir, video, at_ms, out),
    )


def new_job_id(now: datetime | None = None) -> str:
    stamp = (now or datetime.now()).strftime("%Y%m%d")
    return f"sf_{stamp}_{secrets.token_hex(3)}"


def run_job(
    source_path: Path,
    cfg: AppConfig,
    services: Services,
    *,
    on_stage: StageCallback = lambda _msg: None,
    job_id: str | None = None,
) -> JobResult:
    # Input errors surface before any job directory exists (CLI exit 1).
    source = parse_file(source_path, cfg.emoticon_dir)
    images = select_images(source.cuts, cfg.emoticon_dir)

    job_id = job_id or new_job_id()
    job_dir = cfg.jobs_root / job_id
    state = JobState(job_dir, job_id)
    stage = "created"
    try:
        _write_text(job_dir / "inputs" / "source.md", source_path.read_text(encoding="utf-8-sig"))
        state.create()
        _event(job_dir, "created", {"source": str(source_path)})
        on_stage(f"[{job_id}] created")

        stage = "scripted"
        tts_texts = prepare_cut_texts([cut.narration for cut in source.cuts])
        _write_json(job_dir / "inputs" / "cuts.json", _cuts_payload(source, tts_texts, images))
        full_tts_text = "\n".join(tts_texts)
        _write_text(job_dir / "logs" / "tts_input.txt", full_tts_text)
        state.advance(JobStatus.SCRIPTED, cut_count=len(source.cuts))
        on_stage(f"[{job_id}] scripted ({len(source.cuts)} cuts)")

        stage = "voiced"
        audio_path = job_dir / "audio" / "narration.mp3"
        tts_result = services.tts(full_tts_text)
        audio_path.parent.mkdir(parents=True, exist_ok=True)
        audio_path.write_bytes(tts_result.audio)
        _write_json(job_dir / "logs" / "tts_response_meta.json", tts_result.meta)
        state.advance(JobStatus.VOICED)
        on_stage(f"[{job_id}] voiced")

        stage = "transcribed"
        stt_result = services.stt(audio_path)
        _write_json(job_dir / "logs" / "scribe_raw.json", stt_result.raw)
        _write_text(
            job_dir / "transcripts" / "words.json",
            stt_result.words.model_dump_json(indent=2),
        )
        state.advance(JobStatus.TRANSCRIBED, word_count=len(stt_result.words.words))
        on_stage(f"[{job_id}] transcribed ({len(stt_result.words.words)} words)")

        stage = "planned"
        audio_ms = services.duration_ms(audio_path)
        spans = align_cuts(
            stt_result.words.words,
            tts_texts,
            [cut.caption for cut in source.cuts],
            images,
        )
        _write_json(job_dir / "edit" / "cut_spans.json", [span.model_dump() for span in spans])
        props = build_props(job_id=job_id, title=source.title, spans=spans, audio_ms=audio_ms)
        props_path = job_dir / "edit" / "props.json"
        _write_text(props_path, props_to_json(props))
        state.advance(JobStatus.PLANNED, audio_ms=audio_ms)
        on_stage(f"[{job_id}] planned (audio {audio_ms} ms)")

        stage = "final_rendered"
        final_path = job_dir / "edit" / "final.mp4"
        services.render(
            render_mod.RenderRequest(
                job_id=job_id,
                props_path=props_path,
                output_path=final_path,
                log_path=job_dir / "logs" / "render.log",
                staged_files=_staged_files(job_id, spans, audio_path, cfg.emoticon_dir),
            )
        )
        state.advance(JobStatus.FINAL_RENDERED)
        on_stage(f"[{job_id}] final_rendered")

        stage = "qc"
        report = run_qc(
            job_dir=job_dir,
            words=stt_result.words,
            audio_ms=audio_ms,
            mp4_info=services.probe(final_path),
            props=props,
            extract_frame=lambda at_ms, out: services.extract_frame(final_path, at_ms, out),
            tts_chars=len(full_tts_text),
        )
        report["job_id"] = job_id
        _write_json(job_dir / "qc_report.json", report)

        output_path: Path | None = None
        if report["passed"]:
            if cfg.output_path is not None:
                cfg.output_path.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(final_path, cfg.output_path)
                output_path = cfg.output_path
            state.advance(JobStatus.QC_PASSED, output_path=str(output_path) if output_path else None)
        else:
            state.advance(JobStatus.QC_FAILED)
        on_stage(f"[{job_id}] {state.status}")
        return JobResult(job_id, job_dir, state.status, output_path, report)
    except Exception as exc:
        _record_failure(job_dir, stage, exc)
        state.fail(stage, exc)
        raise JobFailedError(job_id, stage, exc) from exc


def _cuts_payload(source: SourceDoc, tts_texts: list[str], images: list[str]) -> dict[str, Any]:
    return {
        "title": source.title,
        "cuts": [
            {**cut.model_dump(), "tts_text": tts_text, "selected_image": image}
            for cut, tts_text, image in zip(source.cuts, tts_texts, images, strict=True)
        ],
    }


def _staged_files(job_id: str, spans: list, audio_path: Path, emoticon_dir: Path) -> dict[str, Path]:
    base = staged_dir(job_id)
    files: dict[str, Path] = {
        str(base / "narration.mp3"): audio_path,
        str(base / "logo.png"): emoticon_dir / LOGO_IMAGE,
    }
    for span in spans:
        files[str(base / staged_image_name(span.index, span.image))] = emoticon_dir / span.image
    return files


def _record_failure(job_dir: Path, stage: str, exc: BaseException) -> None:
    if not job_dir.exists():
        return
    if isinstance(exc, ExternalAPIError):
        _write_text(
            job_dir / "logs" / f"{stage}_error_response.txt",
            f"status_code: {exc.status_code}\n\n{exc.response_body or ''}",
        )
    _event(job_dir, "failed", {"stage": stage, "type": type(exc).__name__, "message": str(exc)})


def _event(job_dir: Path, name: str, data: dict[str, Any]) -> None:
    path = job_dir / "logs" / "events.jsonl"
    path.parent.mkdir(parents=True, exist_ok=True)
    record = {"at": datetime.now().isoformat(timespec="seconds"), "event": name, **data}
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(record, ensure_ascii=False) + "\n")


def _write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _write_json(path: Path, data: Any) -> None:
    _write_text(path, json.dumps(data, ensure_ascii=False, indent=2))
