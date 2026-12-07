"""음성·미디어 모듈의 경로 (저장소 구조 기준)

저장소/
├─ src/backend/core/config/data/      ← DATA: characters.json 등 음성 설정 데이터
├─ src/frontend/assets/        ← ASSETS: 캐릭터 이미지·인사말·배경음
├─ docs/voice_media/           ← DOCS, REPORTS(평가 보고서)
├─ samples/  results/  .cache/ ← 녹음·실험 결과·TTS 캐시 (git에 올리지 않음)
"""
from pathlib import Path

SRC = Path(__file__).resolve().parents[3]          # .../src
ROOT = SRC.parent                                  # 저장소 최상위
DATA = SRC / "backend" / "core" / "config" / "data"
ASSETS = SRC / "frontend" / "assets"
DOCS = ROOT / "docs" / "voice_media"
REPORTS = DOCS / "reports"
SAMPLES = ROOT / "samples"
RESULTS = ROOT / "results"
CACHE = ROOT / ".cache"
