# MD2Short

`### N컷` 형식의 마크다운 대본 1개를 9:16 한국어 숏폼 MP4로 만드는 로컬 CLI.

- 음성: ElevenLabs TTS (`나레이션`을 한 파일로 읽음) → Scribe 단어 타임스탬프(`words.json`, 시간 기준)
- 화면: Remotion 파스텔 레이아웃 — 상단 로고·제목, 가운데 컷 이미지(`emoticon/`), 하단 컷 `자막` 한 줄, 시작 1.5초 제목 오프닝
- 결과: `output/ret.mp4` + `jobs/<job_id>/` 산출물·로그·QC 리포트

## 준비 (Windows 10 기준)

필요한 도구는 **uv**와 **Node.js 18+** 뿐이다. 시스템 ffmpeg는 필요 없다(Remotion 내장 ffprobe/ffmpeg 사용).

```powershell
winget install --id astral-sh.uv -e      # 새 터미널을 열어 PATH 반영
uv python install 3.12
uv sync                                   # Python 의존성
cd remotion; npm install; npx --no-install remotion browser ensure; cd ..
```

`.env` 파일을 만들고 ElevenLabs 키를 넣는다(`.env.example` 참고, 커밋 금지).

```text
ELEVENLABS_API_KEY=...
```

## 실행

```powershell
uv run md2short run sample.md             # → output/ret.mp4
uv run md2short status <job_id>           # 상태·QC·비용 요약
```

| 옵션 | 기본값 | 설명 |
| --- | --- | --- |
| `--voice`, `-v` | `cgSgspJ2msm6clMCkdW9` (docs/voice.md) | ElevenLabs voice id. `.env`의 `MD2SHORT_VOICE_ID`로도 지정 |
| `--speed` | `1.0` | TTS 속도 0.7~1.2 |
| `--jobs-root` | `jobs` | job 산출물 루트 |
| `--output`, `-o` | `output/ret.mp4` | QC 통과 시 복사할 경로. 빈 문자열이면 복사 안 함 |

종료 코드: `0` QC 통과 / `1` 입력·환경 오류(마크다운 형식, 이미지 없음, 키 없음) / `2` 실행 중 실패 또는 QC 실패.

## 웹페이지로 만들기

```powershell
uv run md2short web                       # → http://127.0.0.1:8000 (Ctrl+C로 종료)
```

1. 제목과 컷(나레이션·자막·이미지 설명)을 입력하고 **영상 만들기**를 누른다. `예시 대본 불러오기`로 sample.md 내용을 채울 수 있다.
2. 컷마다 이미지를 자동 생성해 `emoticon/generated/<web_id>/cut_NN.jpg`로 저장한다(Pollinations.ai 무료 API, 키 없음).
   - 이미지 설명을 비우면 자막·나레이션을 무료 텍스트 API로 영어 프롬프트로 바꿔 쓴다. 영어로 직접 적으면 그대로 쓴다.
   - 무료 한도 초과(402/503)면 12초 간격으로 최대 8번 재시도하고, 끝내 실패한 컷은 `00-로고.png`로 대체한다. 이미지 오른쪽 아래에 pollinations.ai 워터마크가 들어간다.
   - `.env`에 `POLLINATIONS_API_KEY`를 넣으면 Bearer 토큰으로 함께 보낸다(한도 완화용).
3. 입력은 `jobs/_web_inputs/<web_id>.md`(`### N컷` + `- 이미지:`)로 저장된 뒤 CLI와 같은 `run_job` 파이프라인으로 렌더된다. 진행률·생성 이미지·QC 결과를 화면에서 보고 MP4를 재생·다운로드한다.

작업은 한 번에 하나씩 처리된다(무료 이미지 API와 렌더가 직렬). 작업 목록은 서버 메모리에만 있어 서버를 재시작하면 목록은 사라지지만, 영상과 산출물은 `jobs/`에 남는다. 3컷 기준 약 3~4분 걸린다(대부분 이미지 대기 시간).

## 입력 형식

```markdown
# 뱃살 로그아웃 2편: 물과 간식 루틴

### 1컷
- 나레이션: 배고픈 게 아니라 목마른 거라고요? ...   ← 음성으로 읽음 (필수)
- 자막: 목마름을 배고픔으로 착각하지 마요!          ← 하단에 표시 (필수)
- 이미지: 03-건강한 식단 시작.png                    ← emoticon/ 파일 (선택)
- 길이: 4초                                          ← 참고값, 무시됨
```

- `이미지`가 없으면 나레이션·자막 키워드로 고르고(`md2short/assets.py` `KEYWORDS`), 맞는 게 없으면 `00-로고.png`.
- `01-다이아트성공기.png`(모음 시트), `05-가벼운몸.png`(비포/애프터)는 자동 선택에서 제외되며 직접 지정할 때만 쓰인다.
- 숫자는 음성에서만 한글로 읽힌다(`30분`→`삼십 분`, `1잔`→`한 잔`). 화면 자막은 원문 그대로.

## 테스트

```powershell
uv run pytest -q                          # API 키 없이 실행 (ElevenLabs 응답은 fixture)
cd remotion; npx --no-install tsc --noEmit
```

## 산출물 (`jobs/<job_id>/`)

| 경로 | 내용 |
| --- | --- |
| `status.json` | 상태 전이 기록 (`created → scripted → voiced → transcribed → planned → final_rendered → qc_passed/qc_failed`, 실패 시 `failed`) |
| `inputs/source.md`, `inputs/cuts.json` | 원본, 컷 파싱 결과(TTS 텍스트·선택 이미지 포함) |
| `audio/narration.mp3`, `transcripts/words.json` | 음성, 단어 타임스탬프(시간 단일 진실원) |
| `edit/cut_spans.json`, `edit/props.json`, `edit/final.mp4` | 컷 경계(ms), Remotion props(프레임), 렌더 결과 |
| `logs/` | `tts_input.txt`, `tts_response_meta.json`, `scribe_raw.json`, `render.log`, `events.jsonl`, `qc_frames/cut_NN.png`, 실패 시 `<stage>_error_response.txt` |
| `qc_report.json` | 싱크·길이·영상 형식·컷 프레임 QC, 비용 추정 |

설계 원칙은 `AGENTS.md`, 시스템 설계는 `docs/architecture.md` §0(v1 구현 기준)을 본다.
