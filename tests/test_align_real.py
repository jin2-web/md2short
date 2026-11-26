"""Regression: alignment against a real ElevenLabs Scribe response for sample.md.

Fixture captured from job sf_20261126_9c7909 (voice cgSgspJ2msm6clMCkdW9). Scribe wrote
"2편" and "30분" as digits; digit normalization must keep every cut ratio at 1.0.
"""

from __future__ import annotations

import json
from pathlib import Path

from md2short.align import align_cuts
from md2short.transcript import normalize_words
from tests.conftest import SAMPLE_TTS_TEXTS

FIXTURE = Path(__file__).resolve().parent / "fixtures" / "scribe_sample_real.json"


def test_real_scribe_alignment():
    words = normalize_words(json.loads(FIXTURE.read_text(encoding="utf-8"))).words
    spans = align_cuts(words, SAMPLE_TTS_TEXTS, [f"c{i}" for i in range(5)], [f"i{i}" for i in range(5)])
    assert [(s.start_ms, s.end_ms) for s in spans] == [
        (0, 6660),
        (6660, 12240),
        (12240, 17560),
        (17560, 23560),
        (23560, 28920),
    ]
    assert all(s.match_ratio == 1.0 for s in spans)
