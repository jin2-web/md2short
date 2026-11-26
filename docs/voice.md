# Voice 설정

## 기본 Voice ID

v1 한국어 기본 voice는 ElevenLabs 기본 제공(premade) voice **Jessica**를 사용한다.

```text
cgSgspJ2msm6clMCkdW9
```

- 코드 기준: `md2short/schema.py` `DEFAULT_VOICE_ID`
- 모델: `eleven_multilingual_v2`, 출력 `mp3_44100_128`, 기본 `stability=0.5`, `similarity_boost=0.75`, `speed=1.0`(`--speed`로 0.7~1.2)
- 변경 방법: 실행 시 `--voice <voice_id>` 또는 `.env`에 `MD2SHORT_VOICE_ID=<voice_id>`

## 변경 이력

- 2026-11-26: 이전 기본값 `KskNcZKER6u1MvrjKobp`(음성 라이브러리 voice)는 ElevenLabs **무료 플랜에서 API로 호출하면 HTTP 402 `paid_plan_required`** 로 거부됨. 무료 플랜에서도 동작하는 premade voice로 교체. 유료 플랜이면 `--voice KskNcZKER6u1MvrjKobp`로 다시 쓸 수 있다.
- Jessica는 영어권 voice라 한국어 억양이 다소 어색할 수 있다. 품질을 높이려면 한국어 voice(유료 라이브러리 또는 직접 복제한 voice)를 `MD2SHORT_VOICE_ID`로 지정한다.
