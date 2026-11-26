from __future__ import annotations

from pathlib import Path

import httpx
import pytest
import respx
from fastapi.testclient import TestClient
from pydantic import ValidationError

from md2short import imagegen
from md2short.config import AppConfig
from md2short.pipeline import run_job
from md2short.storyboard import parse_markdown
from md2short.web.app import create_app
from md2short.web.jobs import JobManager, JobRequest, WorkerDeps, build_storyboard_markdown
from tests.test_pipeline_cli import FakeWorld

ROOT = Path(__file__).resolve().parent.parent
REQUEST = {
    "title": "물 마시기 습관",
    "speed": 1.0,
    "cuts": [
        {"narration": "식사 30분 전에 물 한 잔! 포만감이 올라가요.", "caption": "식사 전 물 한 잔", "image_hint": ""},
        {"narration": "하루 8잔을 목표로\n조금씩 나눠 마셔요.", "caption": "### 하루 8잔", "image_hint": "girl holding a water bottle"},
    ],
}


# ---------- request validation / markdown builder ----------

def test_request_strips_newlines_and_heading_marks():
    req = JobRequest.model_validate(REQUEST)
    assert req.cuts[1].narration == "하루 8잔을 목표로 조금씩 나눠 마셔요."
    assert req.cuts[1].caption == "하루 8잔"


@pytest.mark.parametrize(
    "patch",
    [{"title": "   "}, {"cuts": []}, {"cuts": [{"narration": "", "caption": "x"}]}, {"speed": 2.0}],
)
def test_request_rejects_invalid(patch):
    with pytest.raises(ValidationError):
        JobRequest.model_validate({**REQUEST, **patch})


def test_markdown_roundtrips_through_existing_parser(tmp_path: Path):
    emoticon = tmp_path / "emoticon"
    (emoticon / "generated" / "w1").mkdir(parents=True)
    (emoticon / "generated" / "w1" / "cut_01.jpg").write_bytes(b"jpg")
    (emoticon / "00-로고.png").write_bytes(b"png")
    req = JobRequest.model_validate(REQUEST)
    md = build_storyboard_markdown(req, ["generated/w1/cut_01.jpg", "00-로고.png"])
    doc = parse_markdown(md, emoticon)
    assert doc.title == "물 마시기 습관"
    assert [c.image for c in doc.cuts] == ["generated/w1/cut_01.jpg", "00-로고.png"]
    assert doc.cuts[0].narration == "식사 30분 전에 물 한 잔! 포만감이 올라가요."


# ---------- image generation ----------

@respx.mock
def test_generate_image_retries_on_limit(tmp_path: Path):
    route = respx.get(url__startswith=imagegen.IMAGE_URL).mock(
        side_effect=[
            httpx.Response(402, json={"error": "limit"}),
            httpx.Response(503, json={"error": "busy"}),
            httpx.Response(200, content=b"\xff\xd8jpeg", headers={"content-type": "image/jpeg"}),
        ]
    )
    waits: list[float] = []
    with httpx.Client() as client:
        path = imagegen.generate_image(client, prompt="girl drinking water", out_path=tmp_path / "a.jpg", seed=1, sleep=waits.append)
    assert path.read_bytes() == b"\xff\xd8jpeg"
    assert route.call_count == 3 and waits == [12.0, 12.0]
    assert "kawaii" in str(route.calls.last.request.url)


@respx.mock
def test_generate_image_gives_up(tmp_path: Path):
    respx.get(url__startswith=imagegen.IMAGE_URL).mock(return_value=httpx.Response(402, json={"error": "limit"}))
    with httpx.Client() as client, pytest.raises(imagegen.ImageGenError):
        imagegen.generate_image(client, prompt="x", out_path=tmp_path / "a.jpg", seed=1, attempts=3, sleep=lambda _s: None)


@respx.mock
def test_scene_prompt_translates_korean_and_keeps_ascii_hint():
    respx.get(url__startswith=imagegen.TEXT_URL).mock(return_value=httpx.Response(200, text="a glass of water on a table"))
    with httpx.Client() as client:
        assert imagegen.scene_prompt(client, narration="물 한 잔", caption="물") == "a glass of water on a table"
        assert imagegen.scene_prompt(client, narration="물", caption="물", hint="girl with bottle") == "girl with bottle"


