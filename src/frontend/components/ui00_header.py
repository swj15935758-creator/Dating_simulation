from ui_language import tr
import streamlit as st
from session import S, logout
from ui_actions import act, call


def header(title):
    st.title(title)


def account_header():

    if S.user:

        # 사용자 이름 / 로그아웃 버튼 배치
        left, right = st.columns(
            [9, 1],
            vertical_alignment="center"
        )

        # 사용자 이름 왼쪽 정렬
        with left:
            st.caption(S.user["name"] + tr("님", ""))

        # 로그아웃 버튼 오른쪽 정렬
        with right:
            with st.container(key="header_logout"):

                if st.button(
                    tr('로그아웃'),
                    key="account_logout_btn"
                ):

                    ok, _ = act(
                        lambda: call("POST", "/auth/logout")
                    )

                    if ok:
                        logout()