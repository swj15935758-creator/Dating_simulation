import streamlit as st

S = st.session_state

def initialize_session():
    for k,v in dict(user=None,token=None,character=None,game=None,turn={},ui={"page":"start"},history={},audio_version=0).items():
        if k not in S: S[k]=v

def go(page):
    S.ui['page']=page; st.rerun()


def clear_play():
    S.character=None; S.game=None; S.turn={}; S.history={}
    S['_clear_input']=True
    S.pop('start_request',None); S.pop('advance_request',None)
    for key in ('npc_audio_id', 'npc_audio', 'refresh_game', 'confirmed_boundary', 'mic_ready_id', 'analysis_attempt_id'):
        S.pop(key, None)


def logout():
    S.clear(); st.rerun()


def apply(g):
    S.game={**g, 'user_type':g.get('user_type'), 'user_feedback':None}
    S.turn={}
    S.pop('refresh_game', None)
    S['_clear_input']=True
    if g['status'] not in ('playing', 'completed'): clear_play(); go('characters')
    go(expected_game_page(g))


def boundary_key(g):
    if g['status'] == 'completed' or (g['status'] == 'playing' and g['current_turn'] in (5, 10) and g['current_episode'] == g['current_turn']//5):
        return (str(g['game_id']), g['current_episode'], g['current_turn'])
    return None


def expected_game_page(g):
    boundary = boundary_key(g)
    if boundary and S.get('confirmed_boundary') == boundary:
        return 'ending' if g['status'] == 'completed' else 'result'
    return 'play' if g['status'] in ('playing', 'completed') else 'characters'


def confirm_boundary(g):
    S.confirmed_boundary = boundary_key(g)
    go(expected_game_page(g))


def prepare_page():
    if S.pop('_clear_input',False):
        S.pop('draft_text',None)
        S.pop(f'recording_{S.audio_version}',None)
        S.pop(f'vad_{S.audio_version}',None)
        S.audio_version+=1
    page=S.ui['page']
    if page!='signup':
        for key in ('signup_uid','signup_name','signup_pw','signup_age','signup_privacy','signup_terms'):
            S.pop(key,None)
    if page not in {'start','login','signup'} and (not S.user or not S.token): go('login')
    if page in {'play','result','ending'} and not S.game: go('characters')
    return page
