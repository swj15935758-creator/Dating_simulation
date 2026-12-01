
# ==========================================
# HEARTLINE 프롬프트 빌더
# ==========================================
# 시스템 프롬프트, 캐릭터 응답 프롬프트,
# 대화 분석 프롬프트를 조합하여 GPT 요청 메시지 생성
# ==========================================

import json

from prompts.system_prompt import get_system_prompt
from prompts.response_prompt import get_response_prompt
from prompts.analysis_prompt import get_analysis_prompt
from backend.score.test_server.prompts.system_prompt import get_system_prompt
from backend.score.test_server.prompts.analysis_prompt import get_analysis_prompt
from backend.score.test_server.prompts.response_prompt import get_response_prompt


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
        {
            "reply": "캐릭터의 첫 대사"
        }
        """
        + build_opening_rule(episode)
        + build_language_rule(persona)
    )
    system_content = apply_language(system_content, persona)

    return [
        {
            "role": "system",
            "content": system_message
        },
        {
            "role": "user",
            "content": user_message
            "content": (
                language_prefix(persona)
                + "다음 에피소드 정보를 참고하여 "
                "캐릭터의 첫 대사를 생성해.\n\n"
                + convert_to_json(opening_input)
            )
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

    # [음성·미디어 추가] 대화 주도 50% 규칙 + 언어(ko/en) 규칙
    system_content += build_lead_rule(context, episode) + build_language_rule(persona)
    system_content = apply_language(system_content, persona)

    return [
        {
            "role": "system",
            "content": system_message
        },
        {
            "role": "user",
            "content": user_content
            "content": (
                language_prefix(persona)
                + "다음 JSON 데이터를 참고하여 "
                "캐릭터의 자연스러운 답변을 생성해.\n\n"
                + convert_to_json(response_input)
            )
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

# ==========================================
# 대화 주도 규칙: 캐릭터가 대화의 50%를 이끈다 (턴마다 번갈아 질문)
# ==========================================

# 에피소드별로 캐릭터가 먼저 물어볼 주제 (앞에서부터, 아직 묻지 않은 것)
LEAD_TOPICS = {
    1: [("취미", ["취미", "쉬는 날", "주말"]), ("좋아하는 영화 장르", ["영화", "장르"]),
        ("좋아하는 책 장르", ["책", "독서", "소설"]), ("운동을 하는지, 어떤 운동을 좋아하는지", ["운동", "헬스", "러닝", "요가"]),
        ("일이나 직장 생활", ["무슨 일", "직업", "회사", "직장"])],
    2: [("방금 본 영화에서 가장 좋았던 장면", ["장면"]), ("좋아하는 음악", ["음악", "노래"]),
        ("산책이나 운동 습관", ["산책", "운동", "걷"]), ("요즘 빠져 있는 것", ["요즘", "빠져"]),
        ("가 보고 싶은 여행지", ["여행"])],
    3: [("연애할 때 중요하게 생각하는 것", ["연애", "중요"]), ("요즘 고민", ["고민"]),
        ("쉬는 날 이상적인 하루", ["하루", "쉬는 날"]), ("앞으로 해 보고 싶은 것", ["해 보고", "꿈", "계획"]),
        ("오늘 만남에 대한 느낌", ["오늘"])],
}


TURNS_IN_EPISODE = 5


def build_opening_rule(episode: dict) -> str:
    """EP2는 사용자가 먼저 질문하도록 캐릭터 첫 대사에 질문을 넣지 않는다"""
    if int(episode.get("episode_number", episode.get("episode_id", 1)) or 1) == 2:
        return (
            "\n        8. [EP2 규칙] 이번 첫 대사에는 질문을 넣지 않는다. 물음표로 끝내지 않는다.\n"
            "           방금 본 영화에 대한 짧은 소감이나 산책길 분위기만 말하고, 상대가 먼저 묻거나 이야기할 수 있게 여지를 남긴다.\n"
        )
    return ""


def build_lead_rule(context: dict, episode: dict) -> str:
    """에피소드 내 턴(1~5)에 따라 캐릭터 역할을 정한다.
    - EP1·EP3: 1·3턴 주도(질문), 2·4턴 경청
    - EP2    : 사용자가 먼저 묻는다 → 1·3턴 답변(질문 없음), 2·4턴 주도(질문)
    - 모든 에피소드 5턴: 질문 없이 마무리"""
    total = int(context.get("conversation_count", 0) or 0)            # 지금까지 끝난 턴 수
    ep = int(context.get("current_episode", episode.get("episode_number", 1)) or 1)
    t = total - (ep - 1) * TURNS_IN_EPISODE + 1                         # 이번이 에피소드의 몇 번째 턴인지
    if t >= TURNS_IN_EPISODE:
        end = ("오늘 만남을 따뜻하게 마무리하고 다음 만남을 기대하는 말로 끝낸다."
               if ep < 3 else "지금까지의 만남에 대한 마음을 조심스럽게 표현하며 끝낸다.")
        return ("[마무리 - 이번이 이 에피소드의 마지막(5번째) 답변]\n"
                f"사용자의 말에 반응한 뒤 {end}\n"
                "질문을 절대 하지 않는다. 물음표(?)로 끝나는 문장을 쓰지 않는다.")
    asked = " ".join(str(h.get("character_message", "")) for h in context.get("conversation_history", []))
    topics = LEAD_TOPICS.get(ep, LEAD_TOPICS[1])
    topic = next((tp for tp, kws in topics if not any(k in asked for k in kws)), topics[t % len(topics)][0])
    lead = (t % 2 == 1) if ep != 2 else (t % 2 == 0)
    if lead:
        return (
            "[대화 주도 - 이번 답변은 네가 대화를 이끄는 차례]\n"
            "1) 사용자의 말에 한 문장으로 짧게 반응한다. 2) 자신의 이야기를 한 가지 덧붙인다. "
            f"3) 마지막 문장은 반드시 사용자에게 '{topic}'에 대해 묻는 자연스러운 질문으로 끝낸다.\n"
            "질문은 하나만, 캐릭터의 말투를 지키며 취조하듯 묻지 않는다."
        )
    if ep == 2:
        return (
            "[답변 - EP2는 사용자가 먼저 묻는 에피소드]\n"
            "사용자의 질문이나 이야기에 성실하고 구체적으로 답한다. 자신의 경험이나 생각을 한 가지 덧붙인다. "
            "되묻는 질문은 하지 않는다."
        )
    return (
        "[대화 경청 - 이번 답변은 사용자의 이야기를 받아 주는 차례]\n"
        "사용자의 말에 공감하고 구체적으로 반응한다. 새로운 질문은 하지 않거나, 꼭 필요하면 짧은 맞장구 수준으로만 한다."
    )


def build_language_rule(persona: dict) -> str:
    """사용자가 English를 고르면 캐릭터 대사(reply)를 영어로만 생성. 기본(ko)은 규칙 추가 없음"""
    if str(persona.get("language", "ko")).lower() != "en":
        return ""
    return (
        "\n\n[LANGUAGE RULE - HIGHEST PRIORITY]\n"
        "The user chose ENGLISH. Write the \"reply\" value ONLY in natural, conversational English.\n"
        "Never use Korean (Hangul) characters in the reply. If you mention your Korean name, romanize it "
        "(e.g., Seo-jun, Seo-yeon, Ha-jun, Ha-rin).\n"
        "Keep the character's personality and speaking style, adapted naturally to English. "
        "All other rules above still apply; only the language of the reply changes. Keep the JSON keys unchanged.\n"
    )


def _is_en(persona: dict) -> bool:
    return str((persona or {}).get("language", "ko")).lower() == "en"


def apply_language(system_content: str, persona: dict) -> str:
    """English 선택 시: 공통 규칙의 '한국어로 작성' 지시를 영어로 바꿔 충돌을 없앤다(분석 근거 reason은 그대로 한국어)"""
    if not _is_en(persona):
        return system_content
    for ko in ("자연스러운 한국어로", "한국어로"):
        system_content = system_content.replace(ko, "자연스러운 영어(English)로")
    return system_content


def language_prefix(persona: dict) -> str:
    return ("[Reply language: ENGLISH ONLY. The \"reply\" must be written in English with no Korean characters.]\n"
            if _is_en(persona) else "")
