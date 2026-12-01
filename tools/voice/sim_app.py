"""연애 시뮬레이션 — 대화 시뮬레이터 (음성 + 텍스트 + 자막)

실행:  streamlit run tools/voice/sim_app.py      (프로젝트 최상위 폴더에서)

1) 캐릭터 선택 → 2) 언어(한국어/English) 선택 → 3) EP1 카페에서 캐릭터가 먼저 인사
4) 🎤 마이크를 눌러 녹음 → 다시 눌러 멈춤 → 이미지 오른쪽 아래에 내 대답 표시 → [확인하기]로 전송 → 캐릭터가 듣고 자유롭게 응답 (에피소드당 5번)
   호감도·신뢰도는 팀 점수 코드(HEARTLINE: core/conversation_manager.process_user_turn)로 대화마다 산출
5) EP1 카페 → EP2 영화 후 청계천 산책 → EP3 펍 → 엔딩
화면 아래 자막으로 대화가 기록되고, 끝나면 자막(.srt)·대화록(.txt)·대화별 점수표(.csv)를 받을 수 있습니다.
"""
from __future__ import annotations

import sys as _sys
from pathlib import Path as _Path

_ROOT = _Path(__file__).resolve().parents[2]
_SRC = str(_ROOT / "src")
if str(_ROOT) not in _sys.path:
    _sys.path.insert(0, str(_ROOT))
if _SRC not in _sys.path:
    _sys.path.insert(0, _SRC)
from backend.core.voice_paths import ASSETS, DATA, DOCS, REPORTS, RESULTS, ROOT, SAMPLES  # noqa: F401  # noqa: E402


import sys
import uuid
from pathlib import Path

# voice_media 폴더 찾기: 이 파일이 voice_media 바로 아래에 있든 scripts/ 안에 있든 동작

import streamlit as st  # noqa: E402

from tools.voice.sim.backends import TurnRow, make_backend, rows_to_json, to_csv, to_srt, to_text  # noqa: E402
from tools.voice.sim.personas import TYPES  # noqa: E402
from backend.services.voice.characters import variants  # noqa: E402
from backend.core.voice_config import settings  # noqa: E402

st.set_page_config(page_title="연애 시뮬레이션", page_icon="💌", layout="wide")
AUDIO_DIR = SAMPLES / "sim_audio"

CSS = """
<style>
.subtitle {background: rgba(20,20,20,.78); color:#fff; padding:14px 18px; border-radius:10px;
           font-size:1.15rem; line-height:1.55; margin-top:-8px}
.subtitle b {color:#ffd479}
.subtitle-me {background: rgba(30,60,120,.82); text-align:right}
.subtitle-me b {color:#9fd0ff}
.pending {border:2px dashed #9fd0ff}
.sub-log {font-size:.95rem; line-height:1.6; padding:6px 10px; border-radius:8px; margin:4px 0}
.sub-npc {background:#fff4e5} .sub-user {background:#e8f1ff; text-align:right}
</style>
"""
st.markdown(CSS, unsafe_allow_html=True)


# ------------------------------------------------------------ 자원
@st.cache_resource
def engines():
    from backend.integrations.voice.stt import STTEngine
    from backend.integrations.voice.tts import TTSEngine
    return TTSEngine(), STTEngine()


@st.cache_data
def scene_map() -> dict:
    from tools.voice.scene_preview import find_scenes
    return {s.key: s for s in find_scenes()}


def scene_of(vid: str, ep: int):
    t, g = vid.split("_")
    return scene_map().get(f"Type{t}_{g}_E{ep}")


def portrait(vid: str):
    s = scene_of(vid, 1)
    if s:
        return str(s.image)
    p = ASSETS / "characters" / vid / "portrait.png"
    return str(p) if p.exists() else None


def speak(text: str, vid: str, lang: str, ep: int, bgm: bool, affinity: float | None = None) -> str | None:
    """NPC 대사 → TTS(캐릭터 목소리) → 배경음과 합침 → 파일 경로"""
    tts, _ = engines()
    r = tts.synthesize(text, vid, lang, affinity=affinity)   # 대사 감정·호감도에 맞춘 억양
    if not r.ok:
        return None
    AUDIO_DIR.mkdir(parents=True, exist_ok=True)
    ext = "wav" if r.mime == "audio/wav" else "mp3"
    voice = AUDIO_DIR / f"{uuid.uuid4().hex[:10]}.{ext}"
    voice.write_bytes(r.audio)
    sc = scene_of(vid, ep)
    if bgm and sc and sc.bgm:
        try:
            from tools.voice.scene_preview import mix
            return str(mix(sc, voice, voice.with_name(voice.stem + "_mix.mp3")))
        except Exception:  # noqa: BLE001  배경음 합성 실패 시 목소리만
            pass
    return str(voice)