def test_generate_cut_images_falls_back_per_cut(tmp_path: Path):
    def image_fn(_client, *, prompt, out_path, seed):
        if "fail" in prompt:
            raise imagegen.ImageGenError("limit")
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_bytes(b"jpg")
        return out_path

    with httpx.Client() as client:
        results = imagegen.generate_cut_images(
            client,
            cuts=[("a", "a", "ok one"), ("b", "b", "fail two")],
            out_dir=tmp_path,
            seed_base=0,
            image_fn=image_fn,
        )
    assert results[0].path == tmp_path / "cut_01.jpg"
    assert results[1].path is None and "limit" in (results[1].error or "")


# ---------- web worker + API ----------

def _fake_images(_client, *, cuts, out_dir, seed_base, on_progress):
    results = []
    for i, _cut in enumerate(cuts, start=1):
        if i == 2:
            result = imagegen.GeneratedImage(index=i, path=None, prompt="p", error="limit")
        else:
            path = out_dir / f"cut_{i:02d}.jpg"
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes((ROOT / "emoticon" / "03-건강한 식단 시작.png").read_bytes())
            result = imagegen.GeneratedImage(index=i, path=path, prompt="p")
        results.append(result)
        on_progress(i, result)
    return results


def _manager(project_copy: Path, world: FakeWorld) -> JobManager:
    cfg = AppConfig(api_key="k", project_root=project_copy, jobs_root=project_copy / "jobs", output_path=None)
    deps = WorkerDeps(make_services=lambda _cfg, _client: world.services(), generate_images=_fake_images, run=run_job)
    return JobManager(cfg, deps)


def test_worker_runs_existing_pipeline(project_copy: Path):
    world = FakeWorld()
    # FakeWorld's transcript matches sample.md, so feed the sample cuts through the web form.
    from md2short.storyboard import parse_file

    sample = parse_file(project_copy / "sample.md", project_copy / "emoticon")
    req = JobRequest(title=sample.title, cuts=[{"narration": c.narration, "caption": c.caption} for c in sample.cuts])
    manager = _manager(project_copy, world)
    from md2short.web.jobs import WebJob

    web_job = WebJob(web_id="w_test", request=req)
    manager.jobs["w_test"] = web_job
    manager.process(web_job)

    assert web_job.stage == "done", web_job.error
    assert web_job.status == "qc_passed"
    assert web_job.progress == 100
    assert web_job.video_path is not None and web_job.video_path.is_file()
    assert [img["fallback"] for img in web_job.images] == [False, True, False, False, False]
    md = (project_copy / "jobs" / "_web_inputs" / "w_test.md").read_text(encoding="utf-8")
    assert "- 이미지: generated/w_test/cut_01.jpg" in md and "- 이미지: 00-로고.png" in md
    staged = world.render_requests[0].staged_files
    assert any(src.name == "cut_01.jpg" for src in staged.values())


def test_worker_reports_failure(project_copy: Path):
    world = FakeWorld(tts_error=RuntimeError("tts down"))
    manager = _manager(project_copy, world)
    from md2short.web.jobs import WebJob

    web_job = WebJob(web_id="w_fail", request=JobRequest.model_validate(REQUEST))
    manager.process(web_job)
    assert web_job.stage == "failed"
    assert "tts down" in (web_job.error or "")


def test_api_endpoints(project_copy: Path, monkeypatch):
    world = FakeWorld()
    manager = _manager(project_copy, world)
    monkeypatch.setattr(manager, "_ensure_worker", lambda: None)  # process synchronously below
    client = TestClient(create_app(manager))

    page = client.get("/")
    assert page.status_code == 200 and "MD2Short 숏폼 만들기" in page.text

    bad = client.post("/api/jobs", json={**REQUEST, "cuts": []})
    assert bad.status_code == 422

    created = client.post("/api/jobs", json=REQUEST)
    assert created.status_code == 200
    web_id = created.json()["web_id"]
    assert created.json()["stage"] == "queued"

    assert client.get(f"/api/jobs/{web_id}/video").status_code == 404
    assert client.get("/api/jobs/nope").status_code == 404
    assert client.get("/api/images/00-로고.png").status_code == 200
    assert client.get("/api/images/../sample.md").status_code == 404
    assert client.get("/api/images/..%2F..%2Fpyproject.toml").status_code == 404
    assert [j["web_id"] for j in client.get("/api/jobs").json()] == [web_id]
