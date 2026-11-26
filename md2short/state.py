"""File-based job state machine (status.json) with per-status artifact checks."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from md2short.errors import StateError
from md2short.schema import JobStatus

S = JobStatus

TRANSITIONS: dict[JobStatus, frozenset[JobStatus]] = {
    S.CREATED: frozenset({S.SCRIPTED}),
    S.SCRIPTED: frozenset({S.VOICED}),
    S.VOICED: frozenset({S.TRANSCRIBED}),
    S.TRANSCRIBED: frozenset({S.PLANNED}),
    S.PLANNED: frozenset({S.FINAL_RENDERED}),
    S.FINAL_RENDERED: frozenset({S.QC_PASSED, S.QC_FAILED}),
    S.QC_PASSED: frozenset(),
    S.QC_FAILED: frozenset(),
    S.FAILED: frozenset(),
}
TERMINAL = frozenset({S.QC_PASSED, S.QC_FAILED, S.FAILED})

REQUIRED_ARTIFACTS: dict[JobStatus, tuple[str, ...]] = {
    S.CREATED: ("inputs/source.md",),
    S.SCRIPTED: ("inputs/cuts.json", "logs/tts_input.txt"),
    S.VOICED: ("audio/narration.mp3", "logs/tts_response_meta.json"),
    S.TRANSCRIBED: ("transcripts/words.json", "logs/scribe_raw.json"),
    S.PLANNED: ("edit/cut_spans.json", "edit/props.json"),
    S.FINAL_RENDERED: ("edit/final.mp4", "logs/render.log"),
    S.QC_PASSED: ("qc_report.json",),
    S.QC_FAILED: ("qc_report.json",),
    S.FAILED: (),
}


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class JobState:
    def __init__(self, job_dir: Path, job_id: str):
        self.job_dir = job_dir
        self.job_id = job_id
        self.path = job_dir / "status.json"
        self.data: dict[str, Any] = {}

    @property
    def status(self) -> JobStatus:
        return JobStatus(self.data["status"])

    def create(self) -> None:
        self._check_artifacts(S.CREATED)
        now = _now()
        self.data = {
            "job_id": self.job_id,
            "status": S.CREATED.value,
            "created_at": now,
            "updated_at": now,
            "history": [{"status": S.CREATED.value, "at": now}],
        }
        self._write()

    def advance(self, new_status: JobStatus, **extra: Any) -> None:
        current = self.status
        if new_status not in TRANSITIONS[current]:
            raise StateError(f"허용되지 않는 상태 전이: {current} -> {new_status}")
        self._check_artifacts(new_status)
        self._set(new_status, **extra)

    def fail(self, stage: str, exc: BaseException) -> None:
        if self.data and self.status in TERMINAL:
            return
        error = {"stage": stage, "type": type(exc).__name__, "message": str(exc)}
        if not self.data:
            self.data = {"job_id": self.job_id, "created_at": _now(), "history": []}
        self._set(S.FAILED, error=error)

    def _set(self, new_status: JobStatus, **extra: Any) -> None:
        now = _now()
        self.data["status"] = new_status.value
        self.data["updated_at"] = now
        self.data.setdefault("history", []).append({"status": new_status.value, "at": now})
        self.data.update(extra)
        self._write()

    def _check_artifacts(self, status: JobStatus) -> None:
        missing = [rel for rel in REQUIRED_ARTIFACTS[status] if not (self.job_dir / rel).is_file()]
        if missing:
            raise StateError(f"{status} 상태에 필요한 산출물이 없습니다: {', '.join(missing)}")

    def _write(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(self.data, ensure_ascii=False, indent=2), encoding="utf-8")


def read_status(job_dir: Path) -> dict[str, Any]:
    path = job_dir / "status.json"
    if not path.is_file():
        raise StateError(f"status.json 이 없습니다: {path}")
    return json.loads(path.read_text(encoding="utf-8"))
