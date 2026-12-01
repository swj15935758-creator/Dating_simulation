import streamlit as st
from uuid import uuid4
from session import S, go, apply, clear_play, boundary_key, confirm_boundary
from ui_actions import act, call, gamepath
from game_state import load_game
from css.ui00_design import T
from components.common_header import header
from components.common_score import scores
from components.common_scene import scene, portrait, media
from components.common_dialogue import dialog, records
from components.ui05_audio import conversation_audio_and_input
from components.common_audio import bgm, npc_audio


def render_game():
    g,n,ckey=load_game('play')
    with st.container(key="game_top"):
        header(f"EP{n} · {g['episode_name']}")
        with st.container(key='game_scores'):
            scores(g)
        with st.container(key='game_progress'):
            st.progress((g['current_turn']-(n-1)*5)/5)
    with st.container(key="game_scene"):
        scene(T['backgrounds'][str(n)],portrait(ckey),label=g['character_name']); st.caption(g['scene_description']); bgm(n)
    rows=g['turns']; current=[r for r in rows if (r['turn_number']-1)//5+1==n]
    reply=current[-1]['ai_response'] if current else g.get('opening_dialogue')
    if not isinstance(reply,str) or not reply.strip():
        st.warning('오프닝 대사를 생성하지 못했습니다. 대화 시작 전 다시 시도해 주세요.')
        if st.button('오프닝 재시도'):
            ok_open,opened=act(lambda:call('POST',gamepath(g)+'/opening',payload={'expected_episode':n},key=f"{g['game_id']}:opening:{n}"))
            if ok_open: apply(opened)
            else: S.refresh_game = True
        st.stop()
    with st.container(key="game_dialogue"):
        dialog(g['character_name'],reply)
        npc_audio(g, current)
    with st.container(key="game_records"):
        with st.expander('이전 대화'): records(rows)
    if st.button('플레이 이력'): S.history={'return':'play'}; go('history')
    if boundary_key(g):
        label = '최종 결과 확인' if g['status'] == 'completed' else 'EP 결과 확인'
        if st.button(label, type='primary', use_container_width=True):
            confirm_boundary(g)
        return
    with st.container(key="game_input"):
        text, pending = conversation_audio_and_input(g, current)
        if len(text.strip())>200: st.error('대화는 200자 이하로 입력해 주세요.')
        if st.button('재시도' if pending else '확인 / 전송',type='primary',disabled=not 1<=len(text.strip())<=200,use_container_width=True):
            if not pending: pending={'user_utterance':text.strip(),'expected_turn':g['current_turn']+1,'request_id':str(uuid4())}; S.turn['pending']=pending
            ok,new=act(lambda:call('POST',gamepath(g)+'/turns',payload=pending,key=pending['request_id']))
            if ok: apply(new)
            else: S.refresh_game = True
