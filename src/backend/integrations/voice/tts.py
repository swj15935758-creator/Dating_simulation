"""VOICE-004 AI 음성 생성. NPC 답변 텍스트 → variant 목소리 TTS.
실패해도 게임은 멈추지 않는다: audio=None, 텍스트 대사만 표시(T001)."""
from __future__ import annotations

import hashlib
import io
import logging
import re
import wave
from dataclasses import dataclass

import numpy as np

from backend.services.voice.characters import get_variant
from backend.core.config.voice_config import VoiceSettings, settings as default_settings
from backend.integrations.voice.retry import call_with_retry

log = logging.getLogger(__name__)

MAX_TTS_CHARS = 400  # 비용·지연 상한. 초과 시 문장 단위로 잘라 앞부분만 합성


@dataclass
class TTSResult:
    text: str
    variant_id: str
    lang: str
    audio: bytes | None
    mime: str
    cached: bool = False
    error_code: str | None = None

    @property
    def ok(self) -> bool:
        return self.audio is not None


def _speakable(text: str) -> str:
    """지문(*웃음*)·괄호·이모지 제거 → 읽을 문장만 남김."""
    text = re.sub(r"\*[^*]*\*|\([^)]*\)|\[[^\]]*\]", " ", text)
    text = re.sub(r"[\U0001F300-\U0001FAFF☀-➿]", "", text)
    text = re.sub(r"\s+", " ", text).strip()
    if len(text) > MAX_TTS_CHARS:
        cut = max(text.rfind(p, 0, MAX_TTS_CHARS) for p in ".?!。")
        text = text[: cut + 1 if cut > 0 else MAX_TTS_CHARS]
    return text


def _mock_wav(text: str, sr: int = 16000) -> bytes:
    """키 없이 UI 연동 테스트용: 글자 수에 비례한 짧은 톤."""
    dur = min(0.08 * max(len(text), 5), 6.0)
    t = np.linspace(0, dur, int(sr * dur), endpoint=False)
    pcm = (0.15 * np.sin(2 * np.pi * 440 * t) * 32767).astype(np.int16)
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1), w.setsampwidth(2), w.setframerate(sr), w.writeframes(pcm.tobytes())
    return buf.getvalue()


