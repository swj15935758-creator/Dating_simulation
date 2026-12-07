"""음성·미디어 모듈 설정. 값은 모두 환경변수(.env)로 주입한다. 비밀키를 코드에 쓰지 않는다."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

from backend.core.config.voice_paths import CACHE, DATA, ROOT, SRC


# .env 자동 로드
try:
    from dotenv import load_dotenv
    load_dotenv(SRC / ".env", override=False)
    load_dotenv(ROOT / ".env", override=False)
except ImportError:
    pass


# 팀 공통 API 키 연동
if not os.getenv("OPENAI_API_KEY") and os.getenv("AI_API_KEY"):
    os.environ["OPENAI_API_KEY"] = os.environ["AI_API_KEY"]


def _env(name: str, default: str = "") -> str:
    return os.getenv(name, default).strip()


@dataclass(frozen=True)
class VoiceSettings:

    # 기본 음성 제공자
    provider: str = field(
        default_factory=lambda: _env("VOICE_PROVIDER", "openai")
    )

    # STT 제공자 선택 (openai / perso)
    stt_provider: str = field(
        default_factory=lambda: _env("STT_PROVIDER", "openai").lower()
    )

    # OpenAI API 설정
    openai_api_key: str = field(
        default_factory=lambda: _env("OPENAI_API_KEY") or _env("AI_API_KEY")
    )

    stt_model: str = field(
        default_factory=lambda: _env("STT_MODEL", "gpt-transcribe")
    )

    tts_model: str = field(
        default_factory=lambda: _env("TTS_MODEL", "gpt-4o-mini-tts")
    )

    # STT 도메인 키워드 설정
    stt_keywords: bool = field(
        default_factory=lambda: _env("STT_KEYWORDS", "on").lower()
        in ("1", "on", "true", "yes")
    )

    tts_format: str = "mp3"
    # 디버그: STT에 보낸 마지막 녹음을 samples/stt_debug/ 에 저장 (기본 off — 녹음 원본은 보관하지 않음)
    stt_debug_save: bool = field(default_factory=lambda: _env("STT_DEBUG_SAVE", "off").lower() in ("1", "on", "true", "yes"))

    # 캐릭터 목소리(TTS) 서비스: openai(기본) | typecast. STT는 항상 OpenAI
    #   typecast: characters.json 에 typecast_voice_id 가 있는 캐릭터만 타입캐스트, 실패하면 OpenAI로 자동 대체
    tts_provider: str = field(default_factory=lambda: _env("TTS_PROVIDER", "openai").lower())
    typecast_api_key: str = field(default_factory=lambda: _env("TYPECAST_API_KEY"))
    typecast_model: str = field(default_factory=lambda: _env("TYPECAST_MODEL", "ssfm-v30"))
    typecast_emotion: str = field(default_factory=lambda: _env("TYPECAST_EMOTION", "auto").lower())  # auto|smart|preset
    typecast_base_url: str = field(default_factory=lambda: _env("TYPECAST_BASE_URL", "https://api.typecast.ai"))

    # Perso API 설정
    perso_api_key: str = field(
        default_factory=lambda: _env("PERSO_API_KEY")
    )

    perso_base_url: str = field(
        default_factory=lambda: _env(
            "PERSO_BASE_URL", "https://api.perso.ai"
        )
    )

    perso_media_url: str = "https://portal-media.perso.ai"

    perso_space_seq: str = field(
        default_factory=lambda: _env("PERSO_SPACE_SEQ")
    )

    # 지원 언어: 한국어, 영어
    supported_langs: tuple[str, ...] = ("ko", "en")
    default_lang: str = "ko"

    # 입력 음성 검사 기준
    min_audio_sec: float = 0.3
    max_audio_sec: float = 30.0
    silence_rms: float = 0.003
    no_speech_prob_max: float = 0.6
    max_utterance_chars: int = 200

    # 외부 API 안정성
    api_timeout_sec: float = 20.0
    max_retries: int = 2

    # 파일 경로
    tts_cache_dir: Path = CACHE / "tts"
    data_dir: Path = DATA
    assets_dir: Path = SRC / "frontend"

    @property
    def use_mock(self) -> bool:
        return self.provider == "mock"


settings = VoiceSettings()