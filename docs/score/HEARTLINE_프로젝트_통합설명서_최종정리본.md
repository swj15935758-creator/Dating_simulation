# HEARTLINE — 프로젝트 통합 설명서

**AI 음성 대화형 연애 시뮬레이션**

---

## 1. 프로젝트 개요

HEARTLINE은 AI 캐릭터와 음성 또는 텍스트로 자유롭게 대화하면서 관계를 발전시키는 연애 시뮬레이션이다. LLM의 대화 분석, AI Hub 공감 분류 모델, XGBoost 점수 예측 모델을 결합한다. 3개 에피소드, 총 15턴을 진행하고 최종 호감도·신뢰도로 관계 엔딩을 결정한다.

| 구분 | 구현 상태 |
|---|---|
| 게임 진행 | 3 EP × 5턴, 초기 20/20점, 실제 한국어 15턴 테스트 완료 |
| 프롬프트 | EP1 취향 학습 → EP2 기억·배려 → EP3 진심·관계 발전 적용 |
| AI 모델 | 공감 모델 1개 + XGBoost 4개, 보정 데이터 700개 재학습 |
| 전적 UI | My ♥ diary, 100점 종합점수, 캐릭터별 누적 분석 및 추이 |
| 다국어 | 한국어/영어 UI 및 대화 처리, 영어 레이더 라벨 잘림 수정 |
| 자동 테스트 | 이력 회귀 테스트 8개 통과 |
| 게임 설명서 | 로그인 후 설명서 표시 및 캐릭터 선택 이동 구현 |
| 미확인 | EP별 점수 가중치 적용 여부 |

### 1-1. 핵심 기능

- 회원가입·로그인, 캐릭터 및 언어 선택, 게임 진행과 플레이 이력 조회
- 음성 녹음, STT(음성 → 텍스트), 인식 결과 확인·수정, 텍스트 직접 입력
- 캐릭터 성격 및 이전 대화에 맞춘 LLM 응답 생성
- LLM 분석 6개 + 공감 모델 4개 + Python·게임 상태 3개 특징값 구성
- 캐릭터 유형별 XGBoost 모델을 활용한 호감도·신뢰도 변화량 예측
- TTS(텍스트 → 음성), 캐릭터별 목소리 및 감정 표현, 장면별 BGM
- 15턴 진행, 마지막 대사 확인 후 수동 에피소드 전환, 4종 엔딩 및 대화 이력 저장
- 엔딩 화면 진입 시 플레이 대화 기반 사용자 소통 유형 자동 분석
- **My ♥ diary**: 본인 완료 게임 이력, 평균 호감도·신뢰도·종합점수, 연인 비율, 최근 기록 및 플레이 상세
- AI 대화 분석: 전체 완료 게임 또는 선택 캐릭터의 누적 기록을 기반으로 대화 성향, 강점·개선점, 종합 분석 및 캐릭터별 게임 점수 추이 제공
- 한국어(`ko`) 및 영어(`en`) 선택, 다국어 캐릭터 소개, 영어 대화 분석용 한국어 번역, 선택 언어 DB 저장

### 1-2. 기술 스택

| 구분 | 기술 | 역할 |
|---|---|---|
| Frontend | Streamlit | 화면, 녹음, 입력 확인, 상태 갱신, 음성 재생 |
| Backend | Python, FastAPI, Pydantic, Uvicorn | API, 요청 검증, AI·DB 연동 |
| Database | PostgreSQL(Neon), psycopg | 사용자, 캐릭터, 게임 상태, 턴별 결과 저장 |
| LLM | OpenAI API (`OPENAI_MODEL`, 통합 설정 기본 `gpt-4.1-mini`) | 응답 생성, 대화 분석, 완료 게임 분석 |
| ML | XGBoost, pandas, joblib | 유형별 호감도·신뢰도 회귀 예측 |
| 공감 분석 | AI Hub 공감형 대화 기반 문자 TF-IDF + SGDClassifier 다중 레이블 모델 | 사용자 발화의 4개 공감 유형 분류 및 확률 반환 |
| Audio | OpenAI/Perso STT, OpenAI/Typecast TTS, NumPy, FFmpeg / imageio-ffmpeg | 음성 검사, 인식, 합성, 음높이 보정 |
| Media | Perso API 관련 모듈 | 선택적 실시간 STT 및 사전 미디어 더빙 제작 |
| Visualization | Altair, pandas, SVG | 점수 이력 선그래프, 대화 성향 레이더 차트 |
| 개발 관리 | Git, GitHub, PyCharm, PowerShell, DBeaver | 협업, 실행, DB 확인 |

### 1-3. 사용자 활용 가치 및 기대 효과

HEARTLINE은 연애 결과를 얻는 게임을 넘어 안전한 가상 상황에서 다양한 대화를 연습하고 자신의 소통 습관을 돌아볼 수 있는 서비스다.

| 활용 가치 | 사용자 경험 |
|---|---|
| 일상 대화 연습 | 첫 만남, 취향 질문, 관심 표현, 약속과 배려, 진심 전달을 자유롭게 연습 |
| 자기 성찰 | AI 대화 분석과 턴별 점수 변화로 어떤 표현이 게임 내 관계 형성에 영향을 주었는지 확인 |
| 다양한 성격 이해 | 안정형과 즉흥형 캐릭터에게 같은 표현을 사용해 반응 차이를 비교 |
| 영어 회화 연습 | 영어 모드에서 직접 말하고 STT 결과를 확인한 뒤 영어 NPC 답변과 TTS를 통해 듣기·말하기 및 상황별 표현을 반복 연습 |
| 개인별 성장 기록 | My ♥ diary와 캐릭터별 전적, 레이더 차트, 점수 추이를 통해 여러 플레이의 변화 비교 |
| 몰입형 엔터테인먼트 | 음성, 캐릭터, 배경, BGM과 자유 대화로 매번 다른 관계 전개 경험 |

**영어 모드 활용 예시:** 카페에서 취미 묻기 → 영화 취향 기억하기 → 저녁 식사와 가치관에 대해 영어로 대화하기. 인식된 문장을 직접 수정하고 NPC의 영어 응답을 듣고 다시 표현해 볼 수 있다. 영어 입력은 내부 분석용으로 한국어 번역되지만 원문과 영어 응답은 유지된다.

단, 전용 영어 교육 서비스처럼 발음·문법·CEFR 등급을 채점하는 기능은 구현되지 않았다. 실제 영어 15턴 전체 동작과 음성 재생은 별도 검증 대상이다. 관계 점수와 AI 피드백은 가상 캐릭터에 대한 게임 내 분석이며 현실의 연애 가능성, 성격, 심리 상태 또는 영어 실력을 객관적으로 평가하지 않는다. 반복 연습을 통한 학습 효과는 기대 효과이며 검증된 교육 성과가 아니다.

## 2. 전체 시스템 구조

```mermaid
flowchart TD
    U[사용자] --> UI[Streamlit Frontend]
    UI -->|녹음 파일| STT[FastAPI STT 라우터]
    STT --> CHECK[음성 사전 검사 및 선택한 STT]
    CHECK -->|후보 텍스트| UI
    UI -->|확정 텍스트| API[FastAPI 게임 라우터]
    DB[(Neon PostgreSQL)] -->|이전 대화 및 점수| API
    API --> LANG{선택 언어}
    LANG -->|한국어| ANALYZE[분석용 한국어 텍스트]
    LANG -->|영어| TRANS[한국어 번역]
    TRANS --> ANALYZE
    ANALYZE --> LLM2[LLM 사용자 발화 분석 6개]
    ANALYZE --> EMP[사용자 발화 공감 모델 4개]
    API --> PY[반복 횟수 및 이전 점수 3개]
    LLM2 --> F[13개 특징값]
    EMP --> F
    PY --> F
    F --> XGB[XGBoost 호감도 및 신뢰도 예측]
    XGB --> SCORE[반올림 및 변경 예정 점수 계산]
    SCORE --> LLM1[변경 예정 점수 기반 NPC 응답 생성]
    API -->|원문 및 선택 언어| LLM1
    LLM1 --> SAVE[점수 1회 반영 및 턴 저장]
    SAVE --> DB
    SAVE --> UI
    UI -->|NPC 음성 재생 요청| TTS[FastAPI TTS 라우터]
    DB -->|저장된 NPC 대사| TTS
    TTS -->|MP3 음성| UI
    UI -->|15턴 완료 후 결과 보기| END[엔딩 화면]
    END --> ANALYSIS[완료 게임 소통 유형 분석]
    ANALYSIS --> DB
    ANALYSIS --> END
    END --> DETAIL[플레이 상세]
    UI --> HISTORY[My diary 및 AI 대화 분석]
    DB --> HISTORY
    HISTORY --> CHART[전체 또는 캐릭터별 누적 분석과 점수 추이]
```

