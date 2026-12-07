
# ==========================================
# HEARTLINE XGBoost 점수 예측 서버
# ==========================================
# 주요 기능
# 1. A/B 유형별 XGBoost 모델 로딩
# 2. 호감도 및 신뢰도 변화량 예측
# 3. 총 13개 특성 입력 처리
# 4. 예측 결과를 FastAPI로 반환
# ==========================================

from pathlib import Path
from typing import Literal
import math

import joblib
import pandas as pd

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel


# ==========================================
# 1. 경로 및 기본 설정
# ==========================================

BASE_DIR = Path(__file__).resolve().parent

# src/backend/score/model/xgboost/saved_models
MODEL_DIR = (
    BASE_DIR
    / "model"
    / "xgboost"
    / "saved_models"
)

MIN_SCORE_CHANGE = -10
MAX_SCORE_CHANGE = 10


# ==========================================
# 2. XGBoost 입력 특성 13개
# ==========================================

FEATURE_COLUMNS = [
    # GPT 분석 특성 6개
    "preference_match",
    "dislike_match",
    "empathy",
    "interest",
    "sincerity",
    "context_match",

    # AI Hub 공감 유형 특성 4개
    "empathy_agreement",
    "empathy_comfort",
    "empathy_encouragement",
    "empathy_advice",

    # Python 관리 특성 3개
    "repetition_count",
    "previous_affection",
    "previous_trust"
]


# ==========================================
# 3. FastAPI 생성
# ==========================================

app = FastAPI(
    title="HEARTLINE Score Server",
    description="XGBoost 호감도 및 신뢰도 예측 서버",
    version="2.0.0"
)


# ==========================================
# 4. 모델 파일 경로
# ==========================================

MODEL_PATHS = {
    "A": {
        "affection": MODEL_DIR / "type_a_affection_model.pkl",
        "trust": MODEL_DIR / "type_a_trust_model.pkl"
    },
    "B": {
        "affection": MODEL_DIR / "type_b_affection_model.pkl",
        "trust": MODEL_DIR / "type_b_trust_model.pkl"
    }
}


# ==========================================
# 5. XGBoost 모델 로딩
# ==========================================

MODELS = {}


def load_models():
    """
    A/B 유형별 호감도 및 신뢰도 모델을 로딩한다.

    모델 bundle 구조:

    {
        "model": XGBoost 모델,
        "features": 입력 특성 목록,
        "personality_type": 성격 유형,
        "target": 예측 대상,
        "trained_at": 학습 시간
    }
    """

    global MODELS

    MODELS = {}

    for personality_type, model_paths in MODEL_PATHS.items():

        MODELS[personality_type] = {}

        for score_type, model_path in model_paths.items():

            if not model_path.exists():
                raise FileNotFoundError(
                    f"모델 파일을 찾을 수 없습니다: {model_path}"
                )

            # 모델 bundle 로딩
            bundle = joblib.load(model_path)

            if not isinstance(bundle, dict):
                raise ValueError(
                    f"{model_path.name}의 저장 형식이 "
                    "새로운 bundle 형식이 아닙니다."
                )

            # bundle 필수 항목 확인
            required_keys = [
                "model",
                "features",
                "personality_type",
                "target"
            ]

            for key in required_keys:
                if key not in bundle:
                    raise ValueError(
                        f"{model_path.name}에 "
                        f"'{key}' 항목이 없습니다."
                    )

            model = bundle["model"]
            model_features = bundle["features"]

            # 모델 입력 특성 확인
            if not isinstance(model_features, list):
                raise ValueError(
                    f"{model_path.name}의 features가 리스트가 아닙니다."
                )

            if (
                len(model_features) != len(FEATURE_COLUMNS)
                or set(model_features) != set(FEATURE_COLUMNS)
            ):
                raise ValueError(
                    f"{model_path.name}의 입력 특성이 "
                    "현재 13개 특성과 일치하지 않습니다."
                )

            # 성격 유형 확인
            if bundle["personality_type"] != personality_type:
                raise ValueError(
                    f"{model_path.name}의 성격 유형이 "
                    "파일 경로와 일치하지 않습니다."
                )

            # 예측 대상 확인
            if bundle["target"] != score_type:
                raise ValueError(
                    f"{model_path.name}의 예측 대상이 "
                    "파일 경로와 일치하지 않습니다."
                )

            if not hasattr(model, "predict"):
                raise ValueError(
                    f"{model_path.name}에 유효한 예측 모델이 없습니다."
                )

            # bundle 전체 저장
            MODELS[personality_type][score_type] = bundle

            print(
                f"[모델 로딩 완료] "
                f"{personality_type} 유형 / {score_type}"
            )

            print(
                f"[입력 특성] {len(model_features)}개"
            )

    print("\n총 4개 XGBoost 모델 로딩 완료")


# ==========================================
# 6. 서버 시작 시 모델 로딩
# ==========================================

@app.on_event("startup")
def startup_event():
    load_models()


# ==========================================
# 7. 요청 데이터 검증
# ==========================================

class ScoreRequest(BaseModel):

    personality_type: Literal["A", "B"]

    features: dict[str, float]


# ==========================================
# 8. 입력 특성 검증 및 정리
# ==========================================

