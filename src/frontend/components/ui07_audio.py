from ui_language import tr
import hashlib
import streamlit as st
import streamlit.components.v1 as components

from css.ui00_design import T, asset
from session import S
from ui_actions import act, call, gamepath
# NPC 다시 듣기: 기존 audio 요소를 실제 클릭 이벤트에서 직접 재생한다.
# 녹음기의 pausePageAudio()가 같은 audio 요소를 제어할 수 있도록 유지한다.
_NPC_REPLAY_BRIDGE = """
<script>
try {
    const doc = window.parent.document;
    const slot = "__heartlineNpcReplayHandler";
    if (doc[slot]) doc.removeEventListener("click", doc[slot], true);
    let bypass = false;
    const handler = (event) => {
        const button = event.target.closest?.(".st-key-npc_replay_button button");
        if (!button || button.disabled || bypass) return;
        const audio = doc.querySelector(".st-key-npc_audio_hidden audio");
        if (!audio || !(audio.currentSrc || audio.getAttribute("src"))) return;
        // 직접 클릭에서 play()를 호출하여 브라우저 자동재생 제한을 피한다.
        event.preventDefault();
        event.stopImmediatePropagation();
        const fallback = () => {
            if (!button.isConnected) return;
            bypass = true;
            try { button.click(); } finally { bypass = false; }
        };
        try {
            audio.currentTime = 0;
            const result = audio.play();
            if (result && result.catch) result.catch(fallback);
        } catch (_) { fallback(); }
    };
    doc[slot] = handler;
    doc.addEventListener("click", handler, true);
    window.addEventListener("pagehide", () => {
        if (doc[slot] === handler) {
            doc.removeEventListener("click", handler, true);
            delete doc[slot];
        }
    });
} catch (_) { /* iframe 접근 제한 시 Python 버튼 처리 사용 */ }
</script>
"""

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
    # 현재 대사별로 음성을 구분하여 다른 턴의 음성이 재생되지 않도록 한다.
    lang = S.get('language', g.get('language', 'ko'))
    episode = g['current_episode']
    if current:
        latest_turn = current[-1]['turn_number']
        speech_key = (g['game_id'], 'turn', latest_turn)
        payload = {'turn_number': latest_turn}
    else:
        speech_key = (g['game_id'], 'opening', episode)
        payload = {'expected_episode': episode}

    payload['language'] = lang
    speech_key = (*speech_key, lang)

    if S.turn.get('npc_speech_key') != speech_key:
        S.turn['npc_speech_key'] = speech_key
        S.turn.pop('tts', None)
        S.turn.pop('tts_autoplay', None)
        S.turn['npc_play_version'] = 0
        if current or g.get('opening_dialogue'):
            ok, audio = act(lambda: call(
                'POST', gamepath(g) + '/tts', payload=payload, audio=True
            ))
            if ok and audio:
                S.turn['tts'] = audio
                S.turn['tts_autoplay'] = True

    with st.container(key='npc_replay_button'):
        replay = st.button(tr('다시 듣기'), key='npc_replay')
    if replay:
        # JS 브리지가 실행되지 않았거나 음성이 없을 때의 서버 측 대체 경로.
        if not S.turn.get('tts'):
            ok, audio = act(lambda: call(
                'POST', gamepath(g) + '/tts', payload=payload, audio=True
            ))
            if ok and audio:
                S.turn['tts'] = audio
        if S.turn.get('tts'):
            S.turn['npc_play_version'] = S.turn.get('npc_play_version', 0) + 1
            S.turn['tts_autoplay'] = True

    if S.turn.get('tts'):
        raw = S.turn['tts']
        with st.container(key="npc_audio_hidden"):
            # 서버 측 재생 요청 시 새로운 플레이어 컨테이너를 사용한다.
            with st.container(key=f"npc_player_{S.turn.get('npc_play_version', 0)}"):
                st.audio(
                    raw,
                    format='audio/wav' if raw[:4] == b'RIFF' else 'audio/mpeg',
                    autoplay=S.turn.pop('tts_autoplay', False)
                )
            components.html(_NPC_REPLAY_BRIDGE, height=0, width=0)
    if not allow_input:
        return '', None, False

    pending = S.turn.get('pending')
    if pending:
        text = pending['user_utterance']
        st.write(text)
        st.warning(tr('미확정 요청이 있습니다. 동일 요청을 재시도합니다.'))
        return text, pending, st.button(tr('재시도'), type='primary', width='stretch')
    with st.container(key='game_conversation_panel', border=True):
        # 첫마디가 잘리지 않는 녹음기: 에코 제거 끔 + 녹음 중 배경음 일시정지 (components/ui07_mic)
        from components.ui07_mic import ext_of, mic_recorder
        rec = mic_recorder(key=f'mic_{S.audio_version}', lang=lang)
        _, reset_col, _ = st.columns([1, 1, 1])
        with reset_col:
            if st.button(tr('취소 / 다시 녹음'), key='game_record_reset', width='stretch'):
                S['_clear_input'] = True
                st.rerun()
        if rec and rec.get('audio'):
            recording_id = (S.audio_version, rec['id'])
            if S.turn.get('stt_recording_id') != recording_id:
                S.turn['stt_recording_id'] = recording_id
                S.turn.pop('stt_language_warning', None)
                ok, result = act(lambda: call('POST', '/speech/transcribe',
                    files={'file': (f"recording.{ext_of(rec['mime'])}", rec['audio'], rec['mime'])},
                    data={'language': lang}))
                if ok:
                    S.draft_text = result['text']
                    S.turn['stt_language_warning'] = 'STT_LANGUAGE_REVIEW' in (result.get('warnings') or [])
                else:
                    st.warning(tr('음성 인식에 실패했습니다. 다시 녹음하거나 직접 입력해 주세요.'))
            if S.turn.get('stt_language_warning'):
                st.warning(tr(
                    '영어 모드에서 한국어가 인식되었습니다. 전송 전에 인식 결과를 확인하거나 다시 녹음해 주세요.',
                    'The recording contains Korean text in English mode. Review or record again before sending.'
                ))
        with st.form('conversation_form', clear_on_submit=False, border=False):
            text = st.text_area(tr('입력 내용 확인 및 수정'), key='draft_text')
            submitted = st.form_submit_button(tr('확인 / 전송'), type='primary', width='stretch')
        return text, pending, submitted
