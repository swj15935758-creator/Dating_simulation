
import argparse
import json

from collections import Counter
from pathlib import Path


# ==================================================
# 1. 경로 및 기본 설정
# ==================================================

BASE_DIR = Path(__file__).resolve().parent

DATA_DIR = BASE_DIR / "data"
INPUT_DIR = DATA_DIR / "processed"
OUTPUT_DIR = DATA_DIR / "processed_empathy"

# AI Hub 공감 라벨
EMPATHY_LABELS = ["동조", "격려", "위로", "조언"]

# 예상 라벨 데이터 수
EXPECTED = {
    "Training": 145356,
    "Validation": 18974,
}

# 입력에 포함할 직전 대화 발화 수
DEFAULT_CONTEXT_TURNS = 6


# ==================================================
# 2. JSONL 데이터 로드
# ==================================================

def load_jsonl(path):
    """JSONL 파일을 한 줄씩 읽는다."""

    with path.open("r", encoding="utf-8") as file:

        for line_number, line in enumerate(file, 1):

            line = line.strip()

            if not line:
                continue

            try:
                yield json.loads(line)

            except json.JSONDecodeError as e:
                print(
                    f"[JSONL 오류] {path}, "
                    f"{line_number}번째 줄: {e}"
                )


# ==================================================
# 3. 공감 대화 쌍 추출
# ==================================================

def extract_empathy_pairs(record, context_turns):
    """
    대화에서 Speaker -> Listener 응답 쌍을 추출한다.

    Listener의 공감 라벨이 null인 경우 제외한다.
    """

    utterances = record.get("utterances", [])

    pairs = []
    skipped_no_speaker = 0

    for index, utterance in enumerate(utterances):

        # Listener 발화만 대상
        if utterance.get("role") != "listener":
            continue

        labels = utterance.get("listener_empathy")

        # null은 정답이 없는 데이터이므로 제외
        if labels is None:
            continue

        # 라벨이 리스트가 아닌 경우 제외
        if not isinstance(labels, list):
            continue

        # 문자열 라벨만 유지
        labels = [
            label for label in labels
            if isinstance(label, str)
        ]

        # 가장 최근 Speaker 발화 탐색
        previous_speaker = None

        for previous in reversed(utterances[:index]):

            if previous.get("role") == "speaker":
                previous_speaker = previous
                break

        # 대응하는 Speaker 발화가 없으면 제외
        if previous_speaker is None:
            skipped_no_speaker += 1
            continue

        # 현재 Listener 응답 이전의 최근 대화만 사용
        previous_context = utterances[
            max(0, index - context_turns):index
        ]

        context = []

        for item in previous_context:

            role = item.get("role")
            text = item.get("text")

            if role not in ("speaker", "listener"):
                continue

            if not isinstance(text, str) or not text.strip():
                continue

            context.append({
                "role": role,
                "text": text,
            })

        response_text = utterance.get("text")

        if not isinstance(response_text, str):
            continue

        if not response_text.strip():
            continue

        pair = {
            "conversation_id": record.get("conversation_id"),
            "split": record.get("split"),
            "context": context,
            "speaker_text": previous_speaker.get("text"),
            "response_text": response_text,
            "labels": labels,

            "metadata": {
                "relation": record.get("info", {}).get(
                    "relation"
                ),
                "speaker_emotion": record.get("info", {}).get(
                    "speaker_emotion"
                ),
            },

            "source": {
                "speaker_utterance_id": previous_speaker.get(
                    "utterance_id"
                ),
                "listener_utterance_id": utterance.get(
                    "utterance_id"
                ),
            },
        }

        pairs.append(pair)

    return pairs, skipped_no_speaker


# ==================================================
# 4. Training / Validation 데이터 처리
# ==================================================

def process_split(
    input_path,
    output_path,
    split_name,
    context_turns
):
    """Training 또는 Validation 데이터 처리."""

    conversation_count = 0
    pair_count = 0

    labeled_listener_count = 0
    skipped_no_speaker = 0

    label_distribution = Counter()
    label_combination_distribution = Counter()
    relation_distribution = Counter()
    emotion_distribution = Counter()

    unknown_labels = Counter()

    print(f"\n[{split_name}] 데이터 처리 시작")

    with output_path.open("w", encoding="utf-8") as output_file:

        for record in load_jsonl(input_path):

            conversation_count += 1

            pairs, skipped = extract_empathy_pairs(
                record,
                context_turns,
            )

            skipped_no_speaker += skipped

            for pair in pairs:

                output_file.write(
                    json.dumps(
                        pair,
                        ensure_ascii=False
                    ) + "\n"
                )

                pair_count += 1
                labeled_listener_count += 1

                labels = pair["labels"]

                # 라벨별 출현 횟수
                for label in set(labels):

                    label_distribution[label] += 1

                    if label not in EMPATHY_LABELS:
                        unknown_labels[label] += 1

                # 라벨 조합별 통계
                combination = (
                    "+".join(sorted(set(labels)))
                    if labels
                    else "라벨 없음([])"
                )

                label_combination_distribution[
                    combination
                ] += 1

                metadata = pair["metadata"]

                relation = metadata.get("relation")
                emotion = metadata.get("speaker_emotion")

                if relation:
                    relation_distribution[relation] += 1

                if emotion:
                    emotion_distribution[emotion] += 1

            if conversation_count % 1000 == 0:
                print(
                    f"\r대화 처리: {conversation_count:,}개 / "
                    f"공감 데이터: {pair_count:,}개",
                    end="",
                    flush=True,
                )

    print("\n처리 완료")

    return {
        "split": split_name,
        "input_file": str(input_path),
        "output_file": str(output_path),
        "conversations": conversation_count,
        "empathy_pairs": pair_count,
        "labeled_listener_count": labeled_listener_count,
        "skipped_no_speaker": skipped_no_speaker,
        "label_distribution": dict(label_distribution),
        "label_combination_distribution": dict(
            label_combination_distribution
        ),
        "relation_distribution": dict(relation_distribution),
        "emotion_distribution": dict(emotion_distribution),
        "unknown_labels": dict(unknown_labels),
        "expected_pairs": EXPECTED[split_name],
    }


