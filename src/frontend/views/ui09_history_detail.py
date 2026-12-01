import streamlit as st
from session import S, go
from ui_actions import act, call, gamepath
from components.common_header import header
from components.common_score import scores
from components.common_history_card import show_user_type
from components.common_dialogue import records

def render_history_detail():
    with st.container(key="detail_title"):
        header('대화 상세 기록')
    if st.button('이력 목록으로'): go('history')
    game_id=S.history.get('selected_game_id')
    if game_id is None: go('history')
    path=gamepath({'game_id':game_id})
    refresh = st.button('상세 기록 새로고침')
    if S.history.get('detail_id') != game_id or 'detail_game' not in S.history or refresh:
        ok,detail=act(lambda:call('GET',path))
        if not ok: return
        S.history['detail_id']=game_id; S.history['detail_game']=detail
    detail=S.history['detail_game']
    with st.container(key="detail_summary"):
        st.subheader(detail['character_name'])
        scores(detail)
        if detail['status']=='completed': st.write(detail['ending_type'])
        show_user_type(detail)
        if detail['status']=='completed' and not detail.get('user_type'):
            if st.button('분석 재시도',key='retry_analysis_'+str(game_id)):
                ok_retry,updated=act(lambda:call('POST',path+'/analysis',key=f'{game_id}:analysis'))
                if ok_retry:
                    S.history['detail_game']=updated
                    S.history.pop('list', None)
                    if S.game and str(S.game['game_id']) == str(game_id): S.game=updated
                    st.rerun()
                else: st.warning('분석 결과를 생성하지 못했습니다. 기존 점수와 엔딩은 유지됩니다.')
    with st.container(key="detail_records"):
        rows=detail.get('turns', [])
        S.history['detail']=rows
        records(rows)
