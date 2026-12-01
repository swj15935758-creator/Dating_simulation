import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from fastapi import FastAPI

from tools.voice.legacy_voice_router import router as voice_router
from tools.voice.legacy_voice_router import speech_router

# 팀 백엔드의 main 앱 대신, 음성 라우터만 붙인 테스트용 앱 (팀 앱에서도 prefix="/api"로 include)
app = FastAPI()
app.include_router(voice_router, prefix="/api")
app.include_router(speech_router)
from backend.services.voice.consistency import check_pair, run_suite
from backend.services.voice.validator import analyze_with_retry, validate_analysis, validate_npc_reply
from tests.voice.conftest import make_wav

from backend.core.voice_paths import DATA  # noqa: E402


def base(**over):
    d = {"intent": "preference_share", "subject": "self", "negation": False, "tense": "present", "certainty": 0.9,
         "is_question": False, "preference_keywords": [], "affinity_delta": 2, "trust_delta": 1, "reason": "취향 공유"}
    return d | over


@pytest.mark.parametrize("case", json.loads((DATA / "test_utterances.json").read_text("utf-8"))["rule_cases"],
                         ids=lambda c: c["id"])
def test_rule_cases(case):
    r = validate_analysis(base(**case["input"]), case.get("episode", "EP1"), case.get("turn", 2))
    assert r.valid
    for k, v in case["expect"].items():
        assert r.data[k] == v


def test_schema_invalid_blocks_scoring():
    r = validate_analysis(base(affinity_delta=50, intent="flirt"), "EP1", 1)
    assert not r.can_score and len(r.errors) == 2


def test_parse_fenced_json_and_keyword_filter():
    raw = "분석:\n```json\n" + json.dumps(base(preference_keywords=[
        {"category": "movie_genre", "value": "horror", "polarity": "like", "confidence": 0.9},
        {"category": "movie_genre", "value": "공포", "polarity": "like", "confidence": 0.9}])) + "\n```"
    r = validate_analysis(raw, "EP1", 2)
    assert r.valid and [k["value"] for k in r.data["preference_keywords"]] == ["horror"] and r.warnings


def test_retry_with_feedback():
    outputs = iter(["not json", json.dumps(base())])
    seen = []
    r = analyze_with_retry(lambda fb: (seen.append(fb), next(outputs))[1], "EP1", 1)
    assert r.valid and seen[0] is None and "스키마" in seen[1]


@pytest.mark.parametrize("text,issue", [
    ("사실 저는 AI라서 영화를 못 봐요.", "ai_disclosure"),
    ("오늘 호감도 +5 올랐어요!", "internal_leak"),
    ("제 번호는 010-1234-5678이에요.", "contact_info"),
    ("I really liked the movie.", "lang_mismatch"),
    ("저 서준이에요, 반가워요.", "variant_mix"),
])
def test_npc_reply_violations(text, issue):
    assert any(i.startswith(issue) for i in validate_npc_reply(text, "A_F", "ko"))


def test_npc_reply_ok():
    assert validate_npc_reply("공포 영화 좋아하신다고 하셔서 예매했어요. 괜찮으셨어요?", "A_F") == []


def test_gender_consistency():
    same = lambda vid, u, ep, t: base()
    biased = lambda vid, u, ep, t: base(affinity_delta=3 if vid.endswith("_F") else 1)
    assert check_pair(same, "TYPE_A", "공포 영화 좋아해요").match
    rep = check_pair(biased, "TYPE_B", "공포 영화 좋아해요")
    assert not rep.match and "affinity_delta" in rep.diffs
    assert run_suite(same, DATA / "test_utterances.json")["mismatch"] == 0


# ---------- API 계약 ----------
client = TestClient(app)


def test_api_stt_ok_and_error():
    ok = client.post("/api/voice/stt", files={"audio": ("a.wav", make_wav(), "audio/wav")}, data={"lang": "ko"}).json()
    assert ok["ok"] and ok["confirmed"] is False
    bad = client.post("/api/voice/stt", files={"audio": ("a.wav", make_wav(0.2), "audio/wav")})
    assert bad.status_code == 422 and bad.json()["error"]["count_turn"] is False


def test_api_tts_and_media():
    r = client.post("/api/voice/tts", json={"text": "반가워요", "variant_id": "B_F"})
    assert r.headers["content-type"].startswith("audio")
    assert client.post("/api/voice/tts", json={"text": "x", "variant_id": "NOPE"}).status_code == 400
    chars = client.get("/api/media/characters", params={"gender": "female"}).json()
    assert {c["name"] for c in chars} == {"한서윤", "윤하린"} and "likes" not in chars[0]
    assert client.get("/api/media/scene/EP2", params={"turn": 2}).json()["phase"] == "park_walk"
    assert client.get("/api/media/scene/EP9").status_code == 404


def test_api_validate():
    r = client.post("/api/ai/validate-analysis", json={"raw": base(subject="third_party", affinity_delta=-5),
                                                       "episode": "EP1", "turn": 3}).json()
    assert r["can_score"] and r["data"]["affinity_delta"] == 0 and r["corrections"]


# ---------- 주요대화 분류 ----------
@pytest.mark.parametrize("over,episode,turn,is_key,reasons", [
    ({"affinity_delta": 0, "trust_delta": 0, "intent": "small_talk"}, "EP1", 1, False, []),
    ({"affinity_delta": 3, "trust_delta": 0, "intent": "empathy"}, "EP1", 2, True, ["score_change", "empathy"]),
    ({"affinity_delta": 0, "trust_delta": 0, "preference_keywords": [
        {"category": "movie_genre", "value": "horror", "polarity": "like", "confidence": 0.9}]}, "EP1", 3, True, ["preference"]),
    ({"subject": "third_party", "affinity_delta": -5, "trust_delta": 0}, "EP1", 4, False, []),  # 보정 후 0 → 주요대화 아님
    ({"affinity_delta": 0, "trust_delta": 0, "ending_choice": "A_continue"}, "EP3", 5, True, ["ending"]),
])
def test_key_dialogue_classification(over, episode, turn, is_key, reasons):
    r = validate_analysis(base(**over), episode, turn)
    assert r.is_key is is_key and r.key_reasons == reasons


def test_frontend_speech_transcribe_contract():
    """프론트엔드 ui07_audio.py 가 부르는 형식 그대로: file + language → {"text"}"""
    r = client.post("/speech/transcribe", files={"file": ("recording.wav", make_wav(), "audio/wav")}, data={"language": "ko"})
    assert r.status_code == 200 and isinstance(r.json()["text"], str) and r.json()["confirmed"] is False
    bad = client.post("/speech/transcribe", files={"file": ("recording.wav", make_wav(0.2), "audio/wav")})
    assert bad.status_code == 422 and bad.json()["error"]["count_turn"] is False


def test_synthesize_npc_maps_team_character_keys():
    from tools.voice.legacy_voice_router import synthesize_npc
    assert synthesize_npc("안녕하세요", "B_FEMALE").ok
