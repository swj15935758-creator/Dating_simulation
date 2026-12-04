
import html
import streamlit as st
from uuid import uuid4

from session import S, go, apply
from ui_actions import act, call
from css.ui00_design import T, asset, uri
from components.ui00_header import header
from components.ui06_scene import profile


# ==========================================
# 1. 캐릭터 선택 화면
# ==========================================

def render_characters():

    # 페이지 제목
    with st.container(key="character_title"):
        header("캐릭터 선택")

    # 상단 메뉴
    top_left, top_right = st.columns([1, 1])

    with top_left:
        if st.button("플레이 이력", key="history_btn"):
            S.history = {"return": "characters"}
            go("history")

    with top_right:
        language = st.radio(
            "대화 언어",
            ["ko", "en"],
            format_func=lambda x: "한국어" if x == "ko" else "영어",
            horizontal=True,
            index=0 if S.language == "ko" else 1,
            key="character_language",
            disabled=bool(S.get("start_request") or (S.game and S.game.get("status") == "playing"))
        )
        if not S.get("start_request") and not (S.game and S.game.get("status") == "playing"):
            S.language = language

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

        sex = st.radio(
            "성별",
            ["male", "female"],
            format_func=lambda x: "남성" if x == "male" else "여성",
            horizontal=True,
            key="character_gender"
        )

    # 성별에 해당하는 캐릭터 조회
    type_a = combos.get(("A", sex))
    type_b = combos.get(("B", sex))

    if not type_a or not type_b:
        st.error("캐릭터 데이터가 올바르지 않습니다.")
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

    personality_type = character["personality_type"]
    sex = character["sex"]

    character_key = f"{personality_type}_{sex.upper()}"

    # 성격 유형 제목
    title_map = {
        "A": "TYPE A · 안정형",
        "B": "TYPE B · 즉흥형"
    }

    # 성격 유형 키워드
    subtitle_map = {
        "A": "신뢰 · 진정성 · 책임감",
        "B": "유머 · 자유 · 솔직함"
    }

    # 캐릭터 소개 텍스트 파일 경로
    intro_path = asset(
        T.get("introductions", {}).get(character_key)
        or f"assets/ui06_introductions/{character_key}.txt"
    )

    # 캐릭터 소개 내용 불러오기
    if intro_path and intro_path.is_file():

        intro_text = intro_path.read_text(
            encoding="utf-8"
        )

    else:

        intro_text = character.get("description") or "캐릭터 소개 문구 준비 영역"

    # 소개 TXT: 첫 문단은 성격, 나머지는 LIKE / DISLIKE / HEART TIP
    mbti_map = {"A_MALE": "ISTJ", "A_FEMALE": "INFJ",
                "B_MALE": "ENTP", "B_FEMALE": "ENFP"}
    sections = {"description": [], "LIKE": [], "DISLIKE": [], "HEART TIP": []}
    section = "description"
    for line in intro_text.splitlines():
        line = line.strip()
        if line in ("LIKE", "DISLIKE", "HEART TIP"):
            section = line
        else:
            sections[section].append(line)

    sections = {key: "\n".join(lines).strip().splitlines()
                for key, lines in sections.items()}

    def section_text(key):
        # TXT의 줄바꿈 및 문단 사이 빈 줄 유지
        return html.escape("\n".join(sections[key]).strip())

    detail_html = ""
    if sections["LIKE"] or sections["DISLIKE"] or sections["HEART TIP"]:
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
                f'<span class="profile-subtitle-icon">{subtitle_icons[label]}</span>'
                f'{label}</div>'
                f'<div class="character-section-text">{section_text(label)}</div></div>'
            )
    if sections["HEART TIP"]:
        tip_lines = section_text("HEART TIP").splitlines()
        tip_lines = [line.strip() for line in tip_lines if line.strip()]

        tip_first = tip_lines[0] if tip_lines else ""
        tip_second = "\n".join(tip_lines[1:])

        detail_html += (
            '<div class="character-heart-tip">'
            '<div class="character-section-title">'
            '💘 HEART TIP</div>'
            f'<div class="character-tip-first">{tip_first}</div>'
            f'<div class="character-tip-second">{tip_second}</div>'
            '</div>'
        )

    # 프로필 이미지 경로
    img_path = profile(character_key)

    # 이미지를 HTML에서 사용할 수 있도록 변환
    img_uri = uri(img_path)

    # 캐릭터 카드
    with st.container(
        key=f"character_card_{character_key}"
    ):

        # 이미지와 설명을 가로로 배치
        if img_uri:

            image_html = (
                f'<img src="{img_uri}" alt="캐릭터 프로필">'
            )

        else:

            image_html = "<span>이미지 준비 영역</span>"

        # 프로필 이미지와 설명을 하나의 HTML로 출력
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
                        <div class="character-name">{html.escape(character["name"])}</div>
                        <span class="character-mbti">{html.escape(mbti_map.get(character_key, ""))}</span>
                    </div>

                    <div class="character-desc">{section_text("description")}</div>
                    {detail_html}

                </div>

            </div>
            """
        )

        # 캐릭터 선택 및 게임 시작 버튼
        if st.button(
            "이 캐릭터로 시작",
            key=f"start_{character['character_id']}",
            type="primary",
            use_container_width=True
        ):

            start_game(character, language)


# ==========================================
# 3. 게임 시작
# ==========================================

def start_game(selected, language):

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

        st.error(
            "이전 시작 요청을 같은 캐릭터로 다시 시도해 주세요."
        )

        st.stop()

    # 새로운 게임 시작 요청
    if not pending:

        pending = {
            "game_id": str(uuid4()),
            "character_id": selected["character_id"],
            "language": S.language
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
