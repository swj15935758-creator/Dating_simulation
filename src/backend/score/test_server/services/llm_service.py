
# ==========================================
# LLM 서비스
# ==========================================
# OpenAI GPT API를 호출하는 파일
#
# 주요 기능
# 1. 에피소드 시작 시 캐릭터 첫 대사 생성
# 2. 사용자 메시지에 대한 캐릭터 답변 생성
# 3. 사용자와 캐릭터의 대화 분석
# ==========================================

import json

from openai import OpenAI

from backend.score.test_server.config.settings import OPENAI_API_KEY, OPENAI_MODEL

from backend.score.test_server.prompts.prompt_builder import (
    build_opening_messages,
    build_response_messages,
    build_analysis_messages
)


# ==========================================
# OpenAI 클라이언트 생성
# ==========================================

if not OPENAI_API_KEY:
    raise ValueError(
        ".env에 OPENAI_API_KEY 또는 AI_API_KEY를 설정해 주세요."
    )

client = OpenAI(api_key=OPENAI_API_KEY)
def get_client():
    if not OPENAI_API_KEY:
        raise ValueError("OpenAI API 키가 설정되지 않았습니다.")
    return OpenAI(api_key=OPENAI_API_KEY, timeout=30.0, max_retries=0)


# ==========================================
# GPT JSON 응답 처리
# ==========================================

def call_gpt_json(messages: list) -> dict:
    try:
        response = client.chat.completions.create(
        # GPT API 호출
        response = get_client().chat.completions.create(
            model=OPENAI_MODEL,
            messages=messages,
            response_format={"type": "json_object"},
            temperature=0.7
        )

        content = response.choices[0].message.content

        if not content:
            raise ValueError("GPT 응답 내용이 비어 있습니다.")

        result = json.loads(content)

        if not isinstance(result, dict):
            raise ValueError("GPT 응답이 JSON 객체가 아닙니다.")

        return result

    except json.JSONDecodeError as e:
        raise ValueError(f"GPT JSON 파싱 실패: {e}") from e

    except Exception as e:
        raise RuntimeError(f"GPT API 호출 실패: {e}") from e


# ==========================================
# 캐릭터 대사 검증
# ==========================================

def validate_reply(result: dict) -> str:
    if not isinstance(result, dict):
        raise ValueError("GPT 응답이 딕셔너리가 아닙니다.")

    if "reply" not in result:
        raise ValueError("GPT 응답에 reply 항목이 없습니다.")

    reply = result["reply"]

    if not isinstance(reply, str):
        raise ValueError("캐릭터 대사는 문자열이어야 합니다.")

    if not reply.strip():
        raise ValueError("GPT가 빈 대사를 반환했습니다.")

    return reply.strip()


# ==========================================
# 1. 에피소드 시작 첫 대사 생성
# ==========================================

def generate_opening_dialogue(
    persona: dict,
    context: dict,
    episode: dict
) -> str:

    messages = build_opening_messages(
        persona=persona,
        context=context,
        episode=episode,
        opening_dialogue_prompt=""
    )

    result = call_gpt_json(messages)

    return validate_reply(result)


# ==========================================
# 2. 사용자 메시지에 대한 캐릭터 답변 생성
# ==========================================

def generate_character_response(
    persona: dict,
    context: dict,
    episode: dict,
    user_message: str,
    is_final_turn: bool = False
) -> str:

    if not isinstance(user_message, str) or not user_message.strip():
        raise ValueError("사용자 메시지가 비어 있습니다.")

    messages = build_response_messages(
        persona=persona,
        context=context,
        episode=episode,
        user_message=user_message,
        is_final_turn=is_final_turn
    )

    result = call_gpt_json(messages)

    return validate_reply(result)


# ==========================================
# 3. 사용자와 캐릭터의 대화 분석
# ==========================================

def analyze_conversation(
    persona: dict,
    context: dict,
    episode: dict,
    user_message: str,
    character_message: str
) -> dict:

    if not isinstance(user_message, str) or not user_message.strip():
        raise ValueError("분석할 사용자 메시지가 없습니다.")

    if not isinstance(character_message, str) or not character_message.strip():
        raise ValueError("분석할 캐릭터 메시지가 없습니다.")

    messages = build_analysis_messages(
        persona=persona,
        context=context,
        episode=episode,
        user_message=user_message,
        character_message=character_message
    )

    result = call_gpt_json(messages)

    if "features" not in result:
        raise ValueError("GPT 분석 결과에 features 항목이 없습니다.")

    features = result["features"]

    if not isinstance(features, dict):
        raise ValueError(
            "GPT 분석 결과의 features는 딕셔너리여야 합니다."
        )

    required_features = [
        "preference_match",
        "dislike_match",
        "empathy",
        "interest",
        "sincerity",
        "context_match"
    ]

    for feature in required_features:

        if feature not in features:
            raise ValueError(
                f"분석 특성이 누락되었습니다: {feature}"
            )

        value = features[feature]

        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise ValueError(
                f"{feature}는 숫자형이어야 합니다."
            )

        if not 0.0 <= value <= 1.0:
            raise ValueError(
                f"{feature} 값이 허용 범위를 벗어났습니다."
            )

        features[feature] = float(value)

    result["reason"] = str(
        result.get("reason", "")
    )

    return result