- Streamlit은 사용자와 상호작용하고, 실제 게임 처리 및 점수 계산은 FastAPI에서 수행한다.
- 통합 백엔드 포트는 `8000`, Streamlit은 기본 `8501`이다.
- 기존 `8765` 점수 서버 코드는 보존되어 있지만 현재 게임에서는 별도로 실행하지 않는다. `score_service.py`가 같은 프로세스에서 `score_server.py`의 예측 함수를 호출한다. 통합 실행 진입점은 `main.py`이다.
- DB가 게임의 영속적인 상태를 관리하고, Streamlit `session_state`는 화면 표시와 입력·재시도 상태를 관리한다.

## 3. 게임 기본 규칙

### 3-1. 진행 규칙

| 항목 | 규칙 |
|---|---|
| 전체 에피소드 | 3개 |
| 에피소드당 정식 대화 | 5턴 |
| 총 정식 대화 | 15턴 |
| 초기 호감도 / 신뢰도 | 각각 20점 |
| 누적 점수 범위 | 각각 0~100점 |
| 턴당 변화량 | 각각 -10~+10점 |
| 사용자 입력 | 공백 제거 후 1~200자 |
| 오프닝 대사 | 각 EP 시작 시 NPC가 먼저 말함. 정식 턴·점수 계산에서 제외 |
| 에피소드 전환 | 5턴, 10턴 완료 후 마지막 대사·음성 버튼 유지 → 다음 에피소드 버튼 → 기존 전환 화면 |
| 게임 종료 | 15턴 완료 시 엔딩 확정, 마지막 대사 확인 후 결과 보기 버튼으로 이동 |

호감도와 신뢰도는 독립적인 점수이다. 한쪽은 상승하고 다른 쪽은 하락할 수 있다. 점수가 낮아도 중도 탈락하지 않고 모든 에피소드를 진행한다. 새로운 EP로 이동해도 이전 대화 기록과 관계 점수는 유지된다.

### 3-2. 캐릭터 유형

| 유형 | 성격 및 응답 방향 |
|---|---|
| Type A — 안정형 | 차분하고 신중하며 신뢰·약속·진정성을 중요하게 여김. 관계를 천천히 형성하고 필요할 때 분명한 의견을 표현 |
| Type B — 즉흥형 | 밝고 자유로우며 새로운 경험·재미·개인의 취향을 중요하게 여김. 감정 표현과 반응이 적극적이지만 무조건 긍정적이지 않음 |

두 성격 유형에 남성·여성 캐릭터를 각각 구성해 총 4종을 선택할 수 있다. 내부 식별자는 `A_MALE`, `A_FEMALE`, `B_MALE`, `B_FEMALE`이다. 성별이 달라도 같은 유형이면 동일한 점수 모델 두 개를 사용한다. 캐릭터 이름은 DB 표시명을 우선하고, 상세 성격과 취향·말투는 `characters.py` 설정을 활용한다.

캐릭터 설정은 성격·가치관·선호 및 비선호·관계 스타일을 정의하며 나이 항목은 제외한다.

### 3-3. 에피소드 구성

| EP | 장소·상황 | 목표 | 정식 턴 |
|---|---|---|---|
| EP1 상대방 알아가기 | 종로 루프탑 카페, 첫 만남 | 취향·관심사 파악 | 1~5 |
| EP2 기억하고 배려하기 | 청계천에서 CGV 동대문으로 이동하며 영화 선택·예매 준비 | EP1에서 알게 된 취향과 약속 활용 | 6~10 |
| EP3 진심과 관계 발전 | 저녁 메뉴를 고르기 전 음식거리 | 진심 표현, 가치관·감정 존중 | 11~15 |

| 에피소드 | 고정 오프닝 (한국어) | 질문 지침 |
|---|---|---|
| EP1 | 안녕하세요. {캐릭터 이름}입니다. 날씨가 너무 좋네요. 저는 쉬는 날 주로 영화를 보는데 {사용자 이름}씨는 무엇을 하시나요? | 5턴 중 최소 2턴 질문 |
| EP2 | 오늘 무슨 영화를 보러갈까요? | EP1 기억을 활용한 질문 최소 3턴 |
| EP3 | 저녁은 뭘로 먹을까요? | EP1·EP2 기억 관련 질문 최대 2턴 |

각 오프닝은 정식 턴이 아니며 마지막 턴에는 새 질문을 하지 않는다. EP1은 영화·음식·취미·음악·관심사를 자연스럽게 다루고 이후 활용할 구체적인 취향 2~3개 공개를 권장한다. EP2는 실제 EP1 기록만 활용하고 정답을 먼저 말하거나 억지 기억력 시험을 하지 않는다. EP3는 실제 앞선 대화를 참고해 진심과 가치관을 표현하도록 유도하되 고백을 강제하지 않는다.

질문 수는 프롬프트 지침으로 관리한다. 대화 흐름·사실성·경계 존중이 우선이므로 요구 질문 횟수가 코드로 완전히 강제되는 것은 아니다. 마지막 턴은 질문 없이 마무리하며, 이후 전환 버튼으로 이동한다. 영어 선택 시 영어 오프닝 및 응답 지침을 사용한다.

### 3-4. 캐릭터별 취향 설정 예시

| 유형 | 영화 | 음식 | 음악 | 관심사 |
|---|---|---|---|---|
| A 남성 | 드라마·미스터리 | 한식·초밥 | 발라드·재즈 | 영화·독서·산책 |
| A 여성 | 로맨스·드라마 | 파스타·한식 | 어쿠스틱·발라드 | 영화·카페·독서 |
| B 남성 | 액션·SF | 매운 음식·고기 | 힙합·록 | 영화·여행·운동 |
| B 여성 | 코미디·애니메이션 | 떡볶이·디저트 | 팝·K팝 | 영화·사진·맛집 탐방 |

설정상 취향과 같은 의미의 유사 표현을 분석 프롬프트에서 고려한다. 단순한 단어 일치만으로 점수를 확정하지 않는다. 캐릭터의 실제 표시명은 DB를 우선한다.

## 4. LLM 대화 처리

### 4-1. 응답 생성과 분석 분리

LLM은 한 턴에서 서로 다른 두 역할을 수행한다. 분석을 먼저 수행하고 점수 예측 이후 NPC 응답을 생성한다.

1. **대화 분석**: 사용자의 현재 발언, 직전 NPC 발언(EP 첫 턴은 오프닝), 캐릭터 페르소나와 이전 대화 맥락을 참고하여 특징값 6개를 생성한다. 직전 NPC 발언은 맥락으로만 사용하며 평가 대상은 현재 사용자 발언이다.
2. **캐릭터 응답 생성**: 공감 모델 및 XGBoost의 점수 예측과 변경 예정 누적 점수까지 반영하여 NPC 대사를 생성한다. 응답 검증 후 실제 점수와 대화 이력을 한 번만 반영한다.

LLM은 게임의 최종 변화량을 직접 결정하지 않는다. 실제 변화량은 XGBoost가 예측한다. 분석 Temperature는 0.2, 응답 Temperature는 0.7로 구분한다. 코드 기본값은 `gpt-4.1-mini`이며 실제 실행 모델은 팀의 src/.env에서 OPENAI_MODEL로 지정한 값이다.

### 4-2. 프롬프트 구성

| 파일 (`src/backend/core/prompts/`) | 역할 |
|---|---|
| `system_prompt.py` | 캐릭터 역할, 공통 시스템 지침 |
| `response_prompt.py` | 성격별 말투, 응답 방향, 대화 제한 |
| `analysis_prompt.py` | 6개 특징값의 분석 및 JSON 출력 지침 |
| `prompt_builder.py` | 페르소나·대화 맥락·에피소드·최종 턴 규칙 결합 |

응답은 자연스러운 캐릭터 대사만 포함하며 내부 점수, 분석 기준, 프롬프트를 공개하지 않도록 지시한다. 무조건적인 동의, 반복적인 위로 문장, 억지 질문을 피하고 캐릭터의 취향·감정을 유지한다.

- 안정형은 신중하고 차분하게 의견과 경계를 표현하고, 즉흥형은 자유와 선택권을 중시하며 불편할 때 직접적으로 반응한다.
- 상대를 향한 욕설·무례와 단순 감탄사를 구분하고, 갈등 이후 무조건 용서하거나 호의적인 태도로 돌아가지 않도록 지시한다.
- 호감도와 신뢰도를 별도로 해석하고 0~9, 10~19, 20~39, 40~59, 60~79, 80~100 구간의 응답 지침을 적용한다. 이 구간은 엔딩 판정 기준과 별개이다.
- 분석 시 공감 표현이 필요한 상황이 아니면 `empathy`를 중립값 0.5로 평가할 수 있게 지시하고 비선호 요소가 없으면 `dislike_match`를 0으로 평가한다. 이전 갈등을 현재 발언의 잘못으로 중복 평가하지 않도록 한다.
- `prompt_builder.py`에서 공통 메시지 구성과 JSON 직렬화를 정리하고 오프닝·분석·응답의 목적을 구분한다. 대화 기억과 말투의 실제 일관성은 추가 검증 대상이다.

