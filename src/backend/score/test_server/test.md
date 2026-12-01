# HEARTLINE 프로젝트 구조 및 동작 흐름

## 1. 전체 프로젝트 폴더 구조

```text
Dating_simulation/
│
├── .gitignore
│
└── src/
    └── backend/
        └── score/
            │
            ├── model/
            │   ├── llm_generated_data.csv
            │   ├── training_results.csv
            │   │
            │   └── saved_models/
            │       ├── type_a_affection_model.pkl
            │       ├── type_a_trust_model.pkl
            │       ├── type_b_affection_model.pkl
            │       └── type_b_trust_model.pkl
            │
            ├── score_rule.md
            │
            └── test_server/
                ├── app.py
                ├── score_server.py
                │
                ├── config/
                │   ├── __init__.py
                │   ├── characters.py
                │   ├── episodes.py
                │   └── settings.py
                │
                ├── core/
                │   ├── __init__.py
                │   ├── conversation_manager.py
                │   ├── episode_manager.py
                │   └── game_manager.py
                │
                ├── prompts/
                │   ├── __init__.py
                │   ├── analysis_prompt.py
                │   ├── prompt_builder.py
                │   ├── response_prompt.py
                │   └── system_prompt.py
                │
                ├── services/
                │   ├── __init__.py
                │   ├── llm_service.py
                │   └── score_service.py
                │
                └── ui/
                    └── __init__.py
```

---

## 2. 폴더별 역할

### 2-1. app.py

서비스의 메인 실행 파일이다.

- 사용자 입력 처리
- 게임 실행 및 화면 구성
- 각 기능 모듈 호출
- 게임 진행 결과 전달

### 2-2. config/ - 설정 관리

게임에서 사용하는 기본 설정을 관리한다.

| 파일 | 역할 |
|---|---|
| characters.py | 캐릭터 유형 및 캐릭터 설정 |
| episodes.py | 에피소드 구성 및 진행 설정 |
| settings.py | API 및 환경 설정 |

### 2-3. core/ - 게임 진행 관리

게임의 전체적인 흐름과 상태를 관리한다.

| 파일 | 역할 |
|---|---|
| conversation_manager.py | 대화 진행 관리 |
| episode_manager.py | 에피소드 진행 관리 |
| game_manager.py | 전체 게임 상태 관리 |

### 2-4. prompts/ - 프롬프트 관리

LLM에게 전달하는 역할과 지시사항을 관리한다.

| 파일 | 역할 |
|---|---|
| system_prompt.py | AI의 기본 역할과 규칙 |
| analysis_prompt.py | 사용자 대화 분석 지시 |
| response_prompt.py | 캐릭터 답변 생성 지시 |
| prompt_builder.py | 프롬프트 조립 |

### 2-5. services/ - AI 기능 처리

실제 AI 기능과 점수 처리 요청을 담당한다.

| 파일 | 역할 |
|---|---|
| llm_service.py | LLM 호출 및 응답 처리 |
| score_service.py | 점수 예측 요청 및 결과 처리 |

### 2-6. score_server.py - 점수 예측 서버

FastAPI 기반의 점수 예측 서버이다.

- 캐릭터 유형 A/B 확인
- 해당 유형에 맞는 XGBoost 모델 선택
- 호감도 변화량 예측
- 신뢰도 변화량 예측
- 예측 결과 반환

### 2-7. model/ - 학습 데이터 및 모델 관리

XGBoost 학습 데이터와 학습된 모델을 보관한다.

| 파일 | 역할 |
|---|---|
| llm_generated_data.csv | LLM 기반 학습 데이터 |
| training_results.csv | 모델 학습 결과 |
| type_a_affection_model.pkl | A 유형 호감도 예측 모델 |
| type_a_trust_model.pkl | A 유형 신뢰도 예측 모델 |
| type_b_affection_model.pkl | B 유형 호감도 예측 모델 |
| type_b_trust_model.pkl | B 유형 신뢰도 예측 모델 |

---

## 3. 전체 처리 과정

