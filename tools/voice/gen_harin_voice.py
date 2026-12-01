"""윤하린(B_F) 목소리 후보 — 높고 통통 튀는 톤

방법 2가지를 함께 만들어 비교:
  ① 말투 지시: 밝고 높은 톤, 통통 튀는 리듬, 끝음 올리기 (TTS instructions)
  ② 음높이 올리기: ①의 결과를 속도는 그대로 두고 +2, +3반음 올림 (ffmpeg)

사용:
    python -m tools.voice.gen_harin_voice
    python -m tools.voice.gen_harin_voice --voices nova shimmer --semitones 2 4

    python -m tools.voice.gen_harin_voice --style bright      # 1차(밝은 톤)
    python -m tools.voice.gen_harin_voice --style cute        # 2차(더 높고 귀엽게)
결과: assets/characters/B_F/voice_candidates/greeting_<목소리>_<cute|bright>[_p4…].mp3
      → streamlit run tools/voice/scene_viewer.py 에서 윤하린 목소리 목록에 자동 표시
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
import subprocess
from pathlib import Path

from backend.services.voice.audio_check import _ffmpeg_env, find_ffmpeg
from backend.core.voice_config import settings

TEXT = "안녕하세요. 저는 윤하린입니다."
OUT = ASSETS / "characters" / "B_F" / "voice_candidates"

INSTRUCTIONS_BRIGHT = (
    "Young, bright and bubbly Korean woman in her mid-twenties. "
    "Speak with a noticeably higher pitch than usual and a bouncy, springy rhythm, like you are smiling widely. "
    "Lift the pitch at the end of each phrase playfully, e.g. '안녕하세요~!' with a cheerful upward lilt. "
    "Quick, light and energetic delivery with crisp syllables and lots of sparkle, cute and charming but natural, "
    "never shouting, never childish baby talk."
)
# 2차 요청: 더 높게, 더 귀엽게
INSTRUCTIONS_CUTE = (
    "Very cute, sweet and lively young Korean woman in her early twenties with a high, light, sparkling voice. "
    "Speak at a clearly high pitch with a sing-song, bouncy melody and a big bright smile you can hear. "
    "Stretch and lift the ends playfully and adorably: '안녕하세요~♪ 저는 윤하린이에요~!' style intonation, "
    "with a tiny giggly lightness. Soft, airy and charming, cheerful aegyo-like warmth, "
    "but still clear pronunciation and natural, not a cartoon or baby voice, never shouting."
)
# 3차: 부드럽고 달콤한 고음 (특정 인물 모사 아님 — 일반적인 음색 특징만 지정)
INSTRUCTIONS_SWEET = (
    "Sweet, soft and lovely young Korean woman in her twenties with a naturally high, clear and slightly airy voice. "
    "Gentle, warm and bright at the same time: speak with a soft smile, light breathiness and a delicate, "
    "slightly nasal sweetness. Moderately quick, bouncy little rhythm with soft upward lilts at phrase ends "
    "('안녕하세요~'), playful and adorable but calm and polite, never loud, never exaggerated or cartoonish."
)
STYLES = {"bright": INSTRUCTIONS_BRIGHT, "cute": INSTRUCTIONS_CUTE, "sweet": INSTRUCTIONS_SWEET}
DEFAULT_SEMITONES = {"bright": [2, 3], "cute": [4, 5, 6], "sweet": [2, 3, 4]}


def pitch_up(src: Path, dst: Path, semitones: float) -> None:
    """속도는 유지하고 음높이만 올림: asetrate로 올린 뒤 atempo로 길이 복원"""
    ff = find_ffmpeg()
    if not ff:
        raise SystemExit("ffmpeg 없음: python -m pip install imageio-ffmpeg")
    ratio = 2 ** (semitones / 12)
    sr = 24000  # OpenAI TTS mp3 출력 표본율
    fl = f"aresample={sr},asetrate={sr * ratio:.0f},aresample={sr},atempo={1 / ratio:.5f}"
    subprocess.run([ff, "-y", "-loglevel", "error", "-i", str(src), "-af", fl, "-c:a", "libmp3lame", "-q:a", "3",
                    str(dst)], check=True, env=_ffmpeg_env())


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--voices", nargs="+", default=["nova", "shimmer", "coral", "sage"])
    ap.add_argument("--style", choices=list(STYLES), default="sweet", help="bright(1차) | cute(2차) | sweet(3차, 부드럽고 달콤한 고음, 기본)")
    ap.add_argument("--semitones", nargs="+", type=float, default=None, help="기본: bright 2 3 / cute 4 5 6 / sweet 2 3 4")
    a = ap.parse_args()
    if settings.use_mock:
        raise SystemExit("OPENAI_API_KEY가 없거나 VOICE_PROVIDER=mock 입니다. .env를 확인하세요.")
    from openai import OpenAI

    client = OpenAI(api_key=settings.openai_api_key, timeout=settings.api_timeout_sec)
    OUT.mkdir(parents=True, exist_ok=True)
    for v in a.voices:
        base = OUT / f"greeting_{v}_{a.style}.mp3"
        try:
            r = client.audio.speech.create(model=settings.tts_model, voice=v, input=TEXT,
                                           instructions=STYLES[a.style], response_format="mp3")
            base.write_bytes(r.content)
        except Exception as e:  # noqa: BLE001
            print(f"{v:8} 실패: {type(e).__name__}: {str(e)[:120]}")
            continue
        made = [base.name]
        for s in a.semitones or DEFAULT_SEMITONES[a.style]:
            dst = OUT / f"greeting_{v}_{a.style}_p{s:g}.mp3"
            pitch_up(base, dst, s)
            made.append(dst.name)
        print(f"{v:8} → " + ", ".join(made))
    print(f"\n저장 위치: {OUT.relative_to(ROOT)}")
    print("듣기: streamlit run tools/voice/scene_viewer.py → TypeB · F 선택 → 목소리 목록에서 *_sweet / *_cute / *_bright 선택")


if __name__ == "__main__":
    main()