프롬프트에 EP별 목표와 질문 진행 정보를 함께 전달한다. `current_episode_turn`, `previous_episode_history`, `current_episode_history`, `question_progress`, 남은 질문 가능 턴을 활용한다. 물음표 기반 질문 수 집계는 근사치이며 기억 기반 질문인지는 문맥 판단이 필요하다. 실제 기록에 없는 취향이나 영화 관람 경험을 만들지 않도록 지시한다.

응답 JSON 형식:

```json
{"reply": "그 영화가 그렇게 좋았어요? 저는 마지막 장면이 특히 기억에 남았어요."}
```

`llm_service.py`는 JSON과 `reply`의 타입 및 빈 문자열 여부를 검증하고 대사를 최대 300자로 제한한다. 분석 JSON은 `features`의 6개 수치와 `reason` 문자열을 검증한다. 특징값은 숫자이며 0~1 범위인지 검사한다. GPT 호출 제한 시간은 40초, SDK 최대 재시도 설정은 1회이다. 영어 대화는 별도 처리 경로를 사용한다. `state["language"] == "en"`이면 `translation_service.py`의 분석용 번역으로 한국어 공감·대화 분석을 수행하고, NPC 응답은 원래 영어 대화 문맥과 영어 응답 지침을 사용한다. 원문 사용자 발언과 캐릭터 대사는 DB에 저장된다. 번역 결과 검증 실패 시 502를 반환하고 같은 발언으로 재시도한다. 실제 영문 대화 전체 실기동은 별도 테스트한다.

## 5. SCORE — 호감도·신뢰도 산정 (핵심)

### 5-1. 두 점수의 의미

| 구분 | 호감도(Affection) | 신뢰도(Trust) |
|---|---|---|
| 의미 | 관심, 호감, 연애적 친밀감 | 안정감, 진정성, 일관성 |
| 주요 판단 요소 | 취향 일치, 관심 표현, 적극적인 반응 | 공감, 이전 대화 기억, 배려, 진정성 |
| 하락 가능 요소 | 무관심, 비선호 행동, 반복 발언 | 약속 경시, 무성의한 반응, 맥락 불일치 |

표의 판단 요소는 특징값의 의미를 설명한 것이다. 특정 발언에 고정된 점수가 부여되는 규칙표가 아니라 모델이 특징값의 조합을 종합하여 예측한다.

### 5-2. 전체 점수 처리 순서

```text
DB에서 현재 턴, 이전 점수 및 대화 이력 조회
  → 직전 캐릭터 발언 확인(첫 턴은 EP 오프닝)
  → LLM 사용자 발화 분석: 6개 특징값
  → AI Hub 사용자 발화 공감 분류: 4개 특징값
  → Python 및 게임 상태: 3개 특징값
  → 총 13개 특징값 검증 및 모델 입력 구성
  → 캐릭터 유형 A/B에 맞는 XGBoost 모델 2개 실행
  → 호감도·신뢰도 변화량 각각 예측
  → 반올림 및 변화량 제한(-10~+10)
  → 임시 상태에서 변경 예정 누적 점수 계산(0~100)
  → 변경 예정 점수 및 대화 맥락을 반영한 NPC 응답 생성
  → 응답 검증 후 실제 점수 1회 반영 및 턴 저장
```

임시 상태를 사용하므로 응답 생성 전에 계산한 점수를 실제 게임 상태에 중복 합산하지 않는다.

### 5-3. XGBoost 입력 특징값 13개

| 번호 | Feature | 의미 | 생성 주체 | 범위 |
|---:|---|---|---|---|
| 1 | `preference_match` | 캐릭터의 선호와 발언이 일치하는 정도 | LLM | 0~1 |
| 2 | `dislike_match` | 캐릭터의 비선호 요소와 겹치는 정도 | LLM | 0~1 |
| 3 | `empathy` | 사용자가 캐릭터의 감정과 입장을 이해하는 정도 | LLM | 0~1 |
| 4 | `interest` | 사용자 관심 표현 정도 | LLM | 0~1 |
| 5 | `sincerity` | 진정성 정도 | LLM | 0~1 |
| 6 | `context_match` | 이전 대화 맥락과 일치하는 정도 | LLM | 0~1 |
| 7 | `empathy_agreement` | 사용자 발화의 동조 유형 점수 | 공감 모델 | 0~1 |
| 8 | `empathy_comfort` | 사용자 발화의 위로 유형 점수 | 공감 모델 | 0~1 |
| 9 | `empathy_encouragement` | 사용자 발화의 격려 유형 점수 | 공감 모델 | 0~1 |
| 10 | `empathy_advice` | 사용자 발화의 조언 유형 점수 | 공감 모델 | 0~1 |
| 11 | `repetition_count` | 최근 3개 사용자 발언과 동일한 문장의 반복 횟수 | Python | 0~3 |
| 12 | `previous_affection` | 이번 턴 직전의 호감도 | DB/게임 상태 | 0~100 |
| 13 | `previous_trust` | 이번 턴 직전의 신뢰도 | DB/게임 상태 | 0~100 |

`dislike_match`는 값이 높을수록 비선호 요소와 많이 겹친다는 뜻이며 긍정적인 점수를 의미하지 않는다. 반복 횟수는 현재 코드에서 앞뒤 공백, 연속 공백 및 영문 대소문자를 정규화한 **동일 문장 비교**로 계산한다. 의미상 유사한 문장까지 반복으로 탐지하는 방식은 아니다.

### 5-4. AI Hub 공감 유형 모델

`empathy_response_v2.joblib`을 별도 모델로 사용한다. AI Hub 공감형 대화의 청자 응답 및 앞선 대화 맥락을 학습한 문자 TF-IDF(2~5글자 n-gram)와 SGDClassifier(log_loss, One-vs-Rest) 기반 다중 레이블 모델이다. 추론 대상은 사용자 발화이다. 운영 공감 모델 파일의 갱신 여부는 확인되지 않았다.

기존에는 이전 대화와 사용자 발언을 맥락으로 두고 새로 생성한 캐릭터 응답의 공감 유형을 예측했다. 현재는 사용자 발언만 다음 형식의 모델 입력으로 구성한다.

```text
[이전 대화]

[캐릭터 응답]
<현재 사용자 발화>
```

`[캐릭터 응답]`은 기존 학습 모델의 입력 형식을 유지하기 위한 구분자이며 실제 분석 대상은 사용자이다. 재구성 CSV와 실제 게임 추론에서 동일한 형식을 사용한다. 기존 API 함수의 context 및 character_message 인수는 호환을 위해 남겨 둔다. 재계산 시 `predict_empathy_types(context={"conversation_history": []}, user_message=현재_사용자_발언, character_message="")`로 호출한다. 빈 user_message로 호출하면 오류가 발생한다.

- 저장된 vectorizer로 벡터화한 후 `predict()`와 `predict_proba()`로 동조·위로·격려·조언을 예측한다.
- 다중 레이블 방식이며 네 점수의 합은 1일 필요가 없다. 각 값은 소수점 4자리로 정리한다. 예측 유형 목록이 비어도 네 점수는 모델 입력에 활용한다.
- LLM의 `empathy`는 현재 사용자 발언의 공감 정도를, 공감 모델 4개 값은 사용자 발언의 구체적인 공감 유형을 나타낸다.
- AI Hub 사이트를 매 턴 호출하지 않고 학습된 로컬 모델로 추론한다.
- 분석 실패 시 임의의 0으로 대체하여 점수를 확정하지 않는다.
- 기존 공감 모델은 맥락이 포함된 청자 발화를 학습했으므로 맥락 없이 사용자 발화만 분석하는 현재 방식에는 분포 차이가 있다. 실제 테스트에서 무례한 발언이 위로로 분류되는 사례도 관찰되었다. 따라서 공감 유형의 정확도와 활용 방식은 추가 검증이 필요하다.

### 5-5. 모델 입력 검증

13개 특징값을 저장된 모델의 컬럼 순서로 구성하고 누락·추가 항목 및 유한하지 않은 숫자를 검증한다. personality_type은 A/B 모델 선택에 사용하며 특징값에는 포함하지 않는다.

### 5-6. XGBoost 모델 4개 구성

