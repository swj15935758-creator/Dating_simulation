"""VOICE-002 음성 인식.

녹음 → 사전검사 → 음성 정규화 → STT → 후처리
→ (UI에서 사용자 확인·수정, VOICE-003).

STT 제공자: OpenAI / Perso
.env의 STT_PROVIDER 설정에 따라 선택한다.

반환 텍스트는 '후보'일 뿐이다.
사용자가 확정한 텍스트만 AI 분석·점수로 넘어간다.
"""

from __future__ import annotations

import logging
import math
import re
from dataclasses import dataclass, field
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4

from backend.services.voice import audio_check
from backend.core.config.voice_config import (
    VoiceSettings,
    settings as default_settings
)
from backend.core.config.voice_errors import VoiceMediaError
from backend.integrations.voice.retry import call_with_retry
from backend.integrations.voice.perso import PersoClient

log = logging.getLogger("uvicorn.error")  # 서버 터미널에 바로 보이도록

# ==========================================
# 무음 및 잡음에서 발생하는 대표적인 환각 문구
# ==========================================
HALLUCINATION_PATTERNS = [
    r"시청해\s*주셔서\s*감사합니다",
    r"구독과\s*좋아요",
    r"MBC\s*뉴스",
    r"다음\s*영상에서\s*만나요",
    r"Thanks? for watching",
    r"please subscribe",
    r"ご視聴ありがとうございました",
    r"チャンネル登録",
    r"字幕由.*提供",
    r"请不吝点赞",
    r"订阅.*转发",
    r"明镜与点点",
]


# ==========================================
# STT 결과 데이터
# ==========================================
@dataclass
class STTResult:

    text: str
    lang: str
    duration_sec: float
    confidence: float | None
    needs_review: bool

    warnings: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:

        return self.__dict__.copy()


# ==========================================
# 게임 도메인 키워드
# ==========================================
def domain_keywords(lang: str) -> list[str]:
    """게임 도메인 단어집의 해당 언어 단어 전체를 반환한다."""

    import json
    from functools import lru_cache

    @lru_cache
    def _load(cfg_dir: str) -> dict:

        return json.loads(
            (Path(cfg_dir) / "keyword_synonyms.json")
            .read_text(encoding="utf-8")
        )

    from backend.core.config.voice_config import settings

    syn = _load(str(settings.data_dir))

    words = [
        w
        for c, vals in syn.items()
        if not c.startswith("_")
        for v in vals.values()
        for w in v.get(lang, [])
    ]

    return list(
        dict.fromkeys(words + character_names(lang))
    )


# ==========================================
# 캐릭터 이름 키워드
# ==========================================
def character_names(lang: str) -> list[str]:
    """캐릭터 이름도 키워드 힌트로 전달한다."""

    try:

        from backend.services.voice.characters import load_characters

        out = []

        for t in load_characters()["types"]:

            for v in t["variants"]:

                full = (
                    v.get("name_en")
                    if lang == "en"
                    else v.get("name")
                )

                if full:

                    given = (
                        full.split(" ", 1)[-1]
                        if lang == "en"
                        else full[1:]
                    )

                    out += [full, given]

        return out

    except Exception:

        return []


# ==========================================
# 언어 정규화
# ==========================================
def normalize_lang(
    lang: str | None,
    cfg: VoiceSettings
) -> str:

    lang = (lang or cfg.default_lang).lower()[:2]

    if lang not in cfg.supported_langs:

        raise VoiceMediaError(
            "V009_LANG_UNSUPPORTED",
            lang
        )

    return lang


# ==========================================
# 텍스트 후처리
# ==========================================
def _clean(text: str) -> str:

    return re.sub(r"\s+", " ", text).strip()


def _is_hallucination(text: str) -> bool:

    return any(
        re.search(p, text, flags=re.IGNORECASE)
        for p in HALLUCINATION_PATTERNS
    )


