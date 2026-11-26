"""Web job model, storyboard markdown writer, and the single background worker.

The worker reuses the CLI pipeline unchanged: it writes a `### N컷` markdown file whose
`- 이미지:` lines point at freshly generated images under emoticon/generated/<web_id>/,
then calls pipeline.run_job.
"""

from __future__ import annotations

import queue
import re
import secrets
import threading
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any

import httpx
from pydantic import BaseModel, Field, field_validator

from md2short import imagegen
from md2short.assets import LOGO_IMAGE
from md2short.config import AppConfig
from md2short.errors import JobFailedError, MD2ShortError
from md2short.pipeline import JobResult, Services, default_services, run_job

PIPELINE_STAGES = ["created", "scripted", "voiced", "transcribed", "planned", "final_rendered", "qc"]
STAGE_LABELS = {
    "queued": "대기 중",
    "images": "컷 이미지 생성",
    "created": "작업 생성",
    "scripted": "대본 정리",
    "voiced": "음성 생성",
    "transcribed": "단어 타이밍 추출",
    "planned": "컷 배치 계산",
    "final_rendered": "영상 렌더링",
    "qc": "품질 검사",
    "done": "완료",
    "failed": "실패",
}

_LINE_BREAK_RE = re.compile(r"[\r\n]+")
_STAGE_MSG_RE = re.compile(r"^\[[^\]]+\]\s+(?P<stage>\w+)")


def _one_line(value: str) -> str:
    text = _LINE_BREAK_RE.sub(" ", value).strip()
    return text.lstrip("#-*> ").strip()


class CutInput(BaseModel):
    narration: str = Field(min_length=1, max_length=300)
    caption: str = Field(min_length=1, max_length=60)
    image_hint: str = Field(default="", max_length=200)

    @field_validator("narration", "caption", "image_hint")
    @classmethod
    def _single_line(cls, value: str) -> str:
        return _one_line(value)

    @field_validator("narration", "caption")
    @classmethod
    def _not_blank(cls, value: str) -> str:
        if not value:
            raise ValueError("빈 값은 허용되지 않습니다.")
        return value


class JobRequest(BaseModel):
    title: str = Field(min_length=1, max_length=60)
    cuts: list[CutInput] = Field(min_length=1, max_length=10)
    speed: float = Field(default=1.0, ge=0.7, le=1.2)

    @field_validator("title")
    @classmethod
    def _title_line(cls, value: str) -> str:
        value = _one_line(value)
        if not value:
            raise ValueError("제목이 비어 있습니다.")
        return value


def build_storyboard_markdown(request: JobRequest, image_names: list[str]) -> str:
    """Render a sample.md-format storyboard the existing parser accepts."""
    lines = [f"# {request.title}", ""]
    for i, (cut, image) in enumerate(zip(request.cuts, image_names, strict=True), start=1):
        lines += [f"### {i}컷", f"- 나레이션: {cut.narration}", f"- 자막: {cut.caption}", f"- 이미지: {image}", ""]
    return "\n".join(lines)


@dataclass
class WebJob:
    web_id: str
    request: JobRequest
    stage: str = "queued"
    progress: int = 0
    messages: list[str] = field(default_factory=list)
    images: list[dict[str, Any]] = field(default_factory=list)
    job_id: str | None = None
    status: str | None = None
    error: str | None = None
    qc: dict[str, Any] | None = None
    video_path: Path | None = None
    created_at: str = field(default_factory=lambda: datetime.now().isoformat(timespec="seconds"))

    def public(self) -> dict[str, Any]:
        return {
            "web_id": self.web_id,
            "title": self.request.title,
            "stage": self.stage,
            "stage_label": STAGE_LABELS.get(self.stage, self.stage),
            "progress": self.progress,
            "messages": self.messages[-30:],
            "images": self.images,
            "job_id": self.job_id,
            "status": self.status,
            "error": self.error,
            "qc": self.qc,
            "video_url": f"/api/jobs/{self.web_id}/video" if self.video_path else None,
            "created_at": self.created_at,
        }


@dataclass
class WorkerDeps:
    """Effects the worker needs; tests replace them."""

    make_services: Callable[[AppConfig, httpx.Client], Services] = default_services
    generate_images: Callable[..., list[imagegen.GeneratedImage]] = imagegen.generate_cut_images
    run: Callable[..., JobResult] = run_job