XGBoost는 여러 결정 트리를 순차적으로 학습해 앞선 예측 오차를 보완하는 지도학습 회귀 모델이다. 이 프로젝트에서는 13개 특징값을 입력으로 받고 팀원이 보정한 목표 호감도·신뢰도 변화량을 학습한다. 고정 가중치 합산 대신 학습한 트리들의 예측을 결합하므로 취향 일치, 공감, 반복 등 여러 특징의 관계를 반영할 수 있다. AI Hub 공감 분류기는 문자 n-gram을 TF-IDF 수치로 변환한 후 SGDClassifier의 유형별 확률을 계산하며, LLM은 문맥과 캐릭터 설정을 참고해 6개 특징값을 JSON으로 도출한다. Python은 반복 횟수와 직전 점수 3개를 제공한다.

| 유형 | 예측 대상 | 모델 파일 |
|---|---|---|
| A | 호감도 변화량 | `type_a_affection_model.pkl` |
| A | 신뢰도 변화량 | `type_a_trust_model.pkl` |
| B | 호감도 변화량 | `type_b_affection_model.pkl` |
| B | 신뢰도 변화량 | `type_b_trust_model.pkl` |

경로: `src/backend/score/model/xgboost/saved_models/`

공감 모델 경로: `src/backend/score/model/empathy/saved_models/empathy_response_v2.joblib`

서버 시작 시 XGBoost 4개와 공감 모델 1개, 총 5개의 학습 모델을 로드한다. 한 턴에서는 해당 유형의 회귀 모델 두 개를 사용한다. XGBoost는 최종 누적 점수를 출력하는 것이 아니라 이번 턴의 변화량을 각각 예측한다.

### 5-7. 변화량 반올림 및 누적 점수 계산

실제 코드에서는 다음 순서로 처리한다.

1. XGBoost가 예측한 부동소수점 원본 변화량을 별도로 보존한다.
2. 모델 출력값을 -10~+10으로 제한하고 소수점 2자리로 반올림한다(`score_server.py`).
3. 일반적인 반올림으로 정수화하고 다시 -10~+10으로 제한한다(`score_service.py`). 양수 `1.5 → 2`, 음수 `-1.5 → -2` 방식이다.
4. 각각의 이전 점수에 변화량을 합산하고 0~100으로 제한한다.

핵심 규칙을 요약한 예시 코드:

```python
def apply_score(previous, raw_change):
    change = round(max(-10, min(10, raw_change)), 2)
    delta = int(change + 0.5) if change >= 0 else int(change - 0.5)
    delta = max(-10, min(10, delta))
    current = max(0, min(100, previous + delta))
    return delta, current
```

| 항목 | 이전 점수 | 원본 예측값(예시) | 정수 변화량 | 최종 점수 |
|---|---:|---:|---:|---:|
| 호감도 | 20 | +2.7 | +3 | 23 |
| 신뢰도 | 20 | -1.4 | -1 | 19 |
| 상한 처리 | 98 | +7.6 | +8 | 100 |
| 하한 처리 | 3 | -8.2 | -8 | 0 |

DB의 `affection_change`, `trust_change`는 원본 예측값이고 `current_affection`, `current_trust`는 실제 반영 후 점수이다. 상한·하한이 적용되면 실제 점수 차이는 반올림된 변화량보다 작을 수 있다. 단순히 특징값을 더하거나 취향 일치도 0.8을 8점으로 환산하는 방식이 아니다.

### 5-8. 학습 데이터 구성 및 점수 보정

최종 학습 데이터는 총 **700개(28개 컬럼, Type A 350개 / Type B 350개)**이다. 팀원이 검토한 score_reason의 점수 보정치를 기존 호감도·신뢰도 목표값에 적용하고 -10~+10으로 제한했다. 검토 파일 764건 중 원본 700개 ID와 일치하는 데이터만 반영했으며 나머지 64건은 제외했다.

| 항목 | 결과 |
|---|---:|
| 점수 목표값이 변경된 행 | 563 / 700 |
| 호감도 목표값 변경 | 538 |
| 신뢰도 목표값 변경 | 467 |
| 평균 호감도 목표 변화량 | 2.2600 → 3.5386 |
| 평균 신뢰도 목표 변화량 | 1.6557 → 2.4571 |

점수 보정은 `llm_suggested_affection_change`, `llm_suggested_trust_change` 두 컬럼만 변경하고 나머지 26개 컬럼을 유지했다. 이후 공감 특징값 4개를 사용자 발언으로 재계산했다. 이번 재계산 결과는 기존 700행 × 4개 값과 동일했다.

| 공감 특징값 | 평균 |
|---|---:|
| empathy_agreement (동조) | 0.420711 |
| empathy_comfort (위로) | 0.293964 |
| empathy_encouragement (격려) | 0.148737 |
| empathy_advice (조언) | 0.193290 |

#### 최종 파일 구성

| 경로 (프로젝트 루트 기준) | 용도 |
|---|---|
| `tests/score/data/llm_generated_data_user_empathy.csv` | 팀원 점수 보정 반영 데이터 |
| `tests/score/data/llm_generated_data_user_empathy_recalculated.csv` | 공감값 재계산 완료, 최종 XGBoost 학습 입력 |
| `tests/score/xgboost/recalculate_empathy.py` | 공감 4개만 갱신하는 스크립트. 원본 유지, GPT 호출 없음 |
| `tests/score/xgboost/train_model.py` | 13개 특징값으로 XGBoost 4개 학습 |
| `tests/score/results/training_results_user_empathy.csv` | 평가 결과 |
| `src/backend/score/model/xgboost/saved_models/` | 운영 pkl 4개 |

기존 `llm_generated_data.csv` 및 `training_results.csv`는 현재 Git에서 제거된 상태다. 학습 목표 열은 `llm_suggested_*` 두 개이며 original/corrected 열은 검토용이다. 재학습용 데이터와 서비스 DB 대화 기록은 분리한다.

### 5-9. XGBoost 재학습 설정 및 최신 평가 결과

기존 학습 설정: `n_estimators=100`, `max_depth=2`, `learning_rate=0.05`, `subsample=0.8`, `colsample_bytree=0.8`, `reg_lambda=1`, `random_state=42`, `n_jobs=1`, `objective=reg:squarederror`. 각 유형별 350개 중 학습 280개, 테스트 70개로 평가한다. 기존 학습 코드 구성은 평가 후 전체 유형 데이터로 운영 모델을 저장하는 방식이다.

| 모델 | MAE | RMSE | 방향 일치율 |
|---|---:|---:|---:|
| A 호감도 | 1.3424 | 1.8226 | 92.86% |
| A 신뢰도 | 2.0431 | 2.8437 | 90.00% |
| B 호감도 | 1.2249 | 1.6158 | 95.71% |
| B 신뢰도 | 2.0733 | 2.7956 | 85.71% |
| 평균 | 1.6709 | 2.2694 | 91.07% |

최종 재학습 평가 결과이다. MAE·RMSE는 작을수록 목표 변화량과 가깝고 방향 일치율은 높을수록 상승·하락·유지 방향이 일치한다. 과거 평가와는 목표값 자체가 달라 직접적인 성능 개선이라고 단정할 수 없다. 이 성능은 합성·보정 데이터 기준이며 실제 사람의 감정을 객관적으로 측정한다는 의미는 아니다.

### 5-10. 모델 재학습 실행 방법

프로젝트 루트 Windows PowerShell에서 가상환경을 활성화한다. 운영 모델 파일을 덮어쓰므로 변경 전 Git 상태와 모델 백업을 확인한다.

| 단계 | 실행 조건 | 역할 |
|---|---|---|
| 1. AI Hub 원본 전처리 | 공감 모델 데이터 재생성 시 | 원본 ZIP → training/validation JSONL |
| 2. 공감 데이터 구성 | 공감 모델 재학습 시 | training_empathy/validation_empathy JSONL |
| 3. 공감 모델 학습 | 공감 모델 변경 시 | joblib 생성 |
| 4. 공감 특징값 재계산 | 공감 모델 또는 사용자 발언 변경 시 | CSV의 공감 4개만 갱신 |
| 5. XGBoost 학습 | 목표 점수 또는 특징값 변경 시 | 운영 pkl 4개 및 평가 CSV 생성 |

```powershell
cd D:\aihuman9\Dating_simulation
.\.venv\Scripts\Activate.ps1
python tests/score/empathy/aihub_loader.py "tests/score/data/aihub/raw/046.공감형 대화.zip"
python tests/score/empathy/aihub_empathy_dataset.py
python tests/score/empathy/train_empathy_v2.py
python tests/score/xgboost/recalculate_empathy.py
python tests/score/xgboost/train_model.py
```

대용량 원본 ZIP과 training JSONL은 Git에 포함하지 않는다. 전처리 경로는 `tests/score/empathy/data/processed/` 및 `processed_empathy/`이다. validation 파일만 있는 경우 1번부터 다시 실행한다. 점수 목표만 수정하는 경우 공감 모델 재학습은 필요 없으며 최종 학습 CSV에 보정값을 반영한 뒤 5번을 실행하면 된다. 단순 시연에는 이미 커밋된 모델을 사용한다.

