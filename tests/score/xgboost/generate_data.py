import os
import sys
import json
import uuid
import re
import math
import shutil

from pathlib import Path
from datetime import datetime
from difflib import SequenceMatcher

import pandas as pd
from dotenv import load_dotenv
from openai import OpenAI


# =========================================================
# 1. 경로 및 기본 설정
# =========================================================

BASE_DIR = Path(__file__).resolve().parent.parent

PROJECT_ROOT = Path(__file__).resolve().parents[3]
SRC_DIR = PROJECT_ROOT / "src"

ENV_FILE = SRC_DIR / ".env"
DATA_DIR = BASE_DIR / "data"

OUTPUT_FILE = DATA_DIR / "llm_generated_data_user_empathy.csv"
TEMP_FILE = DATA_DIR / "llm_generated_data_user_empathy.tmp"

DATA_DIR.mkdir(parents=True, exist_ok=True)

if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))


# AI Hub 공감 유형 분석기
from backend.services.empathy_service import (
    predict_empathy_types
)


# 생성 설정
TOTAL_GENERATE_COUNT = 700

TYPE_A_COUNT = 350
TYPE_B_COUNT = 350

BATCH_SIZE = 20
MAX_RETRIES = 40

SIMILARITY_THRESHOLD = 0.82
MAX_PROMPT_EXAMPLES = 60

MODEL_NAME = "gpt-4.1-mini"


# =========================================================
# 2. CSV 컬럼
# =========================================================

COLUMNS = [
    "sample_id",
    "created_at",
    "personality_type",

    "scenario_type",
    "user_utterance",
    "character_message",
    "context_summary",
    "emotion",
    "behavior",

    # LLM 분석 특성 6개
    "preference_match",
    "dislike_match",
    "empathy",
    "interest",
    "sincerity",
    "context_match",

    # AI Hub 공감 유형 특성 4개
    "empathy_agreement",
    "empathy_comfort",
    "empathy_encouragement",
    "empathy_advice",

    # Python 관계 정보 3개
    "repetition_count",
    "previous_affection",
    "previous_trust",

    # LLM 제안 점수
    "llm_suggested_affection_change",
    "llm_suggested_trust_change",

    # 학습 정답 컬럼
    "original_affection_change",
    "corrected_affection_change",
    "original_trust_change",
    "corrected_trust_change"
]


# XGBoost 입력 Feature 13개
# 반드시 학습 코드와 동일한 순서로 사용

FEATURE_COLUMNS = [
    # LLM 6개
    "preference_match",
    "dislike_match",
    "empathy",
    "interest",
    "sincerity",
    "context_match",

    # AI Hub 4개
    "empathy_agreement",
    "empathy_comfort",
    "empathy_encouragement",
    "empathy_advice",

    # Python 3개
    "repetition_count",
    "previous_affection",
    "previous_trust"
]


# =========================================================
# 3. 캐릭터 성격 설정
# =========================================================

PERSONALITIES = {
    "A": """
[Type A - 안정형]

성격:
- 차분하고 신중하며 안정적인 성격
- 겉으로는 무뚝뚝하고 감정 표현이 적음
- 상대방의 말을 오래 기억함
- 작은 약속도 중요하게 생각함
- 쉽게 마음을 열지 않지만 신뢰가 쌓이면 속마음을 이야기함

연애관:
- 진지하고 안정적인 관계를 선호함
- 신중하고 점진적으로 관계를 발전시킴

선호:
- 약속을 잘 지키는 행동
- 사전 계획과 책임감
- 진심 어린 대화
- 일관성 있는 태도
- 깊이 있는 대화

비선호:
- 무책임한 행동
- 반복되는 농담으로 진지한 대화를 회피하는 태도
- 가벼운 대화만 지속하는 행동
- 이전 대화를 기억하지 못하는 행동
- 약속을 가볍게 여기는 태도

호감도:
- 진심 어린 관심과 깊은 대화에 호감을 느낌
- 자신의 말을 진지하게 들어주면 긍정적으로 반응함
- 호감이 점진적으로 상승함

신뢰도:
- 약속을 지키고 일관성 있는 행동을 하면 상승함
- 말과 행동이 다르면 하락할 수 있음

갈등:
- 서운함을 쌓아두는 경향이 있음
- 무책임하거나 약속을 어기는 행동에 부정적으로 반응함
""",

    "B": """
[Type B - 즉흥형]

성격:
- 발랄하고 장난스러우며 외향적인 성격
- 사람들과 쉽게 친해지고 농담을 즐김
- 즉흥적인 활동과 새로운 경험을 좋아함
- 감정 표현이 적극적임
- 관계가 의무나 통제로 변하면 부담을 느낌

연애관:
- 자유롭고 설레는 관계를 선호함
- 호감은 빠르게 형성될 수 있지만 관계 확정은 신중함

선호:
- 유머와 즐거운 대화
- 즉흥적인 데이트 제안
- 새로운 경험
- 자유로운 분위기
- 솔직한 소통

비선호:
- 지나친 간섭과 통제
- 관계에 대한 지나친 압박
- 즉각적인 관계 확답 요구
- 강압적인 태도

호감도:
- 즐거운 대화와 유머에 호감을 느낌
- 새로운 활동이나 데이트 제안에 긍정적으로 반응함
- 호감이 빠르게 상승할 수 있지만 상황에 따라 변동이 큼

신뢰도:
- 자신의 자율성을 존중하면 상승함
- 솔직하고 편안한 소통을 중요하게 생각함
- 통제하거나 압박하면 하락할 수 있음

갈등:
- 상대방이 자신을 통제한다고 느끼면 거리를 둠
- 진지한 상황에서도 농담으로 넘기는 경향이 있음
"""
}


