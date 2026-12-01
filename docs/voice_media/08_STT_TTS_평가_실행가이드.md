# STT·TTS 모델 평가 실행 가이드 (한국어·영어)

> 변경 요구사항(2026-11-26): 지원 언어 한국어·영어만 · 말과 텍스트로 대화 · STT·TTS 성능 평가 후 최고 모델 추천 · **캐릭터 목소리는 아직 만들지 않음**

## 한눈에 보기

| 순서 | 실행 파일 | 하는 일 | API | 결과 문서 |
|---|---|---|---|---|
| 0 | `scripts/eval_00_check.py` | 환경·녹음 파일 점검, 녹음자 성별 매핑 | 불필요 | `reports/00_환경점검.md` |
| 1 | `scripts/eval_01_stt.py` | 녹음 파일로 STT 5종 비교 | OpenAI | `reports/01_STT_평가결과.md` |
| 2 | `scripts/eval_02_tts.py` | 중립 문장으로 TTS 3종 비교 + 청취평가지 생성 | OpenAI | `reports/02_TTS_평가결과.md`, `reports/02_TTS_청취평가지.csv` |
| (팀) | 청취평가지 작성 | 블라인드 음성 듣고 1~5점 | — | 같은 CSV |
| 3 | `scripts/eval_03_report.py` | STT·TTS 종합 점수와 최종 추천 | 불필요 | `reports/03_종합평가_모델추천.md` |

모든 명령은 `voice_media` 폴더에서, 가상환경을 켠 상태(`(.venv)` 표시)로 실행합니다.

```powershell
.venv\Scripts\activate
Remove-Item Env:PYTHONPATH -ErrorAction SilentlyContinue
```

## 0단계: 환경 점검 (1분)

```powershell
python -m scripts.eval_00_check
```

- `data/recorders.json`이 자동으로 만들어집니다. 녹음자 이름 옆의 `unknown`을 `female` 또는 `male`로 고친 뒤 **다시 실행**합니다.
  ```json
  {"cjy": "female", "kms": "male"}
  ```
- 판정이 `✅ 다음 단계 진행 가능`이면 1단계로 갑니다.

## 1단계: STT 평가 (5~10분)

```powershell
python -m scripts.eval_01_stt
```

| 평가 대상 | 설명 |
|---|---|
| `gpt-transcribe` | OpenAI 신규 권장 모델 |
| `gpt-transcribe+kw` | 위 모델 + 게임 도메인 단어집(공포 영화, IPA, 넷플릭스 등)을 키워드 힌트로 전달 |
| `gpt-4o-transcribe` | 2027-02-26 종료 예정 |
| `gpt-4o-mini-transcribe` | 2027-02-26 종료 예정 |
| `whisper-1` | 2027-02-26 종료 예정 |

- 지표: 오류율(한국어 CER·영어 WER), 여성·남성·소음별 오류율, 키워드 재현율, 지연 p50·p95, 실패
- 종합 점수 = 언어별 [정확도 60 + 속도 25 + 키워드 15] × 성공률. 1·2위가 1점 미만이면 지원이 계속되는 모델을 우선
- 빠른 확인: `--limit 6` (앞 6개 파일만)

## 2단계: TTS 평가 (5~10분)

```powershell
python -m scripts.eval_02_tts --asr-model gpt-transcribe
```

- 대상: `tts-1`, `tts-1-hd`, `gpt-4o-mini-tts` · 평가용 목소리 `nova`, `onyx`(캐릭터 배정과 무관)
- 문장: `data/tts_eval_sentences.json` 언어별 8개(인사·질문·숫자·외래어/약어·감탄·긴 문장·공감·이름)
- 지표: 첫 음성 도착 시간(TTFB), 전체 생성 시간, 실시간 배율, 왕복 인식 오류율(생성 음성을 STT로 다시 받아써 발음 명료도 측정)
- `--asr-model`에는 1단계 추천 STT 모델을 넣습니다(기본 gpt-transcribe)

### 청취 평가 (팀원, 15분)

1. `samples\tts_eval\blind\` 폴더의 `B001`부터 순서대로 듣습니다(모델명은 숨겨져 있음, 36개)
2. `reports\02_TTS_청취평가지.csv`를 엑셀로 열어 `자연스러움(1-5)`, `발음 정확도(1-5)`, `평가자`를 채웁니다
3. 여러 명이 평가하면 행을 복사해 평가자 이름만 바꿔 추가합니다
4. **CSV 형식 그대로 저장**(다른 이름으로 저장 시 "CSV UTF-8")

## 3단계: 종합 추천 (1분)

```powershell
python -m scripts.eval_03_report
```

- 청취 점수가 없으면 TTS는 **잠정** 추천(명료도 50 + 속도 50)
- 청취 점수가 있으면 최종 추천(청취 40 + 명료도 30 + 속도 30)
- 결과 문서 맨 위의 `.env` 설정을 그대로 반영. STT가 `+kw`로 추천되면 `.env`에 `STT_KEYWORDS=on` 추가

## 결과물 위치

| 파일 | 내용 |
|---|---|
| `reports/00~03_*.md` | 단계별 결과 문서(팀 공유·D01 실측표에 복사) |
| `results/*.json` | 원본 수치(재집계용) |
| `samples/tts_eval/` | TTS 평가 음성(캐릭터 목소리 아님) |

`docs/examples_dryrun/`에 모의 실행으로 만든 결과 문서 예시가 있습니다. **수치는 의미 없고 형식 참고용**입니다.

## 자주 나는 문제

| 증상 | 해결 |
|---|---|
| `No module named scripts.eval_...` | `voice_media` 폴더에서 실행했는지, 파일이 `scripts`에 있는지 확인 |
| `OPENAI_API_KEY가 없습니다` | `.env` 확인 또는 `--dry-run`으로 동작만 확인 |
| `+kw` 변형만 전부 실패 | 키워드 파라미터 형식 차이 → 결과에서 제외하고 판단, 알려주시면 수정 |
| 청취 점수가 반영 안 됨 | CSV를 `blind_id` 열 이름 그대로 UTF-8 CSV로 저장했는지 확인 |
