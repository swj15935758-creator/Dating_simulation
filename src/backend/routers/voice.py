"""음성·미디어 FastAPI 라우터. 신의진(라우터·통합)의 메인 앱에 include_router 로 붙인다.
모든 오류 응답에는 count_turn=false, apply_score=false 가 포함된다(턴·점수 미반영 보장)."""
from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, BackgroundTasks, File, Form, HTTPException, Query, UploadFile
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel, Field

from backend.services.voice import media
from backend.services.voice.characters import list_by_gender, variants
from backend.core.voice_config import settings
from backend.core.voice_errors import VoiceMediaError
from backend.integrations.voice.perso import JobStore, PersoClient, dub_once, job_key
from backend.integrations.voice.stt import STTEngine
from backend.integrations.voice.tts import TTSEngine
from backend.services.voice.validator import validate_analysis, validate_npc_reply

router = APIRouter()
_stt, _tts = STTEngine(), TTSEngine()
_store = JobStore(settings.data_dir / "perso_jobs.json")


def _err(e: VoiceMediaError, status: int = 422) -> JSONResponse:
    return JSONResponse(status_code=status, content={"ok": False, "error": e.to_dict()})


# ---------- 음성 ----------
@router.post("/voice/stt")
async def stt(audio: UploadFile = File(...), lang: str = Form("ko")):
    data = await audio.read()
    try:
        res = _stt.transcribe(data, lang, audio.filename or "speech.wav")
    except VoiceMediaError as e:
        return _err(e, 503 if e.code == "V008_STT_API_FAIL" else 422)
    return {"ok": True, "result": res.to_dict(), "confirmed": False}  # 사용자 확정 전 후보 텍스트


# 프론트엔드(src/frontend/components/ui07_audio.py) 호환 주소: POST /speech/transcribe
#   요청: multipart file=<녹음>, data language=ko|en   →   응답: {"text": "...", ...}
#   실패: 422/503 + {"ok": false, "error": {...}} (턴·점수 미반영)
speech_router = APIRouter()


@speech_router.post("/speech/transcribe")
async def speech_transcribe(file: UploadFile = File(...), language: str = Form("ko")):
    data = await file.read()
    try:
        res = _stt.transcribe(data, language, file.filename or "recording.wav")
    except VoiceMediaError as e:
        return _err(e, 503 if e.code == "V008_STT_API_FAIL" else 422)
    d = res.to_dict()
    return {"text": d["text"], "language": d["lang"], "needs_review": d["needs_review"],
            "warnings": d["warnings"], "confirmed": False}


# 캐릭터 키(팀 공통: A_MALE·A_FEMALE·B_MALE·B_FEMALE) → 음성 버전
CHARACTER_TO_VARIANT = {"A_MALE": "A_M", "A_FEMALE": "A_F", "B_MALE": "B_M", "B_FEMALE": "B_F"}


def synthesize_npc(text: str, character_key: str, lang: str = "ko", affinity: float | None = None):
    """게임 라우터(/games/{id}/tts)에서 호출: DB에서 꺼낸 NPC 대사 → 캐릭터 목소리 mp3 (TTSResult)"""
    vid = CHARACTER_TO_VARIANT.get(character_key, character_key)
    return _tts.synthesize(text, vid, lang, affinity=affinity)


class TTSIn(BaseModel):
    text: str = Field(..., max_length=1000)
    variant_id: str
    lang: str = "ko"


@router.post("/voice/tts")
def tts(body: TTSIn):
    if body.variant_id not in variants():
        raise HTTPException(400, "unknown variant_id")
    r = _tts.synthesize(body.text, body.variant_id, body.lang)
    if not r.ok:  # 텍스트만 표시하도록 안내 (게임 진행은 계속)
        return {"ok": False, "fallback": "text_only", "text": body.text, "error_code": r.error_code}
    return Response(r.audio, media_type=r.mime, headers={"X-TTS-Cached": str(r.cached).lower()})


# ---------- 미디어 ----------
@router.get("/media/characters")
def characters(gender: str = Query(..., pattern="^(male|female)$")):
    """공개 프로필만 반환(내부 가중치·프롬프트 비노출, UI-002)."""
    return [{"variant_id": v.variant_id, "name": v.name, "gender": v.gender,
             "portrait": v.portrait, "intro": media.intro_media(v.variant_id)} for v in list_by_gender(gender)]


@router.get("/media/intro/{variant_id}")
def intro(variant_id: str, lang: str = "ko"):
    if variant_id not in variants():
        raise HTTPException(404, "unknown variant_id")
    return media.intro_media(variant_id, lang)


@router.get("/media/scene/{episode}")
def scene(episode: str, turn: int = Query(1, ge=1, le=5), genre: str | None = None):
    if episode not in ("EP1", "EP2", "EP3"):
        raise HTTPException(404, "unknown episode")
    return media.scene_media(episode, turn, genre)


@router.get("/media/ending/{choice}")
def ending(choice: str):
    return {"choice": choice, "stinger": media.ending_stinger(choice)}


@router.get("/media/checklist")
def checklist():
    rows = media.asset_checklist()
    return {"total": len(rows), "ready": sum(r["exists"] for r in rows), "items": rows}


# ---------- Perso 사전 더빙 (관리자/빌드 단계 전용) ----------
class DubIn(BaseModel):
    source_file: str
    target_lang: str = "en"
    kind: str = Field("video", pattern="^(video|audio)$")
    retry_failed: bool = False


def _run_dub(body: DubIn):
    try:
        dub_once(PersoClient(), _store, Path(body.source_file), body.target_lang, body.kind, body.retry_failed)
    except VoiceMediaError:
        pass  # 상태는 store에 기록됨


@router.post("/perso/dub")
def perso_dub(body: DubIn, bg: BackgroundTasks):
    p = Path(body.source_file)
    if not p.exists():
        raise HTTPException(404, "source_file not found")
    key = job_key(p, body.target_lang)
    existing = _store.get(key)
    if existing and existing.status in ("Requested", "Pending"):
        return {"key": key, "status": existing.status, "duplicate": True}  # 중복 요청 차단
    bg.add_task(_run_dub, body)  # 폴링은 백그라운드에서
    return {"key": key, "status": "Accepted"}


@router.get("/perso/jobs/{key}")
def perso_job(key: str):
    job = _store.get(key)
    if not job:
        raise HTTPException(404, "job not found")
    return job.__dict__


# ---------- AI 검증 ----------
class AnalysisIn(BaseModel):
    raw: str | dict
    episode: str
    turn: int = Field(..., ge=1, le=5)


@router.post("/ai/validate-analysis")
def validate_analysis_api(body: AnalysisIn):
    r = validate_analysis(body.raw, body.episode, body.turn)
    return {"valid": r.valid, "can_score": r.can_score, "data": r.data,
            "is_key": r.is_key, "key_reasons": r.key_reasons,
            "errors": r.errors, "corrections": r.corrections, "warnings": r.warnings}


class ReplyIn(BaseModel):
    text: str
    variant_id: str
    lang: str = "ko"


@router.post("/ai/validate-reply")
def validate_reply_api(body: ReplyIn):
    issues = validate_npc_reply(body.text, body.variant_id, body.lang)
    return {"ok": not issues, "issues": issues}
