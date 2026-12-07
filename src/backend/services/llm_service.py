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
import re

from backend.core.config.settings import OPENAI_API_KEY, OPENAI_MODEL

from backend.core.prompts.prompt_builder import (
    build_opening_messages,
    build_response_messages,
    build_analysis_messages
)


# ==========================================
# OpenAI 클라이언트 생성
# ==========================================

client = None


# ==========================================
# 작업별 Temperature 설정
# ==========================================

# 캐릭터 대사의 자연스러움 및 표현 다양성
RESPONSE_TEMPERATURE = 0.7

# 대화 특징값 추론의 일관성
ANALYSIS_TEMPERATURE = 0.2


# ==========================================
# GPT JSON 응답 처리
# ==========================================

def call_gpt_json(
    messages: list,
    temperature: float = RESPONSE_TEMPERATURE
) -> dict:

    global client

    if client is None:

        if not OPENAI_API_KEY:
            raise RuntimeError(
                "OPENAI_API_KEY 또는 AI_API_KEY 설정 필요"
            )

        from openai import OpenAI

        client = OpenAI(
            api_key=OPENAI_API_KEY,
            timeout=40,
            max_retries=1
        )

    try:
        # 모델 공통 요청 설정
        request_params = {
            "model": OPENAI_MODEL,
            "messages": messages,
            "response_format": {"type": "json_object"}
        }

        # 기존 모델에만 Temperature 적용
        if not OPENAI_MODEL.lower().startswith("gpt-6"):
            request_params["temperature"] = temperature

        # GPT API 호출
        response = client.chat.completions.create(
            **request_params
        )

        content = response.choices[0].message.content

        if not content:
            raise ValueError(
                "GPT 응답 내용이 비어 있습니다."
            )

        result = json.loads(content)

        if not isinstance(result, dict):
            raise ValueError(
                "GPT 응답이 JSON 객체가 아닙니다."
            )

        return result

    except json.JSONDecodeError as e:
        raise ValueError(
            f"GPT JSON 파싱 실패: {e}"
        ) from e

    except Exception as e:
        raise RuntimeError(
            f"GPT API 호출 실패: {e}"
        ) from e


# ==========================================
# 캐릭터 대사 검증
# ==========================================

class ReplyLanguageError(ValueError):
    pass


def validate_reply(result: dict, language: str = "ko") -> str:

    if not isinstance(result, dict):
        raise ValueError(
            "GPT 응답이 딕셔너리가 아닙니다."
        )

    if "reply" not in result:
        raise ValueError(
            "GPT 응답에 reply 항목이 없습니다."
        )

    reply = result["reply"]

    if not isinstance(reply, str):
        raise ValueError(
            "캐릭터 대사는 문자열이어야 합니다."
        )

    if not reply.strip():
        raise ValueError(
            "GPT가 빈 대사를 반환했습니다."
        )

    reply = reply.strip()[:300].rstrip()
    if language == "en" and (
        re.search(r"[가-힣ㄱ-ㅎㅏ-ㅣ]", reply)
        or not re.search(r"[A-Za-z]", reply)
    ):
        raise ReplyLanguageError("NPC could not respond in English.")
    return reply


def _generate_valid_reply(messages: list, language: str) -> str:
    result = call_gpt_json(messages=messages, temperature=RESPONSE_TEMPERATURE)
    try:
        return validate_reply(result, language)
    except ReplyLanguageError:
        retry_messages = [*messages, {
            "role": "system",
            "content": (
                "The reply must be entirely in natural English. "
                "Use romanized names, not Korean script. "
                'Return JSON {"reply":"..."} only.'
            )
        }]
        result = call_gpt_json(messages=retry_messages, temperature=ANALYSIS_TEMPERATURE)
        return validate_reply(result, language)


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

        # 에피소드별 오프닝 프롬프트 전달
        opening_dialogue_prompt=episode.get(
            "opening_dialogue_prompt", ""
        )
    )

    # 캐릭터 응답 생성용 Temperature 적용
    return _generate_valid_reply(messages, context.get("language", "ko"))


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
        raise ValueError(
            "사용자 메시지가 비어 있습니다."
        )

    messages = build_response_messages(
        persona=persona,
        context=context,
        episode=episode,
        user_message=user_message,
        is_final_turn=is_final_turn
    )

    # 캐릭터 응답 생성용 Temperature 적용
    return _generate_valid_reply(messages, context.get("language", "ko"))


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
        raise ValueError(
            "분석할 사용자 메시지가 없습니다."
        )

    if not isinstance(character_message, str) or not character_message.strip():
        raise ValueError(
            "분석할 캐릭터 메시지가 없습니다."
        )

    messages = build_analysis_messages(
        persona=persona,
        context=context,
        episode=episode,
        user_message=user_message,
        character_message=character_message
    )

    # 특징값 추론용 Temperature 적용
    result = call_gpt_json(
        messages=messages,
        temperature=ANALYSIS_TEMPERATURE
    )

    # 특징값 존재 여부 확인
    if "features" not in result:
        raise ValueError(
            "GPT 분석 결과에 features 항목이 없습니다."
        )

    features = result["features"]

    # 특징값 자료형 확인
    if not isinstance(features, dict):
        raise ValueError(
            "GPT 분석 결과의 features는 딕셔너리여야 합니다."
        )

    # LLM에서 추론하는 필수 특징값 6개
    required_features = [
        "preference_match",
        "dislike_match",
        "empathy",
        "interest",
        "sincerity",
        "context_match"
    ]

    # 특징값 누락 및 허용 범위 검증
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

    # 분석 근거 문자열 변환
    result["reason"] = str(
        result.get("reason", "")
    )

    return result
