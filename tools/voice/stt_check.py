"""STT 점검: 음성 파일 하나를 게임과 똑같은 경로(사전검사 → OpenAI STT → 후처리)로 인식해 결과·원인을 보여준다.

사용 (저장소 최상위, .venv 켠 상태):
  python -m tools.voice.stt_check                                  # 기본: 한서윤 인사말 파일로 점검 ("안녕하세요. 저는 한서윤 입니다.")
  python -m tools.voice.stt_check 녹음파일.wav --lang ko
"""
from __future__ import annotations

import sys as _sys
from pathlib import Path as _Path

_HERE = _Path(__file__).resolve()
_ROOT = next(p for p in _HERE.parents if (p / "src" / "backend").is_dir())
for _p in (str(_ROOT / "src"), str(_ROOT)):
    if _p not in _sys.path:
        _sys.path.insert(0, _p)

import argparse  # noqa: E402
import time  # noqa: E402

from backend.core.config.voice_config import settings  # noqa: E402
from backend.core.config.voice_errors import VoiceMediaError  # noqa: E402
from backend.integrations.voice.stt import STTEngine  # noqa: E402
from backend.services.voice import audio_check  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser(description="STT 점검")
    ap.add_argument("file", nargs="?", default=str(_ROOT / "src" / "frontend" / "assets" / "characters" / "A_F" / "greeting_ko.mp3"))
    ap.add_argument("--lang", default="ko")
    a = ap.parse_args()
    f = _Path(a.file)
    if not f.exists():
        raise SystemExit(f"파일 없음: {f}")
    data = f.read_bytes()

    print(f"설정: VOICE_PROVIDER={settings.provider}  STT_MODEL={settings.stt_model}  "
          f"키워드 힌트={'on' if settings.stt_keywords else 'off'}  OpenAI 키={'있음' if settings.openai_api_key else '없음'}")
    print(f"ffmpeg: {audio_check.find_ffmpeg() or '없음 (wav 외 형식은 분석 불가)'}")
    try:
        st = audio_check.analyze(data)
        print(f"녹음: {st.duration_sec:.2f}초  소리 크기(rms)={st.rms:.4f} (무음 기준 {settings.silence_rms})  최대={st.peak:.2f}")
    except Exception as e:  # noqa: BLE001
        print(f"녹음 분석 실패: {type(e).__name__}: {e}")

    t0 = time.time()
    try:
        r = STTEngine().transcribe(data, a.lang, f.name)
        print(f"\n✅ 인식 성공 ({time.time() - t0:.1f}초): {r.text}")
        if r.warnings:
            print(f"   경고: {r.warnings}")
    except VoiceMediaError as e:
        print(f"\n❌ 인식 실패: {e.code}\n   화면 안내: {e.spec.user_message}\n   상세: {e.detail}")


if __name__ == "__main__":
    main()
