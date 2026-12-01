import json

import httpx
import pytest

from backend.services.voice import media
from backend.core.voice_errors import VoiceMediaError
from backend.integrations.voice.perso import JobStore, PersoClient, dub_once


class FakePerso:
    """Perso API 흐름 시뮬레이터: spaces→sas→blob→register→queue→translate→progress→download."""

    def __init__(self, fail_auth=False, rate_limit_times=0, progress_seq=("Transcribing", "Completed")):
        self.fail_auth, self.rl, self.progress_seq = fail_auth, rate_limit_times, list(progress_seq)
        self.calls = []

    def __call__(self, req: httpx.Request) -> httpx.Response:
        p = req.url.path
        self.calls.append((req.method, p))
        if "blob.core" in req.url.host:
            assert "XP-API-KEY" not in req.headers  # Blob 업로드에는 키를 보내지 않음
            return httpx.Response(201)
        if self.fail_auth:
            return httpx.Response(401)
        if p.endswith("/translate") and self.rl > 0:
            self.rl -= 1
            return httpx.Response(429)
        if p == "/portal/api/v1/spaces":
            return httpx.Response(200, json={"result": [{"spaceSeq": 7, "serviceType": "video_translator"}]})
        if p == "/file/api/upload/sas-token":
            return httpx.Response(200, json={"blobSasUrl": "https://x.blob.core.windows.net/c/intro.mp4?sig=abc"})
        if p.startswith("/file/api/upload/"):
            assert json.loads(req.content)["fileUrl"].endswith("intro.mp4")  # 쿼리스트링 제거 확인
            return httpx.Response(200, json={"seq": 101})
        if p.endswith("/queue"):
            return httpx.Response(200, json={})
        if p.endswith("/translate"):
            body = json.loads(req.content)
            assert body["targetLanguages"] == [{"languageCode": "en"}] and body["mediaSeq"] == 101
            return httpx.Response(200, json={"result": {"startGenerateProjectIdList": [555]}})
        if "/space/7/progress" in p:
            reason = self.progress_seq.pop(0) if len(self.progress_seq) > 1 else self.progress_seq[0]
            return httpx.Response(200, json={"result": {"progressReason": reason, "progress": 100 if reason == "Completed" else 40,
                                                        "hasFailed": reason == "Failed", "failureReason": "engine"}})
        if p.endswith("/download"):
            return httpx.Response(200, json={"result": {"videoFile": {"videoDownloadLink": "/media/out en.mp4"}}})
        return httpx.Response(404)


@pytest.fixture
def src(tmp_path):
    f = tmp_path / "intro.mp4"
    f.write_bytes(b"fakevideo")
    return f


def _client(cfg, fake):
    return PersoClient(cfg, transport=httpx.MockTransport(fake), sleep=lambda s: None)


def test_perso_full_flow_and_idempotent(cfg, src, tmp_path):
    fake = FakePerso()
    store = JobStore(tmp_path / "jobs.json")
    job = dub_once(_client(cfg, fake), store, src, "en")
    assert job.status == "Completed" and job.download_url == "https://portal-media.perso.ai/media/out%20en.mp4"
    n = len(fake.calls)
    again = dub_once(_client(cfg, fake), store, src, "en")
    assert again.status == "Completed" and len(fake.calls) == n  # 같은 파일·언어 재요청 없음


def test_perso_auth_fail(cfg, src, tmp_path):
    job = dub_once(_client(cfg, FakePerso(fail_auth=True)), JobStore(tmp_path / "j.json"), src, "en")
    assert job.status == "Failed" and job.failure_reason.startswith("P001")


def test_perso_rate_limit_backoff(cfg, src, tmp_path):
    job = dub_once(_client(cfg, FakePerso(rate_limit_times=2)), JobStore(tmp_path / "j.json"), src, "en")
    assert job.status == "Completed"


def test_perso_failed_not_rerequested_without_flag(cfg, src, tmp_path):
    store = JobStore(tmp_path / "j.json")
    fake = FakePerso(progress_seq=("Failed",))
    assert dub_once(_client(cfg, fake), store, src, "en").status == "Failed"
    n = len(fake.calls)
    assert dub_once(_client(cfg, fake), store, src, "en").status == "Failed" and len(fake.calls) == n


def test_perso_requires_key(cfg):
    from dataclasses import replace
    with pytest.raises(VoiceMediaError):
        PersoClient(replace(cfg, perso_api_key=""))


# ---------- 미디어 선택 ----------
def _touch(root, rel):
    p = root / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(b"x")


def test_scene_missing_layers_are_skipped(tmp_path):
    _touch(tmp_path, "assets/audio/ep1/bgm_lofi_jazz.mp3")
    s = media.scene_media("EP1", root=tmp_path)
    assert [l["key"] for l in s["layers"]] == ["bgm"] and len(s["missing"]) >= 2 and s["background_image"] is None


def test_ep2_phase_and_genre(tmp_path):
    _touch(tmp_path, "assets/audio/ep2/credits_horror.mp3")
    _touch(tmp_path, "assets/movies/poster_horror.png")
    s1 = media.scene_media("EP2", turn=1, genre="horror", root=tmp_path)
    s3 = media.scene_media("EP2", turn=3, genre="horror", root=tmp_path)
    assert s1["phase"] == "theater_exit" and s1["movie_poster"] and s1["layers"][0]["key"] == "credits_music"
    assert s3["phase"] == "park_walk"
    assert media.scene_media("EP2", 1, "unknown_genre", root=tmp_path)["genre"] == "drama"


def test_intro_fallback_never_mixes_variants(tmp_path):
    _touch(tmp_path, "assets/intro/A_M/intro_ko.mp3")   # 다른 성별 버전 파일만 존재
    r = media.intro_media("A_F", "en", root=tmp_path)
    assert r["kind"] == "image" and r["file"] is None and r["name"] == "한서윤"
    _touch(tmp_path, "assets/intro/A_F/intro_ko.mp3")
    r = media.intro_media("A_F", "en", root=tmp_path)
    assert r["kind"] == "audio" and r["lang"] == "ko" and r["fallback_used"] and "A_F" in r["file"]


def test_checklist_covers_all_assets(tmp_path):
    rows = media.asset_checklist(tmp_path)
    paths = {r["path"] for r in rows}
    assert "assets/audio/ep3/amb_pub_crowd_cheers.mp3" in paths and "assets/movies/poster_sf.png" in paths
    assert sum("character/intro_audio" == r["category"] for r in rows) == 4 * 2


def test_credit_estimate_formula():
    from backend.integrations.voice.perso import estimate_credits
    # 20초 × 3개 언어: Linnet 4(1/초)=60, Nightingale(4/초)=240, Finch(0.2/초)=12, 소수 초는 올림
    assert estimate_credits(20, 3) == 60
    assert estimate_credits(20, 3, "NIGHTINGALE") == 240
    assert estimate_credits(19.2, 3, "FINCH") == 12
