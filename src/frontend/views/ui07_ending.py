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
        if g['turns']:
            dialog(g['character_name'], g['turns'][-1]['ai_response'])
            npc_audio(g, g['turns'])
        bgm(g['ending_type'])
    with st.container(key="ending_buttons"):
        if st.button('플레이 이력'): S.history={'return':'ending'}; go('history')
        if st.button('캐릭터 선택',type='primary'): clear_play(); go('characters')
