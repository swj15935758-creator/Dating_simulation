# HEARTLINE — 프로젝트 통합 설명서

**AI 음성 대화형 연애 시뮬레이션**  
기준일: 2026-12-03 | 브랜치: `integration` | 확인된 통합 커밋: `b1e27c9`

---

## 1. 프로젝트 개요

HEARTLINE은 사용자가 AI 캐릭터를 선택하고 음성 또는 텍스트로 자유롭게 대화하면서 관계를 발전시키는 연애 시뮬레이션 서비스이다.

정해진 선택지만 고르는 방식이 아니라, 사용자의 실제 발언과 이전 대화 맥락을 바탕으로 캐릭터의 응답을 생성한다. LLM의 대화 분석, AI Hub 데이터 기반 공감 분류 모델, XGBoost 회귀 모델을 결합해 호감도와 신뢰도 변화를 예측한다. 세 에피소드의 대화가 끝나면 최종 관계 점수에 따라 엔딩이 결정된다.

### 1-1. 핵심 기능

- 회원가입·로그인, 캐릭터 및 언어 선택, 게임 진행과 플레이 이력 조회
- 음성 녹음, STT(음성 → 텍스트), 인식 결과 확인·수정, 텍스트 직접 입력
- 캐릭터 성격 및 이전 대화에 맞춘 LLM 응답 생성
- LLM 분석 6개 + 공감 모델 4개 + Python·게임 상태 3개 특징값 구성
- 캐릭터 유형별 XGBoost 모델을 활용한 호감도·신뢰도 변화량 예측
- TTS(텍스트 → 음성), 캐릭터별 목소리 및 감정 표현, 장면별 BGM
- 15턴 진행, 마지막 대사 확인 후 수동 에피소드 전환, 4종 엔딩 및 대화 이력 저장
- 엔딩 화면 진입 시 플레이 대화 기반 사용자 소통 유형 자동 분석

### 1-2. 기술 스택

| 구분 | 기술 | 역할 |
|---|---|---|
| Frontend | Streamlit | 화면, 녹음, 입력 확인, 상태 갱신, 음성 재생 |
| Backend | Python, FastAPI, Pydantic, Uvicorn | API, 요청 검증, AI·DB 연동 |
| Database | PostgreSQL(Neon), psycopg | 사용자, 캐릭터, 게임 상태, 턴별 결과 저장 |
| LLM | OpenAI API (`OPENAI_MODEL`, 통합 설정 기본 `gpt-4.1-mini`) | 응답 생성, 대화 분석, 완료 게임 분석 |
| ML | XGBoost, pandas, joblib | 유형별 호감도·신뢰도 회귀 예측 |
| 공감 분석 | AI Hub 공감형 대화 기반 문자 TF-IDF + SGDClassifier 다중 레이블 모델 | 사용자 발화의 4개 공감 유형 분류 및 확률 반환 |
| Audio | OpenAI STT/TTS, NumPy, FFmpeg / imageio-ffmpeg | 음성 검사, 인식, 합성, 음높이 보정 |
| Media | Perso API 관련 모듈 | 사전 미디어 더빙 제작용; 게임 실시간 음성과 구분 |
| 개발 관리 | Git, GitHub, PyCharm, PowerShell, DBeaver | 협업, 실행, DB 확인 |

## 2. 전체 시스템 구조

```mermaid
flowchart TD
    U[사용자] --> UI[Streamlit Frontend]
    UI -->|녹음 파일| STT[FastAPI STT 라우터]
    STT --> CHECK[음성 사전 검사 및 OpenAI STT]
    CHECK -->|후보 텍스트| UI
    UI -->|확정 텍스트| API[FastAPI 게임 라우터]
    DB[(Neon PostgreSQL)] -->|이전 대화 및 점수| API
    API --> LLM2[LLM 사용자 발화 분석 6개]
    API --> EMP[사용자 발화 공감 모델 4개]
    API --> PY[반복 횟수 및 이전 점수 3개]
    LLM2 --> F[13개 특징값]
    EMP --> F
    PY --> F
    F --> XGB[XGBoost 호감도 및 신뢰도 예측]
    XGB --> SCORE[반올림 및 변경 예정 점수 계산]
    SCORE --> LLM1[변경 예정 점수 기반 NPC 응답 생성]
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
```

