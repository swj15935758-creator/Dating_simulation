import hashlib
import streamlit as st
from css.ui00_design import T, asset
from session import S
from ui_actions import act, call, gamepath


def bgm(key):
    p = asset(T['bgm'].get(str(key)))
    if p and p.is_file():
        st.audio(str(p))


def npc_audio(g, current=None):
    if current:
        row = current[-1]
        target = {'turn_number': row['turn_number']}
        text = row['ai_response']
    else:
        target = {'opening_episode': g['current_episode']}
        text = g.get('opening_dialogue')
    if not text:
        return
    identity = (str(g['game_id']), tuple(target.items()), hashlib.sha256(text.encode()).hexdigest())
    if S.get('npc_audio_id') != identity:
        S.npc_audio_id = identity
        S.npc_audio = {'attempted': False, 'audio': None, 'autoplay': False}
    state = S.npc_audio
    enabled = st.checkbox('NPC 음성 자동 재생', key='npc_audio_enabled', value=True)
    retry = False
    if state['attempted'] and not state['audio']:
        retry = st.button('NPC 음성 다시 생성')
    if (enabled and not state['attempted']) or retry:
        state['attempted'] = True
        ok, audio = act(lambda: call('POST', gamepath(g)+'/tts', payload=target, audio=True))
        if ok:
            state['audio'] = audio
            state['autoplay'] = enabled
        else:
            st.caption('음성 생성에 실패했습니다. 텍스트로 계속 진행할 수 있습니다.')
    if state['audio']:
        st.audio(state['audio'], format='audio/mpeg', autoplay=bool(enabled and state['autoplay']))
        state['autoplay'] = False