# =========================================================
# 4. 상황 유형
# =========================================================

SCENARIO_TYPES = """
다음 상황을 다양하게 활용한다.

1. 처음 만나는 상황
2. 일상적인 안부와 관심 표현
3. 진심 어린 칭찬
4. 상대방의 취미에 관심 보이기
5. 갑작스러운 데이트 제안
6. 계획적인 데이트 제안
7. 약속을 지키는 상황
8. 약속을 잊어버리는 상황
9. 사과와 화해
10. 질투하는 상황
11. 서운함을 표현하는 상황
12. 상대방을 위로하는 상황
13. 상대방의 고민을 들어주는 상황
14. 거짓말을 하거나 진실을 밝히는 상황
15. 지나친 간섭과 통제
16. 자유와 개인 시간을 존중하는 상황
17. 반복적인 농담과 장난
18. 진지한 대화를 회피하는 상황
19. 이전 대화를 기억하는 상황
20. 이전 대화를 기억하지 못하는 상황
21. 무관심하거나 대화를 회피하는 상황
22. 예상하지 못한 배려를 하는 상황
23. 갈등이 발생하는 상황
24. 관계에 대한 부담을 표현하는 상황
25. 호감은 높지만 신뢰가 낮은 상황
26. 신뢰는 높지만 호감이 낮은 상황
27. 상대방의 실수를 이해하는 상황
28. 솔직하게 감정을 표현하는 상황
29. 즐겁지만 진지함은 부족한 상황
30. 진지하지만 설렘은 적은 상황
31. 상대방의 선택을 존중하는 상황
32. 서로의 의견이 다른 상황
33. 말과 행동이 일치하는 상황
34. 말과 행동이 일치하지 않는 상황
35. 상대방의 경계를 존중하는 상황
36. 자신의 잘못을 인정하는 상황
"""


# =========================================================
# 5. LLM 특성 정의
# =========================================================

FEATURE_DEFINITIONS = """
모든 특성은 캐릭터 관점에서 사용자의 마지막 발언과 행동을 평가한다.

각 특성은 0.0부터 1.0 사이의 숫자다.

1. preference_match (선호도 일치)
사용자의 발언과 행동이 캐릭터의 선호와 가치관에 얼마나 일치하는지 평가한다.

2. dislike_match (비선호도 일치)
사용자의 발언과 행동이 캐릭터의 비선호 행동에 얼마나 해당하는지 평가한다.
0은 비선호 행동이 없음을 의미하고 1은 강한 비선호 행동을 의미한다.

3. empathy (공감)
사용자가 캐릭터의 감정이나 입장을 얼마나 이해하고 적절하게 반응했는지 평가한다.

4. interest (관심도)
사용자가 캐릭터에게 얼마나 관심을 보였는지 평가한다.
질문의 개수만으로 평가하지 않는다.

5. sincerity (진정성)
사용자의 발언이 얼마나 진솔하고 성의 있는지 평가한다.
과장된 칭찬이나 무조건적인 긍정은 진정성의 근거가 아니다.

6. context_match (맥락 일치)
사용자의 발언이 현재 상황과 이전 대화 내용에 얼마나 자연스럽게 연결되는지 평가한다.
"""


