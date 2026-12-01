"""팀 AI 코드 및 로컬 점수 모델 점검. python -m tools.voice.check_heartline"""
import sys
import importlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'src'))


def main():
    modules = ('backend.score.config.characters', 'backend.score.config.episodes',
               'backend.score.core.game_manager', 'backend.score.core.episode_manager',
               'backend.score.core.conversation_manager', 'backend.services.llm_service',
               'backend.services.score_service')
    ok = True
    for name in modules:
        try:
            importlib.import_module(name)
            print('OK', name)
        except Exception as exc:
            ok = False
            print('FAIL', name, type(exc).__name__)
    from backend.services.score_service import check_score_server
    ready = check_score_server()
    print('XGBoost local models:', 'OK' if ready else 'FAIL')
    return 0 if ok and ready else 1


if __name__ == '__main__':
    raise SystemExit(main())
