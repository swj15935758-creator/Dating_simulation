import streamlit as st
from session import S, go, clear_play, expected_game_page
from ui_actions import act, call, gamepath


def load_game(page):
    refresh = S.pop('refresh_game', False)
    if st.button('게임 상태 새로고침', key=f'refresh_{page}'):
        refresh = True
    if refresh or 'turns' not in S.game:
        ok, g = act(lambda: call('GET', gamepath(S.game)))
        if not ok:
            S.refresh_game = True
            st.stop()
        S.game = {**g, 'user_type':g.get('user_type'), 'user_feedback':None}
    g = S.game
    pending = S.turn.get('pending')
    if pending and any(r.get('turn_number') == pending['expected_turn'] and r.get('user_utterance') == pending['user_utterance'] for r in g.get('turns', [])):
        S.turn = {}; S['_clear_input'] = True; st.rerun()
    expected = expected_game_page(g)
    if expected != page:
        if expected == 'characters': clear_play()
        S.turn = {}; S['_clear_input'] = True; go(expected)
    n = g['current_episode']; ckey = g['personality_type']+'_'+g['sex'].upper()
    return g, n, ckey
