
import streamlit as st
from session import S, go
from ui_actions import act, call
from css.ui00_design import T, asset


def render_start():
    # 1. 로고
    with st.container(key='start_logo'):
        logo = asset(T.get('logo') or 'assets/logo.png')

        if logo and logo.is_file():
            st.image(str(logo))
        else:
            st.markdown(
                '<div class="start-logo-text">HEARTLINE</div>',
                unsafe_allow_html=True
            )

    # 2. ID / PW / 로그인
    with st.container(key='start_login_box'):

        if S.get('notice'):
            st.success(S.pop('notice'))

        with st.form(
            'start_login_form',
            clear_on_submit=False,
            border=False
        ):
            uid = st.text_input(
                'ID',
                placeholder='아이디를 입력하세요.',
                label_visibility='collapsed',
                key='start_user_id'
            )

            pw = st.text_input(
                'PW',
                placeholder='비밀번호를 입력하세요.',
                type='password',
                label_visibility='collapsed',
                key='start_password'
            )

            submit = st.form_submit_button(
                '로그인',
                type='primary',
                use_container_width=True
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

                    # 게임 설명서 화면으로 이동
                    go('game_guide')

    # 3. 회원가입 텍스트 링크
    with st.container(key="start_signup_link"):

        st.markdown(
            '<p class="signup-caption">계정이 없으신가요?</p>',
            unsafe_allow_html=True
        )

        if st.button(
            "회원가입",
            key="go_signup_text",
            type="tertiary"
        ):
            go("signup")
