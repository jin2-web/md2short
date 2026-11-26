# Plan: MD2Short v1 구현 계획

- Status: **executed 2026-11-26** (r3; 사용자 승인 후 구현, 리뷰 APPROVE — 기본 voice는 402로 cgSgspJ2msm6clMCkdW9 변경)
- Source spec: `.omc/specs/deep-interview-md2short-v1.md` (ambiguity 16%)
- Mode: RALPLAN-DR short, consensus

## 1. Requirements Summary
`uv run md2short run sample.md` → `sample.md`(`### N컷` + `나레이션`/`자막`/`이미지?`) 파싱 → TTS 보정 → ElevenLabs TTS(한 파일) → Scribe `words.json` → 컷 경계 정렬 → 이미지 cue → `props.json` → Remotion 파스텔 레이아웃 렌더 → `output/ret.mp4` + QC. ElevenLabs만 사용. 실사 모드·OpenAI·금융 기능·`clean` 제외 (spec §Non-Goals).

## 2. RALPLAN-DR Summary

### Principles
1. **words.json = 시간 SSOT** (AGENTS.md §3.2) — 컷 경계·프레임은 words.json + 실측 audio duration에서만 파생.
2. **레이어 분리** (AGENTS.md §3.1, §3.4) — 모든 시간/프레임 계산은 Python, Remotion은 props의 프레임 값을 그대로 사용(계산 금지). 자막은 Remotion만.
3. **결정론 + 오프라인 테스트 가능성** — 외부 호출은 어댑터 뒤, fixture로 대체 가능.
4. **최소 설치** — uv + node만.
5. **스펙 우선, 문서는 뒤따라 갱신**.

### Decision Drivers (top 3)
1. 실제 실행 QC 통과(±1000ms tail, ±100ms mp4 vs audio) — 타이밍 정확도
2. API 키 없이 pytest 통과 — 어댑터·계약 테스트 설계
3. Windows 10 + 미설치 도구 환경에서의 재현성

### Viable Options

**A. 컷 경계 결정**
- A1 (채택) **문자 정렬**: 컷별 TTS 입력 텍스트를 정규화해 이어붙인 문자열 ↔ Scribe 단어 정규화 문자열을 `SequenceMatcher(None, a, b, autojunk=False)`로 정렬 → 컷 경계 문자 위치를 단어 인덱스로 매핑.
  - Pros: 단일 오디오(자연스러운 억양), words.json 단일 SSOT 준수. Cons: Scribe 전사 편차(`2편`→"2편"/"이편", `로그아웃`→"log out") — 아래 snap 규칙과 테스트로 흡수.
- A2 **문장부호 boundary + 컷별 문장 수**: Scribe 구두점 하나만 어긋나도 이후 컷 전부 밀림 → 기각.
- A3 **컷별 TTS + Remotion `<Sequence><Audio/>` 배치** (+ ElevenLabs `previous_text`/`next_text`로 억양 연결): ffmpeg 없이 가능하고 정렬 리스크가 소거됨. 기각 근거는 **spec이 고정한 "단일 narration + Scribe words.json SSOT"(spec Constraints, AGENTS.md §3.2)와 충돌**하고, QC `sync_last_word_vs_audio`/`final_mp4_vs_audio`의 단일 오디오 전제가 깨지기 때문. 정렬 실패율이 실측에서 높으면 v2 재검토.
- A4 **TTS `/with-timestamps` 문자 타이밍**: 정확하지만 두 번째 시간 원천을 만듦 → SSOT 원칙 위반, v2 후보(교차검증용).

**B. 미디어 길이 측정**
- B1 (채택, 스파이크 조건부) Remotion 번들 ffprobe(`node_modules/.bin/remotion.cmd ffprobe`). Step 8.5에서 mp3·mp4 실측 성공 시 확정.
- B2 (fallback) mp3는 `mutagen`, mp4는 Remotion 번들 ffprobe 또는 `@remotion/renderer` `getVideoMetadata` Node 스크립트. B1 스파이크 실패 시 전환.
- B3 시스템 ffmpeg 설치 — 사용자 결정(R6)으로 배제.

**C. Remotion 호출**
- C1 (채택) CLI subprocess — `remotion/node_modules/.bin/remotion.cmd`를 직접 호출(npx 설치 프롬프트 회피), 인자는 ASCII 경로만, `--props=<file>`, timeout, `encoding="utf-8", errors="replace"`.
- C2 `@remotion/renderer` Node 스크립트 — 컷 5개 규모에서 이점 작음, Node 레이어 추가. v1 기각.

