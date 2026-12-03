"""음성·미디어 모듈 설정. 값은 모두 환경변수(.env)로 주입한다. 비밀키를 코드에 쓰지 않는다."""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

from backend.core.config.voice_paths import CACHE, DATA, ROOT, SRC

# .env 자동 로드: src/.env(팀 공통) → 저장소 최상위 .env. 이미 설정된 OS 환경변수가 있으면 그쪽이 우선
try:
    from dotenv import load_dotenv
    load_dotenv(SRC / ".env", override=False)
    load_dotenv(ROOT / ".env", override=False)
except ImportError:  # python-dotenv 미설치 시 OS 환경변수만 사용
    pass

# 팀 공통 .env 는 키 이름이 AI_API_KEY → 음성 모듈·팀 대화 코드(OPENAI_API_KEY)에서 같이 쓰도록 연결
if not os.getenv("OPENAI_API_KEY") and os.getenv("AI_API_KEY"):
    os.environ["OPENAI_API_KEY"] = os.environ["AI_API_KEY"]


def _env(name: str, default: str = "") -> str:
    return os.getenv(name, default).strip()


@dataclass(frozen=True)
class VoiceSettings:
    # provider: "openai" = 실 API, "mock" = 키 없이 개발·테스트
    provider: str = field(default_factory=lambda: _env("VOICE_PROVIDER", "openai"))
    openai_api_key: str = field(default_factory=lambda: _env("OPENAI_API_KEY") or _env("AI_API_KEY"))
    stt_model: str = field(default_factory=lambda: _env("STT_MODEL", "gpt-transcribe"))
    tts_model: str = field(default_factory=lambda: _env("TTS_MODEL", "gpt-4o-mini-tts"))
    # gpt-transcribe에 게임 도메인 단어집(keyword_synonyms.json)을 키워드 힌트로 전달할지. 1단계 평가에서 +kw가 우세하면 on
    stt_keywords: bool = field(default_factory=lambda: _env("STT_KEYWORDS", "on").lower() in ("1", "on", "true", "yes"))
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

    perso_api_key: str = field(default_factory=lambda: _env("PERSO_API_KEY"))
    perso_base_url: str = field(default_factory=lambda: _env("PERSO_BASE_URL", "https://api.perso.ai"))
    perso_media_url: str = "https://portal-media.perso.ai"
    perso_space_seq: str = field(default_factory=lambda: _env("PERSO_SPACE_SEQ"))

    # 지원 언어: 한국어·영어 (2026-11-26 변경 확정, 중국어·일본어 제외)
    supported_langs: tuple[str, ...] = ("ko", "en")
    default_lang: str = "ko"

    # 입력 음성 검사 기준(D02-5 예외표와 동일 값)
    min_audio_sec: float = 0.6
    max_audio_sec: float = 30.0
    silence_rms: float = 0.008      # 정규화 RMS. 이하이면 무음
    no_speech_prob_max: float = 0.6 # Whisper 세그먼트 무음 확률 상한
    max_utterance_chars: int = 200  # EP-012 발화 길이 제한 기본값

    # 외부 API 안정성(D09-5)
    api_timeout_sec: float = 20.0
    max_retries: int = 2           # 최초 1회 + 재시도 2회. 무한 재시도 금지
    tts_cache_dir: Path = CACHE / "tts"

    data_dir: Path = DATA
    assets_dir: Path = SRC / "frontend"   # characters.json 의 "assets/..." 경로 기준

    @property
    def use_mock(self) -> bool:
        return self.provider == "mock"


settings = VoiceSettings()