### 5-11. 에피소드별 점수 가중치

EP별 배율 적용은 검토 대상이며 실제 점수 코드에 적용되었는지는 확인되지 않았다. 게임 설명서에 표시되는 80:20, 20:80, 50:50 비율은 실제 구현 확인 전 확정 규칙으로 간주하지 않는다.

## 6. AUDIO — 음성 입력 및 출력 처리 (핵심)

### 6-1. 음성 처리 전체 구조

```text
[입력 STT]
마이크 녹음 → WAV 바이트 → 음성 전처리·사전 검사 → OpenAI 또는 Perso 음성 인식
→ 인식 결과 후처리 → 화면에 후보 텍스트 표시
→ 사용자 확인·수정 → 확정 텍스트를 게임 API로 전달 → LLM/점수 처리

[출력 TTS]
DB에 저장된 NPC 응답 → NPC 음성 재생 버튼
→ TTS용 텍스트 정제·숫자 발음 보정 → 캐릭터 목소리·감정 지시 설정
→ 캐시 조회 / OpenAI 또는 Typecast TTS → 잘림 검사 및 음높이 보정
→ MP3 바이트 반환 → Streamlit 음성 재생
```

현재 기본 실시간 음성 제공자는 OpenAI이며, `STT_PROVIDER=openai 또는 perso` 및 `TTS_PROVIDER=openai 또는 typecast`로 각각 선택할 수 있다. Typecast 음성 ID와 키가 설정된 경우 Typecast를 사용하고 실패 시 OpenAI로 대체한다. Perso 사전 더빙 기능은 별도이다.

### 6-2. STT(Speech-to-Text) — 음성에서 텍스트 변환

**① 녹음 및 전송**

`ui07_audio.py`에서 `st.audio_input()`으로 녹음한다. 음성 인식 버튼을 누르면 `recording.wav` 파일의 바이트와 언어 값을 multipart/form-data 형태로 FastAPI `POST /speech/transcribe`에 전달한다. 이 단계 자체는 게임의 정식 턴이 아니다.

**② 사전 음성 검사 — `audio_check.py`**

| 검사 | 현재 설정 또는 처리 |
|---|---|
| 빈 파일 | 바이트 및 디코딩 결과가 비어 있으면 거부 |
| 최소 길이 | 0.3초 |
| 최대 길이 | 30초 |
| 무음 | 정규화된 RMS가 0.003 미만이면 거부 |
| 기본 WAV | 16비트 PCM WAV는 Python `wave`로 읽고 NumPy float로 정규화, 다채널은 평균하여 모노 처리 |
| 기타 형식 | FFmpeg를 이용하여 검사 목적의 16kHz mono PCM으로 디코딩 |
| FFmpeg 탐색 | 시스템 PATH → `imageio-ffmpeg` 패키지 내장 바이너리 순서 |

RMS는 전체 음성 신호의 에너지 크기를 나타내며 `sqrt(mean(pcm**2))`로 계산한다. 최대 진폭(peak)도 계산한다. STT에서는 먼저 FFmpeg로 16kHz 모노 WAV 변환과 동적 음량 보정(dynaudnorm), 앞 0.4초·뒤 0.3초 무음 추가를 시도한다. 실패 시 원본을 사용한다. 사전 검사 후 목표 RMS 0.08, 최대 증폭 4배, peak 0.95 제한을 적용해 정규화한 WAV를 선택 제공자로 전송한다. 정규화 로그에서 기존 RMS/Peak, 배율, 보정 RMS를 확인할 수 있다.

**③ STT API 요청 — `integrations/voice/stt.py`**

- `STT_PROVIDER=openai`일 때 OpenAI, `STT_PROVIDER=perso`일 때 Perso STT 경로를 호출한다. `VOICE_PROVIDER=mock`은 테스트용이다.
- `STT_DEBUG_SAVE=on`이면 samples/stt_debug/에 최근 원본·전처리 녹음 파일을 기록한다. 기본 off이며, 디버그 파일은 최종 볼륨 정규화 이전 단계의 녹음일 수 있다. 개인정보 보호를 위해 일반 시연에서는 off를 권장한다.
- `STT_MODEL`은 환경변수로 설정한다. 현재 통합 설정의 기본 문자열은 `gpt-transcribe`이다. 실제 호출 가능 모델명과 해당 파라미터 지원 여부는 팀 환경에서 검증한다.
- 지원 언어는 한국어 `ko`, 영어 `en`이다.
- 현재 구현은 `gpt-transcribe`로 시작하는 설정의 경우 `languages` 및 선택적 `keywords`를 `extra_body`로 전달한다. 다른 분기에서는 `language`, `temperature=0`을 설정한다.
- `STT_KEYWORDS=on`이면 `keyword_synonyms.json`의 게임 도메인 단어와 캐릭터 이름을 인식 힌트로 전달한다. API가 이 기능을 실제로 지원하는지 및 인식률 향상 여부는 실호출 평가가 필요하다.

**④ 후처리 및 오류 판단**

| 처리 | 규칙 |
|---|---|
| 텍스트 정리 | 연속 공백 제거, 앞뒤 공백 제거 |
| 빈 결과 | 무음 오류 처리 |
| 비정상 인식 | 시청 감사, 구독·좋아요 등 대표적인 환각 문구 패턴 검사 |
| 무음 확률 | Whisper 세그먼트에서 제공 시 최대 무음 확률이 0.6 초과이면 거부 |
| 신뢰도 | 세그먼트의 평균 로그 확률을 이용해 근사값 계산; 0.6 미만이면 검토 필요 경고 |
| 신뢰도 미제공 | `None`으로 관리하며 임의 점수를 만들지 않음. Perso에서 미제공 시 사용자 확인 필요로 표시 |
| 발화 길이 | 200자 초과 시 경고 정보 반환, 게임 전송 시 다시 길이 검증 |

현재 환각 검사에는 짧은 정상 발화(예: '네', '감사합니다')도 포함되어 있어 오탐 가능성이 있다. 이 기준은 실제 시연으로 조정할 수 있다. STT 응답에는 `text`, `language`, `needs_review`, `warnings`, `confirmed: false` 등이 포함되지만 현재 프론트엔드는 주로 `text`를 입력창에 반영하며 세부 경고 UI는 추가 검증 대상이다.

**⑤ 사용자 확인 및 정식 대화 요청**

인식 결과는 `draft_text`에 넣어 화면에서 수정할 수 있게 한다. 사용자가 최종 확인/전송을 누른 텍스트만 게임 API에 전달된다. 음성을 인식한 것만으로 호감도나 신뢰도가 계산되지는 않는다.

STT가 실패하면 텍스트 직접 입력으로 계속 진행하거나 다시 녹음할 수 있다. 현재 점수 모델은 확정된 텍스트와 대화 맥락을 분석한다. 마이크의 실제 목소리 높낮이, 떨림, 음성 파형 자체로 관계 점수를 산정하는 모델은 아니다.

### 6-3. TTS(Text-to-Speech) — 텍스트에서 음성 변환

**① 음성 요청 및 대상 대사 조회**

현재 UI는 `NPC 음성 재생` 버튼을 눌렀을 때 `POST /games/{game_id}/tts`에 최신 정식 대화의 `turn_number`를 전달한다. 백엔드는 본인 게임의 해당 턴에서 `ai_response` 및 반영 후 호감도를 조회해 음성 생성에 사용한다. 현재 확인된 UI에서는 모든 NPC 답변이나 오프닝이 자동 합성·재생되는 방식은 아니다.

**② TTS 입력용 텍스트 정제**

`tts.py`의 `_speakable()`은 별표 지문(예: `*웃음*`), 괄호·대괄호 내용, 이모지 등을 제거한다. 공백을 정리하고 최대 400자로 제한하며 초과 시 가능한 문장 단위로 자른다. 한국어인 경우 `ko_numbers.py`를 통해 숫자를 상황에 맞는 발음으로 정규화한다. 이 과정은 음성 합성용 텍스트만 바꾸며 화면 자막 및 DB 대사 원문을 바꾸지 않는다.

**③ 캐릭터별 목소리 및 감정 표현**

`characters.json`과 `services/voice/characters.py`에서 캐릭터별 voice, 지시문, 음높이 설정 등을 조회한다. 게임 캐릭터 키는 `A_MALE → A_M`, `A_FEMALE → A_F`, `B_MALE → B_M`, `B_FEMALE → B_F`로 매핑한다.

`emotion.py`는 대사에 포함된 문장부호·감탄사·단어를 규칙 기반으로 확인해 웃음, 놀람, 미안함, 설렘, 장난, 신남, 궁금함, 따뜻함 등을 추정한다. 별도 LLM 호출 없이 음성 지시문을 구성한다.

