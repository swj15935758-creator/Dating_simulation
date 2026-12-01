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


def render_transition():
    g,n,ckey=load_game('result')
    with st.container(key="transition_top"):
        header(f'EP{n} 완료'); scores(g)
    if g['turns']:
        dialog(g['character_name'], g['turns'][-1]['ai_response'])
        npc_audio(g, g['turns'])
    with st.container(key="transition_scene"):
        scene(T['backgrounds'][str(n+1)],label='다음 에피소드'); st.write(g['next_scene_description'])
    with st.container(key="transition_buttons"):
        if st.button('다음 EP 보기',type='primary'):
            key=f"{g['game_id']}:episode:{n}"
            ok,new=act(lambda:call('POST',gamepath(g)+'/advance',payload={'expected_episode':n},key=key))
            if ok: apply(new)
            else: S.refresh_game = True