- Streamlit은 사용자와 상호작용하고, 실제 게임 처리 및 점수 계산은 FastAPI에서 수행한다.
- 통합 백엔드 포트는 `8000`, Streamlit은 기본 `8501`이다.
- 기존 `8765` 점수 서버 코드는 보존되어 있지만 현재 게임에서는 별도로 실행하지 않는다. `score_service.py`가 같은 프로세스에서 `score_server.py`의 예측 함수를 호출한다. 12월 3일 백엔드 8000과 프론트엔드 8501만 실행한 상태에서 실제 점수 예측을 확인했다. 팀원 변경으로 별도 `api_server.py`는 삭제되고 `main.py`가 통합 실행 진입점으로 유지된다.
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

12월 3일 캐릭터 성격·가치관·선호 및 비선호·관계 스타일을 구체화하고 캐릭터 설정의 나이 항목을 제거했다. Type B의 기존 UI 자유형 표기는 팀원 커밋 `aa1a3d8`에서 즉흥형으로 변경되었다. 회원가입 나이 입력은 별도 항목이며 이번 변경 대상이 아니다.

### 3-3. 에피소드 구성

| EP | 장소 및 시간 | 대화 방향 | 누적 턴 |
|---|---|---|---|
| EP1 처음 만나는 날 | 새서울 종로 루프탑 카페, 오후 3시 | 인사, 첫인상, 취향과 관심사 파악 | 1~5 |
| EP2 조금 더 가까워지기 | CGV 동대문 영화 관람 후 청계천 산책, 오후 3시 관람 시작 | 영화 감상, 이전 대화 활용, 개인적인 관심사 | 6~10 |
| EP3 서로의 마음 확인하기 | 종로 포장마차 거리, 저녁 | 감정, 관계, 진심을 확인하는 대화 | 11~15 |

에피소드별 오프닝 지침과 이전 에피소드 연결 맥락을 개선했다. EP2에서는 제공되지 않은 영화 세부 내용을 임의로 확정하지 않도록 하고, EP3에서는 고백을 강제하지 않는다. 각 에피소드의 마지막 턴에서는 새로운 질문이나 주제를 꺼내지 않고 현재 대화를 정리하도록 별도 규칙을 적용한다. 15턴 완료 시 엔딩을 확정하되 마지막 대사를 표시한 뒤 사용자가 결과 보기 버튼을 눌러 이동한다. 영화 정보의 별도 입력 UI는 초기 설계에 있었으나 현재 통합 UI에서의 적용 여부는 별도 확인이 필요하다.

## 4. LLM 대화 처리

### 4-1. 응답 생성과 분석 분리

LLM은 한 턴에서 서로 다른 두 역할을 수행한다. 12월 3일부터 분석을 먼저 수행하고 점수 예측 이후 NPC 응답을 생성한다.

1. **대화 분석**: 사용자의 현재 발언, 직전 NPC 발언(EP 첫 턴은 오프닝), 캐릭터 페르소나와 이전 대화 맥락을 참고하여 특징값 6개를 생성한다. 직전 NPC 발언은 맥락으로만 사용하며 평가 대상은 현재 사용자 발언이다.
2. **캐릭터 응답 생성**: 공감 모델 및 XGBoost의 점수 예측과 변경 예정 누적 점수까지 반영하여 NPC 대사를 생성한다. 응답 검증 후 실제 점수와 대화 이력을 한 번만 반영한다.

LLM은 게임의 최종 변화량을 직접 결정하지 않는다. 실제 변화량은 XGBoost가 예측한다. 분석 Temperature는 0.2, 응답 Temperature는 0.7로 구분한다. 현재 LLM은 `gpt-4.1-mini`를 유지한다.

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

응답 JSON 형식:

```json
{"reply": "그 영화가 그렇게 좋았어요? 저는 마지막 장면이 특히 기억에 남았어요."}
```

`llm_service.py`는 JSON과 `reply`의 타입 및 빈 문자열 여부를 검증하고 대사를 최대 300자로 제한한다. 분석 JSON은 `features`의 6개 수치와 `reason` 문자열을 검증한다. 특징값은 숫자이며 0~1 범위인지 검사한다. GPT 호출 제한 시간은 40초, SDK 최대 재시도 설정은 1회이다. 영어 음성 입출력은 지원하도록 구성되어 있으나 응답 프롬프트에 한국어 출력 지침이 남아 있어 영어 대화 전체 경로는 추가 검증 대상이다.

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