## 3. Target File Layout
```
short03/
├── pyproject.toml            # uv, python>=3.12; deps: typer, httpx, pydantic, python-dotenv, mutagen; dev: pytest, respx
├── .env (사용자 소유, 수정 금지)  .env.example  .gitignore  README.md
├── md2short/
│   ├── cli.py  config.py  schema.py  timeutil.py
│   ├── storyboard.py  tts_text.py  korean_numbers.py
│   ├── _retry.py  voice.py  transcript.py
│   ├── align.py  assets.py  plan.py
│   ├── media.py  render.py  qc.py  state.py  pipeline.py
├── remotion/
│   ├── package.json (remotion·@remotion/cli 정확한 버전 고정, 설치 시 최신 4.0.x 확정 후 기록)
│   ├── tsconfig.json  remotion.config.ts
│   ├── src/index.ts  Root.tsx  Short.tsx  theme.ts  types.ts
│   ├── src/components/{Header,CutVisual,CaptionBar,Opening}.tsx
│   └── public/fonts/Jua-Regular.ttf + OFL.txt   # 출처: github.com/google/fonts ofl/jua
├── tests/
│   ├── fixtures/{scribe_sample.json, props_sample.json(생성물), sample_tts_texts.json}
│   └── test_{storyboard,tts_text,align,assets,plan,retry,state,qc,cli,pipeline,contract}.py
```

## 4. Status → 필수 산출물 (state.py가 전이 시 존재 검증)
| 상태 | 전이 시점에 존재해야 하는 산출물 |
|---|---|
| created | `status.json`, `inputs/source.md` |
| scripted | `inputs/cuts.json`, `logs/tts_input.txt` |
| voiced | `audio/narration.mp3`, `logs/tts_response_meta.json` |
| transcribed | `transcripts/words.json`, `logs/scribe_raw.json` |
| planned | `edit/cut_spans.json`, `edit/props.json` |
| final_rendered | `edit/final.mp4`, `logs/render.log` |
| qc_passed / qc_failed | `qc_report.json`, `logs/qc_frames/cut_0N.png` ×N; qc_passed일 때만 `output/ret.mp4` |
| failed | `status.json.error`(단계, 예외 타입, 메시지) |

Exit code: 0 = qc_passed, 1 = 입력/env 오류(job 생성 전 또는 StoryboardError/AssetNotFound), 2 = 실행 중 예외 또는 **qc_failed**(qc_failed 시 `output/ret.mp4` 복사 안 함, `edit/final.mp4`는 보존).

## 5. Implementation Steps

**Step 0 — 환경 준비**
- `.env`: **파일이면 절대 수정·삭제·읽기 금지** (키 이름 존재만 `config.py`가 런타임에 검증). 디렉터리일 때만 비어 있음을 확인 후 교체.
- `.env.example`(`ELEVENLABS_API_KEY=`), `.gitignore`(`.env`, `jobs/`, `output/`, `remotion/node_modules`, `remotion/public/jobs`, `.venv`).
- `winget install astral-sh.uv` (실패 시 공식 `install.ps1`), `uv python install 3.12`. 확인: `uv --version`, `uv run python -V`.

**Step 1 — 스캐폴드 + schema + timeutil**
- `timeutil.ms_to_frames(ms) = round(ms * 30 / 1000)` 유일 변환 지점 (TS에는 변환 함수 없음 — 원칙 2).
- `schema.py`: Pydantic 모델, props는 `alias_generator=to_camel`로 camelCase 직렬화.

**Step 2 — storyboard 파서** → `inputs/source.md`, `inputs/cuts.json`
- `# 제목` 첫 H1, `### (\d+)컷`, `- 키: 값`. 표·`---`·`##` 섹션 무시. `StoryboardError(cut_index, field)`, `AssetNotFoundError`.

**Step 3 — tts_text** → `logs/tts_input.txt`
- 숫자+단위 규칙 표(테스트로 고정):
  | 입력 | 출력 | 규칙 |
  |---|---|---|
  | 30분 | 삼십 분 | 한자어 (분·초·편·일·년·kg·%) |
  | 2편 | 이 편 | 한자어 |
  | 한 잔 / 1잔 | 한 잔 | 고유어 (잔·개·시·가지·번·살), 1~99 |
  | 30개 | 서른 개 | 고유어 |
  | 100개 | 백 개 | 고유어 범위(1~99) 밖은 한자어 |
  | 5kg | 오 킬로그램 | 단위 읽기 사전 |
  | 연속 `!!`/문장 중 `!` | `.` | 쉼 평탄화 |
