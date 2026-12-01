"""한서윤(A_F)·한서준(A_M)·윤도현(B_M) 최종 목소리 후보 — 프로필 기반 말투 + 음높이 보정

사용:
    python -m tools.voice.gen_final_voices                    # 세 캐릭터 후보 모두 생성
    python -m tools.voice.gen_final_voices --only A_M          # 한 캐릭터만
    python -m tools.voice.gen_final_voices --only A_M --voices cedar --semitones -3

결과: assets/characters/<VID>/voice_candidates/greeting_<목소리>_<스타일>[_p1|_m1 …].mp3
      (p = 반음 올림, m = 반음 내림)
듣기: streamlit run tools/voice/scene_viewer.py → 캐릭터 선택 → 목소리 목록
확정: 고른 후보 이름을 알려주면 characters.json(목소리·말투·음높이)과 greeting_ko.mp3에 반영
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


import argparse
from pathlib import Path

from backend.core.voice_config import settings
from backend.integrations.voice.tts import pitch_shift


PLAN = {
    "A_F": {
        "name": "한서윤", "text": "안녕하세요. 저는 한서윤 입니다.", "style": "calm",
        "voices": ["shimmer", "coral", "marin", "sage"], "semitones": [-1, 1],
        "instructions": (
            "Calm, gentle and composed Korean woman in her late twenties with a soft, clear, mid-range voice. "
            "Speak slowly and carefully with short natural pauses, like someone who chooses words thoughtfully. "
            "Sincere and polite with a faint, quiet warmth; emotion is restrained and understated, "
            "slightly reserved at first meeting. Never bubbly, never cold."
        ),
    },
    "A_M": {
        "name": "한서준", "text": "안녕하세요. 저는 한서준 입니다.", "style": "deep",
        "voices": ["cedar", "ash", "onyx"], "semitones": [-1, -2],
        "instructions": (
            "Calm, steady Korean man in his late twenties with a low, warm, resonant voice. "
            "Speak slowly and deliberately, a little curt but sincere, with few words and a reserved, quiet confidence. "
            "Even tone, minimal emotional ups and downs, trustworthy and grounded. Never cheerful or theatrical."
        ),
    },
    "B_M": {
        "name": "윤도현", "text": "안녕하세요. 저는 윤도현입니다.", "style": "playful",
        "voices": ["verse", "echo", "ballad", "alloy"], "semitones": [1],
        "instructions": (
            "Playful, easygoing Korean man in his late twenties with a bright, relaxed, friendly voice. "
            "Upbeat, slightly quick rhythm with an audible grin and a light teasing charm, as if about to crack a joke. "
            "Casual and confident but polite at first meeting, lively lifts at phrase ends. "
            "Never loud, never over-the-top."
        ),
    },
}


def tag(semi: float) -> str:
    return f"_p{semi:g}" if semi > 0 else f"_m{-semi:g}"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", nargs="+", choices=list(PLAN))
    ap.add_argument("--voices", nargs="+", help="--only 와 함께: 목소리 지정")
    ap.add_argument("--semitones", nargs="+", type=float, help="--only 와 함께: 음높이(반음) 지정, 음수=낮춤")
    a = ap.parse_args()
    if settings.use_mock:
        raise SystemExit("OPENAI_API_KEY가 없거나 VOICE_PROVIDER=mock 입니다. .env를 확인하세요.")
    from openai import OpenAI

    client = OpenAI(api_key=settings.openai_api_key, timeout=settings.api_timeout_sec)
    for vid in a.only or list(PLAN):
        p = PLAN[vid]
        voices = a.voices if (a.voices and a.only) else p["voices"]
        semis = a.semitones if (a.semitones and a.only) else p["semitones"]
        out = ASSETS / "characters" / vid / "voice_candidates"
        out.mkdir(parents=True, exist_ok=True)
        print(f"\n[{vid} {p['name']}] 스타일={p['style']} · 음높이 {semis}")
        for v in voices:
            base = out / f"greeting_{v}_{p['style']}.mp3"
            try:
                r = client.audio.speech.create(model=settings.tts_model, voice=v, input=p["text"],
                                               instructions=p["instructions"], response_format="mp3")
                base.write_bytes(r.content)
            except Exception as e:  # noqa: BLE001
                print(f"  {v:8} 실패: {type(e).__name__}: {str(e)[:120]}")
                continue
            made = [base.name]
            for s in semis:
                dst = out / f"greeting_{v}_{p['style']}{tag(s)}.mp3"
                dst.write_bytes(pitch_shift(base.read_bytes(), s))
                made.append(dst.name)
            print(f"  {v:8} → " + ", ".join(made))
    print("\n듣기: streamlit run tools/voice/scene_viewer.py")


if __name__ == "__main__":
    main()
