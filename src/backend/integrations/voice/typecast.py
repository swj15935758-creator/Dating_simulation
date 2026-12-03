"""타입캐스트(Typecast) TTS 연동: 더 사람다운 캐릭터 목소리.

- 목소리: 현재 확정 목소리(OpenAI) 샘플을 타입캐스트 퀵클로닝으로 복제한 커스텀 보이스(uc_...)를 사용
- 사람다움을 만드는 3가지
  1) 문맥 감정(smart): 바로 앞 대사(사용자 발화)·뒤 대사를 함께 보내 타입캐스트가 감정을 스스로 추론
  2) 감정 프리셋(preset): 문맥이 없을 때는 우리 감정 추정(emotion.py) → happy·sad·whisper·toneup 등으로 변환
  3) 캐릭터 유형별 강도·속도: 안정형(A)은 절제, 즉흥형(B)은 크게. 호감도가 높을수록 감정 강도 ↑
- 실패해도 게임은 멈추지 않는다: 호출한 쪽(tts.py)이 OpenAI 목소리로 자동 대체

API 문서: https://typecast.ai/docs/ko/api-reference/text-to-speech/text-to-speech
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import httpx

from backend.core.config.voice_config import VoiceSettings, settings as default_settings

# 우리 감정 추정(emotion.detect_emotion) → 타입캐스트 감정 프리셋
EMOTION_TO_PRESET = {
    "laugh": "happy",
    "excited": "happy",
    "surprise": "toneup",
    "curious": "toneup",
    "tease": "toneup",
    "shy": "whisper",
    "sorry": "sad",
    "warm": "normal",
    "neutral": "normal",
}

# 캐릭터 유형별 기본 감정 강도(0~2)와 말 속도. 안정형은 절제, 즉흥형은 크게
TYPE_STYLE = {
    "A": {"intensity": 0.8, "tempo": 0.97},
    "B": {"intensity": 1.3, "tempo": 1.04},
}

LANG_CODE = {"ko": "kor", "en": "eng"}


class TypecastError(RuntimeError):
    def __init__(self, status: int, message: str, code: str | None = None):
        super().__init__(f"Typecast {status} {code or ''}: {message}".strip())
        self.status, self.code = status, code


@dataclass
class Prompt:
    body: dict
    label: str  # 캐시 키·로그용 요약 (예: "smart", "preset:happy:1.3")


def emotion_intensity(type_key: str, emotion: str, affinity: float | None) -> float:
    """유형 기본 강도 + 호감도 단계 보정. 평범한 대사는 강도를 낮춰 과장을 막는다"""
    base = TYPE_STYLE.get(type_key, TYPE_STYLE["A"])["intensity"]
    if emotion in ("neutral", "warm"):
        base *= 0.7
    if affinity is not None:
        base += 0.2 if affinity >= 70 else (0.1 if affinity >= 40 else 0.0)
    return round(max(0.0, min(2.0, base)), 2)


def build_prompt(text: str, type_key: str, affinity: float | None = None,
                 previous_text: str | None = None, next_text: str | None = None, mode: str = "auto") -> Prompt:
    """mode: auto(문맥이 있으면 smart, 없으면 preset) | smart | preset"""
    use_smart = mode == "smart" or (mode == "auto" and (previous_text or next_text))
    if use_smart:
        body = {"emotion_type": "smart"}
        if previous_text:
            body["previous_text"] = previous_text[-2000:]
        if next_text:
            body["next_text"] = next_text[:2000]
        return Prompt(body, "smart")
    from backend.services.voice.emotion import detect_emotion
    emo = detect_emotion(text)
    preset = EMOTION_TO_PRESET.get(emo, "normal")
    inten = emotion_intensity(type_key, emo, affinity)
    return Prompt({"emotion_type": "preset", "emotion_preset": preset, "emotion_intensity": inten},
                  f"preset:{preset}:{inten:g}")


class TypecastClient:
    def __init__(self, cfg: VoiceSettings = default_settings, http: httpx.Client | None = None):
        self.cfg = cfg
        self._http = http

    @property
    def http(self) -> httpx.Client:
        if self._http is None:
            self._http = httpx.Client(base_url=self.cfg.typecast_base_url, timeout=self.cfg.api_timeout_sec)
        return self._http

    @property
    def enabled(self) -> bool:
        return bool(self.cfg.typecast_api_key)

    def _headers(self) -> dict:
        return {"X-API-KEY": self.cfg.typecast_api_key}

    @staticmethod
    def _raise(r: httpx.Response):
        if r.status_code >= 400:
            try:
                j = r.json()
                msg, code = j.get("message") or j.get("detail") or r.text, j.get("error_code")
            except ValueError:
                msg, code = r.text, None
            raise TypecastError(r.status_code, str(msg)[:200], code)

    def synthesize(self, text: str, voice_id: str, lang: str = "ko", prompt: Prompt | None = None,
                   tempo: float = 1.0, audio_format: str = "mp3") -> bytes:
        body = {
            "voice_id": voice_id,
            "text": text[:2000],
            "model": self.cfg.typecast_model,
            "language": LANG_CODE.get(lang, lang),
            "output": {"audio_format": audio_format, "audio_tempo": round(max(0.5, min(2.0, tempo)), 2),
                       "target_lufs": -16},
        }
        if prompt:
            body["prompt"] = prompt.body
        r = self.http.post("/v1/text-to-speech", headers=self._headers(), json=body)
        self._raise(r)
        return r.content

    def clone(self, sample: Path, name: str) -> dict:
        """퀵클로닝: WAV/MP3 1개(5~150초, 25MB 이하) → {"voice_id": "uc_...", "status": ...}"""
        with open(sample, "rb") as f:
            r = self.http.post("/v1/custom-voices/instant-clone", headers=self._headers(),
                               files={"file": (sample.name, f, "audio/mpeg" if sample.suffix == ".mp3" else "audio/wav")},
                               data={"name": name[:30], "model": self.cfg.typecast_model},
                               timeout=max(120.0, self.cfg.api_timeout_sec))
        self._raise(r)
        return r.json()

    def voices(self, gender: str | None = None, voice_type: str | None = None) -> list[dict]:
        params = {"model": self.cfg.typecast_model}
        if gender:
            params["gender"] = gender
        if voice_type:
            params["voice_type"] = voice_type
        r = self.http.get("/v3/voices", headers=self._headers(), params=params)
        self._raise(r)
        return r.json()
