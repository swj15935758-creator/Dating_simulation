from ui_language import display_user_type, tr
import streamlit as st

def show_user_type(g):
    # GAME-109/110/117: user_feedback은 표시하지 않음
    if g['status']!='completed': st.caption(tr('미완료 게임 · 대화 유형 분석 미제공'))
    elif g.get('user_type'):
        st.markdown(tr('**나의 대화 유형**')); st.text(display_user_type(g))
        st.caption(tr('해당 게임에서 관찰된 대화 패턴이며 실제 성격 진단이 아닙니다.'))
    else: st.info(tr('대화 유형 분석 미생성 · 상세 화면에서 재시도할 수 있습니다.'))

