"""MEDIA-003~005 Perso AI 더빙 클라이언트.
용도: 한국어 원본 음성·영상을 다른 언어로 '사전' 더빙. 실시간 대화에는 쓰지 않는다(지연·비용). (캐릭터 소개 음성은 만들지 않음, 12/02)
흐름: spaces → SAS 토큰 → Azure Blob PUT → 업로드 등록(mediaSeq) → queue → translate → progress 폴링 → download.
API 규격 출처: https://developers.perso.ai/llms.txt (2026-11 확인)."""
from __future__ import annotations

import hashlib
import json
import time
import urllib.parse
from dataclasses import dataclass, asdict
from pathlib import Path
from typing import Callable

import httpx

from backend.core.config.voice_config import VoiceSettings, settings as default_settings
from backend.core.config.voice_errors import VoiceMediaError

DONE, FAILED = "Completed", "Failed"

# 크레딧 = 미디어 초(정수) × 초당 단가 × 대상 언어 수  (developers.perso.ai/llms.txt)
# 초당 단가는 perso.ai/pricing PRO 플랜 환산값(10,800크레딧 = Linnet 4 180분 / Nightingale 45분 / Finch 900분)에서 역산.
# 실제 차감액은 요청 전 GET .../media/quota 의 promotionExpectedUsedQuota로 확인할 것.
CREDIT_RATE_PER_SEC = {"LINNET4": 1.0, "NIGHTINGALE": 4.0, "FINCH": 0.2}


def estimate_credits(seconds: float, n_langs: int, model: str = "LINNET4") -> float:
    """사전 예산용 추정치. 초는 정수로 올림(공식 문서는 반올림 방식 미공개 → 보수적으로 올림)."""
    import math
    return math.ceil(seconds) * CREDIT_RATE_PER_SEC[model] * n_langs


@dataclass
class PersoJob:
    key: str                 # 중복 방지 키 = sha(원본파일)+언어
    source_file: str
    target_lang: str
    media_seq: int | None = None
    project_seq: int | None = None
    status: str = "Requested"
    progress: int = 0
    download_url: str | None = None
    failure_reason: str | None = None
    updated_at: float = 0.0


class JobStore:
    """작업 상태 저장소(임시: JSON 파일). DB 연동 시 media_assets 테이블로 교체(성수경 협의)."""

    def __init__(self, path: Path):
        self.path = path

    def _load(self) -> dict:
        return json.loads(self.path.read_text(encoding="utf-8")) if self.path.exists() else {}

    def get(self, key: str) -> PersoJob | None:
        d = self._load().get(key)
        return PersoJob(**d) if d else None

    def put(self, job: PersoJob) -> None:
        data = self._load()
        job.updated_at = time.time()
        data[job.key] = asdict(job)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def job_key(file_path: Path, target_lang: str) -> str:
    return hashlib.sha256(file_path.read_bytes()).hexdigest()[:16] + f"_{target_lang}"


