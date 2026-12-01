
import requests

from config.settings import SCORE_API_URL


# ==========================================
# 1. 점수 서버 기본 설정
# ==========================================

# XGBoost 점수 서버 요청 제한 시간
SCORE_API_TIMEOUT = 10

# 점수 예측 API 주소
SCORE_API_ENDPOINT = f"{SCORE_API_URL}/score"

# 서버 상태 확인 API 주소
SCORE_HEALTH_ENDPOINT = f"{SCORE_API_URL}/health"

# 점수 변화량 제한
MIN_SCORE_CHANGE = -10
MAX_SCORE_CHANGE = 10


# ==========================================
# 2. 점수 변화량 반올림 함수
# ==========================================

def round_score(value: float) -> int:
    """
    점수 변화량을 일반적인 반올림 방식으로 정수 변환한다.
    양수와 음수 모두 절댓값 기준으로 반올림한다.

    예시:
    1.4  -> 1
    1.5  -> 2
    -1.4 -> -1
    -1.5 -> -2
    """

    value = float(value)

    if value >= 0:
        rounded_value = int(value + 0.5)
    else:
        rounded_value = int(value - 0.5)

    # -10~+10 범위 제한
    return max(
        MIN_SCORE_CHANGE,
        min(MAX_SCORE_CHANGE, rounded_value)
    )


# ==========================================
# 3. XGBoost 점수 예측 요청
# ==========================================

def predict_score(personality_type: str, features: dict) -> dict:
    """
    XGBoost 서버에 분석 특성을 전달하고
    호감도와 신뢰도 변화량을 받아온다.

    personality_type: 캐릭터 성격 유형 A 또는 B
    features: 총 9개의 분석 특성
    """

    # 성격 유형 확인
    if personality_type not in ["A", "B"]:
        raise ValueError("성격 유형은 A 또는 B여야 합니다.")

    # 서버에 전달할 데이터 구성
    request_data = {
        "personality_type": personality_type,
        "features": features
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

        # 예측 결과 확인
        if "affection_change" not in result:
            raise ValueError("호감도 변화량이 응답에 없습니다.")

        if "trust_change" not in result:
            raise ValueError("신뢰도 변화량이 응답에 없습니다.")

        # 원본 예측값 확인
        raw_affection_change = float(result["affection_change"])
        raw_trust_change = float(result["trust_change"])

        # 점수 변화량 반올림 및 -10~+10 제한
        affection_change = round_score(raw_affection_change)
        trust_change = round_score(raw_trust_change)

        # 예측 결과 로그 출력
        print("\n========== SCORE PREDICTION ==========")
        print("캐릭터 유형:", personality_type)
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
# 4. 점수 서버 상태 확인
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