| 관계 및 성격 | 음성 방향 |
|---|---|
| A 안정형 | 절제되고 차분하지만 단조롭지 않은 말투 |
| B 즉흥형 | 활기차고 감정 표현 폭이 큰 말투 |
| 호감도 40 미만 | 조심스럽고 예의 있는 어조 |
| 호감도 40~69 | 편안하고 따뜻한 어조 |
| 호감도 70 이상 | 친밀하고 더 따뜻한 어조 |

이 호감도 구간은 **음성 표현을 위한 기준**이며 XGBoost 점수나 엔딩 기준 자체를 변경하지 않는다.

**④ TTS 합성 및 캐시**

- `TTS_MODEL` 기본 설정은 `gpt-4o-mini-tts`이며 출력 형식은 MP3이다. 실제 사용 모델 및 성공 여부는 환경 설정과 실호출 결과에 따른다.
- 모델명, voice, 언어, 지시문, 음높이 및 정제 텍스트를 조합한 SHA-256 기반 캐시 키를 사용한다.
- 동일 조건의 음성 파일이 `.cache/tts/`에 존재하면 재사용하여 불필요한 API 호출을 줄인다.
- OpenAI 사용 시 캐시가 없으면 `audio.speech.create()`로 새 음성을 생성한다. Typecast 사용 시 캐릭터별 음성 ID와 감정·말투 설정을 사용하고 실패하면 OpenAI로 대체한다.

**⑤ 음성 잘림 및 음높이 후처리**

생성된 오디오 길이를 검사한다. 한국어 공백 제외 글자당 0.10초, 영어 단어당 0.28초를 최소 예상 길이로 사용한다. 예상 길이가 1.5초 이상이고 실제 길이가 양수이면서 예상보다 짧으면 한 번 더 합성하고 길이가 더 긴 결과를 선택한다. 재생성 실패 시 첫 음성을 유지하고 실패 로그를 기록하며 캐시를 안전하게 저장한다. 이 검사는 대사의 정확한 발음이나 전체 의미까지 보장하지는 않는다.

캐릭터에 음높이 보정 값이 설정된 경우 FFmpeg의 `aresample → asetrate → aresample → atempo` 필터로 음높이를 조절하고 재생 속도를 보정한다. 보정 실패 시 원본 음성을 반환한다.

**⑥ 프론트엔드 재생 및 실패 대응**

TTS는 성공 시 오디오 바이트와 `audio/mpeg` 응답을 반환한다. 모의 모드에서는 테스트용 WAV 톤을 반환하며 실제 NPC 음성이 아니다. UI는 바이트의 `RIFF` 헤더 여부에 따라 `audio/wav` 또는 `audio/mpeg`로 재생한다. TTS 실패 시 이미 저장된 NPC 대사는 유지되고 텍스트로 게임을 이어갈 수 있다. 테마 음원은 MP3를 사용한다. 최종 통합 후 실제 음성 재생은 별도 확인이 필요하다.

### 6-4. 음성 API 안정성 및 미디어

| 항목 | 구현 내용 |
|---|---|
| API 호출 제한 시간 | 음성 SDK 설정 기본 20초 |
| API 재시도 | 최초 1회 + 최대 2회 재시도, 0.8초 기반 지수 백오프; 잘림 재생성은 별도 최대 1회 |
| 텍스트 대체 | STT 실패 시 직접 입력, TTS 실패 시 자막 사용 |
| Mock 모드 | `VOICE_PROVIDER=mock`일 때만 명시적으로 사용, 실제 LLM·DB까지 모의 처리하는 것은 아님 |
| BGM | 프론트엔드 테마의 에피소드별 경로에서 음악 파일을 읽고 `st.audio(autoplay=True, loop=True)`로 재생; 브라우저 자동재생 정책 영향 가능 |
| Perso | 선택적 STT와 사전 영상·음성 더빙 관련 클라이언트 보존, 임의 로컬 경로를 받는 `/perso/` 관리자 API는 현재 통합 앱에서 공개하지 않음 |

### 6-5. 주요 음성 파일

- 설정: `core/config/voice_config.py`, `voice_paths.py`, `voice_errors.py`, `data/characters.json`, `data/keyword_synonyms.json`
- 처리: `services/voice/audio_check.py`, `ko_numbers.py`, `emotion.py`
- API 연동: `integrations/voice/stt.py`, `tts.py`, `retry.py`, `perso.py`, `typecast.py`
- 라우팅: `routers/voice.py`; 프론트엔드: `components/ui07_audio.py`

## 7. 데이터베이스 연동 및 데이터 저장

### 7-1. 실제 테이블 구조

현재는 이전 설계서의 단일 `game` 테이블 방식이 아니라 다음 5개 테이블을 사용한다.

| 테이블 | 주요 역할 |
|---|---|
| `users` | 사용자 ID, 로그인 정보, 이름 등 회원 정보 |
| `characters` | 캐릭터 ID, 이름, 성격 유형, 성별 등 선택 정보 |
| `game_sessions` | 게임 ID, 사용자·캐릭터 연결, 언어(language), 현재 EP/턴, 호감도, 신뢰도, 진행 상태, 최종 엔딩 및 user_type |
| `game_turns` | 각 정식 대화의 사용자 발언, AI 응답, 분석 특징값, 점수 결과 |
| `perso_jobs` | Perso 작업 관리용 테이블; 실시간 게임 음성의 필수 저장 단계는 아님 |

```mermaid
erDiagram
    users ||--o{ game_sessions : plays
    characters ||--o{ game_sessions : selected
    game_sessions ||--o{ game_turns : contains
```

`perso_jobs`는 실시간 게임의 핵심 관계도와 구분하였다.

### 7-2. 한 턴에 저장하는 데이터

| 분류 | 주요 컬럼 |
|---|---|
| 식별 | `game_id`, `personality_type`, `turn_number` |
| 대화 | `user_utterance`, `ai_response`, `conversation_context` |
| LLM 분석 | `preference_match`, `dislike_match`, `empathy`, `interest`, `sincerity`, `context_match` |
| 공감 모델 | `empathy_agreement`, `empathy_comfort`, `empathy_encouragement`, `empathy_advice` |
| 반복 및 이전 점수 | `repetition_count`, `previous_affection`, `previous_trust` |
| 원본 예측 | `affection_change`, `trust_change` |
| 최종 반영 | `current_affection`, `current_trust` |

`conversation_context`에는 이번 턴의 AI 계산에 사용된 이전 맥락 스냅샷을 JSON 문자열로 저장한다. 다음 턴에서는 DB에 저장된 정식 대화 이력과 게임 상태를 다시 읽어 모델 입력을 구성한다. 상세 성격 및 선호도는 캐릭터 설정에서 가져온다.

### 7-3. 중복 방지 및 트랜잭션

1. 요청한 사용자에게 해당 게임의 접근 권한이 있는지 확인한다.
2. 현재 게임 상태, 이전 점수, 에피소드, `expected_turn`을 검증한다.
3. 이미 저장된 동일 턴과 동일 발언이면 기존 결과를 반환한다. 같은 턴에 다른 발언을 보내거나 현재 턴과 맞지 않으면 409 상태 충돌을 반환한다.
4. 시간이 걸리는 LLM/ML 계산은 DB 트랜잭션 밖에서 수행한다.
5. 계산 후 게임 행을 잠그고 현재 상태가 계산 이전과 동일한지 재확인한다.
6. 동일 트랜잭션에서 `game_turns`에 INSERT하고 `game_sessions`의 턴과 점수를 UPDATE한다.
7. 15턴이면 일반 갱신 대신 완료 SQL을 수행한다. INSERT/UPDATE 실패 또는 상태 충돌 시 롤백한다.

기존 게임 라우터와 SQL은 `(game_id, turn_number)` 중복을 방지한다. 프론트엔드는 실패 시 같은 `request_id`와 `expected_turn`으로 재시도한다. 현재 서버의 핵심 중복 판정 기준은 게임 ID·턴 번호·발언이며, 요청 ID 자체를 별도 영속 테이블로 관리하는 것은 아니다. 동시 요청이 들어올 경우 중복 저장은 방지하지만 계산이 중복 수행될 가능성까지 완전히 제거하는 방식은 아니다.

### 7-4. 언어 저장 및 DB 마이그레이션

- 신규 게임 생성 요청에서 language를 명시적으로 전달한다. 허용값은 ko/en이며 누락 시 ko를 사용한다.
- INSERT SQL은 COALESCE로 기본값을 ko로 보완하고, 신규 DB의 language 기본값도 ko로 설정한다.
- 기존 NULL인 진행 중 게임은 인증된 소유자에게 명시적 언어 값이 들어올 때만 저장한다. 이미 저장된 언어는 바꾸지 않는다.
- 기존 완료 게임의 NULL은 실제 언어가 확인되기 전까지 미확인으로 유지한다. 영어를 한국어로 임의 변경하지 않는다.
- Git pull만으로 기존 DB 스키마가 바뀌지 않는다.

