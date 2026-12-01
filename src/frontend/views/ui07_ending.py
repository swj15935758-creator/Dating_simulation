import streamlit as st
from uuid import uuid4
from session import S, go, apply, clear_play
from ui_actions import act, call, gamepath
from game_state import load_game
from css.ui00_design import T
from components.common_header import header
from components.common_score import scores
from components.common_scene import scene, portrait, media
from components.common_dialogue import dialog, records
from components.common_audio import bgm, npc_audio
from components.common_history_card import show_user_type


def render_ending():
    g,n,ckey=load_game('ending')
    with st.container(key="ending_result"):
        header(g['ending_type'])
        with st.container(key='ending_media'):
            media(T['endings'].get(g['ending_type']))
            media(portrait(ckey))
        with st.container(key='ending_scores'):
            scores(g)
            st.metric('최종 평균',(g['affection']+g['trust'])/2)
        bgm(g['ending_type'])
        if not g.get('user_type'):
            analysis_id = str(g['game_id'])
            first_attempt = S.get('analysis_attempt_id') != analysis_id
            retry = False if first_attempt else st.button('대화 유형 분석 다시 시도')
            if first_attempt or retry:
                S.analysis_attempt_id = analysis_id
                ok, updated = act(lambda: call('POST', gamepath(g)+'/analysis', key=f"{g['game_id']}:analysis"))
                if ok:
                    apply(updated)
                else:
                    st.caption('분석에 실패했습니다. 최종 점수와 엔딩은 이미 저장되었습니다.')
        show_user_type(g)
    with st.container(key="ending_buttons"):
        if st.button('플레이 이력'): S.history={'return':'ending'}; go('history')
        if st.button('캐릭터 선택',type='primary'): clear_play(); go('characters')
