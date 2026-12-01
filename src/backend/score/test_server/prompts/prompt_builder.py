
# ==========================================
# 프롬프트 조립 파일
# ==========================================
# GPT에게 전달할 메시지를 구성하는 파일
#
# 주요 기능
# 1. 에피소드 시작 시 캐릭터 첫 대사 생성
# 2. 사용자 메시지에 대한 캐릭터 답변 생성
# 3. 사용자와 캐릭터의 대화 분석
# ==========================================

import json

from backend.score.test_server.prompts.system_prompt import get_system_prompt
from backend.score.test_server.prompts.analysis_prompt import get_analysis_prompt
from backend.score.test_server.prompts.response_prompt import get_response_prompt


# ==========================================
# 공통 기능: Python 데이터를 JSON으로 변환
# ==========================================

def convert_to_json(data: dict) -> str:

    return json.dumps(
        data,
        ensure_ascii=False,
        indent=2
    )


# ==========================================
# 1. 에피소드 시작용 첫 대사 생성
# ==========================================

def build_opening_messages(
    persona: dict,
    context: dict,
    episode: dict
) -> list:

    # 첫 대사 생성에 필요한 정보 구성
    opening_input = {
        "persona": persona,
        "context": context,
        "episode": episode,
        "opening_dialogue_prompt": episode.get(
            "opening_dialogue_prompt",
            ""
        )
    }

    # 캐릭터 성격 유형 확인
    personality_type = persona["personality_type"]

    # 공통 규칙과 캐릭터별 말투 규칙 결합
    system_content = (
        get_system_prompt()
        + "\n\n"
        + get_response_prompt(personality_type)
        + "\n\n"
        + """
        [에피소드 시작 첫 대사 생성 규칙]

        1. 현재 에피소드의 상황에 맞춰 캐릭터가 먼저 말을 건다.
        2. 캐릭터의 성격과 말투를 반드시 반영한다.
        3. 사용자가 대화를 이어갈 수 있는 자연스러운 말을 한다.
        4. 지나치게 긴 독백은 피한다.
        5. 첫 대사는 실제 대화 5턴에 포함하지 않는다.
        6. 호감도와 신뢰도 분석이나 점수 계산을 하지 않는다.
        7. 캐릭터의 대사만 생성한다.

        반드시 다음 JSON 형식으로 반환한다.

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
            "content": system_content
        },
        {
            "role": "user",
            "content": (
                language_prefix(persona)
                + "다음 에피소드 정보를 참고하여 "
                "캐릭터의 첫 대사를 생성해.\n\n"
                + convert_to_json(opening_input)
            )
        }
    ]


# ==========================================
# 에피소드 마지막 턴 공통 마무리 규칙
# ==========================================

FINAL_TURN_RESPONSE_RULES = """
[에피소드 마지막 턴 전용 마무리 규칙]

1. 현재 에피소드의 마지막 대화이므로 자연스럽게 마무리한다.
2. 사용자의 마지막 발언에 직접적이고 자연스럽게 응답한다.
3. 사용자에게 새로운 질문을 하지 않는다.
4. 의문문을 사용하지 않으며 물음표(?)로 끝내지 않는다.
5. 새로운 화제나 사건을 꺼내 대화를 확장하지 않는다.
6. 이전 대화와 현재까지의 관계 변화를 반영한다.
7. 캐릭터의 성격과 현재 관계 분위기에 맞는 감정으로 마무리한다.
8. 사용자의 발언과 맥락에 맞게 자연스럽게 대화를 정리한다.
9. 작별 인사나 여운이 남는 짧은 표현은 가능하지만 장황한 독백은 피한다.
10. 다음 대화를 유도하는 표현을 사용하지 않는다.

반드시 캐릭터의 대사로 끝내며 질문 없이 마무리한다.
"""


# ==========================================
# 2. 사용자 메시지에 대한 캐릭터 답변 생성
# ==========================================

def build_response_messages(
    persona: dict,
    context: dict,
    episode: dict,
    user_message: str,
    is_final_turn: bool = False
) -> list:

    # 현재 대화에 필요한 정보 구성
    response_input = {
        "persona": persona,
        "context": context,
        "episode": episode,
        "user_message": user_message
    }

    # 캐릭터 성격 유형 확인
    personality_type = persona["personality_type"]

    # 공통 규칙과 캐릭터별 말투 규칙 결합
    system_content = (
        get_system_prompt()
        + "\n\n"
        + get_response_prompt(personality_type)
    )

    # 각 에피소드의 마지막 턴은 마무리 규칙 적용
    if is_final_turn:
        system_content += "\n\n" + FINAL_TURN_RESPONSE_RULES

    # [음성·미디어 추가] 대화 주도 50% 규칙 + 언어(ko/en) 규칙
    system_content += build_lead_rule(context, episode) + build_language_rule(persona)
    system_content = apply_language(system_content, persona)

    return [
        {
            "role": "system",
            "content": system_content
        },
        {
            "role": "user",
            "content": (
                language_prefix(persona)
                + "다음 JSON 데이터를 참고하여 "
                "캐릭터의 자연스러운 답변을 생성해.\n\n"
                + convert_to_json(response_input)
            )
        }
    ]


# ==========================================
# 3. 사용자와 캐릭터의 대화 분석
# ==========================================

def build_analysis_messages(
    persona: dict,
    context: dict,
    user_message: str,
    character_message: str
) -> list:

    # 실제로 주고받은 대화 내용 구성
    analysis_input = {
        "persona": persona,
        "context": context,
        "conversation": {
            "user_message": user_message,
            "character_message": character_message
        }
    }

    # 공통 규칙과 대화 분석 규칙 결합
    system_content = (
        get_system_prompt()
        + "\n\n"
        + get_analysis_prompt()
    )

    return [
        {
            "role": "system",
            "content": system_content
        },
        {
            "role": "user",
            "content": (
                "다음 JSON 데이터를 분석하고 "
                "지정된 분석 JSON 형식으로 반환해.\n\n"
                + convert_to_json(analysis_input)
            )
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