`empathy_response_v2.joblib`을 별도 모델로 사용한다. AI Hub 공감형 대화의 청자 응답 및 앞선 대화 맥락을 학습한 문자 TF-IDF(2~5글자 n-gram)와 SGDClassifier(log_loss, One-vs-Rest) 기반 다중 레이블 모델이다. 12월 3일에는 기존 모델 자체를 다시 학습하지 않고 **추론 대상을 NPC 응답에서 사용자 발화로 변경**했다.

기존에는 이전 대화와 사용자 발언을 맥락으로 두고 새로 생성한 캐릭터 응답의 공감 유형을 예측했다. 현재는 사용자 발언만 다음 형식의 모델 입력으로 구성한다.

```text
[이전 대화]

[캐릭터 응답]
<현재 사용자 발화>
```

`[캐릭터 응답]`은 기존 학습 모델의 입력 형식을 유지하기 위한 구분자이며 실제 분석 대상은 사용자이다. 재구성 CSV와 실제 게임 추론에서 동일한 형식을 사용한다. 기존 API 함수의 context 및 character_message 인수는 호환을 위해 남겨 두되 현재 공감 특성에는 사용하지 않는다.

- 저장된 vectorizer로 벡터화한 후 `predict()`와 `predict_proba()`로 동조·위로·격려·조언을 예측한다.
- 다중 레이블 방식이며 네 점수의 합은 1일 필요가 없다. 각 값은 소수점 4자리로 정리한다. 예측 유형 목록이 비어도 네 점수는 모델 입력에 활용한다.
- LLM의 `empathy`는 현재 사용자 발언의 공감 정도를, 공감 모델 4개 값은 사용자 발언의 구체적인 공감 유형을 나타낸다.
- AI Hub 사이트를 매 턴 호출하지 않고 학습된 로컬 모델로 추론한다.
- 분석 실패 시 임의의 0으로 대체하여 점수를 확정하지 않는다.
- 기존 공감 모델은 맥락이 포함된 청자 발화를 학습했으므로 맥락 없이 사용자 발화만 분석하는 현재 방식에는 분포 차이가 있다. 실제 테스트에서 무례한 발언이 위로로 분류되는 사례도 관찰되었다. 따라서 공감 유형의 정확도와 활용 방식은 추가 검증이 필요하다.

### 5-5. 모델 입력 예시

```json
{
  "personality_type": "A",
  "features": {
    "preference_match": 0.8,
    "dislike_match": 0.0,
    "empathy": 0.9,
    "interest": 0.8,
    "sincerity": 0.9,
    "context_match": 0.8,
    "empathy_agreement": 0.72,
    "empathy_comfort": 0.81,
    "empathy_encouragement": 0.24,
    "empathy_advice": 0.12,
    "repetition_count": 0,
    "previous_affection": 20,
    "previous_trust": 20
  }
}
```

`personality_type`은 모델 선택값으로 13개 특징값에 포함하지 않는다. 모델 번들에 저장된 `features` 순서로 pandas DataFrame을 구성한 뒤 `.predict()`를 호출한다. 누락·추가 특징값, 잘못된 숫자 및 유한하지 않은 값은 검증에서 거부한다. 위 수치는 설명용 예시이며 실제 추론 결과는 아니다.

### 5-6. XGBoost 모델 4개 구성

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

### 5-8. 모델 학습 데이터와 실제 게임의 차이

XGBoost용 생성 데이터는 **총 700개(Type A 350개, Type B 350개)**이다. 12월 3일 기존 700개 데이터의 사용자 발화를 대상으로 공감 특성 4개를 다시 계산했다. 신규 LLM 호출로 데이터를 재생성하거나 목표 점수를 수정한 것이 아니다.

| 단계 | 처리 |
|---|---|
| 기존 데이터 | `tests/score/data/llm_generated_data.csv` |
| 변경 데이터 | `tests/score/data/llm_generated_data_user_empathy.csv` (700행) |
| 변경 특성 | 동조·위로·격려·조언 4개를 현재 사용자 발화 기준으로 재계산 |
| 유지 항목 | 나머지 9개 특징값, 기존 사용자 발언 및 LLM 제안 목표 점수 |
| 입력 X | 13개 특징값 |
| 목표 y | `llm_suggested_affection_change`, `llm_suggested_trust_change` |
| 학습·검증 | 유형별 350개 중 280개 학습 / 70개 테스트, random_state=42 |
| 최종 저장 | 평가 후 각 유형 전체 350개로 재학습한 모델 4개를 서비스 경로에 적용 |

