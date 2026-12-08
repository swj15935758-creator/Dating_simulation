
import streamlit as st

from session import initialize_session, prepare_page, go
from css.ui00_design import css
from components.ui00_header import account_header

from views.ui01_start import render_start
from views.ui02_signup import render_signup
from views.ui03_login import render_login
from views.ui03_1_game_guide import render as render_game_guide
from views.ui04_character import render_characters
from views.ui08_history import render_history
from views.ui10_history_analysis import render_history_analysis
from views.ui09_history_detail import render_history_detail
from views.ui05_game import render_game
from views.ui06_transition import render_transition
from views.ui07_ending import render_ending


st.set_page_config(
    page_title='HEARTLINE',
    page_icon='💘',
    layout='wide'
)

initialize_session()

page = prepare_page()

css(page)

PAGES = {
    'start': render_start,
    'signup': render_signup,
    'login': render_login,
    'game_guide': render_game_guide,
    'characters': render_characters,
    'history': render_history,
    'history_detail': render_history_detail,
    'history_analysis': render_history_analysis,
    'play': render_game,
    'result': render_transition,
    'ending': render_ending,
}

if page not in PAGES:
    go('start')

with st.container(key='account_header'):
    account_header(page)

PAGES[page]()
