"""VOICE-002 음성 인식. 녹음 → 사전검사 → STT → 후처리 → (UI에서 사용자 확인·수정, VOICE-003).
반환 텍스트는 '후보'일 뿐이다. 사용자가 확정한 텍스트만 AI 분석·점수로 넘어간다."""
from __future__ import annotations

import logging
import math
import re
from dataclasses import dataclass, field

from backend.services.voice import audio_check
from backend.core.config.voice_config import VoiceSettings, settings as default_settings
from backend.core.config.voice_errors import VoiceMediaError
from backend.integrations.voice.retry import call_with_retry

log = logging.getLogger("uvicorn.error")  # 서버 터미널에 바로 보이도록

# 무음/잡음에서 Whisper가 지어내는 대표 문구(실측하며 추가)
HALLUCINATION_PATTERNS = [
    r"시청해\s*주셔서\s*감사합니다", r"구독과\s*좋아요", r"MBC\s*뉴스", r"다음\s*영상에서\s*만나요",
    r"^\s*(감사합니다|네)\.?\s*$", r"Thanks? for watching", r"please subscribe",
    r"ご視聴ありがとうございました", r"チャンネル登録", r"字幕由.*提供", r"请不吝点赞", r"订阅.*转发", r"明镜与点点",
]


@dataclass
class STTResult:
    text: str
    lang: str
    duration_sec: float
    confidence: float | None          # 0~1, 모델이 제공하지 않으면 None
    needs_review: bool                # True면 UI에서 수정 확인을 강하게 유도
    warnings: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return self.__dict__.copy()


def domain_keywords(lang: str) -> list[str]:
    """data/keyword_synonyms.json 의 해당 언어 단어 전체(중복 제거). 문장별 정답이 아닌 게임 도메인 단어집"""
    import json
    from functools import lru_cache

    @lru_cache
    def _load(cfg_dir: str) -> dict:
        from pathlib import Path
        return json.loads((Path(cfg_dir) / "keyword_synonyms.json").read_text(encoding="utf-8"))
    from backend.core.config.voice_config import settings
    syn = _load(str(settings.data_dir))
    words = [w for c, vals in syn.items() if not c.startswith("_") for v in vals.values() for w in v.get(lang, [])]
    return list(dict.fromkeys(words + character_names(lang)))


def character_names(lang: str) -> list[str]:
    """캐릭터 이름도 키워드 힌트로 전달 (영어 로마자 표기 오인식 방지: Seo-yun → So-yoon 등)"""
    try:
        from backend.services.voice.characters import load_characters
        out = []
        for t in load_characters()["types"]:
            for v in t["variants"]:
                full = v.get("name_en") if lang == "en" else v.get("name")
                if full:
                    given = full.split(" ", 1)[-1] if lang == "en" else full[1:]
                    out += [full, given]  # 성+이름, 이름만
        return out
    except Exception:  # noqa: BLE001
        return []


def normalize_lang(lang: str | None, cfg: VoiceSettings) -> str:
    lang = (lang or cfg.default_lang).lower()[:2]
    if lang not in cfg.supported_langs:
        raise VoiceMediaError("V009_LANG_UNSUPPORTED", lang)
    return lang


def _clean(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def _is_hallucination(text: str) -> bool:
    return any(re.search(p, text, flags=re.IGNORECASE) for p in HALLUCINATION_PATTERNS)


class STTEngine:
    def __init__(self, cfg: VoiceSettings = default_settings, client=None, mock_text: str = "저는 공포 영화를 제일 좋아해요."):
        self.cfg = cfg
        self.mock_text = mock_text
        self._client = client

    @property
    def client(self):
        if self._client is None:
            from openai import OpenAI
            self._client = OpenAI(api_key=self.cfg.openai_api_key, timeout=self.cfg.api_timeout_sec, max_retries=0)
        return self._client

    def transcribe(self, audio: bytes, lang: str | None = None, filename: str = "speech.wav") -> STTResult:
        lang = normalize_lang(lang, self.cfg)
        stats = audio_check.validate(audio, self.cfg)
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

        if self.cfg.use_mock and self._client is None:
            text, confidence, no_speech = self.mock_text, 0.95, 0.0
        else:
            text, confidence, no_speech = self._call_api(audio, lang, filename)

        text = _clean(text)
        log.info("STT 결과: %s", text[:80])
        if not text:
            raise VoiceMediaError("V004_SILENCE", "empty transcript")
        if _is_hallucination(text) or no_speech > self.cfg.no_speech_prob_max:
            raise VoiceMediaError("V007_STT_HALLUCINATION", text[:50])

        warnings = []
        if len(text) > self.cfg.max_utterance_chars:
            warnings.append("V010_UTTERANCE_TOO_LONG")
        needs_review = confidence is not None and confidence < 0.6
        if needs_review:
            warnings.append("V006_STT_LOW_CONFIDENCE")
        return STTResult(text, lang, round(stats.duration_sec, 2), confidence, needs_review, warnings)

    def _debug_save(self, audio: bytes, name: str) -> None:
        """STT_DEBUG_SAVE=on 일 때만 마지막 녹음을 samples/stt_debug/ 에 저장 (평소엔 저장 안 함)
        last_raw: 브라우저가 보낸 원본 / last_sent: 보정 후 STT에 보낸 것"""
        if not self.cfg.stt_debug_save:
            return
        try:
            from backend.core.config.voice_paths import SAMPLES
            d = SAMPLES / "stt_debug"
            d.mkdir(parents=True, exist_ok=True)
            (d / name).write_bytes(audio)
        except Exception:  # noqa: BLE001
            pass

    def _call_api(self, audio: bytes, lang: str, filename: str) -> tuple[str, float | None, float]:
        model = self.cfg.stt_model
        verbose = model.startswith("whisper")
        kwargs = dict(model=model, file=(filename, audio), response_format="verbose_json" if verbose else "json")
        if model.startswith("gpt-transcribe"):
            # gpt-transcribe는 단수 language 대신 languages 목록을 받는다(둘 다 보내면 안 됨).
            # SDK 버전과 무관하게 전달되도록 extra_body 사용. 구간 신뢰도는 제공되지 않음 → confidence=None
            kwargs["extra_body"] = {"languages": [lang]}
            if self.cfg.stt_keywords:
                kwargs["extra_body"]["keywords"] = domain_keywords(lang)
        else:
            kwargs.update(language=lang, temperature=0)

        def _do():
            return self.client.audio.transcriptions.create(**kwargs)

        try:
            resp = call_with_retry(_do, self.cfg.max_retries)
        except Exception as e:  # noqa: BLE001
            raise VoiceMediaError("V008_STT_API_FAIL", str(e)[:200]) from e

        segments = getattr(resp, "segments", None) or []
        if not segments:
            return resp.text, None, 0.0
        # avg_logprob → 대략적 신뢰도. 세그먼트 길이 가중 평균
        total = sum(max(s.end - s.start, 0.01) for s in segments)
        logp = sum(s.avg_logprob * max(s.end - s.start, 0.01) for s in segments) / total
        no_speech = max(s.no_speech_prob for s in segments)
        return resp.text, round(math.exp(logp), 3), no_speech
