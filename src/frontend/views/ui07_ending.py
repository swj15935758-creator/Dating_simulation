from ui_language import tr
import html
import streamlit as st

from session import S, go, clear_play
from game_state import load_game
from ui_actions import act, call, gamepath
from css.ui00_design import T, uri
from components.ui00_header import header
from components.ui08_score import scores, score_card
from components.ui07_audio import bgm
from components.ui05_history_card import show_user_type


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


# ==========================================
# 엔딩 대화 유형 자동 분석
# ==========================================
def render_user_analysis(g):

    game_id = str(g['game_id'])

    # 게임별 자동 분석 시도 여부 관리
    attempts = S.setdefault(
        '_ending_analysis_attempts',
        {}
    )

    # 대화 유형 분석 API 요청
    def request_analysis():

        ok, _ = act(
            lambda: call(
                'POST',
                gamepath(g) + '/analysis',
                key=f'{game_id}:analysis'
            )
        )

        if not ok:
            return g

        # DB에 저장된 최신 분석 결과 조회
        ok_detail, detail = act(
            lambda: call(
                'GET',
                gamepath(g)
            )
        )

        if ok_detail:

            S.game = {
                **detail,
                'user_type': detail.get('user_type'),
                'user_feedback': None
            }

            return detail

        return g

    # 저장된 결과가 없으면 최초 1회 자동 분석
    if (
        not g.get('user_type')
        and not attempts.get(game_id)
    ):

        attempts[game_id] = True

        with st.spinner(
            tr('나의 대화 유형을 분석하고 있습니다...')
        ):

            g = request_analysis()

    # 분석 실패 시에만 재시도 버튼 표시
    if not g.get('user_type'):

        if st.button(
            tr('대화 유형 분석 재시도'),
            key=f'ending_analysis_retry_{game_id}',
            width='stretch'
        ):

            with st.spinner(
                tr('나의 대화 유형을 분석하고 있습니다...')
            ):

                g = request_analysis()

    # 기존 대화 유형 출력 컴포넌트 사용
    show_user_type(g)

    # 분석 실패 안내
    if not g.get('user_type'):

        st.warning(
            tr('대화 유형 분석 결과를 불러오지 못했습니다. 기존 점수와 엔딩은 유지됩니다.')
        )


# ==========================================
# 엔딩 화면
# ==========================================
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

    ending_subtitle = tr(ending_subtitle)
    ending_label = tr(ending_label)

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
                        <img src="{ending_uri}" alt="{tr('엔딩 이미지', 'Ending image')}">
                    </div>
                """)

            else:
                st.warning(tr('엔딩 이미지가 준비되지 않았습니다.'))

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

            score_card(
                tr('최종 평균'),
                (g["affection"] + g["trust"]) / 2
            )

        # 엔딩 BGM
        bgm(ending_type)

    # ==========================================
    # 나의 대화 유형 자동 분석 및 출력
    # ==========================================
    with st.container(key="ending_user_analysis"):

        render_user_analysis(g)

    # ==========================================
    # 하단 버튼
    # ==========================================
    with st.container(key="ending_buttons"):

        history_col, character_col = st.columns(
            [1, 1],
            gap="small"
        )

        with history_col:

            if st.button(
                tr('플레이 상세'),
                key="ending_history_btn",
                use_container_width=True
            ):

                S.history = {"selected_game_id": g["game_id"], "detail_return": "characters"}
                go("history_detail")

        with character_col:

            if st.button(
                tr('캐릭터 선택'),
                key="ending_character_btn",
                type="primary",
                use_container_width=True
            ):

                clear_play()
                go("characters")
