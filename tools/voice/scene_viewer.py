"""장면 뷰어: 캐릭터·에피소드를 고르면 이미지와 대사(배경음 포함)를 재생

실행:  streamlit run tools/voice/scene_viewer.py   (프로젝트 최상위 폴더에서)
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
from pathlib import Path


import streamlit as st  # noqa: E402

from tools.voice.scene_preview import (DEFAULT_VOICE, EPISODES, GENDERS, NAMES, TYPES, build,  # noqa: E402
                                   find_scenes, voice_options)

st.set_page_config(page_title="캐릭터 장면 미리보기", page_icon="🎬", layout="wide")
st.title("캐릭터 장면 미리보기")
st.caption("이미지 + 대사 음성 + 에피소드 배경음. 목소리 투표·장면 검수용")

scenes = {s.key: s for s in find_scenes()}
if not scenes:
    st.error("이미지를 찾지 못했습니다: assets/assets/characters/**/TypeA_F_E1.png")
    st.stop()

c1, c2, c3 = st.columns(3)
t = c1.radio("유형", list(TYPES), format_func=lambda k: f"Type{k} · {TYPES[k]}", horizontal=True)
g = c2.radio("성별", list(GENDERS), format_func=lambda k: f"{k} · {GENDERS[k]}", horizontal=True)
e = c3.radio("에피소드", list(EPISODES), format_func=lambda k: f"EP{k} · {EPISODES[k]}", horizontal=True)

key, vid = f"Type{t}_{g}_E{e}", f"{t}_{g}"
scene = scenes.get(key)
opts = voice_options(vid)
default = "확정본" if "확정본" in opts else DEFAULT_VOICE[vid]
names = list(opts) or [default]
voice = st.selectbox(f"{NAMES[vid]} 목소리", names, index=names.index(default) if default in names else 0)

left, right = st.columns([3, 2])
if scene is None:
    left.warning(f"{key}.png 이미지가 없습니다.")
    st.stop()
left.image(str(scene.image), caption=scene.title, width='stretch')

with right:
    st.subheader(NAMES[vid])
    st.markdown(f"**대사**  \n> {scene.line}")
    st.write(f"배경음: `{scene.bgm.name if scene.bgm else '없음'}`")
    with st.spinner("배경음과 대사를 합치는 중…"):
        try:
            r = build(scene, None if voice == "확정본" else voice)
            st.audio(str(r["mp3"]), format="audio/mp3", autoplay=True)
            st.caption(f"목소리 파일: {r['voice_file'].relative_to(ROOT).as_posix()}")
        except SystemExit as ex:
            st.error(str(ex))
    st.divider()
    st.caption("투표가 끝나면: python -m tools.voice.gen_type_a_voice --pick A_F=<목소리> A_M=<목소리> "
               "(B 유형은 gen_type_b_voice) → 이 화면에서 '확정본'이 기본으로 선택됩니다.")
