
import argparse
import io
import json
import zipfile

from collections import Counter
from pathlib import Path


# ==================================================
# 1. 경로 및 기본 설정
# ==================================================

BASE_DIR = Path(__file__).resolve().parent

DATA_DIR = BASE_DIR / "data"
OUTPUT_DIR = DATA_DIR / "processed"

# 예상 데이터 수
EXPECTED = {
    "Training": {
        "conversations": 25456,
        "utterances": 378563,
    },
    "Validation": {
        "conversations": 3182,
        "utterances": 46804,
    },
}

VALID_ROLES = {"speaker", "listener"}


# ==================================================
# 2. JSON 디코딩
# ==================================================

def decode_json(raw_data):
    """JSON 파일의 인코딩을 순서대로 시도한다."""

    for encoding in ("utf-8-sig", "utf-8", "cp949"):

        try:
            return json.loads(raw_data.decode(encoding))

        except (UnicodeDecodeError, json.JSONDecodeError):
            continue

    raise ValueError("JSON 디코딩 실패")


# ==================================================
# 3. 원본 데이터 정규화
# ==================================================

def normalize_conversation(data, split_name, source_file):
    """원본 JSON에서 필요한 정보만 추출한다."""

    if not isinstance(data, dict):
        raise ValueError("JSON 최상위 구조가 객체가 아닙니다.")

    info = data.get("info")
    utterances = data.get("utterances")

    if not isinstance(info, dict):
        raise ValueError("info 필드가 없거나 올바르지 않습니다.")

    if not isinstance(utterances, list):
        raise ValueError("utterances 필드가 없거나 올바르지 않습니다.")

    evaluation = info.get("evaluation")

    if not isinstance(evaluation, dict):
        evaluation = {}

    normalized_utterances = []

    for index, utterance in enumerate(utterances):

        if not isinstance(utterance, dict):
            raise ValueError(
                f"utterances[{index}]가 객체가 아닙니다."
            )

        empathy = utterance.get("listener_empathy")

        # null과 다중 라벨 보존
        if empathy is not None and not isinstance(empathy, list):
            empathy = None

        normalized_utterances.append({
            "utterance_id": utterance.get("utterance_id"),
            "role": utterance.get("role"),
            "text": utterance.get("text"),
            "listener_empathy": empathy,
            "speaker_changeEmotion": utterance.get(
                "speaker_changeEmotion"
            ),
            "terminate": utterance.get("terminate"),
        })

    return {
        "split": split_name,
        "source_file": source_file,
        "conversation_id": info.get("id"),

        "info": {
            "situation": info.get("situation"),
            "relation": info.get("relation"),
            "speaker_emotion": info.get("speaker_emotion"),
            "listener_behavior": info.get("listener_behavior"),
            "speaker_relation": info.get("speaker_relation"),

            "evaluation": {
                "avg_rating": evaluation.get("avg_rating"),
                "grade": evaluation.get("grade"),
            },
        },

        "utterances": normalized_utterances,
    }


# ==================================================
# 4. 데이터 검증
# ==================================================

def validate_conversation(record):
    """대화 구조를 검사하고 경고 목록을 반환한다."""

    warnings = []

    conversation_id = record.get("conversation_id")
    utterances = record["utterances"]

    if not conversation_id:
        warnings.append("conversation_id 누락")

    if not utterances:
        warnings.append("발화 데이터가 비어 있음")
        return warnings

    for index, utterance in enumerate(utterances):

        role = utterance.get("role")

        if role not in VALID_ROLES:
            warnings.append(
                f"발화 {index}: 잘못된 role ({role})"
            )

        if not isinstance(utterance.get("text"), str):
            warnings.append(
                f"발화 {index}: text가 문자열이 아님"
            )

        empathy = utterance.get("listener_empathy")

        if empathy is not None and not isinstance(empathy, list):
            warnings.append(
                f"발화 {index}: listener_empathy 형식 오류"
            )

        utterance_id = utterance.get("utterance_id")

        if utterance_id:

            try:
                int(str(utterance_id).rsplit(".", 1)[1])

            except (IndexError, ValueError):

                warnings.append(
                    f"발화 {index}: utterance_id 형식 확인 필요"
                )

    if utterances[0].get("role") != "speaker":

        warnings.append(
            "첫 발화가 speaker가 아님"
        )

    if utterances[-1].get("terminate") is not True:

        warnings.append(
            "마지막 발화의 terminate가 true가 아님"
        )

    return warnings


# ==================================================
# 5. ZIP 내부 라벨링 데이터 탐색
# ==================================================

def find_label_zip_files(outer_zip, split_name):
    """
    ZIP 내부 상위 폴더 깊이에 관계없이
    Training/Validation의 라벨링 데이터 ZIP을 찾는다.
    """

    result = []

    for name in outer_zip.namelist():

        normalized = name.replace("\\", "/").lstrip("/")
        parts = normalized.split("/")

        for index in range(len(parts) - 2):

            if (
                parts[index] == split_name
                and parts[index + 1] == "02.라벨링데이터"
                and parts[-1].lower().endswith(".zip")
            ):

                result.append(name)
                break

    return sorted(result)


