import hashlib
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
                format="audio/mpeg" if p.suffix.lower() == ".mp3" else "audio/wav",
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
    # 매 턴 NPC 음성 자동 생성 및 재생
    if current:
        latest_turn = current[-1]['turn_number']
        tts_key = (g['game_id'], latest_turn)

        if S.turn.get('auto_tts_turn') != tts_key:
            S.turn['auto_tts_turn'] = tts_key

            ok, audio = act(
                lambda: call(
                    'POST',
                    gamepath(g) + '/tts',
                    payload={
                        'turn_number': latest_turn
                    },
                    audio=True
                )
            )

            if ok:
                S.turn['tts'] = audio
                S.turn['tts_autoplay'] = True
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
    if st.button('다시 듣기'):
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

        with st.container(key="npc_audio_hidden"):
            st.audio(
                raw,
                format='audio/wav' if raw[:4] == b'RIFF' else 'audio/mpeg',
                autoplay=S.turn.pop('tts_autoplay', False)
            )
    if not allow_input:
        return '', None, False

    pending = S.turn.get('pending')
    if pending:
        text = pending['user_utterance']
        st.write(text)
        st.warning('미확정 요청이 있습니다. 동일 요청을 재시도합니다.')
        return text, pending, st.button('재시도', type='primary', width='stretch')
    with st.container(key='game_conversation_panel', border=True):
        # 첫마디가 잘리지 않는 녹음기: 에코 제거 끔 + 녹음 중 배경음 일시정지 (components/ui07_mic)
        from components.ui07_mic import ext_of, mic_recorder
        lang = g.get('language', 'ko')
        rec = mic_recorder(key=f'mic_{S.audio_version}', lang=lang)
        _, reset_col, _ = st.columns([1, 1, 1])
        with reset_col:
            if st.button('취소 / 다시 녹음', key='game_record_reset', width='stretch'):
                S['_clear_input'] = True
                st.rerun()
        if rec and rec.get('audio'):
            recording_id = (S.audio_version, rec['id'])
            if S.turn.get('stt_recording_id') != recording_id:
                S.turn['stt_recording_id'] = recording_id
                ok, result = act(lambda: call('POST', '/speech/transcribe',
                    files={'file': (f"recording.{ext_of(rec['mime'])}", rec['audio'], rec['mime'])},
                    data={'language': lang}))
                if ok:
                    S.draft_text = result['text']
                else:
                    st.warning('음성 인식에 실패했습니다. 다시 녹음하거나 직접 입력해 주세요.')
        with st.form('conversation_form', clear_on_submit=False, border=False):
            text = st.text_area('입력 내용 확인 및 수정', key='draft_text')
            submitted = st.form_submit_button('확인 / 전송', type='primary', width='stretch')
        return text, pending, submitted
