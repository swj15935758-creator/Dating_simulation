import os
from pathlib import Path

import psycopg
from dotenv import load_dotenv


# 프로젝트 최상위 경로 설정
BASE_DIR = Path(__file__).resolve().parents[2]

# .env 파일 불러오기
load_dotenv(BASE_DIR / ".env")


# PostgreSQL 연결 함수
def get_connection():
    database_url = os.getenv("DATABASE_URL")

    if not database_url:
        raise ValueError("DATABASE_URL이 설정되지 않았습니다.")

    return psycopg.connect(database_url)