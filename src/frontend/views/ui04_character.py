
import html
import streamlit as st
from uuid import uuid4

from session import S, go, apply
from ui_actions import act, call
from css.ui00_design import T, asset, uri
from components.ui00_header import header
from components.ui10_history_nav import history_nav
from components.ui06_scene import profile


# ==========================================
# 0. 언어별 UI 문구
# ==========================================

UI_TEXT = {
    "ko": {
        "title": "캐릭터 선택",
        "history": "플레이 이력",
        "language": "대화 언어",
        "gender": "성별",
        "male": "남성",
        "female": "여성",
        "start": "이 캐릭터로 시작",
        "profile": "캐릭터 프로필",
        "image_empty": "이미지 준비 영역",
        "description_empty": "캐릭터 소개 문구 준비 영역",
        "character_error": "캐릭터 데이터가 올바르지 않습니다.",
        "pending_error": "이전 시작 요청을 같은 캐릭터로 다시 시도해 주세요.",
    },
    "en": {
        "title": "Character Selection",
        "history": "Play History",
        "language": "Language",
        "gender": "Gender",
        "male": "Male",
        "female": "Female",
        "start": "Start with this character",
        "profile": "Character Profile",
        "image_empty": "Profile image unavailable",
        "description_empty": "Character introduction unavailable",
        "character_error": "Invalid character data.",
        "pending_error": "Please retry the previous request with the same character.",
    },
}


# ==========================================
# 1. 캐릭터 선택 화면
# ==========================================

def render_characters():

    language = S.get("language", "ko")
    labels = UI_TEXT.get(language, UI_TEXT["ko"])

    # 페이지 제목
    with st.container(key="character_title"):
        header(labels["title"])

    # 상단 메뉴
    history_nav("characters")
    with st.container(key="character_language_row"):

        language = st.radio(
            labels["language"],
            ["ko", "en"],
            format_func=lambda x: "한국어" if x == "ko" else "English",
            horizontal=True,
            index=0 if S.language == "ko" else 1,
            key="character_language",
            disabled=bool(
                S.get("start_request")
                or (S.game and S.game.get("status") == "playing")
            )
        )

        # 게임 진행 중에는 언어 변경 제한
        if not S.get("start_request") and not (
            S.game and S.game.get("status") == "playing"
        ):
            if S.language != language:
                S.language = language
                S.pop("character_gender_ko", None)
                S.pop("character_gender_en", None)
                st.rerun()

    # 현재 선택 언어
    labels = UI_TEXT.get(S.language, UI_TEXT["ko"])

    # 캐릭터 정보 조회
    ok, chars = act(
        lambda: call("GET", "/characters")
    )

    if not ok:
        st.stop()

    combos = {
        (c["personality_type"], c["sex"]): c
        for c in chars
    }

    # 성별 선택
    with st.container(key="character_filters"):

        selected_gender = S.get("selected_gender", S.get("character_gender", "male"))
        sex = st.radio(
            labels["gender"],
            ["male", "female"],
            format_func=lambda x: labels[x],
            horizontal=True,
            index=1 if selected_gender == "female" else 0,
            key=f"character_gender_{S.language}"
        )
        S.selected_gender = sex

    # 성별에 해당하는 캐릭터 조회
    type_a = combos.get(("A", sex))
    type_b = combos.get(("B", sex))

    if not type_a or not type_b:
        st.error(labels["character_error"])
        st.stop()

    # 캐릭터 카드 배치
    with st.container(key="character_cards"):

        col1, col2 = st.columns([1, 1], gap="medium")

        with col1:
            render_character_card(type_a, S.language)

        with col2:
            render_character_card(type_b, S.language)


# ==========================================
# 2. 캐릭터 프로필 카드
# ==========================================

