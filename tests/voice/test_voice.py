from dataclasses import replace
from types import SimpleNamespace

import pytest

from backend.services.voice import audio_check
from backend.core.voice_errors import VoiceMediaError
from backend.integrations.voice.stt import STTEngine
from backend.integrations.voice.tts import TTSEngine, _speakable
from tests.voice.conftest import make_wav


# ---------- 입력 음성 사전검사 ----------
@pytest.mark.parametrize("data,code", [
    (b"", "V001_EMPTY_AUDIO"),
    (make_wav(0.3), "V002_TOO_SHORT"),
    (make_wav(31), "V003_TOO_LONG"),
    (make_wav(2, amp=0.001), "V004_SILENCE"),
])
def test_audio_rejects(cfg, data, code):
    with pytest.raises(VoiceMediaError) as e:
        audio_check.validate(data, cfg)
    assert e.value.code == code and e.value.to_dict()["apply_score"] is False


def test_audio_ok(cfg, speech):
    assert 1.4 < audio_check.validate(speech, cfg).duration_sec < 1.6


# ---------- STT ----------
def test_stt_mock(cfg, speech):
    r = STTEngine(cfg).transcribe(speech, "ko")
    assert r.text and r.lang == "ko" and not r.needs_review


def test_stt_unsupported_lang(cfg, speech):
    with pytest.raises(VoiceMediaError) as e:
        STTEngine(cfg).transcribe(speech, "fr")
    assert e.value.code == "V009_LANG_UNSUPPORTED"


class FakeSTTClient:
    def __init__(self, text="", logprob=-0.1, no_speech=0.01, fail=0):
        self.text, self.logprob, self.no_speech, self.fail, self.calls = text, logprob, no_speech, fail, 0
        self.audio = SimpleNamespace(transcriptions=SimpleNamespace(create=self.create))

    def create(self, **kw):
        self.calls += 1
        if self.calls <= self.fail:
            raise TimeoutError("timeout")
        seg = SimpleNamespace(start=0, end=1.5, avg_logprob=self.logprob, no_speech_prob=self.no_speech)
        return SimpleNamespace(text=self.text, segments=[seg])


def _fast(cfg):
    return replace(cfg, provider="openai", openai_api_key="sk-test")


def test_stt_hallucination_blocked(cfg, speech):
    with pytest.raises(VoiceMediaError) as e:
        STTEngine(_fast(cfg), FakeSTTClient("시청해주셔서 감사합니다")).transcribe(speech)
    assert e.value.code == "V007_STT_HALLUCINATION"


def test_stt_low_confidence_flags_review(cfg, speech):
    r = STTEngine(_fast(cfg), FakeSTTClient("공포 영화 좋아해요", logprob=-1.2)).transcribe(speech)
    assert r.needs_review and "V006_STT_LOW_CONFIDENCE" in r.warnings


def test_stt_retry_then_fail(cfg, speech, monkeypatch):
    monkeypatch.setattr("backend.integrations.voice.retry.time.sleep", lambda s: None)
    client = FakeSTTClient("x", fail=10)
    with pytest.raises(VoiceMediaError) as e:
        STTEngine(_fast(cfg), client).transcribe(speech)
    assert e.value.code == "V008_STT_API_FAIL" and client.calls == 3  # 1회 + 재시도 2회, 무한 재시도 없음


# ---------- TTS ----------
def test_speakable_strips_stage_directions():
    assert _speakable("*웃음* 정말요? (작게) 저도 좋아해요 😊") == "정말요? 저도 좋아해요"


def test_tts_mock_and_bad_variant(cfg):
    assert TTSEngine(cfg).synthesize("안녕하세요", "A_F").ok
    with pytest.raises(ValueError):
        TTSEngine(cfg).synthesize("안녕하세요", "Z_X")


class FakeTTSClient:
    def __init__(self, fail=False):
        self.fail, self.kwargs = fail, []
        self.audio = SimpleNamespace(speech=SimpleNamespace(create=self.create))

    def create(self, **kw):
        self.kwargs.append(kw)
        if self.fail:
            raise ConnectionError("down")
        return SimpleNamespace(content=b"ID3fake")


