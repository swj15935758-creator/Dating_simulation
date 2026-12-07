
import json
import time
from pathlib import Path

import joblib
import numpy as np

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import SGDClassifier
from sklearn.multiclass import OneVsRestClassifier
from sklearn.preprocessing import MultiLabelBinarizer
from sklearn.metrics import (
    classification_report,
    f1_score,
    precision_score,
    recall_score,
    accuracy_score,
)


# ==================================================
# 1. 경로 및 설정
# ==================================================

# 프로젝트 루트: Dating_simulation
BASE_DIR = Path(__file__).resolve().parents[3]

# AI Hub 전처리 학습 데이터 경로
DATA_DIR = (
    BASE_DIR
    / "tests"
    / "score"
    / "empathy"
    / "data"
    / "processed_empathy"
)

# 실제 서비스에서 사용하는 모델 저장 경로
MODEL_DIR = (
    BASE_DIR
    / "src"
    / "backend"
    / "score"
    / "model"
    / "empathy"
    / "saved_models"
)

# 학습 및 평가 결과 저장 경로
RESULT_DIR = (
    BASE_DIR
    / "tests"
    / "score"
    / "empathy"
    / "results"
)

TRAIN_PATH = DATA_DIR / "training_empathy.jsonl"
VALIDATION_PATH = DATA_DIR / "validation_empathy.jsonl"

MODEL_PATH = MODEL_DIR / "empathy_response_v2.joblib"
METRICS_PATH = RESULT_DIR / "empathy_response_v2_metrics.json"

MODEL_DIR.mkdir(parents=True, exist_ok=True)
RESULT_DIR.mkdir(parents=True, exist_ok=True)

LABELS = ["동조", "격려", "위로", "조언"]

RANDOM_STATE = 42


# ==================================================
# 2. 입력 문장 구성
# ==================================================

def build_input_text(record):
    """
    이전 대화 문맥 + 실제 응답을 입력으로 구성한다.
    """

    context_parts = []

    for turn in record.get("context", []):

        role = turn.get("role")
        text = turn.get("text")

        if role not in ("speaker", "listener"):
            continue

        if not isinstance(text, str) or not text.strip():
            continue

        role_name = (
            "상대방" if role == "speaker" else "캐릭터"
        )

        context_parts.append(
            f"{role_name}: {text.strip()}"
        )

    # context가 비어 있는 경우 직전 상대 발화 사용
    if not context_parts:

        speaker_text = record.get("speaker_text", "")

        if isinstance(speaker_text, str) and speaker_text.strip():

            context_parts.append(
                f"상대방: {speaker_text.strip()}"
            )

    response_text = record.get("response_text", "")

    if not isinstance(response_text, str) or not response_text.strip():
        return None

    input_text = (
        "[이전 대화]\n"
        + "\n".join(context_parts)
        + "\n[캐릭터 응답]\n"
        + response_text.strip()
    )

    return input_text


# ==================================================
# 3. JSONL 데이터 로드
# ==================================================

def load_dataset(path):

    texts = []
    labels = []
    skipped = 0

    print(f"\n데이터 로드: {path.name}")

    with path.open("r", encoding="utf-8") as file:

        for line_number, line in enumerate(file, 1):

            line = line.strip()

            if not line:
                continue

            try:
                record = json.loads(line)

            except json.JSONDecodeError:

                print(f"[JSON 오류] {line_number}번째 줄")

                skipped += 1
                continue

            input_text = build_input_text(record)

            target_labels = record.get("labels", [])

            if input_text is None:
                skipped += 1
                continue

            if not isinstance(target_labels, list):
                skipped += 1
                continue

            valid_labels = [
                label
                for label in target_labels
                if label in LABELS
            ]

            texts.append(input_text)
            labels.append(valid_labels)

    print(f"정상 데이터: {len(texts):,}")
    print(f"제외 데이터: {skipped:,}")

    return texts, labels


# ==================================================
# 4. 메인 학습
# ==================================================

