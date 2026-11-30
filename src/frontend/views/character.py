import streamlit as st
from uuid import uuid4
from session import S, go, apply
from ui_actions import act, call
from css.design import T, asset
from components.scene import media, profile
from components.header import header

def render_characters():
    with st.container(key="character_title"):
        header('캐릭터 선택')
    if st.button('플레이 이력'): S.history={'return':'characters'}; go('history')
    ok,chars=act(lambda:call('GET','/characters'))
    if not ok: st.stop()
    combos={(c['personality_type'],c['sex']):c for c in chars}
    if len(chars)!=4 or set(combos)!={(t,s) for t in ('A','B') for s in ('male','female')}: st.error('캐릭터 목록을 확인해 주세요.'); st.stop()
    with st.container(key="character_filters"):
        sex=st.radio('성별',['male','female'],format_func=lambda x:'남성' if x=='male' else '여성',horizontal=True)
        typ=st.radio('성격 유형',['A','B'],format_func=lambda x:'안정형' if x=='A' else '즉흥형',horizontal=True)
    with st.container(key="character_cards"):
        for t,col in zip(('A','B'),st.columns(T['layout']['character_cards'])):
            c=combos[t,sex]
            with col, st.container(key=f"character_card_{t}"):
                st.subheader(c['name']); media(profile(t+'_'+sex.upper())); st.caption('안정형' if t=='A' else '즉흥형')
                intro=asset(T.get('introductions',{}).get(t+'_'+sex.upper()))
                if intro and intro.is_file(): st.write(intro.read_text(encoding='utf-8'))
    selected=combos[typ,sex]
    with st.container(key="character_actions"):
        language=st.radio('음성 인식 언어',['ko','en'],horizontal=True)
        if S.game and S.game['status']=='playing':
            if st.button('현재 게임으로 복귀'): apply(S.game)
        elif st.button('게임 시작',type='primary',use_container_width=True):
            pending=S.get('start_request')
            if pending and pending['character_id']!=selected['character_id']: st.error('이전 시작 요청을 같은 캐릭터로 재시도해 주세요.'); st.stop()
            if not pending: pending={'game_id':str(uuid4()),'character_id':selected['character_id'],'language':language}; S.start_request=pending
            ok,g=act(lambda:call('POST','/games',payload=pending,key=pending['game_id']))
            if ok: S.character=selected; S.pop('start_request',None); apply(g)