```text
사용자 음성 또는 텍스트 입력
           |
           v
         app.py
           |
           v
         core/
    게임 상태 및 대화 관리
           |
           v
     llm_service.py
           |
           v
        prompts/
           |
           v
      LLM 호출
           |
     +-----+------+
     |            |
     v            v
  대화 분석     캐릭터 답변 생성
     |
     v
  6가지 대화 특성 분석
     |
     v
Python에서 추가 특성 계산
     |
     v
  score_service.py
     |
     v
  score_server.py
     |
     v
 XGBoost 모델 선택
     |
     v
호감도 / 신뢰도 변화량 예측
     |
     v
Python 점수 업데이트
     |
     v
게임 상태 갱신 및 결과 반영
```

### 3-1. 사용자 입력

사용자가 음성 또는 텍스트로 캐릭터에게 말을 건다.

### 3-2. 게임 상태 확인

`core/` 모듈에서 현재 캐릭터, 이전 대화 내용, 에피소드 진행 상태 등을 관리한다.

### 3-3. LLM 대화 처리

`llm_service.py`와 `prompts/`를 통해 LLM에 대화 내용을 전달한다.

LLM은 다음 두 가지 역할을 수행한다.

1. 사용자 대화의 감정 및 특성 분석
2. 캐릭터 성격과 대화 맥락에 맞는 답변 생성

### 3-4. 대화 특성 분석

LLM은 대화를 분석하여 다음 6가지 특성을 추출한다.

| 특성 | 설명 |
|---|---|
| preference_match | 캐릭터 취향과 일치하는 정도 |
| dislike_match | 캐릭터 비선호 요소와 충돌하는 정도 |
| empathy | 공감 정도 |
| interest | 대화에 대한 관심도 |
| sincerity | 진정성 |
| context_match | 이전 대화와의 맥락 일치 |

Python은 추가로 다음 3가지 값을 계산하거나 관리한다.

- repetition_count: 반복 발언 횟수
- previous_affection: 이전 호감도
- previous_trust: 이전 신뢰도

최종적으로 XGBoost에 총 9개의 입력 특성을 전달한다.

### 3-5. XGBoost 점수 예측

`score_service.py`가 FastAPI의 `score_server.py`에 점수 예측을 요청한다.

캐릭터 유형에 따라 서로 다른 모델을 선택한다.

| 캐릭터 유형 | 호감도 모델 | 신뢰도 모델 |
|---|---|---|
| A 안정형 | type_a_affection_model | type_a_trust_model |
| B 즉흥형 | type_b_affection_model | type_b_trust_model |

총 4개의 XGBoost 모델을 사용한다.

XGBoost는 최종 점수가 아닌 호감도와 신뢰도의 변화량을 예측한다.

### 3-6. Python 점수 업데이트

Python은 XGBoost가 예측한 변화량을 적용한다.

- 한 턴의 변화량: -10 ~ +10
- 최종 호감도 범위: 0 ~ 100
- 최종 신뢰도 범위: 0 ~ 100

예를 들어 현재 호감도가 20이고 예측 변화량이 +5라면 최종 호감도는 25가 된다.

부정적인 대화에서는 점수가 감소할 수도 있다.

### 3-7. 게임 상태 갱신

업데이트된 점수와 대화 내용을 바탕으로 다음 턴과 에피소드를 진행한다.

---

## 4. 핵심 기술별 역할

| 기술 | 담당 기능 |
|---|---|
| Python | 전체 게임 로직 및 점수 계산 |
| Streamlit | 사용자 인터페이스 |
| FastAPI | 점수 예측 API 서버 |
| LLM | 대화 분석 및 캐릭터 답변 생성 |
| XGBoost | 호감도 및 신뢰도 변화량 예측 |
| PostgreSQL | 데이터 저장용 DB로 계획된 구성 |

---

## 5. 이번 구조의 핵심

1. 게임 진행 기능을 core 폴더로 분리
2. 캐릭터와 에피소드 설정을 config 폴더로 분리
3. LLM 프롬프트를 prompts 폴더로 분리
4. LLM 및 점수 처리 기능을 services 폴더로 분리
5. 점수 예측 서버를 score_server.py로 분리
6. 유형별 XGBoost 모델을 별도로 관리

이러한 구조를 통해 특정 기능을 수정할 때 다른 기능에 미치는 영향을 줄이고, 향후 기능 추가 및 유지보수를 쉽게 할 수 있다.