# ------------------------------------------------------------ 상태
ss = st.session_state
ss.setdefault("backend", None)   # 대화·점수 백엔드 (팀 코드 또는 예시)
ss.setdefault("rows", [])        # 화면 자막·점수표용 기록 (TurnRow)
ss.setdefault("vid", "A_F")
ss.setdefault("lang", "ko")
ss.setdefault("audio", {})      # 줄 번호 → 음성 파일
ss.setdefault("voice_err", "")
ss.setdefault("pending_text", "")   # 음성 인식 후 [확인하기]를 기다리는 문장
ss.setdefault("pending_mode", "voice")
ss.setdefault("opt_tts", True)
ss.setdefault("opt_bgm", True)
ss.setdefault("opt_debug", False)


def add_npc(text: str):
    """캐릭터 대사를 기록하고 목소리(+배경음) 생성"""
    stt_ = ss.backend.status()
    ss.rows.append(TurnRow(stt_.episode, "npc", text, affinity=stt_.affinity, trust=stt_.trust))
    i = len(ss.rows) - 1
    if ss.opt_tts and text:
        with st.spinner("캐릭터가 말하는 중…"):
            path = speak(text, ss.vid, ss.lang, stt_.episode, ss.opt_bgm, stt_.affinity)
        if path:
            ss.audio[i] = path


def reset():
    ss.backend, ss.rows, ss.audio, ss.voice_err, ss.pending_text = None, [], {}, "", ""


# ------------------------------------------------------------ 1. 시작 화면
def start_screen():
    st.title("💌 연애 시뮬레이션")
    st.caption("카페 → 영화 후 청계천 산책 → 펍. 에피소드마다 5번씩 대화를 주고받고, 호감도와 신뢰도에 따라 결말이 달라집니다.")

    st.subheader("1. 캐릭터 선택")
    cols = st.columns(4)
    choice = ss.get("pick", "A_F")
    for col, (vid, v) in zip(cols, variants().items()):
        t = TYPES[vid[0]]
        with col:
            img = portrait(vid)
            if img:
                st.image(img, width="stretch")
            st.markdown(f"**{v.name}** · {t['type_name']}  \n<small>{t['motto']}</small>", unsafe_allow_html=True)
            if st.button("선택" if choice != vid else "✔ 선택됨", key=f"pick_{vid}", width="stretch",
                         type="primary" if choice == vid else "secondary"):
                ss.pick = vid
                st.rerun()

    st.subheader("2. 언어 선택")
    lang = st.radio("대화 언어", ["ko", "en"], format_func=lambda x: "한국어" if x == "ko" else "English",
                    horizontal=True, label_visibility="collapsed")
    c1, c2, c3 = st.columns(3)
    ss.opt_tts = c1.toggle("캐릭터 음성(TTS)", value=ss.opt_tts)
    ss.opt_bgm = c2.toggle("배경음", value=ss.opt_bgm)
    ss.opt_debug = c3.toggle("호감도·신뢰도 보기(테스트용)", value=ss.opt_debug)

    if st.button("▶ 시작하기", type="primary"):
        backend, note = make_backend()
        ss.vid, ss.lang, ss.backend_note = ss.get("pick", "A_F"), lang, note
        ss.rows, ss.audio = [], {}
        try:
            with st.spinner("캐릭터가 오는 중…"):
                opening = backend.start(ss.vid, lang, {})   # EP2 영화는 팀 코드가 결정
        except Exception as e:  # noqa: BLE001
            st.error(f"게임 시작 중 오류: {type(e).__name__}: {e}")
            return
        ss.backend = backend
        add_npc(opening)
        st.rerun()


# ------------------------------------------------------------ 2. 대화 화면
def submit(text: str, mode: str):
    """사용자 발화 → 팀 점수 코드(process_user_turn) → 캐릭터 응답 + 대화별 호감도·신뢰도"""
    b = ss.backend
    try:
        with st.spinner("캐릭터가 답변을 생각하는 중…"):
            reply, d_a, d_t, reason = b.user_turn(text)
    except Exception as e:  # noqa: BLE001  오류는 턴·점수에 반영하지 않음(팀 코드가 상태를 바꾸기 전 실패 가정)
        ss.voice_err = f"대화 처리 중 오류: {type(e).__name__}: {e}"
        st.rerun()
    s_ = b.status()
    ep = ss.rows[-1].episode if ss.rows else s_.episode
    turn = sum(1 for r in ss.rows if r.speaker == "user" and r.episode == ep) + 1
    ss.rows.append(TurnRow(ep, "user", text, mode, turn, d_a, d_t, s_.affinity, s_.trust, reason))
    ss.voice_err = ""
    if reply:
        ss.rows.append(TurnRow(ep, "npc", reply, affinity=s_.affinity, trust=s_.trust))
        i = len(ss.rows) - 1
        if ss.opt_tts:
            with st.spinner("캐릭터가 말하는 중…"):
                path = speak(reply, ss.vid, ss.lang, ep, ss.opt_bgm, s_.affinity)
            if path:
                ss.audio[i] = path
    st.rerun()


