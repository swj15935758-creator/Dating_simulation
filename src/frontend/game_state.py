import streamlit as st

from session import S, go, clear_play
from ui_actions import act, call, gamepath


def load_game(page):

    ok, g = act(
        lambda: call('GET', gamepath(S.game))
    )

    if not ok:
        st.stop()

    # 기존 게임의 저장된 언어를 우선 사용한다.
    S.language = g.get('language') or S.language
    g = {**g, 'language': S.language}

    S.game = {
        **g,
        'user_type': g.get('user_type'),
        'user_feedback': None
    }

    # 미확정 요청 처리
    pending = S.turn.get('pending')

    if pending and any(
        r.get('turn_number') == pending['expected_turn']
        and r.get('user_utterance') == pending['user_utterance']
        for r in g.get('turns', [])
    ):
        S.turn = {}
        S['_clear_input'] = True
        st.rerun()

    # 현재 게임 진행 상태 확인
    is_game_finished = g['status'] == 'completed'

    is_episode_finished = (
        g['status'] == 'playing'
        and g['current_turn'] in (5, 10)
        and g['current_episode'] == g['current_turn'] // 5
    )

    # 화면 이동 조건
    if is_game_finished:

        # 마지막 캐릭터 응답 확인 전에는 게임 화면 유지
        expected = 'play' if page == 'play' else 'ending'

    elif is_episode_finished:

        # 마지막 캐릭터 응답 확인 전에는 게임 화면 유지
        expected = 'play' if page == 'play' else 'result'

    elif g['status'] == 'playing':
        expected = 'play'

    else:
        expected = 'characters'

    # 필요한 경우에만 화면 전환
    if expected != page:

        if expected == 'characters':
            clear_play()

        S.turn = {}
        S['_clear_input'] = True

        go(expected)

    n = g['current_episode']

    ckey = (
        g['personality_type']
        + '_'
        + g['sex'].upper()
    )

    return g, n, ckey