class TTSEngine:
    def __init__(self, cfg: VoiceSettings = default_settings, client=None):
        self.cfg = cfg
        self._client = client

    @property
    def client(self):
        if self._client is None:
            from openai import OpenAI
            self._client = OpenAI(api_key=self.cfg.openai_api_key, timeout=self.cfg.api_timeout_sec, max_retries=0)
        return self._client

    def _cache_path(self, text: str, voice: str, lang: str, instructions: str, pitch: float = 0.0):
        tag = f"|p{pitch:g}" if pitch else ""
        key = hashlib.sha256(f"{self.cfg.tts_model}|{voice}|{lang}|{instructions}{tag}|{text}".encode()).hexdigest()[:24]
        return self.cfg.tts_cache_dir / f"{key}.{self.cfg.tts_format}"

    def synthesize(self, text: str, variant_id: str, lang: str = "ko", affinity: float | None = None,
                   expressive: bool = True, cache: bool = True) -> TTSResult:
        """expressive=True: 대사의 감정을 추정해 억양·감정 지시를 덧붙인다(backend.services.voice.emotion). affinity로 친밀도 반영"""
        v = get_variant(variant_id)  # 잘못된 variant는 ValueError → 라우터에서 400
        speak = _speakable(text)
        if lang == "ko":  # 숫자를 상황에 맞는 고유어/한자어로 (자막 원문은 그대로)
            from backend.services.voice.ko_numbers import normalize_ko_numbers
            speak = normalize_ko_numbers(speak)
        mime = f"audio/{'mpeg' if self.cfg.tts_format == 'mp3' else self.cfg.tts_format}"
        if not speak:
            return TTSResult(text, variant_id, lang, None, mime, error_code="T002_TTS_EMPTY_TEXT")

        if self.cfg.use_mock and self._client is None:
            return TTSResult(text, variant_id, lang, _mock_wav(speak), "audio/wav")

        instructions = v.tts_instructions
        if expressive:
            from backend.services.voice.emotion import emotion_instructions
            instructions = f"{instructions} {emotion_instructions(text, variant_id[0], affinity)}"
        path = self._cache_path(speak, v.voice, lang, instructions, v.pitch_semitones)
        if cache and path.exists():
            return TTSResult(text, variant_id, lang, path.read_bytes(), mime, cached=True)

        def _do() -> bytes:
            kwargs = dict(model=self.cfg.tts_model, voice=v.voice, input=speak, response_format=self.cfg.tts_format)
            if self.cfg.tts_model.startswith("gpt-4o"):
                kwargs["instructions"] = instructions + (f" Speak in language: {lang}." if lang != "ko" else "")
            return self.client.audio.speech.create(**kwargs).content

        try:
            audio = call_with_retry(_do, self.cfg.max_retries)
        except Exception as e:  # noqa: BLE001
            log.warning("TTS 실패 variant=%s: %s: %s", variant_id, type(e).__name__, str(e)[:200])
            return TTSResult(text, variant_id, lang, None, mime, error_code="T001_TTS_API_FAIL")

        # 문장 일부가 빠진 음성(잘림) 방지: 1회 재생성, 더 긴 쪽 사용. 재생성이 실패해도 첫 음성은 유지
        if _looks_truncated(audio, speak, lang):
            try:
                retry = call_with_retry(_do, 0)
                if _duration(retry) > _duration(audio):
                    audio = retry
            except Exception as e:  # noqa: BLE001
                log.info("TTS 재생성 실패, 첫 음성 사용: %s", type(e).__name__)

        shifted_ok = True
        if v.pitch_semitones:
            shifted = pitch_shift(audio, v.pitch_semitones, self.cfg.tts_format)
            shifted_ok = shifted is not audio  # 실패하면 원본이 그대로 돌아옴
            audio = shifted
        if cache and shifted_ok:  # 음높이 조정 실패본은 캐시하지 않음
            path.parent.mkdir(parents=True, exist_ok=True)
            tmp = path.with_suffix(path.suffix + ".tmp")
            tmp.write_bytes(audio)
            tmp.replace(path)  # 다 쓴 뒤 한 번에 교체 (깨진 파일 방지)
        return TTSResult(text, variant_id, lang, audio, mime)


def _duration(audio: bytes) -> float:
    try:
        from backend.services.voice.audio_check import analyze
        return analyze(audio).duration_sec
    except Exception:  # noqa: BLE001
        return 0.0


def expected_min_sec(text: str, lang: str) -> float:
    """아주 빠르게 읽어도 이보다 짧을 수 없는 길이(초). en: 단어당 0.28초, ko: 글자당 0.10초"""
    if lang == "en":
        return len(re.findall(r"[A-Za-z0-9']+", text)) * 0.28
    return len(re.sub(r"\s", "", text)) * 0.10


def _looks_truncated(audio: bytes, text: str, lang: str) -> bool:
    need = expected_min_sec(text, lang)
    if need < 1.5:  # 아주 짧은 대사는 판단하지 않음
        return False
    d = _duration(audio)
    return 0 < d < need


def pitch_shift(audio: bytes, semitones: float, fmt: str = "mp3", sr: int = 24000) -> bytes:
    """속도는 유지하고 음높이만 변경(asetrate → atempo). 실패하면 원본을 그대로 반환해 게임을 멈추지 않음"""
    import subprocess

    from backend.services.voice.audio_check import _ffmpeg_env, find_ffmpeg
    ff = find_ffmpeg()
    if not ff or not semitones:
        return audio
    ratio = 2 ** (semitones / 12)
    fl = f"aresample={sr},asetrate={sr * ratio:.0f},aresample={sr},atempo={1 / ratio:.5f}"
    codec = ["-c:a", "libmp3lame", "-q:a", "3", "-f", "mp3"] if fmt == "mp3" else ["-f", fmt]
    try:
        p = subprocess.run([ff, "-loglevel", "error", "-i", "pipe:0", "-af", fl, *codec, "pipe:1"],
                           input=audio, capture_output=True, check=True, timeout=10, env=_ffmpeg_env())
        return p.stdout or audio
    except Exception:  # noqa: BLE001
        return audio
