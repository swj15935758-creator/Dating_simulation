"""음성 입력 마이크 (담당: 최지연) — 첫마디가 잘리지 않는 녹음기

st.audio_input 대신 사용하는 이유
  - 게임 화면은 배경음이 계속 흐른다. 브라우저 기본 마이크 설정(에코 제거·잡음 제거·자동 음량)이
    배경음에 반응해 사용자 목소리, 특히 말의 첫 몇 초를 지워 버림 (실측: 앞 4.7초 소리가 거의 0)
  - 이 녹음기는 ① 에코 제거·잡음 제거·자동 음량을 끄고 ② 녹음하는 동안 화면의 배경음·음성을 잠시 멈췄다가
    녹음이 끝나면 다시 재생한다

    from components.ui07_mic import mic_recorder, ext_of
    rec = mic_recorder(key="mic", lang="ko")   # → {"audio": bytes, "mime": "audio/webm", "ms": 3200, "id": ...} 또는 None
"""
from __future__ import annotations

import base64
from pathlib import Path

import streamlit.components.v1 as components

_component = components.declare_component("ui07_mic", path=str(Path(__file__).parent / "frontend"))


def mic_recorder(key: str, lang: str = "ko", max_ms: int = 30000, disabled: bool = False) -> dict | None:
    val = _component(key=key, lang=lang, max_ms=max_ms, disabled=disabled, default=None)
    if not val or not val.get("audio"):
        return None
    return {"audio": base64.b64decode(val["audio"]), "mime": val.get("mime") or "audio/webm",
            "ms": val.get("ms", 0), "id": val.get("id")}


def ext_of(mime: str) -> str:
    m = (mime or "").lower()
    return "mp4" if "mp4" in m else "ogg" if "ogg" in m else "wav" if "wav" in m else "webm"
