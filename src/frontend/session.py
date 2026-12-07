import streamlit as st

S = st.session_state


def initialize_session():
    for k, v in dict(
        user=None,
        token=None,
        character=None,
        game=None,
        language="ko",
        turn={},
        ui={"page": "start"},
        history={},
        audio_version=0
    ).items():
        if k not in S:
            S[k] = v


def go(page):
    S.ui['page'] = page
    st.rerun()


def clear_play():
    S.character = None
    S.game = None
    S.turn = {}
    S.history = {}
    S['_clear_input'] = True

    S.pop('start_request', None)
    S.pop('advance_request', None)


def logout():
    S.clear()
    st.rerun()


def apply(g, stay_on_play=False):

    S.language = g.get("language") or S.language
    S.game = {
        **g,
        'language': S.language,
        'user_type': g.get('user_type'),
        'user_feedback': None
    }

    S.turn = {}
    S['_clear_input'] = True

    # 대화 전송 후 마지막 캐릭터 응답까지 확인
    if stay_on_play and g['status'] in ('playing', 'completed'):
        go('play')

    # 기존 화면 이동 방식 유지
    if g['status'] == 'completed':
        go('ending')

    if g['status'] != 'playing':
        clear_play()
        go('characters')

    if (
        g['current_turn'] in (5, 10)
        and g['current_episode'] == g['current_turn'] // 5
    ):
        go('result')

    go('play')


def prepare_page():

    if S.pop('_clear_input', False):
        S['draft_text'] = ''
        S.pop(f'recording_{S.audio_version}', None)
        S.audio_version += 1

    page = S.ui['page']

    if page != 'signup':
        for key in (
            'signup_uid',
            'signup_name',
            'signup_pw',
            'signup_age',
            'signup_privacy',
            'signup_terms'
        ):
            S.pop(key, None)

    if (
        page not in {'start', 'login', 'signup'}
        and (not S.user or not S.token)
    ):
        go('login')

    if page in {'play', 'result', 'ending'} and not S.game:
        go('characters')

    return page