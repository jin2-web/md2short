"""Stage assets into remotion/public/jobs/<id>/ and run `remotion render`.

edit/props.json is copied verbatim (never rewritten). Staging is removed afterwards.
"""

from __future__ import annotations

import shutil
from dataclasses import dataclass
from pathlib import Path

from md2short.errors import MediaError, RenderError
from md2short.media import run_remotion

COMPOSITION_ID = "Short"
RENDER_TIMEOUT_S = 900


@dataclass(frozen=True)
class RenderRequest:
    job_id: str
    props_path: Path
    output_path: Path
    log_path: Path
    staged_files: dict[str, Path]  # public-relative posix path -> source file


def render(remotion_dir: Path, request: RenderRequest) -> None:
    public_dir = remotion_dir / "public"
    stage_root = public_dir / "jobs" / request.job_id
    try:
        stage_root.mkdir(parents=True, exist_ok=True)
        for rel_path, source in request.staged_files.items():
            target = public_dir / Path(rel_path)
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source, target)
        staged_props = stage_root / "props.json"
        shutil.copyfile(request.props_path, staged_props)

        request.output_path.parent.mkdir(parents=True, exist_ok=True)
        try:
            result = run_remotion(
                remotion_dir,
                [
                    "render",
                    "src/index.ts",
                    COMPOSITION_ID,
                    str(request.output_path.resolve()),
                    f"--props={staged_props.resolve()}",
                    "--codec=h264",
                    "--log=warn",
                    "--overwrite",
                ],
                timeout=RENDER_TIMEOUT_S,
            )
        except MediaError as exc:
            raise RenderError(str(exc)) from exc
        request.log_path.parent.mkdir(parents=True, exist_ok=True)
        request.log_path.write_text(
            f"returncode: {result.returncode}\n--- stdout ---\n{result.stdout}\n--- stderr ---\n{result.stderr}\n",
            encoding="utf-8",
        )
        if result.returncode != 0 or not request.output_path.is_file():
            raise RenderError(f"Remotion 렌더 실패({result.returncode}). {request.log_path} 를 확인하세요.")
    finally:
        shutil.rmtree(stage_root, ignore_errors=True)
