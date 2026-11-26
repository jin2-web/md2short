"""Custom error hierarchy. Every failure surfaces as an MD2ShortError subclass."""

from __future__ import annotations


class MD2ShortError(Exception):
    """Base error for the pipeline."""


class UserInputError(MD2ShortError):
    """Errors caused by user input or environment setup (CLI exit 1)."""


class ConfigError(UserInputError):
    """Missing or invalid configuration such as an absent API key."""


class StoryboardError(UserInputError):
    """Invalid storyboard markdown."""

    def __init__(self, message: str, cut_index: int | None = None, field: str | None = None):
        self.cut_index = cut_index
        self.field = field
        super().__init__(message)


class AssetNotFoundError(UserInputError):
    """An image referenced by `- 이미지:` does not exist."""


class ExternalAPIError(MD2ShortError):
    """ElevenLabs call failed after retries."""

    def __init__(self, message: str, status_code: int | None = None, response_body: str | None = None):
        self.status_code = status_code
        self.response_body = response_body
        super().__init__(message)


class TranscriptError(MD2ShortError):
    """Scribe response could not be normalized into words.json."""


class AlignmentError(MD2ShortError):
    """Cut boundaries could not be aligned to words.json."""


class MediaError(MD2ShortError):
    """Duration probe or frame extraction failed."""


class RenderError(MD2ShortError):
    """Remotion render failed."""


class StateError(MD2ShortError):
    """Invalid job status transition or missing stage artifact."""


class JobFailedError(MD2ShortError):
    """A job failed after its directory was created (CLI exit 2)."""

    def __init__(self, job_id: str, stage: str, cause: BaseException):
        self.job_id = job_id
        self.stage = stage
        self.cause = cause
        super().__init__(f"[{job_id}] {stage} 단계 실패: {type(cause).__name__}: {cause}")
