
import streamlit as st

from session import S, go
from ui_actions import act, call
from components.ui00_header import header


def render_login():
    with st.container(key="login_title"):
        header('로그인')

    if S.get('notice'):
        st.success(S.pop('notice'))

    with st.container(key="login_box"):
        with st.form('login', clear_on_submit=True):
            uid = st.text_input('아이디')
            pw = st.text_input('비밀번호', type='password')
            submit = st.form_submit_button(
                '로그인', type='primary'
            )

    if submit:
        if not uid.strip() or not pw:
            st.error('아이디와 비밀번호를 입력하세요.')
        else:
            ok, result = act(
                lambda: call(
                    'POST',
                    '/auth/login',
                    payload={
                        'login_id': uid.strip(),
                        'password': pw
                    }
                )
            )

            if ok:
                S.user = result['user']
                S.token = result['access_token']
                go('game_guide')

    with st.container(key="login_back"):
        if st.button('돌아가기'):
            go('start')