공감 특성 평균 변화(700개):

| 특성 | 기존 NPC 응답 기준 | 변경 사용자 발화 기준 |
|---|---:|---:|
| 동조 | 0.5092 | 0.4207 |
| 위로 | 0.2500 | 0.2940 |
| 격려 | 0.1567 | 0.1487 |
| 조언 | 0.1144 | 0.1933 |

향후 데이터 생성 코드(`tests/score/xgboost/generate_data.py`)도 사용자 발화 기준 공감 특성을 생성하도록 수정했다. 학습 코드 `train_model.py`, 평가 기록 `tests/score/results/training_results.csv`, 신규 CSV와 운영 모델 4개는 Git 통합 커밋에 포함되었다. 일회성 변환 스크립트 `recalculate_empathy.py`는 이번 커밋에서 제외하고 stash에 보관했다. 학습 코드 실행은 운영 모델을 변경할 수 있으므로 팀원은 시연을 위해 다시 학습할 필요가 없다.

### 5-9. XGBoost 재학습 설정 및 평가 결과

회귀 모델 주요 설정: `n_estimators=100`, `max_depth=2`, `learning_rate=0.05`, `subsample=0.8`, `colsample_bytree=0.8`, `reg_lambda=1`, `random_state=42`, `n_jobs=1`, `objective=reg:squarederror`.

| 모델 | 기존 MAE | 변경 MAE | 기존 RMSE | 변경 RMSE | 기존 방향 일치율 | 변경 방향 일치율 |
|---|---:|---:|---:|---:|---:|---:|
| A 호감도 | 0.9570 | 0.9864 | 1.2226 | 1.2890 | 95.71% | 95.71% |
| A 신뢰도 | 1.7038 | 1.7030 | 2.5082 | 2.5199 | 87.14% | 87.14% |
| B 호감도 | 1.0243 | 0.9945 | 1.3452 | 1.3034 | 92.86% | 92.86% |
| B 신뢰도 | 1.5825 | 1.5108 | 1.9523 | 1.9256 | 85.71% | 84.29% |

MAE 및 RMSE는 LLM 제안 목표 점수와 예측 변화량의 오차이며, 방향 일치율은 정수 반올림 이전 예측값의 부호가 목표값의 부호와 일치하는 비율이다. 유형별 70개 테스트 샘플의 당일 비교 결과이며 최종 운영 모델은 평가 후 전체 데이터로 재학습했다.

평균 MAE는 약 1.3169에서 1.2987로 소폭 감소했고 평균 RMSE는 1.7571에서 1.7595로 거의 동일했다. 방향 일치율은 약 90.36%에서 90.00%로 소폭 낮아졌다. 모델 성능이 전반적으로 향상되었다고 단정하기보다는 사용자 발화를 직접 평가하는 서비스 목적에 맞춰 변경 모델을 선택했다. 신뢰도 모델의 일부 부호 불일치와 낮은 상승 폭은 추가 검토가 필요하다.

학습 데이터의 LLM 제안 점수는 지도학습의 목표값이며 실제 플레이에서는 XGBoost가 변화량을 예측한다. 합성 데이터 기반 평가가 실제 사람의 감정이나 관계를 객관적으로 측정한다는 의미는 아니다. 실제 게임 대화 기록은 자동 학습에 사용하지 않는다.

## 6. AUDIO — 음성 입력 및 출력 처리 (핵심)

### 6-1. 음성 처리 전체 구조

```text
[입력 STT]
마이크 녹음 → WAV 바이트 → 음성 사전 검사 → OpenAI 음성 인식
→ 인식 결과 후처리 → 화면에 후보 텍스트 표시
→ 사용자 확인·수정 → 확정 텍스트를 게임 API로 전달 → LLM/점수 처리

[출력 TTS]
DB에 저장된 NPC 응답 → NPC 음성 재생 버튼
→ TTS용 텍스트 정제·숫자 발음 보정 → 캐릭터 목소리·감정 지시 설정
→ 캐시 조회 / OpenAI TTS → 잘림 검사 및 음높이 보정
→ MP3 바이트 반환 → Streamlit 음성 재생
```

현재 게임의 실시간 음성은 OpenAI STT/TTS이다. Perso는 사전 미디어 제작용 모듈이며 모든 대화를 Perso로 보내는 구조가 아니다.

