# ==========================================
# 에피소드 설정
# ==========================================
# HEARTLINE의 3개 에피소드 정보를 관리하는 파일
#
# 주요 기능
# 1. 에피소드별 장소와 시간 설정
# 2. 게임 화면에 표시할 장면 설명 관리
# 3. 에피소드별 고정 오프닝 문구 및 생성 지침 관리
# 4. 데이트 목표와 대화 방향, 질문 규칙 설정
# ==========================================


# ==========================================
# 전체 에피소드 설정
# ==========================================

EPISODES = {

    # ======================================
    # EP1. 상대방 알아가기
    # ======================================

    1: {
        "episode_id": 1,
        "episode_name": "상대방 알아가기",
        "date_goal": "상대방에 대해 조금씩 알아가 보세요.",

        "location": "새서울 종로 루프탑 카페",
        "time": "오후 3시",

        "scene_image_prompt": (
            "종로의 분위기 좋은 루프탑 카페, "
            "오후 3시의 따뜻한 햇살과 서울 도심 전망"
        ),
        "scene_description": (
            "오후 3시, 새서울 종로 루프탑 카페. "
            "오늘은 처음으로 상대방을 만나는 날이다. "
            "약속 장소에 도착하자 상대방이 먼저 와서 "
            "카페 자리에 앉아 있다. "
            "서로의 취향과 관심사를 알아가는 첫 데이트가 시작된다."
        ),

        # 향후 episode_manager.py에서 언어와 이름을 적용해 직접 출력한다.
        # 오프닝은 정식 턴과 점수, 질문 횟수에 포함하지 않는다.
        "fixed_opening": {
            "ko": (
                "안녕하세요. {character_name}입니다. "
                "날씨가 너무 좋네요. "
                "저는 쉬는 날 주로 영화를 보는데 "
                "{user_name}씨는 무엇을 하시나요?"
            ),
            "en": (
                "Hello, I'm {character_name}. "
                "I usually watch movies on my days off. "
                "What do you like to do, {user_name}?"
            )
        },

        # 기존 GPT 오프닝 생성 경로와의 호환을 위해 유지한다.
        "opening_dialogue_prompt": (
            "게임 언어에 해당하는 fixed_opening 문구를 사용한다. "
            "캐릭터 이름은 persona의 character_name을 사용한다. "
            "사용자 이름은 실제로 제공된 경우에만 사용하며, "
            "이름이 없다면 임의로 만들거나 자리 표시자를 출력하지 않는다. "
            "사용자 이름을 알 수 없다면 이름을 생략하고 질문한다. "
            "첫 만남이므로 이미 친밀한 관계인 것처럼 표현하지 않는다."
        ),

        # 정식 NPC 응답 1~5턴을 기준으로 계산한다.
        # 이 설정은 프롬프트 지침이며, 엄격한 검증은 후속 로직에서 담당한다.
        "question_rules": {
            "min_question_turns": 2,
            "max_question_turns": 4,
            "min_memory_question_turns": 0,
            "max_memory_question_turns": 0,
            "max_questions_per_turn": 1,
            "include_opening": False,
            "allow_final_turn_question": False
        },

        "conversation_direction": (
            "오늘의 데이트 목표는 상대방에 대해 조금씩 알아가는 것이다. "
            "첫 만남에서는 사용자가 캐릭터의 취향과 가치관을 "
            "알아갈 수 있도록 자연스럽게 대화를 유도한다. "
            "영화, 음식, 취미, 음악, 관심사를 주요 소재로 활용한다. "
            "캐릭터도 자신의 구체적인 취향을 자연스럽게 공개한다. "
            "이후 에피소드에서 활용할 수 있는 구체적인 정보 2~3개를 "
            "여러 턴에 걸쳐 제공하도록 노력한다. "
            "설정이나 실제 발언에 이미 존재하는 취향을 우선하고 "
            "앞서 공개한 취향과 모순되는 내용을 말하지 않는다. "
            "오프닝을 제외한 정식 5턴 중 2턴 이상에서 질문한다. "
            "예를 들어 자신의 음식 취향을 밝힌 뒤 상대방의 취향을 묻는다. "
            "사용자의 현재 발언에 먼저 반응하며 한 번에 질문은 하나만 한다. "
            "사용자가 주요 소재 중 다른 주제를 제시하면 그 흐름을 존중한다. "
            "그 외의 일상적인 질문에도 먼저 자연스럽게 답변하고, "
            "대화 흐름에 맞춰 서로의 취향과 관심사를 알아가는 주제로 연결한다. "
            "이미 이야기한 내용이나 답변한 질문을 불필요하게 반복하지 않는다. "
            "질문 횟수를 맞추기 위해 어색하게 주제를 전환하지 않는다. "
            "사용자의 의견에 무조건 동의하지 않고 자신의 생각을 표현한다. "
            "무례한 행동에는 캐릭터의 성격에 맞게 불쾌감이나 거리감을 표현한다. "
            "처음부터 지나치게 친밀하거나 강한 애정 표현은 피한다. "
            "위로, 격려, 조언보다는 자연스러운 일상 대화에 집중한다. "
            "마지막 5턴에는 새로운 질문 없이 현재 대화를 자연스럽게 마무리한다. "
            "반드시 좋은 분위기로 마무리할 필요는 없다."
        ),
        "previous_episode_context": ""
    },

    # ======================================
    # EP2. 기억하고 배려하기
    # ======================================

    2: {
        "episode_id": 2,
        "episode_name": "기억하고 배려하기",
        "date_goal": "상대방에 대해 기억하고 배려해 보세요.",

        "location": "청계천",
        "time": "오후 3시 영화관으로 이동 중",

        # 기존 episode_manager.py와의 호환을 위해 영화 정보 구조 유지
        "movie": {
            "title": "",
            "genre": "",
            "summary": ""
        },

        "scene_image_prompt": (
            "오후의 청계천 산책로, 흐르는 물과 도심 풍경, "
            "두 사람이 영화관으로 향하며 함께 걷는 데이트 분위기"
        ),
        "scene_description": (
            "오후 3시, 두 사람은 청계천을 따라 CGV 동대문 영화관으로 걸어간다. "
            "아직 영화관에 도착하지 않았으며 영화표도 예매하지 않았다. "
            "사용자는 영화관으로 가는 길에 함께 볼 영화와 장르를 정해 "
            "영화표를 예매하려고 한다. "
            "첫 만남에서 나눈 대화를 떠올리며 자연스럽게 이야기를 나눈다."
        ),

        "fixed_opening": {
            "ko": "오늘 무슨 영화를 보러갈까요?",
            "en": "What movie shall we watch today?"
        },
        "opening_dialogue_prompt": (
            "게임 언어에 해당하는 fixed_opening 문구를 그대로 사용한다. "
            "청계천을 걸으며 영화관으로 이동 중이고 아직 영화를 선택하거나 관람하지 않은 상황이다. "
            "영화 감상평이나 관람 후 경험을 만들어내지 않는다."
        ),

        "question_rules": {
            "min_question_turns": 3,
            "max_question_turns": 4,
            "min_memory_question_turns": 3,
            "max_memory_question_turns": 4,
            "max_questions_per_turn": 1,
            "include_opening": False,
            "allow_final_turn_question": False
        },

        "conversation_direction": (
            "오늘의 데이트 목표는 상대방에 대해 기억하고 배려하는 것이다. "
            "청계천을 따라 영화관으로 걸어가는 길에 사용자의 영화 선택을 중심으로 대화를 시작한다. "
            "현재 배경은 청계천이며 영화관 내부에 있거나 이미 영화를 관람한 것처럼 말하지 않는다. "
            "사용자가 고른 영화 장르와 EP1에서 공개된 캐릭터의 취향을 비교하고, "
            "취향을 기억하는지와 상대방의 선택을 배려하는지를 고려한다. "
            "영화 선택과 기억, 배려에 관한 분석은 기존 특징값과 점수 모델을 따른다. "
            "캐릭터는 직접 신뢰도 점수나 변화량을 산출하거나 공개하지 않는다. "
            "오프닝을 제외한 정식 5턴 중 3턴 이상에서 EP1의 실제 대화에 "
            "근거한 질문을 한다. 마지막 턴에는 질문하지 않으므로 1~4턴에 배치한다. "
            "사용자가 이전 대화에서 알게 된 정보를 활용할 수 있는 상황을 제공한다. "
            "영화 취향, 음식 취향, 관심사, 약속 등을 자연스러운 질문으로 활용한다. "
            "직접적인 기억력 테스트보다는 영화 선택이나 간식 선택처럼 "
            "현재 상황에서 상대방의 취향을 고려할 수 있는 질문을 우선한다. "
            "질문할 때 정답을 먼저 알려주지 않으며 한 번에 하나만 질문한다. "
            "사용자의 현재 발언에 먼저 반응하고 이미 답변한 질문을 반복하지 않는다. "
            "오프닝에서 영화 선택을 물었으므로 이미 선택했다면 다시 묻지 않는다. "
            "사용자가 이전 대화를 정확히 기억하고 배려하면 "
            "캐릭터의 성격과 현재 관계에 맞게 긍정적으로 반응한다. "
            "기억하지 못하거나 다른 취향을 선택하더라도 정답을 강요하지 않는다. "
            "취향이 다르다는 이유만으로 무례하거나 배려가 없다고 단정하지 않는다. "
            "이전 기록에 없는 취향이나 약속, 사건을 만들어내지 않는다. "
            "실제 기억할 정보가 부족하거나 갈등 등으로 질문하기 어려우면 "
            "질문 횟수보다 사실과 자연스러운 대화, 관계 상태를 우선한다. "
            "제공되지 않은 영화의 제목, 줄거리, 등장인물, 관람 경험을 만들지 않는다. "
            "호감도와 신뢰도가 낮다면 거리감과 경계심을 유지한다. "
            "이전 갈등이 해결되지 않았다면 현재 대화에도 반영한다. "
            "마지막 5턴에는 새로운 질문 없이 대화를 자연스럽게 마무리한다."
        ),
        "previous_episode_context": (
            "EP1의 실제 대화에서 누가 어떤 취향, 관심사, 가치관 또는 "
            "약속을 밝혔는지 구분하여 참고한다. "
            "사용자가 기억할 수 있도록 이전에 캐릭터가 실제로 공개한 정보를 활용한다. "
            "이전에 형성된 호감, 신뢰, 서운함, 실망, 불쾌감 등 "
            "현재까지 이어지는 관계와 감정을 고려한다. "
            "이전 대화 기록에 없는 사건이나 감정을 임의로 만들어내지 않는다."
        )
    },

    # ======================================
    # EP3. 진심과 관계 발전
    # ======================================

    3: {
        "episode_id": 3,
        "episode_name": "진심과 관계 발전",
        "date_goal": "상대방에게 진심을 표현하고 관계를 발전시켜 보세요.",

        "location": "종로 음식거리",
        "time": "저녁",

        "scene_image_prompt": (
            "저녁 시간의 종로 음식거리, 다양한 음식점과 포장마차, "
            "따뜻한 조명과 활기 있는 골목, 저녁 메뉴를 고르는 데이트 분위기"
        ),
        "scene_description": (
            "저녁이 되어 두 사람은 종로 음식거리에 도착한다. "
            "아직 식당이나 저녁 메뉴를 정하지 않았으며, "
            "골목을 걸으며 함께 먹을 음식을 고르려고 한다. "
            "이전 만남에서 나눈 이야기와 서로에 대한 생각을 자연스럽게 나눈다."
        ),

        "fixed_opening": {
            "ko": "저녁은 뭘로 먹을까요?",
            "en": "What shall we have for dinner?"
        },
        "opening_dialogue_prompt": (
            "게임 언어에 해당하는 fixed_opening 문구를 그대로 사용한다. "
            "아직 식당에 앉거나 음식을 주문하지 않은 상황이다. "
            "함께한 경험이나 감정을 임의로 만들어내지 않는다."
        ),

        "question_rules": {
            "min_question_turns": 0,
            "max_question_turns": 4,
            "min_memory_question_turns": 0,
            "max_memory_question_turns": 2,
            "max_questions_per_turn": 1,
            "include_opening": False,
            "allow_final_turn_question": False
        },

        "conversation_direction": (
            "오늘의 데이트 목표는 진심을 표현하고 관계를 발전시키는 것이다. "
            "저녁 메뉴를 고르는 현재 상황에 맞춰 대화를 시작한다. "
            "EP1과 EP2의 실제 대화와 경험을 근거로 관계를 발전시킨다. "
            "이전 만남에서 실제로 좋았던 경험이나 기억을 자연스럽게 언급한다. "
            "오프닝을 제외한 정식 5턴 중 이전 EP 대화에 근거한 질문은 "
            "최대 2턴까지만 한다. 단순한 기억 언급은 질문으로 세지 않는다. "
            "나머지 대화에서는 저녁 메뉴, 일상, 가치관, 감정과 현재 관계에 집중한다. "
            "사용자가 자신의 가치관과 감정을 솔직하게 표현하도록 자연스럽게 유도한다. "
            "이전 발언과 현재 발언의 일관성을 실제 기록을 통해 고려한다. "
            "상대방의 감정과 선택을 존중하며 서로 다른 의견을 강제로 맞추지 않는다. "
            "사용자의 현재 발언에 먼저 반응하고 한 번에 하나만 질문한다. "
            "이미 답변한 질문은 반복하지 않는다. "
            "현재 호감도와 신뢰도에 맞는 친밀감을 유지한다. "
            "호감이 높다면 설렘이나 관심을 캐릭터 성격에 맞게 표현할 수 있다. "
            "호감은 높지만 신뢰가 낮다면 조심스러운 태도를 유지한다. "
            "신뢰는 높지만 호감이 낮다면 편안하게 대화하되 "
            "이성적인 관심을 억지로 표현하지 않는다. "
            "관계가 좋지 않다면 실망, 거리감, 불편함을 표현한다. "
            "이전 갈등이 있다면 해결 여부와 사용자의 태도를 고려한다. "
            "사용자가 사과했다고 무조건 관계가 회복되지는 않는다. "
            "고백이나 관계 제안에는 현재 관계와 캐릭터의 성격에 맞게 반응한다. "
            "억지로 고백하거나 긍정적인 관계를 강요하지 않는다. "
            "마지막 5턴에는 새로운 질문이나 주제 없이 현재 대화를 자연스럽게 마무리한다. "
            "게임의 실제 엔딩은 별도로 제공된 종료 및 엔딩 규칙을 따른다."
        ),
        "previous_episode_context": (
            "EP1과 EP2에서 실제로 나눈 대화, 상대방의 취향, "
            "함께한 경험과 관계의 변화를 참고한다. "
            "호감과 신뢰뿐 아니라 서운함, 실망, 불쾌감, 갈등도 함께 고려한다. "
            "사용자의 사과와 이후 행동을 통해 관계가 회복되었는지 "
            "현재 대화 기록을 근거로 판단한다. "
            "이전 대화에서 확인되지 않은 약속이나 감정, 사건을 만들지 않는다. "
            "영화 선택에 관한 대화만 있었다면 관람 결과나 감상평을 지어내지 않는다."
        )
    }
}


