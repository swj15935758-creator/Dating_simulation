import hashlib
import streamlit as st
from css.ui00_design import T
from session import S
from ui_actions import act, call
from components.ui05_vad_recorder import vad_recorder


def conversation_audio_and_input(g, current):
    pending = S.turn.get('pending')
    if not pending:
        mode = st.radio('입력 방식', ['voice', 'auto_voice', 'text'],
                        format_func=lambda x: {'voice':'음성', 'auto_voice':'자동 녹음', 'text':'텍스트'}[x], horizontal=True)
        if mode != 'text':
            # 브라우저 재생 종료 이벤트를 Python에서 보장할 수 없으므로 발화 전에 사용자 확인.
            npc = S.get('npc_audio', {})
            identity = S.get('npc_audio_id')
            if npc.get('audio') and S.get('npc_audio_enabled', True) and S.get('mic_ready_id') != identity:
                st.caption('NPC 음성 재생이 끝난 후 녹음을 시작해 주세요.')
                if st.button('음성 듣기 완료 / 녹음 준비'):
                    S.mic_ready_id = identity
                    st.rerun()
                return '', None
            if mode == 'auto_voice':
                rec = vad_recorder(key=f'vad_{S.audio_version}', lang=g.get('language','ko'))
                audio = rec['audio'] if rec else None
            else:
                recording = st.audio_input('녹음', key=f'recording_{S.audio_version}')
                audio = recording.getvalue() if recording else None
            if audio:
                fingerprint = (g.get('language','ko'), hashlib.sha256(audio).hexdigest())
                already = S.turn.get('stt_attempt') == fingerprint
                retry = already and not S.turn.get('stt_ok') and st.button('음성 인식 다시 시도')
                if not already or retry:
                    S.turn['stt_attempt'] = fingerprint
                    ok, r = act(lambda: call('POST', '/speech/transcribe', files={'file':('recording.wav',audio,'audio/wav')}, data={'language':g.get('language','ko')}))
                    S.turn['stt_ok'] = ok
                    if ok:
                        S.draft_text = r['text']
            if st.button('취소 / 다시 녹음'):
                S.turn.pop('stt_attempt', None); S.turn.pop('stt_ok', None)
                S['_clear_input'] = True; st.rerun()
        text = st.text_area('입력 내용 확인 및 수정', key='draft_text')
    else:
        text = pending['user_utterance']; st.write(text); st.warning('미확정 요청이 있습니다. 동일 요청을 재시도합니다.')
    return text, pending
