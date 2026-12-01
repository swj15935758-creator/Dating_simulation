
import requests

from backend.score.test_server.config.settings import SCORE_API_URL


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
    """Python round()의 짝수 반올림 방식으로 정수 변환 후 -10~10 제한."""
    import math
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValueError("유한 숫자만 허용합니다.")
    return max(MIN_SCORE_CHANGE, min(MAX_SCORE_CHANGE, round(value)))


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
    XGBoost 서버에 13개 분석 특성을 전달하고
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

    # 서버 요청 데이터 구성
    request_data = {
        "personality_type": personality_type,
        "features": validated_features
    }

    try:

        # XGBoost 서버에 점수 예측 요청
        response = requests.post(
            SCORE_API_ENDPOINT,
            json=request_data,
            timeout=SCORE_API_TIMEOUT
        )

        # HTTP 오류 확인
        response.raise_for_status()

        # 서버 응답 JSON 변환
        result = response.json()

        if not isinstance(result, dict):
            raise ValueError(
                "점수 서버 응답 형식이 올바르지 않습니다."
            )

        # 예측 결과 확인
        if "affection_change" not in result:
            raise ValueError(
                "호감도 변화량이 응답에 없습니다."
            )

        if "trust_change" not in result:
            raise ValueError(
                "신뢰도 변화량이 응답에 없습니다."
            )

        # 원본 예측값 확인
        raw_affection_change = float(
            result["affection_change"]
        )

        raw_trust_change = float(
            result["trust_change"]
        )

        # 반올림 및 -10~+10 제한
        affection_change = round_score(
            raw_affection_change
        )

        trust_change = round_score(
            raw_trust_change
        )

        # 예측 결과 로그
        print("\n========== SCORE PREDICTION ==========")

        print("캐릭터 유형:", personality_type)

        print("입력 특성 개수:", len(validated_features))

        print("호감도 원본 예측:", raw_affection_change)
        print("신뢰도 원본 예측:", raw_trust_change)

        print("호감도 최종 변화량:", affection_change)
        print("신뢰도 최종 변화량:", trust_change)

        print("======================================\n")

        return {
            "personality_type": personality_type,
            "affection_change": affection_change,
            "trust_change": trust_change
        }

    except requests.exceptions.ConnectionError:
        raise RuntimeError(
            "XGBoost 점수 서버에 연결할 수 없습니다. "
            "score_server_xgboost.py가 실행 중인지 확인하세요."
        )

    except requests.exceptions.Timeout:
        raise RuntimeError(
            "XGBoost 점수 서버 응답 시간이 초과되었습니다."
        )

    except requests.exceptions.HTTPError as e:
        raise RuntimeError(
            f"XGBoost 점수 서버 요청 오류: {e}"
        )

    except (KeyError, TypeError, ValueError) as e:
        raise RuntimeError(
            f"점수 예측 결과를 처리할 수 없습니다: {e}"
        )


# ==========================================
# 6. 점수 서버 상태 확인
# ==========================================

def check_score_server() -> bool:
    """
    XGBoost 서버가 정상적으로 실행 중인지 확인한다.
    """

    try:

        response = requests.get(
            SCORE_HEALTH_ENDPOINT,
            timeout=SCORE_API_TIMEOUT
        )

        response.raise_for_status()

        result = response.json()

        return result.get("status") == "ok"

    except requests.exceptions.RequestException:
        return False
