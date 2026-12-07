
import requests

from backend.core.config.settings import SCORE_API_URL


# ==========================================
# 1. 점수 서버 기본 설정
# ==========================================

SCORE_API_TIMEOUT = 10

SCORE_API_ENDPOINT = f"{SCORE_API_URL}/score"
SCORE_HEALTH_ENDPOINT = f"{SCORE_API_URL}/health"

MIN_SCORE_CHANGE = -10
MAX_SCORE_CHANGE = 10


# ==========================================
# 2. XGBoost 입력 특성 정의
# ==========================================

EXPECTED_FEATURES = [
    "preference_match",
    "dislike_match",
    "empathy",
    "interest",
    "sincerity",
    "context_match",
    "empathy_agreement",
    "empathy_comfort",
    "empathy_encouragement",
    "empathy_advice",
    "repetition_count",
    "previous_affection",
    "previous_trust"
]


# ==========================================
# 3. 점수 변화량 반올림 함수
# ==========================================

def round_score(value: float) -> int:
    """
    점수 변화량을 일반적인 반올림 방식으로 정수 변환한다.

    예시:
    1.4  -> 1
    1.5  -> 2
    -1.4 -> -1
    -1.5 -> -2

    최종 범위: -10~+10
    """

    value = float(value)

    if value >= 0:
        rounded_value = int(value + 0.5)
    else:
        rounded_value = int(value - 0.5)

    return max(
        MIN_SCORE_CHANGE,
        min(MAX_SCORE_CHANGE, rounded_value)
    )


# ==========================================
# 4. XGBoost 입력 특성 검증
# ==========================================

def validate_features(features: dict) -> dict:
    """
    XGBoost에 전달할 13개 특성을 검증한다.
    """

    if not isinstance(features, dict):
        raise ValueError("features는 딕셔너리 형식이어야 합니다.")

    missing_features = [
        name
        for name in EXPECTED_FEATURES
        if name not in features
    ]

    if missing_features:
        raise ValueError(
            f"누락된 XGBoost 특성: {missing_features}"
        )

    extra_features = [
        name
        for name in features
        if name not in EXPECTED_FEATURES
    ]

    if extra_features:
        raise ValueError(
            f"정의되지 않은 XGBoost 특성: {extra_features}"
        )

    validated_features = {}

    for name in EXPECTED_FEATURES:

        try:
            value = float(features[name])
        except (TypeError, ValueError):
            raise ValueError(
                f"'{name}' 특성은 숫자여야 합니다."
            )

        if not (-float("inf") < value < float("inf")):
            raise ValueError(
                f"'{name}' 특성이 유효한 숫자가 아닙니다."
            )

        validated_features[name] = value

    return validated_features


# ==========================================
# 5. XGBoost 점수 예측 요청
# ==========================================

def predict_score(
    personality_type: str,
    features: dict
) -> dict:
    """
    통합 서버의 XGBoost 모델에 13개 분석 특성을 전달하고
    호감도와 신뢰도 변화량을 받아온다.

    personality_type: 캐릭터 성격 유형 A 또는 B
    features: 총 13개의 분석 특성
    """

    # 성격 유형 확인
    if personality_type not in ["A", "B"]:
        raise ValueError(
            "성격 유형은 A 또는 B여야 합니다."
        )

    # 13개 특성 검증
    validated_features = validate_features(features)

    # 같은 FastAPI 프로세스에서 기존 모델을 직접 호출한다.
    from backend.score import score_server
    if not score_server.MODELS:
        score_server.load_models()
    result = score_server.predict_score(personality_type, validated_features)
    raw_a = result["raw_affection_change"]
    raw_t = result["raw_trust_change"]
    return {
        "personality_type": personality_type,
        "raw_affection_change": raw_a,
        "raw_trust_change": raw_t,
        "affection_change": round_score(result["affection_change"]),
        "trust_change": round_score(result["trust_change"]),
    }


# ==========================================
# 6. 점수 서버 상태 확인
# ==========================================

def check_score_server() -> bool:
    """
    XGBoost 서버가 정상적으로 실행 중인지 확인한다.
    """

    from backend.score import score_server
    return sum(len(v) for v in score_server.MODELS.values()) == 4