### 6-2. STT(Speech-to-Text) — 음성에서 텍스트 변환

**① 녹음 및 전송**

`ui07_audio.py`에서 `st.audio_input()`으로 녹음한다. 음성 인식 버튼을 누르면 `recording.wav` 파일의 바이트와 언어 값을 multipart/form-data 형태로 FastAPI `POST /speech/transcribe`에 전달한다. 이 단계 자체는 게임의 정식 턴이 아니다.

**② 사전 음성 검사 — `audio_check.py`**

| 검사 | 현재 설정 또는 처리 |
|---|---|
| 빈 파일 | 바이트 및 디코딩 결과가 비어 있으면 거부 |
| 최소 길이 | 0.6초 |
| 최대 길이 | 30초 |
| 무음 | 정규화된 RMS가 0.008 미만이면 거부 |
| 기본 WAV | 16비트 PCM WAV는 Python `wave`로 읽고 NumPy float로 정규화, 다채널은 평균하여 모노 처리 |
| 기타 형식 | FFmpeg를 이용하여 검사 목적의 16kHz mono PCM으로 디코딩 |
| FFmpeg 탐색 | 시스템 PATH → `imageio-ffmpeg` 패키지 내장 바이너리 순서 |

RMS는 전체 음성 신호의 에너지 크기를 나타내며 `sqrt(mean(pcm**2))`로 계산한다. 최대 진폭(peak)도 계산한다. 이 디코딩은 사전 검사용이며 STT API에는 원래 전달된 오디오 바이트를 사용한다. 모든 업로드 파일을 반드시 16kHz WAV로 새로 저장하는 것은 아니다.

**③ STT API 요청 — `integrations/voice/stt.py`**

- `VOICE_PROVIDER=openai`일 때 실제 OpenAI API를 호출한다.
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
| 신뢰도 미제공 | `None`으로 관리하며 임의의 신뢰도 점수를 만들지 않음 |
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
- 캐시가 없으면 `audio.speech.create()`로 새 음성을 생성한다.

**⑤ 음성 잘림 및 음높이 후처리**

생성된 오디오 길이를 검사한다. 한국어 공백 제외 글자당 0.10초, 영어 단어당 0.28초를 최소 예상 길이로 사용한다. 예상 길이가 1.5초 이상이고 실제 길이가 양수이면서 예상보다 짧으면 한 번 더 합성하고 길이가 더 긴 결과를 선택한다. 12월 3일 팀원 변경(`5f3195a`)으로 재생성 실패 시 첫 음성을 유지하고 실패 로그 및 캐시 안전 저장을 개선했다. 이 검사는 대사의 정확한 발음이나 전체 의미까지 보장하지는 않는다.

캐릭터에 음높이 보정 값이 설정된 경우 FFmpeg의 `aresample → asetrate → aresample → atempo` 필터로 음높이를 조절하고 재생 속도를 보정한다. 보정 실패 시 원본 음성을 반환한다.

**⑥ 프론트엔드 재생 및 실패 대응**

TTS는 성공 시 오디오 바이트와 `audio/mpeg` 응답을 반환한다. 모의 모드에서는 테스트용 WAV 톤을 반환하며 실제 NPC 음성이 아니다. UI는 바이트의 `RIFF` 헤더 여부에 따라 `audio/wav` 또는 `audio/mpeg`로 재생한다. TTS 실패 시 이미 저장된 NPC 대사는 유지되고 텍스트로 게임을 이어갈 수 있다. 팀원 커밋 `8dc3e1e`, `3d40a8c`에서 게임 라우터 TTS 요청 형식을 변경했고 `71cfce6`에서 테마 음원 설정을 WAV에서 MP3로 변경했다. 최종 통합 후 실제 음성 재생은 별도 확인이 필요하다.

### 6-4. 음성 API 안정성 및 미디어

| 항목 | 구현 내용 |
|---|---|
| API 호출 제한 시간 | 음성 SDK 설정 기본 20초 |
| API 재시도 | 최초 1회 + 최대 2회 재시도, 0.8초 기반 지수 백오프; 잘림 재생성은 별도 최대 1회 |
| 텍스트 대체 | STT 실패 시 직접 입력, TTS 실패 시 자막 사용 |
| Mock 모드 | `VOICE_PROVIDER=mock`일 때만 명시적으로 사용, 실제 LLM·DB까지 모의 처리하는 것은 아님 |
| BGM | 프론트엔드 테마의 에피소드별 경로에서 음악 파일을 읽고 `st.audio(autoplay=True, loop=True)`로 재생; 브라우저 자동재생 정책 영향 가능 |
| Perso | 사전 영상·음성 더빙 관련 클라이언트 보존, 임의 로컬 경로를 받는 `/perso/` 관리자 API는 현재 통합 앱에서 공개하지 않음 |