def render_character_card(character, language):

    labels = UI_TEXT.get(language, UI_TEXT["ko"])

    personality_type = character["personality_type"]
    sex = character["sex"]

    character_key = f"{personality_type}_{sex.upper()}"

    # --------------------------------------
    # 언어별 캐릭터 이름
    # --------------------------------------

    english_names = {
        "A_FEMALE": "Han Seo-yun",
        "A_MALE": "Han Seo-jun",
        "B_FEMALE": "Yoon A-rin",
        "B_MALE": "Yoon Do-hyun",
    }

    if language == "en":
        display_name = (
            character.get("name_en")
            or english_names.get(character_key)
            or character["name"]
        )
    else:
        display_name = character["name"]

    # --------------------------------------
    # 성격 유형 제목 및 키워드
    # --------------------------------------

    title_map = {
        "A": "TYPE A · 안정형",
        "B": "TYPE B · 즉흥형"
    }

    subtitle_map = {
        "A": "신뢰 · 진정성 · 책임감",
        "B": "유머 · 자유 · 솔직함"
    }

    # 한국어 소개 텍스트 파일 경로
    intro_path = asset(
        T.get("introductions", {}).get(character_key)
        or f"assets/ui06_introductions/{character_key}.txt"
    )

    # --------------------------------------
    # 영어 소개 문구 적용
    # --------------------------------------

    if language == "en":

        title_map = {
            "A": "TYPE A · Stable",
            "B": "TYPE B · Spontaneous"
        }

        subtitle_map = {
            "A": "Trust · Sincerity · Responsibility",
            "B": "Humor · Freedom · Honesty",
        }

        english_intro = asset(
            f"assets/ui06_introductions/{character_key}_en.txt"
        )

        intro_path = english_intro if english_intro and english_intro.is_file() else None

    # --------------------------------------
    # 캐릭터 소개 내용 불러오기
    # --------------------------------------

    if intro_path and intro_path.is_file():

        intro_text = intro_path.read_text(
            encoding="utf-8"
        )

    else:

        intro_text = (
            (character.get("description") if language == "ko" else character.get("description_en"))
            or labels["description_empty"]
        )

    # --------------------------------------
    # 캐릭터 MBTI
    # --------------------------------------

    mbti_map = {
        "A_MALE": "ISTJ",
        "A_FEMALE": "INFJ",
        "B_MALE": "ENTP",
        "B_FEMALE": "ENFP",
    }

    # --------------------------------------
    # TXT 내용 구분
    # --------------------------------------

    sections = {
        "description": [],
        "LIKE": [],
        "DISLIKE": [],
        "HEART TIP": []
    }

    section = "description"

    for line in intro_text.splitlines():

        line = line.strip()

        if line in ("LIKE", "DISLIKE", "HEART TIP"):
            section = line
        else:
            sections[section].append(line)

    sections = {
        key: "\n".join(lines).strip().splitlines()
        for key, lines in sections.items()
    }

    def section_text(key):

        # TXT 줄바꿈 및 문단 사이 빈 줄 유지
        return html.escape(
            "\n".join(sections[key]).strip()
        )

    # --------------------------------------
    # LIKE / DISLIKE 영역
    # --------------------------------------

    detail_html = ""

    if (
        sections["LIKE"]
        or sections["DISLIKE"]
        or sections["HEART TIP"]
    ):
        detail_html += '<div class="character-divider"></div>'

    subtitle_icons = {
        "LIKE": "❤️ ",
        "DISLIKE": "💔 "
    }

    for label in ("LIKE", "DISLIKE"):

        if sections[label]:

            detail_html += (
                '<div class="character-section">'
                f'<div class="character-section-title">'
                f'<span class="profile-subtitle-icon">'
                f'{subtitle_icons[label]}</span>'
                f'{label}</div>'
                f'<div class="character-section-text">'
                f'{section_text(label)}</div>'
                '</div>'
            )

    # --------------------------------------
    # HEART KEY 영역
    # --------------------------------------

    if sections["HEART TIP"]:

        tip_lines = section_text("HEART TIP").splitlines()

        tip_lines = [
            line.strip()
            for line in tip_lines
            if line.strip()
        ]

        tip_first = tip_lines[0] if tip_lines else ""
        tip_second = "\n".join(tip_lines[1:])

        detail_html += (
            '<div class="character-heart-tip">'
            '<div class="character-section-title">'
            '💘 HEART KEY</div>'
            f'<div class="character-tip-first">'
            f'{tip_first}</div>'
            f'<div class="character-tip-second">'
            f'{tip_second}</div>'
            '</div>'
        )

    # --------------------------------------
    # 프로필 이미지
    # --------------------------------------

    img_path = profile(character_key)

    img_uri = uri(img_path)

    # --------------------------------------
    # 캐릭터 카드 출력
    # --------------------------------------

    with st.container(
        key=f"character_card_{character_key}"
    ):

        if img_uri:

            image_html = (
                f'<img src="{img_uri}" '
                f'alt="{html.escape(labels["profile"])}">'
            )

        else:

            image_html = (
                f'<span>{html.escape(labels["image_empty"])}</span>'
            )

        # 프로필 이미지와 설명 출력
        st.html(
            f"""
            <div class="character-card-content">

                <div class="character-profile-mask">
                    {image_html}
                </div>

                <div class="character-info">

                    <div class="character-type-title">
                        {html.escape(title_map.get(personality_type, ""))}
                    </div>

                    <div class="character-subtitle">
                        {html.escape(subtitle_map.get(personality_type, ""))}
                    </div>

                    <div class="character-name-row">
                        <div class="character-name">
                            {html.escape(display_name)}
                        </div>

                        <span class="character-mbti">
                            {html.escape(mbti_map.get(character_key, ""))}
                        </span>
                    </div>

                    <div class="character-desc">
                        {section_text("description")}
                    </div>

                    {detail_html}

                </div>

            </div>
            """
        )

        # --------------------------------------
        # 캐릭터 선택 및 게임 시작 버튼
        # --------------------------------------

        if st.button(
            labels["start"],
            key=f"start_{character['character_id']}",
            type="primary",
            use_container_width=True
        ):

            start_game(character, language)


# ==========================================
# 3. 게임 시작
# ==========================================

def start_game(selected, language):

    labels = UI_TEXT.get(language, UI_TEXT["ko"])

    # 진행 중인 게임 확인
    if S.game and S.game.get("status") == "playing":

        apply(S.game)
        return

    # 이전 게임 시작 요청 확인
    pending = S.get("start_request")

    if (
        pending
        and pending["character_id"] != selected["character_id"]
    ):

        st.error(labels["pending_error"])

        st.stop()

    # 새로운 게임 시작 요청
    if not pending:

        pending = {
            "game_id": str(uuid4()),
            "character_id": selected["character_id"],
            "language": language if language in ("ko", "en") else "ko"
        }

        S.start_request = pending

    # 백엔드 게임 시작 API 호출
    ok, g = act(
        lambda: call(
            "POST",
            "/games",
            payload=pending,
            key=pending["game_id"]
        )
    )

    # 게임 시작 성공
    if ok:

        S.character = selected
        S.language = pending["language"]

        S.pop("start_request", None)

        apply(g)
