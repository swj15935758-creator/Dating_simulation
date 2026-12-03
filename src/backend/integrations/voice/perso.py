"""MEDIA-003~005 Perso AI 연동 클라이언트.

기능:
- 음성 및 영상 업로드
- Perso STT 음성 인식
- 사전 더빙
- 작업 상태 폴링
- STT 스크립트 조회
- 결과 다운로드

API 규격: https://developers.perso.ai/llms.txt
"""

from __future__ import annotations

import hashlib
import json
import time
import urllib.parse
from dataclasses import dataclass, asdict
from pathlib import Path
from typing import Callable

import httpx

from backend.core.config.voice_config import (
    VoiceSettings,
    settings as default_settings
)
from backend.core.config.voice_errors import VoiceMediaError


DONE, FAILED = "Completed", "Failed"


# ==========================================
# 크레딧 계산
# ==========================================
CREDIT_RATE_PER_SEC = {
    "LINNET4": 1.0,
    "NIGHTINGALE": 4.0,
    "FINCH": 0.2
}


def estimate_credits(
    seconds: float,
    n_langs: int,
    model: str = "LINNET4"
) -> float:
    """기존 더빙 작업 사전 예산용 추정치."""

    import math

    return (
        math.ceil(seconds)
        * CREDIT_RATE_PER_SEC[model]
        * n_langs
    )


# ==========================================
# Perso 작업 정보
# ==========================================
@dataclass
class PersoJob:

    key: str
    source_file: str
    target_lang: str

    media_seq: int | None = None
    project_seq: int | None = None

    status: str = "Requested"
    progress: int = 0

    download_url: str | None = None
    failure_reason: str | None = None

    updated_at: float = 0.0


# ==========================================
# 작업 상태 저장소
# ==========================================
class JobStore:
    """작업 상태를 JSON 파일에 저장한다."""

    def __init__(self, path: Path):

        self.path = path

    def _load(self) -> dict:

        return (
            json.loads(
                self.path.read_text(encoding="utf-8")
            )
            if self.path.exists()
            else {}
        )

    def get(self, key: str) -> PersoJob | None:

        d = self._load().get(key)

        return PersoJob(**d) if d else None

    def put(self, job: PersoJob) -> None:

        data = self._load()

        job.updated_at = time.time()

        data[job.key] = asdict(job)

        self.path.parent.mkdir(
            parents=True,
            exist_ok=True
        )

        self.path.write_text(
            json.dumps(
                data,
                ensure_ascii=False,
                indent=2
            ),
            encoding="utf-8"
        )


def job_key(file_path: Path, target_lang: str) -> str:

    return (
        hashlib.sha256(
            file_path.read_bytes()
        ).hexdigest()[:16]
        + f"_{target_lang}"
    )