기존 DB에 언어 컬럼이 없다면 `src/backend/database/migrations/20261204_history_language.sql` 먼저 실행하고, 다음으로 `20261204_history_language_default.sql`을 적용한다.

```sql
BEGIN;
ALTER TABLE game_sessions ADD COLUMN IF NOT EXISTS language VARCHAR(2);
ALTER TABLE game_sessions ALTER COLUMN language SET DEFAULT 'ko';
COMMIT;
```

조회 및 신규 한국어/영어 생성 후 저장 확인:

```sql
SELECT game_id, character_id, language, status, started_at
FROM game_sessions
ORDER BY started_at DESC;
```

기존 엔딩 제약조건과 점수는 그대로 유지한다. 마이그레이션 실제 적용 여부는 팀 공용 Neon DB에서 확인한다.

## 8. UI 및 게임 상태 갱신

### 8-1. 로그인 및 게임 설명서

로그인 → 게임 설명서 → 캐릭터 및 언어 선택 → 게임 시작. 설명서는 게임 목적, 진행 방법, 대화 예시, 활용 효과, 점수와 엔딩을 안내한다. 설명서 하단 버튼으로 캐릭터 선택 화면에 이동한다.

| 파일 (src/frontend 기준) | 역할 |
|---|---|
| `views/ui01_start.py`, `views/ui03_login.py` | 로그인 성공 후 설명서로 이동 |
| `app.py` | game_guide 화면 등록 |
| `views/ui03_1_game_guide.py` | HTML 출력 및 캐릭터 선택 버튼 |
| `assets/03_1_game-guide-final.html` | 설명서 내용 |
| `css/ui03_1_game-guide-detailed.css`, `css/ui00_design.py` | 설명서 스타일 및 페이지별 CSS 연결 |

설명서 표시와 이동은 사용자 테스트에서 정상 동작했다. 설명서의 엔딩 종류와 가중치 안내는 실제 게임 규칙과 일치하도록 확인해야 한다.

### 8-2. 플레이 화면

- 현재 에피소드 제목, 호감도·신뢰도, 진행률
- 배경 이미지, 캐릭터 이미지, 대사, 이전 대화
- 음성/텍스트 입력 방식, NPC 음성 재생, BGM
- 플레이 이력 및 에피소드 전환, 최종 엔딩 화면

캐릭터 표정은 현재 호감도를 기준으로 다음처럼 선택한다.

| 호감도 | 표정 이미지 |
|---:|---|
| 0~19 | `dislike` |
| 20~69 | `default` |
| 70~100 | `like` |

표정은 누적 호감도를 시각적으로 나타내는 규칙이며 별도의 이미지 감정 분류 AI를 사용하는 것은 아니다. 진행률은 `(누적 턴 - (현재 EP - 1) × 5) / 5`로 계산한다. 숫자 턴 표시의 전체 화면 일관성은 별도 확인 대상이다.

### 8-3. 입력 전송 및 에피소드 전환

`ui07_audio.py`의 Form 제출 → `expected_turn`과 `request_id`를 포함한 요청 → AI 처리 및 DB 저장 → `session.py` 상태 반영 → `st.rerun()` 후 입력 초기화. 실패하면 pending 상태를 보존하여 같은 요청으로 재시도한다. `load_game()`은 최신 DB 상태를 동기화한다.

5·10·15턴 완료 시 마지막 NPC 대사와 음성 재생 버튼을 유지하고 입력을 숨긴다. 5·10턴은 다음 EP 버튼, 15턴은 결과 보기 버튼으로 전환한다. `ui05_game.py`, `game_state.py`, `session.py`, `ui07_audio.py`가 이 흐름을 관리한다. 최종 통합 이후 실제 음성 재생 및 종료 화면은 추가 검증 대상이다.

### 8-4. My ♥ diary 및 AI 대화 분석 화면

캐릭터 선택 화면 상단 공통 메뉴는 캐릭터 선택 / My ♥ diary / AI 대화 분석이다. My ♥ diary는 기존 전적 요약 화면의 명칭과 디자인을 개선한 것이다.

| 화면 | 표시 및 기능 |
|---|---|
| My ♥ diary | 로그인 플레이어, 완료 플레이 수, 연인 비율; 평균 호감도, 평균 신뢰도, 평균 종합점수 카드 |
| 최근 플레이 기록 | 완료 시각(한국 시간), 동일 규격 캐릭터 사진·이름, 언어, 엔딩, 호감도, 신뢰도, 종합점수, 상세 보기; 기록이 5건을 넘으면 스크롤 |
| AI 대화 분석 기본 | 전체 캐릭터의 모든 완료 게임 기준 레이더, 잘한 대화/개선할 대화, 전체 플레이 종합 분석, 캐릭터별 전적 |
| 캐릭터별 분석 | 분석 보기 클릭 시 해당 캐릭터의 모든 완료 게임 및 턴 기준으로 위 분석을 갱신하고, 게임별 최종 호감도·신뢰도 선그래프 추가 |
| 플레이 상세 | 엔딩 또는 최근 기록에서 접근. 캐릭터 및 최종 점수, 턴별 점수 변화, 최고 상승/최대 하락, 나의 대화 유형 및 전체 대화 기록 펼치기/닫기 |

영어 레이더 SVG는 640×420, 한국어는 500×400 영역을 사용한다. 긴 영어 라벨은 줄바꿈 및 점수 분리를 적용한다.

캐릭터별 전적은 평균 종합점수 내림차순 정렬, 동점은 이름 및 ID 순이다. 선택 후 전체 분석으로 돌아가기 버튼을 누르면 필터가 해제되고 게임별 추이 그래프는 숨겨진다. 캐릭터별 전적 테이블은 두 화면에 유지한다.

```mermaid
flowchart TD
    A[캐릭터 선택] --> B[My diary]
    A --> C[AI 대화 분석: 전체 기본]
    B --> D[최근 기록 상세 보기]
    C --> E[캐릭터별 전적: 분석 보기]
    E --> F[선택 캐릭터 누적 대화 성향]
    E --> G[선택 캐릭터 게임별 점수 추이]
    F --> H[전체 분석으로 돌아가기]
    G --> H
    H --> C
    I[15턴 엔딩] --> D
```

## 9. 엔딩 및 완료 게임 분석

### 9-1. 엔딩 판정

15번째 정식 대화를 저장하면 최종 호감도와 신뢰도의 평균으로 엔딩을 확정한다.

```python
average = (affection + trust) / 2
```

| 평균 점수 | 엔딩 | DB 코드 |
|---|---|---|
| 70 이상 | 연인 엔딩 | `lover` |
| 55 이상 70 미만 | 썸 엔딩 | `flirting` |
| 35 이상 55 미만 | 친구 엔딩 | `friend` |
| 35 미만 | 남남 엔딩 | `stranger` |

예: 최종 호감도 80점, 신뢰도 60점이면 평균 70점으로 연인 엔딩이다. 실제 부정·긍정 혼합 대화 테스트에서는 호감도 71점, 신뢰도 47점(평균 59점)으로 썸 엔딩이 확인되었다. 사용자가 고백을 하더라도 그 자체로 연인 엔딩을 강제하지 않는다. 대화 내용은 모델 예측을 통해 점수에 간접적으로 영향을 주고, 최종 엔딩은 위 점수 기준을 적용한다.

`settings.py`의 `ENDING_THRESHOLDS`, `game_manager.py`, `ui_preview.py`, DB 생성·완료 SQL의 판정 기준을 통일했다. 실제 `update_complete_game_session.sql`은 두 점수의 합을 140/110/70과 비교하는 동등한 방식으로 판단하고 상태를 `completed`로 저장한다. 완료한 게임은 추가 턴을 처리하지 않는다.

기존 DB의 제약조건과 완료 SQL도 동일한 엔딩 기준을 적용해야 한다.

### 9-2. 완료 게임 소통 유형 분석

`POST /games/{game_id}/analysis`는 완료된 게임의 대화 이력을 바탕으로 게임 내 소통 유형을 LLM으로 분석한다. 결과는 `user_type`에 최대 300자로 저장한다. 이미 분석 결과가 존재하면 재생성을 생략한다. 이는 실제 개인의 심리·성격 진단이 아니며 엔딩 점수에 영향을 주지 않는다.

엔딩 화면에서도 자동 분석을 수행한다. `views/ui07_ending.py`는 저장된 `user_type`이 없으면 게임별 세션 요청 여부를 확인한 뒤 `/analysis`를 자동 호출하고 최신 게임 상세 정보를 GET으로 조회한다. 결과가 저장되어 있으면 재생성을 생략하며, 실패하면 재시도 버튼을 표시한다. 분석 결과는 기존 `show_user_type()`을 통해 표시한다. 엔딩 화면에서의 실제 자동 분석 완료 및 재시도 동작은 추가 검증이 필요하다.

