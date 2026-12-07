from pathlib import Path

import joblib


# ==========================================
# 1. 모델 경로 설정
# ==========================================

BASE_DIR = Path(__file__).resolve().parents[2]

MODEL_PATH = (
    BASE_DIR
    / "backend"
    / "score"
    / "model"
    / "empathy"
    / "saved_models"
    / "empathy_response_v2.joblib"
)


# ==========================================
# 2. 공감 유형 매핑
# ==========================================

# AI Hub 모델의 한국어 라벨 → XGBoost 입력 특성명

EMPATHY_LABEL_MAP = {
    "동조": "empathy_agreement",
    "격려": "empathy_encouragement",
    "위로": "empathy_comfort",
    "조언": "empathy_advice"
}


# ==========================================
# 3. 모델 로드
# ==========================================

_model_bundle = None


def load_empathy_model():
    """
    공감 유형 모델을 최초 한 번만 로드한다.
    """

    global _model_bundle

    if _model_bundle is None:

        if not MODEL_PATH.exists():
            raise FileNotFoundError(
                f"공감 유형 모델을 찾을 수 없습니다: {MODEL_PATH}"
            )

        bundle = joblib.load(MODEL_PATH)

        required_keys = [
            "vectorizer",
            "model",
            "labels"
        ]

        for key in required_keys:

            if key not in bundle:
                raise ValueError(
                    f"공감 유형 모델에 '{key}' 항목이 없습니다."
                )

        labels = bundle["labels"]

        if not isinstance(labels, list):
            raise ValueError(
                "공감 유형 labels 형식이 올바르지 않습니다."
            )

        if set(labels) != set(EMPATHY_LABEL_MAP.keys()):
            raise ValueError(
                f"공감 유형 라벨이 예상과 다릅니다: {labels}"
            )

        model = bundle["model"]

        if not hasattr(model, "predict_proba"):
            raise ValueError(
                "공감 유형 모델이 predict_proba를 지원하지 않습니다."
            )

        _model_bundle = bundle

    return _model_bundle


# ==========================================
# 4. 공감 모델 입력 텍스트 구성
# ==========================================

def build_empathy_input_text(
    context,
    user_message: str,
    character_message: str = ""
) -> str:
    """
    현재 사용자 발언을 AI Hub 공감 모델의
    분석 대상 응답으로 구성한다.

    신규 XGBoost 학습 데이터와 동일하게
    이전 대화 문맥은 포함하지 않는다.

    context와 character_message는
    기존 호출 구조와의 호환성을 위해 유지한다.
    """

    # 사용자 발언 검증
    if not isinstance(user_message, str):
        raise ValueError(
            "사용자 발언은 문자열이어야 합니다."
        )

    user_message = user_message.strip()

    if not user_message:
        raise ValueError(
            "분석할 사용자 발언이 비어 있습니다."
        )

    # 기존 AI Hub 모델의 입력 형식 유지
    # 분석 대상만 캐릭터 응답에서 사용자 발언으로 변경
    #
    # 기존 700개 데이터의 공감 특징값 재계산 시
    # 사용한 입력 형식과 동일하게 구성한다.

    input_text = (
        "[이전 대화]\n"
        + "\n[캐릭터 응답]\n"
        + user_message
    )

    return input_text


# ==========================================
# 5. 공감 유형 예측
# ==========================================

def predict_empathy_types(
    context,
    user_message,
    character_message=""
):
    """
    현재 사용자 발언을 분석하여
    공감 유형 4개를 예측한다.

    캐릭터가 생성한 답변은 분석에 사용하지 않는다.

    반환값:
    {
        "labels": ["동조", "위로"],
        "scores": {
            "empathy_agreement": 0.85,
            "empathy_encouragement": 0.12,
            "empathy_comfort": 0.91,
            "empathy_advice": 0.08
        }
    }
    """

    # ======================================
    # 모델 불러오기
    # ======================================

    bundle = load_empathy_model()

    vectorizer = bundle["vectorizer"]
    model = bundle["model"]
    labels = bundle["labels"]

    # ======================================
    # 입력 텍스트 구성
    # ======================================

    input_text = build_empathy_input_text(
        context=context,
        user_message=user_message,
        character_message=character_message
    )

    # ======================================
    # 텍스트 벡터화
    # ======================================

    X = vectorizer.transform([input_text])

    # ======================================
    # 공감 유형 예측
    # ======================================

    predictions = model.predict(X)[0]

    # ======================================
    # 공감 유형별 확률 계산
    # ======================================

    probabilities = model.predict_proba(X)

    if probabilities.shape != (1, len(labels)):
        raise ValueError(
            "공감 유형 확률 결과의 크기가 올바르지 않습니다. "
            f"현재 크기: {probabilities.shape}"
        )

    probabilities = probabilities[0]

    # ======================================
    # 결과 변환
    # ======================================

    predicted_labels = []

    scores = {}

    for label, prediction, probability in zip(
        labels,
        predictions,
        probabilities
    ):

        # 예측된 공감 유형
        if prediction == 1:
            predicted_labels.append(label)

        # 확률값 검증
        probability = float(probability)

        if not 0.0 <= probability <= 1.0:
            raise ValueError(
                f"공감 유형 '{label}'의 확률값이 범위를 벗어났습니다: "
                f"{probability}"
            )

        # 한국어 라벨을 XGBoost 특성명으로 변환
        feature_name = EMPATHY_LABEL_MAP[label]

        scores[feature_name] = round(probability, 4)

    # ======================================
    # 최종 결과 반환
    # ======================================

    return {
        "labels": predicted_labels,
        "scores": scores
    }