# ==========================================
# Perso API 클라이언트
# ==========================================
class PersoClient:

    def __init__(
        self,
        cfg: VoiceSettings = default_settings,
        transport: httpx.BaseTransport | None = None,
        sleep: Callable[[float], None] = time.sleep
    ):

        if not cfg.perso_api_key and transport is None:

            raise VoiceMediaError(
                "P001_PERSO_AUTH",
                "PERSO_API_KEY 미설정"
            )

        self.cfg = cfg
        self.sleep = sleep

        self.api = httpx.Client(
            base_url=cfg.perso_base_url,
            transport=transport,
            timeout=cfg.api_timeout_sec,
            headers={
                "XP-API-KEY": cfg.perso_api_key
            }
        )

        # Azure Blob에는 Perso API 키를 전달하지 않음
        self.blob = httpx.Client(
            transport=transport,
            timeout=600
        )

        self._space_seq = (
            int(cfg.perso_space_seq)
            if cfg.perso_space_seq
            else None
        )

    # ==========================================
    # 공통 API 요청
    # ==========================================
    def _req(
        self,
        method: str,
        url: str,
        **kw
    ) -> dict:

        for attempt in range(
            self.cfg.max_retries + 1
        ):

            r = self.api.request(
                method,
                url,
                **kw
            )

            if r.status_code in (401, 403):

                raise VoiceMediaError(
                    "P001_PERSO_AUTH",
                    f"{r.status_code} {url}"
                )

            if r.status_code == 429 or r.status_code >= 500:

                if attempt < self.cfg.max_retries:

                    self.sleep(
                        2 ** (attempt + 1)
                    )

                    continue

                raise VoiceMediaError(
                    "P002_PERSO_QUOTA"
                    if r.status_code == 429
                    else "P003_PERSO_FAILED",
                    f"{r.status_code} {url}"
                )

            r.raise_for_status()

            return r.json() if r.content else {}

        raise VoiceMediaError(
            "P003_PERSO_FAILED",
            url
        )

    # ==========================================
    # Perso 스페이스 조회
    # ==========================================
    @property
    def space_seq(self) -> int:

        if self._space_seq is None:

            spaces = self._req(
                "GET",
                "/portal/api/v1/spaces"
            ).get("result", [])

            match = [
                s for s in spaces
                if s.get("serviceType") == "video_translator"
            ] or spaces

            if not match:

                raise VoiceMediaError(
                    "P001_PERSO_AUTH",
                    "사용 가능한 space 없음"
                )

            self._space_seq = int(
                match[0]["spaceSeq"]
            )

        return self._space_seq

    # ==========================================
    # 음성 및 영상 파일 업로드
    # STT 모드 추가
    # ==========================================
    def upload(
        self,
        path: Path,
        kind: str = "video",
        stt_mode: bool = False
    ) -> int:
        """kind: video | audio. 반환: mediaSeq"""

        name = path.name

        # SAS 토큰 발급
        sas = self._req(
            "GET",
            "/file/api/upload/sas-token",
            params={
                "fileName": name
            }
        )

        blob_url = sas["blobSasUrl"]

        # Azure Blob 파일 업로드
        r = self.blob.put(
            blob_url,
            content=path.read_bytes(),
            headers={
                "x-ms-blob-type": "BlockBlob",
                "Content-Type": "application/octet-stream"
            }
        )

        if r.status_code == 403:

            raise VoiceMediaError(
                "P004_PERSO_TIMEOUT",
                "SAS 만료 → 재요청 필요"
            )

        r.raise_for_status()

        # 업로드 파일 등록
        reg = self._req(
            "PUT",
            f"/file/api/upload/{kind}",
            json={
                "spaceSeq": self.space_seq,
                "fileUrl": blob_url.split("?", 1)[0],
                "fileName": name,
                "sttMode": stt_mode
            }
        )

        return int(reg["seq"])

    # ==========================================
    # Perso STT 작업 생성 (신규)
    # ==========================================
    def create_stt(
        self,
        media_seq: int
    ) -> int:

        # 스페이스 작업 큐 초기화
        self._req(
            "PUT",
            f"/video-translator/api/v1/projects/spaces/{self.space_seq}/queue"
        )

        # 유료 STT 작업 중복 생성 방지를 위해
        # POST 요청은 자동 재시도하지 않음
        res = self.api.post(
            f"/video-translator/api/v1/projects/spaces/{self.space_seq}/stt",
            json={
                "mediaSeq": media_seq,
                "isVideoProject": False
            }
        )

        if res.status_code in (401, 403):

            raise VoiceMediaError(
                "P001_PERSO_AUTH",
                f"STT 인증 실패: {res.status_code}"
            )

        if res.status_code in (402, 429):

            raise VoiceMediaError(
                "P002_PERSO_QUOTA",
                f"STT 사용량 제한: {res.status_code}"
            )

        res.raise_for_status()

        projects = res.json().get(
            "result", {}
        ).get(
            "startGenerateProjectIdList", []
        )

        if not projects:

            raise VoiceMediaError(
                "P003_PERSO_FAILED",
                "STT projectSeq 발급 실패"
            )

        return int(projects[0])

    # ==========================================
    # Perso STT 스크립트 조회 (신규)
    # ==========================================
    def get_stt_script(
        self,
        project_seq: int
    ) -> str:

        sentences = []
        params = {}
        seen_cursors = set()

        while True:

            res = self._req(
                "GET",
                f"/video-translator/api/v1/projects/{project_seq}/spaces/{self.space_seq}/stt/script",
                params=params
            )

            sentences.extend(
                res.get("sentences", [])
            )

            # 추가 페이지 없음
            if not res.get("hasNext"):

                break

            cursor = res.get("nextCursorId")

            # 잘못된 페이지 반복 방지
            if cursor is None or cursor in seen_cursors:

                raise VoiceMediaError(
                    "P003_PERSO_FAILED",
                    "Invalid script cursor"
                )

            seen_cursors.add(cursor)

            params["cursorId"] = cursor

        # 발화 시간 순서대로 정렬
        sentences.sort(
            key=lambda s: s.get("offsetMs", 0)
        )

        # 인식된 문장 결합
        text = " ".join(
            s["originalText"]
            for s in sentences
            if s.get("originalText")
        ).strip()

        return text

    # ==========================================
    # 기존 더빙 작업 생성
    # ==========================================
    def translate(
        self,
        media_seq: int,
        target_lang: str,
        is_video: bool = True,
        source_lang: str = "ko",
        lip_sync: bool = False
    ) -> int:

        self._req(
            "PUT",
            f"/video-translator/api/v1/projects/spaces/{self.space_seq}/queue"
        )

        res = self._req(
            "POST",
            f"/video-translator/api/v1/projects/spaces/{self.space_seq}/translate",
            json={
                "mediaSeq": media_seq,
                "isVideoProject": is_video,
                "sourceLanguageCode": source_lang,
                "targetLanguages": [
                    {
                        "languageCode": target_lang
                    }
                ],
                "numberOfSpeakers": 1,
                "preferredSpeedType": "GREEN",
                "withLipSync": lip_sync
            }
        )

        return int(
            res["result"]["startGenerateProjectIdList"][0]
        )

    # ==========================================
    # 작업 진행 상태 조회
    # ==========================================
    def progress(
        self,
        project_seq: int
    ) -> dict:

        # progress 경로는 space 단수형 사용
        return self._req(
            "GET",
            f"/video-translator/api/v1/projects/{project_seq}/space/{self.space_seq}/progress"
        )["result"]

    # ==========================================
    # 작업 완료 대기
    # STT 및 더빙 공통 사용
    # ==========================================
    def wait(
        self,
        project_seq: int,
        interval: float = 5.0,
        max_wait: float = 1800
    ) -> dict:

        deadline = time.monotonic() + max_wait

        while time.monotonic() < deadline:

            p = self.progress(project_seq)

            if p.get("progressReason") == DONE:

                return p

            if (
                p.get("progressReason") == FAILED
                or p.get("hasFailed")
            ):

                raise VoiceMediaError(
                    "P003_PERSO_FAILED",
                    str(p.get("failureReason"))
                )

            # 최소 5초 간격으로 상태 조회
            self.sleep(
                max(interval, 5.0)
            )

        raise VoiceMediaError(
            "P004_PERSO_TIMEOUT",
            f"project {project_seq}"
        )

    # ==========================================
    # 결과 다운로드 링크 조회
    # ==========================================
    def download_link(
        self,
        project_seq: int,
        target: str = "dubbingVideo"
    ) -> str:

        res = self._req(
            "GET",
            f"/video-translator/api/v1/projects/{project_seq}/spaces/{self.space_seq}/download",
            params={
                "target": target
            }
        )["result"]

        rel = next(
            (
                v for v in _walk_strings(res)
                if v.startswith("/")
                or "." in v.rsplit("/", 1)[-1]
            ),
            None
        )

        if not rel:

            raise VoiceMediaError(
                "P003_PERSO_FAILED",
                f"download link 없음: {res}"
            )

        return (
            rel
            if rel.startswith("http")
            else self.cfg.perso_media_url
            + urllib.parse.quote(rel)
        )

    # ==========================================
    # Perso 사용량 조회
    # ==========================================
    def plan_status(self) -> dict:

        return self._req(
            "GET",
            f"/video-translator/api/v1/projects/spaces/{self.space_seq}/plan/status"
        )


