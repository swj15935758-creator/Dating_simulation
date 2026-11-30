import streamlit as st
from session import S, go
from ui_actions import act, call, gamepath
from components.ui00_header import header
from components.ui08_score import scores
from components.ui05_history_card import show_user_type
from components.ui07_dialogue import records

def render_history_detail():
    with st.container(key="detail_title"):
        header('대화 상세 기록')
    if st.button('이력 목록으로'): go('history')
    game_id=S.history.get('selected_game_id')
    if game_id is None: go('history')
    path=gamepath({'game_id':game_id})
    ok,detail=act(lambda:call('GET',path))
    if not ok: return
    with st.container(key="detail_summary"):
        st.subheader(detail['character_name'])
        scores(detail)
        if detail['status']=='completed': st.write(detail['ending_type'])
        show_user_type(detail)
        if detail['status']=='completed' and not detail.get('user_type'):
            if st.button('분석 재시도',key='retry_analysis_'+str(game_id)):
                ok_retry,_=act(lambda:call('POST',path+'/analysis',key=f'{game_id}:analysis'))
                if ok_retry: st.rerun()
                else: st.warning('분석 결과를 생성하지 못했습니다. 기존 점수와 엔딩은 유지됩니다.')
    with st.container(key="detail_records"):
        ok_rows,rows=act(lambda:call('GET',path+'/turns'))
        if ok_rows:
            S.history['detail']=rows
            records(rows)