# =========================================================
# 6. 점수 평가 기준
# =========================================================

SCORE_RULES = """
호감도와 신뢰도 변화량을 반드시 별도로 판단한다.

호감도는 설렘, 매력, 친밀감, 함께하고 싶은 마음이다.
신뢰도는 약속, 솔직함, 책임감, 말과 행동의 일관성이다.

[호감도 변화량]

+1 ~ +2: 작은 관심이나 가벼운 긍정적 반응
+3 ~ +5: 분명하게 즐겁거나 매력적인 대화
+6 ~ +8: 강한 설렘이나 깊은 정서적 교감
+9 ~ +10: 매우 특별하고 인상적인 경험

0: 호감도에 영향이 거의 없음

-1 ~ -2: 가벼운 실망이나 작은 불편함
-3 ~ -5: 분명한 서운함이나 매력 감소
-6 ~ -8: 큰 상처나 강한 실망
-9 ~ -10: 관계에 심각한 영향을 주는 사건

[신뢰도 변화량]

+1 ~ +2: 작은 배려나 가벼운 신뢰 형성
+3 ~ +5: 솔직한 소통이나 책임감 있는 행동
+6 ~ +8: 중요한 약속을 지키거나 신뢰를 크게 높이는 행동
+9 ~ +10: 매우 중요한 상황에서 특별한 책임감을 보여주는 행동

0: 신뢰도에 영향이 거의 없음

-1 ~ -2: 작은 불안이나 가벼운 의심
-3 ~ -5: 분명한 실망이나 신뢰 저하
-6 ~ -8: 중요한 약속 위반이나 심각한 불성실
-9 ~ -10: 거짓말이나 배신 등 신뢰를 크게 무너뜨리는 사건

[중요 규칙]

- 호감도와 신뢰도를 같은 숫자로 맞추지 않는다.
- 두 변화량이 서로 다른 방향일 수 있다.
- 긍정적인 상황이라고 반드시 점수를 높이지 않는다.
- 부정적인 상황이라고 반드시 최저 점수를 주지 않는다.
- 점수는 -10부터 +10 사이의 정수로 작성한다.
"""


# =========================================================
# 7. AI Hub 공감 유형 설정
# =========================================================

EMPATHY_FEATURE_MAP = {
    "동조": "empathy_agreement",
    "위로": "empathy_comfort",
    "격려": "empathy_encouragement",
    "조언": "empathy_advice"
}


# =========================================================
# 8. OpenAI 연결
# =========================================================

def create_client():

    if not ENV_FILE.exists():
        raise FileNotFoundError(
            f".env 파일을 찾을 수 없습니다: {ENV_FILE}"
        )

    load_dotenv(ENV_FILE)

    api_key = os.getenv("OPENAI_API_KEY")

    if not api_key:
        raise ValueError(
            ".env 파일에 OPENAI_API_KEY가 없습니다."
        )

    model_name = os.getenv("OPENAI_MODEL", MODEL_NAME)

    client = OpenAI(
        api_key=api_key,
        timeout=120,
        max_retries=2
    )

    return client, model_name


# =========================================================
# 9. 중복 검사
# =========================================================

def normalize_text(text):

    text = str(text).strip().lower()
    text = re.sub(r"[\s\W_]+", "", text)

    return text


def is_duplicate(new_text, existing_texts):

    normalized_new = normalize_text(new_text)

    if not normalized_new:
        return True

    for old_text in existing_texts:

        normalized_old = normalize_text(old_text)

        if not normalized_old:
            continue

        if normalized_new == normalized_old:
            return True

        similarity = SequenceMatcher(
            None,
            normalized_new,
            normalized_old
        ).ratio()

        if similarity >= SIMILARITY_THRESHOLD:
            return True

    return False


# =========================================================
# 10. 프롬프트 생성
# =========================================================