def game_screen():
    b = ss.backend
    s_ = b.status()
    ko = ss.lang == "ko"
    name = b.character_name()
    sc_info = b.scene()
    cur_ep = ss.rows[-1].episode if ss.rows else s_.episode
    head_l, head_r = st.columns([4, 1])
    head_l.markdown(f"### EP{cur_ep} · {sc_info['name'] or sc_info['location']}  \n"
                    f"{name} · {TYPES[ss.vid[0]]['type_name']} · 대화 {s_.turn}/5 · 전체 {s_.total_turn}/15")
    if head_r.button("처음으로"):
        reset()
        st.rerun()
    st.progress(min(1.0, s_.total_turn / 15))
    if b.is_sample:
        st.warning(ss.get("backend_note", "예시 점수로 실행 중"))

    left, right = st.columns([3, 2])
    with left:
        sc = scene_of(ss.vid, cur_ep)
        if sc:
            st.image(str(sc.image), width="stretch")
        # 이미지 아래: 왼쪽 = 캐릭터 대사 / 오른쪽 = 내 대답(음성 인식 결과)
        npc_box, user_box = st.columns(2)
        npc_idx = [i for i, r in enumerate(ss.rows) if r.speaker == "npc"]
        with npc_box:
            if npc_idx:
                li = npc_idx[-1]
                st.markdown(f'<div class="subtitle"><b>{name}</b><br>{ss.rows[li].text}</div>', unsafe_allow_html=True)
                if li in ss.audio:
                    st.audio(ss.audio[li], autoplay=True)
        with user_box:
            me = "나" if ko else "Me"
            if ss.pending_text:
                st.markdown(f'<div class="subtitle subtitle-me pending"><b>{me}</b> <small>(확인 전)</small><br>'
                            f'{ss.pending_text}</div>', unsafe_allow_html=True)
            else:
                last_user = next((r for r in reversed(ss.rows) if r.speaker == "user"), None)
                txt = last_user.text if last_user else ("🎤 마이크를 눌러 대답하세요" if ko else "🎤 Press the mic to reply")
                st.markdown(f'<div class="subtitle subtitle-me"><b>{me}</b><br>{txt}</div>', unsafe_allow_html=True)
        # 입력: 마이크(누르면 녹음 시작, 다시 누르면 끝) → 오른쪽 아래에 표시 → [확인하기]로 전송
        if s_.finished:
            pass
        elif s_.can_transition:
            st.success("이 에피소드의 대화가 끝났어요." if ko else "This episode is over.")
            if st.button("다음 에피소드로 이동 →", type="primary"):
                try:
                    with st.spinner("장소를 옮기는 중…"):
                        opening = b.next_episode()
                    add_npc(opening)
                except Exception as e:  # noqa: BLE001
                    ss.voice_err = f"다음 에피소드 이동 중 오류: {e}"
                st.rerun()
        else:
            input_panel(s_)
        if ss.get("voice_err"):
            st.warning(ss.voice_err)

    with right:
        t_sub, t_score = st.tabs(["💬 자막" if ko else "💬 Subtitles", "📊 대화별 점수"])
        with t_sub:
            box = st.container(height=640)
            for r in ss.rows:
                who = name if r.speaker == "npc" else ("나" if ko else "Me")
                icon = "🎤 " if r.mode == "voice" and r.speaker == "user" else ""
                dbg = (f"<br><small>호감 {r.d_aff:+g} · 신뢰 {r.d_trust:+g}</small>"
                       if ss.opt_debug and r.speaker == "user" else "")
                box.markdown(f'<div class="sub-log sub-{r.speaker}">[EP{r.episode}] <b>{who}</b>: {icon}{r.text}{dbg}</div>',
                             unsafe_allow_html=True)
        with t_score:
            a, c = st.columns(2)
            a.metric("호감도", f"{s_.affinity:g}")
            c.metric("신뢰도", f"{s_.trust:g}")
            score_rows = [{"EP": r.episode, "턴": r.turn, "발화": r.text, "호감 변화": r.d_aff,
                           "신뢰 변화": r.d_trust, "누적 호감": r.affinity, "누적 신뢰": r.trust}
                          for r in ss.rows if r.speaker == "user"]
            if score_rows:
                # 15턴이 모두 보이도록 줄 수에 맞춰 높이를 늘림(스크롤 없음)
                st.dataframe(
                    score_rows, hide_index=True, width="stretch",
                    height=38 + 35 * max(len(score_rows), 5) + 4,
                    column_config={
                        "EP": st.column_config.NumberColumn("EP", width=40),
                        "턴": st.column_config.NumberColumn("턴", width=40),
                        "발화": st.column_config.TextColumn("발화", width="medium"),
                        "호감 변화": st.column_config.NumberColumn("호감Δ", width=58, format="%+d"),
                        "신뢰 변화": st.column_config.NumberColumn("신뢰Δ", width=58, format="%+d"),
                        "누적 호감": st.column_config.NumberColumn("호감", width=52),
                        "누적 신뢰": st.column_config.NumberColumn("신뢰", width=52),
                    })
            else:
                st.caption("대화를 시작하면 턴마다 점수가 기록됩니다.")
            st.caption(ss.get("backend_note", ""))
        if s_.finished:
            ending_panel(b, name)


