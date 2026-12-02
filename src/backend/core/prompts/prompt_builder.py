
# ==========================================
# HEARTLINE 프롬프트 빌더
# ==========================================
# 시스템 프롬프트, 캐릭터 응답 프롬프트,
# 대화 분석 프롬프트를 조합하여 GPT 요청 메시지 생성
# ==========================================

import json

from backend.core.prompts.system_prompt import get_system_prompt
from backend.core.prompts.response_prompt import get_response_prompt
from backend.core.prompts.analysis_prompt import get_analysis_prompt


# ==========================================
# 1. 공통 데이터 JSON 변환
# ==========================================

def convert_to_json(data) -> str:
    """Python 데이터를 GPT에 전달할 JSON 문자열로 변환한다."""

    return json.dumps(
        data,
        ensure_ascii=False,
        indent=2,
        default=str
    )


# ==========================================
# 2. 캐릭터 성격 유형 추출
# ==========================================

def get_personality_type(persona: dict) -> str:
    """캐릭터 정보에서 성격 유형을 추출한다."""

    personality_type = persona.get("personality_type", "A")
    personality_type = str(personality_type).strip().upper()

    if personality_type not in ("A", "B"):
        raise ValueError(
            f"지원하지 않는 캐릭터 성격 유형입니다: {personality_type}"
        )

    return personality_type


# ==========================================
# 3. 오프닝 대화 생성 메시지
# ==========================================

def build_opening_messages(
    persona: dict,
    context: dict,
    episode: dict,
    opening_dialogue_prompt: str = ""
) -> list:
    """게임 시작 시 캐릭터의 첫 대사를 생성하기 위한 메시지를 만든다."""

    personality_type = get_personality_type(persona)

    opening_input = {
        "persona": persona,
        "context": context,
        "episode": episode,
        "opening_dialogue_prompt": opening_dialogue_prompt
    }

    system_message = "\n\n".join([
        get_system_prompt(),
        get_response_prompt(personality_type),
        """
[오프닝 대화 규칙]

- 현재 에피소드의 첫 만남 상황을 자연스럽게 반영한다.
- 캐릭터의 성격과 말투를 보여준다.
- 사용자가 대화를 시작할 수 있도록 자연스러운 첫 대사를 생성한다.
- 지나치게 친밀하거나 과장된 표현은 피한다.
- 처음 만나는 상황이라면 이전에 만난 적이 있는 것처럼 행동하지 않는다.
- 사용자가 아직 발언하지 않았으므로 사용자의 감정이나 행동을 추측하지 않는다.
- 자연스러운 인사와 대화 시작을 유도한다.
- 내부 분석이나 점수 정보는 출력하지 않는다.
"""
    ])

    user_message = f"""
다음 캐릭터와 에피소드 정보를 참고하여
자연스러운 첫 대사를 생성해라.

[입력 데이터]

{convert_to_json(opening_input)}

[요청]

캐릭터의 성격과 현재 상황에 맞는
자연스러운 오프닝 대사를 생성해라.

지정된 JSON 출력 형식을 반드시 준수해라.
"""

    return [
        {
            "role": "system",
            "content": system_message
        },
        {
            "role": "user",
            "content": user_message
        }
    ]


# ==========================================
# 4. 마지막 턴 응답 규칙
# ==========================================

FINAL_TURN_RESPONSE_RULES = """
[에피소드 마지막 대화 규칙]

현재 대화가 에피소드의 마지막 턴이라면
새로운 주제를 시작하기보다 현재 대화를 자연스럽게 마무리한다.

- 사용자의 마지막 발언에 먼저 반응한다.
- 현재 에피소드의 장소와 상황을 자연스럽게 반영한다.
- 갑자기 새로운 질문이나 주제를 꺼내지 않는다.
- 다음에 이어질 대화를 억지로 시작하지 않는다.
- 대화를 지나치게 급하게 끝내지 않는다.
- 캐릭터의 감정과 성격을 유지하며 자연스럽게 마무리한다.
- 다음 에피소드가 예정되어 있더라도 다음 에피소드의 내용을 미리 설명하지 않는다.
- 게임 종료나 에피소드 전환을 시스템 메시지처럼 직접 언급하지 않는다.
- 내부 점수나 관계 상태를 공개하지 않는다.
"""


# ==========================================
# 5. 캐릭터 응답 생성 메시지
# ==========================================

