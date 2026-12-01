import sys
from pathlib import Path

SRC = Path(__file__).resolve().parents[2] / "src"     # 팀 저장소: src 를 기준으로 import (backend.*, tools.*)
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))
import os

# 테스트는 항상 mock: .env에 실제 키가 있어도 API를 호출하지 않도록 import 전에 고정 (실제 환경변수가 .env보다 우선)
os.environ["VOICE_PROVIDER"] = "mock"
os.environ["OPENAI_API_KEY"] = ""
os.environ["PERSO_API_KEY"] = ""

import io
import wave
from dataclasses import replace

import numpy as np
import pytest

from backend.core.voice_config import settings


def make_wav(seconds=1.5, amp=0.2, sr=16000) -> bytes:
    t = np.linspace(0, seconds, int(sr * seconds), endpoint=False)
    pcm = (amp * np.sin(2 * np.pi * 220 * t) * 32767).astype(np.int16)
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1), w.setsampwidth(2), w.setframerate(sr), w.writeframes(pcm.tobytes())
    return buf.getvalue()


@pytest.fixture
def cfg(tmp_path):
    return replace(settings, provider="mock", openai_api_key="", tts_cache_dir=tmp_path / "tts",
                   perso_api_key="pk_test", perso_space_seq="", max_retries=2)


@pytest.fixture
def speech():
    return make_wav()
