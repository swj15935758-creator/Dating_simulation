"""캐릭터 4명의 인사말(greeting_ko.mp3)을 감정·억양 적용 버전으로 다시 만들기

- 확정된 목소리·말투·음높이(characters.json)를 그대로 쓰고, app.voice.emotion의 억양 지시를 더한다
- 첫 만남이라 관계 단계는 '알아가는 중'(호감도 20)으로 적용
- 기존 파일은 greeting_ko_prev.mp3로 보관(한 번만)

사용:  python -m tools.voice.regen_greetings            # 4명 모두
       python -m tools.voice.regen_greetings --only B_F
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
from pathlib import Path

from backend.integrations.voice.tts import TTSEngine
from tools.voice.scene_preview import LINES



def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", nargs="+", choices=list(LINES))
    a = ap.parse_args()
    tts = TTSEngine()
    if tts.cfg.use_mock:
        raise SystemExit("OPENAI_API_KEY가 없거나 VOICE_PROVIDER=mock 입니다. .env를 확인하세요.")
    for vid in a.only or list(LINES):
        d = ASSETS / "characters" / vid
        d.mkdir(parents=True, exist_ok=True)
        cur, prev = d / "greeting_ko.mp3", d / "greeting_ko_prev.mp3"
        if cur.exists() and not prev.exists():
            shutil.copy2(cur, prev)
        r = tts.synthesize(LINES[vid], vid, "ko", affinity=20, expressive=True)
        if not r.ok:
            print(f"{vid} 실패: {r.error_code}")
            continue
        cur.write_bytes(r.audio)
        print(f"{vid} → {cur.relative_to(ROOT)} ({len(r.audio):,} bytes) · 이전 파일: {prev.name}")
    print("\n들어보기: streamlit run tools/voice/scene_viewer.py  (확정본이 새 인사말로 재생됩니다)")


if __name__ == "__main__":
    main()