- 화면 자막(`자막` 필드)은 원문 유지. 컷별 tts_text 리스트 반환.

**Step 4 — _retry + voice + transcript**
- httpx timeout 60s, 429/5xx/timeout만 3회(0.5/1/2s). raw → `logs/tts_response_meta.json`, `logs/scribe_raw.json`.
- Scribe `type=="word"`만, 초→ms 반올림, 단조성 검증.

**Step 5 — align** → `edit/cut_spans.json`
- 정규화: NFC, 한글/영숫자만, 소문자. Scribe 숫자 전사 보정: 정규화 시 아라비아 숫자를 `korean_numbers`로 한자어 읽기 변환해 비교(“2편”↔“이편”).
- `SequenceMatcher(None, a, b, autojunk=False)`, `get_opcodes()`:
  - equal 블록 안 경계 → 대응 문자 위치의 단어.
  - replace/delete/insert 블록 안 경계 → **블록 끝 이후 첫 단어로 snap** (경계가 블록 안 어디든 동일 규칙, 결정론).
- CutSpan: 컷 i start = 경계 단어 start(첫 컷 0), end = 다음 컷 start(마지막 컷은 마지막 단어 end).
- 검증: 전체 ratio ≥ 0.8 **및** 컷별 매칭 문자 비율 ≥ 0.6, 경계 단조·비중첩·컷 길이 > 0 → 위반 시 `AlignmentError`(job failed, exit 2).
- 테스트: 완전 일치 / `2편`→"2편" / `로그아웃`→"log out" / 고유어 단위 `한 잔`↔Scribe "1잔" / 구두점·띄어쓰기 차이 / 경계가 replace 블록 내부.

**Step 6 — assets**
- `KEYWORDS` 사전(spec 초안), `AUTO_EXCLUDE = {00-로고, 01-다이아트성공기, 05-가벼운몸}`. 점수 = 매칭 키워드 수, 동점 시 파일명 오름차순, 없으면 `00-로고.png`.

**Step 7 — plan → `edit/props.json` (props SSOT)**
- `plan.py`가 staging 경로까지 결정: 이미지 → `jobs/<id>/cut_0N.png`, 오디오 → `jobs/<id>/narration.mp3`, 로고 → `jobs/<id>/logo.png` (모두 Remotion public 기준 상대경로, ASCII). `edit/props.json`이 정본이며 render는 이를 **그대로** staging에 복사(재작성 금지).
- `RenderProps{title, audioSrc, logoSrc, durationInFrames=ms_to_frames(audio_ms), openingFrames=45, cuts[{startFrame, endFrame, captionStartFrame, caption, imageSrc}], theme}`.
  - 선행: `media.duration_ms(narration.mp3)` 측정 후 build_props 호출(planned 전).
  - `captionStartFrame = min(max(startFrame, openingFrames), endFrame - 1)` — Python에서 계산, 자막 Sequence 길이 ≥ 1 보장(test_plan에 첫 컷 endFrame ≤ 45 케이스).
  - 렌더용 마지막 컷 `endFrame = durationInFrames` (CutSpan ms는 그대로; AC-7은 CutSpan 기준).
- 계약 테스트: `build_props(fixture)` → `tests/fixtures/props_sample.json` 생성/비교, Step 8의 `tsc`·still 검증이 같은 파일 사용.

**Step 8 — Remotion 프로젝트**
- `npm install` 정확 버전 고정, `npx --no-install remotion browser ensure`.
- `Short.tsx`: `<Audio src={staticFile(audioSrc)}>`, Header, cut별 `<Sequence from=startFrame durationInFrames=endFrame-startFrame>`(CutVisual: contain + scale 1.0→1.06, 8f fade) + caption `<Sequence from=captionStartFrame ...>`(spring pop-in), Opening(0~openingFrames). `calculateMetadata`로 durationInFrames. `staticFile()`은 Remotion에서만 호출.
- 폰트: Google Fonts 저장소에서 Jua-Regular.ttf + OFL.txt 다운로드해 `public/fonts/`.
- 확인: `npx --no-install tsc --noEmit`, `remotion still ... --props=tests/fixtures/props_sample.json`.

