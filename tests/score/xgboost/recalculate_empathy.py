
# ==========================================
# HEARTLINE 공감 특징값 재계산
# ==========================================
# 팀원이 검증한 최종 CSV 사용
# 사용자 발언 기준 공감 특징값 4개 재계산
# 나머지 컬럼 및 기존 정답값 유지
# 기존 CSV 및 학습 모델 유지
# GPT API 호출 없음
# ==========================================

import math
import sys
from pathlib import Path

import pandas as pd


# ==========================================
# 1. 프로젝트 경로 설정
# ==========================================

ROOT = Path(__file__).resolve().parents[3]

sys.path.insert(0, str(ROOT / "src"))

from backend.services.empathy_service import (
    predict_empathy_types
)


# ==========================================
# 2. 데이터 경로 설정
# ==========================================

DATA_DIR = ROOT / "tests" / "score" / "data"

# 팀원이 검증한 최종 학습 데이터
INPUT_FILE = (
    DATA_DIR / "llm_generated_data_user_empathy.csv"
)

# 공감 특징값 재계산 결과
OUTPUT_FILE = (
    DATA_DIR / "llm_generated_data_user_empathy_recalculated.csv"
)

EXPECTED_COUNT = 700

EMPATHY_FEATURES = [
    "empathy_agreement",
    "empathy_comfort",
    "empathy_encouragement",
    "empathy_advice",
]

TARGET_COLUMNS = [
    "llm_suggested_affection_change",
    "llm_suggested_trust_change",
]


# ==========================================
# 3. 사용자 발언 공감 유형 분석
# ==========================================

def predict_user_empathy(user_message: str) -> dict:

    # 실제 게임과 동일하게 사용자 발언을
    # 공감 모델의 응답 분석 위치에 전달
    result = predict_empathy_types(
        context={
            "conversation_history": []
        },
        user_message=user_message,
        character_message="",
    )

    if not isinstance(result, dict):
        raise ValueError("공감 모델 응답 형식 오류")

    scores = result.get("scores")

    if not isinstance(scores, dict):
        raise ValueError("공감 모델 scores 반환 오류")

    return scores


# ==========================================
# 4. 기존 학습 데이터 검증
# ==========================================

def validate_dataset(df):

    required_columns = [
        "sample_id",
        "personality_type",
        "user_utterance",
    ] + EMPATHY_FEATURES + TARGET_COLUMNS

    missing_columns = [
        column
        for column in required_columns
        if column not in df.columns
    ]

    if missing_columns:

        raise ValueError(
            f"필수 컬럼 누락: {missing_columns}"
        )

    if len(df) != EXPECTED_COUNT:

        raise ValueError(
            f"학습 데이터 수 오류: "
            f"예상 {EXPECTED_COUNT}개 / 실제 {len(df)}개"
        )

    if df["sample_id"].duplicated().any():

        raise ValueError(
            "중복된 sample_id가 존재합니다."
        )

    if df["sample_id"].str.strip().eq("").any():

        raise ValueError(
            "비어 있는 sample_id가 존재합니다."
        )

    if df["user_utterance"].str.strip().eq("").any():

        raise ValueError(
            "비어 있는 사용자 발언이 존재합니다."
        )

    # 기존 호감도 및 신뢰도 정답값 확인
    for column in TARGET_COLUMNS:

        values = pd.to_numeric(
            df[column],
            errors="raise",
        )

        if not values.between(-10, 10).all():

            raise ValueError(
                f"학습 정답값 범위 오류: {column}"
            )

    print("\n기존 학습 데이터 검증 완료")

    print(f"전체 데이터: {len(df)}개")
    print(f"전체 컬럼: {len(df.columns)}개")

    print("\n성격 유형별 데이터 수")
    print(df["personality_type"].value_counts())


# ==========================================
# 5. 기존 학습 데이터 재계산
# ==========================================

