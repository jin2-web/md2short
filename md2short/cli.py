"""Typer CLI: `run` and `status`. Exit codes: 0 ok, 1 input/env error, 2 job failure or QC fail."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Annotated

import httpx
import typer

from md2short.config import PROJECT_ROOT, AppConfig, default_voice_id, load_api_key
from md2short.errors import JobFailedError, MD2ShortError, UserInputError
from md2short.pipeline import default_services, run_job
from md2short.schema import JobStatus
from md2short.state import read_status

app = typer.Typer(add_completion=False, no_args_is_help=True, help="MD2Short: 컷 대본 마크다운 → 9:16 숏폼 MP4")

EXIT_OK, EXIT_INPUT, EXIT_RUNTIME = 0, 1, 2


@app.command()
def run(
    markdown: Annotated[Path, typer.Argument(help="`### N컷` 형식 마크다운 파일")],
    voice: Annotated[str | None, typer.Option("--voice", "-v", help="ElevenLabs voice id")] = None,
    speed: Annotated[float, typer.Option(help="TTS 속도 0.7~1.2")] = 1.0,
    jobs_root: Annotated[Path, typer.Option(help="job 산출물 루트")] = PROJECT_ROOT / "jobs",
    output: Annotated[str, typer.Option("--output", "-o", help="최종 MP4 복사 경로, 빈 문자열이면 복사 안 함")] = str(
        PROJECT_ROOT / "output" / "ret.mp4"
    ),
) -> None:
    """마크다운 1개로 숏폼 MP4를 생성한다."""
    if not 0.7 <= speed <= 1.2:
        typer.echo("오류: --speed 는 0.7~1.2 범위여야 합니다.", err=True)
        raise typer.Exit(EXIT_INPUT)
    try:
        cfg = AppConfig(
            api_key=load_api_key(),
            voice_id=voice or default_voice_id(),
            speed=speed,
            jobs_root=jobs_root,
            output_path=Path(output) if output else None,
        )
        with httpx.Client(timeout=httpx.Timeout(60.0, connect=10.0)) as client:
            result = run_job(markdown, cfg, default_services(cfg, client), on_stage=typer.echo)
    except UserInputError as exc:
        typer.echo(f"입력 오류: {exc}", err=True)
        raise typer.Exit(EXIT_INPUT) from exc
    except JobFailedError as exc:
        typer.echo(f"실패: {exc}", err=True)
        typer.echo(f"로그: {jobs_root / exc.job_id / 'logs'}", err=True)
        raise typer.Exit(EXIT_RUNTIME) from exc
    except MD2ShortError as exc:
        typer.echo(f"실패: {exc}", err=True)
        raise typer.Exit(EXIT_RUNTIME) from exc

    typer.echo(f"job: {result.job_id} → {result.status}")
    typer.echo(f"final: {result.job_dir / 'edit' / 'final.mp4'}")
    if result.output_path:
        typer.echo(f"output: {result.output_path}")
    if result.status != JobStatus.QC_PASSED:
        typer.echo("QC 실패: qc_report.json 을 확인하세요.", err=True)
        raise typer.Exit(EXIT_RUNTIME)


@app.command()
def status(
    job_id: Annotated[str, typer.Argument(help="job id (sf_YYYYMMDD_xxxxxx)")],
    jobs_root: Annotated[Path, typer.Option(help="job 산출물 루트")] = PROJECT_ROOT / "jobs",
) -> None:
    """job 상태와 QC 결과·비용을 요약 출력한다."""
    job_dir = jobs_root / job_id
    try:
        data = read_status(job_dir)
    except MD2ShortError as exc:
        typer.echo(f"오류: {exc}", err=True)
        raise typer.Exit(EXIT_INPUT) from exc
    typer.echo(f"job: {data.get('job_id')}  status: {data.get('status')}  updated: {data.get('updated_at')}")
    if "error" in data:
        error = data["error"]
        typer.echo(f"error: [{error.get('stage')}] {error.get('type')}: {error.get('message')}")
    report_path = job_dir / "qc_report.json"
    if report_path.is_file():
        report = json.loads(report_path.read_text(encoding="utf-8"))
        typer.echo(f"QC: {'PASS' if report.get('passed') else 'FAIL'}")
        for check in report.get("checks", []):
            typer.echo(f"  - {check['name']}: {'pass' if check['passed'] else 'FAIL'}{_check_detail(check)}")
        cost = report.get("cost_estimate", {})
        typer.echo(
            f"cost: ${cost.get('total_usd')} (TTS ${cost.get('elevenlabs_tts_usd')}, STT ${cost.get('elevenlabs_stt_usd')})"
        )


@app.command()
def web(
    port: Annotated[int, typer.Option(help="로컬 포트")] = 8000,
    jobs_root: Annotated[Path, typer.Option(help="job 산출물 루트")] = PROJECT_ROOT / "jobs",
) -> None:
    """입력 화면 웹페이지를 띄운다 (http://127.0.0.1:<port>)."""
    import uvicorn

    from md2short.web.app import build_default_app

    try:
        cfg = AppConfig(api_key=load_api_key(), voice_id=default_voice_id(), jobs_root=jobs_root)
    except UserInputError as exc:
        typer.echo(f"입력 오류: {exc}", err=True)
        raise typer.Exit(EXIT_INPUT) from exc
    typer.echo(f"MD2Short 웹: http://127.0.0.1:{port}  (종료: Ctrl+C)")
    uvicorn.run(build_default_app(cfg), host="127.0.0.1", port=port, log_level="warning")


def _check_detail(check: dict) -> str:
    if "diff_ms" in check:
        return f" (diff {check['diff_ms']} ms, ±{check['tolerance_ms']})"
    if check["name"] == "video_format":
        return f" ({check['width']}x{check['height']} @ {check['r_frame_rate']}, audio={check['has_audio']})"
    if check["name"] == "cut_frames":
        return f" ({sum(1 for s in check['samples'] if s['ok'])}/{len(check['samples'])} frames)"
    return ""


if __name__ == "__main__":
    app()