**Step 8.5 — 측정 스파이크 (B1 확정/폴백)**
- 고정 버전에서 `remotion.cmd ffprobe -v error -show_entries format=duration:stream=codec_type,width,height,r_frame_rate -of json <file>`을 mp3·mp4에 실측. stdout은 첫 `{`부터 파싱.
- 기준: mp4/mp3 모두 `format.duration` 사용(AAC priming 편차는 ±100ms 내 기대, 실측값 progress에 기록).
- 같은 스파이크에서 `remotion.cmd ffmpeg -ss 1.5 -i <mp4> -frames:v 1 out.png`(QC `cut_frames`용)도 실측.
- 실패 시 B2로 전환(mp3=mutagen; 프레임 추출 실패 시 `remotion still`로 대체하고 AC-12 근거에 명시).

**Step 9 — media + render**
- `render.render(job)`: `remotion/public/jobs/<id>/`에 props.json·narration.mp3·cut_0N.png·logo.png 복사 → `remotion.cmd render src/index.ts Short <abs>/edit/final.mp4 --props=<staged props> --codec=h264 --log=warn --overwrite`, cwd=`remotion/`, timeout 900s, 로그 `logs/render.log`. **try/finally로 staging 디렉터리 삭제**.

**Step 10 — state + qc + pipeline + cli**
- 상태 시퀀스 + §4 산출물 검증. 예외 → `failed` + error.
- QC:
  1. `sync_last_word_vs_audio` |audio − last_word_end| ≤ 1000ms
  2. `final_mp4_vs_audio` |mp4 − audio| ≤ 100ms
  3. `video_format`: ffprobe streams → width 1080, height 1920, r_frame_rate 30/1, audio stream 존재
  4. `cut_frames`: 컷마다 화면 중간 프레임 시간 `t = (captionStartFrame+endFrame)/2 / 30`에서 `remotion.cmd ffmpeg -ss t -i edit/final.mp4 -frames:v 1 logs/qc_frames/cut_0N.png` 추출 → 파일 존재·크기>0, qc_report에 `{cut, t_ms, expected_caption, expected_image}` 기록 (육안 검증 자료, AC-12)
  - 비용: TTS chars × $0.30/1K, STT sec × $0.40/h.
- `status <job_id>`: 상태·QC·비용 요약.
- 테스트: `test_cli`(AC-2/3 exit 1, 키 누락 exit 1), `test_pipeline`(respx로 TTS/Scribe 모킹 + render/media 함수 monkeypatch → 상태 시퀀스·산출물·AC-6 failed 경로·qc_failed exit 2).

**Step 11 — 실제 실행 E2E**
- `uv run md2short run sample.md` → AC-11~16 확인. `logs/qc_frames/*.png` 5장을 사용자에게 보여주고 각 컷의 기대 자막·이미지와 대조.
- 실제 `scribe_raw.json`을 `tests/fixtures/scribe_sample_real.json`으로 승격, align 회귀 테스트 추가.

**Step 12 — 문서 정리**
- `README.md`, `docs/architecture.md`(v1 구조·상태명 `scripted/voiced/transcribed/planned/final_rendered/qc_*`로 정합화, 금융/OpenAI/photo는 "v2/제외" 섹션), `docs/README.md`, `AGENTS.md`의 `OPENAI_API_KEY`를 v2 표시.
- 실패 발생 시 `memory/_daily/2026-11-26.md`에 수동 기록(AGENTS.md §5.4). 커밋은 사용자 요청 시에만, `docs/commit.md` 양식 준수.

## 6. Acceptance Criteria → Step 매핑
| AC | 검증 위치 |
|---|---|
| AC-1 | test_storyboard (Step 2) |
| AC-2, AC-3 | test_storyboard(예외) + test_cli(exit 1) (Step 10) |
| AC-4 | test_tts_text (Step 3) |
| AC-5 | test_transcript (Step 4) |
| AC-6 | test_retry + test_pipeline(failed + raw log) (Step 10) |
| AC-7 | test_align (Step 5) |
| AC-8 | test_assets (Step 6) |
| AC-9 | test_plan + test_contract (Step 7) |
| AC-10 | `tsc --noEmit` (Step 8) |
| AC-11, AC-13~16 | E2E (Step 11) |
| AC-12 | QC `video_format` + `cut_frames` + 사용자 육안 확인 (Step 10/11) |

