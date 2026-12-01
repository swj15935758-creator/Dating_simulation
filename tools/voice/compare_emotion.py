"""감정·억양 적용 전후 비교 음성 만들기

사용:  python -m tools.voice.compare_emotion
결과:  samples/emotion_check/<캐릭터>_<번호>_flat.mp3 (기존) / _expressive.mp3 (감정 적용)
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


from pathlib import Path

from backend.services.voice.emotion import detect_emotion
from backend.integrations.voice.tts import TTSEngine

LINES = [
    "어머, 정말요? 저도 그 영화 진짜 좋아해요!",
    "오늘 늦어서 미안해요. 많이 기다렸죠?",
    "주말에는 보통 뭐 하면서 보내세요?",
    "ㅎㅎ 그런 말 들으니까 좀 쑥스럽네요.",
]


def main() -> None:
    tts = TTSEngine()
    out = SAMPLES / "emotion_check"
    out.mkdir(parents=True, exist_ok=True)
    for vid in ("A_F", "A_M", "B_F", "B_M"):
        for i, line in enumerate(LINES, 1):
            for tag, expressive in (("flat", False), ("expressive", True)):
                r = tts.synthesize(line, vid, "ko", affinity=50, expressive=expressive)
                if r.ok:
                    (out / f"{vid}_{i}_{tag}.mp3").write_bytes(r.audio)
            print(f"{vid} #{i} [{detect_emotion(line)}] {line}")
    print(f"\n비교 음성: {out.relative_to(ROOT)} (_flat = 기존, _expressive = 감정 적용)")


if __name__ == "__main__":
    main()