def main():

    start_time = time.time()

    MODEL_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    print("=" * 60)
    print("HEARTLINE AI Hub 공감 유형 분류 V2")
    print("=" * 60)

    # 학습 및 저장 경로 확인
    print(f"\n프로젝트 경로: {BASE_DIR}")
    print(f"학습 데이터: {TRAIN_PATH}")
    print(f"검증 데이터: {VALIDATION_PATH}")
    print(f"모델 저장 경로: {MODEL_PATH}")
    print(f"평가 결과 경로: {METRICS_PATH}")

    if not TRAIN_PATH.exists():
        raise FileNotFoundError(
            f"학습 데이터가 없습니다: {TRAIN_PATH}"
        )

    if not VALIDATION_PATH.exists():
        raise FileNotFoundError(
            f"검증 데이터가 없습니다: {VALIDATION_PATH}"
        )

    # 데이터 로드
    X_train_text, y_train_labels = load_dataset(TRAIN_PATH)

    X_val_text, y_val_labels = load_dataset(VALIDATION_PATH)

    if not X_train_text:
        raise ValueError("유효한 학습 데이터가 없습니다.")

    if not X_val_text:
        raise ValueError("유효한 검증 데이터가 없습니다.")

    print("\n데이터 로드 완료")
    print(f"Training: {len(X_train_text):,}")
    print(f"Validation: {len(X_val_text):,}")

    # 다중 라벨 인코딩
    print("\n[1/4] 라벨 인코딩")

    mlb = MultiLabelBinarizer(classes=LABELS)

    y_train = mlb.fit_transform(y_train_labels)
    y_val = mlb.transform(y_val_labels)

    print("라벨:", list(mlb.classes_))

    # TF-IDF
    print("\n[2/4] TF-IDF 벡터화")

    vectorizer = TfidfVectorizer(
        analyzer="char",
        ngram_range=(2, 5),
        min_df=3,
        max_df=0.98,
        max_features=300000,
        sublinear_tf=True,
        dtype=np.float32,
    )

    X_train = vectorizer.fit_transform(X_train_text)
    X_val = vectorizer.transform(X_val_text)

    print("Training 형태:", X_train.shape)
    print("Validation 형태:", X_val.shape)

    # 모델 학습
    print("\n[3/4] 공감 유형 모델 학습")

    base_model = SGDClassifier(
        loss="log_loss",
        alpha=0.00001,
        max_iter=20,
        tol=0.001,
        random_state=RANDOM_STATE,
        n_jobs=1,
    )

    model = OneVsRestClassifier(
        base_model,
        n_jobs=1,
    )

    model.fit(X_train, y_train)

    print("모델 학습 완료")

    # 성능 평가
    print("\n[4/4] 검증 데이터 평가")

    y_pred = model.predict(X_val)

    micro_f1 = f1_score(
        y_val,
        y_pred,
        average="micro",
        zero_division=0,
    )

    macro_f1 = f1_score(
        y_val,
        y_pred,
        average="macro",
        zero_division=0,
    )

    micro_precision = precision_score(
        y_val,
        y_pred,
        average="micro",
        zero_division=0,
    )

    micro_recall = recall_score(
        y_val,
        y_pred,
        average="micro",
        zero_division=0,
    )

    exact_match = accuracy_score(
        y_val,
        y_pred,
    )

    report = classification_report(
        y_val,
        y_pred,
        target_names=LABELS,
        output_dict=True,
        zero_division=0,
    )

    print("\n" + "=" * 60)
    print("V2 모델 평가 결과")
    print("=" * 60)

    print(f"Micro F1        : {micro_f1:.4f}")
    print(f"Macro F1        : {macro_f1:.4f}")
    print(f"Micro Precision : {micro_precision:.4f}")
    print(f"Micro Recall    : {micro_recall:.4f}")
    print(f"Exact Match     : {exact_match:.4f}")

    print("\n라벨별 성능")

    for label in LABELS:

        result = report[label]

        print(f"\n[{label}]")
        print(f"Precision: {result['precision']:.4f}")
        print(f"Recall   : {result['recall']:.4f}")
        print(f"F1-score : {result['f1-score']:.4f}")

    # 모델 저장
    bundle = {
        "vectorizer": vectorizer,
        "model": model,
        "label_binarizer": mlb,
        "labels": LABELS,
        "model_name": "Empathy Response V2",
        "input_format": "context + response_text",
    }

    joblib.dump(
        bundle,
        MODEL_PATH,
        compress=3,
    )

    # 평가 결과 저장
    metrics = {
        "model_name": "Empathy Response V2",
        "training_count": len(X_train_text),
        "validation_count": len(X_val_text),
        "feature_count": int(X_train.shape[1]),
        "labels": LABELS,
        "metrics": {
            "micro_f1": float(micro_f1),
            "macro_f1": float(macro_f1),
            "micro_precision": float(micro_precision),
            "micro_recall": float(micro_recall),
            "exact_match": float(exact_match),
        },
        "classification_report": report,
        "training_seconds": round(
            time.time() - start_time,
            2,
        ),
    }

    with METRICS_PATH.open("w", encoding="utf-8") as file:

        json.dump(
            metrics,
            file,
            ensure_ascii=False,
            indent=4,
        )

    print("\n" + "=" * 60)
    print("V2 학습 완료")
    print("=" * 60)

    print(f"모델 저장: {MODEL_PATH}")
    print(f"평가 결과: {METRICS_PATH}")
    print(f"소요 시간: {time.time() - start_time:.2f}초")

    print("\n기존 Baseline 및 HEARTLINE XGBoost 모델은 수정하지 않았습니다.")


if __name__ == "__main__":
    main()