class PersoClient:
    def __init__(self, cfg: VoiceSettings = default_settings, transport: httpx.BaseTransport | None = None,
                 sleep: Callable[[float], None] = time.sleep):
        if not cfg.perso_api_key and transport is None:
            raise VoiceMediaError("P001_PERSO_AUTH", "PERSO_API_KEY 미설정")
        self.cfg = cfg
        self.sleep = sleep
        self.api = httpx.Client(base_url=cfg.perso_base_url, transport=transport, timeout=cfg.api_timeout_sec,
                                headers={"XP-API-KEY": cfg.perso_api_key})
        self.blob = httpx.Client(transport=transport, timeout=600)  # Azure Blob: API 키 보내지 않음
        self._space_seq = int(cfg.perso_space_seq) if cfg.perso_space_seq else None

    # ---- 공통 요청: 401/403 즉시 중단, 429/5xx 지수 백오프(상한 있음) ----
    def _req(self, method: str, url: str, **kw) -> dict:
        for attempt in range(self.cfg.max_retries + 1):
            r = self.api.request(method, url, **kw)
            if r.status_code in (401, 403):
                raise VoiceMediaError("P001_PERSO_AUTH", f"{r.status_code} {url}")
            if r.status_code == 429 or r.status_code >= 500:
                if attempt < self.cfg.max_retries:
                    self.sleep(2 ** (attempt + 1))
                    continue
                raise VoiceMediaError("P002_PERSO_QUOTA" if r.status_code == 429 else "P003_PERSO_FAILED",
                                      f"{r.status_code} {url}")
            r.raise_for_status()
            return r.json() if r.content else {}
        raise VoiceMediaError("P003_PERSO_FAILED", url)

    @property
    def space_seq(self) -> int:
        if self._space_seq is None:
            spaces = self._req("GET", "/portal/api/v1/spaces").get("result", [])
            match = [s for s in spaces if s.get("serviceType") == "video_translator"] or spaces
            if not match:
                raise VoiceMediaError("P001_PERSO_AUTH", "사용 가능한 space 없음")
            self._space_seq = int(match[0]["spaceSeq"])
        return self._space_seq

    def upload(self, path: Path, kind: str = "video") -> int:
        """kind: video | audio. 반환: mediaSeq"""
        name = path.name
        sas = self._req("GET", "/file/api/upload/sas-token", params={"fileName": name})
        blob_url = sas["blobSasUrl"]
        r = self.blob.put(blob_url, content=path.read_bytes(),
                          headers={"x-ms-blob-type": "BlockBlob", "Content-Type": "application/octet-stream"})
        if r.status_code == 403:
            raise VoiceMediaError("P004_PERSO_TIMEOUT", "SAS 만료 → 재요청 필요")
        r.raise_for_status()
        reg = self._req("PUT", f"/file/api/upload/{kind}", json={
            "spaceSeq": self.space_seq, "fileUrl": blob_url.split("?", 1)[0], "fileName": name, "sttMode": False})
        return int(reg["seq"])

    def translate(self, media_seq: int, target_lang: str, is_video: bool = True, source_lang: str = "ko",
                  lip_sync: bool = False) -> int:
        self._req("PUT", f"/video-translator/api/v1/projects/spaces/{self.space_seq}/queue")
        res = self._req("POST", f"/video-translator/api/v1/projects/spaces/{self.space_seq}/translate", json={
            "mediaSeq": media_seq, "isVideoProject": is_video, "sourceLanguageCode": source_lang,
            "targetLanguages": [{"languageCode": target_lang}], "numberOfSpeakers": 1,
            "preferredSpeedType": "GREEN", "withLipSync": lip_sync,
        })
        return int(res["result"]["startGenerateProjectIdList"][0])

    def progress(self, project_seq: int) -> dict:
        # 주의: progress 경로만 'space' 단수형
        return self._req("GET", f"/video-translator/api/v1/projects/{project_seq}/space/{self.space_seq}/progress")["result"]

    def wait(self, project_seq: int, interval: float = 5.0, max_wait: float = 1800) -> dict:
        deadline = time.monotonic() + max_wait
        while time.monotonic() < deadline:
            p = self.progress(project_seq)
            if p.get("progressReason") == DONE:
                return p
            if p.get("progressReason") == FAILED or p.get("hasFailed"):
                raise VoiceMediaError("P003_PERSO_FAILED", str(p.get("failureReason")))
            self.sleep(max(interval, 5.0))
        raise VoiceMediaError("P004_PERSO_TIMEOUT", f"project {project_seq}")

    def download_link(self, project_seq: int, target: str = "dubbingVideo") -> str:
        """target: dubbingVideo | voiceAudio | translatedAudio | voicewithBackgroundAudio ..."""
        res = self._req("GET", f"/video-translator/api/v1/projects/{project_seq}/spaces/{self.space_seq}/download",
                        params={"target": target})["result"]
        rel = next((v for v in _walk_strings(res) if v.startswith("/") or "." in v.rsplit("/", 1)[-1]), None)
        if not rel:
            raise VoiceMediaError("P003_PERSO_FAILED", f"download link 없음: {res}")
        return rel if rel.startswith("http") else self.cfg.perso_media_url + urllib.parse.quote(rel)

    def plan_status(self) -> dict:
        """planTier, remainingQuota.remainingQuota, resetDateTime 등. 402 VT4021 = 크레딧 부족"""
        return self._req("GET", f"/video-translator/api/v1/projects/spaces/{self.space_seq}/plan/status")


def _walk_strings(obj):
    if isinstance(obj, str):
        yield obj
    elif isinstance(obj, dict):
        for v in obj.values():
            yield from _walk_strings(v)
    elif isinstance(obj, list):
        for v in obj:
            yield from _walk_strings(v)


def dub_once(client: PersoClient, store: JobStore, path: Path, target_lang: str, kind: str = "video",
             retry_failed: bool = False) -> PersoJob:
    """멱등 더빙: 같은 파일·언어는 한 번만 요청(MEDIA-004). 진행 중이면 기존 작업을 이어서 폴링.
    실패한 작업은 retry_failed=True일 때만 새로 요청(크레딧 낭비 방지)."""
    key = job_key(path, target_lang)
    job = store.get(key) or PersoJob(key=key, source_file=str(path), target_lang=target_lang)
    if job.status == DONE and job.download_url:
        return job
    if job.status == FAILED:
        if not retry_failed:
            return job
        job.project_seq, job.failure_reason = None, None
    try:
        if job.project_seq is None:
            job.media_seq = job.media_seq or client.upload(path, kind)
            job.project_seq = client.translate(job.media_seq, target_lang, is_video=(kind == "video"))
            job.status = "Requested"
            store.put(job)
        p = client.wait(job.project_seq)
        job.status, job.progress = DONE, int(p.get("progress", 100))
        job.download_url = client.download_link(job.project_seq, "dubbingVideo" if kind == "video" else "voiceAudio")
    except VoiceMediaError as e:
        job.status = FAILED if e.code != "P004_PERSO_TIMEOUT" else "Pending"
        job.failure_reason = e.code + ": " + e.detail
    store.put(job)
    return job