def main():

    print("=" * 60)
    print("HEARTLINE 사용자 공감 특징값 재계산")
    print("=" * 60)

    print(f"\n입력 파일: {INPUT_FILE}")
    print(f"출력 파일: {OUTPUT_FILE}")

    if not INPUT_FILE.is_file():

        raise FileNotFoundError(
            f"학습 데이터가 없습니다: {INPUT_FILE}"
        )

    if OUTPUT_FILE.exists():

        raise FileExistsError(
            f"기존 재계산 결과가 존재합니다: {OUTPUT_FILE}\n"
            "기존 결과를 백업하거나 이름을 변경한 후 실행하세요."
        )

    # 공감 특징값 외의 컬럼 값을 원본 그대로 보존
    df = pd.read_csv(
        INPUT_FILE,
        encoding="utf-8-sig",
        dtype=str,
        keep_default_na=False,
    )

    # 학습 데이터 검증
    validate_dataset(df)

    # 기존 공감 특징값 숫자 변환
    original_empathy = df[
        EMPATHY_FEATURES
    ].apply(
        pd.to_numeric,
        errors="raise",
    )

    # 기존 공감 특징값 범위 확인
    for feature in EMPATHY_FEATURES:

        if not original_empathy[feature].between(
            0.0, 1.0
        ).all():

            raise ValueError(
                f"기존 공감 특징값 범위 오류: {feature}"
            )

    # 기존 공감 특징값 통계
    original_stats = original_empathy.describe()

    # 원본 복사
    new_df = df.copy(deep=True)

    # 모델 학습 없이 새로운 공감값만 계산
    print("\n[1/3] 공감 특징값 재계산 시작")

    for count, (index, row) in enumerate(
        df.iterrows(),
        start=1,
    ):

        user_message = row["user_utterance"]

        if not isinstance(user_message, str):

            raise ValueError(
                f"잘못된 사용자 발언: {index}"
            )

        if not user_message.strip():

            raise ValueError(
                f"빈 사용자 발언: {index}"
            )

        # 신규 공감 모델을 사용하여 예측
        scores = predict_user_empathy(
            user_message
        )

        for feature in EMPATHY_FEATURES:

            if feature not in scores:

                raise ValueError(
                    f"공감 특징값 누락: {feature}"
                )

            value = float(scores[feature])

            if (
                not math.isfinite(value)
                or not 0.0 <= value <= 1.0
            ):

                raise ValueError(
                    f"공감 특징값 범위 오류: "
                    f"{feature} = {value}"
                )

            # 공감 특징값 4개만 변경
            new_df.at[index, feature] = str(value)

        if count % 100 == 0 or count == len(df):

            print(
                f"처리 완료: {count}/{len(df)}"
            )

    # ==========================================
    # 6. 변경 사항 검증
    # ==========================================

    print("\n[2/3] 데이터 변경 사항 검증")

    unchanged_columns = [
        column
        for column in df.columns
        if column not in EMPATHY_FEATURES
    ]

    if not df[unchanged_columns].equals(
        new_df[unchanged_columns]
    ):

        raise RuntimeError(
            "공감 특징값 외의 데이터가 변경되었습니다."
        )

    if not df[TARGET_COLUMNS].equals(
        new_df[TARGET_COLUMNS]
    ):

        raise RuntimeError(
            "호감도 또는 신뢰도 정답값이 변경되었습니다."
        )

    if len(df) != len(new_df):

        raise RuntimeError(
            "전체 데이터 수가 변경되었습니다."
        )

    if list(df.columns) != list(new_df.columns):

        raise RuntimeError(
            "컬럼 또는 컬럼 순서가 변경되었습니다."
        )

    new_empathy = new_df[
        EMPATHY_FEATURES
    ].apply(
        pd.to_numeric,
        errors="raise",
    )

    print("공감 특징값 4개 재계산 완료")
    print("나머지 컬럼 유지 확인")
    print("호감도 및 신뢰도 정답값 유지 확인")
    print("데이터 및 컬럼 순서 유지 확인")

    # ==========================================
    # 7. 새로운 CSV 저장
    # ==========================================

    print("\n[3/3] 재계산 결과 저장")

    TEMP_FILE = OUTPUT_FILE.with_suffix(
        ".csv.tmp"
    )

    try:

        new_df.to_csv(
            TEMP_FILE,
            index=False,
            encoding="utf-8-sig",
        )

        # 저장된 파일을 다시 읽어서 검증
        saved_df = pd.read_csv(
            TEMP_FILE,
            encoding="utf-8-sig",
            dtype=str,
            keep_default_na=False,
        )

        if not saved_df.equals(new_df):

            raise RuntimeError(
                "CSV 저장 후 데이터 검증 실패"
            )

        if OUTPUT_FILE.exists():

            raise FileExistsError(OUTPUT_FILE)

        # Windows에서 기존 출력 파일 덮어쓰기 방지
        TEMP_FILE.rename(OUTPUT_FILE)

    finally:

        TEMP_FILE.unlink(missing_ok=True)

    # ==========================================
    # 8. 공감 특징값 변경 전후 비교
    # ==========================================

    print("\n===== 기존 공감 특징값 =====")
    print(original_stats)

    print("\n===== 새로운 공감 특징값 =====")
    print(new_empathy.describe())

    print("\n===== 평균 비교 =====")

    comparison = pd.DataFrame({
        "before": original_empathy.mean(),
        "after": new_empathy.mean(),
    })

    comparison["difference"] = (
        comparison["after"]
        - comparison["before"]
    )

    print(comparison.round(6))

    print("\n===== 특징값별 변경 데이터 수 =====")

    for feature in EMPATHY_FEATURES:

        changed_count = (
            original_empathy[feature]
            != new_empathy[feature]
        ).sum()

        print(
            f"{feature}: "
            f"{changed_count}/{len(df)}개"
        )

    print("\n" + "=" * 60)
    print("공감 특징값 재계산 완료")
    print("=" * 60)

    print(f"전체 데이터: {len(new_df)}개")
    print(f"전체 컬럼: {len(new_df.columns)}개")
    print(f"재계산 컬럼: {len(EMPATHY_FEATURES)}개")
    print(f"유지 컬럼: {len(unchanged_columns)}개")

    print(f"\n원본 CSV: {INPUT_FILE}")
    print(f"결과 CSV: {OUTPUT_FILE}")

    print("\n기존 학습 데이터 보존 완료")
    print("기존 호감도 및 신뢰도 정답값 보존 완료")
    print("기존 XGBoost 모델 변경 없음")
    print("GPT API 호출 없음")


if __name__ == "__main__":
    main()
