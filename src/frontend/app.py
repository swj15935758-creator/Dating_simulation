import streamlit as st
from session import initialize_session, prepare_page, go
from css.design import css
from components.header import account_header
from views.start import render_start
from views.signup import render_signup
from views.login import render_login
from views.character import render_characters
from views.history import render_history
from views.history_detail import render_history_detail
from views.game import render_game
from views.transition import render_transition
from views.ending import render_ending

st.set_page_config(page_title='HEARTLINE', page_icon='💘', layout='wide')
initialize_session()
page=prepare_page()
css(page)
PAGES={
    'start':render_start, 'signup':render_signup, 'login':render_login,
    'characters':render_characters, 'history':render_history,
    'history_detail':render_history_detail, 'play':render_game,
    'result':render_transition, 'ending':render_ending,
}
if page not in PAGES: go('start')
with st.container(key='account_header'):
    account_header()
PAGES[page]()