## 7. Risks & Mitigations
| Risk | L | Mitigation |
|---|---|---|
| Scribe 전사 편차로 경계 오정렬 | 중 | 숫자 한글화 정규화, autojunk=False, replace-snap 규칙, 컷별 비율 검증, 실 응답 fixture 승격 |
| Remotion 번들 ffprobe의 mp3 미지원/출력 오염 | 중 | Step 8.5 스파이크, `{` 파싱, B2 폴백 |
| npx 설치 프롬프트로 hang | 중 | `.bin/remotion.cmd` 직접 호출 + timeout |
| `.cmd` 인자 특수문자 | 낮 | 모든 경로 ASCII(job id, cut_0N.png), props는 파일로 |
| 한글 파일명 staticFile 인코딩 | 중 | staging 시 ASCII rename |
| staging 누적으로 번들 비대 | 중 | try/finally 삭제 |
| Chrome Headless Shell 다운로드 | 높 | Step 8 `browser ensure` |
| 꼬리 무음 구간 빈 화면 | 낮 | 마지막 컷 endFrame = durationInFrames |
| `.env` 키 손상 | 중 | Step 0 파일 보존 규칙 |

## 8. Verification Steps
1. `uv run pytest -q` (네트워크 없이 전체 통과)
2. `cd remotion && npx --no-install tsc --noEmit`
3. `remotion.cmd still src/index.ts Short out.png --props=../tests/fixtures/props_sample.json --frame=100`
4. `uv run md2short run sample.md` → exit 0, `qc_report.json` 4 checks pass, `status.json`=`qc_passed`
5. `logs/qc_frames/cut_01..05.png` 육안 확인
6. `uv run md2short status <id>`

## 9. ADR
- **Decision**: Python(uv) 오케스트레이터 + Remotion CLI subprocess(`.bin/remotion.cmd`), 단일 TTS + Scribe words.json 문자 정렬 기반 컷 경계, 모든 프레임 계산은 Python, Remotion 번들 ffprobe(스파이크 조건부).
- **Drivers**: QC 타이밍 정확도, 오프라인 테스트, Windows 최소 설치.
- **Alternatives considered**: A2(구두점 카운트), A3(컷별 TTS + Sequence Audio), A4(with-timestamps), B2(mutagen), B3(시스템 ffmpeg), C2(Node renderer API).
- **Why chosen**: spec이 고정한 단일 narration·words.json SSOT를 지키면서 억양이 자연스럽고 추가 설치가 없음. A3/A4는 SSOT 원칙과 충돌.
- **Consequences**: 정렬 로직이 최대 리스크 → 규칙 명문화 + 실데이터 회귀 테스트. 측정은 Remotion 번들 바이너리에 의존(폴백 준비).
- **Follow-ups**: v2 — photo 모드, `clean`, memory 자동화, with-timestamps 교차검증, 정렬 실패율 높을 시 A3 재검토, 키워드 사전 외부 파일화.

## Changelog
- r3: [Critic r2] Step 8.5에 ffmpeg 프레임 추출 실측 추가 / 고유어 단위 정렬 테스트 / captionStartFrame 클램프 / planned 전 audio 측정 순서 명시.
- r2: [Critic 1] `.env` 파일 보존 규칙 / [Critic 2, Arch 10] AC-12 실제 MP4 프레임 추출·ffprobe 스트림 검사, duration 기준 명시 / [Critic 3] 상태→산출물 표, 로그명 `render.log` 통일 / [Critic 4, Arch 1] `autojunk=False` / [Arch 2] replace 블록 snap 규칙 + 숫자 정규화 / [Critic 5, Arch 3] 마지막 컷 endFrame 연장 / [Arch 4] `captionStartFrame` Python 계산 / [Critic 6, Arch 8] props SSOT·staging 경로를 plan.py에서 결정 / [Critic 7] 계약 테스트·props fixture / [Critic 8] exit code·qc_failed 규칙·상태명 문서 정합화 / [Critic 9] AC 매핑 수정, test_pipeline 추가 / [Critic 10] 폰트 출처·버전 고정 / [Critic 11] tts_text 규칙표 / [Critic 12] memory 수동 기록·commit.md / [Arch 5] Step 8.5 측정 스파이크 + B2 폴백 / [Arch 6] `.bin/remotion.cmd`·timeout·utf-8 / [Arch 7] staging try/finally 정리 / [Arch 9] 실제 Scribe fixture 승격 / [Arch ADR] A3 기각 근거 정정, A4 추가.
