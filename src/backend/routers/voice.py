"""음성·미디어 FastAPI 라우터.

STT: OpenAI / Perso
TTS: 기존 캐릭터 음성 생성
BGM: 에피소드별 배경음
Perso: 사전 더빙

음성 인식 실패 시 턴과 점수에 반영하지 않는다.
"""

from __future__ import annotations

import logging
from pathlib import Path

from fastapi import (
    APIRouter,
    BackgroundTasks,
    File,
    Form,
    HTTPException,
    UploadFile
)
from fastapi.responses import (
    FileResponse,
    JSONResponse,
    Response
)
from pydantic import BaseModel, Field
from starlette.concurrency import run_in_threadpool

from backend.services.voice.bgm import bgm_path
from backend.services.voice.characters import variants
from backend.core.config.voice_config import settings
from backend.core.config.voice_errors import VoiceMediaError
from backend.integrations.voice.perso import (
    JobStore,
    PersoClient,
    dub_once,
    job_key
)
from backend.integrations.voice.stt import STTEngine
from backend.integrations.voice.tts import TTSEngine


log = logging.getLogger("uvicorn.error")  # 서버 터미널에 바로 보이도록
# ==========================================
# 라우터 및 엔진 초기화
# ==========================================
router = APIRouter()

_stt = STTEngine()
_tts = TTSEngine()

_store = JobStore(
    settings.data_dir / "perso_jobs.json"
)


# ==========================================
# 공통 오류 응답
# ==========================================
def _err(e: VoiceMediaError, status: int = 422) -> JSONResponse:
    """음성 오류 응답. 서버 터미널에 원인 코드를 남기고, 화면에는 사용자 안내 문구(detail)를 보여줌"""
    log.warning("음성 처리 실패 %s %s", e.code, (e.detail or "")[:200])
    body = {"ok": False, "error": e.to_dict(), "detail": f"{e.spec.user_message or '음성 처리에 실패했어요.'} ({e.code})"}
    return JSONResponse(status_code=status, content=body)


# ==========================================
# 음성 인식 API
# OpenAI / Perso 공통
# ==========================================
@router.post("/voice/stt")
async def stt(
    audio: UploadFile = File(...),
    lang: str = Form("ko")
):

    data = await audio.read()

    try:

        # STT 처리 중 FastAPI 이벤트 루프 블로킹 방지
        res = await run_in_threadpool(
            _stt.transcribe,
            data,
            lang,
            audio.filename or "speech.wav"
        )

    except VoiceMediaError as e:

        return _err(
            e,
            503 if e.code == "V008_STT_API_FAIL" else 422
        )

    # 사용자 확정 전 후보 텍스트
    return {
        "ok": True,
        "result": res.to_dict(),
        "confirmed": False
    }


# ==========================================
# 프론트엔드 호환 STT 라우터
# POST /speech/transcribe
# ==========================================
speech_router = APIRouter()


@speech_router.post("/speech/transcribe")
async def speech_transcribe(
    file: UploadFile = File(...),
    language: str = Form("ko")
):

    data = await file.read()

    try:

        # Perso STT 작업 중 다른 API 요청 처리 가능
        res = await run_in_threadpool(
            _stt.transcribe,
            data,
            language,
            file.filename or "recording.wav"
        )

    except VoiceMediaError as e:

        return _err(
            e,
            503 if e.code == "V008_STT_API_FAIL" else 422
        )

    d = res.to_dict()
    log.info("STT 완료 %s %.1f초 → %d자", d["lang"], d["duration_sec"], len(d["text"]))

    # 기존 프론트엔드 응답 구조 유지
    return {
        "text": d["text"],
        "language": d["lang"],
        "needs_review": d["needs_review"],
        "warnings": d["warnings"],
        "confirmed": False
    }


# ==========================================
# 캐릭터 음성 매핑
# ==========================================
CHARACTER_TO_VARIANT = {
    "A_MALE": "A_M",
    "A_FEMALE": "A_F",
    "B_MALE": "B_M",
    "B_FEMALE": "B_F"
}


# ==========================================
# NPC 음성 생성
# ==========================================
def synthesize_npc(text: str, character_key: str, lang: str = "ko", affinity: float | None = None,
                   previous_text: str | None = None):
    """게임 라우터(/games/{id}/tts)에서 호출: DB에서 꺼낸 NPC 대사 → 캐릭터 목소리 mp3 (TTSResult)
    previous_text: 바로 앞 사용자 발화(선택). 넘기면 타입캐스트가 문맥에 맞는 감정으로 읽음"""
    vid = CHARACTER_TO_VARIANT.get(character_key, character_key)
    return _tts.synthesize(text, vid, lang, affinity=affinity, previous_text=previous_text)


# ==========================================
# TTS 요청 데이터
# ==========================================
class TTSIn(BaseModel):

    text: str = Field(..., max_length=1000)

    variant_id: str

    lang: str = "ko"


# ==========================================
# TTS API
# ==========================================
@router.post("/voice/tts")
def tts(body: TTSIn):

    if body.variant_id not in variants():

        raise HTTPException(
            400,
            "unknown variant_id"
        )

    r = _tts.synthesize(
        body.text,
        body.variant_id,
        body.lang
    )

    # 음성 생성 실패 시 텍스트로 게임 진행
    if not r.ok:

        return {
            "ok": False,
            "fallback": "text_only",
            "text": body.text,
            "error_code": r.error_code
        }

    return Response(
        r.audio,
        media_type=r.mime,
        headers={
            "X-TTS-Cached": str(r.cached).lower()
        }
    )


# ==========================================
# 에피소드별 배경음
# ==========================================
@router.get("/media/bgm/{episode}")
def bgm(episode: int):
    """에피소드 배경음 MP3 반환."""

    p = bgm_path(episode)

    if p is None:

        raise HTTPException(
            404,
            "bgm not found"
        )

    return FileResponse(
        p,
        media_type="audio/mpeg"
    )


# ==========================================
# Perso 사전 더빙 요청 데이터
# ==========================================
class DubIn(BaseModel):

    source_file: str

    target_lang: str = "en"

    kind: str = Field(
        "video",
        pattern="^(video|audio)$"
    )

    retry_failed: bool = False


# ==========================================
# Perso 백그라운드 더빙 처리
# ==========================================
def _run_dub(body: DubIn):

    try:

        dub_once(
            PersoClient(),
            _store,
            Path(body.source_file),
            body.target_lang,
            body.kind,
            body.retry_failed
        )

    except VoiceMediaError:

        pass


# ==========================================
# Perso 더빙 작업 생성
# ==========================================
@router.post("/perso/dub")
def perso_dub(
    body: DubIn,
    bg: BackgroundTasks
):

    p = Path(body.source_file)

    if not p.exists():

        raise HTTPException(
            404,
            "source_file not found"
        )

    key = job_key(
        p,
        body.target_lang
    )

    existing = _store.get(key)

    # 중복 작업 생성 방지
    if existing and existing.status in (
        "Requested",
        "Pending"
    ):

        return {
            "key": key,
            "status": existing.status,
            "duplicate": True
        }

    bg.add_task(
        _run_dub,
        body
    )

    return {
        "key": key,
        "status": "Accepted"
    }


# ==========================================
# Perso 작업 상태 조회
# ==========================================
@router.get("/perso/jobs/{key}")
def perso_job(key: str):

    job = _store.get(key)

    if not job:

        raise HTTPException(
            404,
            "job not found"
        )

    return job.__dict__