# ==================================================
# 6. Training / Validation 데이터 처리
# ==================================================

def process_split(outer_zip, split_name, output_dir):
    """Training 또는 Validation 데이터 처리."""

    output_path = (
        output_dir / f"{split_name.lower()}.jsonl"
    )

    conversation_count = 0
    utterance_count = 0

    listener_count = 0
    listener_labeled_count = 0
    listener_null_count = 0

    empathy_distribution = Counter()
    relation_distribution = Counter()
    emotion_distribution = Counter()

    warning_count = 0
    error_count = 0

    seen_ids = set()

    label_zip_files = find_label_zip_files(
        outer_zip,
        split_name,
    )

    print(f"\n[{split_name}]")
    print(f"라벨링 ZIP 파일: {len(label_zip_files)}개")

    if not label_zip_files:

        print("\nZIP 내부 경로 예시:")

        for name in outer_zip.namelist()[:20]:
            print(" ", name)

        raise FileNotFoundError(
            f"{split_name} 라벨링 ZIP을 찾을 수 없습니다."
        )

    # 임시 파일에 저장 후 정상 처리 시 교체
    temp_path = output_path.with_suffix(".jsonl.tmp")

    with temp_path.open("w", encoding="utf-8") as output_file:

        for zip_index, zip_name in enumerate(
            label_zip_files, 1
        ):

            print(
                f"\rZIP 처리 중: {zip_index}/"
                f"{len(label_zip_files)}",
                end="",
                flush=True,
            )

            try:

                nested_bytes = outer_zip.read(zip_name)

                with zipfile.ZipFile(
                    io.BytesIO(nested_bytes)
                ) as nested_zip:

                    json_files = [
                        name
                        for name in nested_zip.namelist()
                        if name.lower().endswith(".json")
                    ]

                    if not json_files:

                        warning_count += 1

                        print(
                            f"\n[JSON 없음] {zip_name}"
                        )

                        continue

                    for json_name in json_files:

                        try:

                            raw_data = nested_zip.read(json_name)
                            data = decode_json(raw_data)

                            record = normalize_conversation(
                                data,
                                split_name,
                                f"{zip_name}::{json_name}",
                            )

                            warnings = validate_conversation(record)

                            warning_count += len(warnings)

                            conversation_id = record.get(
                                "conversation_id"
                            )

                            if conversation_id is not None:

                                if conversation_id in seen_ids:

                                    warning_count += 1

                                    print(
                                        f"\n[중복 ID] "
                                        f"{conversation_id}"
                                    )

                                else:
                                    seen_ids.add(conversation_id)

                            # JSONL 저장
                            output_file.write(
                                json.dumps(
                                    record,
                                    ensure_ascii=False,
                                ) + "\n"
                            )

                            conversation_count += 1

                            utterance_count += len(
                                record["utterances"]
                            )

                            relation = record["info"].get(
                                "relation"
                            )

                            emotion = record["info"].get(
                                "speaker_emotion"
                            )

                            if relation:
                                relation_distribution[relation] += 1

                            if emotion:
                                emotion_distribution[emotion] += 1

                            # Listener 발화 공감 라벨 통계
                            for utterance in record["utterances"]:

                                if utterance.get("role") != "listener":
                                    continue

                                listener_count += 1

                                empathy = utterance.get(
                                    "listener_empathy"
                                )

                                if empathy is None:

                                    listener_null_count += 1

                                else:

                                    listener_labeled_count += 1

                                    for label in set(empathy):
                                        empathy_distribution[label] += 1

                        except Exception as e:

                            error_count += 1

                            print(
                                f"\n[JSON 오류] "
                                f"{zip_name} / {json_name}: {e}"
                            )

            except Exception as e:

                error_count += 1

                print(
                    f"\n[ZIP 오류] {zip_name}: {e}"
                )

    if conversation_count == 0:

        temp_path.unlink(missing_ok=True)

        raise ValueError(
            f"{split_name}에서 유효한 데이터를 추출하지 못했습니다."
        )

    if error_count > 0:

        raise RuntimeError(
            f"{split_name} 처리 중 오류 {error_count}개가 발생했습니다. "
            f"기존 출력 파일은 유지했습니다. 임시 파일: {temp_path}"
        )

    # 정상적으로 생성된 파일만 최종 경로로 이동
    temp_path.replace(output_path)

    print("\nZIP 처리 완료")
    print(f"저장 완료: {output_path}")

    result = {
        "split": split_name,
        "conversations": conversation_count,
        "utterances": utterance_count,
        "listener_utterances": listener_count,
        "listener_labeled": listener_labeled_count,
        "listener_null": listener_null_count,
        "empathy_distribution": dict(empathy_distribution),
        "relation_distribution": dict(relation_distribution),
        "emotion_distribution": dict(emotion_distribution),
        "warnings": warning_count,
        "errors": error_count,
        "output_file": str(output_path),
        "expected": EXPECTED[split_name],
    }

    return result