### 6-5. 음성 관련 주요 파일

| 파일 (`src/backend/` 기준) | 역할 |
|---|---|
| `core/config/voice_config.py` | 음성 모델, 언어, 사전 검사 및 재시도 설정 |
| `core/config/voice_paths.py` | 데이터 및 캐시 경로 |
| `core/config/voice_errors.py` | 음성 오류 코드 및 메시지 |
| `core/config/data/keyword_synonyms.json` | 인식 키워드 힌트 |
| `core/config/data/characters.json` | 캐릭터별 음성 설정 |
| `services/voice/audio_check.py` | WAV/FFmpeg 디코딩 및 사전 검사 |
| `integrations/voice/stt.py` | 음성 인식, 후처리 |
| `integrations/voice/tts.py` | 음성 합성, 캐시, 잘림 및 음높이 보정 |
| `services/voice/ko_numbers.py` | 한국어 숫자 발음 정규화 |
| `services/voice/emotion.py` | 대사별 감정·억양 지시 |
| `integrations/voice/retry.py` | 외부 API 제한적 재시도 |
| `routers/voice.py` | STT/TTS/미디어 API |
| `integrations/voice/perso.py` | 사전 더빙 API 연동 |

프론트엔드 `src/frontend/components/ui07_audio.py`는 녹음, 인식 결과 확인, 텍스트 입력, 전송 Form, NPC 음성 및 BGM 재생을 담당한다.

## 7. 데이터베이스 연동 및 데이터 저장

### 7-1. 실제 테이블 구조

현재는 이전 설계서의 단일 `game` 테이블 방식이 아니라 다음 5개 테이블을 사용한다.

| 테이블 | 주요 역할 |
|---|---|
| `users` | 사용자 ID, 로그인 정보, 이름 등 회원 정보 |
| `characters` | 캐릭터 ID, 이름, 성격 유형, 성별 등 선택 정보 |
| `game_sessions` | 게임 ID, 사용자·캐릭터 연결, 현재 EP/턴, 호감도, 신뢰도, 진행 상태, 최종 엔딩 및 결과 |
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

### 7-4. DB 조회 예시 (DBeaver)

```sql
-- 전체 게임 상태
SELECT * FROM game_sessions ORDER BY started_at DESC;

-- 특정 게임의 정식 대화 및 점수
SELECT turn_number, user_utterance, ai_response,
       previous_affection, previous_trust,
       affection_change, trust_change,
       current_affection, current_trust
FROM game_turns
WHERE game_id = '<GAME_UUID>'
ORDER BY turn_number;
```

`<GAME_UUID>`는 조회 대상의 실제 UUID로 교체한다. 운영 시 사용자 정보와 대화 내용을 불필요하게 공유하지 않는다.

## 8. UI 및 게임 상태 갱신

### 8-1. 플레이 화면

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

### 8-2. 최근 전송 처리 개선

12월 2일 커밋 `b75a5e7`에서 아래 3개 파일을 수정했다. 12월 3일에는 이 구조를 유지하면서 마지막 턴의 화면 전환 및 음성·텍스트 입력 처리 로직을 개선했다.

| 파일 | 변경 내용 |
|---|---|
| `src/frontend/components/ui07_audio.py` | `st.form()` 및 `st.form_submit_button()`으로 텍스트와 전송 이벤트를 함께 처리, 반환값을 3개로 변경 |
| `src/frontend/views/ui05_game.py` | `submitted` 기준으로 요청 1회 처리, 1~200자 검증, 기존 pending 재시도 유지 |
| `src/frontend/session.py` | 전송 성공 후 다음 실행에서 `draft_text`를 빈 문자열로 설정 |

처리 순서:

```text
입력/인식 결과 수정 → 확인/전송 Form 제출
→ expected_turn + request_id 포함한 POST 요청
→ FastAPI AI 처리 및 DB 저장 → 성공 응답
→ apply(new, stay_on_play=True)로 게임 상태 반영, pending 제거
→ st.rerun() → prepare_page()에서 텍스트/녹음 초기화
→ 새 대사, 점수, 진행률 출력
```

