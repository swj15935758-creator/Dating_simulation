"""말이 끝나면(무음 2초) 자동으로 녹음을 멈추고 보내는 마이크 컴포넌트 (추가 패키지 없음)

    from frontend.components.ui05_vad_recorder import vad_recorder
    rec = vad_recorder(key="mic", lang="ko")   # → {"audio": bytes, "mime": "audio/wav", "ms": 3200, "id": ...} 또는 None
"""
from __future__ import annotations

import base64
from pathlib import Path

import streamlit.components.v1 as components

_component = components.declare_component("ui05_vad_recorder", path=str(Path(__file__).parent / "frontend"))


def vad_recorder(key: str, lang: str = "ko", silence_ms: int = 2000, threshold: float = 0.02,
                 max_ms: int = 30000, disabled: bool = False) -> dict | None:
    val = _component(key=key, lang=lang, silence_ms=silence_ms, threshold=threshold, max_ms=max_ms,
                     no_speech_ms=8000, disabled=disabled, default=None)
    if not val or not val.get("audio"):
        return None
    return {"audio": base64.b64decode(val["audio"]), "mime": val.get("mime", "audio/wav"),
            "ms": val.get("ms", 0), "id": val.get("id")}


def ext_of(mime: str) -> str:
    m = (mime or "").lower()
    return "wav" if "wav" in m else "mp4" if "mp4" in m else "ogg" if "ogg" in m else "webm"