def generate_prompt(
    personality_type,
    count,
    existing_examples
):

    personality = PERSONALITIES[personality_type]

    examples = existing_examples[-MAX_PROMPT_EXAMPLES:]

    existing_text = json.dumps(
        examples,
        ensure_ascii=False,
        indent=2
    )

    return f"""
너는 AI 연애 시뮬레이션의 학습 데이터를 생성하는 전문가다.

정확히 {count}개의 새로운 학습 데이터를 생성한다.

[캐릭터 성격]

{personality}

[상황 유형]

{SCENARIO_TYPES}

[기존 생성 데이터 - 중복 금지]

{existing_text}

위 데이터와 사용자 발언, 상황, 대화 흐름이 중복되지 않도록 한다.

단순히 단어 몇 개만 바꾼 문장은 생성하지 않는다.
기존 상황을 그대로 재구성하지 않는다.

[데이터 생성 규칙]

각 데이터에는 반드시 다음 내용이 있어야 한다.

1. 구체적인 상황
2. 사용자가 실제로 말할 자연스러운 한국어 발언
3. 사용자의 발언에 대한 캐릭터의 자연스러운 한국어 응답
4. 이전 대화와 현재 상황을 요약한 내용
5. 캐릭터의 감정과 행동
6. 6개의 LLM 분석 특성
7. 이전 호감도와 신뢰도
8. 호감도와 신뢰도 변화량

사용자 발언과 캐릭터 응답은 서로 자연스럽게 이어져야 한다.

캐릭터 응답은 해당 성격 유형의 말투와 성격을 반영한다.

[분석 특성]

{FEATURE_DEFINITIONS}

[기타 변수]

- repetition_count: 같은 행동이나 표현이 반복된 횟수, 0 이상의 정수
- previous_affection: 이전 호감도, 0~100
- previous_trust: 이전 신뢰도, 0~100

이전 호감도와 신뢰도는 낮음, 중간, 높음이 골고루 나오도록 한다.
두 점수는 서로 독립적으로 설정할 수 있다.

[점수 평가]

{SCORE_RULES}

[다양성 규칙]

- 긍정적인 상황과 부정적인 상황을 다양하게 포함한다.
- 평범한 일상 상황도 포함한다.
- 사과, 갈등, 배려, 질투, 약속, 취미, 데이트 등 다양한 상황을 사용한다.
- 호감도는 높지만 신뢰도는 낮은 사례도 만든다.
- 신뢰도는 높지만 호감도는 낮은 사례도 만든다.
- 두 점수가 모두 변하지 않는 사례도 포함한다.
- Type A와 Type B의 반응 차이를 반영한다.

[출력 형식]

반드시 아래 JSON 구조로 출력한다.

{{
    "samples": [
        {{
            "scenario_type": "취미에 대한 관심 표현",
            "user_utterance": "지난번에 말한 전시회 찾아봤어. 생각보다 흥미롭더라.",
            "character_message": "정말? 찾아봤구나. 나도 관심 있던 곳인데 같이 가볼래?",
            "context_summary": "캐릭터가 이전 대화에서 관심 있는 전시회를 소개한 상황",
            "emotion": "반가움",
            "behavior": "전시회에 관해 조금 더 이야기함",

            "preference_match": 0.8,
            "dislike_match": 0.0,
            "empathy": 0.3,
            "interest": 0.9,
            "sincerity": 0.8,
            "context_match": 0.9,

            "repetition_count": 0,
            "previous_affection": 35,
            "previous_trust": 20,

            "llm_suggested_affection_change": 5,
            "llm_suggested_trust_change": 1
        }}
    ]
}}

정확히 {count}개의 데이터를 생성한다.

JSON 이외의 설명은 출력하지 않는다.
"""


# =========================================================
# 11. LLM 데이터 생성
# =========================================================

def generate_samples(
    client,
    model_name,
    personality_type,
    count,
    existing_examples
):

    prompt = generate_prompt(
        personality_type,
        count,
        existing_examples
    )

    response = client.chat.completions.create(
        model=model_name,
        messages=[
            {
                "role": "system",
                "content": (
                    "너는 AI 연애 시뮬레이션 학습 데이터 생성 전문가다. "
                    "JSON 형식을 엄격히 지키고, "
                    "실제 대화에 근거한 현실적인 데이터를 생성한다."
                )
            },
            {
                "role": "user",
                "content": prompt
            }
        ],
        response_format={"type": "json_object"},
        temperature=0.8
    )

    content = response.choices[0].message.content

    if not content:
        raise ValueError("LLM 응답이 비어 있습니다.")

    result = json.loads(content)

    samples = result.get("samples")

    if not isinstance(samples, list):
        raise ValueError("samples가 리스트가 아닙니다.")

    generated_count = len(samples)

    # 초과 생성: 앞에서부터 요청한 개수만 사용
    if generated_count > count:

        print(
            f"초과 생성: 요청 {count}개 / "
            f"생성 {generated_count}개 → "
            f"앞의 {count}개 사용"
        )

        samples = samples[:count]

    # 부족 생성: 생성된 데이터만 반환
    # 부족한 수량은 다음 반복에서 다시 생성
    elif generated_count < count:

        print(
            f"일부 생성: 요청 {count}개 / "
            f"생성 {generated_count}개 → "
            f"부족분은 다음 회차에서 생성"
        )

    return samples


