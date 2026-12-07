from ui_language import tr, error_text
import streamlit as st
import ui_api as api
from session import S, logout
from urllib.parse import quote

def call(method,path,**kwargs):
    return api.request(method,path,token=S.token,**kwargs)


def act(fn):
    try:
        with st.spinner(tr('처리 중…')): return True,fn()
    except api.Unauthorized as e:
        if S.user: logout()
        st.error(error_text(str(e)))
    except api.APIError as e: st.error(error_text(str(e)))
    return False,None


def gamepath(g): return '/games/'+quote(str(g['game_id']),safe='')