class JobManager:
    """In-memory registry + one worker thread (renders and the free image API are serial)."""

    def __init__(self, cfg: AppConfig, deps: WorkerDeps | None = None):
        self.cfg = cfg
        self.deps = deps or WorkerDeps()
        self.jobs: dict[str, WebJob] = {}
        self._lock = threading.Lock()
        self._queue: queue.Queue[str] = queue.Queue()
        self._thread: threading.Thread | None = None

    def submit(self, request: JobRequest) -> WebJob:
        web_id = f"web_{datetime.now():%Y%m%d_%H%M%S}_{secrets.token_hex(2)}"
        job = WebJob(web_id=web_id, request=request)
        with self._lock:
            self.jobs[web_id] = job
        self._queue.put(web_id)
        self._ensure_worker()
        return job

    def get(self, web_id: str) -> WebJob | None:
        with self._lock:
            return self.jobs.get(web_id)

    def list(self) -> list[WebJob]:
        with self._lock:
            return sorted(self.jobs.values(), key=lambda j: j.created_at, reverse=True)

    def _ensure_worker(self) -> None:
        if self._thread is None or not self._thread.is_alive():
            self._thread = threading.Thread(target=self._worker_loop, name="md2short-web-worker", daemon=True)
            self._thread.start()

    def _worker_loop(self) -> None:
        while True:
            try:
                web_id = self._queue.get(timeout=5)
            except queue.Empty:
                return
            job = self.get(web_id)
            if job is not None:
                self.process(job)
            self._queue.task_done()

    def _update(self, job: WebJob, **changes: Any) -> None:
        with self._lock:
            message = changes.pop("message", None)
            for key, value in changes.items():
                setattr(job, key, value)
            if message:
                job.messages.append(f"{datetime.now():%H:%M:%S} {message}")

    def process(self, job: WebJob) -> None:
        """Run one web job end to end (called on the worker thread, or directly in tests)."""
        cfg = self.cfg
        request = job.request
        n = len(request.cuts)
        image_dir_rel = Path("generated") / job.web_id
        image_dir = cfg.emoticon_dir / image_dir_rel
        try:
            with httpx.Client(timeout=httpx.Timeout(60.0, connect=10.0)) as client:
                self._update(job, stage="images", progress=2, message=f"컷 이미지 {n}장 생성 시작")

                def on_image(i: int, result: imagegen.GeneratedImage) -> None:
                    name = (image_dir_rel / result.path.name).as_posix() if result.path else LOGO_IMAGE
                    entry = {
                        "index": i,
                        "file": name,
                        "url": f"/api/images/{name}" if result.path else f"/api/images/{LOGO_IMAGE}",
                        "prompt": result.prompt,
                        "fallback": result.path is None,
                    }
                    with self._lock:
                        job.images.append(entry)
                    note = "로고 이미지로 대체" if result.path is None else "완료"
                    self._update(job, progress=2 + int(28 * i / n), message=f"{i}컷 이미지 {note}")

                results = self.deps.generate_images(
                    client,
                    cuts=[(c.narration, c.caption, c.image_hint) for c in request.cuts],
                    out_dir=image_dir,
                    seed_base=secrets.randbelow(1_000_000),
                    on_progress=on_image,
                )
                image_names = [
                    (image_dir_rel / r.path.name).as_posix() if r.path else LOGO_IMAGE for r in results
                ]

                markdown_path = cfg.jobs_root / "_web_inputs" / f"{job.web_id}.md"
                markdown_path.parent.mkdir(parents=True, exist_ok=True)
                markdown_path.write_text(build_storyboard_markdown(request, image_names), encoding="utf-8")

                job_cfg = AppConfig(
                    api_key=cfg.api_key,
                    voice_id=cfg.voice_id,
                    speed=request.speed,
                    project_root=cfg.project_root,
                    jobs_root=cfg.jobs_root,
                    output_path=None,
                )

                def on_stage(msg: str) -> None:
                    match = _STAGE_MSG_RE.match(msg)
                    stage = match.group("stage") if match else None
                    if stage in ("qc_passed", "qc_failed"):
                        stage = "qc"
                    if stage in PIPELINE_STAGES:
                        progress = 30 + int(70 * (PIPELINE_STAGES.index(stage) + 1) / (len(PIPELINE_STAGES) + 1))
                        self._update(job, stage=stage, progress=progress, message=STAGE_LABELS[stage])
                    if match and job.job_id is None:
                        self._update(job, job_id=msg[1 : msg.index("]")])

                result = self.deps.run(markdown_path, job_cfg, self.deps.make_services(job_cfg, client), on_stage=on_stage)
            final = result.job_dir / "edit" / "final.mp4"
            self._update(
                job,
                stage="done",
                progress=100,
                job_id=result.job_id,
                status=str(result.status),
                qc=_qc_summary(result.qc_report),
                video_path=final if final.is_file() else None,
                message="영상 완성" if str(result.status) == "qc_passed" else "영상은 만들어졌지만 품질 검사를 통과하지 못했습니다",
            )
        except JobFailedError as exc:
            self._update(job, stage="failed", job_id=exc.job_id, status="failed", error=str(exc), message=str(exc))
        except MD2ShortError as exc:
            self._update(job, stage="failed", status="failed", error=str(exc), message=str(exc))
        except Exception as exc:  # keep the worker alive; surface the error to the page
            self._update(job, stage="failed", status="failed", error=f"{type(exc).__name__}: {exc}", message="예상하지 못한 오류")


def _qc_summary(report: dict[str, Any]) -> dict[str, Any]:
    return {
        "passed": report.get("passed"),
        "checks": [{"name": c["name"], "passed": c["passed"]} for c in report.get("checks", [])],
        "cost_usd": report.get("cost_estimate", {}).get("total_usd"),
    }
