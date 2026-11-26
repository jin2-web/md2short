"""FastAPI app. Bind to 127.0.0.1 only — this is a local tool, not a hosted service."""

from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, HTMLResponse

from md2short.config import AppConfig
from md2short.web.jobs import JobManager, JobRequest

STATIC_DIR = Path(__file__).resolve().parent / "static"
_IMAGE_SUFFIXES = {".png", ".jpg", ".jpeg", ".webp"}


def create_app(manager: JobManager) -> FastAPI:
    app = FastAPI(title="MD2Short", docs_url=None, redoc_url=None)
    emoticon_dir = manager.cfg.emoticon_dir.resolve()

    @app.get("/", response_class=HTMLResponse)
    def index() -> str:
        return (STATIC_DIR / "index.html").read_text(encoding="utf-8")

    @app.post("/api/jobs")
    def create_job(request: JobRequest) -> dict:
        return manager.submit(request).public()

    @app.get("/api/jobs")
    def list_jobs() -> list[dict]:
        return [job.public() for job in manager.list()]

    @app.get("/api/jobs/{web_id}")
    def get_job(web_id: str) -> dict:
        job = manager.get(web_id)
        if job is None:
            raise HTTPException(status_code=404, detail="작업을 찾을 수 없습니다.")
        return job.public()

    @app.get("/api/jobs/{web_id}/video")
    def get_video(web_id: str, download: bool = False) -> FileResponse:
        job = manager.get(web_id)
        if job is None or job.video_path is None or not job.video_path.is_file():
            raise HTTPException(status_code=404, detail="영상이 아직 없습니다.")
        filename = f"{job.job_id or web_id}.mp4"
        return FileResponse(
            job.video_path,
            media_type="video/mp4",
            filename=filename if download else None,
            content_disposition_type="attachment" if download else "inline",
        )

    @app.get("/api/images/{image_path:path}")
    def get_image(image_path: str) -> FileResponse:
        target = (emoticon_dir / image_path).resolve()
        if not target.is_relative_to(emoticon_dir) or target.suffix.lower() not in _IMAGE_SUFFIXES or not target.is_file():
            raise HTTPException(status_code=404, detail="이미지를 찾을 수 없습니다.")
        return FileResponse(target)

    return app


def build_default_app(cfg: AppConfig) -> FastAPI:
    return create_app(JobManager(cfg))
