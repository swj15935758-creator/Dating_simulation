from ui_language import tr
import html
import streamlit as st

def dialog(name, reply):
    st.markdown(f'<div class="hl-dialog"><strong class="hl-dialog-name">{html.escape(name)}</strong><div class="hl-dialog-reply">{html.escape(reply)}</div></div>',unsafe_allow_html=True)


def records(rows):
    if not rows: st.info(tr('아직 대화 기록이 없습니다.'))
    for r in sorted(rows,key=lambda x:x['turn_number']):
        st.caption(f"EP{(r['turn_number']-1)//5+1} · TURN {r['turn_number']}")
        with st.chat_message('user'): st.write(r['user_utterance'])
        with st.chat_message('assistant'): st.write(r['ai_response'])
        if 'current_affection' in r and 'current_trust' in r: st.caption(f"{tr('호감도')} {r['current_affection']} · {tr('신뢰도')} {r['current_trust']}")

