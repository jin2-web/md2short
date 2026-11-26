"""Data models shared across layers. RenderProps is the Python <-> Remotion contract."""

from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field
from pydantic.alias_generators import to_camel

# docs/voice.md: ElevenLabs premade "Jessica" — usable on the free tier via API.
# The former library voice KskNcZKER6u1MvrjKobp needs a paid plan (HTTP 402 paid_plan_required).
DEFAULT_VOICE_ID = "cgSgspJ2msm6clMCkdW9"
TTS_MODEL_ID = "eleven_multilingual_v2"
STT_MODEL_ID = "scribe_v1"
STT_LANGUAGE = "kor"


class Cut(BaseModel):
    index: int
    narration: str
    caption: str
    image: str | None = None


class SourceDoc(BaseModel):
    title: str
    cuts: list[Cut]


class Word(BaseModel):
    text: str
    start_ms: int
    end_ms: int


class WordsDoc(BaseModel):
    language: str = "ko"
    words: list[Word]


class CutSpan(BaseModel):
    index: int
    start_ms: int
    end_ms: int
    caption: str
    image: str
    match_ratio: float = Field(ge=0.0, le=1.0)


class CamelModel(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)


class Theme(CamelModel):
    background: str = "#FFF4EC"
    panel: str = "#FFFFFF"
    accent: str = "#7BC67E"
    header_bg: str = "#FFE3D3"
    caption_bg: str = "#FFFFFF"
    caption_text: str = "#3B3B3B"
    highlight: str = "#FF8A65"
    font_family: str = "Jua"


class PropsCut(CamelModel):
    index: int
    start_frame: int
    end_frame: int
    caption_start_frame: int
    caption: str
    image_src: str


class RenderProps(CamelModel):
    title: str
    audio_src: str
    logo_src: str
    duration_in_frames: int
    opening_frames: int
    cuts: list[PropsCut]
    theme: Theme = Field(default_factory=Theme)


class JobStatus(StrEnum):
    CREATED = "created"
    SCRIPTED = "scripted"
    VOICED = "voiced"
    TRANSCRIBED = "transcribed"
    PLANNED = "planned"
    FINAL_RENDERED = "final_rendered"
    QC_PASSED = "qc_passed"
    QC_FAILED = "qc_failed"
    FAILED = "failed"