# =========================================================
# 12. AI Hub 공감 유형 분석
# =========================================================

def predict_empathy_features(
    user_message,
    character_message=""
):
    """
    사용자 발언만으로 공감 특징값 4개를 추출한다.

    실제 서비스와 동일한 입력 조건을 사용한다.
    이전 대화와 캐릭터 응답은 공감 분석에 사용하지 않는다.
    """

    result = predict_empathy_types(
        context={
            "conversation_history": []
        },
        user_message=user_message,
        character_message=""
    )

    scores = result.get("scores", {})

    output = {}

    # empathy_service.py에서 반환하는
    # 영어 특성명으로 공감 점수를 조회한다.

    for feature_name in EMPATHY_FEATURE_MAP.values():

        if feature_name not in scores:
            raise ValueError(
                f"AI Hub 점수 누락: {feature_name}"
            )

        value = float(scores[feature_name])

        if not math.isfinite(value) or not 0 <= value <= 1:
            raise ValueError(
                f"AI Hub 점수 범위 오류: {feature_name}={value}"
            )

        output[feature_name] = value

    return output


# =========================================================
# 13. 데이터 검증 및 행 생성
# =========================================================

LLM_NUMERIC_FEATURES = [
    "preference_match",
    "dislike_match",
    "empathy",
    "interest",
    "sincerity",
    "context_match"
]


def make_row(sample, personality_type):

    if not isinstance(sample, dict):
        raise ValueError("생성 데이터가 JSON 객체가 아닙니다.")

    required_fields = [
        "scenario_type",
        "user_utterance",
        "character_message",
        "context_summary",
        "emotion",
        "behavior",

        "preference_match",
        "dislike_match",
        "empathy",
        "interest",
        "sincerity",
        "context_match",

        "repetition_count",
        "previous_affection",
        "previous_trust",

        "llm_suggested_affection_change",
        "llm_suggested_trust_change"
    ]

    for field in required_fields:

        if field not in sample:
            raise ValueError(
                f"필수 필드 누락: {field}"
            )

    row = {
        "sample_id": str(uuid.uuid4()),
        "created_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "personality_type": personality_type
    }

    for field in required_fields:
        row[field] = sample[field]

    # 문자열 검사
    text_fields = [
        "scenario_type",
        "user_utterance",
        "character_message",
        "context_summary",
        "emotion",
        "behavior"
    ]

    for field in text_fields:

        row[field] = str(row[field]).strip()

        if not row[field]:
            raise ValueError(
                f"{field} 값이 비어 있습니다."
            )

    # LLM 특성 검사
    for field in LLM_NUMERIC_FEATURES:

        value = float(row[field])

        if not math.isfinite(value) or not 0 <= value <= 1:
            raise ValueError(
                f"{field} 값 오류: {value}"
            )

        row[field] = value

    # 반복 횟수
    repetition = float(row["repetition_count"])

    if (
        not math.isfinite(repetition)
        or repetition < 0
        or not repetition.is_integer()
    ):
        raise ValueError(
            "repetition_count는 0 이상의 정수여야 합니다."
        )

    row["repetition_count"] = int(repetition)

    # 이전 관계 점수
    for field in [
        "previous_affection",
        "previous_trust"
    ]:

        value = float(row[field])

        if not math.isfinite(value) or not 0 <= value <= 100:
            raise ValueError(
                f"{field} 값 오류: {value}"
            )

        row[field] = value

    # 변화량
    for field in [
        "llm_suggested_affection_change",
        "llm_suggested_trust_change"
    ]:

        value = float(row[field])

        if not math.isfinite(value) or not -10 <= value <= 10:
            raise ValueError(
                f"{field} 값 오류: {value}"
            )

        row[field] = value

    # 학습용 정답 컬럼 초기값
    row["original_affection_change"] = row[
        "llm_suggested_affection_change"
    ]

    row["corrected_affection_change"] = row[
        "llm_suggested_affection_change"
    ]

    row["original_trust_change"] = row[
        "llm_suggested_trust_change"
    ]

    row["corrected_trust_change"] = row[
        "llm_suggested_trust_change"
    ]

    # AI Hub 실제 예측 점수
    # 사용자 발언을 기준으로 공감 특징값 4개 추출
    empathy_features = predict_empathy_features(
        user_message=row["user_utterance"]
    )

    row.update(empathy_features)

    return row