def validate_features(features: dict) -> dict:
    """
    입력 특성 13개의 존재 여부와 범위를 검사한다.
    """

    if not isinstance(features, dict):
        raise ValueError(
            "features는 딕셔너리 형식이어야 합니다."
        )

    # 필수 특성 누락 확인
    missing_features = [
        feature
        for feature in FEATURE_COLUMNS
        if feature not in features
    ]

    if missing_features:
        raise ValueError(
            f"필수 특성이 누락되었습니다: {missing_features}"
        )

    # 정의되지 않은 특성 확인
    extra_features = [
        feature
        for feature in features
        if feature not in FEATURE_COLUMNS
    ]

    if extra_features:
        raise ValueError(
            f"정의되지 않은 특성이 포함되었습니다: {extra_features}"
        )

    feature_data = {}

    for feature in FEATURE_COLUMNS:

        value = features[feature]

        # bool은 숫자로 취급하지 않음
        if isinstance(value, bool):
            raise ValueError(
                f"{feature}는 숫자형이어야 합니다."
            )

        try:
            value = float(value)
        except (TypeError, ValueError):
            raise ValueError(
                f"{feature}는 숫자형이어야 합니다."
            )

        # NaN 및 무한대 확인
        if not math.isfinite(value):
            raise ValueError(
                f"{feature}는 유효한 숫자여야 합니다."
            )

        # GPT 분석 특성 6개
        if feature in [
            "preference_match",
            "dislike_match",
            "empathy",
            "interest",
            "sincerity",
            "context_match"
        ]:

            if not 0 <= value <= 1:
                raise ValueError(
                    f"{feature} 값은 0~1 범위여야 합니다."
                )

        # AI Hub 공감 유형 특성 4개
        elif feature in [
            "empathy_agreement",
            "empathy_comfort",
            "empathy_encouragement",
            "empathy_advice"
        ]:

            if not 0 <= value <= 1:
                raise ValueError(
                    f"{feature} 값은 0~1 범위여야 합니다."
                )

        # 반복 횟수
        elif feature == "repetition_count":

            if not 0 <= value <= 3:
                raise ValueError(
                    "repetition_count는 0~3 범위여야 합니다."
                )

        # 이전 점수
        elif feature in [
            "previous_affection",
            "previous_trust"
        ]:

            if not 0 <= value <= 100:
                raise ValueError(
                    f"{feature} 값은 0~100 범위여야 합니다."
                )

        feature_data[feature] = value

    return feature_data


# ==========================================
# 9. XGBoost 모델별 입력 데이터 구성
# ==========================================

def build_model_input(
    features: dict,
    model_bundle: dict
) -> pd.DataFrame:
    """
    저장된 모델 bundle의 features 순서에 맞춰
    DataFrame을 구성한다.
    """

    model_features = model_bundle["features"]

    ordered_features = {
        feature: features[feature]
        for feature in model_features
    }

    return pd.DataFrame(
        [ordered_features],
        columns=model_features
    )


# ==========================================
# 10. 점수 예측
# ==========================================

def predict_score(
    personality_type: str,
    features: dict
) -> dict:
    """
    캐릭터 유형에 맞는 XGBoost 모델로
    호감도와 신뢰도 변화량을 각각 예측한다.
    """

    if personality_type not in MODELS:
        raise ValueError(
            f"지원하지 않는 캐릭터 유형입니다: {personality_type}"
        )

    # 입력 데이터 검증
    validated_features = validate_features(features)

    # 유형별 모델 bundle 가져오기
    affection_bundle = MODELS[personality_type]["affection"]
    trust_bundle = MODELS[personality_type]["trust"]

    # 모델별 입력 데이터 구성
    affection_input = build_model_input(
        validated_features,
        affection_bundle
    )

    trust_input = build_model_input(
        validated_features,
        trust_bundle
    )

    # 실제 XGBoost 모델 가져오기
    affection_model = affection_bundle["model"]
    trust_model = trust_bundle["model"]

    # 호감도 변화량 예측
    affection_change = float(
        affection_model.predict(affection_input)[0]
    )

    # 신뢰도 변화량 예측
    trust_change = float(
        trust_model.predict(trust_input)[0]
    )

    # 예측 결과 유효성 확인
    if not math.isfinite(affection_change):
        raise ValueError(
            "호감도 예측 결과가 유효하지 않습니다."
        )

    if not math.isfinite(trust_change):
        raise ValueError(
            "신뢰도 예측 결과가 유효하지 않습니다."
        )

    raw_affection_change, raw_trust_change = affection_change, trust_change

    # 변화량 제한
    affection_change = max(
        MIN_SCORE_CHANGE,
        min(MAX_SCORE_CHANGE, affection_change)
    )

    trust_change = max(
        MIN_SCORE_CHANGE,
        min(MAX_SCORE_CHANGE, trust_change)
    )

    return {
        "personality_type": personality_type,
        "raw_affection_change": raw_affection_change,
        "raw_trust_change": raw_trust_change,
        "affection_change": round(affection_change, 2),
        "trust_change": round(trust_change, 2)
    }


# ==========================================
# 11. 서버 상태 확인
# ==========================================

@app.get("/health")
def health_check():
    """
    점수 서버와 모델 로딩 상태를 확인한다.
    """

    loaded_model_count = sum(
        len(models)
        for models in MODELS.values()
    )

    return {
        "status": "ok" if loaded_model_count == 4 else "error",
        "models_loaded": loaded_model_count == 4,
        "model_count": loaded_model_count
    }


# ==========================================
# 12. 점수 예측 API
# ==========================================

@app.post("/score")
def score_endpoint(request: ScoreRequest):
    """
    입력 특성을 받아 점수 변화량을 반환한다.
    """

    try:

        result = predict_score(
            request.personality_type,
            request.features
        )

        return result

    except ValueError as e:

        raise HTTPException(
            status_code=400,
            detail=str(e)
        )

    except Exception as e:

        raise HTTPException(
            status_code=500,
            detail=f"점수 예측 실패: {e}"
        )
