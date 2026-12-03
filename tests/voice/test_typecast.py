"""타입캐스트 연동 테스트 (가짜 HTTP, 실제 API 미호출)
실행: python -m pytest tests/voice -q"""
import json
import os
import sys
from dataclasses import replace
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
for p in (str(ROOT / "src"), str(ROOT)):
    if p not in sys.path:
        sys.path.insert(0, p)
os.environ.setdefault("OPENAI_API_KEY", "")

import httpx  # noqa: E402
import pytest  # noqa: E402

from backend.core.config.voice_config import VoiceSettings  # noqa: E402
from backend.integrations.voice import typecast as tc  # noqa: E402
from backend.integrations.voice.tts import TTSEngine  # noqa: E402
from backend.services.voice import characters  # noqa: E402


class FakeTypecast:
    def __init__(self, fail=0, status=500):
        self.calls, self.fail, self.status = [], fail, status

    def handler(self, req: httpx.Request):
        body = json.loads(req.content) if req.headers.get("content-type", "").startswith("application/json") else None
        self.calls.append((req.method, req.url.path, body, req.headers.get("X-API-KEY")))
        if self.fail:
            self.fail -= 1
            return httpx.Response(self.status, json={"message": "boom", "error_code": "X"})
        if req.url.path == "/v1/text-to-speech":
            return httpx.Response(200, content=b"ID3typecast", headers={"content-type": "audio/mpeg"})
        if req.url.path == "/v1/custom-voices/instant-clone":
            return httpx.Response(201, json={"voice_id": "uc_test", "status": "completed"})
        if req.url.path == "/v3/voices":
            return httpx.Response(200, json=[{"voice_id": "tc_a", "voice_name": {"kor": "가"}, "models": []}])
        return httpx.Response(404)


@pytest.fixture
def cfg(tmp_path):
    return replace(VoiceSettings(), provider="openai", openai_api_key="", tts_provider="typecast",
                   typecast_api_key="key", tts_cache_dir=tmp_path / "tts", max_retries=0)


@pytest.fixture
def with_voice(monkeypatch):
    vs = dict(characters.variants())
    vs["B_F"] = replace(vs["B_F"], typecast_voice_id="uc_bf")
    monkeypatch.setattr(characters, "variants", lambda: vs)
    return vs


def client(cfg, fake):
    return tc.TypecastClient(cfg, httpx.Client(base_url="https://api.typecast.ai", transport=httpx.MockTransport(fake.handler)))


def test_prompt_preset_and_smart():
    p = tc.build_prompt("우와, 진짜요? 대박이다!", "B", affinity=75)
    assert p.body["emotion_type"] == "preset" and p.body["emotion_preset"] == "toneup"
    assert p.body["emotion_intensity"] == 1.5                       # 즉흥형 1.3 + 호감도 70↑ 0.2
    a = tc.build_prompt("네, 알겠습니다.", "A", affinity=20)
    assert a.body["emotion_preset"] == "normal" and a.body["emotion_intensity"] < 0.8
    s = tc.build_prompt("고마워요.", "A", previous_text="오늘 즐거웠어요.")
    assert s.body == {"emotion_type": "smart", "previous_text": "오늘 즐거웠어요."} and s.label == "smart"
    assert tc.build_prompt("고마워요.", "A", previous_text="x", mode="preset").body["emotion_type"] == "preset"


def test_tts_uses_typecast_with_cache(cfg, with_voice):
    fake = FakeTypecast()
    eng = TTSEngine(cfg, typecast=client(cfg, fake))
    r1 = eng.synthesize("헐, 진짜요? 저도요!", "B_F", previous_text="저 이 노래 좋아해요.")
    r2 = eng.synthesize("헐, 진짜요? 저도요!", "B_F", previous_text="저 이 노래 좋아해요.")
    assert r1.ok and r1.provider == "typecast" and r1.mime == "audio/mpeg" and r2.cached
    method, path, body, key = fake.calls[0]
    assert path == "/v1/text-to-speech" and key == "key" and len(fake.calls) == 1
    assert body["voice_id"] == "uc_bf" and body["language"] == "kor" and body["model"] == "ssfm-v30"
    assert body["prompt"]["emotion_type"] == "smart" and body["output"]["audio_format"] == "mp3"


def test_typecast_failure_falls_back_to_openai(cfg, with_voice):
    from types import SimpleNamespace as NS
    fake = FakeTypecast(fail=5)
    openai = NS(audio=NS(speech=NS(create=lambda **kw: NS(content=b"ID3openai"))))
    eng = TTSEngine(cfg, client=openai, typecast=client(cfg, fake))
    r = eng.synthesize("안녕하세요", "B_F", cache=False)
    assert r.ok and r.provider == "openai"


def test_no_voice_id_or_openai_provider_uses_openai(cfg, with_voice):
    from types import SimpleNamespace as NS
    fake = FakeTypecast()
    openai = NS(audio=NS(speech=NS(create=lambda **kw: NS(content=b"ID3openai"))))
    eng = TTSEngine(cfg, client=openai, typecast=client(cfg, fake))
    assert eng.synthesize("안녕하세요", "A_F", cache=False).provider == "openai"      # A_F는 voice_id 없음
    assert eng.synthesize("안녕하세요", "B_F", cache=False, provider="openai").provider == "openai"
    assert fake.calls == []


def test_clone_and_voices(cfg, tmp_path):
    fake = FakeTypecast()
    c = client(cfg, fake)
    s = tmp_path / "s.mp3"
    s.write_bytes(b"ID3")
    assert c.clone(s, "heartline_B_F")["voice_id"] == "uc_test"
    assert c.voices(gender="female")[0]["voice_id"] == "tc_a"
    fake.fail, fake.status = 1, 403
    with pytest.raises(tc.TypecastError) as e:
        c.clone(s, "x")
    assert e.value.status == 403
