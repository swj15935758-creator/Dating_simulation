import streamlit as st
from session import S, go

def history_nav(active):
    labels = ('캐릭터 선택', 'My ♥ diary', 'AI 대화 분석') if S.get('language') != 'en' else ('Character Selection', 'My ♥ diary', 'AI Conversation Analysis')
    for col, page, label in zip(st.columns(3), ('characters', 'history', 'history_analysis'), labels):
        with col:
            if st.button(label, key=f'nav_{active}_{page}', type='primary' if page == active else 'secondary', use_container_width=True, disabled=page == active):
                if page == 'history':
                    S.history = {'return': 'characters'}
                if page == 'history_analysis':
                    S.history.pop('analysis_character_id', None)
                go(page)
