from pathlib import Path
from contextlib import asynccontextmanager
from starlette.concurrency import run_in_threadpool
from .services.score_service import load_models
from .services.empathy_service import load_empathy_model
from dotenv import load_dotenv
from fastapi import FastAPI, Request
from .database.db import DatabaseUnavailable
from .services.db_service import DBService
from .integrations.ai import AIIntegration
from .integrations.game_voice import GameVoiceIntegration
from fastapi.exceptions import RequestValidationError, ResponseValidationError
from fastapi.responses import JSONResponse
from .core.dependencies import APIService
from .routers import (
    ui02_signup_router,
    common_auth_router,
    ui04_character_router,
    common_game_router,
    ui05_game_router,
    ui06_transition_router,
    ui08_history_router,
    ui09_history_detail_router,
    ui05_speech_router,
    common_score_router,
)


def create_app(service: APIService | None = None) -> FastAPI:
    @asynccontextmanager
    async def lifespan(app):
        if isinstance(service, DBService) and isinstance(service.ai, AIIntegration):
            await run_in_threadpool(load_models)
            await run_in_threadpool(load_empathy_model)
        yield

    app = FastAPI(title='HEARTLINE API', version='0.1.0', lifespan=lifespan)
    app.state.service = service

    app.include_router(ui02_signup_router.router)
    app.include_router(common_auth_router.router)
    app.include_router(ui04_character_router.router)
    app.include_router(common_game_router.router)
    app.include_router(ui05_game_router.router)
    app.include_router(ui06_transition_router.router)
    app.include_router(ui08_history_router.router)
    app.include_router(ui09_history_detail_router.router)
    app.include_router(ui05_speech_router.router)
    app.include_router(common_score_router.router)

    @app.get('/health', tags=['서버 상태'])
    def health():
        return {'status': 'ok', 'service_connected': app.state.service is not None}

    @app.get('/health/db', tags=['서버 상태'])
    def database_health():
        service = app.state.service
        if service is None or not hasattr(service, 'database_health'):
            return JSONResponse(status_code=503, content={'status': 'unavailable'})
        if not service.database_health():
            return JSONResponse(status_code=503, content={'status': 'unavailable'})
        return {'status': 'ok', 'database': 'connected'}

    @app.exception_handler(DatabaseUnavailable)
    async def database_error(request: Request, exc: DatabaseUnavailable):
        return JSONResponse(status_code=503, content={'detail': 'DB 연결 또는 실행 오류입니다.'})

    @app.exception_handler(RequestValidationError)
    async def request_validation_error(request: Request, exc: RequestValidationError):
        # 검증 오류 응답에 비밀번호 등 실제 입력값이 포함되지 않게 한다.
        errors = [{'loc': error['loc'], 'type': error['type']} for error in exc.errors()]
        return JSONResponse(status_code=422, content={'detail': errors})

    @app.exception_handler(ResponseValidationError)
    async def response_validation_error(request: Request, exc: ResponseValidationError):
        return JSONResponse(status_code=500, content={'detail': '서버 응답 형식 오류'})

    return app


load_dotenv(Path(__file__).resolve().parents[1] / '.env')
load_dotenv(Path(__file__).resolve().parents[2] / '.env')
app = create_app(DBService(ai=AIIntegration(), voice=GameVoiceIntegration()))
