"""Runtime configuration: .env loading and project paths."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv

from md2short.errors import ConfigError
from md2short.schema import DEFAULT_VOICE_ID

PROJECT_ROOT = Path(__file__).resolve().parent.parent


@dataclass(frozen=True)
class AppConfig:
    api_key: str
    voice_id: str = DEFAULT_VOICE_ID
    speed: float = 1.0
    project_root: Path = PROJECT_ROOT
    jobs_root: Path = field(default_factory=lambda: PROJECT_ROOT / "jobs")
    output_path: Path | None = field(default_factory=lambda: PROJECT_ROOT / "output" / "ret.mp4")

    @property
    def emoticon_dir(self) -> Path:
        return self.project_root / "emoticon"

    @property
    def remotion_dir(self) -> Path:
        return self.project_root / "remotion"


def load_api_key(env_file: Path | None = None) -> str:
    """Load ELEVENLABS_API_KEY from .env (never printed). Raises ConfigError when missing."""
    path = env_file or PROJECT_ROOT / ".env"
    if path.exists() and not path.is_file():
        raise ConfigError(f"{path} 가 파일이 아닙니다. `.env` 파일에 ELEVENLABS_API_KEY=... 를 적어 주세요.")
    load_dotenv(path, override=False)
    key = os.environ.get("ELEVENLABS_API_KEY", "").strip()
    if not key:
        raise ConfigError("ELEVENLABS_API_KEY 가 설정되지 않았습니다. `.env` 파일을 확인하세요 (.env.example 참고).")
    return key


def default_voice_id() -> str:
    return os.environ.get("MD2SHORT_VOICE_ID", "").strip() or DEFAULT_VOICE_ID
