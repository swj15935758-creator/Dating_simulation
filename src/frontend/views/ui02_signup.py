import re
import streamlit as st
from session import S, go
from ui_actions import act, call
from css.ui00_design import asset
from components.common_header import header


def render_signup():
    with st.container(key='signup_title'):
        header('회원가입')

    privacy_doc = asset('assets/ui02_terms/privacy.txt')
    terms_doc = asset('assets/ui02_terms/service.txt')
    privacy_text = privacy_doc.read_text(encoding='utf-8').strip() if privacy_doc.is_file() else ''
    terms_text = terms_doc.read_text(encoding='utf-8').strip() if terms_doc.is_file() else ''
    ready = bool(privacy_text and terms_text)
    if not ready:
        st.warning('약관 문서가 준비되지 않아 회원가입을 진행할 수 없습니다.')

    with st.container(key='signup_inputs'):
        uid = st.text_input('아이디', key='signup_uid', placeholder='영문·숫자 4~20자')
        name = st.text_input('이름', key='signup_name')
        pw = st.text_input('비밀번호', type='password', key='signup_pw')
        age_text = st.text_input('나이', key='signup_age', placeholder='예: 27', max_chars=3)
        age = int(age_text) if re.fullmatch(r'[0-9]{1,3}', age_text) else None
        age_valid = age is not None and 1 <= age <= 100
        if age_text and not age_valid:
            st.caption('나이는 1~100 사이의 정수로 입력해 주세요.')

    with st.container(key='signup_terms_box'):
        with st.expander('개인정보 수집 및 이용 동의 전문'):
            st.markdown(privacy_text or '문서 미등록')
        privacy = st.checkbox('[필수] 개인정보 수집 및 이용 동의', key='signup_privacy', disabled=not ready)
        with st.expander('서비스 이용약관 전문'):
            st.markdown(terms_text or '문서 미등록')
        terms = st.checkbox('[필수] 서비스 이용약관 동의', key='signup_terms', disabled=not ready)

    valid = bool(re.fullmatch(r'[A-Za-z0-9]{4,20}', uid.strip()) and 1 <= len(name.strip()) <= 80 and 8 <= len(pw) <= 64 and pw.strip() and age_valid)
    if not valid:
        st.caption('아이디 영문·숫자 4~20자, 이름 1~80자, 비밀번호 8~64자, 나이 1~100세를 입력해 주세요.')

    with st.container(key='signup_buttons'):

        join_col, back_col = st.columns(
            [1, 1],
            gap='small'
        )

        with join_col:
            submit = st.button(
                '가입하기',
                type='primary',
                disabled=not (
                        ready and privacy and terms and valid
                ),
                use_container_width=True
            )

        with back_col:
            back = st.button(
                '돌아가기',
                use_container_width=True
            )
    if back:
        go('start')
    if submit and ready and privacy and terms and valid:
        ok, _ = act(lambda: call('POST', '/auth/signup', payload={'login_id': uid.strip(), 'name': name.strip(), 'password': pw, 'age': age, 'privacy_agreed': privacy, 'terms_agreed': terms}))
        if ok:
            S['notice'] = '회원가입이 완료되었습니다. 로그인해 주세요.'
            go('start')
