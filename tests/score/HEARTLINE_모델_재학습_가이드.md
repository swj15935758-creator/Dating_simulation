# HEARTLINE 모델 재학습 가이드

> 목표: 팀원이 검증한 700개 데이터로 호감도·신뢰도 모델을 다시 학습한다.

## 한눈에 보는 학습 순서

```mermaid
flowchart TD
    A["① AI Hub 원본 ZIP"] --> B["② 공감 학습 데이터 생성"]
    B --> C["③ 공감 모델 학습 (.joblib)"]
    D["팀원이 검증한 CSV 700개"] --> E["④ 공감값 4개 재계산"]
    C --> E
    E --> F["⑤ XGBoost 모델 4개 학습 (.pkl)"]
    F --> G["⑥ 실제 게임 테스트"]
    classDef data fill:#e8effb,stroke:#7b99c8,color:#233653
    classDef model fill:#f9e5ee,stroke:#b65b83,color:#612b43
    classDef done fill:#e4f3e9,stroke:#71a58a,color:#244c35
    class A,B,D,E data
    class C,F model
    class G done
```

**핵심:** AI Hub 공감 모델은 공감값 4개를 계산하고, XGBoost는 전체 13개 특징값으로 호감도와 신뢰도 변화량을 예측한다.

---

## 준비 | 프로젝트 실행 환경

```powershell
cd D:\aihuman9\Dating_simulation
.\.venv\Scripts\Activate.ps1
$env:PYTHONPATH="$PWD\src"
```

기존 CSV와 운영 모델은 먼저 백업한다.

## ①–② AI Hub 학습 데이터 만들기

이미 training_empathy.jsonl과 validation_empathy.jsonl이 있다면 이 단계는 생략한다.

```powershell
python tests/score/empathy/aihub_loader.py "tests/score/data/aihub/raw/046.공감형 대화.zip"
python tests/score/empathy/aihub_empathy_dataset.py
```

**결과:** `tests/score/empathy/data/processed_empathy/`에 학습·검증 JSONL 생성.

※ 원본 ZIP 위치가 다르면 실제 경로로 변경한다.

## ③ 공감 모델 학습

```powershell
python tests/score/empathy/train_empathy_v2.py
```

**결과:** `empathy_response_v2.joblib` 생성. 이 모델이 동조·위로·격려·조언의 확률(0~1)을 계산한다.

## ④ 팀원 검증 CSV 반영 + 공감값 재계산

**입력 파일:** `tests/score/data/llm_generated_data_user_empathy.csv`

700개 데이터의 정답 점수 두 컬럼을 검증·수정한다.

| 수정할 컬럼 | 의미 | 범위 |
|---|---|---|
| llm_suggested_affection_change | 호감도 변화량 | -10~+10 |
| llm_suggested_trust_change | 신뢰도 변화량 | -10~+10 |

검증이 완료되면 실행한다.

```powershell
python tests/score/xgboost/recalculate_empathy.py
```

| 재계산되는 값 4개 | 유지되는 값 |
|---|---|
| empathy_agreement (동조) | 팀원이 수정한 정답 점수 |
| empathy_comfort (위로) | LLM 분석값 6개 |
| empathy_encouragement (격려) | Python·DB 특징값 3개 |
| empathy_advice (조언) | 나머지 모든 컬럼 |

**결과:** `llm_generated_data_user_empathy_recalculated.csv` (원본은 유지, 700개 그대로). GPT API 호출 없음.

## ⑤ XGBoost 모델 4개 학습

`tests/score/xgboost/train_model.py`에서 입력 파일을 아래처럼 변경한다.

```python
DATA_FILE = BASE_DIR / "data" / "llm_generated_data_user_empathy_recalculated.csv"
```

```powershell
python tests/score/xgboost/train_model.py
```

| 캐릭터 유형 | 호감도 모델 | 신뢰도 모델 |
|---|---|---|
| A (안정형) | type_a_affection_model.pkl | type_a_trust_model.pkl |
| B (즉흥형) | type_b_affection_model.pkl | type_b_trust_model.pkl |

모델은 `src/backend/score/model/xgboost/saved_models/`에 저장된다.

## ⑥ 성능 확인 및 실제 게임 테스트

- [ ] 공감 모델: Micro F1, Macro F1, 라벨별 F1 비교
- [ ] CSV: 700개, 공감값 0~1, 나머지 24개 컬럼 보존 확인
- [ ] XGBoost: MAE, RMSE, 방향 정확도 비교
- [ ] 백엔드 재시작 후 15턴 게임 및 엔딩 테스트
- [ ] 정상 확인 후 모델·학습 코드·CSV·평가 결과를 Git에 반영

공감 모델 저장 위치: `src/backend/score/model/empathy/saved_models/empathy_response_v2.joblib`

평가 결과: `tests/score/empathy/results/empathy_response_v2_metrics.json`, `tests/score/results/training_results_user_empathy.csv`

> **정답 점수만 수정하는 경우:** 기존 공감 모델을 그대로 사용하면 ①~③과 공감값 재계산은 생략 가능하다. train_model.py의 입력을 검증된 CSV로 설정한 후 ⑤부터 진행한다. 반대로 공감 모델을 새로 학습했다면 반드시 공감값도 새 모델로 계산한 CSV를 사용한다. 대용량 AI Hub 원본 ZIP·JSONL은 Git에 올리지 않는다.

이 가이드는 12월 7일 수정 코드 기준이며 실제 재학습 성공 여부는 실행 후 확인한다.
