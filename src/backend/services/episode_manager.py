from backend.services.game_manager import get_current_episode


# ==========================================
# 1. 고정 오프닝 대사 생성
# ==========================================

def build_fixed_opening(state: dict, episode: dict) -> str:
    """episodes.py의 고정 대사에 캐릭터 이름과 사용자 호칭을 적용한다."""
    language = state.get("language") or "ko"
    template = episode["fixed_opening"][language]
    character_name = state["persona"]["character_name"]
    user_name = (state.get("user_name") or "").strip()

    # EP1에서 이름이 없으면 호칭 없이 자연스럽게 질문한다.
    if not user_name:
        if language == "ko":
            template = template.replace("{user_name}씨는", "평소에는")
            template = template.replace("{user_name} 씨는", "평소에는")
        elif language == "en":
            template = template.replace(", {user_name}", "")

    # 한국어 호칭 '씨'는 이름과 띄어 쓴다.
    if language == "ko":
        template = template.replace("{user_name}씨", "{user_name} 씨")

    return template.format(
        character_name=character_name,
        user_name=user_name
    )


# ==========================================
# 2. 에피소드 시작 정보 생성
# ==========================================

def start_episode(state: dict, movie_info: dict = None) -> dict:
    """
    현재 에피소드의 장면 정보와 오프닝 대사를 준비한다.

    장면 설명은 episodes.py의 고정 문구를 사용한다.
    오프닝 대사는 episodes.py의 fixed_opening 문구를 사용한다.

    오프닝 대사는 실제 턴 수와 점수 계산에 포함하지 않는다.
    """

    # 게임 종료 여부 확인
    if state["is_finished"]:
        raise ValueError("이미 종료된 게임입니다.")

    # 현재 에피소드 정보 가져오기
    episode = get_current_episode(state)

    # EP2 영화 정보 반영
    if state["current_episode"] == 2:
        if movie_info:
            episode["movie"] = {
                "title": movie_info.get("title", ""),
                "genre": movie_info.get("genre", ""),
                "summary": movie_info.get("summary", "")
            }

    # 오프닝 대사 중복 생성 방지용 저장 공간
    opening_cache = state.setdefault("episode_openings", {})

    episode_number = state["current_episode"]

    # 이미 생성한 오프닝 대사가 있으면 재사용
    if episode_number in opening_cache:
        opening_dialogue = opening_cache[episode_number]

    else:
        # GPT를 호출하지 않고 고정 첫 대사 생성
        opening_dialogue = build_fixed_opening(state, episode)

        # 오프닝 대사 유효성 검사
        if not isinstance(opening_dialogue, str) or not opening_dialogue.strip():
            raise ValueError("고정 오프닝 대사가 비어 있거나 올바르지 않습니다.")

        # 생성한 오프닝 대사는 별도 캐시에만 저장한다.
        # conversation_history / episode_history / 턴 수 / 점수에는 추가하지 않는다.
        opening_cache[episode_number] = opening_dialogue

    # UI에 전달할 에피소드 시작 정보
    return {
        "episode_number": episode["episode_id"],
        "episode_name": episode["episode_name"],
        "location": episode["location"],
        "time": episode["time"],
        "scene_image_prompt": episode["scene_image_prompt"],
        "scene_description": episode["scene_description"],
        "opening_dialogue": opening_dialogue,
        "movie": episode.get("movie")
    }


# ==========================================
# 3. 에피소드 시작 가능 여부 확인
# ==========================================

def can_start_episode(state: dict) -> bool:
    """
    현재 게임 상태에서 에피소드를 시작할 수 있는지 확인한다.
    """

    # 게임이 종료되었다면 시작 불가
    if state["is_finished"]:
        return False

    # 첫 에피소드 또는 다음 에피소드로 이동한 직후
    return state["current_turn"] == 0
