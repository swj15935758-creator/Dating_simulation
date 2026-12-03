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

    # 매 턴 캐릭터 답변이 새로 나오면 목소리 자동 재생 (같은 턴은 한 번만)
    if current:
        last_turn = current[-1]['turn_number']

        if S.turn.get('auto_tts_turn') != last_turn:
            S.turn['auto_tts_turn'] = last_turn

            ok, audio = act(
                lambda: call(
                    'POST',
                    gamepath(g) + '/tts',
                    payload={'turn_number': last_turn},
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

            # 첫마디가 잘리지 않는 녹음기: 에코 제거 끔 + 녹음 중 배경음 일시정지 (components/ui07_mic)
            from components.ui07_mic import ext_of, mic_recorder

            lang = g.get('language', 'ko')
            rec = mic_recorder(key=f'mic_{S.audio_version}', lang=lang)

            # 녹음을 멈추면 바로 음성 인식 (같은 녹음을 두 번 보내지 않음)
            if rec and rec['id'] != S.get('_last_rec_id'):
                S['_last_rec_id'] = rec['id']

                ok, r = act(
                    lambda: call(
                        'POST',
                        '/speech/transcribe',
                        files={
                            'file': (
                                f"recording.{ext_of(rec['mime'])}",
                                rec['audio'],
                                rec['mime']
                            )
                        },
                        data={
                            'language': lang
                        }
                    )
                )

                if ok:
                    S.draft_text = r['text']

            if st.button('취소 / 다시 녹음'):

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