def recognize(audio: bytes, filename: str):
    """녹음 → STT → 이미지 오른쪽 아래에 '확인 전' 문장으로 표시 (전송은 [확인하기]에서)"""
    _, stt = engines()
    try:
        with st.spinner("인식하는 중…" if ss.lang == "ko" else "Transcribing…"):
            text = stt.transcribe(audio, ss.lang, filename=filename).text
    except Exception as e:  # noqa: BLE001  인식 실패는 턴에 반영하지 않음
        spec = getattr(e, "spec", None)
        ss.voice_err = spec.user_message if spec and spec.user_message else f"인식 실패: {e}"
        ss.pending_text = ""
        return
    ss.voice_err = ""
    ss.pending_text, ss.pending_mode = text, "voice"


def input_panel(s_):
    ko = ss.lang == "ko"
    turn_key = f"{s_.episode}_{s_.total_turn}"            # 턴이 바뀌면 녹음기·입력칸 초기화
    if ss.pending_text:
        c1, c2 = st.columns(2)
        if c1.button("✅ 확인하기" if ko else "✅ Confirm", type="primary", width="stretch"):
            text, mode = ss.pending_text, ss.get("pending_mode", "voice")
            ss.pending_text = ""
            submit(text, mode)
        if c2.button("🔁 다시 녹음" if ko else "🔁 Record again", width="stretch"):
            ss.pending_text = ""
            ss.mic_nonce = ss.get("mic_nonce", 0) + 1
            st.rerun()
        with st.expander("문장 고치기" if ko else "Edit text"):
            fixed = st.text_input("고친 문장" if ko else "Edited", value=ss.pending_text, key=f"edit_{turn_key}")
            if fixed.strip() and fixed != ss.pending_text and st.button("고친 문장 반영" if ko else "Apply"):
                ss.pending_text = fixed.strip()
                st.rerun()
        return
    rec = st.audio_input("🎤 마이크를 눌러 녹음하고, 말을 마치면 다시 눌러 멈추세요"
                         if ko else "🎤 Press to record, press again to stop",
                         key=f"mic_{turn_key}_{ss.get('mic_nonce', 0)}")
    if rec is not None and rec.file_id != ss.get("last_rec_id"):
        ss.last_rec_id = rec.file_id
        recognize(rec.getvalue(), "speech.wav")
        st.rerun()
    with st.expander("⌨️ 텍스트로 입력" if ko else "⌨️ Type instead"):
        with st.form(f"text_{turn_key}", clear_on_submit=True):
            msg = st.text_input("메시지" if ko else "Message")
            if st.form_submit_button("입력" if ko else "Enter") and msg.strip():
                ss.pending_text, ss.pending_mode = msg.strip(), "text"
                st.rerun()


def ending_panel(b, name: str):
    ko = ss.lang == "ko"
    s_ = b.status()
    try:
        ending = b.ending()
    except Exception as e:  # noqa: BLE001
        ending = f"(엔딩 산출 오류: {e})"
    st.markdown("---")
    st.markdown(f"## 💗 최종 엔딩: {ending}")
    st.write(f"호감도 **{s_.affinity:g}** · 신뢰도 **{s_.trust:g}**")
    stem = f"sim_{ss.vid}_{ss.lang}"
    c1, c2, c3, c4 = st.columns(4)
    c1.download_button("자막 .srt", to_srt(ss.rows, name, ss.lang), file_name=f"{stem}.srt")
    c2.download_button("대화록 .txt", to_text(ss.rows, name, ending), file_name=f"{stem}.txt")
    c3.download_button("점수표 .csv", to_csv(ss.rows), file_name=f"{stem}_scores.csv")
    import json
    c4.download_button("기록 .json", json.dumps(rows_to_json(ss.rows), ensure_ascii=False, indent=2),
                       file_name=f"{stem}.json")
    if st.button("새로운 데이트 시작" if ko else "Play again"):
        reset()
        st.rerun()


# ------------------------------------------------------------ 실행
if ss.backend is None:
    start_screen()
else:
    game_screen()