# ==================================================
# 5. 메인 실행
# ==================================================

def main():

    parser = argparse.ArgumentParser(
        description="AI Hub 공감 학습 데이터 추출"
    )

    parser.add_argument(
        "--input-dir",
        default=str(INPUT_DIR),
        help="기존 JSONL 데이터 폴더",
    )

    parser.add_argument(
        "--output-dir",
        default=str(OUTPUT_DIR),
        help="공감 학습 데이터 저장 폴더",
    )

    parser.add_argument(
        "--context-turns",
        type=int,
        default=DEFAULT_CONTEXT_TURNS,
        help="Listener 응답 이전에 포함할 발화 수",
    )

    args = parser.parse_args()

    if args.context_turns < 1:
        raise ValueError(
            "context-turns는 1 이상이어야 합니다."
        )

    input_dir = Path(args.input_dir)
    output_dir = Path(args.output_dir)

    print("=" * 60)
    print("HEARTLINE AI Hub 공감 학습 데이터 생성")
    print("=" * 60)

    print(f"\n입력 폴더: {input_dir.resolve()}")
    print(f"출력 폴더: {output_dir.resolve()}")

    # 입력 파일 존재 여부 사전 확인
    for name in (
        "training.jsonl",
        "validation.jsonl"
    ):

        path = input_dir / name

        if not path.is_file():

            raise FileNotFoundError(
                f"입력 파일을 찾을 수 없습니다: "
                f"{path.resolve()}\n"
                "먼저 aihub_loader.py로 원본 데이터를 "
                "전처리하세요."
            )

    output_dir.mkdir(
        parents=True,
        exist_ok=True,
    )

    results = {}

    for split_name in ("Training", "Validation"):

        input_path = (
            input_dir / f"{split_name.lower()}.jsonl"
        )

        output_path = (
            output_dir
            / f"{split_name.lower()}_empathy.jsonl"
        )

        if not input_path.exists():
            raise FileNotFoundError(
                f"입력 파일을 찾을 수 없습니다: {input_path}"
            )

        results[split_name] = process_split(
            input_path,
            output_path,
            split_name,
            args.context_turns,
        )

    total_pairs = sum(
        result["empathy_pairs"]
        for result in results.values()
    )

    summary = {
        "total_empathy_pairs": total_pairs,
        "context_turns": args.context_turns,
        "labels": EMPATHY_LABELS,
        "splits": results,
    }

    summary_path = output_dir / "empathy_summary.json"

    with summary_path.open("w", encoding="utf-8") as file:

        json.dump(
            summary,
            file,
            ensure_ascii=False,
            indent=4,
        )

    print("\n" + "=" * 60)
    print("AI Hub 공감 학습 데이터 추출 결과")
    print("=" * 60)

    for split_name, result in results.items():

        print(f"\n[{split_name}]")

        print(
            f"대화 수: {result['conversations']:,}"
        )

        print(
            f"공감 학습 데이터: "
            f"{result['empathy_pairs']:,}"
        )

        print(
            f"대응 Speaker 없음: "
            f"{result['skipped_no_speaker']:,}"
        )

        print(
            f"예상 데이터 수: "
            f"{result['expected_pairs']:,}"
        )

        print("\n라벨 분포:")

        for label in EMPATHY_LABELS:

            print(
                f"  {label}: "
                f"{result['label_distribution'].get(label, 0):,}"
            )

        print("\n라벨 조합:")

        for label, count in sorted(
            result["label_combination_distribution"].items(),
            key=lambda item: item[1],
            reverse=True,
        ):

            print(f"  {label}: {count:,}")

        if result["unknown_labels"]:

            print("\n확인되지 않은 라벨:")
            print(result["unknown_labels"])

    print("\n" + "=" * 60)
    print(f"전체 공감 학습 데이터: {total_pairs:,}개")
    print("=" * 60)

    print("\n저장 파일:")

    print(
        f"- {output_dir / 'training_empathy.jsonl'}"
    )

    print(
        f"- {output_dir / 'validation_empathy.jsonl'}"
    )

    print(f"- {summary_path}")

    print(
        "\n기존 HEARTLINE 학습 데이터와 모델은 "
        "수정하지 않았습니다."
    )

    print("이번 단계에서는 데이터 추출만 수행했습니다.")


if __name__ == "__main__":
    main()
