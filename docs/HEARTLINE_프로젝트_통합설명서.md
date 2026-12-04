# HEARTLINE | 프로젝트 통합 기술 설명서


## 목차

1. [프로젝트 개요](#1-프로젝트-개요)
2. [전체 시스템 구조](#2-전체-시스템-구조)
3. [게임 기본 규칙](#3-게임-기본-규칙)
4. [LLM 대화 처리](#4-llm-대화-처리)
5. [점수 산정](#5-score--호감도신뢰도-산정-핵심)
6. [음성 처리](#6-audio--음성-처리)
7. [데이터베이스](#7-데이터베이스-연동-및-데이터-저장)
8. [UI와 게임 상태](#8-ui-및-게임-상태)
9. [엔딩 및 소통 유형](#9-엔딩-및-완료-게임-분석)
10. [API와 파일 구조](#10-api-구성-및-주요-파일)
11. [실행 및 배포](#11-실행-및-배포)
12. [운영 보안과 출시 점검](#12-운영-보안과-출시-점검)

---

## 1. 프로젝트 개요

HEARTLINE은 사용자가 AI 캐릭터를 선택하고 음성 또는 텍스트로 자유롭게 대화하며 관계를 발전시키는 시뮬레이션이다. 정해진 선택지 대신 실제 발언을 분석하고 관계 점수에 따라 캐릭터의 반응과 엔딩을 구성한다.

**핵심 기능:** 4종 캐릭터, 3개 에피소드, 총 15턴, 실시간 음성 인식·합성, 유형별 관계 점수, 플레이 기록 및 소통 유형 분석.

| 계층 | 기술 | 역할 |
|---|---|---|
| UI | Streamlit, JavaScript MediaRecorder | 화면, 커스텀 마이크, 입력 확인, 재생 |
| API | FastAPI, Pydantic, Uvicorn | 인증, 게임 처리, 모델·음성 연동 |
| DB | PostgreSQL / psycopg | 회원, 게임 세션, 턴, 결과 |
| LLM | OpenAI Chat Completions | 발화 분석, NPC 응답, 소통 유형 |
| ML | XGBoost, pandas, joblib | 호감도·신뢰도 변화량 |
| 공감 | 문자 TF-IDF, SGDClassifier | 공감 유형 4개 추론 |
| 음성 | OpenAI / Perso STT, OpenAI / Typecast TTS, NumPy, FFmpeg | 음성 전처리·인식·합성 |
| 협업 | Git, GitHub | 버전·통합 관리 |



## 2. 전체 시스템 구조

```mermaid
flowchart TD
    U[사용자] --> UI[Streamlit Frontend]
    UI -->|녹음 파일| STT[FastAPI STT 라우터]
    STT --> CHECK[음성 보정 및 OpenAI / Perso STT]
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
    UI -->|NPC 음성 재생 요청| TTS[FastAPI TTS: OpenAI / Typecast]
    DB -->|저장된 NPC 대사| TTS
    TTS -->|MP3 음성| UI
    UI -->|15턴 완료 후 결과 보기| END[엔딩 화면]
    END --> ANALYSIS[완료 게임 소통 유형 분석]
    ANALYSIS --> DB
    ANALYSIS --> END
```

- Streamlit은 사용자와 상호작용하고, 실제 게임 처리 및 점수 계산은 FastAPI에서 수행한다.
- 통합 백엔드 포트는 `8000`, Streamlit은 기본 `8501`이다.
- 기존 `8765` 점수 서버 코드는 보존되어 있지만 현재 게임에서는 별도로 실행하지 않는다. `score_service.py`가 같은 프로세스에서 `score_server.py`의 예측 함수를 호출한다.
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

캐릭터의 표시명은 DB를 우선하며 성격 설정과 음성 설정은 별도로 관리한다. 회원가입에는 나이 입력이 남아 있다.

### 3-3. 에피소드 구성

| EP | 장소 및 시간 | 대화 방향 | 누적 턴 |
|---|---|---|---|
| EP1 처음 만나는 날 | 새서울 종로 루프탑 카페, 오후 3시 | 인사, 첫인상, 취향과 관심사 파악 | 1~5 |
| EP2 조금 더 가까워지기 | CGV 동대문 영화 관람 후 청계천 산책, 오후 3시 관람 시작 | 영화 감상, 이전 대화 활용, 개인적인 관심사 | 6~10 |
| EP3 서로의 마음 확인하기 | 종로 포장마차 거리, 저녁 | 감정, 관계, 진심을 확인하는 대화 | 11~15 |

에피소드별 오프닝 지침과 이전 에피소드 연결 맥락을 개선했다. EP2에서는 제공되지 않은 영화 세부 내용을 임의로 확정하지 않도록 하고, EP3에서는 고백을 강제하지 않는다. 각 에피소드의 마지막 턴에서는 새로운 질문이나 주제를 꺼내지 않고 현재 대화를 정리하도록 별도 규칙을 적용한다. 15턴 완료 시 엔딩을 확정하되 마지막 대사를 표시한 뒤 사용자가 결과 보기 버튼을 눌러 이동한다. 영화 정보의 별도 입력 UI는 현재 소스에서 확인되지 않는다.

## 4. LLM 대화 처리

### 4-1. 응답 생성과 분석 분리

LLM은 한 턴에서 서로 다른 두 역할을 수행한다. 분석을 먼저 수행하고 점수 예측 이후 NPC 응답을 생성한다.

1. **대화 분석**: 사용자의 현재 발언, 직전 NPC 발언(EP 첫 턴은 오프닝), 캐릭터 페르소나와 이전 대화 맥락을 참고하여 특징값 6개를 생성한다. 직전 NPC 발언은 맥락으로만 사용하며 평가 대상은 현재 사용자 발언이다.
2. **캐릭터 응답 생성**: 공감 모델 및 XGBoost의 점수 예측과 변경 예정 누적 점수까지 반영하여 NPC 대사를 생성한다. 응답 검증 후 실제 점수와 대화 이력을 한 번만 반영한다.

LLM은 게임의 최종 변화량을 직접 결정하지 않는다. 실제 변화량은 XGBoost가 예측한다. 분석 Temperature는 0.2, 응답 Temperature는 0.7이다. 단, `gpt-6`으로 시작하는 모델에는 temperature를 전달하지 않는다. 코드 기본값은 `gpt-4.1-mini`, 팀 설정값은 `gpt-6-luna`이며 실제 API 지원 여부는 운영 키로 검증해야 한다.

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

`empathy_response_v2.joblib`을 별도 모델로 사용한다. AI Hub 공감형 대화의 청자 응답 및 앞선 대화 맥락을 학습한 문자 TF-IDF(2~5글자 n-gram)와 SGDClassifier(log_loss, One-vs-Rest) 기반 다중 레이블 모델이다. 현재 추론 대상은 NPC 응답이 아니라 사용자 발화이다.

기존에는 이전 대화와 사용자 발언을 맥락으로 두고 새로 생성한 캐릭터 응답의 공감 유형을 예측했다. 현재는 사용자 발언만 다음 형식의 모델 입력으로 구성한다.

```text
[이전 대화]

[캐릭터 응답]
<현재 사용자 발화>
```

`[캐릭터 응답]`은 기존 학습 모델의 입력 형식을 유지하기 위한 구분자이며 실제 분석 대상은 사용자이다. 기존 설명서에 따르면 재구성 CSV와 실제 게임 추론에서 동일한 형식을 사용한다. 기존 API 함수의 context 및 character_message 인수는 호환을 위해 남겨 두되 현재 공감 특성에는 사용하지 않는다.

- 저장된 vectorizer로 벡터화한 후 `predict()`와 `predict_proba()`로 동조·위로·격려·조언을 예측한다.
- 다중 레이블 방식이며 네 점수의 합은 1일 필요가 없다. 각 값은 소수점 4자리로 정리한다. 예측 유형 목록이 비어도 네 점수는 모델 입력에 활용한다.
- LLM의 `empathy`는 현재 사용자 발언의 공감 정도를, 공감 모델 4개 값은 사용자 발언의 구체적인 공감 유형을 나타낸다.
- AI Hub 사이트를 매 턴 호출하지 않고 학습된 로컬 모델로 추론한다.
- 분석 실패 시 임의의 0으로 대체하여 점수를 확정하지 않는다.
- 기존 공감 모델은 맥락이 포함된 청자 발화를 학습했으므로 맥락 없이 사용자 발화만 분석하는 현재 방식에는 분포 차이가 있다. 기존 설명서에는 무례한 발언이 위로로 분류된 사례가 기록되어 있다. 따라서 공감 유형의 정확도와 활용 방식은 추가 검증이 필요하다.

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

### 5-8. 학습 데이터 및 재학습 이력

> 아래 학습·평가 수치는 기존 설명서의 기록을 보존한 것이다. 첨부 ZIP은 src 범위로, 학습 CSV·테스트 코드·평가 로그가 없어 독립 재현하지 않았다.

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

학습·평가 작업과 운영 추론을 분리한다. 팀원은 시연을 위해 모델을 재학습할 필요가 없다. 학습 코드 및 데이터는 원본 저장소의 tests/score 경로에서 별도 확인한다.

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

## 6. AUDIO — 음성 처리

### 6-1. 입력 경로 (STT)

```mermaid
flowchart TD
    A[브라우저 마이크] --> B[MediaRecorder]
    B --> C[POST /speech/transcribe]
    C --> D[FFmpeg 전처리 및 음성 검사]
    D --> E{STT_PROVIDER}
    E -->|openai| F[OpenAI STT]
    E -->|perso| G[Perso STT]
    F --> H[후보 텍스트]
    G --> H
    H --> I[사용자 확인 및 수정]
    I --> J[정식 턴 전송]
```

- 커스텀 녹음 컴포넌트 `components/ui07_mic`은 MediaRecorder를 사용하며 브라우저 지원 형식(WebM/MP4/Ogg)을 선택한다. 에코 제거, 노이즈 억제, AGC를 끄도록 요청하고 녹음 중 BGM을 일시 정지한다. 실제 브라우저/장치의 설정 적용 여부는 다를 수 있다.
- 녹음 ID와 audio_version으로 동일 녹음 재인식을 방지한다. 녹음 후 자동으로 multipart 요청을 보내고 텍스트를 draft_text에 저장한다.
- FFmpeg로 16kHz mono WAV 변환, 동적 음량 보정, 앞 0.4초·뒤 0.3초 무음 추가를 시도한다. 실패 시 원본으로 계속 처리한다.
- 검사 이후 별도 RMS 정규화로 목표 0.08, 최대 증폭 4배, peak 0.95 제한을 적용한다. 보정 여유가 없으면 오히려 감쇠할 수 있다.

| 검사 | 현재 코드 |
|---|---|
| 음성 길이 | 0.3~30초 (전처리된 신호 기준) |
| 무음 RMS | 0.003 미만 |
| 무음 확률 | 0.6 초과 시 오류 (공급자가 제공할 때) |
| 낮은 신뢰도 | 0.6 미만이면 검토 필요 |
| 텍스트 길이 | 200자 초과 경고, 정식 턴은 1~200자 |
| 공급자 | STT_PROVIDER=openai 또는 perso |

OpenAI는 STT_MODEL 설정을 사용한다. STT_KEYWORDS로 관련 키워드 기능을 제어할 수 있다. Perso는 별도 키 및 공간 ID가 필요하며 신뢰도가 없는 결과는 검토 대상으로 표시한다. 두 공급자 간 자동 전환은 보장하지 않는다. STT 단계에서는 점수를 변경하거나 턴을 저장하지 않는다.

### 6-2. 출력 경로 (TTS)

```text
오프닝 / 저장된 NPC 대사
→ 캐릭터 음성 매핑 + 점수·직전 문맥
→ 공급자 선택 및 캐시 조회
→ Typecast(조건 충족 시) / OpenAI
→ 합성 및 후처리
→ 자동 재생 / 다시 듣기
```

| 항목 | 구현 |
|---|---|
| 기본 공급자 | OpenAI |
| 선택 공급자 | Typecast |
| Typecast 적용 조건 | TTS_PROVIDER=typecast, API 키 및 캐릭터별 typecast_voice_id |
| Typecast 기본 설정 | ssfm-v30, emotion=auto |
| 폴백 | Typecast 실패 또는 조건 미충족 시 OpenAI 경로 |
| OpenAI 음성 | 남성 cedar, 여성 shimmer |
| 즉흥형 여성 | 음높이 +2반음 보정 |
| 캐시 | .cache/tts/ 아래 음성 파일 |
| 재생 | 오프닝·매 턴 자동 재생, 다시 듣기 버튼 |

**첨부 소스 확인 결과:** characters.json의 4개 캐릭터 모두 typecast_voice_id가 없다. 따라서 환경변수를 바꾸는 것만으로는 Typecast가 활성화되지 않는다. 실제 사용 가능한 보이스 ID를 설정하고 공급자를 검증해야 한다. 음성 JSON의 이름/유형 표기와 LLM 캐릭터 설정의 이름도 서로 다르므로 공개 전에 DB 표시명 기준으로 정합성을 맞춘다.

자동 재생은 브라우저 정책에 따라 제한될 수 있으며, 공급자 실패 시 자막으로 게임을 진행할 수 있다. Perso 사전 더빙용 /perso/ 라우트는 통합 앱에서 공개하지 않는다. Perso의 실시간 STT는 별도로 사용 가능하다.

### 6-3. 관련 파일

| 경로 (src 기준) | 역할 |
|---|---|
| backend/core/config/voice_config.py | 공급자, 모델, 제한값 |
| backend/core/config/data/characters.json | 음성·말투·보이스 설정 |
| backend/services/voice/audio_check.py | 디코딩, 무음 검사, 전처리·정규화 |
| backend/integrations/voice/stt.py | STT 분기·후처리 |
| backend/integrations/voice/tts.py | 음성 합성·캐시·폴백 |
| backend/integrations/voice/typecast.py | Typecast 요청 및 감정 스타일 |
| backend/integrations/voice/perso.py | Perso API |
| backend/routers/voice.py | 음성 API |
| frontend/components/ui07_audio.py | 인식·입력·재생 |
| frontend/components/ui07_mic/ | 브라우저 녹음 컴포넌트 |

디버그 설정은 운영 시 끈다. last_raw 및 last_sent 파일은 전처리 전후의 진단용이며 last_sent는 최종 RMS 정규화 이전에 저장되므로 실제 전송 바이트와 동일하다고 볼 수 없다.


## 7. 데이터베이스 연동 및 데이터 저장

### 7-1. 실제 테이블 구조

SQL 정의는 다음 5개 테이블로 구성된다. 실제 배포 DB의 적용 상태는 별도 확인한다.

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

## 8. UI 및 게임 상태

### 8-1. 플레이 화면

- 호감도와 신뢰도, 에피소드별 진행률(0~5턴), 배경·표정, 직전 대사와 이전 대화
- 호감도 0~19: dislike, 20~69: default, 70~100: like
- 사용자 확인/수정 Form, 오프닝 및 마지막 NPC 응답 자동 재생, 다시 듣기
- 오프닝이 없으면 에피소드마다 한 번 자동 재시도 후 수동 재시도 제공
- 5·10턴 이후 입력을 숨기고 다음 에피소드 버튼, 15턴 이후 결과 보기 버튼 제공

### 8-2. 입력과 중복 처리

```text
STT 결과 → draft_text → st.form 제출
→ 길이 검증 → pending(expected_turn, request_id, user_utterance)
→ 게임 API → DB 저장 → apply() → rerun → prepare_page() 입력 초기화
```

API 실패 시 pending을 보존하고 동일 요청으로 재시도한다. 저장 성공 시 녹음 버전을 증가시키고 입력창을 초기화한다. 서버의 최신 게임 상태를 조회해 이미 저장된 요청과 동기화한다.

**미해결 회귀 테스트:** 정상 STT 문장이 보이는 상태에서도 1~200자 검증 문구가 표시된 사례가 보고되었다. Form 제출 순간의 text 길이와 draft_text 길이, 녹음 ID 및 rerun 순서를 검증해야 한다. 화면 문장이 보인다는 사실만으로 서버 전송값이 일치한다고 단정할 수 없다. 공개 배포 전 해결하고 입력 원문을 운영 로그에 남기지 않는다.

### 8-3. 상태의 영속성

DB에는 정식 턴과 게임 점수·결과가 저장된다. Streamlit 입력 상태와 서버의 오프닝/언어/인증 토큰은 메모리 기반이다. 서버 재시작 또는 다중 워커 운영 시 오프닝과 언어 설정이 유실될 수 있으므로 운영 확장 전 영속 저장 또는 공유 상태로 이전한다.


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

### 9-2. 완료 게임 분석

완료 상태에서 POST /games/{gid}/analysis를 호출해 플레이 대화 기반 소통 유형을 최대 300자로 저장한다. 엔딩 화면에서 자동 요청하며 실패 시 재시도를 제공한다. 저장된 결과가 있으면 재생성을 생략한다. 실제 심리 진단이 아니고 관계 점수에 영향을 주지 않는다.

기존 DB에서 엔딩 기준이 다른 경우 제약조건과 완료 SQL을 일치시키는 별도 마이그레이션이 필요하다. Git pull만으로 기존 DB 제약조건은 변경되지 않는다. 운영 DB에 적용하기 전에 백업하고 스테이징에서 검증한다.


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
│   │   ├── integrations/voice/         # OpenAI STT/TTS, Perso, Typecast, 재시도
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
├── tests/score/                        # 학습·평가·실험 자료 (기존 문서 기준)
├── requirements.txt                   # 저장소 루트에서 별도 확인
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

위 표의 SCORE 파일 경로는 `src/backend/` 기준이다. 실제 첨부 소스의 통합 진입점은 `src/backend/main.py`이다. 별도 점수 서버 실행 없이 `main.py`에서 통합 서비스를 운영한다.

## 11. 실행 및 배포

### 11-1. 사전 준비

- Python 환경(첨부 pyc 기준 개발 환경은 Python 3.12), PostgreSQL, FFmpeg 및 외부 API 키
- 원본 저장소 루트 requirements.txt 확인. 첨부에는 frontend/requirements-ui.txt만 포함되어 있으므로 전체 의존성 설치 재현은 원본에서 수행한다.
- XGBoost 모델 4개와 empathy joblib 1개가 지정 경로에 존재해야 한다. 신뢰할 수 있는 모델 파일만 로드한다.
- 새 DB는 users → characters → game_sessions → game_turns → perso_jobs → indexes 순으로 SQL 의존성을 확인하여 생성하고 A/B 남녀 캐릭터를 등록한다. 기존 공용 DB는 초기화하지 않는다.

```powershell
cd D:ihuman9\Dating_simulation
git status -sb
git switch integration
git pull --ff-only origin integration
python -m pip install -r requirements.txt
python -m pip install -r src/frontend/requirements-ui.txt
```

### 11-2. 환경변수

src/.env에 아래 예시를 참고해 실제 운영 비밀값을 넣는다. API 모델 문자열은 팀 설정 및 소스 기본값을 반영한 예시로, 계정에서 지원되는지 확인 후 사용한다.

```dotenv
DATABASE_URL=postgresql://USER:PASSWORD@HOST:5432/DBNAME?sslmode=require
OPENAI_API_KEY=
OPENAI_MODEL=gpt-6-luna

HEARTLINE_API_URL=http://127.0.0.1:8000
UI_PREVIEW_MODE=0

# 음성
VOICE_PROVIDER=openai
STT_PROVIDER=openai
STT_MODEL=gpt-transcribe
STT_KEYWORDS=off
STT_DEBUG_SAVE=off

TTS_PROVIDER=openai
TTS_MODEL=gpt-4o-mini-tts
TYPECAST_API_KEY=
TYPECAST_MODEL=ssfm-v30
TYPECAST_EMOTION=auto

# Perso STT 사용 시에만
PERSO_API_KEY=
PERSO_SPACE_SEQ=
PERSO_BASE_URL=https://api.perso.ai
```

- 기존 TS_PROVIDER는 오타이며 정확한 이름은 TTS_PROVIDER이다.
- Typecast 보이스 ID와 키를 준비한 뒤 TTS_PROVIDER=typecast로 전환한다.
- SCORE_API_URL은 현재 통합 점수 경로에 필요하지 않다.
- src/.env를 우선 사용한다. 실행 환경에 이미 설정된 환경변수가 있으면 해당 값이 우선할 수 있다.
- HEARTLINE_ALLOW_PLAINTEXT_PASSWORDS는 현재 등록된 game.py 인증 경로의 평문 허용을 차단하지 못하므로 운영 안전장치로 간주하지 않는다.
- 실제 키, DB 접속 문자열, 녹음 파일은 Git 및 배포 문서에 포함하지 않는다.

### 11-3. 로컬 실행

터미널 1:

```powershell
python -m uvicorn backend.main:app --app-dir src --host 127.0.0.1 --port 8000
```

터미널 2:

```powershell
$env:PYTHONPATH = "$PWD\src"
python -m streamlit run src/frontend/app.py --server.port 8501
```

| 접속 | 주소 |
|---|---|
| 게임 UI | http://localhost:8501 |
| API 문서 | http://127.0.0.1:8000/docs |
| 상태 확인 | http://127.0.0.1:8000/health |

health의 정상 기대값은 status=ok, database=true, models_loaded=true, model_count=4이다. 공감 모델은 별도 시작 로딩 대상이며 health에는 집계되지 않는다. 별도 8765 서버는 실행하지 않는다.

### 11-4. 서버 배포 구성 (권장안, 미적용)

```mermaid
flowchart LR
    U[사용자 브라우저] -->|HTTPS| P[Reverse proxy]
    P --> UI[Streamlit 8501]
    UI -->|내부 네트워크| API[FastAPI 8000]
    API --> DB[(PostgreSQL)]
    API --> AI[외부 AI·음성 API]
```

초기 사내 시연은 단일 FastAPI 프로세스에서 운영한다. Streamlit 서비스와 API를 프로세스 관리자로 실행하고 HTTPS 프록시에서 WebSocket을 지원한다. 브라우저 마이크는 localhost 또는 HTTPS 보안 컨텍스트에서 확인한다. 별도 컨테이너라면 HEARTLINE_API_URL은 API 서비스 주소로 설정한다. API·DB 포트는 외부에 직접 공개하지 않고 비밀값 주입, 로그 관리, 상태 점검, 재시작 정책을 구성한다. 다중 워커는 공유 세션·오프닝·언어 상태 보완 후 적용한다.

## 12. 운영 보안과 출시 점검

### 12-1. 인증 및 데이터 관리 현황

실제 main.py는 game.py의 인증을 사용한다. 로그인 ID는 영문·숫자 4~20자(이메일 아님), 비밀번호 8~64자, 가입 시 이름·나이와 두 동의를 받는다. 신규 비밀번호는 PBKDF2-HMAC-SHA256(600,000회, 랜덤 salt) 해시로 저장한다. 기존 평문 비밀번호 비교 분기가 여전히 존재하고 토큰은 만료 정책 없이 프로세스 메모리에 저장된다. 별도 common_auth_router.py는 현재 등록된 경로가 아니다.

대화 기록은 자동 학습에 사용하는 코드가 확인되지 않았다. 다만 외부 LLM·음성 서비스로 처리가 필요한 데이터가 전달되고 TTS 캐시와 STT 로그/진단 파일도 존재한다. 실제 보관 및 삭제 정책은 공급자 설정까지 검증하고 사용자에게 명확히 고지해야 한다.

### 12-2. 공개 배포 전 필수 보완

| 우선순위 | 현재 위험 / 검증 항목 | 필요한 조치 |
|---|---|---|
| P0 | 기존 평문 비밀번호 허용 | 비밀번호 재설정 또는 해시 마이그레이션 후 평문 비교 제거 |
| P0 | 인증 토큰 TTL 없음 / 메모리 보관 | 만료·폐기 정책, 공유 저장소, 로그인 제한 적용 |
| P0 | STT 원문 로그 및 음성 캐시 | 로그 원문 제거, 저장·보관기간·삭제 범위 적용, STT_DEBUG_SAVE=off |
| P0 | 발화 입력 오류 보고 | Form 및 rerun 회귀 테스트 후 수정 |
| P0 | 음성 업로드 전체 read() | 업로드 크기·동시성·요청 빈도 제한, 파일 검사 |
| P0 | 외부 API 비용/장애 | 사용자별 한도, 타임아웃·재시도 점검, 장애 모니터링 |
| P0 | 회원 나이 1~100 허용 | 연애 시뮬레이션 공개 대상 및 연령 정책 확정, 가입 검증 반영 |
| P0 | 개인정보·약관 | 동의·삭제·보관 정책 및 실제 구현 검증, 공급자 처리 범위 확인 |
| P1 | 설정별 캐릭터 이름 불일치 | DB, 페르소나 및 음성 이름 통일 |
| P1 | Typecast 설정 불완전 | 보이스 ID 등록 및 폴백 테스트 |
| P1 | DB 연결·모델 버전 관리 | 의존성 고정, DB 마이그레이션/백업, 모델 해시 및 배포 이력 |
| P1 | 오프닝·언어 메모리 상태 | 재시작 복구 및 공유 저장 구현 |
| P1 | 영어 응답 | 한국어 지침과 언어 분기 통합 테스트 |

### 12-3. 출시 승인 체크리스트

- [ ] 새 환경에서 의존성 설치 및 모델 로딩 성공
- [ ] DB 제약조건, 초기 20점 및 15턴 저장 검증
- [ ] 4개 캐릭터 모두 완주, 긍정·부정·반복 발언 비교
- [ ] 네 가지 엔딩의 경계값 35/55/70 검증
- [ ] STT 첫마디, 무음, 200자 초과, 직접 수정, 재녹음, 정상 입력 전송 검증
- [ ] TTS 공급자, 폴백, 자동 재생, 다시 듣기 검증
- [ ] 동일 턴 재전송 및 동시 요청의 중복 저장 방지 검증
- [ ] 인증, 타인 게임 접근 차단, 재시작 복구 검증
- [ ] 완료 게임 분석 자동 실행 및 실패 재시도 검증
- [ ] HTTPS 마이크, 브라우저 호환성, 비용·부하·장애 테스트
- [ ] 개인정보 보호 및 P0 항목 완료

**판정:** 현재 소스는 통합 시연을 위한 기능 구조가 갖춰져 있다. 이 문서는 배포 준비용 기술 설명서이며, 실제 공개 서비스의 안전성 또는 정상 동작을 인증하지 않는다.

