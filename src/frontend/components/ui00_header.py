import streamlit as st
from css.ui00_design import T
from session import S, logout
from ui_actions import act, call

def header(title): st.title(title)


def account_header():
    if S.user:
        a,b=st.columns(T['layout']['account_header']); a.caption(S.user['name']+'님')
        if b.button('로그아웃'):
            ok,_=act(lambda:call('POST','/auth/logout'))
            if ok: logout()