# =========================================================
# 14. 중복 방지용 기존 데이터 예시
# =========================================================

def get_prompt_examples(rows, personality_type):

    selected = [
        row for row in rows
        if row["personality_type"] == personality_type
    ]

    return [
        {
            "scenario_type": row["scenario_type"],
            "user_utterance": row["user_utterance"],
            "character_message": row["character_message"]
        }
        for row in selected[-MAX_PROMPT_EXAMPLES:]
    ]


# =========================================================
# 15. 성격별 데이터 생성
# =========================================================

def generate_personality_data(
    client,
    model_name,
    personality_type,
    target_count,
    all_rows,
    all_utterances
):

    accepted_rows = []

    print("\n" + "=" * 55)
    print(f"Type {personality_type} 데이터 생성 시작")
    print(f"목표: {target_count}개")
    print("=" * 55)

    for attempt in range(1, MAX_RETRIES + 1):

        remaining = target_count - len(accepted_rows)

        if remaining <= 0:
            break

        request_count = min(BATCH_SIZE, remaining)

        print(
            f"\n[{attempt}/{MAX_RETRIES}] "
            f"Type {personality_type} "
            f"남은 데이터: {remaining}개"
        )

        current_reference = all_rows + accepted_rows

        examples = get_prompt_examples(
            current_reference,
            personality_type
        )

        try:

            samples = generate_samples(
                client=client,
                model_name=model_name,
                personality_type=personality_type,
                count=request_count,
                existing_examples=examples
            )

        except Exception as e:

            print(f"LLM 생성 오류: {e}")
            continue

        added_count = 0
        duplicate_count = 0
        error_count = 0

        for sample in samples:

            try:

                if not isinstance(sample, dict):
                    raise ValueError(
                        "생성 데이터가 JSON 객체가 아닙니다."
                    )

                utterance = str(
                    sample.get("user_utterance", "")
                ).strip()

                if not utterance:
                    raise ValueError(
                        "user_utterance가 비어 있습니다."
                    )

                # 기존 데이터와 중복 검사
                if is_duplicate(
                    utterance,
                    all_utterances
                ):
                    duplicate_count += 1
                    continue

                # 현재 생성 묶음에서 확보한 데이터와 중복 검사
                if is_duplicate(
                    utterance,
                    [
                        item["user_utterance"]
                        for item in accepted_rows
                    ]
                ):
                    duplicate_count += 1
                    continue

                # 중복 검사를 통과한 데이터만 AI Hub 추론 실행
                row = make_row(
                    sample,
                    personality_type
                )

                accepted_rows.append(row)
                all_utterances.append(utterance)

                added_count += 1

            except Exception as e:

                error_count += 1
                print(f"데이터 처리 제외: {e}")

        print(f"신규 통과: {added_count}개")
        print(f"중복 제외: {duplicate_count}개")
        print(f"처리 오류: {error_count}개")

        print(
            f"현재 확보: "
            f"{len(accepted_rows)}/{target_count}"
        )

    if len(accepted_rows) != target_count:

        raise RuntimeError(
            f"Type {personality_type} 생성 실패: "
            f"{len(accepted_rows)}/{target_count}"
        )

    return accepted_rows


# =========================================================
# 16. CSV 저장
# =========================================================

