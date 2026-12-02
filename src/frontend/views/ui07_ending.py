import html
import streamlit as st

from session import S, go, clear_play
from game_state import load_game
from css.ui00_design import T, uri
from components.ui00_header import header
from components.ui08_score import scores
from components.ui07_audio import bgm


# 엔딩별 타이틀
ENDING_TITLES = {
    "연인 엔딩": "ENDING 01",
    "썸 엔딩": "ENDING 02",
    "친구 엔딩": "ENDING 03",
    "남남 엔딩": "ENDING 04"
}


# 엔딩별 관계명
ENDING_LABELS = {
    "연인 엔딩": "연인",
    "썸 엔딩": "썸",
    "친구 엔딩": "친구",
    "남남 엔딩": "남남"
}


# 엔딩별 설명
ENDING_SUBTITLES = {
    "연인 엔딩": "서로를 향한 마음은, 마침내 사랑이 되었습니다.",
    "썸 엔딩": "아직 이름 붙이지 못한 설렘, 두 사람의 이야기는 계속됩니다.",
    "친구 엔딩": "사랑은 아니었지만, 서로에게 소중한 인연으로 남았습니다.",
    "남남 엔딩": "같은 순간을 함께했지만, 서로 다른 내일을 향해 걸어갑니다."
}


def render_ending():

    g, n, ckey = load_game("ending")

    ending_type = g["ending_type"]

    ending_title = ENDING_TITLES.get(
        ending_type, ending_type
    )

    ending_subtitle = ENDING_SUBTITLES.get(
        ending_type, ""
    )
    ending_label = ENDING_LABELS.get(
        ending_type, ""
    )
    with st.container(key="ending_result"):

        # 엔딩 타이틀
        with st.container(key="ending_title"):
            header(ending_title)

        # 엔딩 푸티지
        with st.container(key="ending_media"):

            ending_path = T["endings"].get(ending_type)
            ending_uri = uri(ending_path) if ending_path else None

            if ending_uri:

                st.html(f"""
                    <div class="ending-hero">
                        <img src="{ending_uri}" alt="엔딩 이미지">
                    </div>
                """)

            else:
                st.warning("엔딩 이미지가 준비되지 않았습니다.")

        # 엔딩 관계명 및 서브타이틀
        with st.container(key="ending_subtitle"):

            st.html(f"""
                <div class="ending-description">

                    <div class="ending-label">
                        {html.escape(ending_label)}
                    </div>

                    <div class="ending-subtitle">
                        {html.escape(ending_subtitle)}
                    </div>

                </div>
            """)
        # 최종 점수
        with st.container(key="ending_scores"):

            scores(g)

            st.metric(
                "최종 평균",
                (g["affection"] + g["trust"]) / 2
            )

        # 엔딩 BGM
        bgm(ending_type)

    # 하단 버튼
    with st.container(key="ending_buttons"):

        history_col, character_col = st.columns(
            [1, 1],
            gap="small"
        )

        with history_col:

            if st.button(
                "플레이 이력",
                key="ending_history_btn",
                use_container_width=True
            ):
                S.history = {"return": "ending"}
                go("history")

        with character_col:

            if st.button(
                "캐릭터 선택",
                key="ending_character_btn",
                type="primary",
                use_container_width=True
            ):
                clear_play()
                go("characters")