from typing import Annotated
from uuid import UUID
from fastapi import APIRouter, File, Form, HTTPException, UploadFile, Response
from ..core.dependencies import CurrentUser, Service
from ..schemas.common import Language
from ..schemas.ui05_speech_schema import STTResponse, TTSRequest

router = APIRouter(tags=['음성'])
MAX_AUDIO_BYTES = 25 * 1024 * 1024


@router.post('/speech/transcribe', response_model=STTResponse)
def transcribe_audio(user_id: CurrentUser, service: Service,
                     file: Annotated[UploadFile, File()],
                     language: Annotated[Language, Form()] = 'ko'):
    # 현재 UI가 전송하는 WAV 형식만 허용한다.
    try:
        if file.content_type not in ('audio/wav', 'audio/x-wav', 'audio/wave'):
            raise HTTPException(status_code=415, detail='WAV 음성 파일만 지원합니다.')
        audio = file.file.read(MAX_AUDIO_BYTES + 1)
        if len(audio) > MAX_AUDIO_BYTES:
            raise HTTPException(status_code=413, detail='음성 파일 용량을 초과했습니다.')
        if len(audio) < 12 or audio[:4] != b'RIFF' or audio[8:12] != b'WAVE':
            raise HTTPException(status_code=422, detail='올바른 WAV 파일이 아닙니다.')
        return service.transcribe_audio(user_id, audio, language)
    finally:
        file.file.close()


@router.post('/games/{game_id}/tts', response_class=Response,
             responses={200: {'content': {'audio/mpeg': {'schema': {'type': 'string', 'format': 'binary'}}}}})
def generate_speech(game_id: UUID, data: TTSRequest, user_id: CurrentUser, service: Service):
    if data.opening_episode is not None:
        audio = service.generate_opening_speech(user_id, game_id, data.opening_episode)
    else:
        audio = service.generate_speech(user_id, game_id, data.turn_number)
    if not isinstance(audio, bytes) or not audio:
        raise HTTPException(status_code=502, detail='음성 생성 결과가 올바르지 않습니다.')
    return Response(content=audio, media_type='audio/mpeg')