def build_response_messages(
    persona: dict,
    context: dict,
    episode: dict,
    user_message: str,
    is_final_turn: bool = False
) -> list:
    """사용자의 발언에 대한 캐릭터 응답 생성 메시지를 만든다."""

    if not isinstance(user_message, str) or not user_message.strip():
        raise ValueError("사용자 메시지가 비어 있습니다.")

    personality_type = get_personality_type(persona)

    response_input = {
        "persona": persona,
        "context": context,
        "episode": episode,
        "user_message": user_message
    }

    system_parts = [
        get_system_prompt(),
        get_response_prompt(personality_type)
    ]

    if is_final_turn:
        system_parts.append(FINAL_TURN_RESPONSE_RULES)

    system_message = "\n\n".join(system_parts)

    user_content = f"""
다음 JSON 데이터에는 캐릭터 정보, 현재 대화 맥락,
에피소드 정보, 사용자의 마지막 발언이 포함되어 있다.

반드시 JSON에 포함된 user_message를 정확하게 확인하고
해당 발언에 직접 반응하는 캐릭터 대사를 생성해라.

[입력 데이터]

{convert_to_json(response_input)}

[응답 생성 우선순위]

1. 사용자의 마지막 발언을 정확하게 이해한다.
2. 사용자가 말한 내용에 직접 반응한다.
3. 캐릭터의 성격과 가치관을 반영한다.
4. 이전 대화와 현재 에피소드 상황을 참고한다.
5. 자연스럽게 대화를 이어간다.

[중요]

- 사용자가 말하지 않은 상황을 만들어내지 않는다.
- 사용자의 발언과 무관한 주제로 갑자기 전환하지 않는다.
- 캐릭터의 취향이나 경험을 이야기하더라도
  사용자의 발언에 대한 반응이 먼저 이루어져야 한다.
- 사용자의 발언을 무시하거나 다른 의미로 바꾸지 않는다.
- 캐릭터의 독립적인 성격과 감정은 유지한다.

반드시 지정된 JSON 출력 형식으로만 응답해라.
"""

    return [
        {
            "role": "system",
            "content": system_message
        },
        {
            "role": "user",
            "content": user_content
        }
    ]


# ==========================================
# 6. 대화 분석 메시지
# ==========================================

def build_analysis_messages(
    persona: dict,
    context: dict,
    episode: dict,
    user_message: str,
    character_message: str
) -> list:
    """
    사용자와 캐릭터의 대화를 분석하기 위한 메시지를 만든다.

    GPT는 분석 특성 6개를 추출한다.
    호감도와 신뢰도 변화량은 계산하지 않는다.
    """

    if not isinstance(user_message, str) or not user_message.strip():
        raise ValueError("분석할 사용자 메시지가 비어 있습니다.")

    if not isinstance(character_message, str) or not character_message.strip():
        raise ValueError("분석할 캐릭터 메시지가 비어 있습니다.")

    analysis_input = {
        "persona": persona,
        "context": context,
        "episode": episode,
        "conversation": {
            "user_message": user_message,
            "character_message": character_message
        }
    }

    system_message = "\n\n".join([
        get_system_prompt(),
        get_analysis_prompt()
    ])

    user_content = f"""
다음 JSON 데이터에 포함된 대화 내용을 분석해라.

[분석 입력 데이터]

{convert_to_json(analysis_input)}

[분석 대상]

- user_message: 이번 턴에서 사용자가 실제로 말한 내용
- character_message: 사용자의 발언에 대한 캐릭터의 응답
- conversation_history: 이전 대화 기록
- persona: 캐릭터의 성격, 선호, 비선호, 가치관
- episode: 현재 에피소드의 장소와 상황

[분석 시 반드시 지킬 사항]

1. 이번 턴의 user_message를 중심으로 분석한다.
2. character_message는 대화 맥락을 이해하기 위한 참고 자료로 사용한다.
3. 캐릭터의 행동이나 감정을 사용자의 행동으로 판단하지 않는다.
4. 사용자가 실제로 말하지 않은 내용을 분석 근거로 사용하지 않는다.
5. 이전 대화 기록이 있다면 함께 참고한다.
6. 제공된 정보가 부족하면 임의로 상황을 만들어내지 않는다.
7. 6개 특성을 각각 독립적으로 평가한다.
8. 분석 근거는 실제 대화 내용과 일치해야 한다.

[최종 요청]

분석 특성 6개와 분석 근거를 JSON으로 반환해라.

호감도와 신뢰도 변화량은 계산하지 않는다.
Python에서 관리하는 특성은 출력하지 않는다.

지정된 JSON 출력 형식을 반드시 준수해라.
"""

    return [
        {
            "role": "system",
            "content": system_message
        },
        {
            "role": "user",
            "content": user_content
        }
    ]
