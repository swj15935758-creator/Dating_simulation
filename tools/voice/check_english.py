"""영어 동작 확인: 네 캐릭터의 영어 TTS → 다시 STT로 받아써서 정확도 측정

실제 게임과 같은 경로(TTSEngine·STTEngine, characters.json의 목소리·말투·음높이)를 그대로 사용합니다.

사용:
    python -m tools.voice.check_english
    python -m tools.voice.check_english --only B_F

결과: samples/en_check/<VID>_<번호>.mp3  (더블클릭해 듣기)
      reports/07_영어_동작확인.md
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
import re
import time
from datetime import datetime
from pathlib import Path

from backend.services.voice.characters import variants
from backend.core.voice_config import settings
from backend.integrations.voice.stt import STTEngine
from backend.integrations.voice.tts import TTSEngine
from tools.voice.eval_common import wer as _wer

_CONTRACT = {"wanna": "want to", "gonna": "going to", "gotta": "got to"}


def wer(ref: str, hyp: str) -> float:
    """이름 하이픈(Seo-jun/Seojun)·구어 축약(wanna)은 같은 말로 보고 계산"""
    def norm(x: str) -> str:
        x = x.lower().replace("-", "")
        for k, v in _CONTRACT.items():
            x = re.sub(rf"\b{k}\b", v, x)
        return x
    return _wer(norm(ref), norm(hyp))


LINES = {
    "A_F": ["Hi, I'm Han Seo-yun. It's nice to meet you.",
            "I like quiet cafes and reading. What kind of books do you enjoy?"],
    "A_M": ["Hi, I'm Han Seo-jun. It's nice to meet you.",
            "I remember you said you like horror movies. I booked one for today."],
    "B_F": ["Hi, I'm Yoon Ha-rin. It's so nice to meet you!",
            "Let's try something new today. How about a walk along the stream?"],
    "B_M": ["Hi, I'm Yoon Do-hyun. Nice to meet you!",
            "You seem fun. Want to grab a craft beer after this?"],
}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", nargs="+", choices=list(LINES))
    a = ap.parse_args()
    if settings.use_mock:
        raise SystemExit("OPENAI_API_KEY가 없거나 VOICE_PROVIDER=mock 입니다. .env를 확인하세요.")

    tts, stt = TTSEngine(), STTEngine()
    out = SAMPLES / "en_check"
    out.mkdir(parents=True, exist_ok=True)
    rows = []
    for vid in a.only or list(LINES):
        v = variants()[vid]
        for i, text in enumerate(LINES[vid], 1):
            cached = tts._cache_path(text, v.voice, "en", v.tts_instructions, v.pitch_semitones)
            if cached.exists():  # 매번 새로 생성해 현재 상태를 확인
                cached.unlink()
            t0 = time.perf_counter()
            r = tts.synthesize(text, vid, "en")
            t_tts = (time.perf_counter() - t0) * 1000
            if not r.ok:
                rows.append((vid, v.name, v.voice, v.pitch_semitones, i, text, "-", "-", f"TTS 실패 {r.error_code}", "-"))
                print(f"{vid} #{i} TTS 실패: {r.error_code}")
                continue
            f = out / f"{vid}_{i}.mp3"
            f.write_bytes(r.audio)
            try:
                hyp = stt.transcribe(r.audio, "en", filename=f.name).text
                err = f"{wer(text, hyp) * 100:.1f}%"
            except Exception as e:  # noqa: BLE001
                hyp, err = f"STT 실패: {getattr(e, 'code', type(e).__name__)}", "-"
            ok = "OK" if err != "-" and float(err.rstrip("%")) <= 10 else "확인 필요"
            rows.append((vid, v.name, v.voice, v.pitch_semitones, i, text, hyp, err, ok, f"{t_tts:.0f}ms"))
            print(f"{vid} #{i} {ok:6} WER {err:>6} | {hyp}")

    rep = REPORTS / "07_영어_동작확인.md"
    rep.parent.mkdir(exist_ok=True)
    L = ["# 영어 동작 확인 (TTS → STT 왕복)", "",
         f"- 실행: {datetime.now():%Y-%m-%d %H:%M} · TTS `{settings.tts_model}` · STT `{settings.stt_model}`",
         "- 판정: 단어 오류율(WER) 10% 이하면 OK. 고유명사(이름) 철자 차이는 오류로 잡힐 수 있음", "",
         "| 버전 | 이름 | 목소리 | 음높이 | # | 원문 | STT 결과 | WER | 판정 | TTS 지연 |",
         "|---|---|---|---|---|---|---|---|---|---|"]
    L += ["| " + " | ".join(str(x) for x in r) + " |" for r in rows]
    L += ["", "듣기: samples/en_check/ 폴더의 mp3 파일"]
    rep.write_text("\n".join(L) + "\n", encoding="utf-8")
    n_ok = sum(r[8] == "OK" for r in rows)
    print(f"\n{n_ok}/{len(rows)} OK · 보고서: {rep.relative_to(ROOT)} · 음성: {out.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