# ==================================================
# 7. 메인 실행
# ==================================================

def main():

    parser = argparse.ArgumentParser(
        description="AI Hub 공감형 대화 JSON 로더"
    )

    parser.add_argument(
        "zip_path",
        help="046.공감형 대화.zip 파일 경로",
    )

    parser.add_argument(
        "--output-dir",
        default=str(OUTPUT_DIR),
        help="가공 데이터 저장 폴더",
    )

    args = parser.parse_args()

    zip_path = Path(args.zip_path).expanduser().resolve()
    output_dir = Path(args.output_dir).resolve()

    print("=" * 60)
    print("HEARTLINE AI Hub 공감형 대화 데이터 로더")
    print("=" * 60)

    print(f"\n스크립트 위치: {BASE_DIR}")
    print(f"원본 ZIP 파일: {zip_path}")
    print(f"데이터 저장 경로: {output_dir}")

    if not zip_path.is_file():

        raise FileNotFoundError(
            f"ZIP 파일을 찾을 수 없습니다: {zip_path}"
        )

    if not zipfile.is_zipfile(zip_path):

        raise ValueError(
            "올바른 ZIP 파일이 아닙니다."
        )

    output_dir.mkdir(
        parents=True,
        exist_ok=True,
    )

    results = {}

    with zipfile.ZipFile(zip_path, "r") as outer_zip:

        print(
            f"\n원본 ZIP 내부 항목: "
            f"{len(outer_zip.namelist()):,}개"
        )

        # 두 데이터가 모두 존재하는지 먼저 확인
        for split_name in ("Training", "Validation"):

            label_files = find_label_zip_files(
                outer_zip,
                split_name,
            )

            print(
                f"{split_name} 라벨링 ZIP: "
                f"{len(label_files)}개"
            )

            if not label_files:

                raise FileNotFoundError(
                    f"{split_name} 라벨링 데이터를 "
                    "찾을 수 없습니다."
                )

        # 데이터 처리
        for split_name in ("Training", "Validation"):

            results[split_name] = process_split(
                outer_zip,
                split_name,
                output_dir,
            )

    # 전체 통계 계산
    total_conversations = sum(
        item["conversations"]
        for item in results.values()
    )

    total_utterances = sum(
        item["utterances"]
        for item in results.values()
    )

    total_listener = sum(
        item["listener_utterances"]
        for item in results.values()
    )

    total_labeled = sum(
        item["listener_labeled"]
        for item in results.values()
    )

    total_null = sum(
        item["listener_null"]
        for item in results.values()
    )

    summary = {
        "source_zip": str(zip_path),
        "total_conversations": total_conversations,
        "total_utterances": total_utterances,
        "total_listener_utterances": total_listener,
        "total_listener_labeled": total_labeled,
        "total_listener_null": total_null,
        "splits": results,
    }

    summary_path = output_dir / "summary.json"

    with summary_path.open("w", encoding="utf-8") as file:

        json.dump(
            summary,
            file,
            ensure_ascii=False,
            indent=4,
        )

    # 결과 출력
    print("\n" + "=" * 60)
    print("최종 처리 결과")
    print("=" * 60)

    for split_name, result in results.items():

        print(f"\n[{split_name}]")

        print(
            f"대화 수: "
            f"{result['conversations']:,} / "
            f"{result['expected']['conversations']:,}"
        )

        print(
            f"발화 수: "
            f"{result['utterances']:,} / "
            f"{result['expected']['utterances']:,}"
        )

        print(
            f"Listener 발화: "
            f"{result['listener_utterances']:,}"
        )

        print(
            f"라벨 있음: "
            f"{result['listener_labeled']:,}"
        )

        print(
            f"라벨 null: "
            f"{result['listener_null']:,}"
        )

        print(f"경고: {result['warnings']:,}")
        print(f"오류: {result['errors']:,}")

        if (
            result["conversations"]
            != result["expected"]["conversations"]
            or result["utterances"]
            != result["expected"]["utterances"]
        ):

            print(
                "[주의] 기존 예상 데이터 수와 다릅니다. "
                "원본 ZIP 구성을 확인하세요."
            )

    print("\n[전체]")
    print(f"대화 수: {total_conversations:,}")
    print(f"발화 수: {total_utterances:,}")
    print(f"Listener 발화: {total_listener:,}")
    print(f"라벨 있음: {total_labeled:,}")
    print(f"라벨 null: {total_null:,}")

    print("\n저장 파일:")
    print(f"- {output_dir / 'training.jsonl'}")
    print(f"- {output_dir / 'validation.jsonl'}")
    print(f"- {summary_path}")

    print("\n" + "=" * 60)
    print("AI Hub 데이터 전처리 완료")
    print("=" * 60)

    print(
        "\n기존 HEARTLINE 학습 데이터와 모델은 "
        "수정하지 않았습니다."
    )


if __name__ == "__main__":
    main()