# ==========================================
# STT 엔진
# ==========================================
class STTEngine:

    def __init__(
        self,
        cfg: VoiceSettings = default_settings,
        client=None,
        mock_text: str = "저는 공포 영화를 제일 좋아해요."
    ):

        self.cfg = cfg
        self.mock_text = mock_text
        self._client = client

    # ==========================================
    # OpenAI 클라이언트
    # ==========================================
    @property
    def client(self):

        if self._client is None:

            from openai import OpenAI

            self._client = OpenAI(
                api_key=self.cfg.openai_api_key,
                timeout=self.cfg.api_timeout_sec,
                max_retries=0
            )

        return self._client

    # ==========================================
    # 음성 인식 처리
    # ==========================================
    def transcribe(
        self,
        audio: bytes,
        lang: str | None = None,
        filename: str = "speech.wav"
    ) -> STTResult:

        # 언어 검증
        lang = normalize_lang(lang, self.cfg)
        try:  # 녹음 앞부분 진단 → 서버 터미널 (첫마디 누락 원인 확인용)
            rep = audio_check.onset_report(audio)
            log.info("STT 녹음 %.1f초 | 목소리 시작 %s초 | 앞 3초 크기 %sdB(뒷부분 대비)",
                     rep["duration_sec"], rep["speech_start_sec"], rep["head_vs_rest_db"])
        except Exception:  # noqa: BLE001
            pass
        self._debug_save(audio, "last_raw" + (".wav" if audio[:4] == b"RIFF" else ".bin"))
        prepared = audio_check.prepare_for_stt(audio)   # 앞부분 음량 보정 + 앞뒤 무음 여유
        if prepared is not audio:
            audio, filename = prepared, "speech.wav"
        self._debug_save(audio, "last_sent.wav")

        # 기존 음성 길이 및 무음 검사
        stats = audio_check.validate(
            audio,
            self.cfg
        )

        # 테스트용 Mock 모드
        if self.cfg.use_mock and self._client is None:

            text, confidence, no_speech = (
                self.mock_text,
                0.95,
                0.0
            )

        else:

            # ==========================================
            # 기존 음성 볼륨 정규화 유지
            # ==========================================
            normalized_audio = audio_check.normalize_audio(
                audio
            )

            print(
                f"[STT] Provider: {self.cfg.stt_provider}"
            )

            # STT 제공자에 따라 음성 인식 처리
            text, confidence, no_speech = self._call_api(
                normalized_audio,
                lang,
                "recording.wav"
            )

        # 인식된 텍스트 정리
        text = _clean(text)
        log.info("STT 결과: %s", text[:80])

        # 빈 응답 검사
        if not text:

            raise VoiceMediaError(
                "V004_SILENCE",
                "empty transcript"
            )

        # 환각 문구 및 무음 확률 검사
        if (
            _is_hallucination(text)
            or (
                no_speech is not None
                and no_speech > self.cfg.no_speech_prob_max
            )
        ):

            raise VoiceMediaError(
                "V007_STT_HALLUCINATION",
                text[:50]
            )

        warnings = []

        # 최대 발화 길이 검사
        if len(text) > self.cfg.max_utterance_chars:

            warnings.append(
                "V010_UTTERANCE_TOO_LONG"
            )

        # 인식 신뢰도 검사
        needs_review = (
            confidence is not None
            and confidence < 0.6
        )

        if needs_review:

            warnings.append(
                "V006_STT_LOW_CONFIDENCE"
            )

        # Perso는 신뢰도를 제공하지 않으므로
        # 사용자 확인이 필요하도록 설정
        if (
            self.cfg.stt_provider == "perso"
            and confidence is None
        ):

            needs_review = True

        # Perso STT는 자동 언어 인식을 사용하므로 결과가 선택 언어와 다를 수 있다.
        # 영어 모드에서 한글이 포함되면 사용자 확인을 요청하고 원문은 보존한다.
        if lang == "en" and re.search(r"[가-힣ㄱ-ㅎㅏ-ㅣ]", text):
            needs_review = True
            warnings.append("STT_LANGUAGE_REVIEW")

        return STTResult(
            text,
            lang,
            round(stats.duration_sec, 2),
            confidence,
            needs_review,
            warnings
        )

    # ==========================================
    # 디버그 녹음 저장 (STT_DEBUG_SAVE=on 일 때만)
    # ==========================================
    def _debug_save(self, audio: bytes, name: str) -> None:
        """last_raw: 브라우저가 보낸 원본 / last_sent: 보정 후 STT에 보낸 것 → samples/stt_debug/"""
        if not self.cfg.stt_debug_save:
            return
        try:
            from backend.core.config.voice_paths import SAMPLES
            d = SAMPLES / "stt_debug"
            d.mkdir(parents=True, exist_ok=True)
            (d / name).write_bytes(audio)
        except Exception:  # noqa: BLE001
            pass

    # ==========================================
    # STT 제공자 분기 처리
    # ==========================================
    def _call_api(
        self,
        audio: bytes,
        lang: str,
        filename: str
    ) -> tuple[str, float | None, float | None]:

        provider = self.cfg.stt_provider

        # Perso STT
        if provider == "perso":

            return self._call_perso(
                audio,
                lang,
                filename
            )

        # OpenAI STT
        if provider == "openai":

            return self._call_openai(
                audio,
                lang,
                filename
            )

        # 지원하지 않는 STT 제공자
        raise VoiceMediaError(
            "V008_STT_API_FAIL",
            f"Unsupported STT provider: {provider}"
        )

    # ==========================================
    # Perso STT API 호출 (신규)
    # ==========================================
    def _call_perso(
        self,
        audio: bytes,
        lang: str,
        filename: str
    ) -> tuple[str, float | None, float | None]:

        import time

        client = None
        started_at = time.monotonic()

        try:

            client = PersoClient(self.cfg)

            # 임시 녹음 파일 생성
            # 작업 종료 후 로컬 파일 자동 삭제
            with TemporaryDirectory() as temp_dir:

                path = (
                    Path(temp_dir)
                    / f"{uuid4().hex}.wav"
                )

                path.write_bytes(audio)

                print("\n===== Perso STT 시작 =====")

                # 1. 음성 파일 업로드
                media_seq = client.upload(
                    path,
                    kind="audio",
                    stt_mode=True
                )

                print(
                    f"[Perso STT] mediaSeq: {media_seq}"
                )

                # 2. STT 작업 생성 (공식 Perso STT API는 언어 자동 감지 방식)
                project_seq = client.create_stt(
                    media_seq
                )

                print(
                    f"[Perso STT] projectSeq: {project_seq}"
                )

                # 3. STT 작업 완료 대기
                client.wait(
                    project_seq,
                    interval=5.0,
                    max_wait=60.0
                )

                # 4. 인식된 스크립트 조회
                text = client.get_stt_script(
                    project_seq
                )

                elapsed = (
                    time.monotonic() - started_at
                )

                print(
                    f"[Perso STT] 처리 시간: {elapsed:.2f}초"
                )

                print(
                    f"[Perso STT] 인식 글자 수: {len(text)}"
                )

                print("==========================\n")

                # Perso는 기존 OpenAI 방식의
                # confidence / no_speech_prob를 제공하지 않음
                return text, None, None

        except VoiceMediaError as e:

            print(
                f"[Perso STT] 오류: {e.code}"
            )

            raise VoiceMediaError(
                "V008_STT_API_FAIL",
                f"Perso STT: {e.code}"
            ) from e

        except Exception as e:

            # API 인증 정보 및 SAS URL 노출 방지
            print(
                f"[Perso STT] 오류 유형: {type(e).__name__}"
            )

            raise VoiceMediaError(
                "V008_STT_API_FAIL",
                f"Perso STT: {type(e).__name__}"
            ) from e

        finally:

            # HTTP 연결 종료
            if client is not None:

                client.api.close()
                client.blob.close()

    # ==========================================
    # 기존 OpenAI STT API 호출
    # ==========================================
    def _call_openai(
        self,
        audio: bytes,
        lang: str,
        filename: str
    ) -> tuple[str, float | None, float | None]:

        model = self.cfg.stt_model

        verbose = model.startswith("whisper")

        kwargs = dict(
            model=model,
            file=(filename, audio),
            response_format=(
                "verbose_json"
                if verbose
                else "json"
            )
        )

        # GPT Transcribe 모델 설정
        if model.startswith("gpt-transcribe"):

            kwargs["extra_body"] = {
                "languages": [lang]
            }

            if self.cfg.stt_keywords:

                kwargs["extra_body"]["keywords"] = (
                    domain_keywords(lang)
                )

        # 기존 STT 모델 설정
        else:

            kwargs.update(
                language=lang,
                temperature=0
            )

        def _do():

            return self.client.audio.transcriptions.create(
                **kwargs
            )

        try:

            resp = call_with_retry(
                _do,
                self.cfg.max_retries
            )

        except Exception as e:

            raise VoiceMediaError(
                "V008_STT_API_FAIL",
                str(e)[:200]
            ) from e

        segments = getattr(
            resp,
            "segments",
            None
        ) or []

        if not segments:

            return resp.text, None, 0.0

        # 세그먼트 길이 가중 평균으로 신뢰도 계산
        total = sum(
            max(s.end - s.start, 0.01)
            for s in segments
        )

        logp = sum(
            s.avg_logprob
            * max(s.end - s.start, 0.01)
            for s in segments
        ) / total

        no_speech = max(
            s.no_speech_prob
            for s in segments
        )

        return (
            resp.text,
            round(math.exp(logp), 3),
            no_speech
        )