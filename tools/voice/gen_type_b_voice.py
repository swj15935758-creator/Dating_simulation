"""TYPE_B(즉흥형) 인사 음성 후보 생성 — D04 목소리 투표용

사용:
    python -m tools.voice.gen_type_b_voice            # 후보 6개 생성 (여 3 + 남 3)
    python -m tools.voice.gen_type_b_voice --pick B_F=nova B_M=verse
                                                  # 투표 결과 확정 → greeting_ko.mp3로 복사

결과:
    assets/characters/B_F/voice_candidates/greeting_<voice>.mp3
    assets/characters/B_M/voice_candidates/greeting_<voice>.mp3
    reports/06_TypeB_목소리후보.md  (청취·투표표)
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
import shutil
import time
from datetime import datetime
from pathlib import Path

from backend.core.voice_config import settings


# characters.json 기준: B_F(여) = 윤하린, B_M(남) = 윤도현
LINES = {
    "B_F": ("윤하린", "안녕하세요. 저는 윤하린입니다."),
    "B_M": ("윤도현", "안녕하세요. 저는 윤도현입니다."),
}
CANDIDATES = {
    "B_F": ["nova", "sage", "alloy"],
    "B_M": ["echo", "verse", "ballad"],
}
# 캐릭터 프로필(즉흥형): 발랄·장난스러움·능글맞음, 빠르게 친해지는 밝은 말투
INSTRUCTIONS = (
    "Bright, playful and friendly Korean speaker in their late twenties. "
    "Upbeat, slightly quick pace with a clear smile in the voice and a light, teasing charm. "
    "Energetic and expressive but natural and relaxed, never shouting or childish. "
    "Casual-friendly first-meeting tone while staying polite."
)


def out_dir(vid: str) -> Path:
    return ASSETS / "characters" / vid / "voice_candidates"


def generate() -> None:
    if settings.use_mock:
        raise SystemExit("OPENAI_API_KEY가 없거나 VOICE_PROVIDER=mock 입니다. .env를 확인하세요.")
    from openai import OpenAI

    client = OpenAI(api_key=settings.openai_api_key, timeout=settings.api_timeout_sec)
    rows = []
    for vid, voices in CANDIDATES.items():
        name, text = LINES[vid]
        out_dir(vid).mkdir(parents=True, exist_ok=True)
        for voice in voices:
            path = out_dir(vid) / f"greeting_{voice}.mp3"
            t0 = time.perf_counter()
            try:
                r = client.audio.speech.create(model=settings.tts_model, voice=voice, input=text,
                                               instructions=INSTRUCTIONS, response_format="mp3")
                path.write_bytes(r.content)
                status = f"OK {len(r.content):,} bytes"
            except Exception as e:  # noqa: BLE001
                status = f"실패: {type(e).__name__}: {str(e)[:120]}"
            ms = (time.perf_counter() - t0) * 1000
            print(f"{vid} {name} {voice:8} {status} ({ms:.0f}ms)")
            rows.append((vid, name, voice, path.relative_to(ROOT).as_posix() if path.exists() else "-", status))

    rep = REPORTS / "06_TypeB_목소리후보.md"
    rep.parent.mkdir(exist_ok=True)
    L = [
        "# TYPE_B(즉흥형) 목소리 후보 — 청취·투표",
        "",
        f"- 생성: {datetime.now():%Y-%m-%d %H:%M} · 모델 `{settings.tts_model}`",
        f"- 말투 지시: {INSTRUCTIONS}",
        "- 기준: 캐릭터 이미지(발랄·장난스러움·능글맞음)와 어울림 1~5점, 발음 1~5점. 평가자별로 열을 추가",
        "",
        "| 버전 | 이름 | 목소리 | 파일 | 어울림(1-5) | 발음(1-5) | 의견 |",
        "|---|---|---|---|---|---|---|",
    ]
    L += [f"| {v} | {n} | {vo} | `{p}` |  |  |  |" for v, n, vo, p, _ in rows]
    L += ["", "확정: `python -m tools.voice.gen_type_b_voice --pick B_F=<목소리> B_M=<목소리>` → characters.json의 openai_voice도 같은 값으로 수정"]
    rep.write_text("\n".join(L) + "\n", encoding="utf-8")
    print(f"\n청취·투표표: {rep.relative_to(ROOT)}")


def pick(choices: list[str]) -> None:
    for c in choices:
        vid, voice = c.split("=", 1)
        src = out_dir(vid) / f"greeting_{voice}.mp3"
        if not src.exists():
            raise SystemExit(f"후보 파일 없음: {src}")
        dst = ASSETS / "characters" / vid / "greeting_ko.mp3"
        shutil.copy2(src, dst)
        print(f"{vid} 확정: {voice} → {dst.relative_to(ROOT)}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--pick", nargs="+", metavar="VID=VOICE", help="투표 결과 확정, 예: B_F=nova B_M=verse")
    a = ap.parse_args()
    pick(a.pick) if a.pick else generate()


if __name__ == "__main__":
    main()