API 실패 시 입력을 확정적으로 초기화하지 않고 `pending`을 유지하여 동일 요청으로 재시도하도록 한다. `load_game()`은 화면 재실행 때 최신 게임 상태를 GET으로 가져오고 이미 저장된 pending을 발견하면 정리한다. 따라서 GET이 여러 번 호출되는 것 자체는 중복 대화 저장을 의미하지 않는다.

12월 2일 수정은 전송 버튼을 두 번 눌러야 하는 현상과 입력창 잔존 문제를 개선하기 위한 것이다. 12월 3일 수정은 다음과 같다.

### 8-3. 에피소드 마지막 대사 유지 및 화면 전환

| 파일 | 변경 내용 |
|---|---|
| `session.py` | `apply(g, stay_on_play=False)` 인수 추가. 정식 대화 저장 직후에는 플레이 화면에 머물도록 처리 |
| `game_state.py` | 최신 DB 상태가 EP 종료 또는 게임 완료 상태여도 현재 플레이 화면에서 마지막 대사를 확인할 수 있도록 라우팅 조정 |
| `components/ui07_audio.py` | `allow_input` 인수 추가. 마지막 대사의 음성 버튼은 유지하고 입력 Form은 숨김. 음성·텍스트 모드의 반환 및 pending 처리 정리 |
| `views/ui05_game.py` | EP 완료 시 다음 에피소드 버튼, 최종 완료 시 결과 보기 버튼 표시. 버튼으로 전환할 때만 화면 이동 |
| `views/ui07_ending.py` | 엔딩 화면에서 소통 유형 자동 분석 및 재시도 처리 |

5·10턴 완료 시 마지막 NPC 대사, 음성 재생 버튼 및 완료 안내를 유지하며 사용자 입력을 받지 않는다. 다음 에피소드 버튼으로 기존 전환 화면에 진입하고 그 화면의 다음 EP 보기 버튼으로 실제 에피소드를 진행한다. 15턴 완료 후에는 결과 보기 버튼으로 엔딩 화면에 진입한다.

즉흥형 긍정 대화 테스트의 EP1 종료 화면에서 마지막 대사, 음성 재생 버튼, 입력창 숨김 및 다음 에피소드 버튼이 표시되는 것을 확인했다. 이후 EP2·EP3 대화도 진행했다. 최종 통합 이후 실제 음성 재생, 15턴 종료 화면과 사용자 유형 자동 분석 결과는 추가 확인 대상이다.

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

### 9-1-1. 기존 DB 제약조건 변경

- `create_game_sessions.sql`의 `ck_game_sessions_completion` 제약조건과 `update_complete_game_session.sql`의 CASE 기준을 함께 변경했다.
- 이미 생성된 DB에는 파일 수정만으로 제약조건이 자동 변경되지 않으므로 별도 트랜잭션에서 제약조건 변경 및 완료 게임 엔딩 유형 재계산을 수행했다.
- 12월 3일 연결한 DB에서 총 33개 게임 세션을 유지하고 완료 게임 6건의 엔딩 유형을 갱신했다. 실행 결과 `Updated records: 6`, `DB UPDATE SUCCESS`, 완료 게임 유형 `friend` 4건 및 `flirting` 2건을 확인했다. 게임 기록은 삭제하지 않았다.
- 동일한 공용 Neon DB를 이용하는 팀원은 변경된 제약조건을 확인하면 된다. 다른 DB를 사용하는 경우에는 해당 DB에도 변경 사항을 적용해야 한다. DB를 초기화하거나 기존 기록을 삭제할 필요는 없다. DB 스키마 변경은 Git pull만으로 적용되지 않는다.

### 9-2. 완료 게임 소통 유형 분석

`POST /games/{game_id}/analysis`는 완료된 게임의 대화 이력을 바탕으로 게임 내 소통 유형을 LLM으로 분석한다. 결과는 `user_type`에 최대 300자로 저장한다. 이미 분석 결과가 존재하면 재생성을 생략한다. 이는 실제 개인의 심리·성격 진단이 아니며 엔딩 점수에 영향을 주지 않는다.

