import streamlit as st
from session import S, go
from ui_actions import act, call
from components.ui00_header import header
from components.ui08_score import scores
from components.ui05_history_card import show_user_type

def render_history():
    with st.container(key="history_title"):
        header('플레이 이력')
    with st.container(key="history_list"):
        ok,games=act(lambda:call('GET','/games'))
        if ok:
            S.history['list']=games
            if not games: st.info('저장된 게임이 없습니다.')
            for g in sorted(games,key=lambda x:(x['started_at'],str(x['game_id'])),reverse=True):
                with st.container(border=True):
                    st.write(f"{g['character_name']} · {g['started_at']} · {g['status']} · {g['current_turn']}/15")
                    scores(g)
                    if g['status']=='completed': st.write(g['ending_type'])
                    show_user_type(g)
                    if st.button('상세 보기',key='history_'+str(g['game_id'])):
                        S.history['selected_game_id']=g['game_id']; go('history_detail')
    with st.container(key="history_back"):
        if st.button('돌아가기'): go(S.history.get('return','characters'))