# ==========================================
# 에피소드 정보 가져오기
# ==========================================

def get_episode(episode_number: int) -> dict:
    """
    에피소드 번호를 전달하면 해당 에피소드 정보를 반환한다.
    """

    episode = EPISODES.get(episode_number)

    # 존재하지 않는 에피소드 번호 확인
    if episode is None:
        raise ValueError(
            f"존재하지 않는 에피소드입니다: {episode_number}"
        )

    # 원본 설정이 직접 변경되지 않도록 복사해서 반환
    import copy

    return copy.deepcopy(episode)


# ==========================================
# 전체 에피소드 개수 반환
# ==========================================

def get_total_episodes() -> int:
    """
    전체 에피소드 개수를 반환한다.
    """

    return len(EPISODES)


# ==========================================
# 영어 UI용 에피소드 정보
# ==========================================

EPISODE_DISPLAY_EN = {
    1: {
        "episode_name": "Getting to Know Each Other",
        "date_goal": "Get to know your date little by little.",
        "scene_description": (
            "It is 3 p.m. at a rooftop café in Jongno, Seoul. "
            "Today is your first date. When you arrive, your date is already "
            "seated at the café. You begin getting to know each other's tastes and interests."
        )
    },
    2: {
        "episode_name": "Remembering and Being Considerate",
        "date_goal": "Remember what you learned about your date and be considerate.",
        "scene_description": (
            "It is 3 p.m. You are walking along Cheonggyecheon Stream toward CGV Dongdaemun. "
            "You have not arrived at the cinema or booked your tickets yet. "
            "On the way, you discuss which movie to watch and plan to book tickets, "
            "keeping in mind what you learned on your first date."
        )
    },
    3: {
        "episode_name": "Sincerity and Growing Closer",
        "date_goal": "Express your true feelings and develop your relationship.",
        "scene_description": (
            "In the evening, you arrive at a food street in Jongno. "
            "You have not chosen a restaurant or dinner yet. "
            "As you walk along the street and decide what to eat, "
            "you naturally talk about your earlier conversations and feelings."
        )
    }
}
