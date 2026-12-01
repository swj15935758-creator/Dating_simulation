
# ==========================================
# XGBoost 점수 예측 모듈
# ==========================================
# 주요 기능
# 1. A/B 유형별 XGBoost 모델 로딩
# 2. 호감도 및 신뢰도 변화량 예측
# 3. 예측 결과를 딕셔너리로 반환
# ==========================================

from pathlib import Path
from threading import RLock
import math

import joblib
import pandas as pd



# ==========================================
# 1. 경로 및 기본 설정
# ==========================================

# 현재 파일 위치
BASE_DIR = Path(__file__).resolve().parent

# 기존 프로젝트의 모델 저장 경로
MODEL_DIR = BASE_DIR / "model" / "xgboost" / "saved_models"

# 점수 변화량 제한
MIN_SCORE_CHANGE = -10
MAX_SCORE_CHANGE = 10


# ==========================================
# 2. XGBoost 입력 특성
# ==========================================

LLM_FEATURES = [
    "preference_match", "dislike_match", "empathy", "interest", "sincerity", "context_match"
]
EMPATHY_FEATURES = [
    "empathy_agreement", "empathy_comfort", "empathy_encouragement", "empathy_advice"
]
PYTHON_FEATURES = ["repetition_count", "previous_affection", "previous_trust"]
FEATURE_COLUMNS = LLM_FEATURES + EMPATHY_FEATURES + PYTHON_FEATURES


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
_MODEL_LOCK = RLock()


def models_loaded():
    return all(set(MODELS.get(kind, {})) == {"affection", "trust"} for kind in MODEL_PATHS)


def load_models():
    with _MODEL_LOCK:
        if models_loaded():
            return
        loaded = {}
        for personality_type, paths in MODEL_PATHS.items():
            loaded[personality_type] = {}
            for score_type, path in paths.items():
                bundle = joblib.load(path)
                if not isinstance(bundle, dict) or bundle.get("features") != FEATURE_COLUMNS:
                    raise ValueError("모델 번들의 입력 특성 불일치")
                if bundle.get("personality_type") != personality_type or bundle.get("target") != score_type:
                    raise ValueError("모델 번들의 유형 또는 예측 대상 불일치")
                loaded[personality_type][score_type] = bundle["model"]
        for models in loaded.values():
            for model in models.values():
                if model.n_features_in_ != len(FEATURE_COLUMNS) or list(model.get_booster().feature_names or []) != FEATURE_COLUMNS:
                    raise ValueError("학습 모델의 입력 특성 이름 또는 순서 불일치")
        MODELS.update(loaded)


# ==========================================
# 7. 입력 특성 검증 및 정리
# ==========================================

def validate_features(features: dict) -> pd.DataFrame:
    """
    입력 특성 13개의 존재 여부와 범위를 검사한다.
    """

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

    if set(features) != set(FEATURE_COLUMNS):
        raise ValueError("입력 특성은 정확히 13개여야 합니다.")

    # 특성 순서에 맞춰 데이터 구성
    feature_data = {}

    for feature in FEATURE_COLUMNS:

        value = features[feature]

        # 숫자형 확인
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
            raise ValueError(
                f"{feature}는 숫자형이어야 합니다."
            )

        # GPT 분석 특성 범위 확인
        if feature in LLM_FEATURES + EMPATHY_FEATURES:
            if not 0 <= value <= 1:
                raise ValueError(
                    f"{feature} 값은 0~1 범위여야 합니다."
                )

        # 반복 횟수 범위 확인
        elif feature == "repetition_count":
            if not 0 <= value <= 3 or int(value) != value:
                raise ValueError(
                    "repetition_count는 0~3 범위여야 합니다."
                )

        # 이전 점수 범위 확인
        elif feature in [
            "previous_affection",
            "previous_trust"
        ]:
            if not 0 <= value <= 100:
                raise ValueError(
                    f"{feature} 값은 0~100 범위여야 합니다."
                )

        feature_data[feature] = float(value)

    return pd.DataFrame(
        [feature_data],
        columns=FEATURE_COLUMNS
    )


# ==========================================
# 8. 점수 예측
# ==========================================

def predict_score(
    personality_type: str,
    features: dict
) -> dict:
    """
    캐릭터 유형에 맞는 XGBoost 모델로
    호감도와 신뢰도 변화량을 각각 예측한다.
    """

    if personality_type not in MODEL_PATHS:
        raise ValueError(
            f"지원하지 않는 캐릭터 유형입니다: {personality_type}"
        )

    # 입력 데이터 검증
    input_data = validate_features(features)
    load_models()

    # 유형별 모델 가져오기
    affection_model = MODELS[personality_type]["affection"]
    trust_model = MODELS[personality_type]["trust"]

    # 호감도 변화량 예측
    affection_change = float(
        affection_model.predict(input_data)[0]
    )

    # 신뢰도 변화량 예측
    trust_change = float(
        trust_model.predict(input_data)[0]
    )

    if not all(math.isfinite(value) for value in (affection_change, trust_change)):
        raise ValueError("모델 예측값이 유한 숫자가 아닙니다.")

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
        "affection_change": round(affection_change, 2),
        "trust_change": round(trust_change, 2)
    }