### 9-3. 전체 플레이 및 캐릭터별 누적 분석

**점수 계산 기준**

```python
종합점수 = (최종_호감도 + 최종_신뢰도) / 2
평균_종합점수 = sum(게임별_종합점수) / 완료_게임_수
```

평균 계산은 반올림 전 원래 점수로 수행한다. 표시 단계에서만 Decimal ROUND_HALF_UP으로 정수 반올림하여 46/100점 형식으로 출력한다. 예를 들어 평균 호감도 59.2, 신뢰도 32.4라면 종합점수 평균은 45.8이고 화면에는 46/100점으로 표시한다. 데이터가 없으면 — 표시한다. 기존 엔딩에는 반올림된 표시 점수를 사용하지 않는다.

| 분석 항목 | 데이터 출처 및 로직 |
|---|---|
| 플레이 수, 연인 비율, 최종 점수 | game_sessions 중 본인의 completed 세션. lover 엔딩 수 / 완료 게임 수 × 100 |
| 캐릭터 이름 및 사진 | characters 및 프론트엔드 캐릭터 리소스 |
| 대화 성향 레이더 | game_turns의 preference_match, empathy, interest, sincerity, context_match, 1-dislike_match 평균 × 100 |
| 잘한 대화/개선할 대화 | 위 6개 지표에서 상대적으로 높은 항목과 낮은 항목 + 항목별 사용자 안내 |
| 전체 플레이 종합 분석 | 해당 범위의 전체 턴 특징값 평균, 최종 점수 평균, 저장된 개별 게임 분석(user_type)을 LLM으로 종합. 쉬운 한국어로 장점 및 개선점을 설명하고 내부 변수·소수·개발 용어를 노출하지 않도록 프롬프트 적용 |
| 캐릭터별 게임 점수 추이 | 선택 캐릭터와 진행한 완료 게임의 최종 affection/trust를 완료 시각 오름차순으로 표시. X축 게임 회차, Y축 0~100점 |
| 플레이 상세 턴별 그래프 | 동일 game_id의 game_turns.current_affection/current_trust를 턴 번호순으로 표시. 시작 20점, EP별 색상 구분 |

누적 분석은 실제 성격 진단이 아니며, 모든 원문 대화를 매번 다시 LLM으로 보내는 대신 전체 집계와 저장된 개별 분석을 활용한다. 개별 분석이 없는 게임도 특징값 집계에는 포함된다. 전체 또는 선택 캐릭터의 저장된 개별 분석을 모두 전달하도록 구성했으나 기록이 매우 많으면 모델 입력 한도에 대한 추가 대응이 필요할 수 있다.

GET /games/history/analysis 및 POST /games/history/analysis는 선택적인 character_id(UUID) 쿼리를 지원한다. 사용자 ID는 인증 토큰으로 얻으며 요청자가 임의 사용자 ID를 전달하지 않는다. SQL 집계는 로그인 사용자와 completed 상태 및 선택 캐릭터로 한정한다.

```sql
WHERE gs.user_id = %s
  AND gs.status = 'completed'
  AND (%s::uuid IS NULL OR gs.character_id = %s::uuid)
```

세션 내 종합 분석 캐시 키는 사용자 ID + 선택 캐릭터 ID + 완료 기록/집계 해시이다. 기록이나 집계 변경 시 재생성하며 전체 분석과 캐릭터별 분석은 서로 섞이지 않는다. 별도 종합 분석 DB 테이블은 추가하지 않았다. AI 호출 실패 또는 분석 특징값 부족 시 안내하고, 캐릭터별 최종 점수 차트와 전적 목록은 독립적으로 제공한다.

## 10. API 구성 및 주요 파일

### 10-1. 실제 통합 API

| Method | Endpoint | 기능 |
|---|---|---|
| GET | `/health` | DB 연결 및 XGBoost 모델 로딩 상태 |
| POST | `/auth/signup` | 회원가입 |
| POST | `/auth/login` | 로그인 및 토큰 반환 |
| POST | `/auth/logout` | 토큰 제거 |
| GET | `/characters` | 캐릭터 목록 |
| POST | `/games` | 게임 생성, EP1 오프닝 |
| GET | `/games` | 본인 완료 플레이 이력(캐릭터, 언어, 엔딩, 최종 점수) |
| GET | `/games/history/analysis?character_id=UUID` | 전체 또는 캐릭터별 완료 게임 특징값 집계(캐릭터 ID 생략 시 전체) |
| POST | `/games/history/analysis?character_id=UUID` | 전체 또는 선택 캐릭터 종합 분석 생성 |
| GET | `/games/{gid}` | 게임 상태 및 대화 기록 |
| GET | `/games/{gid}/turns` | 정식 대화 기록 |
| POST | `/games/{gid}/opening` | 오프닝 재시도 |
| POST | `/games/{gid}/turns` | AI 대화 처리, 점수 계산 및 저장 |
| POST | `/games/{gid}/advance` | 다음 에피소드 이동 |
| POST | `/games/{gid}/analysis` | 완료 게임 소통 유형 분석 |
| POST | `/speech/transcribe` | 프론트엔드 STT |
| POST | `/games/{gid}/tts` | 저장된 NPC 대사의 음성 합성 |
| POST | `/voice/stt`, `/voice/tts` | 별도 음성 기능 라우터 |
| GET | `/media/bgm/{episode}` | 백엔드 BGM 파일 제공 |

기존 독립 점수 앱의 `/score`는 코드에 유지되지만 현재 8000 통합 게임 앱에 독립 점수 라우터를 등록하는 방식은 아니다. 실제 게임 점수는 내부 함수 호출로 처리한다. BGM API도 존재하지만 현재 게임 UI는 테마의 로컬 파일을 직접 사용한다.

### 10-2. 주요 폴더 구조

```text
Dating_simulation/
├── src/
│   ├── .env                            # 개인 환경변수 (Git 제외)
│   ├── backend/
│   │   ├── main.py                     # 통합 FastAPI 및 모델 시작 로딩
│   │   ├── core/
│   │   │   ├── config/                 # 게임, 캐릭터, 에피소드, 음성 설정
│   │   │   └── prompts/                # GPT 프롬프트
│   │   ├── database/                   # DB 연결, 조회, INSERT/UPDATE SQL
│   │   ├── integrations/voice/         # OpenAI STT/TTS, Perso, 재시도
│   │   ├── routers/                    # game.py, voice.py
│   │   ├── schemas/
│   │   ├── score/
│   │   │   ├── score_server.py
│   │   │   └── model/
│   │   │       ├── empathy/saved_models/ # joblib 1개
│   │   │       └── xgboost/saved_models/ # pkl 4개
│   │   └── services/                   # 대화·점수·공감·게임·음성 처리
│   └── frontend/
│       ├── app.py                      # 화면 진입점
│       ├── session.py                  # 세션 및 입력 상태
│       ├── game_state.py               # 최신 DB 게임 상태 동기화
│       ├── ui_api.py                   # HTTP API 어댑터
│       ├── ui_actions.py               # API 호출 및 오류 처리
│       ├── history_metrics.py          # 완료게임·100점 종합점수·정렬·추이
│       ├── ui_language.py                 # 한국어/영어 UI 번역
│       ├── views/                      # 각 화면
│       ├── components/                 # 점수, 대사, 장면, 오디오
│       ├── css/                        # UI 테마
│       └── assets/                     # 이미지, BGM, 소개 및 엔딩 리소스
├── tests/
│   ├── history/test_history_revision.py # 이력 오프라인 회귀 테스트
│   └── score/                         # 공감·XGBoost 학습 및 평가
├── requirements.txt
└── .gitignore
```

| SCORE 관련 핵심 파일 | 역할 |
|---|---|
| `services/conversation_manager.py` | 한 턴의 전체 AI 처리, 13개 특징값 및 DB 저장용 결과 구성 |
| `services/llm_service.py` | GPT 호출, 응답·분석 JSON 검증 |
| `services/empathy_service.py` | 공감 모델 로드 및 예측 |
| `services/score_service.py` | 특징값 검증, 내부 점수 모델 호출, 정수화 |
| `score/score_server.py` | XGBoost 4개 모델 로드, 모델별 DataFrame 구성 및 원본 예측 |
| `services/game_manager.py` | 점수 반영, 턴 및 게임 진행 규칙 |
| `services/episode_manager.py` | 오프닝 대사 및 에피소드 처리 |
| `routers/game.py` | 요청 검증, DB 상태 복원, 트랜잭션, 공개 응답 |

위 표의 SCORE 파일 경로는 `src/backend/` 기준이다. 별도 점수 서버 실행 없이 `main.py`에서 통합 서비스를 운영한다.
