"""Per-cut image generation with the free Pollinations.ai API (no key required).

Free-tier realities (measured 2026-11-26): frequent 402/503 "at its limit" responses,
a low-tier model and a watermark. We therefore retry with waits and fall back to the
logo image so a video is always produced. Setting POLLINATIONS_API_KEY sends it as a
Bearer token for higher limits.
"""

from __future__ import annotations

import os
import re
import time
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import quote

import httpx

from md2short.errors import MD2ShortError

TEXT_URL = "https://text.pollinations.ai/"
IMAGE_URL = "https://image.pollinations.ai/prompt/"
IMAGE_WIDTH = 768
IMAGE_HEIGHT = 1024

# Scene first (diffusion models weight early tokens most), then the shared style so every
# cut keeps the same character look as the existing emoticon set.
STYLE_SUFFIX = (
    ", cute pastel kawaii cartoon illustration, chibi girl with brown bob hair and green hoodie, "
    "soft pastel background, clean outlines, sticker style, no text"
)

_TRANSLATE_INSTRUCTION = (
    "Rewrite the following Korean short-video scene as ONE short English image prompt "
    "(max 25 words) describing what to draw. Output only the prompt.\n\nScene: "
)
_ASCII_PROMPT_RE = re.compile(r"^[\x20-\x7E]+$")


class ImageGenError(MD2ShortError):
    """Image generation failed after all retries."""


@dataclass(frozen=True)
class GeneratedImage:
    index: int
    path: Path | None  # None -> caller falls back to the logo
    prompt: str
    error: str | None = None


def _auth_headers() -> dict[str, str]:
    key = os.environ.get("POLLINATIONS_API_KEY", "").strip()
    return {"Authorization": f"Bearer {key}"} if key else {}


def scene_prompt(
    client: httpx.Client,
    *,
    narration: str,
    caption: str,
    hint: str = "",
    attempts: int = 3,
    wait_seconds: float = 6.0,
    sleep: Callable[[float], None] = time.sleep,
) -> str:
    """English subject for the image. ASCII hints are used as-is; otherwise translate (retried)."""
    hint = hint.strip()
    if hint and _ASCII_PROMPT_RE.match(hint):
        return hint
    source = hint or f"{caption} / {narration}"
    url = TEXT_URL + quote(_TRANSLATE_INSTRUCTION + source, safe="")
    for attempt in range(attempts):
        try:
            response = client.get(url, headers=_auth_headers(), timeout=60)
            text = response.text.strip().strip('"')
            if response.status_code == 200 and text and len(text) < 400 and not text.startswith("{"):
                return text
        except httpx.HTTPError:
            pass
        if attempt < attempts - 1:
            sleep(wait_seconds)
    return source  # untranslated Korean still yields a styled image, just less on-topic


def generate_image(
    client: httpx.Client,
    *,
    prompt: str,
    out_path: Path,
    seed: int,
    attempts: int = 8,
    wait_seconds: float = 12.0,
    sleep: Callable[[float], None] = time.sleep,
) -> Path:
    """Download one image to out_path (jpg). Retries on 402/429/5xx/timeouts."""
    url = IMAGE_URL + quote(prompt.rstrip(" .,") + STYLE_SUFFIX, safe="")
    params = {"width": IMAGE_WIDTH, "height": IMAGE_HEIGHT, "seed": seed, "nologo": "true", "model": "flux"}
    last_error = "unknown"
    for attempt in range(attempts):
        try:
            response = client.get(url, params=params, headers=_auth_headers(), timeout=150)
            content_type = response.headers.get("content-type", "")
            if response.status_code == 200 and content_type.startswith("image/") and response.content:
                out_path.parent.mkdir(parents=True, exist_ok=True)
                out_path.write_bytes(response.content)
                return out_path
            last_error = f"HTTP {response.status_code}: {response.text[:200]}"
            if response.status_code not in (402, 429) and response.status_code < 500:
                break
        except httpx.HTTPError as exc:
            last_error = f"{type(exc).__name__}: {exc}"
        if attempt < attempts - 1:
            sleep(wait_seconds)
    raise ImageGenError(f"이미지 생성 실패: {last_error}")


def generate_cut_images(
    client: httpx.Client,
    *,
    cuts: list[tuple[str, str, str]],
    out_dir: Path,
    seed_base: int,
    on_progress: Callable[[int, GeneratedImage], None] = lambda _i, _g: None,
    image_fn: Callable[..., Path] | None = None,
    prompt_fn: Callable[..., str] | None = None,
) -> list[GeneratedImage]:
    """Generate one image per (narration, caption, hint). Sequential (free tier = 1 at a time)."""
    image_fn = image_fn or generate_image
    prompt_fn = prompt_fn or scene_prompt
    results: list[GeneratedImage] = []
    for i, (narration, caption, hint) in enumerate(cuts, start=1):
        prompt = prompt_fn(client, narration=narration, caption=caption, hint=hint)
        out_path = out_dir / f"cut_{i:02d}.jpg"
        try:
            path = image_fn(client, prompt=prompt, out_path=out_path, seed=seed_base + i)
            result = GeneratedImage(index=i, path=path, prompt=prompt)
        except ImageGenError as exc:
            result = GeneratedImage(index=i, path=None, prompt=prompt, error=str(exc))
        results.append(result)
        on_progress(i, result)
    return results
