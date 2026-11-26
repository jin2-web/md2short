# Deep Interview Spec: MD2Short v1 — 컷 대본 마크다운 → 9:16 다이어트 숏폼 MP4

## Metadata
- Interview ID: di-md2short-20261126
- Rounds: 6 (+ Round 0 topology)
- Final Ambiguity Score: 16.0%
- Type: brownfield (문서만 존재, 코드 없음)
- Generated: 2026-11-26
- Threshold: 0.2
- Threshold Source: default
- Initial Context Summarized: yes (docs/*.md, AGENTS.md, sample.md, emoticon/ 요약)
- Status: PASSED — **pending approval**

## Clarity Breakdown
| Dimension | Score | Weight | Weighted |
|-----------|-------|--------|----------|
| Goal Clarity | 0.85 | 0.35 | 0.298 |
| Constraint Clarity | 0.88 | 0.25 | 0.220 |
| Success Criteria | 0.80 | 0.25 | 0.200 |
| Context Clarity | 0.82 | 0.15 | 0.123 |
| **Total Clarity** | | | **0.840** |
| **Ambiguity** | | | **0.160** |

## Topology
| Component | Status | Description | Coverage / Deferral Note |
|-----------|--------|-------------|--------------------------|
| 입력 파싱 | active | `### N컷` 마크다운 → 컷별 나레이션/자막/이미지 | AC-1~3 |
| 음성 | active | TTS 보정 → ElevenLabs TTS → Scribe → `words.json` | AC-4~6 |
| 편집 계획 | active | 컷 경계 snap, 이미지 cue, 오프닝 → `props.json` | AC-7~9 |
| 렌더링 | active | Remotion 파스텔 레이아웃 1080×1920 MP4 | AC-10~12 |
| QC·Job 관리 | active | status.json, qc_report.json, CLI `run`/`status` | AC-13~16 |
| 실사(photo) 모드 | deferred | gpt-image-2 컷별 이미지 | 2026-11-26 사용자 확인: v1은 이모티콘 PNG만 사용 |

## Goal
`uv run md2short run sample.md` 한 줄로, `sample.md` 형식의 컷 대본 마크다운을 읽어 **나레이션은 ElevenLabs 음성으로, 컷별 `자막` 한 줄은 하단 띠에, 컷 이미지는 `emoticon/` PNG로** 합성한 1080×1920 30fps 한국어 숏폼 MP4를 `output/ret.mp4`로 만든다. 모든 시간은 실제 TTS 오디오와 Scribe `words.json`이 기준이다.

## Constraints
- **입력 형식 (sample.md 기준)**: `# 제목` 1개 + `### N컷` 블록. 블록 필드는 `- 나레이션:`(필수, TTS), `- 자막:`(필수, 화면 표시), `- 길이:`(선택, 참고값 — 무시), `- 이미지:`(선택, `emoticon/` 내 파일명). 상단 메타 표·장면 요약 표는 무시. `### N컷`이 하나도 없으면 exit 1 + 명확한 오류.
- **이미지 선택 우선순위**: ① `- 이미지:` 지정 파일(없는 파일이면 exit 1) → ② 나레이션+자막 키워드 사전 매칭(가장 많이/구체적으로 매칭된 항목, 동점 시 파일명 순) → ③ `00-로고.png`. 결정론적.
- **외부 API**: ElevenLabs만 사용 (TTS `eleven_multilingual_v2`, Scribe `scribe_v1`, `language_code=kor`). 기본 voice `KskNcZKER6u1MvrjKobp` (docs/voice.md; architecture §5.2의 다른 id보다 voice.md 우선). 429/5xx/timeout 3회 재시도(0.5/1/2s). 원본 응답은 `logs/`에 저장.
- **시크릿**: `ELEVENLABS_API_KEY`는 `.env` **파일**에서만 로드. 없으면 exit 1. 현재 `short03/.env`는 빈 **디렉터리**이므로 구현 첫 단계에서 제거 후 파일로 교체(+ `.gitignore`에 `.env`). `.env.example` 제공.
- **TTS 텍스트 보정**: 음성 입력만 보정, 화면 자막은 원문 유지. 숫자+단위 한글 읽기(`30분`→`삼십 분`, `2편`→`이 편`), 연속 느낌표 평탄화. 보정 결과는 `logs/tts_input.txt`.
- **컷 경계**: 컷별 나레이션을 이어 붙여 한 번에 TTS. `words.json` 단어열을 컷 나레이션 정규화 텍스트(공백·구두점 제거)의 누적 글자 수에 정렬해 컷 시작/끝 ms를 결정. 시간 추정 금지.
- **레이어 분리 (AGENTS.md §3)**: Python=판단·props 생성, Remotion=props대로 렌더만. 자막은 Remotion만 합성, ffmpeg 자막 burn-in 금지. ms↔frame 변환은 단일 헬퍼(Python·TS 각 1개, 동일 규칙 `round(ms*30/1000)`).
- **렌더 레이아웃 (파스텔)**: 상단 띠 = `00-로고.png` + 문서 제목 / 가운데 = 컷 이미지 카드 contain + 완만한 Ken Burns zoom / 하단 띠 = 컷 `자막` 한 줄, 크고 둥근 글씨, 컷 전환 시 pop-in / 컷 전환 짧은 페이드 / 시작 1.5s 제목 오프닝 오버레이(오디오는 처음부터 재생, 자막 첫 컷도 오프닝 이후 노출) / 색·글꼴은 단일 theme 설정 / 무료 한글 글꼴(Pretendard 또는 Jua, OFL)을 레포에 포함.
- **환경**: uv만 설치(Python 3.12는 uv가 관리). 시스템 ffmpeg 미설치 — 길이 측정은 `npx remotion ffprobe`. Remotion은 npm으로 설치(`remotion/`). Windows 10에서 동작(심볼릭 링크 대신 copy staging).
- **산출물**: `jobs/<job_id>/`(job_id = `sf_YYYYMMDD_<6hex>`): `inputs/source.md`, `inputs/cuts.json`, `audio/narration.mp3`, `transcripts/words.json`, `edit/props.json`, `edit/final.mp4`, `logs/`, `status.json`, `qc_report.json`. 최종 복사본 `output/ret.mp4`(`-o`로 변경 가능).
- **상태 머신**: `created → scripted → voiced → transcribed → planned → final_rendered → qc_passed|qc_failed`, 실패 시 `failed`(+ 사유). 모든 전이를 `status.json`에 기록.

## Non-Goals
- 실사(photo) 모드, gpt-image-2
- OpenAI 대본 생성·`script_engine`·`_looks_korean` 가드 (OPENAI_API_KEY 불필요)
- "X월 X일 데이브리핑" 오프닝, 금융 숫자 카드(코스피·S&P·%), `numeric_display` 약어 복원
- 단어 단위 카라오케 자막
- `clean` 명령, `memory/` 디렉터리 자동화, 부분 재렌더링, BGM, SNS 업로드, 다국어
- 시스템 ffmpeg/pnpm 설치

## Acceptance Criteria
**자동 테스트 (pytest, API 키 없이 통과, ElevenLabs 응답은 fixture)**
- [ ] AC-1 `sample.md` 파싱 → 제목 "뱃살 로그아웃 2편: 물과 간식 루틴", 컷 5개, 각 컷 나레이션·자막 원문 일치, `길이` 무시.
- [ ] AC-2 `### N컷` 없는 마크다운, 나레이션/자막 누락 컷 → 명확한 오류(CLI exit 1).
- [ ] AC-3 `- 이미지:` 지정 시 해당 파일 사용, 존재하지 않는 파일명 → exit 1.
- [ ] AC-4 TTS 보정: `30분`→`삼십 분`, `2편`→`이 편`; 화면 자막 텍스트는 변경되지 않음.
- [ ] AC-5 Scribe fixture → `words.json` ms 정수, 단조 증가.
- [ ] AC-6 ElevenLabs 429/5xx 모킹 시 3회 재시도 후 실패하면 status `failed` + 원본 응답 로그.
- [ ] AC-7 fixture words로 컷 경계 계산 → 5개 구간이 겹치지 않고 연속, 첫 시작 ≥ 0, 마지막 끝 = 마지막 단어 end.
- [ ] AC-8 `이미지:` 없는 sample.md 컷에서 키워드 매칭이 결정론적(2회 실행 결과 동일), 매칭 없음 → `00-로고.png`.
- [ ] AC-9 `props.json`이 스키마(제목, 오디오 경로, durationInFrames, cuts[{startFrame, endFrame, caption, image}], openingFrames, theme) 검증 통과.
- [ ] AC-10 Remotion `npx tsc --noEmit` 통과.

**실제 실행 (`.env`에 ElevenLabs 키, `uv run md2short run sample.md`)**
- [ ] AC-11 exit 0, `output/ret.mp4`와 `jobs/<id>/` 필수 산출물 전부 존재.
- [ ] AC-12 MP4 1080×1920, 30fps, 오디오 포함; 화면에 컷 5개 이미지와 자막 5줄이 순서대로 노출(프레임 샘플 스냅샷으로 확인).
- [ ] AC-13 QC `sync_last_word_vs_audio` ±1000ms 통과.
- [ ] AC-14 QC `final_mp4_vs_audio` ±100ms 통과.
- [ ] AC-15 `qc_report.json`에 ElevenLabs TTS/STT 비용 추정 포함, `status.json` 최종 `qc_passed`.
- [ ] AC-16 `uv run md2short status <job_id>`가 상태·QC 결과·비용 요약 출력.

## Assumptions Exposed & Resolved
| Assumption | Challenge | Resolution |
|------------|-----------|------------|
| 자막 = 내레이션 (PRD/architecture) | sample.md는 나레이션/자막 분리 | sample.md 형식 채택: 음성=나레이션, 화면=컷별 자막 한 줄 |
| 호랑이 60종 / girl_cat 6종 이미지 | 실제 asset은 emoticon/ 14종(제목 박힌 카드) | `- 이미지:` 직접 지정 + 키워드 자동 + 로고 fallback |
| OpenAI가 대본 생성 | 나레이션이 이미 완성됨 | OpenAI 전부 제외, 컷 형식 아니면 오류 |
| 금융 기능(데이브리핑, 숫자카드, 약어) 필요 | 금융 도메인 잔재 | 전부 제외, 문서 제목 오프닝으로 대체 |
| 검은 띠 + SeoulAlrim 레이아웃 | 다이어트 주제와 톤 불일치 | 파스텔 레이아웃 + 포함 가능한 무료 글꼴 |
| uv/ffmpeg/pnpm 설치됨 | 실제로 미설치 | uv만 설치, ffprobe는 Remotion 내장, npm 사용 |
| `.env`는 파일 | 현재 디렉터리로 생성됨 | 구현 첫 단계에서 파일로 교체 |

## Technical Context
- 코드 없음. 근거 문서: `AGENTS.md`(원칙), `docs/architecture.md`(파이프라인·모듈·CLI; 금융·OpenAI·photo 부분은 이 스펙이 우선), `docs/voice.md`(voice id), `docs/PRD.md`(다이어트 적용안).
- 구현 후 `docs/architecture.md`·`docs/README.md`·`README.md`를 이 스펙에 맞게 갱신 필요(문서 SSOT 규칙).
- 상위 `claude-book/CLAUDE.md`(Next.js 스택)는 이 하위 프로젝트에 적용하지 않음 — `short03/AGENTS.md` 우선. 단 `.env` 커밋 금지 규칙은 공통.
- emoticon/ 관찰: `01-다이아트성공기.png`는 여러 카드 모음 시트(1408×768 추정) → 자동 매칭 대상에서 제외 권장. `05-가벼운몸.png`는 Before/After 연출 → PRD §7 권고에 따라 자동 매칭 제외, 직접 지정 시에만 사용 (구현 시 사전으로 반영; 사용자 확인 안 된 가정).
- 키워드 사전 초안(구현 시 확정): 유혹·간식·과자·야식→`02-유혹을 이겨내기`, 식단·물·사과·토마토·식사→`03-건강한 식단 시작`, 운동·걷기·움직→`04-운동은 즐겁게`, 야채·채소→`04-음식은 야채로`, 습관·시작·성공→`02-다이아트성공기`, 독서·요리·산책·피크닉·취미→`06~11`.

## Ontology (Key Entities)
| Entity | Type | Fields | Relationships |
|--------|------|--------|---------------|
| SourceDoc | core | title, cuts | has many Cut |
| Cut | core | index, narration, caption, image?, planned_length(ignored) | belongs to SourceDoc; maps to CutSpan |
| EmoticonAsset | supporting | filename, keywords, auto_eligible | selected by Cut |
| Narration | core | tts_text, audio_path, duration_ms | built from Cut.narration |
| WordsDoc (words.json) | core (SSOT) | words[{text,start_ms,end_ms}] | from Narration via Scribe |
| CutSpan | core | start_ms, end_ms, caption, image | Cut aligned to WordsDoc |
| RenderProps (props.json) | core | title, cuts, opening, theme, durationInFrames | consumed by Remotion |
| Job | core | job_id, status, paths | owns all artifacts |
| QCReport | supporting | checks, cost | belongs to Job |

## Ontology Convergence
| Round | Entity Count | New | Changed | Stable | Stability Ratio |
|-------|-------------|-----|---------|--------|----------------|
| 1 | 6 | 6 | - | - | N/A |
| 2 | 7 | 1 | 0 | 6 | 86% |
| 3 | 9 | 2 | 0 | 7 | 78% |
| 4 | 9 | 1 | 0 | 8 | 89% |
| 5 | 9 | 0 | 1 | 8 | 100% |
| 6 | 9 | 0 | 0 | 9 | 100% |

## Interview Transcript
<details>
<summary>Full Q&A (Round 0 + 6 rounds)</summary>

### Round 0
**Q:** 구성요소 1~5 범위, 실사 모드는 다음 버전? **A:** 네, 1~5만.

### Round 1
**Q:** sample.md 형식(음성=나레이션, 화면=컷별 자막, 길이=참고값) 기준? **A:** 네. **Ambiguity:** 53%

### Round 2
**Q:** 컷별 `- 이미지:` 직접 지정 + 없으면 키워드 자동, 없으면 로고? **A:** 네. **Ambiguity:** 49%

### Round 3
**Q:** 완료 기준 = pytest(fixture) + 실제 키로 sample.md 실행·QC 2개 통과? 키 보유? **A:** 네, 두 단계 + 키 있음. **Ambiguity:** 37.5%

### Round 4 (Contrarian)
**Q:** OpenAI·데이브리핑·금융 숫자카드·약어 보정 제외? **A:** 네, 전부 빼기. **Ambiguity:** 26.75%

### Round 5
**Q:** 파스텔 레이아웃(로고+제목 / 카드+Ken Burns / 하단 자막 pop / 페이드 / 1.5s 오프닝 / 무료 글꼴)? **A:** 네. **Ambiguity:** 21.4%

### Round 6 (Simplifier)
**Q:** uv만 설치, ffprobe는 Remotion 내장, npm, CLI는 run·status만? **A:** 네, 최소 설치. **Ambiguity:** 16.0%
</details>
