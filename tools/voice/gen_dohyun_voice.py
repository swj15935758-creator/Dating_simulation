"""윤도현(B_M) 목소리 후보 — ① 느긋·능청 + ② 허스키·장난, 사람 목소리처럼 자연스럽게

사용:
    python -m tools.voice.gen_dohyun_voice                        # 후보 생성 (목소리 5종 × 음높이 3단계)
    python -m tools.voice.gen_dohyun_voice --pick verse_laidback_m1
        → characters.json(목소리·말투·음높이) + greeting_ko.mp3 에 바로 반영 (이전 인사말은 greeting_ko_prev.mp3)

결과: assets/characters/B_M/voice_candidates/greeting_<목소리>_laidback[_m1|_m2].mp3
듣기: streamlit run tools/voice/scene_viewer.py → TypeB · M → 목소리 목록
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
import json
import shutil
from pathlib import Path

from backend.core.voice_config import settings
from backend.services.voice.emotion import emotion_instructions
from backend.integrations.voice.tts import pitch_shift

VID = "B_M"
TEXT = "안녕하세요. 저는 윤도현입니다."
OUT = ASSETS / "characters" / VID / "voice_candidates"
VOICES = ["verse", "ash", "ballad", "echo", "cedar"]
SEMITONES = [-1, -2]
STYLE = "laidback"

INSTRUCTIONS = (
    "A relaxed, easygoing Korean man in his late twenties talking casually to someone he just met at a cafe. "
    "Voice: low and slightly husky, a little raspy, warm. "
    "Delivery: unhurried and laid-back, words come out effortlessly; casually tosses out playful remarks as if they don't matter, "
    "with a mischievous half-smile and a hint of holding back a laugh. Sentence endings drift and trail off a little lazily. "
    "Rhythm: mostly slow and loose, sometimes short clipped phrases for comic timing. "
    "Sound like a REAL PERSON, not an announcer or voice assistant: natural breaths, tiny hesitations, slightly uneven pacing, "
    "relaxed mouth, conversational and intimate rather than projected. Never overly bright, never theatrical, never robotic."
)


def tag(semi: float) -> str:
    return "" if not semi else (f"_p{semi:g}" if semi > 0 else f"_m{-semi:g}")


def generate() -> None:
    if settings.use_mock:
        raise SystemExit("OPENAI_API_KEY가 없거나 VOICE_PROVIDER=mock 입니다. .env를 확인하세요.")
    from openai import OpenAI
    client = OpenAI(api_key=settings.openai_api_key, timeout=settings.api_timeout_sec)
    OUT.mkdir(parents=True, exist_ok=True)
    full = f"{INSTRUCTIONS} {emotion_instructions(TEXT, 'B', 20)}"
    for v in VOICES:
        base = OUT / f"greeting_{v}_{STYLE}.mp3"
        try:
            r = client.audio.speech.create(model=settings.tts_model, voice=v, input=TEXT,
                                           instructions=full, response_format="mp3")
            base.write_bytes(r.content)
        except Exception as e:  # noqa: BLE001
            print(f"{v:8} 실패: {type(e).__name__}: {str(e)[:120]}")
            continue
        made = [base.name]
        for s in SEMITONES:
            dst = OUT / f"greeting_{v}_{STYLE}{tag(s)}.mp3"
            dst.write_bytes(pitch_shift(base.read_bytes(), s))
            made.append(dst.name)
        print(f"{v:8} → " + ", ".join(made))
    print(f"\n저장: {OUT.relative_to(ROOT)}  → 마음에 드는 이름으로: python -m tools.voice.gen_dohyun_voice --pick <예: verse_laidback_m1>")


def pick(name: str) -> None:
    src = OUT / f"greeting_{name}.mp3"
    if not src.exists():
        raise SystemExit(f"후보 파일 없음: {src}")
    voice = name.split("_")[0]
    semi = 0.0
    if name.endswith(("_m1", "_m2", "_m3")):
        semi = -float(name[-1])
    elif name[-3:-1] == "_p":
        semi = float(name[-1])
    # 1) characters.json
    p = settings.data_dir / "characters.json"
    d = json.loads(p.read_text(encoding="utf-8"))
    for t in d["types"]:
        for v in t["variants"]:
            if v["variant_id"] == VID:
                v["openai_voice"] = voice
                v["tts_instructions"] = INSTRUCTIONS
                v["pitch_semitones"] = semi
                v["voice_note"] = f"12/01 확정: {voice} + 느긋·능청·허스키 말투, 음높이 {semi:+g}반음 (greeting_{name})"
    p.write_text(json.dumps(d, ensure_ascii=False, indent=2), encoding="utf-8")
    # 2) 인사말 확정본
    dst = ASSETS / "characters" / VID / "greeting_ko.mp3"
    prev = dst.with_name("greeting_ko_prev.mp3")
    if dst.exists() and not prev.exists():
        shutil.copy2(dst, prev)
    shutil.copy2(src, dst)
    print(f"윤도현 확정: {voice}, 음높이 {semi:+g}반음 → characters.json, {dst.relative_to(ROOT)}")
    print("시뮬레이터를 다시 시작하면 게임 중 대사도 이 목소리로 나옵니다.")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--pick", help="확정할 후보 이름, 예: verse_laidback_m1")
    a = ap.parse_args()
    pick(a.pick) if a.pick else generate()


if __name__ == "__main__":
    main()