12월 3일에는 기존 이력 화면의 수동 분석 방식에 더해 엔딩 화면 자동 분석을 구현했다. `views/ui07_ending.py`는 저장된 `user_type`이 없으면 게임별 세션 요청 여부를 확인한 뒤 `/analysis`를 자동 호출하고 최신 게임 상세 정보를 GET으로 조회한다. 결과가 저장되어 있으면 재생성을 생략하며, 실패하면 재시도 버튼을 표시한다. 분석 결과는 기존 `show_user_type()`을 통해 표시한다. 엔딩 화면에서의 실제 자동 분석 완료 및 재시도 동작은 추가 검증이 필요하다.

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
| GET | `/games` | 본인 플레이 이력 |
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
│       ├── views/                      # 각 화면
│       ├── components/                 # 점수, 대사, 장면, 오디오
│       ├── css/                        # UI 테마
│       └── assets/                     # 이미지, BGM, 소개 및 엔딩 리소스
├── tests/score/                        # 학습·평가·실험 자료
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

위 표의 SCORE 파일 경로는 `src/backend/` 기준이다. 12월 3일 팀원 변경으로 `src/backend/api_server.py`는 제거되었다. 별도 점수 서버 실행 없이 `main.py`에서 통합 서비스를 운영한다.

## 11. 실행 방법 및 팀원 환경 구성

### 11-1. 최신 코드와 환경 준비

Windows PowerShell, 프로젝트 루트 및 기존 가상환경 사용 기준:

```powershell
cd D:\aihuman9\Dating_simulation
git status -sb
git fetch origin
git switch integration
git pull --ff-only origin integration
python -m pip install -r requirements.txt
python -m pip install -r src/frontend/requirements-ui.txt
```

수정 중인 코드가 있으면 먼저 확인 및 보존한다. 모델 직렬화 호환을 위해 scikit-learn, XGBoost, joblib, pandas, NumPy는 학습 환경과 맞추는 것이 좋다. 패키지 버전이 다르면 모델 로드 경고 또는 추론 실패가 발생할 수 있다.

### 11-2. 환경변수 예시

`src/.env`에 실제 팀 환경에 맞는 값을 설정한다. 아래 내용은 비밀값을 제외한 예시이며 실제 DB 주소나 비밀번호는 포함하지 않는다.

```dotenv
DATABASE_URL=postgresql://USER:PASSWORD@HOST:5432/DBNAME?sslmode=require
OPENAI_API_KEY=YOUR_API_KEY
OPENAI_MODEL=gpt-4.1-mini
HEARTLINE_API_URL=http://127.0.0.1:8000
UI_PREVIEW_MODE=0
VOICE_PROVIDER=openai
STT_MODEL=gpt-transcribe
TTS_MODEL=gpt-4o-mini-tts
STT_KEYWORDS=on
```

기존 환경의 `AI_API_KEY`도 호환된다. 음성 모델 문자열은 현재 프로젝트 설정을 그대로 예시로 제시한 것이며 공급자 API의 실제 지원 모델명은 별도 확인한다. Perso 사전 제작을 사용하는 경우 팀 환경에 맞는 Perso 키 및 공간 설정을 별도로 준비한다.

### 11-3. 백엔드와 프론트엔드 실행

터미널 1 — 프로젝트 루트:

```powershell
python -m uvicorn backend.main:app --app-dir src --port 8000
```

- Swagger: http://127.0.0.1:8000/docs
- Health: http://127.0.0.1:8000/health

정상 연결 시 확인된 예시:

```json
{"status":"ok","database":true,"models_loaded":true,"model_count":4}
```

`model_count: 4`는 XGBoost 모델만 집계한 숫자다. 공감 모델은 별도로 서버 시작 시 로드된다. health의 DB 항목은 연결 여부를 나타내며 모든 SQL의 성공까지 보장하지 않는다.

터미널 2 — 프론트엔드:

```powershell
cd D:\aihuman9\Dating_simulation
python -m streamlit run src/frontend/app.py --server.port 8501
```

접속: http://localhost:8501

팀원은 각자 로컬 FastAPI와 Streamlit을 실행하고 공용 Neon DB에 접속한다. `127.0.0.1`은 각 팀원의 컴퓨터를 뜻한다. `.env`, 의존성, 모델 파일, 브랜치 상태, 포트 충돌을 확인한다. 기존 공용 DB가 구성되어 있다면 초기화 SQL을 다시 실행하거나 데이터를 삭제할 필요가 없다. 공용 DB의 변경된 엔딩 제약조건을 확인하고 별도 DB 환경에만 필요한 변경을 적용한다. 별도 8765 점수 서버는 실행하지 않는다.
