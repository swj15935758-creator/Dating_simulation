import math

from ..score.predictor import load_models, models_loaded, predict_score as predict_raw_score

MIN_SCORE_CHANGE = -10
MAX_SCORE_CHANGE = 10


def round_score(value: float) -> int:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValueError("유한 숫자만 허용합니다.")
    return max(MIN_SCORE_CHANGE, min(MAX_SCORE_CHANGE, round(value)))


def predict_score(personality_type: str, features: dict) -> dict:
    result = predict_raw_score(personality_type, features)
    return {
        "personality_type": personality_type,
        "affection_change": round_score(result["affection_change"]),
        "trust_change": round_score(result["trust_change"]),
    }


def check_score_server() -> bool:
    try:
        load_models()
        return models_loaded()
    except Exception:
        return False
