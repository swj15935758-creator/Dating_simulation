import streamlit as st

from css.ui00_design import T, asset
from session import S
from ui_actions import act, call, gamepath


# ==========================================
# 배경 음악
# ==========================================
def bgm(key):

    p = asset(T["bgm"].get(str(key)))

    if p and p.is_file():

        with st.container(key="game_bgm"):

            st.audio(
                str(p),
                autoplay=True,
                loop=True
            )


# ==========================================
# 캐릭터 음성 재생 및 사용자 입력
# ==========================================
def conversation_audio_and_input(
    g,
    current,
    allow_input=True
):
    episode = g['current_episode']

    if (
        not current
        and g.get('opening_dialogue')
        and S.turn.get('opening_tts_episode') != episode
    ):
        S.turn['opening_tts_episode'] = episode

        ok, audio = act(
            lambda: call(
                'POST',
                gamepath(g) + '/tts',
                payload={'expected_episode': episode},
                audio=True
            )
        )

        if ok:
            S.turn['tts'] = audio
            S.turn['tts_autoplay'] = True

    if st.button('NPC 음성 재생'):
        if current:
            payload = {
                'turn_number': current[-1]['turn_number']
            }
        else:
            payload = {
                'expected_episode': episode
            }

        ok, audio = act(
            lambda: call(
                'POST',
                gamepath(g) + '/tts',
                payload=payload,
                audio=True
            )
        )

        if ok:
            S.turn['tts'] = audio
            S.turn['tts_autoplay'] = True

    if S.turn.get('tts'):
        raw = S.turn['tts']

        st.audio(
            raw,
            format=(
                'audio/wav'
                if raw[:4] == b'RIFF'
                else 'audio/mpeg'
            ),
            autoplay=S.turn.pop('tts_autoplay', False)
        )

    if not allow_input:
        return '', None, False

    # 미확정 요청 확인
    pending = S.turn.get('pending')

    # ==========================================
    # 신규 대화 입력
    # ==========================================
    if not pending:

        mode = st.radio(
            '입력 방식',
            ['voice', 'text'],
            format_func=lambda x: (
                '음성' if x == 'voice' else '텍스트'
            ),
            horizontal=True
        )

        # 음성 입력
        if mode == 'voice':

            audio = st.audio_input(
                '녹음',
                key=f'recording_{S.audio_version}'
            )

            a, b = st.columns(
                T['layout']['audio_buttons']
            )

            if a.button(
                '음성 인식',
                disabled=audio is None
            ):

                ok, r = act(
                    lambda: call(
                        'POST',
                        '/speech/transcribe',
                        files={
                            'file': (
                                'recording.wav',
                                audio.getvalue(),
                                'audio/wav'
                            )
                        },
                        data={
                            'language': g.get('language', 'ko')
                        }
                    )
                )

                if ok:
                    S.draft_text = r['text']

            if b.button('취소 / 다시 녹음'):

                S['_clear_input'] = True
                st.rerun()

        # 음성 및 텍스트 공통 입력창
        with st.form(
            "conversation_form",
            clear_on_submit=False
        ):

            text = st.text_area(
                '입력 내용 확인 및 수정',
                key='draft_text'
            )

            submitted = st.form_submit_button(
                '확인 / 전송',
                type='primary',
                width='stretch'
            )

    # ==========================================
    # 실패한 요청 재시도
    # ==========================================
    else:

        text = pending['user_utterance']

        st.write(text)

        st.warning(
            '미확정 요청이 있습니다. '
            '동일 요청을 재시도합니다.'
        )

        submitted = st.button(
            '재시도',
            type='primary',
            width='stretch'
        )

    return text, pending, submitted