def save_data(rows):

    final_df = pd.DataFrame(
        rows,
        columns=COLUMNS
    )

    if len(final_df) != TOTAL_GENERATE_COUNT:
        raise ValueError(
            f"저장 데이터 수 오류: {len(final_df)}"
        )

    if final_df["personality_type"].value_counts().to_dict() != {
        "A": TYPE_A_COUNT,
        "B": TYPE_B_COUNT
    }:
        raise ValueError(
            "Type A/B 데이터 개수가 올바르지 않습니다."
        )

    if final_df["user_utterance"].duplicated().any():
        raise ValueError(
            "중복된 사용자 발언이 발견되어 저장을 중단합니다."
        )

    if final_df[FEATURE_COLUMNS].isna().any().any():
        raise ValueError(
            "13개 특성 중 비어 있는 값이 있습니다."
        )

    # 숫자형 변환 및 범위 확인
    for column in FEATURE_COLUMNS:

        final_df[column] = pd.to_numeric(
            final_df[column],
            errors="raise"
        )

        if not final_df[column].map(
            lambda value: math.isfinite(float(value))
        ).all():
            raise ValueError(
                f"{column}에 유효하지 않은 숫자가 있습니다."
            )

    # 임시 파일 저장
    final_df.to_csv(
        TEMP_FILE,
        index=False,
        encoding="utf-8-sig"
    )

    # 기존 사용자 공감 기반 CSV 백업 후 교체
    if OUTPUT_FILE.exists():

        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

        backup_file = DATA_DIR / (
            f"llm_generated_data_user_empathy_backup_{timestamp}.csv"
        )

        shutil.copy2(
            OUTPUT_FILE,
            backup_file
        )

        print(f"\n기존 CSV 백업: {backup_file}")

    TEMP_FILE.replace(OUTPUT_FILE)

    print("\n" + "=" * 55)
    print("700개 데이터 저장 완료")
    print("=" * 55)

    print(f"전체 데이터: {len(final_df)}개")

    print(
        f"Type A: "
        f"{(final_df['personality_type'] == 'A').sum()}개"
    )

    print(
        f"Type B: "
        f"{(final_df['personality_type'] == 'B').sum()}개"
    )

    print(f"특성 개수: {len(FEATURE_COLUMNS)}개")
    print(f"저장 위치: {OUTPUT_FILE}")

    print("\n성격 유형별 데이터 수:")

    print(
        final_df["personality_type"]
        .value_counts()
        .sort_index()
    )

    print("\n공감 유형 특성 통계:")

    print(
        final_df[
            [
                "empathy_agreement",
                "empathy_comfort",
                "empathy_encouragement",
                "empathy_advice"
            ]
        ].describe()
    )


# =========================================================
# 17. 메인 실행
# =========================================================

def main():

    print("=" * 55)
    print("HEARTLINE AI 학습 데이터 생성")
    print("=" * 55)

    print(f"전체 생성 목표: {TOTAL_GENERATE_COUNT}개")
    print(f"Type A: {TYPE_A_COUNT}개")
    print(f"Type B: {TYPE_B_COUNT}개")
    print(f"배치 크기: {BATCH_SIZE}개")
    print(f"최대 생성 시도: {MAX_RETRIES}회")
    print("AI Hub 공감 유형 분석: 사용자 발언 기반")
    print("XGBoost 입력 특성: 13개")

    all_rows = []
    all_utterances = []

    try:

        client, model_name = create_client()

        print(f"\n사용 LLM: {model_name}")

        # Type A 350개
        type_a_rows = generate_personality_data(
            client=client,
            model_name=model_name,
            personality_type="A",
            target_count=TYPE_A_COUNT,
            all_rows=all_rows,
            all_utterances=all_utterances
        )

        all_rows.extend(type_a_rows)

        print("\nType A 생성 완료: 350개")

        # Type B 350개
        type_b_rows = generate_personality_data(
            client=client,
            model_name=model_name,
            personality_type="B",
            target_count=TYPE_B_COUNT,
            all_rows=all_rows,
            all_utterances=all_utterances
        )

        all_rows.extend(type_b_rows)

        print("\nType B 생성 완료: 350개")

        # 전체 데이터 확인
        if len(all_rows) != TOTAL_GENERATE_COUNT:
            raise ValueError(
                f"전체 데이터 수 오류: {len(all_rows)}개"
            )

        # CSV 저장
        save_data(all_rows)

        print("\n700개 데이터 생성 작업이 완료되었습니다.")

    except Exception as e:

        print("\n데이터 생성 작업 실패")
        print(f"오류 내용: {e}")

        if TEMP_FILE.exists():
            TEMP_FILE.unlink()

        print("기존 CSV는 교체하지 않았습니다.")


if __name__ == "__main__":
    main()