def test_tts_uses_variant_voice_and_cache(cfg):
    c = FakeTTSClient()
    eng = TTSEngine(_fast(cfg), c)
    r1, r2 = eng.synthesize("반가워요!", "B_M"), eng.synthesize("반가워요!", "B_M")
    assert c.kwargs[0]["voice"] == "verse" and "instructions" in c.kwargs[0]
    assert r1.ok and r2.cached and len(c.kwargs) == 1


def test_tts_failure_falls_back_to_text(cfg, monkeypatch):
    monkeypatch.setattr("backend.integrations.voice.retry.time.sleep", lambda s: None)
    r = TTSEngine(_fast(cfg), FakeTTSClient(fail=True)).synthesize("안녕", "A_M")
    assert not r.ok and r.error_code == "T001_TTS_API_FAIL" and r.text == "안녕"


def test_stt_gpt_transcribe_uses_languages_param(cfg, speech):
    seen = {}

    def create(**kw):
        seen.update(kw)
        return SimpleNamespace(text="I love horror movies.", languages=["en"])

    client = SimpleNamespace(audio=SimpleNamespace(transcriptions=SimpleNamespace(create=create)))
    r = STTEngine(replace(_fast(cfg), stt_model="gpt-transcribe", stt_keywords=False), client).transcribe(speech, "en")
    assert seen["extra_body"] == {"languages": ["en"]} and "language" not in seen
    assert seen["response_format"] == "json" and r.confidence is None and not r.needs_review


def test_stt_keyword_hints_when_enabled(cfg, speech):
    seen = {}

    def create(**kw):
        seen.update(kw)
        return SimpleNamespace(text="I love horror movies.")

    client = SimpleNamespace(audio=SimpleNamespace(transcriptions=SimpleNamespace(create=create)))
    STTEngine(replace(_fast(cfg), stt_model="gpt-transcribe", stt_keywords=True), client).transcribe(speech, "en")
    assert "horror" in seen["extra_body"]["keywords"] and seen["extra_body"]["languages"] == ["en"]


def test_tts_variant_pitch_and_instructions(cfg, tmp_path):
    """B_F: 버전별 말투 지시·음높이 보정이 적용되고, 캐시 키에 음높이가 반영된다"""
    import subprocess
    from types import SimpleNamespace as NS

    from backend.integrations.voice import tts as tts_mod
    from backend.services.voice.audio_check import find_ffmpeg
    from backend.services.voice.characters import get_variant
    v = get_variant("B_F")
    assert v.voice == "shimmer" and v.pitch_semitones == 2 and "airy" in v.tts_instructions
    ff = find_ffmpeg()
    src = subprocess.run([ff, "-loglevel", "error", "-f", "lavfi", "-i", "sine=f=440:d=1:sample_rate=24000",
                          "-f", "mp3", "pipe:1"], capture_output=True, check=True).stdout
    seen = {}

    def create(**kw):
        seen.update(kw)
        return NS(content=src)

    client = NS(audio=NS(speech=NS(create=create)))
    eng = tts_mod.TTSEngine(replace(_fast(cfg), tts_model="gpt-4o-mini-tts", tts_cache_dir=tmp_path), client)
    r = eng.synthesize("안녕하세요", "B_F", "ko")
    assert r.ok and r.audio != src and seen["voice"] == "shimmer" and "airy" in seen["instructions"]
    assert eng._cache_path("x", "shimmer", "ko", "i", 2) != eng._cache_path("x", "shimmer", "ko", "i", 0)


def test_tts_truncation_retry(cfg, tmp_path, monkeypatch):
    """문장 일부가 빠진(너무 짧은) 음성이면 1회 재생성해 더 긴 쪽을 쓴다"""
    from types import SimpleNamespace as NS

    from backend.integrations.voice import tts as tts_mod
    outs = iter([b"short", b"long-audio"])
    client = NS(audio=NS(speech=NS(create=lambda **kw: NS(content=next(outs)))))
    monkeypatch.setattr(tts_mod, "_duration", lambda a: 1.0 if a == b"short" else 3.5)
    eng = tts_mod.TTSEngine(replace(_fast(cfg), tts_cache_dir=tmp_path), client)
    r = eng.synthesize("Hi, I'm Han Seo-yun. It's nice to meet you.", "A_M", "en")
    assert r.audio == b"long-audio"