# ==========================================
# 응답 문자열 탐색
# ==========================================
def _walk_strings(obj):

    if isinstance(obj, str):

        yield obj

    elif isinstance(obj, dict):

        for v in obj.values():

            yield from _walk_strings(v)

    elif isinstance(obj, list):

        for v in obj:

            yield from _walk_strings(v)


# ==========================================
# 기존 더빙 작업 처리
# ==========================================
def dub_once(
    client: PersoClient,
    store: JobStore,
    path: Path,
    target_lang: str,
    kind: str = "video",
    retry_failed: bool = False
) -> PersoJob:
    """같은 파일과 언어에 대한 중복 더빙 작업을 방지한다."""

    key = job_key(
        path,
        target_lang
    )

    job = store.get(key) or PersoJob(
        key=key,
        source_file=str(path),
        target_lang=target_lang
    )

    if job.status == DONE and job.download_url:

        return job

    if job.status == FAILED:

        if not retry_failed:

            return job

        job.project_seq = None
        job.failure_reason = None

    try:

        if job.project_seq is None:

            job.media_seq = (
                job.media_seq
                or client.upload(path, kind)
            )

            job.project_seq = client.translate(
                job.media_seq,
                target_lang,
                is_video=(kind == "video")
            )

            job.status = "Requested"

            store.put(job)

        p = client.wait(
            job.project_seq
        )

        job.status = DONE

        job.progress = int(
            p.get("progress", 100)
        )

        job.download_url = client.download_link(
            job.project_seq,
            "dubbingVideo"
            if kind == "video"
            else "voiceAudio"
        )

    except VoiceMediaError as e:

        job.status = (
            FAILED
            if e.code != "P004_PERSO_TIMEOUT"
            else "Pending"
        )

        job.failure_reason = (
            e.code + ": " + e.detail
        )

    store.put(job)

    return job