import os
from pathlib import Path
from dotenv import load_dotenv

# src 폴더 경로
BASE_DIR = Path(__file__).resolve().parents[3]

# src/.env 로드
load_dotenv(BASE_DIR / ".env")
load_dotenv(BASE_DIR.parent / ".env")

# API 설정
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY") or os.getenv("AI_API_KEY")
OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-4.1-mini")

SCORE_API_URL = os.getenv(
    "SCORE_API_URL",
    "http://127.0.0.1:8765"
)

# 게임 기본 설정
INITIAL_AFFECTION = 20
INITIAL_TRUST = 20

MAX_SCORE = 100
MIN_SCORE = 0

TOTAL_EPISODES = 3
TURNS_PER_EPISODE = 5
TOTAL_TURNS = TOTAL_EPISODES * TURNS_PER_EPISODE

# 턴당 점수 변화 제한
MIN_SCORE_CHANGE = -10
MAX_SCORE_CHANGE = 10

# 최종 엔딩 기준
# 호감도와 신뢰도의 평균 점수로 판정
ENDING_THRESHOLDS = {
    "연인 엔딩": 70,
    "썸 엔딩": 55,
    "친구 엔딩": 35,
    "남남 엔딩": 0
}