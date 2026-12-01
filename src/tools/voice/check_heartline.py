"""팀 점수 코드(HEARTLINE) 연결 점검

사용:  python -m tools.voice.check_heartline
- 필요한 파일이 모두 있는지
- 실제로 import 되는지(빠진 모듈 이름 표시)
- XGBoost 점수 서버(SCORE_API_URL, 기본 http://127.0.0.1:8765)가 켜져 있는지
"""
from __future__ import annotations

import sys as _sys
from pathlib import Path as _Path

_SRC = str(_Path(__file__).resolve().parents[2])   # .../src  (python src/tools/voice/xxx.py, streamlit run 둘 다 지원)
if _SRC not in _sys.path:
    _sys.path.insert(0, _SRC)
from backend.core.voice_paths import ASSETS, DATA, DOCS, REPORTS, RESULTS, ROOT, SAMPLES  # noqa: F401  # noqa: E402


import importlib
import sys
import traceback

from tools.voice.sim.backends import find_heartline_root

NEED = ["config/characters.py", "config/settings.py", "config/episodes.py",
        "core/game_manager.py", "core/episode_manager.py", "core/conversation_manager.py",
        "services/llm_service.py", "services/score_service.py", "prompts/prompt_builder.py"]


def main() -> None:
    root = find_heartline_root()
    print(f"팀 코드 위치: {root or '찾지 못함 (.env의 HEARTLINE_ROOT 확인)'}")
    if not root:
        return
    missing = [f for f in NEED if not (root / f).exists()]
    for f in NEED:
        print(f"  {'OK ' if f not in missing else '없음'} {f}")
    if str(root) not in sys.path:
        sys.path.insert(0, str(root))
    ok = True
    for m in ["config.characters", "core.game_manager", "core.episode_manager", "core.conversation_manager"]:
        try:
            importlib.import_module(m)
            print(f"  import OK  {m}")
        except Exception as e:  # noqa: BLE001
            ok = False
            print(f"  import 실패 {m}: {type(e).__name__}: {e}")
            print("    " + traceback.format_exc().strip().splitlines()[-1])
    try:
        from config.settings import SCORE_API_URL
        from services.score_service import check_score_server
        up = check_score_server()
        print(f"\n점수 서버 {SCORE_API_URL}: {'실행 중 ✅' if up else '응답 없음 ❌ (score_server_xgboost.py 실행 필요)'}")
        ok = ok and up
    except Exception as e:  # noqa: BLE001
        ok = False
        print(f"\n점수 서버 확인 불가: {type(e).__name__}: {e}")
    print("\n결과:", "연결 준비 완료 — streamlit run scripts/sim_app.py" if ok else "위의 '없음/실패/❌' 항목을 해결하세요")


if __name__ == "__main__":
    main()
